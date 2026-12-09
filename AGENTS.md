# Forecast Kestrel

Use the service's OpenAPI at `/openapi.json` for request schemas. Run the CLI with
`KESTREL_API_URL` and `KESTREL_API_TOKEN` from the operator's environment. Use the same
slug when retrying event creation and the same UUID when retrying evidence or forecast writes.

For a standalone plain-language question, use `PUT /v1/questions/{uuid}` with
`{"question": "..."}` and an optional `timezone` or aware `deadline`. Use `?wait=false` and
`GET /v1/questions/{uuid}` for longer requests. Read the returned event, source links and
deadline basis before quoting `forecast.probability`. Preserve the job UUID on a retry.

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
