# Forecast Kestrel

An API and append-only ledger for publishing binary event forecasts, tracking new evidence,
and measuring how well past probabilities predicted real outcomes.

## Run locally

Use Python 3.11+ and a dedicated PostgreSQL database.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
export KESTREL_DATABASE_URL=postgresql://localhost/kestrel
export KESTREL_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn kestrel.api:create_app --factory
```

The app applies its migrations on startup. Open `http://127.0.0.1:8000/` and sign in with
`KESTREL_API_TOKEN` to see events, evidence, forecast revisions and evaluation. Visit
`http://127.0.0.1:8000/docs` for the API reference, or use
`kestrel GET /v1/events`. Set `KESTREL_API_URL` to use the CLI with a remote HTTPS service.
All event data is behind bearer authorization.

| Action | Path |
| --- | --- |
| Create or list binary events | `POST /v1/events` or `GET /v1/events` |
| Read evidence, forecast revisions, and resolution | `GET /v1/events/{slug}` |
| Record a new evidence item | `POST /v1/events/{slug}/evidence` |
| Seal a forecast or record a revision | `POST /v1/events/{slug}/forecasts` |
| Settle the event | `PUT /v1/events/{slug}/resolution` |
| Compute per-forecast Brier loss | `GET /v1/events/{slug}/scores` |
| Import one Polymarket contract | `POST /v1/markets/import` |
| Run or retrieve an automated forecast | `PUT` or `GET /v1/events/{slug}/runs/{uuid}` |

See [AGENTS.md](AGENTS.md) for the forecasting protocol. API input uses aware timestamps and
probabilities from 0 to 1. Record source provenance and an effective resolution time for scoring.
Immutable operations return the original record on an identical retry and a conflict for
a reused identifier with a different payload. Legacy imports and historical replays carry distinct
labels in the score response.

## Automated forecasting

Set `OPENAI_API_KEY` before launching the server. Optional `KESTREL_FORECAST_MODEL` and
`KESTREL_REVIEW_MODEL` select separate model IDs. Both default to `gpt-6.1-terra` with different
prompts and independent API requests.

Import a binary Polymarket contract by supplying its exact URL, a local slug, a category, an event
group, and the deadline confirmed from the resolution rules. Market metadata sometimes uses a
different date convention from the rules, so the API requires a deliberate deadline. For example:

```json
{
  "url": "https://polymarket.com/event/gta-vi-online-released-by/gta-vi-online-released-by-june-30-2027",
  "slug": "gta-online-june-2027",
  "category": "games",
  "group": "gta-online-release",
  "deadline": "2027-07-01T00:00:00-04:00"
}
```

Register evidence and then call `PUT /v1/events/{slug}/runs/{uuid}`. Reuse the UUID on retry.
The service freezes the information cut-off, evidence IDs and model settings. For a market it
captures both books and withholds them from both model prompts. After review, it records the Yes
midpoint and a 50/50 pooled forecast when a usable midpoint was captured within five minutes of
the reviewed forecast. Each forecast version retains its own database timestamp.

A source summary containing an embedded market quote can contaminate an otherwise price-blind run.
Use primary-source evidence, record times as observed, and keep market-derived evidence out of the
input packet. OpenAI processes the event question, rules and selected evidence text when enabled.
The service signs no transactions and reads public Polymarket endpoints.

## Run with Compose

Define `KESTREL_API_TOKEN` and, for automated forecasting, `OPENAI_API_KEY` in your shell
or a local `.env`. Start the app and database with `docker compose up --build`. The default
binding is local to your machine. Serve the app behind HTTPS if you make it remotely accessible.

## Test

```sh
python -m ruff check .
KESTREL_TEST_DATABASE_URL=postgresql://localhost/kestrel_test python -m pytest -q
```

The integration tests empty the test database at the start of every run, so point
`KESTREL_TEST_DATABASE_URL` at a dedicated database whose name contains `test`. Any
other database name stops the run before anything is dropped.

## Evidence monitoring and evaluation

Create the PS Portal question using
`kestrel POST /v1/events --json-file examples/ps-portal.json`. Run
`kestrel-monitor --config examples/monitor.json` for one poll, or supply
`--interval 21600` for a poll every six hours. The config is a trusted local operator file.
It maps event slugs to upstream RSS or Atom feeds and trigger terms. Published matches are
captured once by normalizing the headline, and the newest capture is used to derive a retry-safe
run ID. Check worker logs for inaccessible feeds. The capture date defaults to the dated item,
while the database separately records when the system first observed it.

- Discover open Polymarket contracts via `GET /v1/markets?query=GTA+VI`. Select the exact
  contract and confirm the deadline before import.
- Record a Bayesian revision via `POST /v1/events/{slug}/bayesian-updates`. Supply the previous
  forecast ID, a new evidence ID, a justified likelihood ratio, and the information cut-off.
  The API calculates the probability and rejects a repeated source cluster.
- Import the resolved GTA VI base-game example via `POST /v1/markets/import` with
  `examples/gta-historical.json`. Use `POST /v1/events/{slug}/market-replay` with an ID and a
  pre-outcome `as_of` such as `2026-11-15T05:00:00Z` to capture a historical price. To settle,
  use `POST /v1/events/{slug}/market-settlement` with a confirmed real-world `effective_at` and
  rationale. The platform payout state verifies Yes or No. It can be published after the
  real-world outcome, which is why the operator supplies the earlier effective time.
