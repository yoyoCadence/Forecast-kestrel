from collections import defaultdict
from datetime import datetime, timedelta
from statistics import fmean

from .models import MarketQuote, PaperSpec

COMPARED_STAGES = ("blind", "reviewed", "combined")


def evaluate(ledger, mode, horizon_hours, window_hours):
    with ledger.connect() as conn:
        rows = conn.execute(
            """
            SELECT e.slug, e.payload AS event, r.payload AS resolution, f.payload AS forecast,
                   f.recorded_at, f.version
              FROM events e
              JOIN resolutions r ON r.event_slug = e.slug
              JOIN forecasts f ON f.event_slug = e.slug
             WHERE f.payload->>'mode' = %s AND r.payload->>'outcome' IN ('yes', 'no')
             ORDER BY e.slug, f.version
        """,
            (mode,),
        ).fetchall()
    rounds = defaultdict(dict)
    events = {}
    targets = {}
    for row in rows:
        forecast = row["forecast"]
        stage = forecast["stage"]
        if stage not in (*COMPARED_STAGES, "market"):
            continue
        as_of = datetime.fromisoformat(forecast["as_of"])
        deadline = datetime.fromisoformat(row["event"]["deadline"])
        outcome_at = datetime.fromisoformat(row["resolution"]["effective_at"])
        cutoff = deadline - timedelta(hours=horizon_hours)
        if outcome_at <= cutoff or not cutoff - timedelta(hours=window_hours) <= as_of <= cutoff:
            continue
        if mode == "live" and row["recorded_at"] > cutoff:
            continue
        slug = row["slug"]
        target = int(row["resolution"]["outcome"] == "yes")
        events[slug] = row["event"]
        targets[slug] = target
        control = forecast.get("run_id") or forecast["as_of"]
        rounds[slug, as_of, control][stage] = forecast["probability"]
    pairs = {stage: {} for stage in COMPARED_STAGES}
    for (slug, as_of, control), levels in sorted(rounds.items()):
        if "market" not in levels:
            continue
        for stage in COMPARED_STAGES:
            if stage in levels:
                pairs[stage][slug] = {
                    "market": levels["market"],
                    "model": levels[stage],
                    "target": targets[slug],
                }

    results = []
    for stage, by_event in pairs.items():
        slices = {"all": by_event}
        for slug, pair in by_event.items():
            category = f"category:{events[slug]['category']}"
            slices.setdefault(category, {})[slug] = pair
        for category, sample in slices.items():
            groups = defaultdict(list)
            for slug, pair in sample.items():
                groups[events[slug]["group"]].append(pair)
            market = [
                fmean((pair["market"] - pair["target"]) ** 2 for pair in items)
                for items in groups.values()
            ]
            model = [
                fmean((pair["model"] - pair["target"]) ** 2 for pair in items)
                for items in groups.values()
            ]
            baseline = fmean(market) if market else None
            forecast_loss = fmean(model) if model else None
            results.append(
                {
                    "stage": stage,
                    "slice": category,
                    "events": len(sample),
                    "groups": len(groups),
                    "market_brier": baseline,
                    "model_brier": forecast_loss,
                    "brier_gain": baseline - forecast_loss if market else None,
                }
            )
    return {
        "mode": mode,
        "horizon_hours": horizon_hours,
        "window_hours": window_hours,
        "comparisons": results,
        "calibration": [
            {
                "stage": stage,
                "forecaster": forecaster,
                "bins": calibration(sample, forecaster, events),
            }
            for stage, sample in pairs.items()
            for forecaster in ("market", "model")
        ],
    }


def calibration(sample, forecaster, events):
    buckets = defaultdict(lambda: defaultdict(list))
    for slug, row in sample.items():
        bucket = min(int(row[forecaster] * 5), 4)
        buckets[bucket][events[slug]["group"]].append(row)
    return [
        {
            "range_low": bucket / 5,
            "range_high": (bucket + 1) / 5,
            "events": sum(len(items) for items in groups.values()),
            "groups": len(groups),
            "mean_probability": fmean(
                fmean(i[forecaster] for i in items) for items in groups.values()
            ),
            "observed_frequency": fmean(
                fmean(i["target"] for i in items) for items in groups.values()
            ),
        }
        for bucket, groups in sorted(buckets.items())
    ]


def paper_fill(quote: MarketQuote, probability: float, spec: PaperSpec, outcome=None):
    choices = []
    fees = spec.fee_bps / 10000
    for side, chance, book in (("yes", probability, quote.yes), ("no", 1 - probability, quote.no)):
        shares = cost = 0.0
        for level in sorted(book.asks, key=lambda level: level.price):
            unit_cost = level.price * (1 + fees)
            if chance - unit_cost <= spec.min_edge:
                break
            filled = min(level.size, spec.shares - shares)
            shares += filled
            cost += filled * unit_cost
            if shares >= spec.shares:
                break
        if shares:
            choices.append(
                {
                    "side": side,
                    "shares": shares,
                    "cost": cost,
                    "expected_pnl": chance * shares - cost,
                    "settled_pnl": shares * int(outcome == side) - cost
                    if outcome in ("yes", "no")
                    else None,
                }
            )
    fill = max(choices, key=lambda item: item["expected_pnl"], default=None)
    return {"quote_at": quote.observed_at, "fee_bps": spec.fee_bps, "fill": fill}
