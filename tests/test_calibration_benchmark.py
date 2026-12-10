from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from kestrel.calibration import Observation
from kestrel.calibration_benchmark import benchmark, fit_isotonic, logistic_probability

ORIGIN = datetime(2025, 1, 1, tzinfo=UTC)
CUTOFF = ORIGIN + timedelta(days=200)


def observations(size=100):
    return [
        Observation(
            group=f"group-{i}",
            forecast_id=str(i),
            as_of=ORIGIN + timedelta(days=i),
            forecast_recorded=ORIGIN + timedelta(days=i, hours=1),
            resolved_at=ORIGIN + timedelta(days=i, hours=2),
            resolution_recorded=ORIGIN + timedelta(days=i, hours=3),
            probability=0.25 if i % 2 == 0 else 0.75,
            outcome=i % 2,
        )
        for i in range(size)
    ]


def test_altering_test_outcomes_cannot_reselect_the_challenger():
    rows = observations()
    first = benchmark(rows, cutoff=CUTOFF, exclude_group="current")
    changed = [*rows[:75], *[replace(row, outcome=1 - row.outcome) for row in rows[75:]]]
    second = benchmark(changed, cutoff=CUTOFF, exclude_group="current")
    assert first["partition_groups"] == {"train": 50, "tune": 25, "test": 25}
    assert first["selected"] == second["selected"] == "isotonic"
    assert first["tuning_scores"] == second["tuning_scores"]
    assert "logit-grid" in first["tuning_scores"]
    assert first["test"]["brier_gain"] == pytest.approx(0.0625)
    assert second["test"]["brier_gain"] < 0


def test_embargoes_late_labels_and_deduplicates_groups():
    rows = observations()
    later = replace(rows[1], resolution_recorded=ORIGIN + timedelta(days=60))
    tuning_later = replace(rows[51], resolution_recorded=ORIGIN + timedelta(days=76))
    duplicate = replace(rows[96], group=rows[0].group)
    report = benchmark(
        [rows[0], later, *rows[2:51], tuning_later, *rows[52:], duplicate],
        cutoff=CUTOFF,
        exclude_group="current",
    )
    assert report["status"] == "evaluated"
    assert report["groups"] == 100
    assert report["partition_groups"] == {"train": 49, "tune": 24, "test": 25}
    assert report["train_embargoed"] == report["tune_embargoed"] == 1
    without_labels = [
        replace(row, resolution_recorded=ORIGIN + timedelta(days=60)) if index < 25 else row
        for index, row in enumerate(rows)
    ]
    assert benchmark(without_labels, cutoff=CUTOFF, exclude_group="current")["status"] == (
        "insufficient_partition_groups"
    )


def test_isotonic_pooling_with_ties_produces_monotonic_predictions():
    rows = [
        replace(row, probability=p, outcome=y)
        for row, (p, y) in zip(observations(5), [(0.1, 0), (0.2, 1), (0.2, 1), (0.4, 0), (0.6, 1)])
    ]
    fitter = fit_isotonic(rows)
    assert [fitter.predict(p) for p in [0, 0.1, 0.2, 0.3, 0.4, 0.6, 1]] == pytest.approx(
        [0, 0, 2 / 3, 2 / 3, 2 / 3, 1, 1]
    )


def test_logistic_fit_is_finite_and_monotone_at_extreme_inputs():
    predictions = [logistic_probability(p, slope=2, offset=-1) for p in (0, 0.5, 1)]
    assert 0 < predictions[0] < predictions[1] < predictions[2] < 1
