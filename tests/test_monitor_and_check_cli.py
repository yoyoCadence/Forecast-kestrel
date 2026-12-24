"""kestrel-monitor and the cohort market check CLI: argument checks and one pass, without network."""
import json
import os
import sys
from pathlib import Path

import pytest

from kestrel import cohort_market_check, monitor
from kestrel.ledger import LedgerError

ARCHIVE = Path(__file__).resolve().parents[1] / "docs/research/2026-12-11-polymarket-cohort-01.csv"


def run_monitor(monkeypatch, *argv, dsn=None):
    monkeypatch.setattr(sys, "argv", ["kestrel-monitor", *argv])
    if dsn is None:
        monkeypatch.delenv("KESTREL_DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("KESTREL_DATABASE_URL", dsn)
    return monitor.main()


@pytest.mark.parametrize("argv", [[], ["--config", "x.json", "--interval", "59"]])
def test_monitor_needs_a_config_and_a_minute_between_polls(monkeypatch, capsys, argv):
    with pytest.raises(SystemExit) as exit_info:
        run_monitor(monkeypatch, *argv, dsn="postgresql://unused/test")
    assert exit_info.value.code == 2
    assert "usage:" in capsys.readouterr().err


def test_monitor_requires_a_database_url(monkeypatch, capsys, tmp_path):
    config = tmp_path / "watches.json"
    config.write_text("[]")
    with pytest.raises(SystemExit) as exit_info:
        run_monitor(monkeypatch, "--config", str(config))
    assert exit_info.value.code == 2
    assert "Set KESTREL_DATABASE_URL" in capsys.readouterr().err


def test_monitor_polls_once_by_default(monkeypatch, tmp_path):
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    config = tmp_path / "watches.json"
    config.write_text("[]")
    polls = []

    class FakeRuns:
        def __init__(self, ledger, predictor, provider):
            pass

    monkeypatch.setattr(monitor, "ForecastRuns", FakeRuns)
    monkeypatch.setattr(monitor, "OpenAIPredictor", lambda client: object())
    monkeypatch.setattr(monitor, "poll", lambda ledger, runner, client, watches: polls.append(list(watches)))
    monkeypatch.setattr(monitor.time, "sleep", lambda seconds: pytest.fail("should not sleep when --interval is 0"))
    run_monitor(monkeypatch, "--config", str(config), dsn=dsn)
    assert polls == [[]]


class FakeHttp:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def run_check(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["kestrel-check-cohort", str(ARCHIVE), *argv])
    return cohort_market_check.main()


def test_check_refuses_unknown_contract_ids_before_any_request(monkeypatch, capsys):
    monkeypatch.setattr(cohort_market_check, "Polymarket", lambda: pytest.fail("no provider expected"))
    with pytest.raises(SystemExit) as exit_info:
        run_check(monkeypatch, "--contract-id", "6367369", "--contract-id", "999")
    assert exit_info.value.code == 2
    assert "Unknown contract IDs: 999" in capsys.readouterr().err


def test_check_prints_the_selected_results_and_closes_the_provider(monkeypatch, capsys):
    http = FakeHttp()
    seen = {}

    def fake_check(provider, rows, selected, *, verify_binance=False):
        seen.update(selected=set(selected), verify=verify_binance, rows=len(rows))
        return [{"contract_id": key, "status": "provider_pending"} for key in sorted(selected)]

    monkeypatch.setattr(cohort_market_check, "Polymarket", lambda: type("P", (), {"http": http})())
    monkeypatch.setattr(cohort_market_check, "check_cohort", fake_check)
    run_check(monkeypatch, "--contract-id", "6367369", "--verify-binance")
    assert json.loads(capsys.readouterr().out) == [{"contract_id": "6367369", "status": "provider_pending"}]
    assert seen == {"selected": {"6367369"}, "verify": True, "rows": 20}
    assert http.closed


def test_check_without_ids_checks_every_row(monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(cohort_market_check, "Polymarket", lambda: type("P", (), {"http": FakeHttp()})())
    monkeypatch.setattr(cohort_market_check, "check_cohort",
                        lambda provider, rows, selected, **kw: seen.append(len(selected)) or [])
    run_check(monkeypatch)
    assert seen == [20]
    assert json.loads(capsys.readouterr().out) == []


def test_check_turns_provider_errors_into_a_usage_error_and_still_closes(monkeypatch, capsys):
    http = FakeHttp()

    def failing(provider, rows, selected, **kw):
        raise LedgerError(502, "Polymarket data is currently unavailable")

    monkeypatch.setattr(cohort_market_check, "Polymarket", lambda: type("P", (), {"http": http})())
    monkeypatch.setattr(cohort_market_check, "check_cohort", failing)
    with pytest.raises(SystemExit) as exit_info:
        run_check(monkeypatch)
    assert exit_info.value.code == 2
    assert "currently unavailable" in capsys.readouterr().err
    assert http.closed
