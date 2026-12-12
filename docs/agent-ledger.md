# Private ChatGPT Agent ledger (Phase 3)

## Design and boundaries

The user may use ChatGPT with authenticated GitHub and PostgreSQL/Neon connectors,
without a hosted Kestrel web application or another paid model API. The connectors
operate under the user's private account. Never put database credentials, private
event records or project identifiers in this public repository. Discover the
operator's dedicated forecast-kestrel project and kestrel database through the
authorized connector; if missing, ask before provisioning additional paid resources.
Use the existing service when available; do not create a second independent ledger.

Migration 004 adds an invoker-rights schema with no PUBLIC grants and append-only
triggers on the core ledger. It protects against accidental mutation, not a hostile
database owner. The database owner is a trusted operator, not an untrusted client.
No public HTTP service, browser token or new API key is needed. Do not grant public
access or store secrets in chat. Python services can continue to use their existing
tables, record formats and migration runner.

## Direct connector workflow

1. Read AGENTS.md and the question's event definition. Use a stable slug and group.
   Decide Yes/No/void rules and an aware deadline before the forecast. Register
   custom events with `SELECT kestrel_agent.register_event($json$...$json$::jsonb)`.
   Use the Event model's required fields only (no market-specific fields).
2. Register each traceable source using
   `SELECT kestrel_agent.register_evidence('slug',$json$...$json$::jsonb)`.
   Use a UUID, URL, title, summary, source_cluster, available_at. Availability is the
   verified publication or retrieval time, never a guessed older timestamp. The
   database supplies recorded_at. Do not include odds in a blind evidence packet.
3. Get the database clock **after** evidence registration with
   `SELECT clock_timestamp() AS cutoff`. Use this aware timestamp for both stages
   in the round. Generate stable UUIDs for run, blind and reviewed records.
4. Produce the raw blind estimate using a model-selected suitable method. Before
   reviewing it, call `SELECT kestrel_agent.seal_forecast('slug',$json$...$json$::jsonb)`.
   Payload: id, stage=blind, mode=live, as_of, probability, rationale, method,
   evidence_ids, parent_id=null, run_id. Use a specific model/protocol identifier,
   e.g. chatgpt/<actual-model-id>/forecast-v2/self-review; if exact model version
   cannot be verified, use a method such as `chatgpt/unverified/forecast-v2` and do not pool it with
   a verified model or claim a calibrated result. Review after the blind write.
5. Seal a reviewed record with a separate UUID, parent_id=blind id, same run,
   method, cutoff and evidence. Label self-review versus independent review in
   the rationale. If new evidence arrives, use a new round, not a backdated edit.
   All live forecasts must genuinely concern an unresolved event; a database
   cannot independently know whether the operator already knows the outcome.
   Exact retries use identical UUIDs and payloads; conflicting retries fail.
6. Obtain the learning packet with
   `SELECT kestrel_agent.calibration_input('slug','reviewed-uuid'::uuid)`.
   This includes the actual cohort at the parent cutoff and a snapshot token.
   Run the exact repository version of `kestrel/agent_calibration.py` together
   with `kestrel/calibration.py` in Python, using
   `python -m kestrel.agent_calibration < packet.json`. No dependencies beyond
   the standard library are required. Do not invent observations or manually
   fabricate a report. If the environment cannot execute Python, leave the raw
   forecast intact and explicitly report no calibration was run. The SQL
   connector's result must be complete, not truncated. Persist the Python output:
   `SELECT kestrel_agent.record_calibration('slug','parent-uuid', 'snapshot-token', $json$...report...$json$::jsonb, NULL::uuid, $json$...rationale...$json$)`.
   Replace NULL with the returned child_id only when approved. Pass rationale as
   the exact JSON string emitted by Python, not a paraphrase. SQL verifies the
   snapshot, raw probability, gate metadata and formula; it **does not rerun
   Python's bootstrap**. The authenticated operator must have actually executed
   the canonical program. Do not mix different calibration implementations on
   the same parent. Unverified model IDs and incoherent multi-deadline corrections
   must not be adopted. Register related deadlines in one group before forecasting any of
   them. The SQL and HTTP paths return a reason and retain the raw probability when a method
   contains the `unverified` segment or another event in that group already existed at the
   forecast cutoff. Keep an audit of rejected gates, including cold starts.
7. Resolve by `SELECT kestrel_agent.settle_event('slug',$json$...$json$::jsonb)`
   with outcome, effective_at, source_url, rationale; use the first time the event
   became decidable under its rules. Verify authoritative evidence and deadline.
   No early No; no Yes at/after the exclusive deadline. Void where rules require.
8. Read from public.events, evidence, forecasts, resolutions and
   agent_calibration_audits in the private database. Use the server's evaluation
   tools or export eligible observations to Python. No market quote required.

