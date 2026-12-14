"""Read provider payout status for an archived Polymarket cohort."""

import argparse
import json
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from .cohort_scoring import read_forecasts
from .ledger import LedgerError
from .markets import GAMMA, Polymarket, array, market_slug, parse_provider_close
from .price_fixing import compare_fixing, observe_binance_fixing


def resolution_status(market):
    return market.get("umaResolutionStatus") or market.get("resolutionStatus")


def check_contract(provider, row):
    contract_id = row["contract_id"]
    slug = market_slug(row["contract_url"])
    if not re.fullmatch(r"[0-9]{1,32}", contract_id):
        raise ValueError(f"Invalid Gamma contract ID: {contract_id}")
    endpoint = f"{GAMMA}/markets/{contract_id}"
    try:
        market = provider.request(endpoint, missing_ok=True)
    except LedgerError:
        market = None
    result = {
        "contract_id": contract_id,
        "target": row["target"],
        "settlement_url": endpoint,
        "checked_at": datetime.now(UTC).isoformat(),
    }
    if not isinstance(market, dict) or not isinstance(market.get("closed"), bool):
        return dict(result, status="provider_unavailable", reason="Missing or invalid Gamma row")
    if str(market.get("id")) != contract_id or market.get("slug") != slug:
        return dict(result, status="requires_review", reason="Gamma ID or market slug differs")

    if not market["closed"] and not resolution_status(market):
        # Gamma may expose a newer state through its exact-slug lookup.
        slug_endpoint = f"{GAMMA}/markets/slug/{slug}"
        try:
            alternate = provider.request(slug_endpoint, missing_ok=True)
        except LedgerError:
            alternate = None
        if isinstance(alternate, dict):
            if str(alternate.get("id")) != contract_id or alternate.get("slug") != slug:
                return dict(result, status="requires_review", reason="Gamma slug lookup differs")
            if alternate.get("closed") is True and resolution_status(alternate) == "resolved":
                market = alternate
                result["settlement_url"] = slug_endpoint

    result["market_question"] = market.get("question")
    result["market_rules"] = market.get("description")
    try:
        labels = array(market["outcomes"])
        if len(labels) != 2 or not all(isinstance(label, str) and label.strip() for label in labels):
            raise ValueError("Invalid outcome labels")
        first, second = labels
        if first == second or first != row["first_outcome"] or row["target"] not in labels:
            raise ValueError("Labels differ from frozen archive")
        if row["target"] in {"Yes", "No"} and set(labels) != {"Yes", "No"}:
            raise ValueError("Expected a Yes/No contract")
    except (KeyError, TypeError, ValueError):
        return dict(result, status="requires_review", reason="Outcome labels differ from archive")

    result["provider_resolution_status"] = resolution_status(market)
    if not market["closed"] or result["provider_resolution_status"] != "resolved":
        return dict(result, status="provider_pending", reason="Final payout not confirmed by Gamma")

    try:
        payouts = [Decimal(str(value)) for value in array(market["outcomePrices"])]
        if len(payouts) != 2 or any(not value.is_finite() for value in payouts):
            raise ValueError("Invalid payouts")
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return dict(result, status="requires_review", reason="Invalid Gamma payout values")

    closed_at = parse_provider_close(market.get("closedTime"))
    result["provider_closed_at"] = closed_at.isoformat() if closed_at else None
    result["payouts"] = {label: str(value) for label, value in zip(labels, payouts, strict=True)}
    if set(payouts) == {0, 1}:
        winner = labels[payouts.index(1)]
        return dict(result, status="binary_payout", winning_label=winner,
                    market_outcome="yes" if winner == row["target"] else "no")
    if payouts == [Decimal("0.5")] * 2:
        return dict(result, status="split_payout", market_outcome="void")
    return dict(result, status="requires_review", reason="Final payout is neither binary nor 50/50")


def check_cohort(provider, rows, selected, *, verify_binance=False):
    results = []
    for key, row in rows.items():
        if key not in selected:
            continue
        result = check_contract(provider, row)
        if verify_binance and row["category"] == "crypto-spot" and "settlement_feed" in row:
            observation = observe_binance_fixing(provider.http, row, now=datetime.now(UTC))
            result["price_fixing"] = compare_fixing(result.get("market_outcome"), observation)
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecast_csv", type=argparse.FileType("r", encoding="utf-8"))
    parser.add_argument("--contract-id", action="append", help="Check one archived ID; repeatable")
    parser.add_argument("--verify-binance", action="store_true",
                        help="Cross-check final Binance minute candles in the asset archive")
    args = parser.parse_args()
    try:
        rows = read_forecasts(args.forecast_csv)
        selected = set(args.contract_id or rows)
        if unknown := selected - rows.keys():
            raise ValueError(f"Unknown contract IDs: {', '.join(sorted(unknown))}")
        provider = Polymarket()
        try:
            result = check_cohort(provider, rows, selected, verify_binance=args.verify_binance)
        finally:
            provider.http.close()
    except (LedgerError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
