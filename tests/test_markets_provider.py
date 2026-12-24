"""Polymarket provider paths: market lookup, import, order books and price history."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest

from kestrel.ledger import LedgerError
from kestrel.markets import Polymarket
from kestrel.models import Event, MarketImport

CONDITION = "0x" + "ab" * 32
URL = "https://polymarket.com/event/rain/rain-tomorrow"
DEADLINE = datetime(2027, 1, 1, tzinfo=UTC)


def routed(routes):
    """routes: path -> (status, json) or a callable taking the request."""
    def respond(request):
        route = routes.get(request.url.path)
        if route is None:
            return httpx.Response(404)
        if callable(route):
            return route(request)
        status, body = route
        return httpx.Response(status, json=body)

    return Polymarket(httpx.Client(transport=httpx.MockTransport(respond)))


def gamma_market(**changes):
    return {"question": "Will it rain?", "description": "Resolves Yes if it rains.",
            "outcomes": '["Yes", "No"]', "clobTokenIds": '["111", "222"]', "conditionId": CONDITION, **changes}


def spec():
    return MarketImport(url=URL, slug="rain", category="weather", group="rain", deadline=DEADLINE)


def event(**changes):
    return Event(slug="rain", question="Will it rain?", rules="Resolves Yes if it rains.", deadline=DEADLINE,
                 resolution_sources=[URL], category="weather", group="rain", market_url=URL,
                 market_condition_id=CONDITION, market_yes_token="111", market_no_token="222", **changes)


def test_import_reads_the_market_and_maps_tokens_by_outcome():
    provider = routed({"/markets/slug/rain-tomorrow": (200, gamma_market(outcomes='["No", "Yes"]'))})
    imported = provider.import_event(spec())
    assert imported.market_condition_id == CONDITION
    assert (imported.market_yes_token, imported.market_no_token) == ("222", "111")


def test_import_falls_back_to_a_single_market_event():
    provider = routed({"/events/slug/rain-tomorrow": (200, {"markets": [gamma_market()]})})
    assert provider.import_event(spec()).market_yes_token == "111"


@pytest.mark.parametrize("payload", [
    {"markets": [gamma_market(), gamma_market()]},
    {"markets": []},
    {"markets": None},
    {"markets": "not a list"},
    ["not an object"],
])
def test_an_event_without_exactly_one_market_needs_a_market_url(payload):
    provider = routed({"/events/slug/rain-tomorrow": (200, payload)})
    with pytest.raises(LedgerError) as err:
        provider.import_event(spec())
    assert err.value.status == 422


@pytest.mark.parametrize("changes", [
    {"outcomes": '["Yes", "No", "Maybe"]'},
    {"clobTokenIds": '["111", "111"]'},
    {"clobTokenIds": '["111", "two"]'},
    {"conditionId": "0x1234"},
    {"conditionId": None},
    {"outcomes": "{}"},
])
def test_markets_without_verifiable_binary_rules_are_refused(changes):
    provider = routed({"/markets/slug/rain-tomorrow": (200, gamma_market(**changes))})
    with pytest.raises(LedgerError) as err:
        provider.import_event(spec())
    assert err.value.status == 422


def book_route(books):
    def respond(request):
        token = request.url.params["token_id"]
        status, body = books[token]
        return httpx.Response(status, json=body)
    return respond


def test_quote_reads_both_books_and_treats_a_missing_book_as_empty():
    provider = routed({"/book": book_route({
        "111": (200, {"asset_id": "111", "bids": [{"price": "0.4", "size": "10"}], "asks": [{"price": "0.5", "size": "5"}]}),
        "222": (404, {}),
    })})
    quote = provider.quote(event())
    assert quote.yes.bids[0].price == 0.4
    assert quote.no.bids == quote.no.asks == []


@pytest.mark.parametrize(("body", "message"), [
    ({"asset_id": "999", "bids": [], "asks": []}, "did not match"),
    (["not an object"], "did not match"),
    ({"asset_id": "111", "bids": []}, "invalid order book"),
    ({"asset_id": "111", "bids": [{"price": "1.5", "size": "1"}], "asks": []}, "invalid order book"),
])
def test_quote_refuses_a_book_for_another_token_or_a_malformed_one(body, message):
    provider = routed({"/book": book_route({"111": (200, body), "222": (404, {})})})
    with pytest.raises(LedgerError, match=message) as err:
        provider.quote(event())
    assert err.value.status == 502


CUTOFF = datetime(2026, 12, 20, 12, tzinfo=UTC)


def history(rows):
    return routed({"/v2/prices-history": (200, {"data": rows})})


def stamp(delta):
    return int((CUTOFF + delta).timestamp())


def test_historical_price_takes_the_latest_point_within_a_day_before_the_cutoff():
    provider = history([
        {"timestamp": stamp(-timedelta(hours=2)), "price": 0.4},
        {"timestamp": stamp(-timedelta(minutes=5)), "price": 0.45},
        {"timestamp": stamp(timedelta(minutes=1)), "price": 0.9},     # after the cut-off
        {"timestamp": stamp(-timedelta(days=2)), "price": 0.1},       # too old
        {"timestamp": stamp(-timedelta(minutes=1)), "price": 1.5},    # not a probability
    ])
    when, price = provider.historical_price(event(), CUTOFF)
    assert (when, price) == (CUTOFF - timedelta(minutes=5), 0.45)


def test_historical_price_without_an_eligible_point_is_not_found():
    with pytest.raises(LedgerError) as err:
        history([{"timestamp": stamp(-timedelta(days=3)), "price": 0.4}]).historical_price(event(), CUTOFF)
    assert err.value.status == 404


@pytest.mark.parametrize("payload", [
    {"rows": []},
    {"data": [{"timestamp": "soon", "price": 0.4}]},
    {"data": [{"timestamp": 10 ** 20, "price": 0.4}]},
    {"data": [{"price": 0.4}]},
    {"data": None},
])
def test_malformed_price_history_is_a_provider_error(payload):
    provider = routed({"/v2/prices-history": (200, payload)})
    with pytest.raises(LedgerError) as err:
        provider.historical_price(event(), CUTOFF)
    assert err.value.status == 502


def resolved(**changes):
    return gamma_market(**{"closed": True, "umaResolutionStatus": "resolved", "outcomePrices": '["1", "0"]',
                           "closedTime": "2026-12-21T00:00:00Z", **changes})


@pytest.mark.parametrize(("market", "status"), [
    (resolved(), "verified"),
    (resolved(outcomePrices='["0", "1"]'), "verified"),
    (resolved(closed=False), "provider_pending"),
    (resolved(umaResolutionStatus="proposed"), "provider_pending"),
    (resolved(conditionId="0x" + "cd" * 32), "requires_review"),
    (resolved(description="Changed rules."), "requires_review"),
    (resolved(outcomePrices='["0.5", "0.5"]'), "requires_review"),
    (resolved(outcomePrices="nonsense"), "requires_review"),
    (resolved(closed="yes"), "provider_unavailable"),
])
def test_resolution_check_only_verifies_a_final_binary_payout_of_the_frozen_contract(market, status):
    check = routed({"/markets/slug/rain-tomorrow": (200, market)}).resolution_check(event())
    assert check.status == status
    assert check.condition_id == CONDITION


def test_resolution_check_reports_provider_errors_and_outcome_raises_for_unverified():
    down = routed({"/markets/slug/rain-tomorrow": (503, {})})
    assert down.resolution_check(event()).status == "provider_unavailable"
    with pytest.raises(LedgerError) as err:
        down.outcome(event())
    assert err.value.status == 502
    pending = routed({"/markets/slug/rain-tomorrow": (200, resolved(closed=False))})
    with pytest.raises(LedgerError) as err:
        pending.outcome(event())
    assert err.value.status == 409
    assert routed({"/markets/slug/rain-tomorrow": (200, resolved())}).outcome(event()) == "yes"
