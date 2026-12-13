import hashlib
import random
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from itertools import combinations
from statistics import fmean
from typing import Annotated
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import Field, HttpUrl, StringConstraints, model_validator

from .calibration import LOG_LOSS_EPSILON, binary_losses
from .ledger import require, saved, unpack
from .models import Input, Note, Probability, ShortText, Slug, outcome_known_at


class ExperimentArm(Input):
    name: Slug
    model: ShortText
    protocol: ShortText


class SelectionPolicy(Input):
    universe_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    universe_source: HttpUrl
    max_per_category: int = Field(ge=1, le=100)
    markets_only: bool = False


class CandidateUniverse(Input):
    candidates: list[Slug] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_unique(self):
        if len(set(self.candidates)) != len(self.candidates):
            raise ValueError("Candidate event slugs must be unique")
        return self

    def fingerprint(self):
        body = "\n".join(sorted(self.candidates)) + "\n"
        return hashlib.sha256(body.encode("utf-8")).hexdigest()


class ExperimentSpec(Input):
    arms: list[ExperimentArm] = Field(min_length=2, max_length=8)
    control: Slug
    shared_constraints: Note
    horizon_hours: int = Field(default=168, ge=1, le=8760)
    window_hours: int = Field(default=24, ge=1, le=168)
    selection: SelectionPolicy | None = None

    @model_validator(mode="after")
    def validate_arms(self):
        names = {arm.name for arm in self.arms}
        if len(names) != len(self.arms) or self.control not in names:
            raise ValueError("Name each arm uniquely and choose one as the control")
        return self


class EnrollmentSpec(Input):
    evidence_ids: list[UUID] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def validate_evidence_ids(self):
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Each evidence ID may only appear once")
        return self


class SealedPrediction(Input):
    probability: Probability
    rationale: Note
    session_ref: ShortText
    cost_usd: Annotated[float, Field(ge=0, le=10000)] | None = None


