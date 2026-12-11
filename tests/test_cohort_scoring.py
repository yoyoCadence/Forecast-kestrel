import csv
from io import StringIO
from pathlib import Path

import pytest

from kestrel.cohort_scoring import RECEIPT_FIELDS, build_report

ARCHIVE = (
    Path(__file__).resolve().parents[1] / "docs/research/2026-12-11-polymarket-cohort-01.csv"
)


ASSETS = ARCHIVE.with_name("2026-12-11-equity-crypto-price-cohort.csv")


def report(*items, archive=ARCHIVE):
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=RECEIPT_FIELDS)
    writer.writeheader()
    writer.writerows(items)
    stream.seek(0)
    with archive.open() as forecasts:
        return build_report(forecasts, stream)


def receipt(**overrides):
    return {
        "contract_id": "7442365",
        "target": "Eagles",
        "outcome": "yes",
        "effective_at": "2026-12-13T21:00:00Z",
        "verified_at": "2026-12-14T00:00:00Z",
        "source_url": "https://results.example.org/game",
        "settlement_url": "https://polymarket.com/event/nfl-ind-phi-2026-12-13",
        "rationale": "Synthetic scoring fixture",
        **overrides,
    }


def test_archive_without_receipts_returns_no_scores():
    result = report()
    assert result["coverage"]["pending"] == 20
    assert result["summary"]["market"] == {"brier": None, "log_loss": None}


def test_paired_scores_follow_the_second_outcome_and_keep_exclusion_reasons():
    result = report(
        receipt(),
        receipt(contract_id="7508768", target="Over", outcome="void"),
        receipt(contract_id="7442356", target="Browns", effective_at="2026-12-11T05:19:06.522Z"),
        receipt(contract_id="6367369", target="Yes", outcome="excluded", effective_at=""),
    )
    assert result["coverage"] == {
        "matched": 1, "pending": 16, "void": 1, "excluded": 1, "late_observation": 1,
    }
    market_brier = (1 - 0.585) ** 2
    assert result["summary"]["market"]["brier"] == pytest.approx(market_brier)
    assert result["summary"]["blind"]["brier_gain_vs_market"] == pytest.approx(
        market_brier - (1 - 0.60) ** 2
    )


@pytest.mark.parametrize(("overrides", "message"), [
    ({"target": "Colts"}, "frozen target"),
    ({"contract_id": "unknown"}, "unknown contracts"),
    ({"effective_at": "2026-12-14T10:00:00Z"}, "verification timestamp"),
    ({"effective_at": "2026-12-13T21:00:00"}, "include a timezone"),
])
def test_mismatched_or_unverifiable_receipts_fail(overrides, message):
    with pytest.raises(ValueError, match=message):
        report(receipt(**overrides))


def test_duplicate_receipts_fail():
    with pytest.raises(ValueError, match="Duplicate contract ID"):
        report(receipt(), receipt(outcome="no"))


def asset_receipt(**overrides):
    return receipt(**{
        "contract_id": "7722356",
        "target": "Yes",
        "outcome": "no",
        "effective_at": "2026-12-11T21:00:00Z",
        "verified_at": "2026-12-11T22:00:00Z",
        "source_url": "https://pythdata.app/explore/Equity.US.NVDA%2FUSD",
        "settlement_url": "https://gamma-api.polymarket.com/markets/7722356",
        **overrides,
    })


def test_asset_archive_is_read_directly_and_groups_coverage_and_scores():
    result = report(asset_receipt(), archive=ASSETS)
    equity = result["categories"]["equities"]
    crypto = result["categories"]["crypto-spot"]
    assert equity["coverage"]["matched"] == equity["coverage"]["pending"] == 1
    assert equity["summary"]["market"]["brier"] == pytest.approx(0.39 ** 2)
    assert crypto["coverage"]["pending"] == 2
    assert crypto["summary"]["reviewed"]["brier"] is None
    assert result["contracts"][0]["observation_at"] == "2026-12-11T21:00:00Z"


def test_price_threshold_cannot_be_scored_before_fixing():
    with pytest.raises(ValueError, match="predates the price fixing"):
        report(asset_receipt(effective_at="2026-12-11T20:59:59Z"), archive=ASSETS)
