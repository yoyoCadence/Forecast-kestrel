import math

import pytest

from kestrel.math_tools import bayes_odds, scenario_probability, weibull_conditional_cdf


def test_bayes_odds_matches_odds_form():
    # Prior 0.2 is odds 1:4; a likelihood ratio of 3 gives odds 3:4.
    assert bayes_odds(0.2, 3) == pytest.approx(3 / 7)
    assert bayes_odds(0.5, 1) == pytest.approx(0.5)


@pytest.mark.parametrize("prior", [0, 1])
def test_bayes_odds_keeps_certain_priors(prior):
    assert bayes_odds(prior, 1e9) == prior
    assert bayes_odds(prior, 1e-9) == prior


def test_bayes_odds_is_stable_for_extreme_ratios():
    # The log-odds form must not overflow and must stay inside [0, 1].
    high = bayes_odds(0.5, 1e300)
    low = bayes_odds(0.5, 1e-300)
    assert 1 - 1e-12 < high <= 1
    assert 0 <= low < 1e-12


@pytest.mark.parametrize(
    "prior, ratio",
    [(-0.1, 1), (1.1, 1), (0.5, 0), (0.5, -2), (0.5, math.inf), (0.5, math.nan)],
)
def test_bayes_odds_rejects_invalid_input(prior, ratio):
    with pytest.raises(ValueError):
        bayes_odds(prior, ratio)


def test_weibull_conditional_cdf():
    # Shape 1 is exponential and memoryless.
    assert weibull_conditional_cdf(3, 2, 1, 1) == pytest.approx(1 - math.exp(-1))
    assert weibull_conditional_cdf(5, 5, 2, 1.5) == 0
    assert weibull_conditional_cdf(1e6, 0, 1, 2) == pytest.approx(1)


@pytest.mark.parametrize(
    "time, elapsed, scale, shape",
    [(1, 2, 1, 1), (1, -1, 1, 1), (2, 1, 0, 1), (2, 1, 1, 0), (math.inf, 0, 1, 1),
     (2, 1, math.nan, 1)],
)
def test_weibull_rejects_invalid_input(time, elapsed, scale, shape):
    with pytest.raises(ValueError):
        weibull_conditional_cdf(time, elapsed, scale, shape)


def test_scenario_probability_weights_each_scenario():
    assert scenario_probability([(0.25, 1), (0.75, 0.2)]) == pytest.approx(0.4)
    assert scenario_probability(iter([(1, 0.3)])) == pytest.approx(0.3)


@pytest.mark.parametrize(
    "rows",
    [[], [(0.5, 0.5)], [(0.5, 0.5), (0.6, 0.5)], [(1.2, 0.5), (-0.2, 0.5)],
     [(1, 1.5)], [(1, math.nan)]],
)
def test_scenario_probability_rejects_invalid_scenarios(rows):
    with pytest.raises(ValueError):
        scenario_probability(rows)