class Experiments:
    def __init__(self, ledger):
        self.ledger = ledger

    @staticmethod
    def experiment_row(conn, slug):
        row = conn.execute("SELECT * FROM experiments WHERE slug = %s", (slug,)).fetchone()
        require(row is not None, "Experiment not found", 404)
        return row

    @staticmethod
    def enrollment_row(conn, trial, event, *, lock=False):
        query = "SELECT * FROM experiment_events WHERE experiment_slug = %s AND event_slug = %s"
        if lock:
            query += " FOR UPDATE"
        row = conn.execute(query, (trial, event)).fetchone()
        require(row is not None, "Enrollment not found", 404)
        return row

    def list(self, limit=30, offset=0):
        with self.ledger.connect() as conn:
            rows = conn.execute(
                """SELECT x.* FROM experiments x
                   ORDER BY x.created_at DESC, x.slug LIMIT %s OFFSET %s""",
                (limit, offset),
            ).fetchall()
        return [unpack(row) for row in rows]

    def register(self, slug, spec):
        payload = spec.model_dump(mode="json")
        with self.ledger.connect() as conn:
            row = conn.execute(
                """INSERT INTO experiments (slug, payload) VALUES (%s, %s)
                   ON CONFLICT DO NOTHING RETURNING *""",
                (slug, Jsonb(payload)),
            ).fetchone()
            return unpack(row) if row else saved(self.experiment_row(conn, slug), payload).data

    def select(self, trial, universe):
        fingerprint = universe.fingerprint()
        with self.ledger.connect() as conn:
            row = conn.execute(
                "SELECT * FROM experiments WHERE slug = %s FOR UPDATE", (trial,)
            ).fetchone()
            require(row is not None, "Experiment not found", 404)
            experiment = ExperimentSpec.model_validate(row["payload"])
            policy = experiment.selection
            require(policy is not None, "Trial has no preregistered selection policy", 409)
            require(
                fingerprint == policy.universe_sha256, "Candidate universe does not match hash", 409
            )
            existing = self.selection_row(conn, trial)
            if existing:
                return unpack(existing)

            now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
            rows = conn.execute(
                """SELECT e.slug, e.payload, r.event_slug IS NOT NULL AS resolved
                     FROM events e LEFT JOIN resolutions r
                       ON r.event_slug = e.slug AND r.recorded_at <= %s
                    WHERE e.slug = ANY(%s) AND e.created_at <= %s""",
                (now, universe.candidates, now),
            ).fetchall()
            payload = {
                "universe_sha256": fingerprint,
                "cutoff": now.isoformat(),
                "decisions": select_candidates(
                    universe.candidates,
                    rows,
                    policy,
                    now + timedelta(hours=experiment.horizon_hours),
                ),
            }
            return unpack(
                conn.execute(
                    """INSERT INTO experiment_selections (experiment_slug, payload) VALUES (%s, %s)
                   RETURNING *""",
                    (trial, Jsonb(payload)),
                ).fetchone()
            )

    @staticmethod
    def selection_row(conn, trial):
        return conn.execute(
            "SELECT * FROM experiment_selections WHERE experiment_slug = %s", (trial,)
        ).fetchone()

    def selection(self, trial):
        with self.ledger.connect() as conn:
            row = self.selection_row(conn, trial)
            require(row is not None, "Candidate selection is not sealed", 404)
            return unpack(row)

    def enroll(self, trial, slug, spec):
        payload = spec.model_dump(mode="json")
        with self.ledger.connect() as conn:
            experiment = ExperimentSpec.model_validate(self.experiment_row(conn, trial)["payload"])
            event = self.ledger.get_event(conn, slug, lock=True)["payload"]
            row = conn.execute(
                """SELECT * FROM experiment_events
                   WHERE experiment_slug = %s AND event_slug = %s""",
                (trial, slug),
            ).fetchone()
            if row:
                require(
                    row["payload"]["evidence_ids"] == payload["evidence_ids"],
                    "Enrollment already has a frozen evidence packet",
                    409,
                )
                return unpack(row)
            if experiment.selection:
                selection = self.selection_row(conn, trial)
                require(selection is not None, "Seal the candidate selection before enrolling", 409)
                require(
                    any(
                        item["slug"] == slug and item["decision"] == "selected"
                        for item in selection["payload"]["decisions"]
                    ),
                    "Event is outside the sealed selection",
                    409,
                )
            self.ledger.require_open(conn, slug)
            now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
            seal_by = datetime.fromisoformat(event["deadline"]) - timedelta(
                hours=experiment.horizon_hours
            )
            require(
                seal_by - timedelta(hours=experiment.window_hours) <= now < seal_by,
                "Event is outside the experiment enrollment window",
                409,
            )
            rows = conn.execute(
                """SELECT id, payload FROM evidence
                   WHERE event_slug = %s AND id = ANY(%s) AND recorded_at <= %s""",
                (slug, spec.evidence_ids, now),
            ).fetchall()
            require(len(rows) == len(spec.evidence_ids), "Unknown or late evidence")
            lookup = {str(row["id"]): row["payload"] for row in rows}
            evidence = [lookup[value] for value in payload["evidence_ids"]]
            require(
                all(datetime.fromisoformat(item["available_at"]) <= now for item in evidence),
                "Evidence was not available at the information cut-off",
            )
            packet = {
                **payload,
                "cutoff": now.isoformat(),
                "seal_by": seal_by.isoformat(),
                "event": {key: event[key] for key in ("question", "rules", "deadline")},
                "evidence": evidence,
            }
            return unpack(
                conn.execute(
                    """INSERT INTO experiment_events (experiment_slug, event_slug, payload)
                   VALUES (%s, %s, %s) RETURNING *""",
                    (trial, slug, Jsonb(packet)),
                ).fetchone()
            )

    def packet(self, trial, slug):
        with self.ledger.connect() as conn:
            return unpack(self.enrollment_row(conn, trial, slug))

    def submit(self, trial, slug, arm, prediction):
        payload = prediction.model_dump(mode="json")
        with self.ledger.connect() as conn:
            experiment = ExperimentSpec.model_validate(self.experiment_row(conn, trial)["payload"])
            require(arm in {item.name for item in experiment.arms}, "Unknown experiment arm", 404)
            self.ledger.get_event(conn, slug, lock=True)
            enrollment = self.enrollment_row(conn, trial, slug, lock=True)["payload"]
            submissions = conn.execute(
                """SELECT * FROM experiment_predictions
                   WHERE experiment_slug = %s AND event_slug = %s""",
                (trial, slug),
            ).fetchall()
            existing = next((row for row in submissions if row["arm"] == arm), None)
            if existing:
                return saved(existing, payload).data
            require(
                all(row["payload"]["session_ref"] != prediction.session_ref for row in submissions),
                "Use a separate prediction session for each arm",
                409,
            )
            self.ledger.require_open(conn, slug)
            now = conn.execute("SELECT clock_timestamp() AS now").fetchone()["now"]
            require(
                now < datetime.fromisoformat(enrollment["seal_by"]), "Sealing window closed", 409
            )
            return unpack(
                conn.execute(
                    """INSERT INTO experiment_predictions
                   (experiment_slug, event_slug, arm, payload, recorded_at)
                   VALUES (%s, %s, %s, %s, %s) RETURNING *""",
                    (trial, slug, arm, Jsonb(payload), now),
                ).fetchone()
            )

    def report(self, trial):
        with self.ledger.connect() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            experiment = ExperimentSpec.model_validate(self.experiment_row(conn, trial)["payload"])
            rows = conn.execute(
                """
                SELECT x.event_slug, e.payload->>'group' AS event_group,
                       x.payload->>'seal_by' AS seal_by,
                       r.payload AS resolution, p.arm, p.payload AS prediction, p.recorded_at
                  FROM experiment_events x JOIN events e ON x.event_slug = e.slug
             LEFT JOIN resolutions r ON x.event_slug = r.event_slug
             LEFT JOIN experiment_predictions p
                    ON p.experiment_slug = x.experiment_slug AND p.event_slug = x.event_slug
                 WHERE x.experiment_slug = %s ORDER BY x.event_slug, p.arm
                """,
                (trial,),
            ).fetchall()
            selection = self.selection_coverage(
                conn, trial, experiment, {row["event_slug"] for row in rows}
            )
        return {
            "experiment": experiment,
            "selection_coverage": selection,
            **summarize(experiment, rows),
        }

    def selection_coverage(self, conn, trial, experiment, enrolled):
        if experiment.selection is None:
            return None
        selection = self.selection_row(conn, trial)
        if selection is None:
            return {
                "status": "awaiting_selection",
                "cutoff": None,
                "candidate_count": None,
                "selected_count": None,
                "not_enrolled": [],
            }
        payload = selection["payload"]
        decisions = payload["decisions"]
        selected = {item["slug"] for item in decisions if item["decision"] == "selected"}
        rows = conn.execute(
            """SELECT e.slug, (e.payload->>'deadline')::timestamptz AS deadline,
                      r.event_slug IS NOT NULL AS resolved, transaction_timestamp() AS now
                 FROM events e LEFT JOIN resolutions r ON r.event_slug = e.slug
                WHERE e.slug = ANY(%s) ORDER BY deadline, e.slug""",
            (sorted(selected - enrolled),),
        )
        not_enrolled = []
        for row in rows:
            seal_by = row["deadline"] - timedelta(hours=experiment.horizon_hours)
            opens_at = seal_by - timedelta(hours=experiment.window_hours)
            if row["resolved"]:
                status = "resolved"
            elif row["now"] >= seal_by:
                status = "window_closed"
            elif row["now"] < opens_at:
                status = "window_not_open"
            else:
                status = "ready"
            not_enrolled.append(
                {
                    "event_slug": row["slug"],
                    "opens_at": opens_at.isoformat(),
                    "seal_by": seal_by.isoformat(),
                    "status": status,
                }
            )
        return {
            "status": "sealed",
            "cutoff": payload["cutoff"],
            "candidate_count": len(decisions),
            "selected_count": len(selected),
            "not_enrolled": not_enrolled,
        }


