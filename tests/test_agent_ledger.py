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
        "event_slug": "unit",
        "parent_id": str(uuid4()),
        "snapshot_token": "test",
        "probability": 0.7,
        "cutoff": "2026-12-09T00:00:00+00:00",
        "exclude_group": "unit",
        "category": "hardware",
        "method": "test",
        "horizon_bucket": 24,
        "observations": [],
    }
    result = build_report(packet)
    assert result["report"]["probability"] == 0.7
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
        "slug": slug,
        "question": "Synthetic connector test?",
        "category": slug,
        "group": slug,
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
            "id": ev_id,
            "url": "https://example.test/evidence",
            "title": "Fixture",
            "summary": "Synthetic only",
            "source_cluster": "fixture",
            "available_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        }
        one("SELECT kestrel_agent.register_evidence(%s,%s) AS result", (slug, Jsonb(evidence)))
        cutoff = one("SELECT clock_timestamp() AS result").isoformat()
        blind = {
            "id": blind_id,
            "stage": "blind",
            "mode": "live",
            "as_of": cutoff,
            "probability": 0.7,
            "method": "test/forecast-v2",
            "rationale": "Fixture",
            "evidence_ids": [ev_id],
            "parent_id": None,
            "run_id": run_id,
        }
        seal = "SELECT kestrel_agent.seal_forecast(%s,%s) AS result"
        first = one(seal, (slug, Jsonb(blind)))
        assert first == one(seal, (slug, Jsonb(blind)))
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(seal, (slug, Jsonb({**blind, "probability": 0.9})))
        review = {**blind, "id": review_id, "stage": "reviewed", "parent_id": blind_id}
        assert one(seal, (slug, Jsonb(review)))["version"] == 2
        packet = one("SELECT kestrel_agent.calibration_input(%s,%s) AS result", (slug, review_id))
        result = build_report(packet)
        record = "SELECT kestrel_agent.record_calibration(%s,%s,%s,%s,%s,%s) AS result"
        args = (
            slug,
            review_id,
            result["snapshot_token"],
            Jsonb(result["report"]),
            result["child_id"],
            result["rationale"],
        )
        audit = one(record, args)
        assert audit["report"]["approved"] is False
        assert one(record, args) == audit
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(record, (slug, review_id, "invalid", *args[3:]))
        resolution = {
            "outcome": "no",
            "source_url": "https://example.test/",
            "effective_at": datetime.now(UTC).isoformat(),
            "rationale": "Fixture",
        }
        settle = "SELECT kestrel_agent.settle_event(%s,%s) AS result"
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(settle, (slug, Jsonb(resolution)))
        one(settle, (slug, Jsonb({**resolution, "outcome": "yes"})))
        with pytest.raises(InvalidParameterValue), conn.transaction():
            one(seal, (slug, Jsonb({**blind, "id": str(uuid4()), "run_id": str(uuid4())})))
        # The test uses the CI database; the production smoke test rolls back.


def test_followup_queue_uses_ledger_visibility_and_priorities():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    ledger = Ledger(dsn)
    ledger.migrate()
    slug = f"queue-{uuid4().hex}"
    due = f"{slug}-due"
    now = datetime.now(UTC)
    event = {
        "slug": slug,
        "category": "hardware",
        "group": slug,
        "question": "Will the test hardware ship?",
        "rules": "Yes if the hardware ships before the deadline. Otherwise No.",
        "deadline": (now + timedelta(days=2)).isoformat(),
        "resolution_sources": ["https://example.test/hardware"],
    }
    with ledger.connect() as conn:
        def register(item):
            conn.execute("SELECT kestrel_agent.register_event(%s)", (Jsonb(item),))

        def add_evidence():
            item = {
                "id": str(uuid4()),
                "url": "https://example.test/hardware",
                "title": "Fixture",
                "summary": "Synthetic only",
                "source_cluster": "fixture",
                "available_at": (now - timedelta(days=1)).isoformat(),
            }
            conn.execute("SELECT kestrel_agent.register_evidence(%s,%s)", (slug, Jsonb(item)))
            return item["id"]

        def queue(at_time=None):
            return conn.execute(
                "SELECT * FROM kestrel_agent.followup_queue(COALESCE(%s, statement_timestamp())) "
                "WHERE event_slug IN (%s,%s)",
                (at_time, slug, due),
            ).fetchall()

        register(event)
        register({**event, "slug": due, "deadline": (now - timedelta(days=1)).isoformat()})
        assert [(row["event_slug"], row["action"]) for row in queue()] == [
            (due, "settlement_due"), (slug, "unforecasted"),
        ]
        evidence_id = add_evidence()
        cutoff = conn.execute("SELECT clock_timestamp() AS t").fetchone()["t"]
        blind_id = uuid4()
        reviewed_id = uuid4()
        blind = {
            "id": str(blind_id), "stage": "blind", "mode": "live", "run_id": str(uuid4()),
            "as_of": cutoff.isoformat(), "probability": 0.5, "method": "test/forecast-v2",
            "rationale": "Fixture", "evidence_ids": [evidence_id],
        }
        seal = "SELECT kestrel_agent.seal_forecast(%s,%s)"
        conn.execute(seal, (slug, Jsonb(blind)))
        pending_at = conn.execute("SELECT clock_timestamp() AS t").fetchone()["t"]
        assert queue()[-1]["action"] == "review_pending"
        assert queue()[-1]["pending_blind_id"] == blind_id
        reviewed = {**blind, "id": str(reviewed_id), "stage": "reviewed", "parent_id": str(blind_id)}
        conn.execute(seal, (slug, Jsonb(reviewed)))
        assert queue()[-1]["action"] == "watch"
        assert queue()[-1]["reviewed_id"] == reviewed_id
        assert queue()[-1]["reviewed_cutoff"] == cutoff
        assert queue()[-1]["resolution_sources"] == event["resolution_sources"]
        assert queue(pending_at)[-1]["action"] == "review_pending"
        add_evidence()
        assert queue()[-1]["action"] == "new_evidence"
        assert queue()[-1]["newest_evidence_at"] > cutoff
        before_resolution = conn.execute("SELECT clock_timestamp() AS t").fetchone()["t"]
        result = {
            "outcome": "yes", "source_url": "https://example.test/hardware",
            "effective_at": cutoff.isoformat(), "rationale": "Fixture",
        }
        conn.execute("SELECT kestrel_agent.settle_event(%s,%s)", (slug, Jsonb(result)))
        assert [row["event_slug"] for row in queue()] == [due]
        assert queue(before_resolution)[-1]["action"] == "new_evidence"
        for at_time, limit in [(now + timedelta(days=1), 10), (now, 0)]:
            with pytest.raises(InvalidParameterValue), conn.transaction():
                conn.execute("SELECT * FROM kestrel_agent.followup_queue(%s,%s)", (at_time, limit))


