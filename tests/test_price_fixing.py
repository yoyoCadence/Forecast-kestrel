from datetime import datetime, timedelta

import httpx
import pytest

from kestrel.price_fixing import BINANCE_KLINES, compare_fixing, observe_binance_fixing

FIXING = datetime.fromisoformat("2026-12-14T17:00:00Z")
ROW = {
    "strike": "1400",
    "observation_at": FIXING.isoformat(),
    "settlement_feed": "https://www.binance.com/en/trade/ETH_USDT",
}


def observe(close, *, now=FIXING, time_shift=0):
    boundary = int(FIXING.timestamp()) * 1000

    def response(request):
        assert now >= FIXING
        assert str(request.url).split("?")[0] == BINANCE_KLINES
        assert request.url.params["symbol"] == "ETHUSDT"
        assert request.url.params["interval"] == "1m"
        assert int(request.url.params["startTime"]) == boundary - 60_000
        assert int(request.url.params["endTime"]) == boundary - 1
        candle = [boundary - 60_000 + time_shift, "1", "1", "1", close, "1",
                  boundary - 1 + time_shift, "1", 1, "1", "1", "0"]
        return httpx.Response(200, json=[candle])

    with httpx.Client(transport=httpx.MockTransport(response)) as http:
        return observe_binance_fixing(http, ROW, now=now)


@pytest.mark.parametrize(("price", "outcome"), [
    ("1400.00000000000000000001", "yes"),
    ("1400.00", "no"),
    ("1399.99", "no"),
])
def test_exact_strict_threshold_and_market_comparison(price, outcome):
    result = observe(price)
    assert result["status"] == "observed"
    assert result["close"] == price
    assert result["outcome"] == outcome
    assert compare_fixing(outcome, result)["comparison"] == "agrees"
    assert compare_fixing("void", result)["comparison"] == "differs"
    assert compare_fixing(None, result)["comparison"] == "awaiting_market"


def test_wrong_or_unfinished_candle_never_produces_an_outcome():
    assert observe("1401", time_shift=60_000)["status"] == "candle_unverified"
    assert observe("NaN")["status"] == "candle_unverified"
    upcoming = observe("1401", now=FIXING - timedelta(milliseconds=1))
    assert upcoming["status"] == "scheduled"
    assert "outcome" not in upcoming


def observe_raw(handler, *, row=ROW, now=FIXING):
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        return observe_binance_fixing(http, row, now=now)


def candle(close="1401", **changes):
    boundary = int(FIXING.timestamp()) * 1000
    row = [boundary - 60_000, "1", "1", "1", close, "1", boundary - 1, "1", 1, "1", "1", "0"]
    for index, value in changes.items():
        row[int(index[1:])] = value
    return row


def never_called(request):
    raise AssertionError("no request expected")


@pytest.mark.parametrize("feed", [
    "http://www.binance.com/en/trade/ETH_USDT",
    "https://binance.com/en/trade/ETH_USDT",
    "https://www.binance.com.evil.example/en/trade/ETH_USDT",
    "https://www.binance.com/en/trade/ETHUSDT",
    "https://www.binance.com/en/trade/eth_usdt",
    "https://www.binance.com/en/futures/ETH_USDT",
])
def test_only_binance_spot_trade_pages_are_supported(feed):
    assert observe_raw(never_called, row=dict(ROW, settlement_feed=feed)) == {"status": "unsupported_feed"}


def test_a_fixing_off_the_minute_is_refused():
    with pytest.raises(ValueError, match="whole minute"):
        observe_raw(never_called, row=dict(ROW, observation_at="2026-12-14T17:00:30Z"))


@pytest.mark.parametrize("handler", [
    lambda request: httpx.Response(503),
    lambda request: httpx.Response(200, content=b"not json"),
    lambda request: (_ for _ in ()).throw(httpx.ConnectError("down", request=request)),
])
def test_provider_errors_are_unavailable_not_an_outcome(handler):
    result = observe_raw(handler)
    assert result["status"] == "provider_unavailable"
    assert "outcome" not in result
    assert result["source_url"].startswith(BINANCE_KLINES)


@pytest.mark.parametrize("payload", [
    {"rows": []},
    [],
    [candle(), candle()],
    ["not a candle"],
    [candle()[:11]],
    [candle(c0=int(FIXING.timestamp()) * 1000)],
    [candle(c4=1401)],
    [candle("abc")],
    [candle("Infinity")],
    [candle("0")],
    [candle("-5")],
])
def test_odd_candles_stay_unverified(payload):
    result = observe_raw(lambda request: httpx.Response(200, json=payload))
    assert result["status"] == "candle_unverified"
    assert "outcome" not in result


def test_comparison_passes_through_anything_not_observed():
    for fixing in ({"status": "scheduled"}, {"status": "candle_unverified"}, {"status": "unsupported_feed"}):
        assert compare_fixing("yes", fixing) == fixing
