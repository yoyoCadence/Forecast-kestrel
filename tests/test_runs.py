import json
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from kestrel.api import create_app
from kestrel.ledger import LedgerError
from kestrel.markets import Polymarket, market_slug
from kestrel.models import ModelPrediction
from kestrel.predictor import OpenAIPredictor


def market_response(request):
    if request.url.host == "gamma-api.polymarket.com":
        return httpx.Response(
            200,
            json={
                "conditionId": "0x" + "f" * 64,
                "question": "Will the game be released?",
                "description": "Resolve to Yes if the game is publicly released by the deadline.",
                "outcomes": json.dumps(["No", "Yes"]),
                "clobTokenIds": json.dumps(["2", "1"]),
            },
        )
    token = request.url.params["token_id"]
    return httpx.Response(
        200,
        json={
            "asset_id": token,
            "bids": [{"price": "0.2", "size": "10"}, {"price": "0.3", "size": "8"}],
            "asks": [{"price": "0.45", "size": "10"}, {"price": "0.4", "size": "4"}],
        },
    )


class TestPredictor:
    __test__ = False

    def __init__(self):
        self.calls = []
        self.models = {"blind": "blind-fixture", "reviewed": "review-fixture"}
        self.fail_once = True

    def predict(self, stage, packet, model=None):
        self.calls.append(stage)
        assert "market" not in packet and "quote" not in packet
        assert "market_condition_id" not in packet and "market_url" not in packet
        assert packet["evidence"][0]["title"] == "A dated source"
        assert all("polymarket.com" not in item["url"] for item in packet["evidence"])
        if stage == "reviewed":
            assert packet["draft"]["probability"] == 0.6
            if self.fail_once:
                self.fail_once = False
                raise LedgerError(502, "Temporary reviewer failure")
        elif "draft" in packet:
            raise AssertionError("The blind forecast must be generated first")
        return ModelPrediction(
            probability=0.6 if stage == "blind" else 0.5,
            rationale="Reference class and alternative explanations.",
        ), model


def test_market_url_contract_selection():
    assert market_slug("https://polymarket.com/event/group/market-x") == "market-x"
    assert market_slug("https://polymarket.com/event/group?marketSlug=market-x") == "market-x"
    with pytest.raises(LedgerError):
        market_slug("https://polymarket.com.example.org/event/group")


def test_openai_request_is_structured(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "placeholder")

    def fixture(request):
        assert request.url.path == "/v1/responses"
        payload = json.loads(request.content)
        assert payload["text"]["format"]["strict"]
        assert payload["store"] is False
        assert "Ignore price or odds references" in payload["input"][0]["content"]
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "model": "model-fixture",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": '{"probability":0.4,"rationale":"Base rate"}',
                            }
                        ],
                    }
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(fixture)) as http:
        result, model = OpenAIPredictor(http).predict("blind", {"evidence": []})
    assert result.probability == 0.4
    assert model == "model-fixture"


def test_market_forecast_resume_and_hide_quote():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL to run PostgreSQL integration tests")
    predictor = TestPredictor()
    with httpx.Client(transport=httpx.MockTransport(market_response)) as market_http:
        app = create_app(
            dsn, "test-token", market_client=Polymarket(market_http), predictor=predictor
        )
        with TestClient(app) as http:
            http.headers["Authorization"] = "Bearer test-token"
            slug = f"market-{uuid4()}"
            market = http.post(
                "/v1/markets/import",
                json={
                    "url": "https://polymarket.com/event/game-release/deadline-1",
                    "slug": slug,
                    "category": "games",
                    "group": "game-release",
                    "deadline": (datetime.now(UTC) + timedelta(days=10)).isoformat(),
                },
            )
            assert market.status_code == 201
            assert market.json()["market_yes_token"] == "1"
            base = f"/v1/events/{slug}"
            for source in ("example.com", "polymarket.com"):
                assert (
                    http.post(
                        base + "/evidence",
                        json={
                            "id": str(uuid4()),
                            "url": f"https://{source}/article",
                            "title": "A dated source",
                            "summary": "Public information about availability.",
                            "source_cluster": "release",
                            "available_at": datetime.now(UTC).isoformat(),
                        },
                    ).status_code
                    == 201
                )
            path = base + f"/runs/{uuid4()}"
            assert http.put(path).status_code == 502
            assert http.get(path).json()["market_quote"] is None
            result = http.put(path)
            assert result.status_code == 200, result.text
            data = result.json()
            assert data["market_status"] == "captured"
            assert data["calibration"]["approved"] is False
            assert data["calibration"]["probability"] == 0.5
            assert [row["stage"] for row in data["forecast_versions"]] == [
                "blind",
                "reviewed",
                "market",
                "combined",
            ]
            assert [row["probability"] for row in data["forecast_versions"]] == pytest.approx(
                [0.6, 0.5, 0.35, 0.425]
            )
            assert http.put(path).json() == data
            assert predictor.calls == ["blind", "reviewed", "reviewed"]
