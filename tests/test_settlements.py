import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from kestrel.api import create_app
from kestrel.ledger import Ledger
from kestrel.markets import Polymarket
from kestrel.settlements import SettlementQueue

MARKET_URL = "https://polymarket.com/event/fixture/one"
RULES = "Yes if official launch occurs before the deadline."
QUESTION = "Will the verification fixture launch before the deadline?"


@pytest.fixture
def market_session():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    market = {
        "conditionId": "0x" + "f" * 64,
        "question": QUESTION,
        "description": RULES,
        "outcomes": ["No", "Yes"],
        "clobTokenIds": ["2", "1"],
        "closed": False,
        "umaResolutionStatus": None,
        "outcomePrices": ["0.2", "0.8"],
    }

    def response(request):
        assert request.url.path == "/markets/slug/one"
        return httpx.Response(200, json=market)

    with (
        httpx.Client(transport=httpx.MockTransport(response)) as http,
        TestClient(
            create_app(dsn, "test-token", market_client=Polymarket(http)),
            headers={"Authorization": "Bearer test-token"},
        ) as client,
    ):
        yield client, market


def imported(client, deadline):
    slug = f"verify-{uuid4()}"
    response = client.post(
        "/v1/markets/import",
        json={
            "url": MARKET_URL,
            "slug": slug,
            "category": "testing",
            "group": slug,
            "deadline": deadline.isoformat(),
        },
    )
    assert response.status_code == 201, response.text
    return slug


def test_market_outcome_is_verified_without_using_its_close_time_as_effective_time(market_session):
    client, market = market_session
    now = datetime.now(UTC)
    slug = imported(client, now + timedelta(days=7))
    path = f"/v1/events/{slug}"
    verify = path + "/market-resolution-check"
    assert client.post(verify).json()["status"] == "provider_pending"
    market.update(
        closed=True,
        umaResolutionStatus="resolved",
        outcomePrices=["0.00000000000000000001", "0.99999999999999999999"],
    )
    assert client.post(verify).json()["status"] == "requires_review"
    market.update(outcomePrices=["0", "1"], description="Changed contract rules.")
    assert client.post(verify).json()["status"] == "requires_review"
    market.update(description=RULES, closedTime="2026-06-01 21:00:00+00")
    receipt = client.post(verify)
    assert receipt.status_code == 201
    assert receipt.json()["outcome"] == "yes"
    assert receipt.json()["provider_closed_at"].startswith("2026-06-01")
    assert client.get(path).json()["resolution"] is None

    queue = client.get("/v1/resolution-queue?markets_only=true&limit=100").json()
    item = next(row for row in queue if row["slug"] == slug)
    assert item["status"] == "verified"
    assert item["verification"]["outcome"] == "yes"

    settlement = {
        "effective_at": now.isoformat(),
        "rationale": "Official release notice at this time.",
        "source_url": "https://example.com/release",
    }
    confirmed = client.post(path + "/market-settlement", json=settlement)
    assert confirmed.status_code == 201, confirmed.text
    assert confirmed.json()["source_url"] == settlement["source_url"]
    assert datetime.fromisoformat(confirmed.json()["effective_at"]) == now
    assert client.post(path + "/market-settlement", json=settlement).status_code == 200
    assert all(row["slug"] != slug for row in client.get("/v1/resolution-queue").json())


def test_http_resolution_yes_must_precede_the_same_exclusive_deadline_as_agent_sql(market_session):
    client, _ = market_session
    deadline = datetime.now(UTC) - timedelta(minutes=10)
    slug = imported(client, deadline)
    path = f"/v1/events/{slug}/resolution"
    resolution = {
        "effective_at": deadline.isoformat(),
        "rationale": "Boundary case.",
        "source_url": "https://example.com/official",
    }
    assert client.put(path, json={**resolution, "outcome": "yes"}).status_code == 422
    assert client.put(path, json={**resolution, "outcome": "no"}).status_code == 201


def test_dashboard_shows_authenticated_resolution_queue(market_session):
    client, _ = market_session
    imported(client, datetime.now(UTC) + timedelta(days=7))
    assert client.get("/dashboard/resolutions", follow_redirects=False).status_code == 303
    client.post("/dashboard/login", data={"token": "test-token"})
    page = client.get("/dashboard/resolutions?markets_only=true")
    assert page.status_code == 200
    assert QUESTION in page.text and "market unchecked" in page.text


def test_market_round_records_an_outage_and_still_finishes(market_session):
    client, market = market_session
    pending = imported(client, datetime.now(UTC) + timedelta(days=7))
    outage = {"slug": None}

    def provider(request):
        if outage["slug"] and request.url.path == "/markets/slug/one":
            return httpx.Response(503)
        return httpx.Response(200, json=market)

    ledger = Ledger(os.environ["KESTREL_TEST_DATABASE_URL"])
    with httpx.Client(transport=httpx.MockTransport(provider)) as http:
        queue = SettlementQueue(ledger, Polymarket(http))
        first = client.get(f"/v1/followup-runs/{queue.check_round(100)}").json()
        outage["slug"] = pending
        second = client.get(f"/v1/followup-runs/{queue.check_round(100)}").json()

    for report, status in ((first, "no_change"), (second, "source_unavailable")):
        assert report["status"] == "finished"
        assert report["lane"] == "market-worker"
        assert pending in report["planned"]
        assert report["checked_count"] == report["planned_count"]
        check = next(row for row in report["checks"] if row["event_slug"] == pending)
        assert check["status"] == status
        assert check["sources"] == [MARKET_URL]
    assert second["source_failures"] == second["planned_count"]
    # A failed check never settles the market.
    assert client.get(f"/v1/events/{pending}").json()["resolution"] is None
