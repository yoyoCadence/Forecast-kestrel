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
