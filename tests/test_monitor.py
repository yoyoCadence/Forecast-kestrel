import os
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from kestrel.ledger import Ledger
from kestrel.models import Event
from kestrel.monitor import Watch, download, poll

FEED = "https://feeds.example.test/news.xml"


def rss(*items):
    body = "".join(
        f"<item><title>{title}</title><link>{link}</link>"
        f"<pubDate>{format_datetime(published)}</pubDate></item>"
        for title, link, published in items
    )
    return f"<rss><channel>{body}</channel></rss>".encode()


class Runs:
    def __init__(self):
        self.calls = []

    def execute(self, slug, run_id):
        self.calls.append((slug, run_id))


def test_download_rejects_feeds_over_the_size_limit():
    def serving(body):
        return httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=body)))

    big, small = serving(b"x" * 2_000_001), serving(b"<rss/>")
    with big, small:
        with pytest.raises(ValueError, match="size limit"):
            download(big, FEED)
        assert download(small, FEED) == b"<rss/>"


@pytest.fixture
def ledger():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    ledger = Ledger(dsn)
    ledger.migrate()
    return ledger


def new_event(ledger, deadline):
    slug = f"monitor-{datetime.now(UTC).timestamp():.6f}".replace(".", "-")
    ledger.create_event(Event.model_validate({
        "slug": slug,
        "question": "Will the portal ship before the deadline?",
        "deadline": deadline.isoformat(),
        "rules": "Count first availability on the official store.",
        "resolution_sources": ["https://example.com/store"],
        "category": "monitor-test",
        "group": slug,
    }))
    return slug


def test_poll_captures_new_sources_once_and_runs_a_forecast(ledger):
    now = datetime.now(UTC)
    slug = new_event(ledger, now + timedelta(days=30))
    feed = {"body": rss(
        ("Portal ships next week", "https://news.example.test/a", now - timedelta(hours=2)),
        ("Unrelated story", "https://news.example.test/b", now - timedelta(hours=1)),
        ("Portal older report", "https://news.example.test/c", now - timedelta(days=10)),
    )}

    def transport(request):
        if request.url.host == "down.example.test":
            return httpx.Response(503)
        return httpx.Response(200, content=feed["body"])

    watch = Watch(event=slug, feeds=["https://down.example.test/rss", FEED], terms=["portal"])
    runs = Runs()
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        poll(ledger, runs, client, [watch])
        evidence = ledger.timeline(slug)["evidence"]
        # Only the recent, matching item is captured; the failing feed is skipped.
        assert [row["url"] for row in evidence] == ["https://news.example.test/a"]
        assert evidence[0]["source_cluster"].startswith("feed-")
        assert len(runs.calls) == 1 and runs.calls[0][0] == slug

        # The same story again, even syndicated under another link, adds nothing,
        # and the run ID repeats so a retry is idempotent.
        feed["body"] = rss(
            ("Portal ships next week", "https://mirror.example.test/a", now - timedelta(hours=1)),
        )
        poll(ledger, runs, client, [watch])
        assert len(ledger.timeline(slug)["evidence"]) == 1
        assert runs.calls[1] == runs.calls[0]


def test_poll_skips_events_past_their_deadline(ledger):
    now = datetime.now(UTC)
    slug = new_event(ledger, now - timedelta(minutes=5))
    requests = []

    def transport(request):
        requests.append(request)
        return httpx.Response(200, content=rss(
            ("Portal news", "https://news.example.test/late", now - timedelta(hours=1)),
        ))

    runs = Runs()
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        poll(ledger, runs, client, [Watch(event=slug, feeds=[FEED], terms=["portal"])])
    assert requests == [] and runs.calls == []
    assert ledger.timeline(slug)["evidence"] == []


def test_poll_continues_after_an_unknown_event(ledger):
    now = datetime.now(UTC)
    slug = new_event(ledger, now + timedelta(days=30))

    def transport(request):
        return httpx.Response(200, content=rss(
            ("Portal update", "https://news.example.test/next", now - timedelta(hours=3)),
        ))

    runs = Runs()
    watches = [
        Watch(event="missing-event-for-monitor-test", feeds=[FEED], terms=["portal"]),
        Watch(event=slug, feeds=[FEED], terms=["portal"]),
    ]
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        poll(ledger, runs, client, watches)
    assert [row["url"] for row in ledger.timeline(slug)["evidence"]] == [
        "https://news.example.test/next"
    ]
    assert [call[0] for call in runs.calls] == [slug]
