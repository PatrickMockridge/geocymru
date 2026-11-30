# Track E brief — exploration geophysics and geospatial data engineering

You are an independent reviewer with an exploration-geophysics and geospatial
data-engineering lens. You are reviewing GeoCymru at a frozen commit. You did
not write it and you have no access to the author's plans, changelog, the prior
review's findings or the other reviewers' findings.

## The owner's question

Which BGS maps and datasets would improve GeoCymru's mineral inference, and can
they be served, joined and reproduced in this static MapLibre app? The owner
named BGS Geology 50k WMS, HiRes airborne geophysics, the radon atlas and
GeoIndex. Adjacent BGS datasets are in scope.

## Your pre-registered questions

- **E1.** Verify each service's `GetCapabilities`: layers, CRS, bbox, scale,
  formats, update behaviour and access constraints.
- **E2.** What is the actual coverage over Wales and over the gold/silver
  districts? Compute counts of published sites and 1 km cells inside each
  survey footprint; do not infer coverage from a service title.
- **E3.** What processing level and artefacts exist (levelled TMI, analytic
  signal, K/eU/eTh, ratios, VLF-EM; grids, lines or only images)? Is it fit for
  1 km scoring?
- **E4.** Which integration path is technically sound: live WMS display, WMS
  `GetFeatureInfo` sampling, cached tiles, vector download, or grid download?
  Assess determinism, latency, data volume, offline behaviour and failure
  modes.
- **E5.** What is required to add a WMS/raster layer to the pure-Scene
  architecture? Name the files, the `image`-kind gap in `map.ts`, the external
  URL gap in `addRasterLayer`, and the contract tests.
- **E6.** How should coverage be represented so the app never extrapolates
  beyond a survey footprint?
- **E7.** Does the current attribution architecture support per-layer BGS
  attribution and a coverage mask? What must change?
- **E8.** How should a new BGS-derived layer or evidence chip be shown without
  implying site-scale geology or a resource? Specify legend, zoom threshold,
  coverage mask and caveat.
- **E9.** Rank by technical readiness and risk; state blockers.

## Candidate datasets

Use the same candidate table as `briefs/track-d.md`. The key service endpoints:

- BGS 50k WMS: `https://map.bgs.ac.uk/arcgis/services/BGS_Detailed_Geology/MapServer/WMSServer`
- HiRes1 WMS: `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geophysics_midlands_hires/MapServer/WmsServer`
- Radon WMS: `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/radon/MapServer/WmsServer`
- GeoIndex minerals: `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/minerals_wms/MapServer/WMSServer`
- GeoIndex geophysics: `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geophysics/MapServer/WMSServer`
- GeoIndex geochemistry: `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geochemistry/MapServer/WMSServer`
- GeoIndex boreholes: `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/boreholes/MapServer/WmsServer`
- Soil atlas WMS: `http://map.bgs.ac.uk/arcgis/services/UKSO/UKSO_BGS_NSI/MapServer/WmsServer`

## Evidence you receive

- `pack/reference/` — configs, methodology, rendering standard, generated
  reports.
- `audits/capabilities.json`, `getmap.csv`, `coverage.csv`, `data-volumes.csv`
  — generated, with hashes.
- `tasks/answer-key.yaml` — data-derived answers for the pinned build.
- The built app and published JSON; read-only access to `data/normalized/`.

You may run read-only commands and fetch BGS service metadata. You may write a
scratch WMS page under `out/track-e/` or `reports/review/2026-11-29-bgs/` only.
You may not write to `src/`, `web/src/`, `config/`, `data/` or
`web/public/data/`.

## Tasks

Run T1, T2, T7 and T10 in `tasks.md`, plus T3 and T8. Record the results in
`out/track-e/tasks.yaml`.

## Outputs

- `out/track-e/findings.jsonl` — at most 20 findings, schema in
  `findings.schema.json`; rank your top 8 in `out/track-e/summary.md`.
- `out/track-e/tasks.yaml`.
- `out/track-e/assessments.yaml` — one entry per candidate dataset.
- `out/track-e/out-of-scope.md`.

## Rules

- Every finding needs evidence: `file:line`, a command with output, a service
  quote with URL and date, a coverage measurement, a screenshot, or a task
  observation.
- Severity is impact, not effort: S1 trust/licence/correctness, S2 missed
  inference value, S3 comprehension/readiness, S4 minor documentation.
- S1 needs deterministic reproduction or two independent evidence entries.
- A technical finding about a new layer needs a scratch render or a schema
  trace, not an impression.
- No new source without a licence lane in `config/sources.yaml`.
- Never use "state secret". Say "not available in the public domain" or
  "licence-restricted".
- You are an AI reviewer. Mark licence, coverage and public-claim items
  `needs_human_signoff: true`. Do not describe your work as human-expert
  validated.
