# Forecast Kestrel

Use the service's OpenAPI at `/openapi.json` for request schemas. Run the CLI with
`KESTREL_API_URL` and `KESTREL_API_TOKEN` from the operator's environment. Use the same
slug when retrying event creation and the same UUID when retrying evidence or forecast writes.

For a standalone plain-language question, use `PUT /v1/questions/{uuid}` with
`{"question": "..."}` and an optional `timezone` or aware `deadline`. Use `?wait=false` and
`GET /v1/questions/{uuid}` for longer requests. Read the returned event, source links and
deadline basis before quoting `forecast.probability`. Preserve the job UUID on a retry.

Choose methods adaptively; the listed methods are optional tools, not a mandatory checklist.
See [design philosophy](docs/design-philosophy.md) for the scientific guardrails and empirical learning policy.

1. Convert the prompt into a binary event with an explicit deadline, time zone, evidence source,
   and criteria for Yes, No, and void. Use the same event group for related expiry contracts.
2. Register dated evidence. Group syndicated and derivative coverage under the originating
   source cluster. Record when a source became available and let the service timestamp ingestion.
3. Submit the first probability before seeing any market quote. Record the information cut-off,
   the method, the evidence IDs, the base rate and competing explanations in the rationale.
4. Submit a separate reviewed version with counterevidence and a parent ID. A Bayesian update
   carries forward evidence IDs and records its likelihood ratio and assumptions.
5. Resolve only against the registered rules. Use legacy for imported forecasts and replay for
   retrospective runs. Keep those cohorts separate from prospective forecasts.

The automated run endpoint is `PUT /v1/events/{slug}/runs/{uuid}`. It works for both custom
and market events. For market events, use `POST /v1/markets/import` with the exact contract URL
and verify the deadline against the full rules. A scheduled retry reuses its run UUID. A new
observation or forecasting round gets a new UUID. Use trusted sources with price information
removed when preparing the evidence for model requests.

Keep tokens, database credentials, and user-supplied evidence out of the public repository.
Run `python -m ruff check .` and the PostgreSQL integration tests before publishing a change.

## ChatGPT Agent mode (repository-only, no paid API)

When the user supplies a natural-language forecast question in ChatGPT and asks to use this
repository, the agent may execute forecast-v2 in the conversation using its own available
research tools. This mode requires neither an OpenAI API key nor a running Kestrel server.

- Read this protocol and the stage instructions in `kestrel/predictor.py`. Resolve ambiguity
  by stating reasonable explicit assumptions; ask only when the event cannot be defined.
- For a timing question, define a shared event group and binary deadlines in a stated timezone.
  Report mutually exclusive time buckets summing to 100%, and monotonically increasing
  cumulative probabilities. Define Yes, No, and void before forecasting.
- Collect dated, traceable primary sources when available. Record evidence identifiers,
  source clusters, availability dates, information cutoff, and relevant facts. Do not invent
  empirical base rates or treat syndicated reports as independent evidence.
- Before consulting market prices, produce the blind estimate and rationale using the
  outside view, reference classes and competing hypotheses. Preserve that estimate.
- Perform the reviewed stage against counterevidence, assumptions, resolution criteria and
  source dependence; retain both probabilities and explain changes. If the same model performs
  both stages, label the review as self-review, not independent model validation.
- Return the forecast, confidence limitations, sources, and specific evidence that would
  warrant an update. Label probabilities as subjective unless calibration is demonstrated.
- If an authenticated Kestrel service is available and the user authorizes persistence,
  use the manual event/evidence/forecast endpoints with stable identifiers, preserving stage
  provenance. Otherwise return a chat-only result; never claim a ledger write, a server run,
  or an independent reviewer that did not occur. Do not commit private questions, evidence,
  credentials, or user records to this public repository. This mode does not trade or sign
  transactions.

## Empirical feedback and portable execution

- Select methods according to evidence and problem type; direct evidence can be enough.
- Identify the actual model/version and method for each reviewed forecast, not just a brand.
  Use the exact `unverified` method segment when the model ID is unknown, for example
  `chatgpt/unverified/forecast-v2`. Register all related deadlines in one group before forecasting.
- When a private authenticated service is configured, POST the raw reviewed forecast first,
  then POST /v1/events/{slug}/forecasts/{forecast_id}/calibration. Report the raw and approved
  calibrated values separately. Never invent historical observations or force a correction.
- Without the service, the standard-library kestrel/calibration.py and kestrel/math_tools.py
  can run locally in Python. Use an authentic point-in-time cohort of the exact method,
  category, and horizon; if no such cohort is available, leave the raw probability unchanged.
- Log calibration eligibility and report why no correction was applied. Revalidate whenever
  the model or protocol changes. No claim of improved accuracy without prospective evidence.

For timing distributions, keep the raw coherent distribution unless a jointly validated
calibration can preserve monotonic cumulative probabilities. Do not splice independent
binary corrections into a distribution without checking coherence.

## Private direct SQL connector (no API service)

If the operator has provisioned a private Kestrel PostgreSQL database, discover it using
the authenticated connector and read [the direct ledger protocol](docs/agent-ledger.md).
This is the preferred route when the user asks ChatGPT itself to forecast and save it.
For follow-up work, read the private `kestrel_agent.followup_queue()` when available.
Register event and evidence, read the database cutoff, seal blind **before** review,
seal reviewed, then export the exact calibration packet and run the canonical portable
Python adapter. Save the genuine report, including rejected gates. Do not publish
private records or bypass validation with direct writes. Do not claim persistence or
calibration unless the respective operation succeeded. If the user requests a private
forecast only or no storage, respect that choice. For unknown model version, don't
pool with verified cohorts or activate a learned correction.