- Compare probabilities through `GET /v1/evaluation`. Default evaluation uses live rounds in
  the preceding 24 hours at a point seven days before the event deadline. Each stage is paired
  with the same round's market baseline. Related contracts share one event-group weight. The
  output includes probability buckets and observed frequencies. Historical runs use
  `mode=replay`; only compare model versions recorded with the same historical cut-off.
- Estimate paper fills via `POST /v1/events/{slug}/runs/{id}/paper` with `shares`, `fee_bps`,
  and optional `min_edge`. It uses the book sampled after the review, sizes against available
  depth, and applies the supplied fee assumption. This is a one-position simulation using
  displayed depth. Historical prices are not order books.

## Start with a plain-language question

Configure `OPENAI_API_KEY` on the server, then select **Events → New forecast** in the dashboard.
Enter a question such as `新版 PS Portal 會不會在台灣上市？`. The result shows the binary event,
the proposed deadline and decision rules, linked evidence, and the reviewed Yes probability.
Without a time horizon, the default is 90 days in the requested timezone (Asia/Taipei by default).
The original question, evidence and forecast revisions stay in the workspace. A material
ambiguity, a reported outcome, an expired deadline, or a search without traceable evidence
produces a status and explanation in place of a probability.

Clients can call `PUT /v1/questions/{uuid}` with a JSON body containing `question` and optional
`timezone` or ISO-8601 `deadline`. Use `?wait=false` to queue the same work in the running web
process and poll `GET /v1/questions/{uuid}`. Retry with the same UUID and payload to resume a
saved checkpoint. The dashboard also exposes a resume action for an interrupted request.
Run the server with `KESTREL_RESEARCH_MODEL` to choose a web-search-capable OpenAI model
(default `gpt-6.1-terra`). New runs use the configured model. If a previously sealed run
pinned a retired model and could not finish, preserve its records and start a new run ID.

The research pass uses OpenAI Responses web search. Only citations emitted by the web tool can
become evidence, and the dashboard links them alongside their summaries. Source links document
provenance. Evidence in this live workflow is timestamped at its web retrieval time. The
researcher filters known prediction-market domains and is instructed to exclude market probabilities. The natural-language workflow creates a custom event. Import
a Polymarket contract explicitly to calculate a market benchmark for its exact conditions.

## Adaptive reasoning and validated learning

Read [ADR-001](docs/design-philosophy.md) for the architecture and roadmap.
ChatGPT can read AGENTS.md, choose its own suitable reasoning methods, use the optional
standard-library math helpers, and generate a raw forecast without a paid API key.

The service runs shrink-v1 after review and appends a calibrated child only when a
same-method, same-category, same-horizon live cohort passes chronological group-held-out
validation. Raw forecasts are unchanged; a cold start or failed test returns identity.
The run response includes a calibration report (group counts, Brier gains, audit hash).
For manual forecasts, POST /v1/events/{slug}/forecasts/{forecast_id}/calibration
after recording a live reviewed forecast. This route invokes no language model API.
If the model identity is marked `unverified`, or the event shared a group with
another registered event at the forecast cutoff, the calibration gate returns
the raw probability and its rejection reason.

For isolated Python execution, run `python -m kestrel.calibration < snapshot.json`
with probability, cutoff (aware ISO-8601), exclude_group, and observations (the fields of
Observation in calibration.py). Supply only a prefiltered comparable cohort from a trusted
ledger export; the offline module cannot verify provenance by itself. Synthetic examples
are tests, not model-training data. No calibrated result is claimed without actual data.

The revised adaptive prompt uses forecast-v2, so its automatic forecasts are not pooled
with forecast-v1 for calibration. Completed old runs remain readable; unfinished v1 runs
must be restarted with a new run identifier (their existing records are preserved).
The evaluation response includes a learning section and the dashboard includes a policy
comparison for live reviewed forecasts with or without market data. Missing calibrated
children use the raw forecast, and only matching parent-child pairs are compared.

## Private ChatGPT persistence without a hosted API

Migration 004 adds authenticated direct SQL entry points for the private PostgreSQL
ledger, and `python -m kestrel.agent_calibration` runs the existing calibration
algorithm on the connector-exported point-in-time snapshot. See
[agent-ledger.md](docs/agent-ledger.md) for event/evidence registration, blind sealing,
review, audited calibration, settlement and limits. No extra model API key or public
service is needed. The SQL connector does not independently execute Python's
bootstrap; it accepts the audited output of the trusted operator's canonical run.

## Prospective protocol comparisons

Register native, fixed, adaptive or calibrated arms before forecasting. Freeze
a shared evidence packet, seal each arm's probability separately, and measure
paired Brier and Log Loss against a declared control. See [the experiment
workflow](docs/experiments.md).

## Resolution verification

Open **Resolutions** in the dashboard or read `GET /v1/resolution-queue`. For an
imported market, `POST /v1/events/{slug}/market-resolution-check` compares the
current contract and its finalized binary payout with the frozen question, rules
and condition ID. The receipt is stored and visible in the queue. Run
`kestrel-verify-markets` for one pass, or add an interval in seconds for continued
monitoring. The checks use public data and no model API.

Verification leaves the event awaiting settlement. Confirm the earliest time at
which the outcome was known under the frozen rules, and pass it as
`effective_at` to `POST /v1/events/{slug}/market-settlement`. Include the primary
source as `source_url` when available. The platform's recorded close time remains
an audit detail. Custom questions and contracts whose payout or rules require
interpretation remain in the queue for source-based operator resolution.

## Price and timing distributions

Forecast price quantiles and cumulative event timing probabilities using the
[distribution ledger](docs/distributions.md). Seal the source and observation
rule, keep each forecast revision, and score eligible versions after settlement.
