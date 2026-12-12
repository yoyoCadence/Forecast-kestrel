import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kestrel.api import create_app
from kestrel.ledger import bayes


@pytest.fixture
def client():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL to run PostgreSQL integration tests")
    with TestClient(create_app(dsn, "test-token")) as http:
        http.headers["Authorization"] = "Bearer test-token"
        yield http


def event_payload():
    slug = f"release-{uuid4()}"
    return {
        "slug": slug,
        "question": "Will the product release by the deadline?",
        "deadline": (datetime.now(UTC) + timedelta(days=60)).isoformat(),
        "rules": "Count first availability on the official store. Announcements do not qualify.",
        "resolution_sources": ["https://example.com/store"],
        "category": "hardware",
        "group": slug,
    }


def forecast_payload(**changes):
    return {
        "id": str(uuid4()),
        "stage": "blind",
        "as_of": datetime.now(UTC).isoformat(),
        "method": "reference class v1",
        "rationale": "Historical reports show 43% of comparable events occurred.",
        "probability": 0.43,
        **changes,
    }


def test_bayes():
    assert bayes(0.43, 2) == pytest.approx(0.6013986014)
    assert bayes(0.43, 1) == pytest.approx(0.43)
    assert bayes(0.99, 1e308) == 1
    assert bayes(0, 42) == 0


def test_auth(client):
    assert client.get("/health", headers={"Authorization": ""}).json() == {"status": "ok"}
    assert client.get("/v1/events", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert "Event" in client.get("/openapi.json").json()["components"]["schemas"]


def test_record_update_and_resolve(client):
    event = event_payload()
    assert client.post("/v1/events", json=event).status_code == 201
    assert client.post("/v1/events", json=event).status_code == 200
    assert client.post("/v1/events", json={**event, "question": "Different?"}).status_code == 409
    base = "/v1/events/" + event["slug"]
    blind = forecast_payload()
    assert client.post(base + "/forecasts", json=blind).json()["version"] == 1
    evidence = {
        "id": str(uuid4()),
        "url": "https://example.com/report",
        "title": "A new source",
        "summary": "A verified hardware classification was published.",
        "source_cluster": "classification",
        "available_at": datetime.now(UTC).isoformat(),
    }
    assert client.post(base + "/evidence", json=evidence).status_code == 201
    revised = forecast_payload(
        parent_id=blind["id"],
        stage="reviewed",
        evidence_ids=[evidence["id"]],
        probability=bayes(0.43, 2),
        likelihood_ratio=2,
    )
    bad = {**revised, "probability": 0.9}
    assert client.post(base + "/forecasts", json=bad).status_code == 422
    assert client.post(base + "/forecasts", json=revised).json()["version"] == 2
    assert client.post(base + "/forecasts", json=revised).status_code == 200
    duplicate_update = forecast_payload(
        parent_id=revised["id"],
        evidence_ids=[evidence["id"]],
        probability=bayes(revised["probability"], 2),
        likelihood_ratio=2,
    )
    assert client.post(base + "/forecasts", json=duplicate_update).status_code == 422
    resolution = {
        "outcome": "yes",
        "source_url": "https://example.com/store",
        "rationale": "The product is now available.",
        "effective_at": datetime.now(UTC).isoformat(),
    }
    assert client.put(base + "/resolution", json={**resolution, "outcome": "no"}).status_code == 422
    assert client.put(base + "/resolution", json=resolution).status_code == 201
    assert client.put(base + "/resolution", json=resolution).status_code == 200
    assert client.post(base + "/forecasts", json=forecast_payload()).status_code == 409
    timeline = client.get(base).json()
    assert len(timeline["evidence"]) == 1
    assert [item["version"] for item in timeline["forecasts"]] == [1, 2]
    scores = client.get(base + "/scores").json()
    assert [item["brier"] for item in scores] == pytest.approx(
        [(1 - 0.43) ** 2, (1 - revised["probability"]) ** 2]
    )


def test_early_resolution_excludes_late_and_keeps_replay_separate(client):
    event = event_payload()
    assert client.post("/v1/events", json=event).status_code == 201
    base = f"/v1/events/{event['slug']}"
    effective = datetime.now(UTC) - timedelta(days=1)
    as_of = (effective - timedelta(days=1)).isoformat()
    live = forecast_payload(as_of=as_of)
    assert client.post(base + "/forecasts", json=live).status_code == 201
    assert (
        client.put(
            base + "/resolution",
            json={
                "outcome": "yes",
                "source_url": "https://example.com/store",
                "effective_at": effective.isoformat(),
                "rationale": "Late record of yesterday's launch.",
            },
        ).status_code
        == 201
    )
    source_id = str(uuid4())
    assert (
        client.post(
            base + "/evidence",
            json={
                "id": source_id,
                "url": "https://example.com/archives",
                "title": "Archived source",
                "summary": "Dated evidence recovered after settlement.",
                "source_cluster": "archives",
                "available_at": as_of,
            },
        ).status_code
        == 201
    )
    replay = forecast_payload(mode="replay", as_of=as_of, evidence_ids=[source_id])
    assert client.post(base + "/forecasts", json=replay).status_code == 201
    assert [item["mode"] for item in client.get(base + "/scores").json()] == ["replay"]


def test_concurrent_updates_get_unique_versions(client):
    event = event_payload()
    assert client.post("/v1/events", json=event).status_code == 201
    path = f"/v1/events/{event['slug']}/forecasts"
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: client.post(path, json=forecast_payload()), range(4)))
    assert sorted(response.json()["version"] for response in responses) == [1, 2, 3, 4]


