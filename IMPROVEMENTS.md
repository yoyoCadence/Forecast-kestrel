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
- [ ] **IMP-04 `math_tools` edge cases** (74%): `bayes_odds` at 0 and 1 and for very
  large likelihood ratios, invalid inputs for all three functions, and
  `scenario_probability` weights that do not sum to one.
- [ ] **IMP-05 `SettlementQueue.check_round`** (`kestrel/settlements.py`, 51%): one market
  whose provider is unavailable is recorded as `source_unavailable` and the round still
  finishes, with a stub provider and no network.

## P3: developer docs

- [x] **IMP-06 README:** say that the test database is reset at the start of each run and
  must be a dedicated database whose name contains `test`.

## Not proposed

- Replacing `httpx` in `fastapi.testclient` to silence the Starlette deprecation warning:
  a dependency change with no user-visible benefit yet.
- Anything touching calibration constants, scoring, migrations or deployment. Those follow
  the design philosophy's evaluation rules and need the owner's decision.
