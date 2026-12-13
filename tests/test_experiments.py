import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kestrel.api import create_app
from kestrel.experiments import CandidateUniverse


@pytest.fixture
def client():
    dsn = os.environ.get("KESTREL_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set KESTREL_TEST_DATABASE_URL")
    with TestClient(
        create_app(dsn, "test-token"), headers={"Authorization": "Bearer test-token"}
    ) as http:
        yield http


def trial(client, *, reviewed=False, selection=None):
    path = f"/v1/experiments/trial-{uuid4()}"
    spec = {
        "control": "native",
        "horizon_hours": 1,
        "window_hours": 3,
        "shared_constraints": "Use only the frozen evidence and separate model sessions.",
        "arms": [
            {"name": "native", "model": "fixture-1", "protocol": "native-v1"},
            {"name": "adaptive", "model": "fixture-1", "protocol": "forecast-v2"},
        ],
    }
    if reviewed:
        spec["arms"].append({"name": "reviewed", "model": "fixture-1", "protocol": "review-v1"})
    if selection:
        spec["selection"] = selection
    assert client.put(path, json=spec).status_code == 200
    assert client.put(path, json={**spec, "window_hours": 3}).status_code == 200
    assert client.put(path, json={**spec, "horizon_hours": 2}).status_code == 409
    return path


def event(client, *, group=None, hours=2, category="testing"):
    slug = f"match-{uuid4()}"
    response = client.post(
        "/v1/events",
        json={
            "slug": slug,
            "group": group or slug,
            "category": category,
            "question": "Will the hardware launch?",
            "rules": "Yes on official retail availability.",
            "deadline": (datetime.now(UTC) + timedelta(hours=hours)).isoformat(),
            "resolution_sources": ["https://example.com/official"],
        },
    )
    assert response.status_code == 201, response.text
    return slug


def settle(client, slug, outcome="yes", effective=None):
    response = client.put(
        f"/v1/events/{slug}/resolution",
        json={
            "outcome": outcome,
            "effective_at": (effective or datetime.now(UTC)).isoformat(),
            "source_url": "https://example.com/official",
            "rationale": "Verified against the published event rule.",
        },
    )
    assert response.status_code == 201, response.text


def forecast(client, path, arm, probability, session=None, cost_usd=None):
    return client.put(
        path + "/arms/" + arm,
        json={
            "probability": probability,
            "rationale": "Forecast using the frozen protocol.",
            "session_ref": session or f"session-{arm}",
            "cost_usd": cost_usd,
        },
    )


def test_preregistration_freezes_evidence_without_revealing_arms(client):
    base = trial(client)
    slug = event(client)
    path = f"{base}/events/{slug}"
    source = {
        "url": "https://example.com/launch",
        "title": "Vendor release schedule",
        "summary": "The vendor has not published a release date.",
        "source_cluster": "vendor",
        "available_at": datetime.now(UTC).isoformat(),
        "id": str(uuid4()),
    }
    assert client.post(f"/v1/events/{slug}/evidence", json=source).status_code == 201
    assert client.put(path, json={"evidence_ids": [str(uuid4())]}).status_code == 422
    packet = client.put(path, json={"evidence_ids": [source["id"]]})
    assert packet.status_code == 200, packet.text
    assert packet.json()["evidence"] == [
        source | {"available_at": source["available_at"].replace("+00:00", "Z")}
    ]
    assert client.put(path, json={}).status_code == 409
    assert forecast(client, path, "native", 0.45, "first").status_code == 200
    assert forecast(client, path, "adaptive", 0.7, "first").status_code == 409
    assert forecast(client, path, "native", 0.45, "first").status_code == 200
    assert forecast(client, path, "native", 0.55, "first").status_code == 409
    assert client.get(path).json() == packet.json()
    report = client.get(base + "/report").json()
    assert report["selection_coverage"] is None
    assert report["coverage"]["pending"] == 1
    assert report["awaiting_forecasts"] == [
        {
            "event_slug": slug,
            "seal_by": packet.json()["seal_by"],
            "missing_arms": ["adaptive"],
        }
    ]
    assert report["comparisons"] == []
    client.post("/dashboard/login", data={"token": "test-token"})
    page = client.get("/dashboard/experiments/" + base.rsplit("/", 1)[-1])
    assert "Awaiting forecasts" in page.text and slug in page.text
    assert forecast(client, path, "adaptive", 0.7, "second").status_code == 200
    report = client.get(base + "/report").json()
    assert report["coverage"]["pending"] == 1 and report["awaiting_forecasts"] == []


