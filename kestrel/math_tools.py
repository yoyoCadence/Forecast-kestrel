"""Optional deterministic methods, not mandatory forecast steps."""
import math


def bayes_odds(prior, likelihood_ratio):
    if not 0 <= prior <= 1 or not math.isfinite(likelihood_ratio) or likelihood_ratio <= 0:
        raise ValueError("Invalid prior or likelihood ratio")
    if prior in (0, 1):
        return prior
    log_odds = math.log(prior) - math.log1p(-prior) + math.log(likelihood_ratio)
    if log_odds >= 0:
        return 1 / (1 + math.exp(-log_odds))
    odds = math.exp(log_odds)
    return odds / (1 + odds)


def weibull_conditional_cdf(time, elapsed, scale, shape):
    """P(T <= time | T > elapsed), with externally justified parameters."""
    if (not all(map(math.isfinite, (time, elapsed, scale, shape)))
            or elapsed < 0 or scale <= 0 or shape <= 0 or time < elapsed):
        raise ValueError("Invalid Weibull parameters or time")
    delta = (time / scale) ** shape - (elapsed / scale) ** shape
    return -math.expm1(-delta)


def scenario_probability(scenarios):
    """Sum of mutually exclusive, exhaustive scenario-weighted probabilities."""
    rows = list(scenarios)
    if not rows or any(not 0 <= w <= 1 or not 0 <= p <= 1 for w, p in rows):
        raise ValueError("Invalid scenario")
    if not math.isclose(math.fsum(w for w, _ in rows), 1, abs_tol=1e-9):
        raise ValueError("Scenario weights must sum to one")
    return math.fsum(w * p for w, p in rows)
