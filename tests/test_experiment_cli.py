import json
import os
import sys
from uuid import uuid4

import pytest

from kestrel import experiment_runner


def cli(monkeypatch, capsys, *argv):
    monkeypatch.setattr(sys, "argv", ["kestrel-experiment", *argv])
    experiment_runner.main()
    return json.loads(capsys.readouterr().out)


def failure(monkeypatch, capsys, *argv):
    monkeypatch.setattr(sys, "argv", ["kestrel-experiment", *argv])
    with pytest.raises(SystemExit) as exit_info:
        experiment_runner.main()
    return exit_info.value.code, capsys.readouterr().err


def test_requires_the_private_ledger(monkeypatch, capsys):
    monkeypatch.delenv("KESTREL_DATABASE_URL", raising=False)
    code, err = failure(monkeypatch, capsys, "report", "some-trial")
    assert code == 2 and "KESTREL_DATABASE_URL" in err


@pytest.fixture
def ledger_env(monkeypatch):
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    monkeypatch.setenv("KESTREL_DATABASE_URL", dsn)
    from kestrel.ledger import Ledger

    Ledger(dsn).migrate()


def test_register_then_report(monkeypatch, capsys, ledger_env):
    trial = f"cli-trial-{uuid4()}"
    registered = cli(
        monkeypatch, capsys, "register", trial, "--model", "test-model",
        "--horizon-hours", "48", "--window-hours", "12", "--market",
    )
    assert registered
    report = cli(monkeypatch, capsys, "report", trial)
    spec = report["experiment"]
    assert spec["control"] == "native"
    assert spec["horizon_hours"] == 48 and spec["window_hours"] == 12
    assert spec["selection"] is None
    assert [arm["name"] for arm in spec["arms"]] == [
        "native", "kestrel-blind", "kestrel-reviewed", "market",
    ]
    assert report["coverage"]["enrolled"] == 0
    assert {arm["model"] for arm in spec["arms"][:3]} == {"test-model"}


def test_universe_needs_its_source(monkeypatch, capsys, ledger_env, tmp_path):
    universe = tmp_path / "universe.json"
    universe.write_text("{}")
    code, err = failure(
        monkeypatch, capsys, "register", f"cli-trial-{uuid4()}", "--model", "test-model",
        "--universe", str(universe),
    )
    assert code == 2 and "--universe-source" in err


@pytest.mark.parametrize("trial", ["Not A Slug", "../escape"])
def test_rejects_invalid_trial_names(monkeypatch, capsys, ledger_env, trial):
    code, err = failure(monkeypatch, capsys, "report", trial)
    assert code == 1 and err


def test_unknown_trial_exits_cleanly(monkeypatch, capsys, ledger_env):
    code, err = failure(monkeypatch, capsys, "report", f"missing-{uuid4()}")
    assert code == 1 and err
