import argparse
import logging
import os
import time
from uuid import uuid4

from psycopg.types.json import Jsonb

from .ledger import Ledger, require, unpack
from .markets import Polymarket
from .models import Event, MarketSettlement, Resolution

LOG = logging.getLogger(__name__)


class SettlementQueue:
    def __init__(self, ledger, markets):
        self.ledger = ledger
        self.markets = markets

    def list(self, limit=30, offset=0, *, markets_only=False):
        with self.ledger.connect() as conn:
            rows = conn.execute(
                """
                SELECT e.slug, e.payload->>'question' AS question,
                       (e.payload->>'deadline')::timestamptz AS deadline,
                       e.payload->>'market_url' AS market_url,
                       e.payload->'resolution_sources' AS sources,
                       e.payload->>'market_condition_id' AS market_condition_id,
                       observation.payload AS verification, observation.recorded_at AS checked_at
                  FROM events e LEFT JOIN resolutions r ON r.event_slug = e.slug
             LEFT JOIN LATERAL (
                 SELECT payload, recorded_at FROM resolution_checks c
                  WHERE c.event_slug = e.slug ORDER BY recorded_at DESC, id DESC LIMIT 1
             ) observation ON TRUE
                 WHERE r.event_slug IS NULL
                   AND (NOT %s OR e.payload->>'market_condition_id' IS NOT NULL)
                 ORDER BY observation.recorded_at NULLS FIRST,
                          (e.payload->>'deadline')::timestamptz, e.slug
                 LIMIT %s OFFSET %s
                """,
                (markets_only, limit, offset),
            ).fetchall()
        for row in rows:
            verification = row["verification"]
            row["status"] = (
                verification["status"]
                if verification
                else "market_unchecked"
                if row["market_condition_id"]
                else "needs_source"
            )
        return rows

    def check(self, slug):
        with self.ledger.connect() as conn:
            event = Event.model_validate(self.ledger.get_event(conn, slug)["payload"])
        require(event.market_condition_id and event.market_url, "Import a market first")
        receipt = self.markets.resolution_check(event)
        with self.ledger.connect() as conn:
            row = conn.execute(
                "INSERT INTO resolution_checks (event_slug, payload) VALUES (%s, %s) RETURNING *",
                (slug, Jsonb(receipt.model_dump(mode="json"))),
            ).fetchone()
        return unpack(row)

    def settle_market(self, slug: str, spec: MarketSettlement):
        check = self.check(slug)
        require(
            check["status"] == "verified",
            check["reason"],
            502 if check["status"] == "provider_unavailable" else 409,
        )
        with self.ledger.connect() as conn:
            event = Event.model_validate(self.ledger.get_event(conn, slug)["payload"])
        return self.ledger.resolve(
            slug,
            Resolution(
                outcome=check["outcome"],
                source_url=spec.source_url or event.market_url,
                effective_at=spec.effective_at,
                observed_at=spec.observed_at,
                rationale=spec.rationale,
            ),
        )

    def check_round(self, limit):
        events = self.list(limit=limit, markets_only=True)
        run = uuid4()
        with self.ledger.connect() as conn:
            conn.execute(
                "SELECT kestrel_agent.start_followup(%s, 'market-worker', %s)",
                (run, [event["slug"] for event in events]),
            )
        for event in events:
            slug = event["slug"]
            result = self.check(slug)
            receipt = {
                "status": {
                    "provider_pending": "no_change",
                    "provider_unavailable": "source_unavailable",
                    "requires_review": "requires_review",
                    "verified": "requires_review",
                }[result["status"]],
                "sources": [event["market_url"]],
                "note": result["reason"],
            }
            with self.ledger.connect() as conn:
                conn.execute(
                    "SELECT kestrel_agent.record_followup(%s, %s, %s)",
                    (run, slug, Jsonb(receipt)),
                )
            LOG.info("%s: %s", slug, result["status"])
        with self.ledger.connect() as conn:
            conn.execute("SELECT kestrel_agent.finish_followup(%s)", (run,))
        return run


def main():
    parser = argparse.ArgumentParser(
        description="Check final outcomes of tracked Polymarket contracts"
    )
    parser.add_argument(
        "--interval", type=int, default=0, help="Seconds between passes, 0 runs once"
    )
    parser.add_argument("--limit", type=int, default=30, choices=range(1, 101), metavar="1..100")
    args = parser.parse_args()
    if args.interval and args.interval < 60:
        parser.error("--interval must be zero or at least 60 seconds")
    dsn = os.environ.get("KESTREL_DATABASE_URL")
    if not dsn:
        parser.error("Set KESTREL_DATABASE_URL")
    ledger = Ledger(dsn)
    ledger.migrate()
    provider = Polymarket()
    queue = SettlementQueue(ledger, provider)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        while True:
            queue.check_round(args.limit)
            if not args.interval:
                break
            time.sleep(args.interval)
    finally:
        provider.http.close()
