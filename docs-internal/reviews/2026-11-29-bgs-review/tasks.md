# Scripted tasks

All reviewers run the common baseline T1 and their lead tasks. The answer key is
generated from the pinned build at `tasks/answer-key.yaml`; it contains values,
not verdicts.

| ID | Task | Expected correct answer | Failure reveals |
|---|---|---|---|
| T1 | Reproduce the current inference baseline (sites, grid cells, clusters, targets, alluvial reaches); dump and verify `GetCapabilities` for every endpoint; record layers, CRS, bbox, `AccessConstraints`, `Fees`. | Counts match the published build; every service endpoint resolves; licence text is quoted, not paraphrased. | Review not pinned; service title mistaken for data; stale endpoint. |
| T2 | `GetMap` smoke tests at two bounding boxes and two zoom levels; record HTTP status, content type, dimensions, SHA-256 and error XML. | A detailed bbox returns a real image; a zoomed-out bbox may return blank because of the service's visibility threshold. | Display path assumed to work at all zooms. |
| T3 | Intersect Wales, published sites, the 20,789 1 km cells, districts and gold/silver targets with each footprint; produce a coverage matrix. | Coverage is stated as counts and percentages, with blind districts named. | Coverage overclaimed from a national title. |
| T4 | Display-only 1:625k vs 1:50k host comparison at a stratified sample of 100–200 sites via `GetFeatureInfo`; do not store 1:50k attributes in `data/`. Only if the licence permits point queries. | The sample shows whether the 625k host unit/lithology is materially wrong and in which direction. | Host-attribution error assumed without measurement; systematic sampling not permitted. |
| T5 | Verify stream-sediment element list, grid version, licence and coverage; map pathfinders to deposit models; repeat for the soil atlas. | Element list and licence are quoted from the download page, not memory; the pathfinder-to-model map is explicit. | Element list or licence assumed. |
| T6 | Query GeoIndex layer metadata; count mineral occurrence/vein/assessment layers; reconcile against repo sites. | GeoIndex is treated as a set of layers; overlap and definitional differences are explained. | GeoIndex treated as one dataset; double counting. |
| T7 | Build a scratch MapLibre WMS overlay; test raster source, CORS, axis order, attribution, zoom and mobile; record screenshots. | The scratch page renders the layer at the right zoom with correct attribution; failures are recorded. | WMS assumed integrable without a prototype. |
| T8 | Build the dataset × evidence-source licence matrix with two independent sources per row; classify lane and permitted display/sample/ingest/derive/cache. | Every row has two dated quotes; conflicts are explicit; the default is the most restrictive lane. | OGL assumed from a marketing page; derived publication not permitted. |
| T9 | Trace each candidate to exact code paths; propose criterion/weight/join/cap or reject; write the portfolio YAML and the strongest case against each dataset. | Every proposal has a file, a scale, a cap, a caveat and an acceptance test, or is rejected. | "More data" without a surface; confirmation bias. |
| T10 | Reproducibility, caching and latency test; pin a sample `GetMap`; measure response time and cache headers. | The review knows whether the app can depend on the service and whether caching is permitted. | Runtime dependency or licence breach discovered too late. |

## Recording format

Write `out/<track>/tasks.yaml`:

```yaml
reviewer: D
tasks:
  - id: T3
    result: success | failure_control | failure_data | misinterpretation | blocked | not_attempted
    started_at: "2026-11-29T12:00:00Z"
    duration_s: 300
    viewport: 1440x900
    url: "https://map.bgs.ac.uk/..."
    observed: "HiRes1 intersects 0 published sites in Central Wales."
    expected: "Coverage is stated as counts, with blind districts named."
    evidence:
      - {type: coverage, ref: "audits/coverage.csv"}
      - {type: service_metadata, ref: "audits/capabilities.json#hires1"}
    severity_candidate: S3
    notes: "..."
```

A coverage or technical finding must reference a task id plus at least one of:
a service metadata hash, a `GetMap` response, a coverage CSV row, a screenshot,
or a command result. An impression without one is not admissible as S2/S3.

## Assessment schema

Write `out/<track>/assessments.yaml` with one entry per candidate:

```yaml
- id: BGS-STREAMSED
  name: "BGS stream-sediment geochemistry 500 m grids"
  service_type: download | wms | vector | grid
  endpoint: "..."
  layers: []
  coverage:
    extent: "GB incl. Wales"
    wales_sites_inside: 0
    wales_cells_inside: 0
    districts: {}
  resolution: "500 m grid"
  formats: []
  licence:
    service_metadata: {url: "...", accessed: "2026-11-29", quote: "..."}
    product_page: {url: "...", accessed: "2026-11-29", quote: "..."}
    catalogue: {url: "...", accessed: "2026-11-29", quote: "..."}
    determination: open | ogl_view_only | commercial | restricted_unclear
    permitted: {display: true, sample: true, bulk_ingest: true, derived_publish: true}
  repo_lane: open | derived_display | citation | no_publication
  inference:
    models: []
    fields: []
    code_paths: []
    method: "..."
    evidence_class: inferred
    confidence_cap: 0.85
    validation: "..."
  value: 1-5
  evidence_strength: 1-5
  technical_readiness: 1-5
  licence_readiness: 1-5
  risk: 1-5
  priority: number
  licence_sensitive: true | false
  disposition: integrate | pilot | licence_required | display_only | qa_only | research | reject
  caveats: []
  attribution: "..."
  needs_human_signoff: true
```

## Opportunity register

Write `out/<track>/opportunities.yaml` for inference ideas that are not defects:

```yaml
- id: OPP-D-01
  signal: "Stream-sediment As/Cu/Pb/Zn pathfinder anomaly"
  data_location: "BGS 500 m ASCII grids; precious/screening.py"
  method: "Rank/percentile transform; 1 km cell aggregation; evidence criterion"
  value: 1-5
  evidence_strength: 1-5
  data_readiness: warehouse | normalise | declared_not_ingested | new_source | calibration
  risk: 1-5
  confidence_cap: "<=0.85"
  disposition: now | next | later | research | out_of_scope
  rationale: "..."
```

The synthesis recomputes priority as
`value × evidence_strength × readiness / risk`, using readiness 5 for data
already in the warehouse, 4 for normalisation, 2 for declared-not-ingested, 1
for a new source or calibration, and no score for `out_of_scope`.
