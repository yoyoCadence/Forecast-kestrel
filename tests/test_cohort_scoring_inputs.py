"""Input checks in cohort_scoring that keep a malformed archive or receipt from being scored."""

import csv
import json
import sys
from io import StringIO

import pytest

from kestrel import cohort_scoring as cs

ROW = {
    "contract_id": "1", "contract_url": "https://polymarket.com/event/x", "target": "Yes",
    "category": "test", "evidence_cutoff": "2026-12-11T05:00:00Z",
    "review_sealed_at": "2026-12-11T05:01:00Z", "market_captured_at": "2026-12-11T05:02:00Z",
    "gamma_updated_at": "2026-12-11T05:01:30Z", "first_outcome": "Yes", "first_bid": "0.40",
    "first_ask": "0.50", "blind_probability": "0.6", "reviewed_probability": "0.55",
    "market_probability": "0.45",
}
RECEIPT = {
    "contract_id": "1", "target": "Yes", "outcome": "yes", "effective_at": "2026-12-12T00:00:00Z",
    "verified_at": "2026-12-12T01:00:00Z", "source_url": "https://results.example.org/x",
    "settlement_url": "https://polymarket.com/event/x", "rationale": "fixture",
}


def csv_stream(fields, rows):
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    return stream


def test_read_rows_refuses_wrong_header_short_lines_and_blank_values():
    with pytest.raises(ValueError, match="Expected CSV fields"):
        cs.read_rows(csv.DictReader(StringIO("contract_id,target\n1,Yes\n")), cs.RECEIPT_FIELDS)
    header = ",".join(cs.RECEIPT_FIELDS)
    with pytest.raises(ValueError, match="Wrong number of fields at CSV line 2"):
        cs.read_rows(csv.DictReader(StringIO(header + "\n1,Yes\n")), cs.RECEIPT_FIELDS)
    with pytest.raises(ValueError, match="Wrong number of fields"):
        cs.read_rows(csv.DictReader(StringIO(header + "\n" + ",".join("x" * 9) + "\n")), cs.RECEIPT_FIELDS)
    with pytest.raises(ValueError, match="Missing value at CSV line 2"):
        cs.read_rows(csv.DictReader(csv_stream(cs.RECEIPT_FIELDS, [dict(RECEIPT, outcome="  ")])), cs.RECEIPT_FIELDS)
    rows = cs.read_rows(csv.DictReader(csv_stream(cs.RECEIPT_FIELDS, [dict(RECEIPT, effective_at="")])),
                        cs.RECEIPT_FIELDS, optional=("effective_at",))
    assert rows["1"]["effective_at"] == ""


@pytest.mark.parametrize("value", ["abc", "NaN", "Infinity", "-0.01", "1.01"])
def test_probability_must_be_a_finite_number_between_zero_and_one(value):
    with pytest.raises(ValueError, match="Invalid probability"):
        cs.probability(value)


@pytest.mark.parametrize("value", ["http://a.example/x", "https:///x", "https://user@a.example/x", "ftp://a.example"])
def test_evidence_links_must_be_https_without_credentials(value):
    with pytest.raises(ValueError, match="HTTPS URLs without credentials"):
        cs.https_url(value)


def asset_row(**overrides):
    return {
        "contract_id": "9", "contract_url": "https://polymarket.com/event/a", "asset_class": "crypto-spot",
        "target": "Yes", "strike": "1400", "observation_at": "2026-12-14T17:00:00Z",
        "evidence_cutoff": "2026-12-14T10:00:00Z", "reviewed_at": "2026-12-14T10:01:00Z",
        "market_captured_at": "2026-12-14T10:02:00Z", "gamma_updated_at": "2026-12-14T10:01:00Z",
        "bid": "0.40", "ask": "0.50", "blind_probability": "0.5", "reviewed_probability": "0.5",
        "market_probability": "0.45", "settlement_feed": "https://www.binance.com/en/trade/ETH_USDT",
        **overrides,
    }


@pytest.mark.parametrize(("overrides", "message"), [
    ({"target": "No"}, "first-outcome Yes quote"),
    ({"settlement_feed": "http://www.binance.com/en/trade/ETH_USDT"}, "HTTPS"),
    ({"strike": "abc"}, "Contract 9"),
    ({"strike": "0"}, "positive and finite"),
    ({"strike": "Infinity"}, "positive and finite"),
    ({"market_captured_at": "2026-12-14T17:00:00Z"}, "precede the price fixing"),
])
def test_asset_archive_rows_are_checked(overrides, message):
    with pytest.raises(ValueError, match=message):
        cs.read_forecasts(csv_stream(cs.ASSET_FIELDS, [asset_row(**overrides)]))


@pytest.mark.parametrize(("overrides", "message"), [
    ({"review_sealed_at": "2026-12-11T04:59:00Z"}, "Invalid order"),
    ({"market_captured_at": "2026-12-11T05:07:00Z"}, "Invalid order"),
    ({"gamma_updated_at": "2026-12-11T05:03:00Z"}, "Invalid order"),
    ({"first_bid": "0.60"}, "disagrees"),
    ({"market_probability": "0.5"}, "disagrees"),
])
def test_forecast_rows_need_ordered_timestamps_and_a_matching_midpoint(overrides, message):
    with pytest.raises(ValueError, match=message):
        cs.score_contract(dict(ROW, **overrides), None)


def test_the_midpoint_flips_for_the_second_outcome():
    row = dict(ROW, target="No", market_probability="0.55")
    assert cs.score_contract(row, None)["status"] == "pending"


@pytest.mark.parametrize(("overrides", "message"), [
    ({"outcome": "maybe"}, "yes, no, void or excluded"),
    ({"source_url": "http://results.example.org/x"}, "HTTPS"),
    ({"effective_at": ""}, "knowable by the verification timestamp"),
    ({"verified_at": "2026-12-11T05:01:59Z", "effective_at": "2026-12-11T05:01:00Z"}, "predates the archived market"),
])
def test_receipts_are_checked(overrides, message):
    with pytest.raises(ValueError, match=message):
        cs.score_contract(ROW, dict(RECEIPT, **overrides))


def test_an_excluded_receipt_needs_no_effective_time():
    result = cs.score_contract(ROW, dict(RECEIPT, outcome="excluded", effective_at=""))
    assert result["status"] == "excluded"
    assert "losses" not in result


def test_cli_prints_the_report_and_turns_bad_input_into_a_usage_error(tmp_path, monkeypatch, capsys):
    forecasts = tmp_path / "f.csv"
    forecasts.write_text(csv_stream(cs.FORECAST_FIELDS, [ROW]).getvalue(), encoding="utf-8")
    receipts = tmp_path / "r.csv"
    receipts.write_text(csv_stream(cs.RECEIPT_FIELDS, [RECEIPT]).getvalue(), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["kestrel-score-cohort", str(forecasts), str(receipts)])
    cs.main()
    report = json.loads(capsys.readouterr().out)
    assert report["coverage"]["matched"] == 1
    assert report["summary"]["market"]["brier"] == pytest.approx(0.55 ** 2)

    receipts.write_text(csv_stream(cs.RECEIPT_FIELDS, [dict(RECEIPT, contract_id="2")]).getvalue(), encoding="utf-8")
    with pytest.raises(SystemExit) as exit_info:
        cs.main()
    assert exit_info.value.code == 2
    assert "unknown contracts: 2" in capsys.readouterr().err
