from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import UUID, uuid5

from psycopg.types.json import Jsonb

from .learning import calibrate_review
from .ledger import LedgerError, require
from .models import Event, Forecast, MarketQuote
from .predictor import PROTOCOL

MAX_QUOTE_SKEW = timedelta(minutes=5)


def stages_for(run_id):
    return {stage: uuid5(run_id, stage) for stage in ("blind", "reviewed", "market", "combined")}


class ForecastRuns:
    def __init__(self, ledger, predictor, markets):
        self.ledger = ledger
        self.predictor = predictor
        self.markets = markets

    def read(self, slug, run_id):
        with self.ledger.connect() as conn:
            run = conn.execute(
                "SELECT * FROM forecast_runs WHERE event_slug = %s AND id = %s", (slug, run_id)
            ).fetchone()
        require(run is not None, "Forecast run not found", 404)
        forecasts = [
            row
            for row in self.ledger.timeline(slug)["forecasts"]
            if row.get("run_id") == str(run_id)
        ]
        return {
            "id": run_id,
            "event_slug": slug,
            "as_of": run["as_of"],
            "completed_at": run["completed_at"],
            "forecast_versions": forecasts,
            "market_status": run["payload"]["market_status"] if run["completed_at"] else "pending",
            "market_quote": run["payload"]["quote"] if run["completed_at"] else None,
            "calibration": run["payload"].get("calibration") if run["completed_at"] else None,
            "execution_quote": run["payload"].get("execution_quote")
            if run["completed_at"]
            else None,
        }

    def start(self, slug, run_id, timeline, event):
        quote = None
        market_status = "no_market"
        if event.market_yes_token and event.market_no_token:
            try:
                quote = self.markets.quote(event)
                market_status = "captured" if quote.midpoint is not None else "no_two_sided_book"
            except LedgerError:
                market_status = "unavailable"
        as_of = datetime.now(UTC)
        evidence = [
            row
            for row in timeline["evidence"]
            if not urlsplit(row["url"]).hostname.endswith("polymarket.com")
            and row["recorded_at"] <= as_of
            and datetime.fromisoformat(row["available_at"]) <= as_of
        ][-30:]
        payload = {
            "protocol": PROTOCOL,
            "models": self.predictor.models,
            "evidence_ids": [str(row["id"]) for row in evidence],
            "quote": quote.model_dump(mode="json") if quote else None,
            "market_status": market_status,
        }
        with self.ledger.connect() as conn:
            return conn.execute(
                """INSERT INTO forecast_runs (event_slug, id, as_of, payload)
                   VALUES (%s, %s, %s, %s) RETURNING *""",
                (slug, run_id, as_of, Jsonb(payload)),
            ).fetchone()

    def execute(self, slug, run_id):
        with self.ledger.connect() as guard:
            lock = guard.execute(
                "SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0)) AS acquired",
                (f"forecast-kestrel-run:{slug}:{run_id}",),
            ).fetchone()
            require(lock["acquired"], "This forecast run is already in progress", 409)
            run = guard.execute(
                "SELECT * FROM forecast_runs WHERE event_slug = %s AND id = %s",
                (slug, run_id),
            ).fetchone()
            if run and run["completed_at"]:
                return self.read(slug, run_id)
            timeline = self.ledger.timeline(slug)
            event_data = timeline["event"].copy()
            event_data.pop("created_at")
            event = Event.model_validate(event_data)
            require(timeline["resolution"] is None, "Event is already resolved", 409)
            require(datetime.now(UTC) < event.deadline, "Forecast deadline has passed", 409)
            run = run or self.start(slug, run_id, timeline, event)
            self.run_stages(event, timeline, run)
            return self.read(slug, run_id)

    def run_stages(self, event, timeline, run):
        run_id = run["id"]
        as_of = run["as_of"]
        metadata = run["payload"]
        require(metadata["protocol"] == PROTOCOL, "This run uses an older forecast protocol", 409)
        evidence_ids = [UUID(value) for value in metadata["evidence_ids"]]
        evidence_set = set(evidence_ids)
        packet = {
            "question": event.question,
            "deadline": event.deadline.isoformat(),
            "rules": event.rules,
            "as_of": as_of.isoformat(),
            "evidence": [
                {key: str(row[key]) for key in ("id", "title", "url", "summary", "source_cluster")}
                for row in timeline["evidence"]
                if row["id"] in evidence_set
            ],
        }
        ids = stages_for(run_id)
        existing = {row["id"]: row for row in timeline["forecasts"]}
        parent = None
        for stage in ("blind", "reviewed"):
            previous = existing.get(ids[stage])
            if previous is None:
                prediction, model = self.predictor.predict(stage, packet, metadata["models"][stage])
                previous = self.ledger.add_forecast(
                    event.slug,
                    Forecast(
                        id=ids[stage],
                        stage=stage,
                        run_id=run_id,
                        as_of=as_of,
                        probability=prediction.probability,
                        rationale=prediction.rationale,
                        method=f"{PROTOCOL}/{model}",
                        evidence_ids=evidence_ids,
                        parent_id=parent,
                    ),
                ).data
            packet["draft"] = {key: previous[key] for key in ("probability", "rationale")}
            parent = previous["id"]
        reviewed = previous

        quote = MarketQuote.model_validate(metadata["quote"]) if metadata["quote"] else None
        if quote and quote.midpoint is not None:
            if reviewed["recorded_at"] - quote.observed_at > MAX_QUOTE_SKEW:
                metadata["market_status"] = "stale_at_review"
            else:
                self.seal_benchmarks(event.slug, run, ids, quote, reviewed, evidence_ids, existing)
                try:
                    execution_quote = self.markets.quote(event)
                except LedgerError:
                    execution_quote = None
                if execution_quote and execution_quote.observed_at < event.deadline:
                    metadata["execution_quote"] = execution_quote.model_dump(mode="json")

        calibration = calibrate_review(self.ledger, event, reviewed)
        metadata["calibration"] = calibration["report"]
        with self.ledger.connect() as conn:
            conn.execute(
                """UPDATE forecast_runs SET payload = %s, completed_at = clock_timestamp()
                   WHERE event_slug = %s AND id = %s""",
                (Jsonb(metadata), event.slug, run_id),
            )

    def seal_benchmarks(self, slug, run, ids, quote, reviewed, evidence_ids, existing):
        candidates = [
            ("market", quote.midpoint, "Midpoint of the contemporaneous Yes order book.", [], None),
            (
                "combined",
                (quote.midpoint + reviewed["probability"]) / 2,
                "Equal-weight mean of the reviewed forecast and market midpoint.",
                evidence_ids,
                reviewed["id"],
            ),
        ]
        for stage, probability, rationale, evidence, parent in candidates:
            if ids[stage] in existing:
                continue
            self.ledger.add_forecast(
                slug,
                Forecast(
                    id=ids[stage],
                    stage=stage,
                    run_id=run["id"],
                    as_of=run["as_of"],
                    probability=probability,
                    rationale=rationale,
                    method=f"{PROTOCOL}/{stage}",
                    evidence_ids=evidence,
                    parent_id=parent,
                ),
            )
