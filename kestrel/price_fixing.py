"""Observe exact Binance spot candles specified by archived price contracts."""

import re
from datetime import UTC
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

import httpx

from .cohort_scoring import timestamp

BINANCE_KLINES = "https://data-api.binance.vision/api/v3/klines"
MINUTE_MS = 60_000


def observe_binance_fixing(http, row, *, now):
    feed = urlsplit(row["settlement_feed"])
    pair = re.fullmatch(r"/en/trade/([A-Z0-9]{2,15})_([A-Z0-9]{2,15})", feed.path)
    if feed.scheme != "https" or feed.netloc != "www.binance.com" or not pair:
        return {"status": "unsupported_feed"}

    fixing = timestamp(row["observation_at"]).astimezone(UTC)
    if fixing.second or fixing.microsecond:
        raise ValueError("Binance minute fixing must fall on a whole minute")
    result = {
        "fixing_at": fixing.isoformat(), "strike": row["strike"], "pair": "/".join(pair.groups()),
    }
    if now < fixing:
        return dict(result, status="scheduled")

    boundary_ms = int(fixing.timestamp()) * 1000
    opening_ms = boundary_ms - MINUTE_MS
    closing_ms = boundary_ms - 1
    request = http.build_request("GET", BINANCE_KLINES, params={
        "symbol": "".join(pair.groups()), "interval": "1m",
        "startTime": opening_ms, "endTime": closing_ms, "limit": 1,
    })
    result["source_url"] = str(request.url)
    try:
        response = http.send(request)
        response.raise_for_status()
        rows = response.json()
    except (httpx.HTTPError, ValueError):
        return dict(result, status="provider_unavailable")

    if not isinstance(rows, list) or len(rows) != 1:
        return dict(result, status="candle_unverified")
    candle = rows[0]
    if (
        not isinstance(candle, list) or len(candle) != 12
        or candle[0] != opening_ms or candle[6] != closing_ms
        or not isinstance(candle[4], str)
    ):
        return dict(result, status="candle_unverified")
    try:
        close = Decimal(candle[4])
    except InvalidOperation:
        return dict(result, status="candle_unverified")
    if not close.is_finite() or close <= 0:
        return dict(result, status="candle_unverified")

    return dict(result, status="observed", close=candle[4],
                outcome="yes" if close > Decimal(row["strike"]) else "no")


def compare_fixing(market_outcome, fixing):
    if fixing["status"] != "observed":
        return fixing
    if market_outcome is None:
        return dict(fixing, comparison="awaiting_market")
    return dict(fixing, comparison="agrees" if market_outcome == fixing["outcome"] else "differs")
