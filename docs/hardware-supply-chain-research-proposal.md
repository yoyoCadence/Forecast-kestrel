# Hardware supply-chain forecasting / 硬體新品供應鏈預測

Status: research proposal, 2026-12-24. Not implemented; no live forecast or schedule created.

## Hypothesis
Product announcements are lagging indicators. Physical production requires components, capacity, tooling, assembly, certification and logistics. Public evidence of these prerequisites may improve forecasts before announcements. Aggregate spending alone cannot identify a customer or SKU.

## Candidate targets
| Target | Leading indicators |
|---|---|
| PS Portal OLED | 7–9 inch OLED shipments; especially 8-inch 16:9 1920×1080 modules if existing design is retained; driver ICs, supplier attribution, certification |
| PS6 | AMD custom SoC, foundry capacity, packaging and memory |
| Sony native handheld | Low-power APU, memory, battery modules, dev kits |
| New VR hardware | Micro OLED, optical modules, certification |
| New iPhone | Camera modules, displays, assembly capacity |

Specifications are hypotheses, not verified future product specifications. Distinguish announcement, production and commercial availability as separate binary events with explicit deadlines and settlement rules.

## Evidence collection
Start with public investor reports, earnings calls, capex and shipment disclosures; then seek application/size-specific data from display industry trackers, component catalogues, public customs records where lawful, and regulatory certifications. For OLED consider Samsung Display, BOE, LG Display, TCL CSOT, Visionox and upstream material vendors; these are candidates, not confirmed Sony suppliers. Record paywall and coverage limitations. Prefer SKU-specific evidence over aggregate signals. Quantify expected order size relative to supplier baseline and normal volatility. Investigate competing customers and alternative explanations.

For each item record source URL, publication and first-observed timestamps, supplier, component/specification, volume/range if available, production stage, attribution confidence, alternative explanations, source cluster and whether evidence supports or contradicts the event. Missing data is not evidence of absence unless detection coverage is established. Never count syndicated reports as independent evidence.

## Validation design
1. Build a point-in-time historical cohort including launched, delayed, cancelled and rumored-but-unreleased products. Avoid survivorship bias and future leakage; separate replay from live results.
2. Compare a news-only baseline with a supply-chain augmented arm, pre-registering methods and deadlines. Use matched cutoffs and event groups under docs/experiments.md. Seal forecasts independently.
3. Measure lead time, false-positive rate, precision/recall at declared thresholds, Brier score, log loss and calibration. Compare incremental research cost and time against predictive gain. Do not assign arbitrary likelihood ratios as validated estimates.
4. Start with a manual PS Portal OLED feasibility pilot; verify data availability before building automation. Expand only if the augmented arm demonstrates useful out-of-sample gains.

## Integration constraints
Reuse existing append-only evidence, forecast revisions, resolution rules, source-cluster deduplication and prospective experiment protocols. Preserve raw forecasts and distinguish replay from live evidence. No database schema, monitoring schedule or production code changes are required for this proposal. Paid data acquisition requires separate approval.
