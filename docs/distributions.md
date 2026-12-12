# Price and timing distributions

Use the same private API and `kestrel` JSON CLI as binary forecasts. These endpoints
accept operator-generated forecasts and require only the ledger and bearer token.
Use `/openapi.json` for complete request schemas.

| Operation | Endpoint |
| --- | --- |
| Register the target, source, and rule | `PUT /v1/distribution-targets/{slug}` |
| Find registered targets | `GET /v1/distribution-targets` |
| Seal an immutable forecast | `PUT /v1/distribution-targets/{slug}/forecasts/{uuid}` |
| Settle from an authoritative observation | `PUT /v1/distribution-targets/{slug}/resolution` |
| Read the target, versions, outcome, and scores | `GET /v1/distribution-targets/{slug}` |

A target freezes `question`, `rules`, `resolution_sources` and its type-specific fields.
Use the same identifier and payload to retry and a new forecast UUID for a revision.
Forecasts include `as_of`, `method`, `rationale` and optional `evidence_sources`.
The database independently records the sealing time.

- **Price.** Set `kind: "price"`, `instrument`, `unit` and an aware `price_at`.
  Define the venue, quote currency, fixing convention, adjusted versus unadjusted
  treatment, and missing-data rule before forecasting. Store ordered `p10`,
  `p50`, and `p90` in that unit. The settlement supplies `kind: "price"` and
  `value`. The report shows each quantile's pinball loss, their mean, central
  80% interval width, and whether the actual value was covered. Use the same
  target or unit when comparing price losses. Calibration of coverage needs
  multiple forecasts on comparable targets.
- **Timing.** Set `kind: "timing"` and two or more strictly increasing aware
  `cutoffs`. Store a nondecreasing list of `cumulative` probabilities for
  occurrence at or before each cutoff. The first entry is the probability of
  the first bucket. Differences yield the other buckets and one minus the
  final entry is the probability of no occurrence within the horizon. Settle
  with `kind: "timing"` and the verified `occurred_at` or explicit null once the
  last cutoff passes. The report gives cumulative ranked probability loss
  and log loss for the realized bucket, including that final tail.

All settlements include the earliest verified `observed_at`, `source_url` and
`rationale`. Use `kind: "void"` when the registered rules say the observation
is invalid. Forecasts must be sealed before the fixing or first timing cutoff.
Scores exclude any forecast sealed at or after an earlier observed outcome.
No automatic market lookup or model call is triggered by a submission.

For the quantile scoring convention see
[Bracher et al.](https://doi.org/10.1371/journal.pcbi.1008618).
