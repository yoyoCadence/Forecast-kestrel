import json
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from kestrel.api import create_app
from kestrel.evaluation import paper_fill
from kestrel.markets import Polymarket
from kestrel.models import MarketQuote, PaperSpec
from kestrel.monitor import feed_items


def test_rss_ignores_unrelated_and_undated_entries():
    now = datetime(2026, 12, 9, tzinfo=UTC)
    rss = b"""<rss><channel>
      <item><title>Portal announcement</title><link>https://example.test/one</link>
        <pubDate>Tue, 08 Dec 2026 12:00:00 +0000</pubDate></item>
      <item><title>Other game</title><link>https://example.test/two</link>
        <pubDate>Tue, 08 Dec 2026 12:00:00 +0000</pubDate></item>
      <item><title>Portal undated</title><link>https://example.test/three</link></item>
    </channel></rss>"""
    found = list(feed_items(rss, ["portal"], now))
    assert [item.title for item in found] == ["Portal announcement"]
    assert found == list(feed_items(rss, ["portal"], now))


def test_atom_uses_article_link_when_an_enclosure_turns_up_last():
    now = datetime(2026, 12, 9, tzinfo=UTC)
    atom = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
      <title>Portal announcement</title><updated>2026-12-08T12:00:00Z</updated>
      <link rel="alternate" href="https://example.test/article"/>
      <link rel="enclosure" href="https://example.test/video"/>
    </entry></feed>"""
    found = list(feed_items(atom, ["portal"], now))
    assert str(found[0].url) == "https://example.test/article"


def test_paper_fill_respects_depth_and_fees():
    snapshot = MarketQuote(
        observed_at=datetime.now(UTC),
        yes={"bids": [], "asks": [{"price": 0.2, "size": 2}, {"price": 0.4, "size": 4}]},
        no={"bids": [], "asks": [{"price": 0.85, "size": 10}]},
    )
    result = paper_fill(snapshot, 0.44, PaperSpec(shares=4, fee_bps=500, min_edge=0.03), "yes")
    assert result["fill"]["shares"] == 2
    assert result["fill"]["cost"] == pytest.approx(0.42)
    assert result["fill"]["settled_pnl"] == pytest.approx(1.58)


def test_historical_pair_is_correctly_scored():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL to run PostgreSQL integration tests")

    cutoff = datetime(2026, 11, 15, 5, tzinfo=UTC)
    end = cutoff + timedelta(days=16)
    market_calls = []

    def response(request):
        if request.url.host == "data-api.polymarket.com":
            market_calls.append(request.url)
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"timestamp": int(cutoff.timestamp()) + 1, "price": 0.99},
                        {"timestamp": int(cutoff.timestamp()) - 60, "price": 0.6},
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "conditionId": "0x" + "1" * 64,
                "question": "Will the game release?",
                "description": "Official public release qualifies.",
                "outcomes": ["Yes", "No"],
                "clobTokenIds": ["1", "2"],
                "closed": True,
                "umaResolutionStatus": "resolved",
                "outcomePrices": json.dumps(["1", "0"]),
            },
        )

    with httpx.Client(transport=httpx.MockTransport(response)) as market_http:
        app = create_app(dsn, "test-token", market_client=Polymarket(market_http))
        with TestClient(app, headers={"Authorization": "Bearer test-token"}) as http:
            slug = f"backtest-{uuid4()}"
            assert (
                http.post(
                    "/v1/markets/import",
                    json={
                        "url": "https://polymarket.com/event/test/settled",
                        "slug": slug,
                        "category": "replay-test",
                        "group": slug,
                        "deadline": end.isoformat(),
                    },
                ).status_code
                == 201
            )
            path = f"/v1/events/{slug}"
            replay = {"id": str(uuid4()), "as_of": cutoff.isoformat()}
            market = http.post(path + "/market-replay", json=replay)
            assert market.status_code == 201
            assert market.json()["probability"] == 0.6
            assert http.post(path + "/market-replay", json=replay).status_code == 200
            assert len(market_calls) == 1
            assert (
                http.post(
                    path + "/market-settlement",
                    json={
                        "effective_at": (cutoff + timedelta(days=4)).isoformat(),
                        "rationale": "The game was publicly released on the documented date.",
                    },
                ).status_code
                == 201
            )
            assert (
                http.post(
                    path + "/forecasts",
                    json={
                        **replay,
                        "id": str(uuid4()),
                        "probability": 0.8,
                        "stage": "reviewed",
                        "mode": "replay",
                        "method": "fixture",
                        "rationale": "Illustrative comparison.",
                    },
                ).status_code
                == 201
            )
            assert http.get(path + "/scores").json()[0]["brier"] == pytest.approx(0.16)
            review = http.get("/v1/evaluation?mode=replay&horizon_hours=384").json()
            paired = next(
                row
                for row in review["comparisons"]
                if row["stage"] == "reviewed" and row["slice"] == "category:replay-test"
            )
            assert paired["groups"] == 1
            assert paired["brier_gain"] == pytest.approx(0.12)
            live = http.get("/v1/evaluation?mode=live&horizon_hours=384").json()
            assert all(row["groups"] == 0 for row in live["comparisons"])
