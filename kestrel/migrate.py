import argparse
import json
import os

from .ledger import Ledger


def main():
    parser = argparse.ArgumentParser(description="Apply or inspect Forecast Kestrel migrations")
    parser.add_argument("action", choices=("status", "apply"))
    args = parser.parse_args()
    dsn = os.environ.get("KESTREL_DATABASE_URL")
    if not dsn:
        parser.error("Set KESTREL_DATABASE_URL for the target database")

    ledger = Ledger(dsn)
    if args.action == "apply":
        ledger.migrate()

    with ledger.connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        exists = conn.execute(
            "SELECT to_regclass('kestrel_migrations') IS NOT NULL AS present"
        ).fetchone()["present"]
        rows = conn.execute("SELECT name FROM kestrel_migrations").fetchall() if exists else []

    applied = {row["name"] for row in rows}
    known = set(ledger.migration_names())
    print(json.dumps({
        "applied": sorted(applied),
        "pending": sorted(known - applied),
        "unknown": sorted(applied - known),
    }, indent=2))


if __name__ == "__main__":
    main()
