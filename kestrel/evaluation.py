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
        "learning": evaluate_learning(rows, mode, horizon_hours, window_hours),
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


def evaluate_learning(rows, mode, horizon_hours, window_hours):
    """Score custom and market events, and the actual deployed calibration policy.

    For each event/method, choose the latest eligible raw forecast, pair only its
    own calibrated child, and give each event group equal weight. A missing child
    leaves the raw probability unchanged, so the policy is scored on all events,
    not just selected cases where the gate activated.
    """
    raw = {}
    children = {}
    if mode != "live":
        return []
    for row in rows:
        forecast = row["forecast"]
        as_of = datetime.fromisoformat(forecast["as_of"])
        cutoff = datetime.fromisoformat(row["event"]["deadline"]) - timedelta(hours=horizon_hours)
        effective_at = datetime.fromisoformat(row["resolution"]["effective_at"])
        if not cutoff - timedelta(hours=window_hours) <= as_of <= cutoff < effective_at:
            continue
        if not as_of <= row["recorded_at"] <= cutoff:
            continue
        if forecast["stage"] == "reviewed":
            key = (row["slug"], forecast["method"])
            current = raw.get(key)
            if current is None or (as_of, row["version"]) > (
                datetime.fromisoformat(current["forecast"]["as_of"]), current["version"]
            ):
                raw[key] = row
        elif forecast["stage"] == "calibrated" and forecast.get("parent_id"):
            children[(row["slug"], forecast["parent_id"])] = row
    slices = defaultdict(lambda: defaultdict(list))
    for (slug, method), row in raw.items():
        forecast = row["forecast"]
        group = row["event"]["group"]
        target = int(row["resolution"]["outcome"] == "yes")
        probability = forecast["probability"]
        child = children.get((slug, forecast["id"]))
        adjusted = child["forecast"]["probability"] if child else probability
        entry = ((probability - target) ** 2, (adjusted - target) ** 2, bool(child))
        for scope in ("all", f"category:{row['event']['category']}"):
            slices[method, scope][group].append(entry)
    result = []
    for (method, scope), groups in sorted(slices.items()):
        raw_brier = fmean(fmean(r[0] for r in values) for values in groups.values())
        policy_brier = fmean(fmean(r[1] for r in values) for values in groups.values())
        adjusted = [[r for r in values if r[2]] for values in groups.values()]
        adjusted = [values for values in adjusted if values]
        result.append({
            "method": method, "slice": scope, "groups": len(groups),
            "events": sum(map(len, groups.values())),
            "adjusted_groups": len(adjusted),
            "adjusted_events": sum(map(len, adjusted)),
            "raw_brier": raw_brier, "policy_brier": policy_brier,
            "brier_gain": raw_brier - policy_brier,
            "adjusted_only_gain": (
                fmean(fmean(r[0] - r[1] for r in values) for values in adjusted)
                if adjusted else None
            ),
        })
    return result