@pytest.mark.parametrize(
    ("method", "related", "reason"),
    [
        ("chatgpt/unverified/forecast-v2", False, "unverified_model_identity"),
        (
            "chatgpt/known-version/forecast-v2",
            True,
            "related_event_group_requires_joint_calibration",
        ),
    ],
)
def test_sql_and_http_calibration_preserve_raw_ineligible_forecasts(method, related, reason):
    from fastapi.testclient import TestClient

    from kestrel.api import create_app

    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    ledger = Ledger(dsn)
    with TestClient(
        create_app(dsn, "test-token"), headers={"Authorization": "Bearer test-token"}
    ) as client:
        slug = f"guard-{uuid4().hex}"
        event = {
            "slug": slug,
            "group": slug,
            "question": "Will the archive ship?",
            "category": "hardware",
            "rules": "Yes if the release is official before the deadline.",
            "deadline": (datetime.now(UTC) + timedelta(days=7)).isoformat(),
            "resolution_sources": ["https://example.com/archive"],
        }
        assert client.post("/v1/events", json=event).status_code == 201
        if related:
            sibling = {**event, "slug": f"{slug}-other"}
            assert client.post("/v1/events", json=sibling).status_code == 201
        forecast = {
            "id": str(uuid4()),
            "mode": "live",
            "stage": "reviewed",
            "probability": 0.75,
            "as_of": datetime.now(UTC).isoformat(),
            "method": method,
            "rationale": "Recorded test estimate.",
            "run_id": str(uuid4()),
        }
        path = f"/v1/events/{slug}/forecasts"
        assert client.post(path, json=forecast).status_code == 201
        result = client.post(f"{path}/{forecast['id']}/calibration").json()
        assert result["report"]["reason"] == reason
        assert result["report"]["probability"] == 0.75
        assert result["forecast"] is None
        with ledger.connect() as conn:
            packet = conn.execute(
                "SELECT kestrel_agent.calibration_input(%s, %s) AS packet",
                (slug, forecast["id"]),
            ).fetchone()["packet"]
            assert packet["blocked_reason"] == reason
            assert packet["observations"] == []
            built = build_report(packet)
            args = (
                slug,
                forecast["id"],
                built["snapshot_token"],
                Jsonb(built["report"]),
                built["child_id"],
                built["rationale"],
            )
            sql = "SELECT kestrel_agent.record_calibration(%s, %s, %s, %s, %s, %s) AS audit"
            audit = conn.execute(sql, args).fetchone()["audit"]
            assert audit["report"]["reason"] == reason
            assert built["child_id"] is None
            child_id = str(uuid4())
            child = {**forecast, "id": child_id, "stage": "calibrated", "parent_id": forecast["id"]}
            with (
                pytest.raises(InvalidParameterValue, match="eligible reviewed parent"),
                conn.transaction(),
            ):
                conn.execute(
                    "INSERT INTO public.forecasts (event_slug, id, version, payload) VALUES (%s,%s,2,%s)",
                    (slug, child_id, Jsonb(child)),
                )
