# Design philosophy: adaptive reasoning, scientific guardrails, empirical learning

Decision record ADR-001 | 2026-12-09

## Why this exists

A repository of forecasting prompts alone does not establish superior prediction
accuracy. Stronger foundation models may outperform rigid procedures. Kestrel's
purpose is to **measure and improve forecasting**, not dictate how every model thinks.

Before this change Kestrel measured Brier loss and calibration buckets, but had no
mechanism to learn a validated correction and apply it to a subsequent forecast.
A fixed 50/50 market blend and a second model call are hypotheses, not established alpha.

## Architecture

1. **Adaptive Reasoning**: the model chooses methods appropriate to the problem,
   evidence, and computational budget. Reference classes, causal reasoning, Fermi
   estimation, survival analysis, scenario trees, simulation, direct source checks,
   and new methods are options, not a mandatory checklist. Explain the choice,
   assumptions, limitations, and any methodological departure. Do not invent data
   or run an elaborate model on inadequate samples.
2. **Scientific Guardrails**: define the event and resolution criteria before estimating,
   timestamp evidence and forecast versions, separate market quotes from blind analysis,
   distinguish prospective forecasts from retrospective replays, and document the model
   and method. Preserve raw forecasts, counterevidence, and any revisions. An independent
   reviewer is not the same as a self-review. Rules are for integrity and testability,
   not compulsory reasoning techniques.
3. **Empirical Learning**: learn on resolved live forecasts only, compare against a
   baseline on unseen chronological groups, activate a correction only if it passes
   predetermined tests, retain the original probability, and evaluate the corrected
   forecast prospectively. A failed gate is a result, not a reason to lower the bar.

## First operational feedback loop

The versioned shrink-v1 algorithm chooses a shrinkage factor toward 0.5 from a fixed
candidate grid using training Brier loss. The cohort matches the exact raw model/method,
category and horizon bucket (up to 24h, 7d, 30d, 90d, 365d, or longer).
Use the earliest eligible observation per event group; exclude the current group and
anything not settled and recorded before the new forecast cutoff. Hold out the latest
40% (at least 20 groups), remove training labels not known before the first holdout
forecast, require at least 30 training groups and both outcomes in both partitions.
Do not refit after validation. Require holdout Brier gain >= 0.005 and positive
one-sided 95% paired group-bootstrap screening bound. Identity is always a candidate.
If the gate fails, return the untouched probability and reason.

These thresholds are engineering safeguards, not statistically optimized constants.
Repeated rolling holdout reuse can overfit; the bootstrap does not eliminate dependence
between groups or multiple-testing bias. Prospective calibrated forecasts must be
compared against their raw parents. A correction is limited to its cohort and version;
it must never be advertised as generally improving accuracy from synthetic tests.

The API computes a correction after raw review, records an approved correction as a
separate child stage, and returns the report even when no correction is approved.
Manual ChatGPT forecasts can use the same authenticated endpoint without model API
calls. The standard-library calibration and math modules also run in an isolated
Python environment with an operator-supplied snapshot; this is not a database write.

## Roadmap and evaluation

- P0: preserve raw predictions, method/model identity, resolution provenance; allow
  repository-only ChatGPT use, portable math, and an independently provisioned private
  database. No credentials or personal forecast ledger in public GitHub.
- P0: compare native model, fixed protocol, adaptive protocol, and empirically
  corrected protocol with matched events, information cutoff, resources and scoring
  horizon; use independent sessions and prospectively sealed predictions. The
  [experiment registry](experiments.md) implements preregistration, packet freezing,
  coverage and paired scoring. Running independent forecast sessions remains an
  operator responsibility.
- P1: deploy and validate the private persistence path; extend the initial non-market evaluation
  dashboard and paired calibrated-vs-raw summaries, and build automated
  resolution verification. Market payout verification and a private resolution queue
  are implemented. Custom outcomes and effective times still require source-based
  operator verification. Include Log Loss, Brier, calibration, costs and uncertainty.
- P1: test more expressive calibration (logistic/isotonic), learned blend weights,
  and other methods only with nested or fresh time-separated evaluation. Maintain
  a final untouched prospective test stream; do not tune on the reporting holdout.
- P2: method selection from measured out-of-sample results; retire losing variants and
  revalidate on new foundation models. No automatic trading or unverified performance
  claims.

The initial prospective policy comparison scores all eligible raw reviewed forecasts, including
unadjusted cases and custom questions with no market quote. Method/version and category
cohorts are reported separately. The forecast-v2 prompt does not pool with v1.

This is the initial feedback loop, not proof of forecasting superiority.

For multi-deadline timing questions, binary calibration is not a joint survival model.
Different horizon buckets can produce non-monotonic cumulative probabilities. Do not
publish independently corrected timing buckets as a distribution without a separate
validated coherence procedure; preserve the raw coherent distribution in the meantime.

## Phase 3: private durable memory

Keep the private ledger outside the public source repository. The authenticated
direct SQL path and dependency-free Python adapter allow ChatGPT research and reasoning
to reuse the same PostgreSQL data and the existing learning gate without a hosted
model API. The owner remains a trusted operator; database guards ensure structural
consistency, not independent verification of externally executed Python or evidence.
See [agent-ledger.md](agent-ledger.md). This is infrastructure, not a measured
accuracy gain.

## Offline challenger benchmark

Run `python -m kestrel.calibration_benchmark < packet.json` on a private
point-in-time calibration packet exported by the current ledger. This exploratory
tool compares identity, shrinkage, a monotone logistic grid and isotonic regression. Use only authentic
resolved live records for the same method, category and horizon, and keep
candidate selection away from future results.

The first half fits the candidates. The next quarter selects the lowest Brier
score, with simpler candidates winning ties. The last quarter compares only that
preselected candidate with identity. Earlier partitions discard any outcome
whose label was recorded at or after the next partition began. The result stores
a cohort fingerprint, post-embargo group counts, Brier and Log Loss, and a
descriptive one-sided group-bootstrap bound for Brier gain. Small partitions or
single-outcome fitting and selection partitions return an insufficiency status.
The test records its outcome diversity alongside its scores. Keep the final sample untouched when
changing benchmark rules. Isotonic can overfit small cohorts. The benchmark
reports results for review and does not alter any stored prediction or policy.
See [scikit-learn's calibration guide](https://scikit-learn.org/stable/modules/calibration.html#isotonic).
