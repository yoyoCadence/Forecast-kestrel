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
