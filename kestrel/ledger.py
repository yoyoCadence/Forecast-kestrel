import math
from datetime import UTC, datetime
from importlib.resources import files
from typing import NamedTuple

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .models import Event, Evidence, Forecast, Resolution


class LedgerError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Saved(NamedTuple):
    data: dict
    created: bool


def require(condition: bool, message: str, status: int = 422):
    if not condition:
        raise LedgerError(status, message)


def bayes(prior: float, likelihood_ratio: float) -> float:
    if prior in (0, 1):
        return prior
    log_odds = math.log(prior) - math.log1p(-prior) + math.log(likelihood_ratio)
    if log_odds < 0:
        odds = math.exp(log_odds)
        return odds / (1 + odds)
    return 1 / (1 + math.exp(-log_odds))


def unpack(row: dict) -> dict:
    return {**row["payload"], **{key: val for key, val in row.items() if key != "payload"}}


def saved(row, payload):
    old = {key: value for key, value in row["payload"].items() if value is not None}
    new = {key: value for key, value in payload.items() if value is not None}
    require(old == new, "Identifier already exists with different data", 409)
    return Saved(unpack(row), False)


class Ledger:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def connect(self):
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5)

    @staticmethod
    def migration_names():
        return sorted(
            item.name
            for item in files("kestrel").iterdir()
            if item.name.endswith(".sql") and item.name[:3].isdigit()
        )

    def migrate(self):
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(729044102)")
            conn.execute("CREATE TABLE IF NOT EXISTS kestrel_migrations (name text PRIMARY KEY)")
            for name in self.migration_names():
                found = conn.execute(
                    "SELECT 1 FROM kestrel_migrations WHERE name = %s", (name,)
                ).fetchone()
                if found is None:
                    conn.execute(files("kestrel").joinpath(name).read_text())
                    conn.execute("INSERT INTO kestrel_migrations VALUES (%s)", (name,))

    def create_event(self, event: Event):
        payload = event.model_dump(mode="json")
        with self.connect() as conn:
            row = conn.execute(
                """INSERT INTO events (slug, payload) VALUES (%s, %s)
                   ON CONFLICT DO NOTHING RETURNING *""",
                (event.slug, Jsonb(payload)),
            ).fetchone()
            if row:
                return Saved(unpack(row), True)
            row = conn.execute("SELECT * FROM events WHERE slug = %s", (event.slug,)).fetchone()
            return saved(row, payload)

    def list_events(self, limit: int, offset: int):
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT e.*, r.payload->>'outcome' AS outcome FROM events e
                   LEFT JOIN resolutions r ON r.event_slug = e.slug
                   ORDER BY e.created_at DESC, e.slug LIMIT %s OFFSET %s""",
                (limit, offset),
            )
            return [unpack(row) for row in rows]

    @staticmethod
    def get_event(conn, slug, *, lock=False):
        query = "SELECT * FROM events WHERE slug = %s"
        if lock:
            query += " FOR UPDATE"
        row = conn.execute(query, (slug,)).fetchone()
        require(row is not None, "Event not found", 404)
        return row

    @staticmethod
    def require_open(conn, slug):
        row = conn.execute("SELECT 1 FROM resolutions WHERE event_slug = %s", (slug,)).fetchone()
        require(row is None, "Event is already resolved", 409)

    def add_evidence(self, slug: str, evidence: Evidence):
        payload = evidence.model_dump(mode="json")
        with self.connect() as conn:
            self.get_event(conn, slug, lock=True)
            row = conn.execute(
                "SELECT * FROM evidence WHERE event_slug = %s AND id = %s", (slug, evidence.id)
            ).fetchone()
            if row:
                return saved(row, payload)
            require(evidence.available_at <= datetime.now(UTC), "Evidence cannot be future-dated")
            row = conn.execute(
                "INSERT INTO evidence (event_slug, id, payload) VALUES (%s, %s, %s) RETURNING *",
                (slug, evidence.id, Jsonb(payload)),
            ).fetchone()
            return Saved(unpack(row), True)

    @staticmethod
    def validate_forecast(conn, slug, forecast, existing):
        parent = next((row for row in existing if row["id"] == forecast.parent_id), None)
        require(forecast.parent_id is None or parent is not None, "Unknown parent forecast")
        if parent:
            previous = Forecast.model_validate(parent["payload"])
            require(previous.as_of <= forecast.as_of, "Forecast predates its parent")
            require(previous.mode == forecast.mode, "Parent must use the same forecasting mode")
            require(
                set(previous.evidence_ids).issubset(forecast.evidence_ids),
                "A revision must retain its parent's evidence",
            )
        evidence_rows = conn.execute(
            "SELECT * FROM evidence WHERE event_slug = %s AND id = ANY(%s)",
            (slug, forecast.evidence_ids),
        ).fetchall()
        require(len(evidence_rows) == len(forecast.evidence_ids), "Unknown or repeated evidence")
        for row in evidence_rows:
            evidence = Evidence.model_validate(row["payload"])
            require(evidence.available_at <= forecast.as_of, "Evidence is newer than forecast")
            if forecast.mode == "live":
                require(row["recorded_at"] <= forecast.as_of, "Evidence was recorded after cut-off")
        if forecast.likelihood_ratio is not None:
            require(parent is not None, "Bayesian update requires a parent forecast")
            parent_evidence = conn.execute(
                "SELECT * FROM evidence WHERE event_slug = %s AND id = ANY(%s)",
                (slug, previous.evidence_ids),
            ).fetchall()
            old_clusters = {row["payload"]["source_cluster"] for row in parent_evidence}
            clusters = {row["payload"]["source_cluster"] for row in evidence_rows}
            require(bool(clusters - old_clusters), "Bayesian update requires a new source cluster")
            expected = bayes(previous.probability, forecast.likelihood_ratio)
            require(
                math.isclose(forecast.probability, expected, abs_tol=1e-6),
                "Probability does not match the parent and likelihood ratio",
            )

    def add_forecast(self, slug: str, forecast: Forecast):
        payload = forecast.model_dump(mode="json")
        with self.connect() as conn:
            event = Event.model_validate(self.get_event(conn, slug, lock=True)["payload"])
            existing = conn.execute(
                "SELECT * FROM forecasts WHERE event_slug = %s ORDER BY version", (slug,)
            ).fetchall()
            for row in existing:
                if row["id"] == forecast.id:
                    return saved(row, payload)
            now = datetime.now(UTC)
            require(forecast.as_of <= now, "Forecast cut-off cannot be in the future")
            require(forecast.as_of < event.deadline, "Forecast cut-off must precede the deadline")
            if forecast.mode == "live":
                self.require_open(conn, slug)
                require(now < event.deadline, "Live forecast deadline has passed", 409)
            self.validate_forecast(conn, slug, forecast, existing)
            row = conn.execute(
                """INSERT INTO forecasts (event_slug, id, version, payload)
                   VALUES (%s, %s, %s, %s) RETURNING *""",
                (slug, forecast.id, len(existing) + 1, Jsonb(payload)),
            ).fetchone()
            return Saved(unpack(row), True)

    def resolve(self, slug: str, resolution: Resolution):
        payload = resolution.model_dump(mode="json")
        with self.connect() as conn:
            event = Event.model_validate(self.get_event(conn, slug, lock=True)["payload"])
            row = conn.execute(
                "SELECT * FROM resolutions WHERE event_slug = %s", (slug,)
            ).fetchone()
            if row:
                return saved(row, payload)
            require(
                resolution.effective_at <= datetime.now(UTC), "Resolution cannot be future-dated"
            )
            if resolution.outcome == "no":
                require(
                    resolution.effective_at >= event.deadline, "No can settle at or after the deadline"
                )
            if resolution.outcome == "yes":
                require(resolution.effective_at < event.deadline, "Yes must precede the deadline")
            row = conn.execute(
                "INSERT INTO resolutions (event_slug, payload) VALUES (%s, %s) RETURNING *",
                (slug, Jsonb(payload)),
            ).fetchone()
            return Saved(unpack(row), True)

    def timeline(self, slug: str):
        with self.connect() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            event = unpack(self.get_event(conn, slug))
            evidence = conn.execute(
                "SELECT * FROM evidence WHERE event_slug = %s ORDER BY recorded_at, id", (slug,)
            )
            forecasts = conn.execute(
                "SELECT * FROM forecasts WHERE event_slug = %s ORDER BY version", (slug,)
            )
            resolution = conn.execute(
                "SELECT * FROM resolutions WHERE event_slug = %s", (slug,)
            ).fetchone()
            return {
                "event": event,
                "evidence": [unpack(row) for row in evidence],
                "forecasts": [unpack(row) for row in forecasts],
                "resolution": unpack(resolution) if resolution else None,
            }


def score(timeline: dict) -> list[dict]:
    resolution = timeline["resolution"]
    if not resolution or resolution["outcome"] == "void":
        return []
    target = int(resolution["outcome"] == "yes")
    effective_at = Resolution.model_validate(
        {key: value for key, value in resolution.items() if key in Resolution.model_fields}
    ).effective_at
    results = []
    for row in timeline["forecasts"]:
        recorded_at = row["recorded_at"]
        cutoff = datetime.fromisoformat(row["as_of"])
        if cutoff >= effective_at:
            continue
        if row["mode"] == "live" and recorded_at >= effective_at:
            continue
        results.append(
            {
                "id": row["id"],
                "stage": row["stage"],
                "mode": row["mode"],
                "brier": (row["probability"] - target) ** 2,
            }
        )
    return results
