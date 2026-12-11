"""Score a frozen market cohort against independently verified settlement receipts."""

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from statistics import fmean
from urllib.parse import urlsplit

from .calibration import binary_losses

ARMS = ("blind", "reviewed", "market")
FORECAST_FIELDS = (
    "contract_id", "contract_url", "target", "category", "evidence_cutoff", "review_sealed_at",
    "market_captured_at", "gamma_updated_at", "first_outcome", "first_bid", "first_ask",
    *(f"{arm}_probability" for arm in ARMS),
)
ASSET_FIELDS = (
    "contract_id", "contract_url", "asset_class", "target", "strike", "observation_at",
    "evidence_cutoff", "reviewed_at", "market_captured_at", "gamma_updated_at", "bid", "ask",
    *(f"{arm}_probability" for arm in ARMS), "settlement_feed",
)
RECEIPT_FIELDS = (
    "contract_id", "target", "outcome", "effective_at", "verified_at",
    "source_url", "settlement_url", "rationale",
)


def read_rows(reader, fields, *, optional=()):
    header = reader.fieldnames or []
    if len(header) != len(fields) or set(header) != set(fields):
        raise ValueError(f"Expected CSV fields: {', '.join(fields)}")
    rows = {}
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Wrong number of fields at CSV line {reader.line_num}")
        row = {field: value.strip() for field, value in row.items()}
        if any(not row[field] for field in fields if field not in optional):
            raise ValueError(f"Missing value at CSV line {reader.line_num}")
        key = row["contract_id"]
        if key in rows:
            raise ValueError(f"Duplicate contract ID: {key}")
        rows[key] = row
    return rows


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone")
    return parsed


def probability(value):
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid probability: {value}") from exc
    if not parsed.is_finite() or not 0 <= parsed <= 1:
        raise ValueError(f"Invalid probability: {value}")
    return parsed


def https_url(value):
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
        raise ValueError("Evidence links must be HTTPS URLs without credentials")


def read_forecasts(stream):
    reader = csv.DictReader(stream)
    if set(reader.fieldnames or []) != set(ASSET_FIELDS):
        return read_rows(reader, FORECAST_FIELDS)

    rows = read_rows(reader, ASSET_FIELDS)
    for key, row in rows.items():
        try:
            if row["target"] != "Yes":
                raise ValueError("The asset archive uses the first-outcome Yes quote")
            https_url(row["settlement_feed"])
            strike = Decimal(row["strike"])
            if not strike.is_finite() or strike <= 0:
                raise ValueError("Strike must be positive and finite")
            if timestamp(row["market_captured_at"]) >= timestamp(row["observation_at"]):
                raise ValueError("Market observation must precede the price fixing")
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"Contract {key}: {exc}") from exc
        row.update(
            category=row["asset_class"], review_sealed_at=row["reviewed_at"], first_outcome="Yes",
            first_bid=row["bid"], first_ask=row["ask"],
        )
    return rows


def score_contract(row, receipt):
    https_url(row["contract_url"])
    cutoff = timestamp(row["evidence_cutoff"])
    sealed = timestamp(row["review_sealed_at"])
    captured = timestamp(row["market_captured_at"])
    updated = timestamp(row["gamma_updated_at"])
    if not cutoff <= sealed < captured <= sealed + timedelta(minutes=5) or updated > captured:
        raise ValueError("Invalid order or spacing of forecast and market timestamps")
    bid, ask = (probability(row[field]) for field in ("first_bid", "first_ask"))
    scores = {arm: probability(row[f"{arm}_probability"]) for arm in ARMS}
    midpoint = (bid + ask) / 2
    if row["target"] != row["first_outcome"]:
        midpoint = 1 - midpoint
    if bid > ask or scores["market"] != midpoint:
        raise ValueError("Archived market probability disagrees with the targeted midpoint")

    result = {
        **row,
        "probabilities": {arm: float(value) for arm, value in scores.items()},
        "status": "pending",
    }
    if receipt is None:
        return result
    if receipt["target"] != row["target"]:
        raise ValueError("Settlement target differs from the frozen target")
    outcome = receipt["outcome"]
    if outcome not in ("yes", "no", "void", "excluded"):
        raise ValueError("Outcome must be yes, no, void or excluded")
    for field in ("source_url", "settlement_url"):
        https_url(receipt[field])
    verified = timestamp(receipt["verified_at"])
    effective = timestamp(receipt["effective_at"]) if receipt["effective_at"] else None
    if (effective is None and outcome != "excluded") or (effective and effective > verified):
        raise ValueError("Outcome must be knowable by the verification timestamp")
    if verified < captured:
        raise ValueError("Verification predates the archived market observation")
    result.update(receipt=receipt, status=outcome)
    if outcome in ("void", "excluded"):
        return result
    if "observation_at" in row and effective < timestamp(row["observation_at"]):
        raise ValueError("Binary outcome predates the price fixing")
    if effective <= captured:
        result["status"] = "late_observation"
        return result

    result["status"] = "matched"
    result["losses"] = {}
    for arm, value in scores.items():
        brier, log_loss = binary_losses(float(value), int(outcome == "yes"))
        result["losses"][arm] = {"brier": brier, "log_loss": log_loss}
    return result


def summarize(results):
    coverage = Counter({key: 0 for key in (
        "pending", "matched", "void", "excluded", "late_observation",
    )})
    coverage.update(row["status"] for row in results)
    matched = [row["losses"] for row in results if row["status"] == "matched"]
    summary = {
        arm: {metric: fmean(row[arm][metric] for row in matched) if matched else None
              for metric in ("brier", "log_loss")}
        for arm in ARMS
    }
    if matched:
        for stats in summary.values():
            stats["brier_gain_vs_market"] = summary["market"]["brier"] - stats["brier"]
    return {"coverage": dict(coverage), "summary": summary}


def build_report(forecast_csv, settlement_csv=None):
    forecasts = read_forecasts(forecast_csv)
    receipts = (
        read_rows(csv.DictReader(settlement_csv), RECEIPT_FIELDS, optional=("effective_at",))
        if settlement_csv is not None else {}
    )
    if unknown := receipts.keys() - forecasts.keys():
        raise ValueError(f"Settlement has unknown contracts: {', '.join(sorted(unknown))}")
    results = []
    by_category = {}
    for key, row in forecasts.items():
        try:
            result = score_contract(row, receipts.get(key))
        except ValueError as exc:
            raise ValueError(f"Contract {key}: {exc}") from exc
        results.append(result)
        by_category.setdefault(row["category"], []).append(result)
    return {
        **summarize(results),
        "categories": {category: summarize(rows) for category, rows in by_category.items()},
        "contracts": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecast_csv", type=argparse.FileType("r", encoding="utf-8"))
    parser.add_argument("settlement_csv", nargs="?", type=argparse.FileType("r", encoding="utf-8"))
    args = parser.parse_args()
    try:
        result = build_report(args.forecast_csv, args.settlement_csv)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
