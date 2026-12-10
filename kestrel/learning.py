"""Ledger adapter for the dependency-free calibration engine."""
import json
from datetime import datetime
from uuid import UUID, uuid5

from .calibration import VERSION, Observation, calibrate, horizon_bucket
from .models import Forecast


def calibrate_review(ledger, event, parent):
    """Use only information available at the raw reviewed forecast's cutoff.

    Return the report and, if approved, a new append-only forecast. A retry uses
    the same ID and cohort cutoff. No market quote or replay label is used.
    """
    cutoff = datetime.fromisoformat(parent["as_of"])
    bucket = horizon_bucket((event.deadline - cutoff).total_seconds() / 3600)
    if parent["mode"] != "live" or parent["stage"] != "reviewed":
        raise ValueError("Calibration requires a live reviewed forecast")
    with ledger.connect() as conn:
        blocker = conn.execute(
            "SELECT kestrel_agent.calibration_blocker(%s, %s) AS reason",
            (event.slug, parent["id"]),
        ).fetchone()["reason"]
        if blocker:
            report = calibrate(parent["probability"], [], cutoff=cutoff, exclude_group=event.group)
            report.update(
                reason=blocker, method=parent["method"], category=event.category,
                horizon_bucket=bucket,
            )
            return {"report": report, "forecast": None}
        rows = conn.execute(
            """
            SELECT e.payload AS event, f.id, f.payload AS forecast,
                   f.recorded_at AS forecast_recorded, r.payload AS resolution,
                   r.recorded_at AS resolution_recorded
              FROM forecasts f JOIN events e ON e.slug = f.event_slug
              JOIN resolutions r ON r.event_slug = e.slug
             WHERE f.payload->>'stage' = 'reviewed' AND f.payload->>'mode' = 'live'
               AND f.payload->>'method' = %s AND e.payload->>'category' = %s
               AND e.payload->>'group' <> %s AND r.payload->>'outcome' IN ('yes', 'no')
               AND f.recorded_at < %s AND r.recorded_at < %s
            """,
            (parent["method"], event.category, event.group, cutoff, cutoff),
        ).fetchall()
    observations = []
    for row in rows:
        as_of = datetime.fromisoformat(row["forecast"]["as_of"])
        deadline = datetime.fromisoformat(row["event"]["deadline"])
        hours = (deadline - as_of).total_seconds() / 3600
        if hours <= 0 or horizon_bucket(hours) != bucket:
            continue
        observations.append(Observation(
            group=row["event"]["group"], forecast_id=str(row["id"]), as_of=as_of,
            forecast_recorded=row["forecast_recorded"],
            resolved_at=datetime.fromisoformat(row["resolution"]["effective_at"]),
            resolution_recorded=row["resolution_recorded"],
            probability=row["forecast"]["probability"],
            outcome=int(row["resolution"]["outcome"] == "yes"),
        ))
    report = calibrate(parent["probability"], observations, cutoff=cutoff,
                       exclude_group=event.group)
    report.update(method=parent["method"], category=event.category, horizon_bucket=bucket)
    if not report["approved"]:
        return {"report": report, "forecast": None}
    identifier = UUID(str(parent["id"]))
    saved = ledger.add_forecast(event.slug, Forecast(
        id=uuid5(identifier, VERSION), stage="calibrated", mode="live", as_of=cutoff,
        probability=report["probability"], rationale=json.dumps(report, sort_keys=True),
        method=VERSION, evidence_ids=parent["evidence_ids"], parent_id=identifier,
        run_id=parent["run_id"],
    ))
    return {"report": report, "forecast": saved.data}
