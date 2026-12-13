# Prospective protocol comparisons

Define an experiment before collecting its predictions. Choose a control, such as
the native model, and register experimental arms for the fixed protocol, adaptive
protocol, or the validated correction policy. Specify exact model IDs, prompt
versions, tool access, the reasoning budget and the same evidence policy. Run each
arm in an independent session with the same immutable packet. Keep the arm
predictions out of the other sessions. Session references are operator-supplied,
and the service can detect reused references. It cannot verify how a session ran.
Experiments neither affect live calibration training nor call an external model API.

| Operation | Authenticated path |
| --- | --- |
| Register arms, control and common conditions | `PUT /v1/experiments/{trial}` |
| Freeze one existing event and optional evidence IDs | `PUT /v1/experiments/{trial}/events/{slug}` |
| Retrieve the identical packet for each arm | `GET /v1/experiments/{trial}/events/{slug}` |
| Seal one probability, rationale and unique session reference | `PUT /v1/experiments/{trial}/events/{slug}/arms/{arm}` |
| List registered trials | `GET /v1/experiments` |
| Read coverage and matched evaluation | `GET /v1/experiments/{trial}/report` |

The enrollment window spans `[event.deadline - horizon_hours - window_hours,
event.deadline - horizon_hours)`. The database timestamps enrollment and rejects
submissions after that window. The evidence packet holds only the registered IDs
and source records available at enrollment. Omit market-derived information for
a price-blind experiment. Take the deployed correction policy from its audited
output, using the raw forecast when the correction is rejected or unavailable.
Record comparable costs where measurable and omit unknown costs.

Only settled Yes/No events with a prediction from every arm sealed strictly
before the observed outcome are scored. The report counts incomplete, pending
and void cases. Related contracts share an event-group weight. Positive Brier
or Log Loss gains mean improvement against the designated control. Log Loss
uses a probability floor of 1e-6. Known costs are reported with their sample size.
Enroll all eligible events in advance, including those that may be difficult to
forecast. Keep any future validation cohort untouched while choosing protocols.

Use the private **Experiments** dashboard to browse registered trials and their
reports. The report includes deterministic, descriptive 95% percentile intervals
for paired Brier and Log Loss gains when at least two groups are available.
Each draw resamples entire event groups, keeping each arm and control paired.
Small or related samples can leave these intervals unstable.

The report also compares each pair of non-control arms on that same fully matched
sample. For example, compare the reviewed arm directly against blind and read its
paired interval for the review effect. The `awaiting_forecasts` list shows which
arms remain missing on unsettled events and their sealing deadlines without
revealing any arm probabilities. Unsettled events with every arm sealed remain pending.

## Run a matched trial without hosting the API

Set `KESTREL_DATABASE_URL` to the private ledger. Register the model identifier returned
by the Responses API before enrolling any events. Registration and reporting only need
database access. Running the model arms also needs `OPENAI_API_KEY`.

```sh
python -m kestrel.experiment_runner register short-horizon-v1 \
  --model gpt-6.1-terra --horizon-hours 24 --window-hours 24 --market
python -m kestrel.experiment_runner run short-horizon-v1 example-event \
  --evidence-id 00000000-0000-0000-0000-000000000001
python -m kestrel.experiment_runner report short-horizon-v1
```

Replace the event and evidence examples with already registered values. Choose events and
read the exact contract rules before enrollment. Select comparable events whose outcomes
remain unknown, include hard cases, and freeze source summaries that contain no market odds.
When using `--market`, import the exact binary contract with its Yes and No tokens.

The native and Kestrel blind arms each have one call. The reviewed arm generates a fresh
draft and passes only that draft to a separate reviewer call. Each model arm gets the same
4000-output-token cap, split across both calls for the reviewed arm. Calls request no tools
and do not share response history. The runner saves provider response IDs and actual token
usage in prediction rationales. Equal caps are an allocation rule; actual input and output
usage can differ. Dollar costs remain unknown until backed by billing data.

The optional market arm reads the exact contract's two-sided Yes midpoint only after the
model arms seal and within five minutes of the frozen cutoff. An unavailable or late quote
leaves an incomplete pairing. Retry with the same evidence IDs to retain and skip already
sealed arms. The report uses group-weighted Brier and Log Loss, counts exclusions, and
compares all arms to the native model. Review the matched report before choosing a default,
and evaluate any chosen change on a fresh prospective cohort.

## Freeze candidate selection

Capture a candidate universe before model or market calls. Save JSON such as
`{"candidates":["example-event-a","example-event-b"]}` and retain the source export
or the exact query and snapshot time. Register with `--universe universe.json
--universe-source <URL> --category-limit 10`, then run
`python -m kestrel.experiment_runner select your-trial universe.json`. The API accepts
the same object at `PUT /v1/experiments/{trial}/selection` and exposes the record
at the corresponding GET path. API-only registrations precommit the SHA-256 of
sorted newline-delimited candidate slugs including the final newline.

Selection excludes missing events, resolved events, passed sealing deadlines,
and unimported markets when required. In category, deadline, and slug order it
accepts at most one eligible event per group and applies the category limit.
It records a decision for every supplied candidate. A retry returns the original
list even after conditions change. Selected events still need to meet the usual
enrollment window and evidence requirements. The operator controls completeness
of the source export; the hash verifies the supplied universe.

The experiment report and dashboard show the candidate and selected counts, plus
the enrollment window and current status of each selected event without enrollment.
Missed windows and early resolutions stay visible. Matched scores use enrolled
events with a complete pairing.
