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

The app applies its migrations on startup. Open `http://127.0.0.1:8000/docs` or use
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

See [AGENTS.md](AGENTS.md) for the forecasting protocol. API input uses aware timestamps and
probabilities from 0 to 1. Record source provenance and an effective resolution time for scoring.
Immutable operations return the original record on an identical retry and a conflict for
a reused identifier with a different payload. Legacy imports and historical replays carry distinct
labels in the score response.

## Test

```sh
python -m ruff check .
KESTREL_TEST_DATABASE_URL=postgresql://localhost/kestrel_test python -m pytest -q
```
