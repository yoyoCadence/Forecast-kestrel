import hashlib
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid5

from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import Field, ValidationError

from .ledger import LedgerError, require, saved
from .models import Event, Evidence, Input
from .research import Assessment, QuestionRequest, SearchNotes

IN_PROGRESS = "This question is already being processed"


class ResearchRecord(Input):
    disposition: Literal[
        "forecast",
        "needs_clarification",
        "outcome_reported",
        "insufficient_evidence",
        "deadline_passed",
    ]
    message: str
    event: Event | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    outcome_evidence_id: UUID | None = None
    deadline_basis: Literal["override", "question", "default"] | None = None


def source_cluster(label):
    normalized = " ".join(label.casefold().split())
    return "web-" + hashlib.sha256(normalized.encode()).hexdigest()[:24]


def ground_assessment(
    job_id: UUID,
    spec: QuestionRequest,
    reference: datetime,
    notes: SearchNotes,
    assessment: Assessment,
):
    if assessment.disposition == "needs_clarification":
        return ResearchRecord(disposition="needs_clarification", message=assessment.message)

    findings = {}
    for finding in assessment.findings[:30]:
        if not 1 <= finding.source <= len(notes.citations) or finding.source in findings:
            continue
        citation = notes.citations[finding.source - 1]
        evidence = Evidence(
            id=uuid5(job_id, str(citation.url)),
            url=citation.url,
            title=citation.title,
            summary=finding.summary,
            source_cluster=source_cluster(finding.origin),
            available_at=notes.observed_at,
        )
        findings[finding.source] = (evidence, finding.resolution_source)

    evidence = [item for item, _ in findings.values()]
    if assessment.disposition == "outcome_reported":
        source = findings.get(assessment.outcome_source)
        if source:
            return ResearchRecord(
                disposition="outcome_reported",
                message=assessment.message,
                evidence=evidence,
                outcome_evidence_id=source[0].id,
            )
        return ResearchRecord(
            disposition="insufficient_evidence",
            message="The research suggested an outcome may already be known without a usable citation.",
            evidence=evidence,
        )

    if assessment.disposition == "insufficient_evidence" or not evidence:
        return ResearchRecord(
            disposition="insufficient_evidence",
            message="The search did not provide enough traceable evidence for a forecast.",
            evidence=evidence,
        )

    deadline = spec.deadline or assessment.deadline or spec.default_deadline(reference)
    basis = "override" if spec.deadline else "question" if assessment.deadline else "default"
    if deadline <= notes.observed_at:
        return ResearchRecord(
            disposition="deadline_passed",
            message="The proposed deadline passed before research finished.",
            evidence=evidence,
            deadline_basis=basis,
        )
    authorities = [item.url for item, is_authority in findings.values() if is_authority]
    slug = f"question-{job_id}"
    try:
        event = Event(
            slug=slug,
            question=assessment.question,
            deadline=deadline,
            rules=assessment.rules,
            resolution_sources=authorities[:10] or [item.url for item in evidence[:10]],
            category=assessment.category or "general",
            group=slug,
        )
    except ValidationError as error:
        raise LedgerError(
            502, "The research model did not provide a usable question and rules"
        ) from error
    return ResearchRecord(
        disposition="forecast",
        message=assessment.message,
        event=event,
        evidence=evidence,
        deadline_basis=basis,
    )


