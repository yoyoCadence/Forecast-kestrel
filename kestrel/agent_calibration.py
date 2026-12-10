"""Portable adapter for the authenticated SQL connector; no model API or network calls."""
import json
import sys
from datetime import UTC, datetime
from uuid import UUID, uuid5

from .calibration import VERSION, Observation, calibrate


def build_report(packet):
    dates = {"as_of", "forecast_recorded", "resolved_at", "resolution_recorded"}
    rows = [
        Observation(**{
            key: datetime.fromisoformat(value).astimezone(UTC) if key in dates else value
            for key, value in item.items()
        }) for item in packet["observations"]
    ]
    report = calibrate(
        packet["probability"], rows,
        cutoff=datetime.fromisoformat(packet["cutoff"]).astimezone(UTC),
        exclude_group=packet["exclude_group"],
    )
    if packet.get("blocked_reason"):
        if rows:
            raise ValueError("Blocked calibration packets must not contain observations")
        report["reason"] = packet["blocked_reason"]
    report.update(
        method=packet["method"], category=packet["category"],
        horizon_bucket=packet["horizon_bucket"],
    )
    return {
        "event_slug": packet["event_slug"],
        "parent_id": packet["parent_id"],
        "snapshot_token": packet["snapshot_token"],
        "report": report,
        "child_id": (
            str(uuid5(UUID(packet["parent_id"]), VERSION)) if report["approved"] else None
        ),
        "rationale": json.dumps(report, sort_keys=True),
    }


def main():
    print(json.dumps(build_report(json.load(sys.stdin)), indent=2))


if __name__ == "__main__":
    main()