def test_group_weighted_scoring_requires_all_arms_before_the_outcome(client):
    base = trial(client, reviewed=True)
    shared_group = f"group-{uuid4()}"
    for group, control, adaptive in [
        (shared_group, 0.5, 0.9),
        (shared_group, 0.5, 0.8),
        (None, 0.5, 0.6),
    ]:
        slug = event(client, group=group)
        path = f"{base}/events/{slug}"
        assert client.put(path, json={}).status_code == 200
        assert forecast(client, path, "native", control).status_code == 200
        assert forecast(client, path, "adaptive", adaptive, cost_usd=0.02).status_code == 200
        assert forecast(client, path, "reviewed", 0.7).status_code == 200
        settle(client, slug)

    late_slug = event(client)
    late_path = f"{base}/events/{late_slug}"
    assert client.put(late_path, json={}).status_code == 200
    first = forecast(client, late_path, "native", 0.5)
    effective = datetime.fromisoformat(first.json()["recorded_at"])
    assert forecast(client, late_path, "adaptive", 0.99).status_code == 200
    settle(client, late_slug, effective=effective)
    assert forecast(client, late_path, "native", 0.5).status_code == 200

    report = client.get(base + "/report").json()
    assert report["coverage"] == {
        "enrolled": 4,
        "pending": 0,
        "void": 0,
        "incomplete": 1,
        "matched": 3,
    }
    control, adaptive, reviewed = report["results"]
    assert control["brier"] == pytest.approx(0.25)
    assert adaptive["brier"] == pytest.approx(((0.01 + 0.04) / 2 + 0.16) / 2)
    assert adaptive["groups"] == 2
    assert adaptive["log_loss_gain"] > 0
    assert adaptive["gain_intervals_95"]["brier"] == pytest.approx([0.09, 0.225])
    assert adaptive["gain_intervals_95"]["log_loss"][0] > 0
    assert control["gain_intervals_95"] is None
    assert adaptive["mean_cost_usd"] == 0.02
    assert control["mean_cost_usd"] is None
    (comparison,) = report["comparisons"]
    assert (comparison["baseline_arm"], comparison["arm"]) == ("adaptive", "reviewed")
    assert comparison["groups"] == 2
    assert comparison["brier_gain"] == pytest.approx(0.0025)
    assert comparison["log_loss_gain"] == pytest.approx(adaptive["log_loss"] - reviewed["log_loss"])
    assert comparison["gain_intervals_95"]["brier"] == pytest.approx([-0.065, 0.07])
    assert report["awaiting_forecasts"] == []
    client.post("/dashboard/login", data={"token": "test-token"})
    page = client.get("/dashboard/experiments/" + base.rsplit("/", 1)[-1])
    assert "Direct arm comparisons" in page.text and "+0.0025" in page.text


def test_experiment_refuses_enrollment_outside_the_preregistered_window(client):
    base = trial(client)
    for hours in (0.5, 5):
        slug = event(client, hours=hours)
        assert client.put(f"{base}/events/{slug}", json={}).status_code == 409


def test_candidate_universe_is_precommitted_and_exclusions_are_frozen(client):
    group = f"related-{uuid4()}"
    selected = event(client, group=group, hours=1.5)
    related = event(client, group=group, hours=2)
    surplus = event(client, hours=3)
    too_late = event(client, hours=0.5)
    future = event(client, hours=6, category="other")
    resolved = event(client, hours=4)
    settle(client, resolved)
    missing = f"missing-{uuid4()}"
    candidates = [surplus, related, missing, resolved, selected, too_late, future]
    digest = CandidateUniverse(candidates=candidates).fingerprint()
    base = trial(
        client,
        selection={
            "universe_sha256": digest,
            "universe_source": "https://example.com/candidate-snapshot",
            "max_per_category": 1,
        },
    )
    path = base + "/selection"
    report_path = base + "/report"
    assert client.get(report_path).json()["selection_coverage"]["status"] == "awaiting_selection"
    assert client.put(f"{base}/events/{selected}", json={}).status_code == 409
    assert client.put(path, json={"candidates": [selected]}).status_code == 409
    result = client.put(path, json={"candidates": candidates})
    assert result.is_success, result.text
    assert {row["slug"]: row["decision"] for row in result.json()["decisions"]} == {
        selected: "selected",
        related: "related_event_group",
        surplus: "category_limit",
        missing: "unregistered",
        resolved: "already_resolved",
        too_late: "sealing_deadline_passed",
        future: "selected",
    }
    coverage = client.get(report_path).json()["selection_coverage"]
    assert coverage["status"] == "sealed" and coverage["cutoff"] == result.json()["cutoff"]
    assert coverage["candidate_count"] == 7 and coverage["selected_count"] == 2
    assert [(item["event_slug"], item["status"]) for item in coverage["not_enrolled"]] == [
        (selected, "ready"),
        (future, "window_not_open"),
    ]
    for item in coverage["not_enrolled"]:
        assert datetime.fromisoformat(item["seal_by"]) - datetime.fromisoformat(
            item["opens_at"]
        ) == timedelta(hours=3)
    client.post("/dashboard/login", data={"token": "test-token"})
    page = client.get("/dashboard/experiments/" + base.rsplit("/", 1)[-1])
    assert "2 selected from 7 candidates" in page.text
    assert "Open for enrollment" in page.text and "Waiting for window" in page.text
    assert client.put(f"{base}/events/{surplus}", json={}).status_code == 409
    assert client.put(f"{base}/events/{selected}", json={}).status_code == 200
    settle(client, selected)
    settle(client, future)
    report = client.get(report_path).json()
    assert report["coverage"]["enrolled"] == 1
    assert [(item["event_slug"], item["status"])
            for item in report["selection_coverage"]["not_enrolled"]] == [(future, "resolved")]
    assert client.put(path, json={"candidates": candidates[::-1]}).json() == result.json()
    assert client.get(path).json() == result.json()


def test_experiment_dashboard_lists_trials_with_coverage_and_protocol(client):
    base = trial(client)
    slug = base.rsplit("/", 1)[-1]
    entries = client.get("/v1/experiments").json()
    assert any(row["slug"] == slug for row in entries)
    assert client.get("/dashboard/experiments", follow_redirects=False).status_code == 303
    client.post("/dashboard/login", data={"token": "test-token"})
    listing = client.get("/dashboard/experiments")
    assert listing.is_success and slug in listing.text
    page = client.get(f"/dashboard/experiments/{slug}")
    assert page.is_success
    assert "Preregistered protocol" in page.text and "No settled events" in page.text
