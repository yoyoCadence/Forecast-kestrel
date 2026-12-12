import json
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

from kestrel.experiment_runner import TOKEN_BUDGET, market_arm, run, trial_spec
from kestrel.experiments import EnrollmentSpec, Experiments
from kestrel.ledger import Ledger, LedgerError
from kestrel.models import Event, MarketQuote

TEST_MODEL = "test-forecast-model"


class QuoteSource:
    def __init__(self):
        self.calls = 0
        self.available = False

    def quote(self, _event):
        self.calls += 1
        if not self.available:
            raise LedgerError(502, "Quote source unavailable")
        return MarketQuote.model_validate(
            {
                "observed_at": datetime.now(UTC),
                "yes": {"bids": [{"price": 0.5, "size": 3}], "asks": [{"price": 0.6, "size": 3}]},
                "no": {"bids": [], "asks": []},
            }
        )


def test_matched_trial_isolates_model_arms_and_resumes_missing_market(monkeypatch):
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    monkeypatch.setenv("OPENAI_API_KEY", "mock-api-key")
    ledger = Ledger(dsn)
    ledger.migrate()
    experiments = Experiments(ledger)
    trial, slug = f"trial-{uuid4()}", f"event-{uuid4()}"
    experiments.register(trial, trial_spec(TEST_MODEL, 24, 24, True))
    ledger.create_event(
        Event(
            slug=slug,
            question="Will the game release?",
            rules="Public release qualifies.",
            deadline=datetime.now(UTC) + timedelta(hours=36),
            resolution_sources=["https://example.org/release"],
            category="games",
            group=slug,
            market_url="https://polymarket.com/event/game",
            market_condition_id="0x" + "1" * 64,
            market_yes_token="1",
            market_no_token="2",
        )
    )
    requests = []
    market = QuoteSource()

    def response(request):
        assert market.calls == 0
        body = json.loads(request.content)
        assert body["model"] == TEST_MODEL and body["store"] is False
        assert {"tools", "previous_response_id", "conversation"}.isdisjoint(body)
        requests.append(body)
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "id": f"response-{len(requests)}",
                "model": TEST_MODEL,
                "usage": {"input_tokens": 100, "output_tokens": 30},
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(
                                    {"probability": 0.1 * len(requests), "rationale": "test"}
                                ),
                            }
                        ],
                    }
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(response)) as http:
        enrollment = EnrollmentSpec()
        with pytest.raises(LedgerError, match="Quote source unavailable"):
            run(experiments, trial, slug, enrollment, http, market)
        market.available = True
        monkeypatch.delenv("OPENAI_API_KEY")
        records = run(experiments, trial, slug, enrollment, http, market)
        assert run(experiments, trial, slug, enrollment, http, market) == records

    assert [request["max_output_tokens"] for request in requests] == [
        TOKEN_BUDGET,
        TOKEN_BUDGET,
        TOKEN_BUDGET // 2,
        TOKEN_BUDGET // 2,
    ]
    packets = [json.loads(request["input"][1]["content"]) for request in requests]
    assert packets[0] == packets[1] == packets[2]
    assert packets[3].pop("draft")["probability"] == pytest.approx(0.3)
    assert packets[3] == packets[0]
    arms = {row["arm"]: row for row in records}
    assert arms["kestrel-reviewed"]["session_ref"] == "response-4"
    assert "response-3" in arms["kestrel-reviewed"]["rationale"]
    assert arms["market"]["probability"] == pytest.approx(0.55)
    assert market.calls == 2
    assert experiments.report(trial)["coverage"]["pending"] == 1


def test_market_benchmark_refuses_a_quote_outside_the_frozen_window():
    market = QuoteSource()
    market.available = True
    stale_cutoff = (datetime.now(UTC) - timedelta(minutes=6)).isoformat()
    with pytest.raises(LedgerError, match="outside the matched window"):
        market_arm(market, None, stale_cutoff)
