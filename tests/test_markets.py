from datetime import UTC, datetime

import httpx
import pytest

from kestrel.ledger import LedgerError
from kestrel.markets import Polymarket, market_slug, parse_provider_close


def provider(payload, status=200):
    def respond(request):
        assert request.url.path == "/public-search"
        return httpx.Response(status, json=payload)

    return Polymarket(httpx.Client(transport=httpx.MockTransport(respond)))


def market(slug, **changes):
    return {"slug": slug, "question": f"Will {slug} happen?", "active": True, "closed": False,
            "endDate": "2027-01-01T00:00:00Z", **changes}


def test_discover_lists_open_markets_up_to_the_limit():
    payload = {"events": [
        {"slug": "election", "markets": [
            market("a"), market("closed", closed=True), market("inactive", active=False),
            market("", question="No slug"), market("b"),
        ]},
        {"slug": "other", "markets": [market("c")]},
    ]}
    found = provider(payload).discover("vote", 2)
    assert [row["url"] for row in found] == [
        "https://polymarket.com/event/election/a",
        "https://polymarket.com/event/election/b",
    ]
    assert found[0] == {
        "question": "Will a happen?", "event_slug": "election",
        "url": "https://polymarket.com/event/election/a",
        "provider_end_at": "2027-01-01T00:00:00Z",
    }


@pytest.mark.parametrize("payload", [{}, {"events": None}, {"events": []}])
def test_discover_with_no_events_finds_nothing(payload):
    assert provider(payload).discover("vote", 5) == []


def test_discover_skips_malformed_events_and_markets():
    payload = {"events": [
        "not an event", {"slug": "empty", "markets": None},
        {"slug": "odd", "markets": "nope"}, {"slug": "mixed", "markets": [None, 7, market("ok")]},
    ]}
    assert [row["url"] for row in provider(payload).discover("vote", 5)] == [
        "https://polymarket.com/event/mixed/ok"
    ]


@pytest.mark.parametrize("payload", [[], "text", {"events": "nope"}, {"events": {"slug": "x"}}])
def test_discover_treats_malformed_payloads_as_unavailable(payload):
    with pytest.raises(LedgerError) as error:
        provider(payload).discover("vote", 5)
    assert error.value.status == 502


def test_discover_reports_provider_errors_as_unavailable():
    with pytest.raises(LedgerError) as error:
        provider({"events": []}, status=503).discover("vote", 5)
    assert error.value.status == 502


@pytest.mark.parametrize(
    "url, slug",
    [
        ("https://polymarket.com/event/election/winner", "winner"),
        ("https://www.polymarket.com/event/election", "election"),
        ("https://polymarket.com/market/winner", "winner"),
        ("https://polymarket.com/event/election?marketSlug=runner-up", "runner-up"),
    ],
)
def test_market_slug_accepts_polymarket_urls(url, slug):
    assert market_slug(url) == slug


@pytest.mark.parametrize(
    "url",
    [
        "http://polymarket.com/event/election",
        "https://polymarket.example/event/election",
        "https://polymarket.com/profile/election",
        "https://polymarket.com/event",
        "https://polymarket.com/event/a/b/c",
        "https://polymarket.com/event/Election",
        "https://polymarket.com/event/election?marketSlug=../x",
    ],
)
def test_market_slug_rejects_other_urls(url):
    with pytest.raises(LedgerError) as error:
        market_slug(url)
    assert error.value.status == 422


def test_parse_provider_close():
    assert parse_provider_close("2026-06-01 21:00:00+00") == datetime(2026, 6, 1, 21, tzinfo=UTC)
    assert parse_provider_close("2026-06-01T23:00:00+02:00") == datetime(2026, 6, 1, 21, tzinfo=UTC)
    for value in ("2026-06-01 21:00:00", "not a date", None, 1767225600):
        assert parse_provider_close(value) is None
