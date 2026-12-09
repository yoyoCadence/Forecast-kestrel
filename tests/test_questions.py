import json
import os
import re
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from kestrel.api import create_app
from kestrel.predictor import OpenAIPredictor

CANDIDATE = "新版 PS Portal 會不會在台灣上市？"
SOURCE = "https://www.playstation.com/zh-hant-tw/portal"
NORMALIZED = "Sony 會在截止時間前正式在台灣販售新版 PS Portal 嗎？"


class Scenario:
    def __init__(self):
        self.calls = []
        self.fail_review = False
        self.disposition = "forecast"
        self.finding_source = 1

    def openai(self, request):
        self.calls.append(json.loads(request.content))
        body = self.calls[-1]
        assert request.url.path == "/v1/responses"
        assert body["store"] is False
        instruction, raw_packet = [item["content"] for item in body["input"]]
        packet = json.loads(raw_packet)

        if body.get("tools"):
            assert body["tool_choice"] == "required"
            assert "polymarket.com" in body["tools"][0]["filters"]["blocked_domains"]
            assert "published plan" in instruction
            assert packet["question"] == CANDIDATE
            answer = {
                "type": "output_text",
                "text": "Sony has published a Portal product page.",
                "annotations": [
                    {
                        "type": "url_citation",
                        "url": SOURCE + "?utm_campaign=tracked",
                        "title": "Sony Portal",
                    },
                    {"type": "url_citation", "url": SOURCE, "title": "Duplicate"},
                    {
                        "type": "url_citation",
                        "url": "https://polymarket.com/event/something",
                        "title": "Market",
                    },
                ],
            }
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": [
                        {"type": "web_search_call", "status": "completed"},
                        {"type": "message", "content": [answer]},
                    ],
                },
            )

        if body["text"]["format"]["name"] == "question_assessment":
            assert packet["sources"] == [{"index": 1, "url": SOURCE, "title": "Sony Portal"}]
            assert "90 days" not in packet["research_notes"]
            answer = {
                "disposition": self.disposition,
                "question": NORMALIZED,
                "deadline": None,
                "rules": "以 Sony 台灣官方商店首度正式販售作為 Yes；只有預告算 No。",
                "category": "hardware",
                "message": "以正式販售時間準備查核。",
                "findings": [
                    {
                        "source": self.finding_source,
                        "summary": "Sony 發布 Portal 產品頁。",
                        "origin": "Sony Portal 官方頁",
                        "resolution_source": True,
                    },
                ],
                "outcome_source": 1 if self.disposition == "outcome_reported" else None,
            }
        else:
            assert "tools" not in body
            assert "research_notes" not in packet
            assert [item["url"] for item in packet["evidence"]] == [SOURCE]
            if "draft" in packet and self.fail_review:
                self.fail_review = False
                return httpx.Response(503)
            answer = {
                "probability": 0.43 if "draft" in packet else 0.5,
                "rationale": "目前證據足以支持可查核的二元事件。",
            }
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {"type": "output_text", "text": json.dumps(answer)},
                        ],
                    }
                ],
            },
        )


@pytest.fixture
def session(monkeypatch):
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL to run PostgreSQL integration tests")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-transport-fixture")
    scenario = Scenario()
    with httpx.Client(transport=httpx.MockTransport(scenario.openai)) as upstream:
        app = create_app(dsn, "test-token", predictor=OpenAIPredictor(upstream))
        with TestClient(app, headers={"Authorization": "Bearer test-token"}) as client:
            yield client, scenario


def test_one_question_runs_search_blind_and_review_with_retry(session):
    client, scenario = session
    scenario.fail_review = True
    path = f"/v1/questions/{uuid4()}"
    user_input = {"question": CANDIDATE}
    assert client.put(path, json=user_input).status_code == 502
    assert client.get(path).json()["status"] == "retryable_error"
    assert len(scenario.calls) == 4

    response = client.put(path, json=user_input)
    assert response.status_code == 200, response.text
    job = response.json()
    assert job["status"] == "completed"
    assert job["research"]["deadline_basis"] == "default"
    assert job["research"]["event"]["question"] == NORMALIZED
    assert job["forecast"]["probability"] == 0.43
    assert [item["stage"] for item in job["forecast"]["forecast_versions"]] == ["blind", "reviewed"]
    timeline = client.get(f"/v1/events/{job['forecast']['event_slug']}").json()
    assert [item["url"] for item in timeline["evidence"]] == [SOURCE]
    assert len(scenario.calls) == 5
    assert client.put(path, json=user_input).json() == job
    assert client.put(path, json={"question": "A different event?"}).status_code == 409
    assert len(scenario.calls) == 5


@pytest.mark.parametrize(
    ("disposition", "finding_source", "status"),
    [
        ("forecast", 50, "insufficient_evidence"),
        ("outcome_reported", 1, "outcome_reported"),
        ("outcome_reported", -1, "insufficient_evidence"),
        ("needs_clarification", 1, "needs_clarification"),
    ],
)
def test_does_not_seal_a_probability_without_an_open_grounded_event(
    session, disposition, finding_source, status
):
    client, scenario = session
    scenario.disposition = disposition
    scenario.finding_source = finding_source
    job = client.put(f"/v1/questions/{uuid4()}", json={"question": CANDIDATE}).json()
    assert job["status"] == status
    assert job["forecast"] is None
    if status == "outcome_reported":
        assert job["research"]["outcome_evidence_id"] == job["research"]["evidence"][0]["id"]
    assert len(scenario.calls) == 2


def test_dashboard_forecasts_from_the_question_form(session):
    client, scenario = session
    path = "/dashboard/questions"
    assert client.get(path + "/new", follow_redirects=False).status_code == 303
    client.post("/dashboard/login", data={"token": "test-token"})
    form = client.get(path + "/new")
    assert "Research and forecast" in form.text
    fields = dict(re.findall(r'name="(csrf|job_id)" value="([^"]+)"', form.text))
    assert (
        client.post(path, data={**fields, "csrf": "wrong", "question": CANDIDATE}).status_code
        == 403
    )
    response = client.post(path, data={**fields, "question": CANDIDATE})
    assert response.status_code == 200
    assert "Reviewed probability" in response.text
    assert "43.0%" in response.text
    assert SOURCE in response.text
    assert len(scenario.calls) == 4


def test_async_request_preserves_explicit_deadline(session):
    client, scenario = session
    deadline = (datetime.now(UTC) + timedelta(days=20)).isoformat()
    path = f"/v1/questions/{uuid4()}"
    response = client.put(path + "?wait=false", json={"question": CANDIDATE, "deadline": deadline})
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    job = client.get(path).json()
    assert job["status"] == "completed"
    assert job["research"]["deadline_basis"] == "override"
    assert datetime.fromisoformat(job["research"]["event"]["deadline"]) == datetime.fromisoformat(
        deadline
    )
    assert len(scenario.calls) == 4


def test_absent_provider_key_leaves_a_resumable_question(session, monkeypatch):
    client, scenario = session
    path = f"/v1/questions/{uuid4()}"
    monkeypatch.delenv("OPENAI_API_KEY")
    response = client.put(path, json={"question": CANDIDATE})
    assert response.status_code == 503
    job = client.get(path).json()
    assert job["status"] == "retryable_error"
    assert job["forecast"] is None
    assert not scenario.calls