def test_dashboard_requires_login_and_escapes_user_data(client):
    event = event_payload()
    event["question"] = "Will <script>materialize</script>?"
    assert client.post("/v1/events", json=event).status_code == 201
    path = f"/dashboard/events/{event['slug']}"
    assert client.get(path, follow_redirects=False).status_code == 303
    bad_login = client.post("/dashboard/login", data={"token": "wrong"})
    assert bad_login.status_code == 401
    signed_in = client.post(
        "/dashboard/login", data={"token": "test-token"}, follow_redirects=False
    )
    assert signed_in.status_code == 303
    cookie = signed_in.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert "test-token" not in cookie
    page = client.get(path)
    assert page.status_code == 200
    assert "&lt;script&gt;materialize&lt;/script&gt;" in page.text
    assert page.headers["cache-control"] == "no-store"
    assert client.get("/dashboard/static/workspace.css").is_success
    assert client.get("/dashboard/evaluation?mode=replay").is_success
    client.post("/dashboard/logout")
    assert client.get(path, follow_redirects=False).status_code == 303


def test_settlement_uses_earliest_observation_for_scoring(client):
    event = event_payload()
    known = datetime.now(UTC) - timedelta(minutes=1)
    event["deadline"] = (datetime.now(UTC) + timedelta(minutes=2)).isoformat()
    assert client.post("/v1/events", json=event).status_code == 201
    path = "/v1/events/" + event["slug"]
    forecast = forecast_payload(as_of=(known - timedelta(seconds=10)).isoformat())
    assert client.post(path + "/forecasts", json=forecast).status_code == 201
    payload = {
        "outcome": "yes",
        "effective_at": datetime.now(UTC).isoformat(),
        "observed_at": known.isoformat(),
        "source_url": "https://example.com/store",
        "rationale": "Retail availability preceded confirmation.",
    }
    bad = {**payload, "observed_at": event["deadline"]}
    assert client.put(path + "/resolution", json=bad).status_code == 422
    assert client.put(path + "/resolution", json=payload).status_code == 201
    assert client.put(path + "/resolution", json=payload).status_code == 200
    assert client.get(path + "/scores").json() == []


def test_followup_audit_distinguishes_interruption_partial_and_source_failure(client):
    import psycopg
    from psycopg.types.json import Jsonb

    run = uuid4()
    events = [event_payload(), event_payload()]
    events[0]["deadline"] = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    for event in events:
        assert client.post("/v1/events", json=event).status_code == 201
    slugs = [event["slug"] for event in events]
    endpoint = f"/v1/followup-runs/{run}"
    dsn = os.environ["KESTREL_TEST_DATABASE_URL"]
    with psycopg.connect(dsn) as conn:
        conn.execute("SELECT kestrel_agent.start_followup(%s,'daily',%s)", (run, slugs))
    report = client.get(endpoint).json()
    assert report["status"] == "unfinished"
    assert report["overdue_at_start"] == [slugs[0]]
    receipt = Jsonb(
        {
            "status": "source_unavailable",
            "sources": ["https://example.com/store"],
            "note": "The source returned no usable response.",
        }
    )
    with psycopg.connect(dsn) as conn:
        args = (run, slugs[0], receipt)
        record = "SELECT kestrel_agent.record_followup(%s,%s,%s)"
        first = conn.execute(record, args).fetchone()
        assert conn.execute(record, args).fetchone() == first
        conn.execute("SELECT kestrel_agent.finish_followup(%s)", (run,))
    report = client.get(endpoint).json()
    assert report["status"] == "partial"
    assert report["checked_count"] == report["source_failures"] == 1
    assert report["checks"][0]["status"] == "source_unavailable"
    with (
        pytest.raises(psycopg.errors.InvalidParameterValue, match="has finished"),
        psycopg.connect(dsn) as conn,
    ):
        conn.execute(record, (run, slugs[1], receipt))
