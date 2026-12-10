"""Dependency-free, conservative calibration for live binary predictions.

The raw forecast is never overwritten. A candidate must beat identity on a
chronological, group-disjoint holdout before it can affect a new forecast.
"""
import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass
from datetime import datetime
from statistics import fmean

VERSION = "shrink-v1"
ALPHAS = (1.0, 0.9, 0.75, 0.5, 0.25)
MIN_TRAIN = 30
MIN_VALIDATION = 20
MIN_GAIN = 0.005
LOG_LOSS_EPSILON = 1e-6


def horizon_bucket(hours):
    if not math.isfinite(hours) or hours <= 0:
        raise ValueError("Horizon must be positive and finite")
    return next((limit for limit in (24, 168, 720, 2160, 8760) if hours <= limit), "long")


def shrink(probability, alpha):
    if not 0 <= probability <= 1 or not 0 <= alpha <= 1:
        raise ValueError("Probability and alpha must be in [0, 1]")
    return 0.5 + alpha * (probability - 0.5)


@dataclass(frozen=True)
class Observation:
    group: str
    forecast_id: str
    as_of: datetime
    forecast_recorded: datetime
    resolved_at: datetime
    resolution_recorded: datetime
    probability: float
    outcome: int

    def __post_init__(self):
        dates = (self.as_of, self.forecast_recorded, self.resolved_at, self.resolution_recorded)
        if any(date.utcoffset() is None for date in dates):
            raise ValueError("Observation timestamps must be timezone-aware")
        if not 0 <= self.probability <= 1 or self.outcome not in (0, 1):
            raise ValueError("Invalid binary observation")


def binary_losses(probability, target):
    correct = probability if target else 1 - probability
    return (probability - target) ** 2, -math.log(max(LOG_LOSS_EPSILON, correct))


def loss(rows, alpha=1.0):
    return fmean((shrink(row.probability, alpha) - row.outcome) ** 2 for row in rows)


def bootstrap_lower(gains):
    """Fixed-seed paired group bootstrap; screening heuristic, not a guarantee."""
    rng = random.Random(20261209)
    draws = sorted(fmean(rng.choices(gains, k=len(gains))) for _ in range(2000))
    return draws[99]


def eligible_cohort(rows, *, cutoff, exclude_group):
    """Keep one pre-outcome forecast per event group with its label available by cutoff."""
    eligible = [
        row for row in rows
        if row.group != exclude_group
        and row.as_of <= row.forecast_recorded < row.resolved_at
        and row.resolved_at <= row.resolution_recorded < cutoff
    ]
    eligible.sort(key=lambda row: (row.as_of, row.forecast_recorded, row.forecast_id))
    unique = {}
    for row in eligible:
        unique.setdefault(row.group, row)
    return list(unique.values())


def cohort_fingerprint(cohort):
    fingerprint_rows = [
        {key: value.isoformat() if isinstance(value, datetime) else value
         for key, value in asdict(row).items()}
        for row in cohort
    ]
    return hashlib.sha256(
        json.dumps(fingerprint_rows, sort_keys=True).encode()
    ).hexdigest()


def calibrate(probability, rows, *, cutoff, exclude_group):
    """Return an auditable proposal; identity is the default and failure fallback.

    Caller supplies a single method/category/horizon cohort. Only the earliest
    eligible forecast per group is used, so multiple deadlines cannot inflate n.
    """
    if cutoff.utcoffset() is None or not 0 <= probability <= 1:
        raise ValueError("Use a timezone-aware cutoff and a valid probability")
    cohort = eligible_cohort(rows, cutoff=cutoff, exclude_group=exclude_group)
    fingerprint = cohort_fingerprint(cohort)
    report = {
        "version": VERSION, "cutoff": cutoff.isoformat(), "fingerprint": fingerprint,
        "groups": len(cohort), "training_groups": 0, "validation_groups": 0,
        "approved": False, "reason": "insufficient_groups", "alpha": 1.0,
        "raw_probability": probability, "probability": probability,
    }
    if len(cohort) < MIN_TRAIN + MIN_VALIDATION:
        return report
    # Newest 40% (at least 20 groups) are validation; purge labels that would
    # not have been available at the first validation forecast's information cutoff.
    size = max(MIN_VALIDATION, math.ceil(len(cohort) * 0.4))
    validation = cohort[-size:]
    boundary = validation[0].as_of
    training = [row for row in cohort[:-size] if row.resolution_recorded < boundary]
    report.update(training_groups=len(training), validation_groups=len(validation),
                  validation_start=boundary.isoformat())
    if len(training) < MIN_TRAIN:
        report["reason"] = "insufficient_pre_holdout_labels"
        return report
    if len({row.outcome for row in training}) < 2 or len({row.outcome for row in validation}) < 2:
        report["reason"] = "outcome_diversity_required"
        return report
    alpha = min(ALPHAS, key=lambda a: (loss(training, a), -a))
    raw_loss = loss(validation)
    candidate_loss = loss(validation, alpha)
    gains = [(row.probability - row.outcome) ** 2 -
             (shrink(row.probability, alpha) - row.outcome) ** 2 for row in validation]
    gain = raw_loss - candidate_loss
    lower = bootstrap_lower(gains)
    report.update(candidate_alpha=alpha, raw_brier=raw_loss, candidate_brier=candidate_loss,
                  brier_gain=gain, bootstrap_gain_lower=lower)
    if alpha == 1 or gain < MIN_GAIN or lower <= 0:
        report["reason"] = "no_validated_improvement"
        return report
    report.update(approved=True, reason="holdout_gain", alpha=alpha,
                  probability=shrink(probability, alpha))
    return report


def parse_observations(payload):
    return [
        Observation(**{
            key: datetime.fromisoformat(value) if key in {
                "as_of", "forecast_recorded", "resolved_at", "resolution_recorded"
            } else value
            for key, value in item.items()
        }) for item in payload
    ]


def main():
    """Read JSON from stdin, write JSON to stdout; no third-party dependencies."""
    import sys

    payload = json.load(sys.stdin)
    rows = parse_observations(payload["observations"])
    print(json.dumps(calibrate(payload["probability"], rows,
                               cutoff=datetime.fromisoformat(payload["cutoff"]),
                               exclude_group=payload["exclude_group"]), indent=2))


if __name__ == "__main__":
    main()