class QuestionResearch:
    def __init__(self, ledger, researcher, runner):
        self.ledger = ledger
        self.researcher = researcher
        self.runner = runner

    def register(self, job_id, spec):
        payload = spec.model_dump(mode="json")
        with self.ledger.connect() as conn:
            row = conn.execute(
                """INSERT INTO question_jobs (id, payload) VALUES (%s, %s)
                   ON CONFLICT DO NOTHING RETURNING id""",
                (job_id, Jsonb(payload)),
            ).fetchone()
            if row is None:
                saved(self.load(conn, job_id), payload)

    @staticmethod
    def load(conn, job_id):
        row = conn.execute("SELECT * FROM question_jobs WHERE id = %s", (job_id,)).fetchone()
        require(row is not None, "Question job not found", 404)
        return row

    def read(self, job_id):
        with self.ledger.connect() as conn:
            row = self.load(conn, job_id)
        research = ResearchRecord.model_validate(row["research"]) if row["research"] else None
        status = "queued" if row["last_attempt_at"] is None else "researching"
        if row["search_notes"]:
            status = "assessing"
        if research:
            status = "forecasting" if research.disposition == "forecast" else research.disposition
        if row["forecast_result"]:
            status = "completed"
        elif row["last_error"] and not row["finished_at"]:
            status = "retryable_error"
        return {
            "id": job_id,
            "request": QuestionRequest.model_validate(row["payload"]),
            "status": status,
            "research": research,
            "forecast": row["forecast_result"],
            "last_error": row["last_error"],
            "last_attempt_at": row["last_attempt_at"],
            "created_at": row["created_at"],
            "finished_at": row["finished_at"],
        }

    def prepare(self, job_id):
        with self.ledger.connect() as guard:
            lock = guard.execute(
                "SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0)) AS acquired",
                (f"forecast-kestrel-question:{job_id}",),
            ).fetchone()
            require(lock["acquired"], IN_PROGRESS, 409)
            row = self.load(guard, job_id)
            if row["finished_at"]:
                return
            self.start_attempt(job_id)
            if row["research"]:
                return
            spec = QuestionRequest.model_validate(row["payload"])
            reference = row["created_at"]
            if spec.deadline and spec.deadline <= datetime.now(UTC):
                research = ResearchRecord(
                    disposition="deadline_passed",
                    message="Supply a deadline in the future to create a prospective forecast.",
                    deadline_basis="override",
                )
            else:
                notes = self.get_notes(job_id, row, spec, reference)
                assessment = self.researcher.assess(spec, reference, notes)
                research = ground_assessment(job_id, spec, reference, notes, assessment)
            self.save_research(job_id, research)

    def start_attempt(self, job_id):
        with self.ledger.connect() as conn:
            conn.execute(
                """UPDATE question_jobs SET last_attempt_at = clock_timestamp(), last_error = NULL
                   WHERE id = %s AND finished_at IS NULL""",
                (job_id,),
            )

    def get_notes(self, job_id, row, spec, reference):
        if row["search_notes"]:
            return SearchNotes.model_validate(row["search_notes"])
        notes = self.researcher.search(spec, reference)
        with self.ledger.connect() as conn:
            conn.execute(
                "UPDATE question_jobs SET search_notes = %s WHERE id = %s",
                (Jsonb(notes.model_dump(mode="json")), job_id),
            )
        return notes

    def save_research(self, job_id, research):
        with self.ledger.connect() as conn:
            conn.execute(
                """UPDATE question_jobs SET research = %s,
                       finished_at = CASE WHEN %s THEN clock_timestamp() ELSE finished_at END,
                       last_error = NULL
                   WHERE id = %s AND finished_at IS NULL""",
                (
                    Jsonb(research.model_dump(mode="json")),
                    research.disposition != "forecast",
                    job_id,
                ),
            )

    def execute(self, job_id):
        try:
            self.prepare(job_id)
            job = self.read(job_id)
            if job["finished_at"]:
                return job
            research = job["research"]
            event = research.event
            if datetime.now(UTC) >= event.deadline:
                try:
                    result = self.runner.read(event.slug, job_id)
                except LedgerError as error:
                    if error.status != 404:
                        raise
                    result = None
                if not result or not result["completed_at"]:
                    self.save_research(
                        job_id,
                        research.model_copy(
                            update={
                                "disposition": "deadline_passed",
                                "message": "The forecast deadline passed before the review could be sealed.",
                            }
                        ),
                    )
                    return self.read(job_id)
            else:
                self.ledger.create_event(event)
                for item in research.evidence:
                    self.ledger.add_evidence(event.slug, item)
                result = self.runner.execute(event.slug, job_id)
            reviewed = next(
                row for row in result["forecast_versions"] if row["stage"] == "reviewed"
            )
            calibrated = next(
                (row for row in result["forecast_versions"] if row["stage"] == "calibrated"),
                None,
            )
            forecast = jsonable_encoder(
                {
                    "probability": (calibrated or reviewed)["probability"],
                    "raw_probability": reviewed["probability"],
                    "calibration": result["calibration"],
                    "run_id": job_id,
                    "event_slug": event.slug,
                    "forecast_versions": result["forecast_versions"],
                }
            )
            with self.ledger.connect() as conn:
                conn.execute(
                    """UPDATE question_jobs SET forecast_result = %s,
                           finished_at = clock_timestamp(), last_error = NULL
                       WHERE id = %s AND finished_at IS NULL""",
                    (Jsonb(forecast), job_id),
                )
            return self.read(job_id)
        except LedgerError as error:
            if error.status != 409:
                with self.ledger.connect() as conn:
                    conn.execute(
                        "UPDATE question_jobs SET last_error = %s WHERE id = %s AND finished_at IS NULL",
                        (str(error), job_id),
                    )
            raise

    def background(self, job_id):
        try:
            self.execute(job_id)
        except LedgerError:
            # The job retains a checkpoint and the public error for the next attempt.
            pass
