import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from psycopg.errors import InvalidParameterValue
from psycopg.types.json import Jsonb

from kestrel.agent_calibration import build_report
from kestrel.ledger import Ledger


def test_portable_cold_start():
    packet = {
        "event_slug": "unit", "parent_id": str(uuid4()), "snapshot_token": "test",
        "probability": .7, "cutoff": "2026-12-09T00:00:00+00:00",
        "exclude_group": "unit", "category": "hardware", "method": "test",
        "horizon_bucket": 24, "observations": [],
    }
    result = build_report(packet)
    assert result["report"]["probability"] == .7
    assert result["report"]["reason"] == "insufficient_groups"
    assert result["child_id"] is None


def test_private_sql_connector_round():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    ledger = Ledger(dsn)
    ledger.migrate()
    slug = f"agent-{uuid4().hex}"
    event = {
        "slug": slug, "question": "Synthetic connector test?", "category": slug, "group": slug,
        "deadline": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        "rules": "Yes if fixture outcome before deadline; otherwise No; void if untestable.",
        "resolution_sources": ["https://example.test/"],
    }
    ev_id, blind_id, review_id, run_id = [str(uuid4()) for _ in range(4)]
    with ledger.connect() as conn:
        def one(sql, args=()):
            return conn.execute(sql, args).fetchone()["result"]

        register = "SELECT kestrel_agent.register_event(%s) AS result"
        assert one(register, (Jsonb(event),)) == one(register, (Jsonb(event),))
        evidence = {
            "id": ev_id, "url": "https://example.test/evidence", "title": "Fixture",
            "summary": "Synthetic only", "source_cluster": "fixture",
            "available_at": (datetime.now(UTC)-timedelta(minutes=1)).isoformat(),
        }
        one("SELECT kestrel_agent.register_evidence(%s,%s) AS result", (slug, Jsonb(evidence)))
        cutoff = one("SELECT clock_timestamp() AS result").isoformat()
        blind = {
            "id": blind_id, "stage": "blind", "mode": "live", "as_of": cutoff,
            "probability": .7, "method": "test/forecast-v2", "rationale": "Fixture",
            "evidence_ids": [ev_id], "parent_id": None, "run_id": run_id,
        }
        seal = "SELECT kestrel_agent.seal_forecast(%s,%s) AS result"
        first = one(seal, (slug, Jsonb(blind)))
        assert first == one(seal, (slug, Jsonb(blind)))
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(seal, (slug, Jsonb({**blind, "probability": .9})))
        review = {**blind, "id": review_id, "stage": "reviewed", "parent_id": blind_id}
        assert one(seal, (slug, Jsonb(review)))["version"] == 2
        packet = one("SELECT kestrel_agent.calibration_input(%s,%s) AS result", (slug, review_id))
        result = build_report(packet)
        record = "SELECT kestrel_agent.record_calibration(%s,%s,%s,%s,%s,%s) AS result"
        args = (slug, review_id, result["snapshot_token"], Jsonb(result["report"]),
                result["child_id"], result["rationale"])
        audit = one(record, args)
        assert audit["report"]["approved"] is False
        assert one(record, args) == audit
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(record, (slug, review_id, "invalid", *args[3:]))
        resolution = {
            "outcome": "no", "source_url": "https://example.test/",
            "effective_at": datetime.now(UTC).isoformat(), "rationale": "Fixture",
        }
        settle = "SELECT kestrel_agent.settle_event(%s,%s) AS result"
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(settle, (slug, Jsonb(resolution)))
        one(settle, (slug, Jsonb({**resolution, "outcome": "yes"})))
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(seal, (slug, Jsonb({**blind, "id": str(uuid4()), "run_id": str(uuid4())})))
        # The test uses the CI database; the production smoke test rolls back.