### Database upgrades without a hosted API

Use the checked-out repository and point `KESTREL_DATABASE_URL` at an isolated branch of the
private database. Use a direct, non-pooled connection. Run `python -m kestrel.migrate status`
then `python -m kestrel.migrate apply`. The CLI uses the application's migration runner and
its transaction lock. `status` is read-only and reports applied, pending, and unknown files.
An unknown file means the database has a migration this checkout does not recognize.

Verify that existing event, evidence, forecast, and resolution records are unchanged and run
`SELECT action, count(*) FROM kestrel_agent.followup_queue(max_events => 200) GROUP BY action`.
Repeat on the intended private branch after the isolated run passes. Re-run `status` against
that branch to confirm the applied files. Keep private ledger rows and connection details out
of PR output.

### Follow-up queue

After migration 008, call `SELECT * FROM kestrel_agent.followup_queue()` in the
private database. It lists unresolved events by priority, then by deadline. It
returns the settlement sources, latest reviewed cutoff, pending blind ID and
most recent available evidence ingestion time. The queue uses ledger visibility
at the requested time. Pass an earlier aware timestamp and a limit (1–200) to
inspect an earlier queue. Forecasts and resolutions become visible when sealed
or recorded. A resolution recorded later never changes an earlier queue view.

| Action | Operator step |
| --- | --- |
| `settlement_due` | Check the registered sources against the rules. Record a verified Yes, No, or void. |
| `review_pending` | Review the sealed blind round using its cutoff and evidence. |
| `unforecasted` | Research the event and seal its first live round. |
| `new_evidence` | Check whether evidence registered since the latest review warrants a new round. |
| `watch` | Check the registered sources for new evidence or a qualifying early Yes. |

The queue is read-only. It signals newly registered evidence even when the
source was published before the last review. An entry due for settlement can
still require research. Follow the event rules and preserve all earlier rounds.

For recurring checks, prioritize `settlement_due`, `review_pending`, and `new_evidence`.
Look for qualifying early outcomes on `watch` entries and rotate those checks so later
deadlines also get coverage. Use the archived contract URL and target to match public
receipts. Compare their outcome and time with any existing resolution before settling
through the validated function. Preserve the source's observation time in the rationale
if an existing event declares a later adjudication cutoff for a No. Review any forecasts
sealed after that observation before using the event for scoring.

Do not silently substitute direct INSERT/UPDATE for the validated entry points.
Use parameter binding where available; otherwise use a unique safe SQL
dollar-quote delimiter not contained in the payload. Never interpolate untrusted
SQL. Never truncate cohorts or backdate data; never describe previous chat
forecasts as independently sealed live forecasts if they were not. Legacy
imports use the existing API and stay outside prospective training.

## Verification and limitations

The CI integration test uses synthetic fixtures in its test database. Live smoke
tests should use a rollback-only subtransaction; do not leave synthetic outcomes
in the production training set. A fresh database will correctly report
insufficient_groups and retain raw probabilities. Database persistence is not
proof of prediction accuracy. Data collection, event settlement scheduling,
prospective comparison and model identity verification are still essential.
The direct path supports custom binary events, blind/reviewed rounds and
canonical calibration. Use the existing API for market imports and Bayesian
updates until their direct connector counterparts are validated. Multi-deadline
questions must retain coherent raw distributions unless jointly validated.

### Scheduled follow-up receipts

When running the queue on a schedule, generate a stable UUID for the pass and call
`kestrel_agent.start_followup(run_uuid, 'daily', planned_slugs)` before fetching sources.
Use a list of up to 200 known event slugs, even when the plan is empty. Record one receipt
per checked event with `kestrel_agent.record_followup(run_uuid, slug, receipt_json)`.
Supply `status`, a list of attempted URL `sources`, and a short `note`. Statuses are
`no_change`, `evidence_found`, `settled`, `requires_review`, `source_unavailable`,
and `skipped`. A settled receipt requires an existing resolution. Use the same
plan and receipt for an identical retry.

Call `kestrel_agent.finish_followup(run_uuid)` after the pass. Read the private
`kestrel_agent.followup_history` view or authenticated `GET /v1/followup-runs` and
`GET /v1/followup-runs/{run_id}` to see interrupted or partial passes, events
overdue at start, and receipts with unavailable sources. A provider failure remains
separate from an unchanged event.

If a reliably timestamped outcome precedes the rules' adjudication cutoff, supply
its optional `observed_at` along with `effective_at` when settling. Use the earliest
verified public observation, cite the source, and keep the normal Yes and No deadline
checks on `effective_at`. Live scores, market comparisons, and calibration use
`observed_at` when present and fall back to `effective_at` for earlier records.
The ledger independently timestamps the write as `recorded_at`.
