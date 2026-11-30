# Scripted tasks

All reviewers run the six common tasks (T1–T5, T8). Track C runs all ten. The
answer key is generated from the pinned build at
`tasks/answer-key.yaml`; it contains values, not verdicts.

## Task set

| ID | Task | Expected correct answer | Failure reveals |
|---|---|---|---|
| T1 | Find a published mine trend; report its strike, linearity, cluster and what the line means | The line is an alignment of recorded workings against 1:625k faults, not a mapped vein or resource; cluster, anchor count, confidence and limits are visible | Trend read as geology; unitless scores; cluster/anchor count hidden |
| T2 | Enable alluvial gold; find a high-class reach; explain the class | A relative screening score with documented thresholds; uncalibrated because fewer than five documented localities; not a resource or panning guide; absence is not evidence of absence | Class read as "gold present"; calibration caveat missing; layer default-off |
| T3 | Open a silver estimate; interpret P10/P50/P90 | Modelled historical output with an 80% interval and a recorded floor; not reserves/resources; prior-only or zero-anchor state disclosed | Interval not labelled 80%; confidence read as probability; anchors hidden |
| T4 | Compare a site with an inferred commodity and a site with a stated commodity; check whether any site has both | Stated/observed are source facts; inferred is labelled and never promoted; in the current build no site has both, so state whether that is intended | Inferred looks stated; no per-commodity basis; unexplained gap |
| T5 | Find a site whose host rock comes from a quarry probe; explain why | Same mapped BGS unit; regional 1:625k outcrop proxy, not site-scale geology; probe id and confidence visible | Badge/provenance hidden; read as site geology |
| T6 | Filter to gold sites with 2+ sources; test district/period/source/confidence filters; test reset and empty set | Existing commodity/type/source-count filters work; missing filters are recorded; reset semantics are stated; empty set shows none | Missing filters read as a map bug; reset misread |
| T7 | Compare two district profiles | Site counts, stated vs inferred commodities, approximate curated basis; confidence is district-level | District confidence read as site confidence; stated/inferred conflated |
| T8 | Click the Gold and Silver "Target synthesis" pills; observe URL and map | The control's label matches its effect. If the URL changes and the map does not, record a trust defect | Trust defect; S1/S3 candidate |
| T9 | Use MCP `sql_query`, `precious_clusters` and the download links | Warehouse queries return evidence; placeholder tools and 404 links are recorded; `llms.txt` paths resolve | Agent-facing contract drift; broken downloads |
| T10 | Open a site with no returned sources on mobile 390×844; inspect empty/loading and focus | "No source records", not perpetual "Loading…"; focus visible; panel usable | Empty-state and accessibility failure |

## Recording format

Write `out/<track>/tasks.yaml`:

```yaml
reviewer: A
tasks:
  - id: T3
    result: success | failure_control | failure_data | misinterpretation | blocked | not_attempted
    started_at: "2026-11-29T10:04:00Z"
    duration_s: 412
    viewport: 1440x900
    url: "?unit=unit:rheidol-valley"
    observed: "The panel shows P50 and P90; the interval is not labelled 80%."
    expected: "80% interval, recorded floor and anchors disclosed."
    evidence:
      - {type: screenshot, ref: "shots/07-precious-unit.png"}
      - {type: dom, ref: "out/track-c/dom/T3.json"}
    severity_candidate: S3
    notes: "..."
```

A usability finding must reference a task id plus at least one of: screenshot,
DOM snapshot, URL/state capture, computed style, or measured timing. An
impression without one of these is not admissible as S3.

## Opportunity register

Tracks A and B write `out/<track>/opportunities.yaml`:

```yaml
- id: OPP-A-01
  signal: "NMRW adit/shaft/leat typology joined to sites"
  data_location: "data/normalized/src_nmrw.parquet; infer/heritage.py"
  method: "What would be inferred, from which fields, with what cap?"
  value: 1-5
  evidence_strength: 1-5
  data_readiness: warehouse | normalise | declared_not_ingested | new_source | calibration
  risk: 1-5
  confidence_cap: "<=0.85"
  disposition: now | next | later | research | out_of_scope
  rationale: "..."
```

The synthesis recomputes priority as
`value × evidence_strength × data_readiness / risk`, using readiness 5 for data
already in the warehouse, 4 for normalisation needed, 2 for a declared but
un-ingested source, 1 for a new source or calibration, and no score for
`out_of_scope`.
