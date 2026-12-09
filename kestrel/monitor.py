import argparse
import hashlib
import json
import logging
import os
import re
import time
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from pydantic import Field, HttpUrl

from .ledger import Ledger, LedgerError
from .markets import Polymarket
from .models import Evidence, Input, ShortText, Slug
from .predictor import OpenAIPredictor
from .runs import ForecastRuns

LOG = logging.getLogger(__name__)


class Watch(Input):
    event: Slug
    feeds: list[HttpUrl] = Field(min_length=1, max_length=10)
    terms: list[ShortText] = Field(min_length=1, max_length=30)


def plain(text):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", text or "")).split())


def parse_date(value):
    try:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            parsed = parsedate_to_datetime(value)
        return parsed.astimezone(UTC) if parsed.tzinfo else None
    except (TypeError, ValueError, OverflowError):
        return None


def value(fields, *names):
    return next(("".join(fields[name].itertext()) for name in names if name in fields), "")


def feed_items(data, terms, now):
    root = ElementTree.fromstring(data)
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] not in {"entry", "item"}:
            continue
        fields = {entry.tag.rsplit("}", 1)[-1]: entry for entry in node}

        title = plain(value(fields, "title"))
        summary = plain(value(fields, "summary", "description", "content"))[:1800] or title
        if not title or not any(
            term.casefold() in (title + " " + summary).casefold() for term in terms
        ):
            continue
        links = (
            (link.get("href") or link.text or "").strip()
            for link in node
            if link.tag.rsplit("}", 1)[-1] == "link" and link.get("rel", "alternate") == "alternate"
        )
        url = next((link for link in links if link.startswith(("https://", "http://"))), "")
        published = parse_date(value(fields, "published", "pubDate", "updated", "date"))
        if not url.startswith(("https://", "http://")) or not published:
            continue
        if not now - timedelta(days=7) <= published <= now:
            continue
        normalized = re.sub(r"[^\w]+", " ", title.casefold()).strip()
        cluster = "feed-" + hashlib.sha256(normalized.encode()).hexdigest()[:24]
        yield Evidence(
            id=uuid5(NAMESPACE_URL, f"{url}\n{title}\n{summary}\n{published.isoformat()}"),
            url=url,
            title=title[:240],
            summary=summary,
            source_cluster=cluster,
            available_at=published,
        )


def download(client, url):
    with client.stream("GET", url) as response:
        response.raise_for_status()
        body = bytearray()
        for chunk in response.iter_bytes():
            body.extend(chunk)
            if len(body) > 2_000_000:
                raise ValueError("Feed exceeds size limit")
        return bytes(body)


def poll(ledger, runner, client, watches):
    for watch in watches:
        try:
            timeline = ledger.timeline(watch.event)
            clock = datetime.now(UTC)
            if (
                timeline["resolution"]
                or datetime.fromisoformat(timeline["event"]["deadline"]) <= clock
            ):
                continue
            known_clusters = {row["source_cluster"] for row in timeline["evidence"]}
            candidates = []
            for url in watch.feeds:
                try:
                    candidates.extend(feed_items(download(client, str(url)), watch.terms, clock))
                except (httpx.HTTPError, ValueError, ParseError, DefusedXmlException) as err:
                    LOG.warning(
                        "%s feed %s unavailable (%s)", watch.event, url.host, type(err).__name__
                    )
            for item in sorted(candidates, key=lambda row: row.available_at):
                if item.source_cluster in known_clusters:
                    continue
                ledger.add_evidence(watch.event, item)
                known_clusters.add(item.source_cluster)
                LOG.info("%s captured source %s", watch.event, item.source_cluster)
            current = ledger.timeline(watch.event)
            monitored = [
                row for row in current["evidence"] if row["source_cluster"].startswith("feed-")
            ]
            if monitored:
                newest = monitored[-1]
                run_id = uuid5(newest["id"], f"feed-update:{watch.event}")
                runner.execute(watch.event, run_id)
        except LedgerError as err:
            LOG.warning("%s monitoring incomplete (%s)", watch.event, err)


def main():
    parser = argparse.ArgumentParser(description="Monitor configured public RSS and Atom feeds")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--interval", type=int, default=0, help="Polling seconds, zero to run once")
    args = parser.parse_args()
    if args.interval and args.interval < 60:
        parser.error("The minimum recurring interval is 60 seconds")
    dsn = os.environ.get("KESTREL_DATABASE_URL")
    if not dsn:
        parser.error("Set KESTREL_DATABASE_URL")
    watches = [Watch.model_validate(row) for row in json.loads(args.config.read_text())]
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ledger = Ledger(dsn)
    ledger.migrate()
    with (
        httpx.Client(timeout=12, follow_redirects=False) as feed_client,
        httpx.Client(timeout=10) as market_client,
        httpx.Client(timeout=65) as ai_client,
    ):
        runner = ForecastRuns(ledger, OpenAIPredictor(ai_client), Polymarket(market_client))
        while True:
            poll(ledger, runner, feed_client, watches)
            if args.interval == 0:
                return
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
