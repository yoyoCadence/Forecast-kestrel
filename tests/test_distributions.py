import math
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kestrel.api import create_app
from kestrel.distributions import score_distributions


@pytest.fixture
def client():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    with TestClient(
        create_app(dsn, "test-token"), headers={"Authorization": "Bearer test-token"}
    ) as http:
        yield http


def target(kind, **details):
    return {
        "kind": kind,
        "question": "Measure the registered outcome.",
        "rules": "Use the dated observation from the designated source.",
        "resolution_sources": ["https://example.test/observation"],
        **details,
    }


def forecast(kind, now, **details):
    return {
        "kind": kind,
        "as_of": now.isoformat(),
        "method": "fixture-v1",
        "rationale": "Fixture inputs.",
        **details,
    }


def receipt(kind, now, **details):
    return {
        "kind": kind,
        "observed_at": now.isoformat(),
        "source_url": "https://example.test/observation",
        "rationale": "Recorded source.",
        **details,
    }


def test_timing_forecasts_seal_and_score_without_binary_coercion(client):
    path = f"/v1/distribution-targets/timing-{uuid4()}"
    now = datetime.now(UTC)
    cutoffs = [(now + timedelta(days=days)).isoformat() for days in (1, 2)]
    spec = target("timing", cutoffs=cutoffs)
    assert client.put(path, json={**spec, "cutoffs": cutoffs[::-1]}).status_code == 422
    assert client.put(path, json=spec).status_code == 200
    assert client.put(path, json=spec).status_code == 200
    assert client.put(path, json={**spec, "rules": "Changed."}).status_code == 409
    record = f"{path}/forecasts/{uuid4()}"
    data = forecast("timing", now, cumulative=[0.2, 0.7])
    assert client.put(record, json={**data, "cumulative": [0.7, 0.2]}).status_code == 422
    assert client.put(record, json={**data, "cumulative": [0.1, 0.2, 0.7]}).status_code == 422
    response = client.put(record, json=data)
    assert response.is_success, response.text
    assert client.put(record, json=data).json() == response.json()
    assert client.put(record, json={**data, "cumulative": [0.2, 0.8]}).status_code == 409
    at = datetime.now(UTC)
    assert (
        client.put(path + "/resolution", json=receipt("timing", at, occurred_at=None)).status_code
        == 422
    )
    assert (
        client.put(
            path + "/resolution", json=receipt("timing", at, occurred_at=at.isoformat())
        ).status_code
        == 200
    )
    report = client.get(path).json()
    (score,) = report["scores"]
    assert score["actual_bucket"] == 0
    assert score["ranked_probability_score"] == pytest.approx(0.73)
    assert score["bucket_log_loss"] == pytest.approx(-math.log(0.2))
    assert client.put(f"{path}/forecasts/{uuid4()}", json=data).status_code == 409
    assert client.put(record, json=data).json() == response.json()


def test_price_validation_and_immutable_cutoff(client):
    path = f"/v1/distribution-targets/price-{uuid4()}"
    now = datetime.now(UTC)
    spec = target(
        "price",
        instrument="Example instrument",
        unit="USD",
        price_at=(now + timedelta(days=1)).isoformat(),
    )
    assert client.put(path, json=spec).status_code == 200
    record = f"{path}/forecasts/{uuid4()}"
    data = forecast("price", now, p10=90, p50=100, p90=110)
    assert client.put(record, json={**data, "p50": 150}).status_code == 422
    assert client.put(record, json=data).status_code == 200
    actual = receipt("price", datetime.now(UTC), value=120)
    assert client.put(path + "/resolution", json=actual).status_code == 422
    assert client.get(path).json()["scores"] == []


def test_price_pinball_and_cutoff_exclusion():
    now = datetime.now(UTC)
    rows = [
        {
            "id": "eligible",
            "recorded_at": now - timedelta(minutes=1),
            "p10": 90,
            "p50": 100,
            "p90": 110,
            "as_of": (now - timedelta(minutes=2)).isoformat(),
        },
        {"id": "late", "recorded_at": now, "as_of": (now - timedelta(minutes=2)).isoformat()},
    ]
    (score,) = score_distributions({"kind": "price"}, rows, receipt("price", now, value=120))
    assert score["forecast_id"] == "eligible"
    assert score["pinball"] == pytest.approx({"p10": 3, "p50": 10, "p90": 9})
    assert score["mean_pinball"] == pytest.approx(22 / 3)
    assert score["central_80_width"] == 20
    assert not score["central_80_covered"]
