from datetime import UTC, datetime, timedelta

import pytest

from kestrel.calibration import Observation, calibrate, horizon_bucket
from kestrel.math_tools import bayes_odds, scenario_probability, weibull_conditional_cdf

START = datetime(2020, 1, 1, tzinfo=UTC)
CUTOFF = START + timedelta(days=1000)


def observations(n=100, *, accurate=False):
    rows = []
    for i in range(n):
        time = START + timedelta(days=3 * i)
        outcome = i % 2
        p = (0.9 if outcome else 0.1) if accurate else 0.95
        rows.append(Observation(
            str(i), str(i), time, time + timedelta(hours=1),
            time + timedelta(days=1), time + timedelta(days=2), p, outcome,
        ))
    return rows


def test_improvement_activates_only_after_holdout():
    report = calibrate(0.9, observations(), cutoff=CUTOFF, exclude_group="target")
    assert report["approved"]
    assert report["probability"] < 0.9
    assert report["bootstrap_gain_lower"] > 0
    assert report["training_groups"] == 60
    assert report["validation_groups"] == 40
    assert report == calibrate(0.9, observations(), cutoff=CUTOFF, exclude_group="target")


def test_accurate_forecast_is_not_modified():
    report = calibrate(0.9, observations(accurate=True), cutoff=CUTOFF, exclude_group="target")
    assert not report["approved"]
    assert report["probability"] == 0.9


def test_groups_future_and_target_excluded():
    rows = observations(49)
    future = Observation("future", "future", CUTOFF, CUTOFF, CUTOFF, CUTOFF, .9, 1)
    report = calibrate(.9, rows * 20 + [future], cutoff=CUTOFF, exclude_group="1")
    assert report["groups"] == 48
    assert not report["approved"]


def test_training_labels_must_precede_validation():
    rows = observations()
    rows = [Observation(
        r.group, r.forecast_id, r.as_of, r.forecast_recorded,
        CUTOFF - timedelta(days=2), CUTOFF - timedelta(days=1), r.probability, r.outcome,
    ) for r in rows]
    report = calibrate(.9, rows, cutoff=CUTOFF, exclude_group="target")
    assert report["reason"] == "insufficient_pre_holdout_labels"
    assert report["probability"] == .9


def test_optional_math_tools():
    assert bayes_odds(.43, 3) == pytest.approx(.6935483871)
    assert weibull_conditional_cdf(2, 2, 7, 4) == 0
    assert 0 < weibull_conditional_cdf(7, 2, 7, 4) < 1
    assert scenario_probability([(0.4, .75), (.35, .3), (.25, .1)]) == pytest.approx(.43)
    assert horizon_bucket(168) == 168
    with pytest.raises(ValueError):
        scenario_probability([(.5, .5)])


def test_policy_evaluation_without_a_market_and_no_selection_bias():
    from kestrel.evaluation import evaluate_learning

    deadline = START + timedelta(days=10)
    as_of = deadline - timedelta(days=2, hours=1)
    rows = []
    for i, outcome in enumerate(("no", "yes")):
        event = {"deadline": deadline.isoformat(), "group": str(i), "category": "hardware"}
        resolution = {"outcome": outcome, "effective_at": deadline.isoformat()}
        raw = {
            "id": f"raw-{i}", "stage": "reviewed", "method": "fixture-v2",
            "as_of": as_of.isoformat(), "probability": 0.9,
        }
        rows.append({"slug": str(i), "event": event, "resolution": resolution,
                     "forecast": raw, "recorded_at": as_of, "version": 1})
        if i == 0:
            child = {**raw, "id": "child", "stage": "calibrated",
                     "parent_id": "raw-0", "probability": 0.6}
            rows.append({**rows[-1], "forecast": child, "version": 2})
    result = next(r for r in evaluate_learning(rows, "live", 48, 24) if r["slice"] == "all")
    assert result["groups"] == 2
    assert result["adjusted_groups"] == 1
    assert result["raw_brier"] == pytest.approx(.41)
    assert result["policy_brier"] == pytest.approx(.185)
    assert result["brier_gain"] == pytest.approx(.225)
    assert evaluate_learning(rows, "replay", 48, 24) == []
