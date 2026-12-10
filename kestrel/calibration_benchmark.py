"""Offline chronological comparison of binary probability corrections."""

import json
import math
import sys
from bisect import bisect_right
from datetime import datetime
from functools import partial
from itertools import groupby, pairwise, product
from statistics import fmean
from typing import NamedTuple

from .calibration import (
    ALPHAS,
    LOG_LOSS_EPSILON,
    binary_losses,
    bootstrap_lower,
    cohort_fingerprint,
    eligible_cohort,
    loss,
    parse_observations,
    shrink,
)

VERSION = "calibration-benchmark-v1"
MINIMUM = {"train": 30, "tune": 20, "test": 20}


class Block(NamedTuple):
    low: float
    high: float
    positive: int
    total: int


class IsotonicFit(NamedTuple):
    cut_points: tuple
    probabilities: tuple

    def predict(self, probability):
        return self.probabilities[bisect_right(self.cut_points, probability)]


def fit_isotonic(rows):
    """Pool adjacent declining empirical rates, weighting every event group equally."""
    blocks = []
    for probability, matching in groupby(
        sorted(rows, key=lambda row: row.probability), key=lambda row: row.probability
    ):
        targets = [row.outcome for row in matching]
        blocks.append(Block(probability, probability, sum(targets), len(targets)))
        while len(blocks) > 1:
            left, right = blocks[-2:]
            if left.positive * right.total <= right.positive * left.total:
                break
            blocks[-2:] = [
                Block(
                    left.low, right.high, left.positive + right.positive, left.total + right.total
                )
            ]
    boundaries = tuple((left.high + right.low) / 2 for left, right in pairwise(blocks))
    return IsotonicFit(boundaries, tuple(block.positive / block.total for block in blocks))


def logistic_probability(probability, *, slope, offset):
    p = min(1 - LOG_LOSS_EPSILON, max(LOG_LOSS_EPSILON, probability))
    logit = math.log(p / (1 - p))
    return 1 / (1 + math.exp(-slope * logit - offset))


def fit_logistic(rows):
    """Fit a monotone logit curve on a predetermined, small grid."""
    slopes = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
    offsets = (0.0, -0.25, 0.25, -0.5, 0.5, -1.0, 1.0)

    def objective(parameters):
        slope, offset = parameters
        fitted_loss = fmean(
            (logistic_probability(row.probability, slope=slope, offset=offset) - row.outcome) ** 2
            for row in rows
        )
        return fitted_loss, abs(slope - 1) + abs(offset)

    return min(product(slopes, offsets), key=objective)


def score_rows(rows, predict):
    scores = [binary_losses(predict(row.probability), row.outcome) for row in rows]
    return {
        "brier": fmean(score[0] for score in scores),
        "log_loss": fmean(score[1] for score in scores),
    }


def benchmark(rows, *, cutoff, exclude_group):
    if cutoff.utcoffset() is None:
        raise ValueError("Use a timezone-aware cohort cutoff")
    cohort = eligible_cohort(rows, cutoff=cutoff, exclude_group=exclude_group)
    report = {
        "version": VERSION,
        "status": "insufficient_groups",
        "cutoff": cutoff.isoformat(),
        "groups": len(cohort),
        "fingerprint": cohort_fingerprint(cohort),
    }
    if len(cohort) < sum(MINIMUM.values()):
        return report

    tune_start = len(cohort) // 2
    test_start = len(cohort) * 3 // 4
    first_tune, first_test = cohort[tune_start].as_of, cohort[test_start].as_of
    train = [row for row in cohort[:tune_start] if row.resolution_recorded < first_tune]
    tune = [row for row in cohort[tune_start:test_start] if row.resolution_recorded < first_test]
    test = cohort[test_start:]
    partitions = {"train": train, "tune": tune, "test": test}
    report.update(
        partition_groups={name: len(part) for name, part in partitions.items()},
        tune_start=first_tune.isoformat(),
        test_start=first_test.isoformat(),
        train_embargoed=tune_start - len(train),
        tune_embargoed=test_start - tune_start - len(tune),
    )
    if any(len(part) < MINIMUM[name] for name, part in partitions.items()):
        return {**report, "status": "insufficient_partition_groups"}
    if any(len({row.outcome for row in part}) < 2 for part in (train, tune)):
        return {**report, "status": "outcome_diversity_required"}

    alpha = min(ALPHAS, key=lambda a: (loss(train, a), -a))
    slope, offset = fit_logistic(train)
    isotonic = fit_isotonic(train)
    candidates = {
        "identity": lambda probability: probability,
        "shrink": partial(shrink, alpha=alpha),
        "logit-grid": partial(logistic_probability, slope=slope, offset=offset),
        "isotonic": isotonic.predict,
    }
    tuning = {name: score_rows(tune, predict) for name, predict in candidates.items()}
    selected = min(candidates, key=lambda name: tuning[name]["brier"])
    baseline = score_rows(test, candidates["identity"])
    challenger = score_rows(test, candidates[selected])
    gains = [
        (row.probability - row.outcome) ** 2
        - (candidates[selected](row.probability) - row.outcome) ** 2
        for row in test
    ]
    return {
        **report,
        "status": "evaluated",
        "selected": selected,
        "tuning_scores": tuning,
        "training_shrink_alpha": alpha,
        "training_logit": {"slope": slope, "offset": offset},
        "test": {
            "baseline": baseline,
            "selected": challenger,
            "distinct_outcomes": len({row.outcome for row in test}),
            "brier_gain": baseline["brier"] - challenger["brier"],
            "log_loss_gain": baseline["log_loss"] - challenger["log_loss"],
            "brier_gain_lower_95": bootstrap_lower(gains),
        },
    }


def main():
    payload = json.load(sys.stdin)
    if payload.get("blocked_reason"):
        print(json.dumps({"version": VERSION, "status": payload["blocked_reason"]}))
        return
    result = benchmark(
        parse_observations(payload["observations"]),
        cutoff=datetime.fromisoformat(payload["cutoff"]),
        exclude_group=payload["exclude_group"],
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
