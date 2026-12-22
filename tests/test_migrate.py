import json
import os
import sys

import pytest

from kestrel import migrate
from kestrel.ledger import Ledger


def run(monkeypatch, capsys, *argv):
    monkeypatch.setattr(sys, "argv", ["kestrel-migrate", *argv])
    migrate.main()
    return json.loads(capsys.readouterr().out)


def test_requires_database_url(monkeypatch, capsys):
    monkeypatch.delenv("KESTREL_DATABASE_URL", raising=False)
    monkeypatch.setattr(sys, "argv", ["kestrel-migrate", "status"])
    with pytest.raises(SystemExit) as exit_info:
        migrate.main()
    assert exit_info.value.code == 2
    assert "KESTREL_DATABASE_URL" in capsys.readouterr().err


def test_rejects_unknown_action(monkeypatch, capsys):
    monkeypatch.setenv("KESTREL_DATABASE_URL", "postgresql://unused/never")
    monkeypatch.setattr(sys, "argv", ["kestrel-migrate", "drop"])
    with pytest.raises(SystemExit) as exit_info:
        migrate.main()
    assert exit_info.value.code == 2


def test_apply_then_status_reports_every_migration_applied(monkeypatch, capsys):
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    monkeypatch.setenv("KESTREL_DATABASE_URL", dsn)
    known = sorted(Ledger(dsn).migration_names())

    applied = run(monkeypatch, capsys, "apply")
    assert applied == {"applied": known, "pending": [], "unknown": []}

    # Applying again is a no-op, and status is read-only.
    assert run(monkeypatch, capsys, "apply") == applied
    assert run(monkeypatch, capsys, "status") == applied
