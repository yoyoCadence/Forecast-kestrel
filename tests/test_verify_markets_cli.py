"""kestrel-verify-markets (kestrel.settlements.main): argument checks and one pass, without network."""
import os
import sys

import pytest

from kestrel import settlements


def run_main(monkeypatch, *argv, dsn="unset"):
    monkeypatch.setattr(sys, "argv", ["kestrel-verify-markets", *argv])
    if dsn == "unset":
        monkeypatch.delenv("KESTREL_DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("KESTREL_DATABASE_URL", dsn)
    return settlements.main()


@pytest.mark.parametrize("argv", [["--interval", "30"], ["--interval", "59"], ["--limit", "0"], ["--limit", "101"]])
def test_rejects_a_short_interval_or_an_out_of_range_limit(monkeypatch, capsys, argv):
    with pytest.raises(SystemExit) as exit_info:
        run_main(monkeypatch, *argv, dsn="postgresql://unused/test")
    assert exit_info.value.code == 2
    assert "usage:" in capsys.readouterr().err


def test_requires_a_database_url(monkeypatch, capsys):
    with pytest.raises(SystemExit) as exit_info:
        run_main(monkeypatch)
    assert exit_info.value.code == 2
    assert "Set KESTREL_DATABASE_URL" in capsys.readouterr().err


def test_runs_one_pass_and_closes_the_provider(monkeypatch):
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")

    class FakeHttp:
        closed = False

        def close(self):
            FakeHttp.closed = True

    class FakeProvider:
        def __init__(self):
            self.http = FakeHttp()

    rounds = []

    class FakeQueue:
        def __init__(self, ledger, provider):
            assert isinstance(provider, FakeProvider)

        def check_round(self, limit):
            rounds.append(limit)

    monkeypatch.setattr(settlements, "Polymarket", FakeProvider)
    monkeypatch.setattr(settlements, "SettlementQueue", FakeQueue)
    run_main(monkeypatch, "--limit", "7", dsn=dsn)
    assert rounds == [7]          # --interval 0 (default): exactly one pass
    assert FakeHttp.closed


def test_closes_the_provider_when_a_pass_fails(monkeypatch):
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    closed = []

    class FakeProvider:
        def __init__(self):
            self.http = type("H", (), {"close": lambda _self: closed.append(True)})()

    class FailingQueue:
        def __init__(self, ledger, provider):
            pass

        def check_round(self, limit):
            raise RuntimeError("provider exploded")

    monkeypatch.setattr(settlements, "Polymarket", FakeProvider)
    monkeypatch.setattr(settlements, "SettlementQueue", FailingQueue)
    with pytest.raises(RuntimeError, match="provider exploded"):
        run_main(monkeypatch, dsn=dsn)
    assert closed == [True]
