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
`KESTREL_REVIEW_MODEL` select separate model IDs. Both default to `gpt-5-mini` with different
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
