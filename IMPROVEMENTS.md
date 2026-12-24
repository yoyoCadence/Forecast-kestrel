# Improvement backlog

A maintenance pass on 2026-12-22. Items are ordered lowest risk first. None of them
changes forecasting math, calibration thresholds, scoring, the API contract, migrations
or deployment. Each item lands as its own pull request; tick it here when it merges.

## P1: reliability of the test suite

- [x] **IMP-01 Integration tests can be rerun on the same database.**
  On a fresh database all 75 tests pass, but a second `pytest` run against the same
  `KESTREL_TEST_DATABASE_URL` fails `test_historical_pair_is_correctly_scored`
  (`paired["groups"]` is 6, expected 1) and sometimes
  `test_followup_queue_uses_ledger_visibility_and_priorities`, because rows left by the
  previous run join the aggregate queries. CI passes only because its PostgreSQL service
  is new on every job. Fix: a session fixture in `tests/conftest.py` that drops the
  Kestrel schemas once before the session, and refuses to run unless the database name
  contains `test`, so the variable can never wipe a real ledger.

## P2: test coverage for entry points (no behaviour change)

Coverage with the database enabled is 83%. The command-line entry points have none.

- [x] **IMP-02 `kestrel-migrate`** (`kestrel/migrate.py`, 0%): `status` on an empty
  database lists every migration as pending; `apply` then reports none pending; a
  missing `KESTREL_DATABASE_URL` exits with a usage error.
- [x] **IMP-03 `kestrel` CLI** (`kestrel/cli.py`, 0%): rejects paths outside `/v1/`,
  requires `KESTREL_API_TOKEN`, sends the bearer token and JSON body, prints the JSON
  response, and exits 1 with the status line on an error response or a network error.
- [x] **IMP-04 `math_tools` edge cases** (74%): `bayes_odds` at 0 and 1 and for very
  large likelihood ratios, invalid inputs for all three functions, and
  `scenario_probability` weights that do not sum to one.
- [x] **IMP-05 `SettlementQueue.check_round`** (`kestrel/settlements.py`, 51%): one market
  whose provider is unavailable is recorded as `source_unavailable` and the round still
  finishes, with a stub provider and no network.

## P3: developer docs

- [x] **IMP-06 README:** say that the test database is reset at the start of each run and
  must be a dedicated database whose name contains `test`.

## Round 2 (2026-12-22)

Coverage of the long-running workers after round 1: `monitor.py` 52%, `markets.py` 69%,
`cohort_market_check.py` 64%, `experiment_runner.py` 64%.

- [x] **IMP-07 Feed monitor `poll`:** a new matching item is stored once and starts one
  run; the same story under another link adds nothing and repeats the same run ID; older
  or unrelated items are ignored; a failing feed or an unknown event does not stop the
  other watches; events past their deadline are not polled. Plus the 2 MB feed limit.
- [x] **IMP-08 `Polymarket.discover` on malformed search results:** a payload that is not
  an object, or an event whose `markets` is `null`, currently raises `AttributeError` or
  `TypeError` and becomes a 500. Treat it as provider data being unavailable (502), like
  `request` already does for invalid JSON.
- [x] **IMP-09 `market_slug` and `parse_provider_close` unit tests:** accepted URL shapes,
  the `marketSlug` query, and rejected hosts, schemes and paths; naive and invalid close
  times.
- [x] **IMP-10 `kestrel-experiment` CLI** (`experiment_runner.py`, 64%): `register`
  then `report` round-trips the arms, horizon and window; `--universe` without
  `--universe-source` is a usage error; invalid or unknown trial names exit 1 with a
  message; a missing `KESTREL_DATABASE_URL` is a usage error.

## Round 3 (2026-12-24)

Coverage after round 2 (with the test database): `cohort_market_check.py` 64%,
`settlements.py` 71%. Tests only; no behaviour change.

- [x] **IMP-11 `check_contract` and `check_cohort` edge cases:** a contract ID that is not
  a Gamma number is refused; an HTTP error, a 404, an unreadable body, a non-object row or
  a row without a boolean `closed` all come back as `provider_unavailable`; a failed
  exact-slug lookup leaves an open market `provider_pending`; three outcomes, a blank or
  non-text label, or a non-array `outcomes` need review; a Yes target needs a Yes/No
  contract; `check_cohort` reads only the selected IDs. 64% → 80%.
- [x] **IMP-12 `kestrel-verify-markets` CLI** (`settlements.main`): an interval under 60
  seconds or a limit outside 1–100 is a usage error; a missing `KESTREL_DATABASE_URL` is a
  usage error; the default runs exactly one pass with the given limit; the provider's HTTP
  client is closed after a pass and after a failing one. 71% → 99%.

## Round 4 (2026-12-24)

Coverage after round 3 (with the test database): 91% overall; `price_fixing.py` 83%.
Tests only; no behaviour change.

- [x] **IMP-13 `observe_binance_fixing` refusals:** only `https://www.binance.com/en/trade/BASE_QUOTE`
  pages are read (http, other hosts, look-alike hosts, a missing underscore, lower case and
  futures pages are `unsupported_feed` without a request); a fixing off the minute raises;
  an HTTP error, an unreadable body or a dropped connection is `provider_unavailable`;
  a payload that is not exactly one 12-field candle for the minute, a non-text close, or a
  close that is not a positive finite number stays `candle_unverified` with no outcome;
  `compare_fixing` passes anything not observed through unchanged. 83% → 100%.
- [x] **IMP-14 `cohort_scoring` input checks** (82%): a CSV with the wrong header, a short
  or long line, or a blank required value is refused with its line number; probabilities
  must be finite and within 0–1; evidence links must be HTTPS without credentials; asset
  rows need a Yes target, an HTTPS feed, a positive finite strike and a market capture
  before the fixing; forecast timestamps must be in order and the market probability must
  match the targeted midpoint (flipped for the second outcome); receipts need a known
  outcome, HTTPS links, an effective time (except `excluded`) and a verification after the
  market capture; the CLI prints the report and turns bad input into a usage error. 82% → 99%.
- [x] **IMP-15 Polymarket provider paths** (`markets.py`, 82%): import maps tokens by
  outcome label and falls back to a one-market event; events with zero, several or
  malformed markets, non-binary outcomes, duplicate or non-numeric token IDs and bad
  condition IDs are refused (422); order books for another token or with invalid levels are
  provider errors (502) and a missing book is empty; price history takes the latest point
  within a day before the cut-off, ignores non-probabilities, and malformed history is a 502;
  `resolution_check` verifies only a final binary payout of the unchanged contract. One fix:
  an event whose `markets` is `null` raised `TypeError` (a 500); it is now the same 422 as
  any event without exactly one market. 82% → 100%.
- [x] **IMP-16 `kestrel-monitor` and the cohort market check CLI**: the monitor needs
  `--config`, at least 60 seconds between polls and `KESTREL_DATABASE_URL`, and polls once
  by default; the market check refuses unknown contract IDs before any request, checks every
  row when no ID is given, passes `--verify-binance` through, prints the results as JSON,
  turns provider errors into a usage error, and closes its HTTP client either way.
  `monitor.py` 82% → 98%, `cohort_market_check.py` 80% → 97%; 95% overall.

## Not proposed

- Replacing `httpx` in `fastapi.testclient` to silence the Starlette deprecation warning:
  a dependency change with no user-visible benefit yet.
- Anything touching calibration constants, scoring, migrations or deployment. Those follow
  the design philosophy's evaluation rules and need the owner's decision.