def select_candidates(candidates, rows, policy, must_end_after):
    ranked = sorted(
        rows,
        key=lambda row: (
            row["payload"]["category"],
            datetime.fromisoformat(row["payload"]["deadline"]),
            row["slug"],
        ),
    )
    groups = set()
    counts = Counter()
    decisions = {}
    for row in ranked:
        event = row["payload"]
        category, group = event["category"], event["group"]
        reason = "selected"
        if row["resolved"]:
            reason = "already_resolved"
        elif datetime.fromisoformat(event["deadline"]) <= must_end_after:
            reason = "sealing_deadline_passed"
        elif policy.markets_only and not all(
            event.get(key)
            for key in ("market_url", "market_condition_id", "market_yes_token", "market_no_token")
        ):
            reason = "not_imported_market"
        elif group in groups:
            reason = "related_event_group"
        elif counts[category] >= policy.max_per_category:
            reason = "category_limit"
        else:
            groups.add(group)
            counts[category] += 1
        decisions[row["slug"]] = {"slug": row["slug"], "category": category, "decision": reason}
    return [
        decisions.get(slug, {"slug": slug, "category": None, "decision": "unregistered"})
        for slug in sorted(candidates)
    ]


def summarize(experiment, rows):
    arms = [item.name for item in experiment.arms]
    by_event = defaultdict(list)
    for row in rows:
        by_event[row["event_slug"]].append(row)
    coverage = Counter(enrolled=len(by_event), pending=0, void=0, incomplete=0, matched=0)
    awaiting_forecasts = []
    scores = {name: defaultdict(list) for name in arms}
    for event in by_event.values():
        meta = event[0]
        resolution = meta["resolution"]
        if not resolution:
            coverage["pending"] += 1
            sealed = {row["arm"] for row in event if row["prediction"]}
            if any(arm not in sealed for arm in arms):
                awaiting_forecasts.append(
                    {
                        "event_slug": meta["event_slug"],
                        "seal_by": meta["seal_by"],
                        "missing_arms": [arm for arm in arms if arm not in sealed],
                    }
                )
            continue
        if resolution["outcome"] == "void":
            coverage["void"] += 1
            continue
        effective = outcome_known_at(resolution)
        eligible = {
            row["arm"]: row["prediction"]
            for row in event
            if row["prediction"] and row["recorded_at"] < effective
        }
        if set(eligible) != set(arms):
            coverage["incomplete"] += 1
            continue
        coverage["matched"] += 1
        target = int(resolution["outcome"] == "yes")
        for name, prediction in eligible.items():
            brier, log_loss = binary_losses(prediction["probability"], target)
            scores[name][meta["event_group"]].append((brier, log_loss, prediction["cost_usd"]))

    results = []
    for arm, groups in scores.items():
        values = [row for group in groups.values() for row in group]
        costs = [row[2] for row in values if row[2] is not None]
        results.append(
            {
                "arm": arm,
                "groups": len(groups),
                "brier": fmean(fmean(row[0] for row in group) for group in groups.values())
                if groups
                else None,
                "log_loss": fmean(fmean(row[1] for row in group) for group in groups.values())
                if groups
                else None,
                "known_costs": len(costs),
                "mean_cost_usd": fmean(costs) if costs else None,
            }
        )
    control = next(row for row in results if row["arm"] == experiment.control)
    case_count = bool(coverage["matched"])
    for row in results:
        row["brier_gain"] = control["brier"] - row["brier"] if case_count else None
        row["log_loss_gain"] = control["log_loss"] - row["log_loss"] if case_count else None
    by_arm = {row["arm"]: row for row in results}
    for row in results:
        row["gain_intervals_95"] = None
        if row["arm"] != experiment.control:
            row["gain_intervals_95"] = compare_groups(
                scores[experiment.control], scores[row["arm"]]
            )
    comparisons = (
        [
            {
                "baseline_arm": baseline,
                "arm": arm,
                "groups": by_arm[baseline]["groups"],
                "brier_gain": by_arm[baseline]["brier"] - by_arm[arm]["brier"],
                "log_loss_gain": by_arm[baseline]["log_loss"] - by_arm[arm]["log_loss"],
                "gain_intervals_95": compare_groups(scores[baseline], scores[arm]),
            }
            for baseline, arm in combinations((arm for arm in arms if arm != experiment.control), 2)
        ]
        if case_count
        else []
    )
    return {
        "coverage": dict(coverage),
        "results": results,
        "awaiting_forecasts": awaiting_forecasts,
        "comparisons": comparisons,
        "log_loss_epsilon": LOG_LOSS_EPSILON,
    }


def compare_groups(baseline_groups, arm_groups):
    if len(baseline_groups) < 2:
        return None
    return paired_intervals(
        [
            tuple(
                fmean(record[metric] for record in baseline_groups[group])
                - fmean(record[metric] for record in arm_groups[group])
                for metric in (0, 1)
            )
            for group in sorted(baseline_groups)
        ]
    )


def paired_intervals(gains):
    """Percentile intervals resampling whole event groups while preserving pairing."""
    rng = random.Random(20261210)
    brier, log_loss = [], []
    for _ in range(2000):
        sample = rng.choices(gains, k=len(gains))
        brier.append(fmean(value[0] for value in sample))
        log_loss.append(fmean(value[1] for value in sample))
    brier.sort()
    log_loss.sort()
    return {
        "brier": [brier[49], brier[1949]],
        "log_loss": [log_loss[49], log_loss[1949]],
    }
