# Implementation plan — BGS datasets

**Basis:** `synthesis.md`, `dataset-portfolio.yaml`, `findings/merged.jsonl`.
No data or code changes during the review. Every work package starts only after
owner signoff on the relevant licence verdict and disposition.

## Verdict

Confirm the licence, then pilot; do not integrate first. The highest-value
science (stream-sediment geochemistry) is licence-ambiguous. The only open new
dataset (soil atlas) is weaker. The 50k geology is the right scale but needs a
paid vector licence. HiRes1 is not Wales-wide. Radon and GeoIndex are context/QA.

## Phase 0 — governance and evidence

### BGS-WP-01 — Licence evidence, dataset registry and precedence rule

Add `config/datasets.yaml` with `lane`, `licence_verdict`,
`ingest_allowed`, `publication_allowed`, `display_allowed`, `derive_allowed`,
`cache_allowed`, evidence URLs/quotes, `attribution`, `disposition` and
`verified_at`. Document the precedence rule: a specific BGS product/WMS page
controls over data.gov.uk "Licence Not set" only with owner signoff. Keep the
six lanes in `config/sources.yaml`.

**Acceptance:** every dataset has an evidence-backed verdict and flags; the
validator rejects unknown/missing entries and `no_publication` sources in
published data; `make check` passes.

### BGS-WP-02 — BGS written-confirmation request

One request to BGS digital data/IPR, separating WMS display, point query, bulk
ingest, derived publication and caching for each product. Ask specifically:

- 18 stream-sediment 500 m grids, separately from the survey points;
- 50k WMS display/point query and the paid vector terms;
- HiRes1 numeric grids and the download path;
- Anglesey HiRES endpoint/licence;
- radon BGS+UKHSA attribution;
- per-layer GeoIndex rights, especially minerals.

**Acceptance:** responses recorded verbatim with date/contact; verdicts updated
or kept restrictive. **Stop if no written response.**

## Phase 1 — open and decision work

### BGS-WP-03 — Soil geochemical atlas pilot

Download the open 1 km grid; record the 52 downloadable element grids (the WMS
exposes 50 Topsoil layers), sample density and interpolation; aggregate to 1 km
cells; compare with stream sediment if available. Pilot only; no production
criterion unless it adds independent signal. Never combine with stream sediment
in one score.

**Acceptance:** 52 element grids and the 1 km grid verified from the download;
pilot quantifies coverage and disagreement; no published absolute
concentration.

**Status:** pilot complete. 52 grids parsed; 20,637 Wales cells; 2,778 sites
sampled; Pb median 91.5 at metal sites vs 76.1 elsewhere, while Zn, Cu, As and
Ag are flat or lower. Do not integrate. See `pilots/soil-atlas.md`.

### BGS-WP-05 — 50k licence decision and costing

Cost the vector licence: about 20,783 km² × £0.23/km² ≈ £4,780 before
user/preparation fees, to be confirmed by BGS. Record the three-level
contradiction. If licensed, plan a host-attribution pilot and a superficial
cover/alluvium-fraction check for the alluvial screen; do not scrape the WMS or
bulk-query `GetFeatureInfo`.

**Acceptance:** written quote and terms; owner decision in `signoff.yaml`; no
integration while the lane is `no_publication`.

### BGS-WP-09 — Validation, counts and documentation

Add checks for dataset-registry completeness, licence-source evidence,
per-layer attribution totality and no radon criterion. Document the precedence
rule, the OGL/AGPL distinction, the 18/50 element counts and the coverage
denominators. Update `config/expected_counts.yaml` deliberately.

**Acceptance:** `make check`, `make web-check`, `make ci`, `make docs` and
`geocymru validate` pass; no unexplained count drift.

**Status:** dataset-registry, licence-evidence, attribution-totality and
radon-criterion checks added. Rendering attribution from `layers.json` remains
WP-08.

## Phase 2 — pilot and display foundations

### BGS-WP-04 — Stream-sediment geochemistry pilot

Only after written OGL confirmation. Ingest the 18 500 m ASCII grids; use
rank/percentile transforms and 1 km aggregation; add a **separate**
`stream_sediment_pathfinder` criterion. Pb/Zn/Cu for polymetallic, As/Cu for
orogenic, never As/Cu for MVT. Keep the record-density `pathfinder` unchanged.
Validate with leave-one-unit-out grouped CV and a no-geochemistry control;
report capture/lift at fixed area.

**Acceptance:** 18 elements verified; separate criterion id and basis; no
absolute concentration as a site measurement; before/after capture and lift;
no `sites.commodities` change; 0.85 cap; `make check` passes.

### BGS-WP-08 — WMS/raster display support and attribution

Only if display is approved. Add an allowlisted external WMS/raster source type
in `config/layers.yaml`/`config/external_layers.yaml`; keep the pure Scene
contract; add a coverage mask and unavailable state; read per-layer attribution
from `layers.json` instead of hardcoding `legal.ts`; no cached tiles unless the
licence permits. Handle EPSG:3857 proxy needs, keep `{bbox-epsg-3857}` literal,
and fix the soil atlas `http://` endpoint.

**Acceptance:** scratch and app render with correct axis order and attribution;
no `no_publication` layer can be default-on or published as available;
coverage mask and unavailable state tested; `make web-check` and `make web-e2e`
pass.

## Phase 3 — context and QA

### BGS-WP-06 — HiRes1 display-only context

Display the WMS only inside its survey footprint, with a coverage mask and a
"display only, not an inference input" caveat. Do not use `GetFeatureInfo` as a
numeric sample; it returns rendered RGB. No extrapolation.

**Acceptance:** layer visible only in the HiRes1 bbox; blind districts labelled;
no numeric ingestion or derived score; attribution visible.

### BGS-WP-07 — Radon context and GeoIndex QA

Radon: context/QA only, BGS+UKHSA credit, never in any criterion. GeoIndex:
read-only reconciliation report; no bulk copy; explain definitional
differences. Boreholes: child layers only; depth stays a class.

**Acceptance:** validator forbids a radon criterion; no GeoIndex record enters
`sites.commodities`; reconciliation is reproducible and read-only.

## Phase 4 — release

### BGS-WP-10 — Release gate and owner signoff

Run the full gate set, re-check every S1 and licence verdict, update
`signoff.yaml`, and stop for owner release approval.

**Acceptance:** all gates green; every S1/licence/disposition signed off; no
`data/` or `web/public/data/` change outside the documented pipeline.

## Reject / do not do

- 50k vector ingest or publication without a signed licence.
- Bulk GeoIndex mineral-occurrence copy.
- Radon as any inference criterion.
- WMS tile scraping or `GetFeatureInfo` as a numeric dataset.
- Extrapolating HiRes1 outside its footprint.
- Combining stream sediment and soil atlas in one score.
- Caching or pre-rendering WMS tiles without permission.
- Adding geochemistry or geophysics to the headline `GEOLOGY_CRITERIA`.
- Publishing a derived grid from a display-only service.

## Gates

Every WP: `make check`, `make web-check`, `uv run geocymru validate`.
Data WPs: the relevant `geocymru` step and a clean-room check for the new table.
UI WPs: `make web-e2e`.
Release: `make ci`, `make docs`, `make check-all`.

## Stop conditions

- A licence verdict cannot be reconciled from two independent sources.
- Coverage does not intersect the district the model claims to screen.
- A criterion cannot state its join, scale, cap, caveat and acceptance test.
- A pilot does not improve capture at fixed area.
- WMS display fails CORS, axis order or attribution with no fallback.
- Any gate fails.
- An S1/licence/disposition lacks signoff.
