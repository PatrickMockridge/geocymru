# Improvement plan — GeoCymru independent review 2026-11-29

**Review commit:** `74f07d5bbab3ec1ac2f1c993249f6f45ddaac2e6`
**Basis:** 35 verified findings (6 S1, 14 S2, 8 S3, 7 S4) from 51 reviewer
filings; see `findings/merged.jsonl`, `adjudication.yaml`, `synthesis.md`.
**Status:** plan only. The owner commits; the synthesis editor did not modify
`src/`, `web/src/`, `config/`, `data/` or `web/public/data/`.
**No human expert has signed off.** Every S1 is `pending_owner` in
`signoff.yaml`.

## Decision summary

### Top actions, in sequence

1. **Rebuild the NMRW join in the data chain** (WP-01). A clean checkout must
   write `site_features.parquet` and `site_commodities_nmrw.parquet` before
   `infer`. This gates everything else because the pinned build currently
   depends on an untracked prior artefact.
2. **Preserve evidence classes end-to-end** (WP-02). Publish stated, observed
   and inferred separately; stop the search-index/`DetailPanel` fallback that
   promotes inferred and observed rows to stated.
3. **Correct precious unit attribution** (WP-03). A unit panel must show that
   unit's estimate first, with parent/sibling/unallocated rows named and
   separated.
4. **Make the target-synthesis control real or remove it** (WP-04). Wire
   `state.synthesis` to a rendered target layer/panel, or delete the pills and
   the `synthesis=` URL key.
5. **Add count, manifest and clean-room gates** (WP-05). Gate the headline site,
   commodity, feature, estimate, target and history counts; verify the published
   manifest against the warehouse; fail CI when the NMRW join disappears.

### What not to do

- **Do not add a new inference** (secondary commodities, new sources, site-scale
  geology) until the trust fixes above are green and the new row has a
  confidence cap, a basis string and an acceptance test.
- **Do not merge OSM records into `sites`**, republish coal-tip geometry, or
  promote inferred/observed commodities into `sites.commodities`.
- **Do not increase the NMRW join radius** without a measured precision check;
  the 150 m / 60 m ambiguity guard is deliberate.
- **Do not present the trend line as a vein, the 1:625k host as site geology, or
  the precious estimates as reserves/resources.**
- **Do not describe this review as expert-validated**, and do not claim
  accessibility conformance from the measured barriers.
- **Do not bulk-copy HMLR title registers or publish individual proprietors.**

### Human sign-off items

| Item | Why | Finding |
|---|---|---|
| Precious unit attribution wording | Changes which production figures are public | REV-M-003 |
| NMRW joined-count claim | Public-claim correction | REV-M-004 |
| Uncertainty method (withdraw published priors; document flat model) | Model/methodology change; owner decided 2026-11-29 | REV-M-007 |
| Estimate tier/prior-only semantics | Changes published status meaning | REV-M-008 |
| Confidence wording | Public probability claims | REV-M-009 |
| Interval/reserves wording | Public estimate semantics | REV-M-010 |
| Heritage evidence weighting | Changes join/surface model | REV-M-013 |
| Alluvial class plausibility | Geological claim | REV-M-017 |
| Province model retention | Public data-contract decision | REV-M-012, REV-M-021 |
| Palette/CVD and keyboard focus | Accessibility barrier and remediation | REV-M-011, REV-M-027, REV-M-029, REV-M-034 |

## Work packages

Each package states theme, findings, problem, evidence, files, changes,
tests/gates, acceptance criteria, dependencies, effort, sequence and risk.
`S` ≈ up to a day, `M` ≈ a few days, `L` ≈ a week or more.

### WP-01 — Rebuild the NMRW heritage join in the data chain

- **Theme:** pipeline integrity (trust gate)
- **Findings:** REV-M-020, REV-M-023 (joined-count part)
- **Problem:** `build_inference` never calls `build_heritage`; a clean checkout
  loses 1,767 feature rows, 43 observed commodity rows and 143 feature-derived
  access classifications.
- **Evidence:** `src/geocymru/infer/build.py:99-105`,
  `src/geocymru/infer/heritage.py:97,178-179`,
  `reports/review/2026-11-29/audits/repro_clean_infer.json`.
- **Files:** `src/geocymru/infer/build.py`, `src/geocymru/cli.py`, `Makefile`,
  `config/expected_counts.yaml`.
- **Changes:** call `build_heritage(sites)` inside `build_inference` (or add a
  `geocymru heritage` step between `resolve` and `infer`); return/write both
  parquets before any consumer loads them; record joined/matched/unmatched
  counts.
- **Tests/gates:** unit test that `build_inference` calls `build_heritage`; a
  clean-room CI job that copies normalized data, deletes both parquets, runs
  `geocymru infer`, and asserts both exist with expected row counts.
- **Acceptance criteria:** (1) clean-room infer writes `site_features.parquet`
  with 1,767 ± documented rows and `site_commodities_nmrw.parquet`; (2)
  `site_inference` contains ≥143 `rule:access.nmrw*` rows in the clean run; (3)
  the clean-room counts match the pinned build within the documented tolerance;
  (4) CI fails if either file is absent.
- **Dependencies:** none. **Sequence:** 1. **Effort:** M.
- **Risk:** medium — the join changes downstream structure/commodity counts; the
  clean-room comparison must be deliberate and documented.

### WP-02 — Preserve stated/observed/inferred evidence classes end-to-end

- **Theme:** data correctness / evidence semantics (trust gate)
- **Findings:** REV-M-002, REV-M-006
- **Problem:** `publish.py` unions all commodity evidence classes into the search
  index; `DetailPanel` falls back to that union when `commodities_stated` is
  empty; `build_inference` concatenates observed NMRW rows into
  `commodities_stated`. 802 inferred-only and 15 observed-only sites render an
  inference as a source fact.
- **Evidence:** `src/geocymru/publish/publish.py:1762-1785`,
  `web/src/interaction/selectors.ts:47`,
  `web/src/components/DetailPanel.tsx:101-104`,
  `src/geocymru/infer/build.py:37-43,296`; warehouse query in REV-M-002.
- **Files:** `src/geocymru/publish/publish.py`, `src/geocymru/infer/build.py`,
  `web/src/interaction/selectors.ts`, `web/src/components/DetailPanel.tsx`,
  `src/geocymru/mcp/server.py`.
- **Changes:** publish `commodities_stated`, `commodities_observed`,
  `commodities_inferred` and `commodities_all` (or per-commodity objects with
  `evidence_class`, `basis`, `model_ref`, `confidence`); keep
  `commodities_stated` stated-only; use `commodities_all` only for filters with
  an "includes inferred" hint; render observed/inferred badges with basis.
- **Tests/gates:** publish-contract test; Vitest fixture for an inferred-only
  site (no active chips) and an observed-only site (observed badge); MCP snapshot.
- **Acceptance criteria:** (1) `site_inference.json` exposes distinct
  stated/observed/inferred sets or objects; (2) an inferred-only fixture renders
  zero active chips; (3) an observed-only fixture renders an observed badge, not
  a plain stated chip; (4) every inferred chip has basis and confidence in the
  payload; (5) `make web-check` green.
- **Dependencies:** WP-01 for a stable observed set. **Sequence:** 2.
  **Effort:** M. **Risk:** medium — changing the public contract may break MCP
  consumers; version or document the field change.

### WP-03 — Correct precious unit attribution

- **Theme:** data correctness (trust gate)
- **Findings:** REV-M-003
- **Problem:** `publish.py` includes every estimate sharing a `parent_record_id`
  in each unit file; `PreciousPanel` filters only `parent_record`, so every unit
  shows sibling estimates and the parent total under the selected unit.
- **Evidence:** `src/geocymru/publish/publish.py:974-978`,
  `web/src/components/PreciousPanel.tsx:91`,
  `web/public/data/precious/units/rheidol-valley.json` (8 rows, 7 foreign).
- **Files:** `src/geocymru/publish/publish.py`,
  `web/src/components/PreciousPanel.tsx`.
- **Changes:** publish only `unit_id == selected` rows in `estimates`, plus
  separate `parent_record` and `unallocated` blocks with area names; select and
  label the opened unit's row first; keep share visible.
- **Tests/gates:** publication test asserting every row in
  `units/<slug>.json` has `unit_id == unit:<slug>` or an explicit parent/
  unallocated scope; Vitest that Rheidol and Dylife tables differ.
- **Acceptance criteria:** (1) Rheidol panel shows Rheidol's 390 koz row as the
  selected unit; (2) Ystwyth/Van rows are absent or clearly labelled as context;
  (3) parent total is in a separate labelled block; (4) no row without an
  owning-unit label.
- **Dependencies:** none. **Sequence:** 3. **Effort:** S.
- **Risk:** low-medium — public figures change attribution; owner sign-off
  required.

### WP-04 — Make the target-synthesis control real or remove it

- **Theme:** interaction (trust gate)
- **Findings:** REV-M-001, REV-M-022 (target/grid consumer)
- **Problem:** the Gold/Silver pills change only `?synthesis=`; `Scene` has no
  synthesis field and no MapLibre layer reads it. 93 gold and 92 silver target
  geometries are published but unreachable.
- **Evidence:** `web/src/interaction/reduce.ts:439-440`,
  `web/src/map/scene.ts:59-67`,
  `web/src/interaction/contracts.ts:102-103`,
  `reports/review/2026-11-29/audits/synthesis_consumers.csv`.
- **Files:** `web/src/map/scene.ts`, `web/src/map/layerPlan.ts`,
  `web/src/map/map.ts`, `web/src/interaction/registry.ts`,
  `web/src/interaction/contracts.ts`, `web/src/components/Sidebar.tsx`,
  `src/geocymru/publish/publish.py` (target layer data).
- **Changes:** add `synthesis` to `Scene`; add `precious-gold-target` /
  `precious-silver-target` layer specs and legend entries; render target fill/
  outline with score decomposition, `calibration_status` and caveats; or remove
  the pills and URL key. Add a model selector over the 40 screening columns if
  the synthesis panel is built (ties to WP-10).
- **Tests/gates:** Scene conformance test that every `result: toggle` action
  changes a Scene field; `make web-check`; `make web-e2e` for the URL round-trip
  and non-zero map diff.
- **Acceptance criteria:** (1) clicking Gold changes the rendered Scene and the
  map diff is non-zero; (2) the target panel shows score components and
  calibration status; (3) `?synthesis=gold` round-trips; (4) no action with
  `result: toggle` is a no-op.
- **Dependencies:** WP-01 not required; target tables already exist.
  **Sequence:** 4. **Effort:** M. **Risk:** medium — new layer must respect the
  pure-Scene boundary and the pin/area priority rules.

### WP-05 — Add count, manifest and clean-room gates

- **Theme:** pipeline integrity (trust gate)
- **Findings:** REV-M-023, REV-M-021 (manifest part), REV-M-004 (joined count)
- **Problem:** `check_counts` covers only source tables; `site_features`,
  `site_commodities`, estimates, tracts, targets, history and headline site
  counts are ungated. Stale province artefacts pass `validate`.
- **Evidence:** `src/geocymru/validate/checks.py:32-58,1194`,
  `reports/review/2026-11-29/audits/validator_coverage.csv`.
- **Files:** `config/expected_counts.yaml`, `src/geocymru/validate/checks.py`,
  `src/geocymru/publish/publish.py`.
- **Changes:** add expected-count entries for `sites`, `site_commodities`,
  `site_features`, `precious_estimates`, `precious_tracts`,
  `precious_gold_targets`, `precious_silver_targets`, `history_nodes`,
  `history_edges`; require `site_features`; reconcile `manifest.json` /
  `datapackage.json` membership and counts against the warehouse; add a
  clean-room job from WP-01.
- **Tests/gates:** pytest that deleting `site_features` fails validate; pytest
  that a count change fails; `make check`; CI clean-room job.
- **Acceptance criteria:** (1) `geocymru validate` fails when any gated count
  changes without a config update; (2) it fails when `site_features` is missing;
  (3) every advertised download is in the manifest/datapackage; (4) the
  clean-room infer passes the count checks.
- **Dependencies:** WP-01 for stable expected values. **Sequence:** 5.
  **Effort:** M. **Risk:** medium — counts must be set from a known-good build to
  avoid flaky CI.

### WP-06 — Correct public counts and anchors

- **Theme:** doc/config drift
- **Findings:** REV-M-004, REV-M-024, REV-M-025
- **Problem:** README says 10,607 NMRW features joined (1,767 rows/1,024 sites),
  937/92 dedup counts (actual 943/90), 80 history stops (actual 79), and the
  rendering standard says 36 MapLibre ids (actual 40).
- **Evidence:** `README.md:30,43`, `docs/rendering-standard.md:246`,
  `config/sources.yaml:65`, warehouse queries in the findings.
- **Files:** `README.md`, `config/sources.yaml`, `docs/rendering-standard.md`,
  `docs/history.md`, `docs-internal/reviews/2026-11-29-independent-review/claims-register.md`.
- **Changes:** rewrite the claims with the verified denominators; generate
  counts in publish where practical; update the claims register statuses.
- **Tests/gates:** a docs check that generated counts match the warehouse (or a
  reviewed manual count record); `mdbook build`.
- **Acceptance criteria:** (1) README states "10,607 records screened; 1,717
  joined to 1,024 sites"; (2) dedup counts are 943/90; (3) history stops are 79;
  (4) the rendering standard says 40 in both places; (5) `make docs` is clean.
- **Dependencies:** WP-05 for gated numbers. **Sequence:** 6. **Effort:** S.
- **Risk:** low; owner must approve public wording.

### WP-07 — Label estimates, prior-only status and confidence

- **Theme:** information display / evidence semantics
- **Findings:** REV-M-008, REV-M-009, REV-M-010
- **Problem:** intervals are unlabelled; there is no "not reserves/resources"
  caveat; `prior_only` contradicts `tier`; zero-anchor rows are not flagged;
  five different scores are called "confidence" and shown as bare percentages.
- **Evidence:** `web/src/lib/precious.ts:219-225`,
  `web/src/components/PreciousPanel.tsx:150,174`,
  `web/src/components/PreciousEstimateBar.tsx:18`,
  `web/src/components/DetailPanel.tsx:162`,
  `web/src/components/EvidenceBadge.tsx:25`,
  `src/geocymru/precious/accounting.py:273,299`.
- **Files:** `web/src/lib/precious.ts`, `web/src/components/PreciousPanel.tsx`,
  `web/src/components/PreciousEstimateBar.tsx`,
  `web/src/components/PreciousList.tsx`,
  `web/src/components/EvidenceBadge.tsx`,
  `web/src/components/DetailPanel.tsx`,
  `web/src/components/DistrictPanel.tsx`,
  `web/src/components/ReachPanel.tsx`,
  `src/geocymru/precious/accounting.py`, `src/geocymru/publish/publish.py`.
- **Changes:** add "80% interval (P10-P90)", P10/P50/P90 labels and "modelled
  historical output, not reserves or resources"; keep `p10_oz` in
  `precious/index.json`; separate tier/prior_only/residual flags; add an
  "no anchor" badge; rename confidence per surface (corroboration, data
  completeness, profile strength, convergence) and add a "not a probability"
  note.
- **Tests/gates:** Vitest snapshots for the panel copy; pytest invariant
  `tier=='anchored' implies anchors>0 or recorded_oz>0`; a test that
  `anchors==0` implies a prior/grade-only badge or explicit tier note.
- **Acceptance criteria:** (1) every interval is labelled 80% (P10-P90); (2)
  "not reserves or resources" appears wherever a P50 is shown; (3) no row shows
  "ANCHORED PRIOR ONLY" with zero anchors; (4) NE Wales' 8.25 Moz row is marked
  no-anchor/prior and shows confidence; (5) no surface shows a bare "confidence
  NN%" without naming the measure or the not-a-probability caveat.
- **Dependencies:** WP-05 for the estimate-count gate. **Sequence:** 7.
  **Effort:** M. **Risk:** medium; owner sign-off on wording and status meaning.

### WP-08 — Make published assumptions and config match the reachable model

- **Theme:** doc/config drift / methodology
- **Findings:** REV-M-007, REV-M-021 (config part)
- **Problem:** `assumptions.json`/`llms.txt` publish size-class, sparsity,
  Crown-bias and prior-only adjustments that `accounting.py` does not apply;
  `criteria.yaml` is never read; `landforms.yaml` is duplicated in code.
- **Evidence:** `src/geocymru/precious/accounting.py:66-67,123-124,197`,
  `config/precious/assumptions.yaml:16-43`,
  `src/geocymru/infer/surface.py:13-25`,
  `reports/review/2026-11-29/audits/orphan_modules.csv`.
- **Files:** `src/geocymru/precious/accounting.py`,
  `config/precious/assumptions.yaml`, `config/precious/criteria.yaml`,
  `web/public/data/precious/assumptions.json`, `web/public/data/llms.txt`,
  `src/geocymru/infer/surface.py`, `config/precious/README.md`.
- **Changes:** withdraw the published priors from assumptions/docs and state
  the flat-uplift model (owner decision 2026-11-29); retire the unreachable
  criteria/specialist-lens config and the province geometry builder, keeping
  `provinces.yaml` only as the production-entry/accounting-unit mapping; load
  landforms through its loader or delete the duplicate YAML; add a test that
  every published assumption key is read by reachable code. Priors return only
  as a research track.
- **Tests/gates:** pytest that walks `assumptions.json` keys and asserts a
  production reader; a config-reachability test.
- **Acceptance criteria:** (1) no published assumption key is unread by
  reachable code; (2) unreachable criteria/specialist-lens config and the
  province geometry builder are retired; (3) the method description in
  `llms.txt` matches the computed flat-uplift model.
- **Dependencies:** WP-07 for the estimate presentation. **Sequence:** 8.
  **Effort:** L. **Risk:** high — deleting config/modules changes the public
  contract; owner sign-off required.

### WP-09 — Fix structural and surface-model confidence and basis

- **Theme:** information display / inference value
- **Findings:** REV-M-005, REV-M-016
- **Problem:** the structural badge shows site convergence (0.46) rather than
  cluster/trend confidence; anchors, length/width and the not-a-vein caveat are
  hidden. Surface expression shows the underground model's confidence for 91%
  of sites and neither model exposes its basis.
- **Evidence:** `web/src/components/DetailPanel.tsx:234-261,288-311`,
  `web/src/interaction/registry.ts:438-467`, warehouse queries in the findings.
- **Files:** `src/geocymru/infer/structure.py`,
  `src/geocymru/infer/build.py`, `web/src/components/DetailPanel.tsx`,
  `web/src/interaction/registry.ts`, tile emitters.
- **Changes:** carry `cluster_confidence`, `trend_confidence`, `n_anchors`,
  `length_km`, `width_km`, `valley_share` into site/structure tiles; show them
  in the site panel and popover; carry `surface.confidence` and each model's
  basis string; copy the trend caveat into the popover.
- **Tests/gates:** pytest that the tile fields exist; Vitest that the surface
  badge uses `surface.confidence`; Scene/registry conformance test.
- **Acceptance criteria:** (1) Parys panel shows 0.70 cluster / 0.66 trend / 9
  anchors / 3.64 km; (2) the surface badge equals `site_surface.confidence`;
  (3) both model sections show a basis; (4) the popover carries the caveat.
- **Dependencies:** none. **Sequence:** 9. **Effort:** S.
- **Risk:** low-medium; owner sign-off on the structural confidence wording.

### WP-10 — Surface computed-unused fields

- **Theme:** information utilisation
- **Findings:** REV-M-015, REV-M-022
- **Problem:** BGS process/environment (4,338 rows), aspect/TPI-500/relative
  elevation (2,778 rows) and 40 screening-grid model columns (20,789 cells) are
  computed and published but never consumed.
- **Evidence:** `src/geocymru/infer/geology.py:92-93`,
  `src/geocymru/infer/surface.py:28-51`,
  `web/src/components/DetailPanel.tsx:313-325`,
  `reports/review/2026-11-29/audits/field_utilisation.csv`.
- **Files:** `web/src/components/DetailPanel.tsx`,
  `src/geocymru/infer/surface.py`, `src/geocymru/publish/publish.py`,
  `web/src/map/layerPlan.ts`, `web/src/interaction/registry.ts`.
- **Changes:** show host process/environment and aspect/TPI-500/relative
  elevation; add a model selector or synthesis model view over
  `geology_*/support_*/confidence_*`; or drop the unused columns and document
  export-only fields.
- **Tests/gates:** field-utilisation gate reports the columns as used; Vitest
  for the new panel rows; publish test for any new export.
- **Acceptance criteria:** (1) ≥95% of host-bearing sites show process and
  environment; (2) the three terrain fields render for ≥95% of sites; (3) either
  the per-model grid evidence is reachable in the UI/MCP or the unused columns
  are removed from the export; (4) no change to commodity or host confidence.
- **Dependencies:** WP-04 if the grid is surfaced through the synthesis panel.
  **Sequence:** 10. **Effort:** M. **Risk:** low.

### WP-11 — Use NMRW period and evidence class

- **Theme:** information utilisation / evidence semantics
- **Findings:** REV-M-013, REV-M-014
- **Problem:** NMRW `period` (10,202 dated records) and `evidence` class are
  ingested but unused; documents-only features get the same confidence as
  earthworks; 2,182 sites have no date.
- **Evidence:** `src/geocymru/infer/heritage.py:69-80,132`,
  `src/geocymru/infer/heritage.py:15-37`, warehouse queries in the findings.
- **Files:** `src/geocymru/infer/heritage.py`, `data/normalized/site_features`
  schema, `web/src/components/DetailPanel.tsx`, `web/src/components/Sidebar.tsx`,
  `web/src/lib/filters.ts`.
- **Changes:** add `feature_period` / `feature_period_precision` and
  `evidence_class` to `site_features`; weight confidence by evidence class
  (earthwork > structure/ruin > documents/cropmark) with a documented cap; add a
  "Feature period (NMRW)" panel row and period facet; never overwrite
  `first_year`/`last_year`.
- **Tests/gates:** pytest that documents-only rows within 25 m score below
  earthwork; pytest that period never enters `sites.first_year`; Vitest for the
  period row.
- **Acceptance criteria:** (1) ≥1,000 currently undated sites gain an NMRW
  feature period; (2) the row is labelled "feature period" with precision; (3)
  documents-only confidence is below earthwork at the same distance; (4) the
  before/after count of surface-expression class changes is reported.
- **Dependencies:** WP-01 (join reproducibility). **Sequence:** 11.
  **Effort:** M. **Risk:** medium; changes the heritage/surface model and needs
  owner sign-off.

### WP-12 — Add district/period filters and summarise active filters

- **Theme:** information display / interaction
- **Findings:** REV-M-031, REV-M-032
- **Problem:** only type, commodity and min-sources filters exist; district,
  period, source and confidence are absent; active filters are not summarised
  near the count.
- **Evidence:** `web/src/interaction/contracts.ts:106-108`,
  `web/src/components/Sidebar.tsx:417-430`,
  `reports/review/2026-11-29/audits/control_usage.csv`.
- **Files:** `web/src/interaction/model.ts`, `contracts.ts`, `reduce.ts`,
  `url.ts`, `web/src/lib/filters.ts`, `web/src/components/Sidebar.tsx`.
- **Changes:** add district, first/last-year range, source and confidence
  filters with URL parameters; show active-filter chips beside "Showing X of Y"
  with individual clear controls.
- **Tests/gates:** Vitest reducer/URL round-trip; `make web-check`;
  `make web-e2e` for filter selection and empty set.
- **Acceptance criteria:** (1) a district filter and a year-range filter exist
  and round-trip in the URL; (2) active filters are named near the count; (3)
  reset clears all filters; (4) an empty set shows "no sites" and not a map bug.
- **Dependencies:** WP-11 for a period source. **Sequence:** 12. **Effort:** L.
  **Risk:** medium; URL/state model change must follow `docs/state-model.md`.

### WP-13 — Repair the MCP and data-download contract

- **Theme:** agent access / pipeline integrity
- **Findings:** REV-M-012, REV-M-021, REV-M-035
- **Problem:** `precious_clusters` returns `[]`; a served
  `precious/clusters.geojson` holds 31 stale features from the withdrawn v1
  model, and the province/fairway/cluster/indicator artefacts are absent from
  the manifest and datapackage; missing `/data/*` paths return 200 HTML.
- **Evidence:** `src/geocymru/mcp/server.py:824-840`,
  `src/geocymru/precious/build.py:110-129`,
  `web/public/data/llms.txt`, `reports/review/2026-11-29/reviewer-evidence/c/dom/T9-downloads.json`.
- **Files:** `src/geocymru/mcp/server.py`, `src/geocymru/precious/build.py`,
  `src/geocymru/publish/publish.py`, `web/public/data/llms.txt`,
  `web/vite.config.ts` (or the static server config).
- **Changes:** retire the province/fairway/cluster/indicator model and delete
  the stale files/links (owner decision 2026-11-29; do not wire the v1
  builders); remove the placeholder tools or return an explicit not_published
  status; generate the llms.txt tool list from the server registry; return 404
  for missing `/data/*`.
- **Tests/gates:** MCP contract test; publish test that every advertised path is
  in the manifest; HTTP test that a missing `/data` path is 404.
- **Acceptance criteria:** (1) `precious_clusters` returns current cluster rows
  or an explicit not_published status; the stale v1 file is rebuilt or removed;
  (2) every advertised download is built by reachable code and hashed in the
  manifest; (3) missing `/data/*` returns 404; (4) llms.txt and the server
  registry agree.
- **Dependencies:** WP-05 for manifest gating. **Sequence:** 13. **Effort:** M.
- **Risk:** medium; retire only after removing all links and tests; no
  replacement model is promised.

### WP-14 — Fix layer legibility, legend decoding and palette/CVD

- **Theme:** cartography / accessibility
- **Findings:** REV-M-011, REV-M-027, REV-M-017 (class copy)
- **Problem:** alluvial/trend lines are 0.6-1.6 px, 2.0-2.9:1 contrast and
  lost at working zooms; the legend gives one swatch per multi-class layer and
  lists hidden marks; the site-type palette has near-identical CVD pairs.
- **Evidence:** `config/layers.yaml:184-223`, `web/src/map/map.ts:361-372`,
  `web/src/interaction/registry.ts:433,470`, `web/src/interaction/legend.ts`,
  `web/src/lib/colours.ts:7`, `reports/review/2026-11-29/audits/colour_cvd.csv`.
- **Files:** `config/layers.yaml`, `web/src/map/map.ts`,
  `web/src/interaction/registry.ts`, `web/src/interaction/legend.ts`,
  `web/src/lib/colours.ts`, `web/src/components/ReachPanel.tsx`.
- **Changes:** increase line width/opacity or add a halo; darken the alluvial
  palette to ≥3:1; add high/moderate/low and commodity legend swatches; make the
  legend Scene-aware; add a second channel (width/pattern/label) for CVD pairs;
  state the class thresholds and the geology-only rule in the reach panel.
- **Tests/gates:** `make web-check`; the colour audit harness; `make web-e2e`
  for layer-on visibility; a legend conformance test that every multi-class
  layer has one swatch per class.
- **Acceptance criteria:** (1) alluvial classes reach ≥3:1 against the map
  background; (2) high/moderate differ by ≥deltaE 10 under deuteranopia/protanopia
  or carry a second channel; (3) the legend decodes class/commodity colours and
  hides hidden layers; (4) the reach panel states the thresholds and
  geology-only rule.
- **Dependencies:** none. **Sequence:** 14. **Effort:** M.
- **Risk:** medium; human accessibility sign-off required.

### WP-15 — Fix interaction, focus and layout defects

- **Theme:** interaction / accessibility
- **Findings:** REV-M-019, REV-M-028, REV-M-029, REV-M-030, REV-M-033, REV-M-034
- **Problem:** source records load forever when the request fails; the
  off-canvas sidebar stays tabbable; attribution overlays the panel; the mobile
  header overflows; the search combobox cannot be operated from the keyboard;
  depth and prior-only labels are duplicated.
- **Evidence:** `web/src/components/DetailPanel.tsx:360`,
  `web/src/styles.css:51,1128`, `web/src/components/Sidebar.tsx:189-191`,
  DOM captures in `reports/review/2026-11-29/reviewer-evidence/c/dom/`.
- **Files:** `web/src/components/DetailPanel.tsx`,
  `web/src/components/Sidebar.tsx`, `web/src/components/PreciousPanel.tsx`,
  `web/src/styles.css`, `web/src/App.tsx`.
- **Changes:** add loading/error/empty state to source records; mark the closed
  sidebar inert/visibility-hidden and manage panel focus; raise the panel
  stacking context or inset attribution; give the mobile header an auto/min
  height or icon-only control; implement the combobox keyboard pattern; render
  depth/prior-only once.
- **Tests/gates:** Vitest empty/error state; `make web-e2e` at 390x844 and
  1440x900; a keyboard-only e2e path; a human assistive-technology check.
- **Acceptance criteria:** (1) a failed source fetch shows "Could not load source
  records" and an empty result shows "No source records"; (2) the closed sidebar
  is not in the tab order; (3) attribution does not overlap the open panel; (4)
  ArrowDown/Enter operate search results with `aria-activedescendant`; (5) depth
  and prior-only each appear once.
- **Dependencies:** none. **Sequence:** 15. **Effort:** M.
- **Risk:** low-medium; human keyboard/AT sign-off required.

### WP-16 — Reorient the first screen and sidebar hierarchy

- **Theme:** information architecture / uniqueness
- **Findings:** REV-M-018, REV-M-026
- **Problem:** the lede names only the three site sources; the sidebar is 4,527
  px tall in an 842 px viewport; Layers, legend and filters sit 2-5 screens down;
  the unique inference surfaces are hidden.
- **Evidence:** `web/src/components/Sidebar.tsx:159-162`,
  `reports/review/2026-11-29/reviewer-evidence/c/dom/default-1440.json`,
  `shots/01-default-desktop.png`.
- **Files:** `web/src/components/Sidebar.tsx`, `web/src/styles.css`,
  `web/src/components/ThemeList.tsx`/`PreciousList.tsx` (collapse).
- **Changes:** rewrite the lede to state the integrated register and inferred
  underground/structural/alluvial/precious models; move a compact Layers+Legend
  block above Mining history or make it sticky; collapse long catalogues by
  default; summarise active state near the count.
- **Tests/gates:** `make web-e2e` first-load snapshot; a layout test that Layers
  and legend are within the first viewport at 1440x900; `mdbook build`.
- **Acceptance criteria:** (1) the first screen names at least the register and
  the inferred structural/underground models; (2) Layers and legend are reachable
  within one viewport or one click; (3) the theme/precious catalogues are
  collapsed by default; (4) active filters/layers are summarised near the count.
- **Dependencies:** WP-14 for legend content, WP-12 for filter summary.
  **Sequence:** 16 (last). **Effort:** M. **Risk:** low-medium; changing the
  first screen affects the uniqueness proposition and should be reviewed with
  the owner.

## Opportunity register

Scored as `value × evidence_strength × data_readiness / risk`, with readiness 5
(warehouse), 4 (normalise), 2 (declared not ingested), 1 (new source or
calibration). `out_of_scope` items are not scored. Merged duplicates are noted.

| ID | Opportunity | Value | Evid. | Ready | Risk | Score | Disposition | Source |
|---|---|---:|---:|---:|---:|---:|---|---|
| OPP-15 | Trend/cluster evidence panel | 4 | 4 | 5 | 1 | 80.0 | now | OPP-B-04 |
| OPP-05 | BGS process/environment per site | 3 | 4 | 5 | 1 | 60.0 | now | OPP-A-05 |
| OPP-19 | Alluvial reach list/download | 3 | 4 | 5 | 1 | 60.0 | later | OPP-B-09 |
| OPP-09 | Wire target synthesis | 5 | 4 | 5 | 2 | 50.0 | now | OPP-A-09 + OPP-B-02 |
| OPP-14 | Screening-grid per-model evidence | 4 | 5 | 5 | 2 | 50.0 | now | OPP-B-03 |
| OPP-17 | Per-commodity evidence contract | 4 | 5 | 5 | 2 | 50.0 | now | OPP-B-06 |
| OPP-06 | Terrain TPI-500/aspect/relief | 3 | 3 | 5 | 1 | 45.0 | now | OPP-A-06 |
| OPP-01 | NMRW feature period | 4 | 4 | 5 | 2 | 40.0 | now | OPP-A-01 |
| OPP-11 | Superficial-cover host confidence | 3 | 4 | 5 | 2 | 30.0 | now | OPP-A-11 |
| OPP-16 | Province/fairway/cluster pipeline | 5 | 4 | 5 | 4 | 25.0 | next | OPP-B-05 |
| OPP-07 | Activity-date timeline/filter | 4 | 3 | 4 | 2 | 24.0 | next | OPP-A-07 |
| OPP-12 | Quarry exposure class per probe | 3 | 3 | 5 | 2 | 22.5 | later | OPP-A-12 |
| OPP-02 | NMRW evidence-class weighting | 4 | 3 | 5 | 3 | 20.0 | now | OPP-A-02 |
| OPP-03 | Nearest-fault strike/orientation | 4 | 3 | 5 | 3 | 20.0 | next | OPP-A-03 |
| OPP-04 | Igneous proximity/Au-Ag affinity | 4 | 3 | 5 | 3 | 20.0 | next | OPP-A-04 |
| OPP-10 | Link unmatched NMRW records | 5 | 4 | 4 | 4 | 20.0 | next | OPP-A-10 + OPP-B-07 |
| OPP-08 | Secondary-commodity inference | 5 | 3 | 1 | 4 | 3.75 | research | OPP-A-08 + OPP-B-01 |
| OPP-18 | Size-class/sparsity/Crown priors | 4 | 3 | 1 | 4 | 3.0 | research | OPP-B-08 |
| OPP-13 | Alluvial calibration (≥5 localities) | 5 | 2 | 1 | 4 | 2.5 | research | OPP-A-13 |
| OPP-20 | 3D lode/vein geometry | 5 | 1 | — | 5 | — | out_of_scope | OPP-A-14 |
| OPP-21 | Site-scale BGS/BritPits host | 4 | 1 | — | 2 | — | out_of_scope | OPP-A-15 |

**Disposition notes.** `now` means it can be scheduled in the next two cycles
after the trust gates. `next` needs a design or data step. `research` needs a
calibration or held-out evaluation first. `later` is valuable but lower
priority than the flagship contract work. `out_of_scope` is licence-restricted
or needs data not in the public domain.

## Traceability matrix

| Finding | Severity | WP | Primary file | Test/gate |
|---|---|---|---|---|
| REV-M-001 | S1 | WP-04 | `web/src/map/scene.ts` | Scene conformance; web-e2e |
| REV-M-002 | S1 | WP-02 | `src/geocymru/publish/publish.py` | publish contract; UI fixture |
| REV-M-003 | S1 | WP-03 | `src/geocymru/publish/publish.py` | unit publication test |
| REV-M-004 | S1 | WP-05, WP-06 | `README.md`, `config/expected_counts.yaml` | count gate; docs |
| REV-M-005 | S2 | WP-09 | `web/src/components/DetailPanel.tsx` | structure field test |
| REV-M-006 | S2 | WP-02 | `src/geocymru/infer/build.py` | evidence contract |
| REV-M-007 | S1 | WP-08 | `src/geocymru/precious/accounting.py` | assumption-consumption test |
| REV-M-008 | S2 | WP-07 | `src/geocymru/precious/accounting.py` | prior-only invariant |
| REV-M-009 | S2 | WP-07 | `web/src/components/EvidenceBadge.tsx` | label snapshot |
| REV-M-010 | S3 | WP-07 | `web/src/lib/precious.ts` | interval copy test |
| REV-M-011 | S3 | WP-14 | `config/layers.yaml` | colour audit; web-e2e |
| REV-M-012 | S2 | WP-13 | `src/geocymru/mcp/server.py` | MCP contract |
| REV-M-013 | S2 | WP-11 | `src/geocymru/infer/heritage.py` | evidence weighting test |
| REV-M-014 | S2 | WP-11 | `src/geocymru/infer/heritage.py` | period test |
| REV-M-015 | S2 | WP-10 | `web/src/components/DetailPanel.tsx` | field utilisation |
| REV-M-016 | S2 | WP-09 | `web/src/components/DetailPanel.tsx` | surface confidence test |
| REV-M-017 | S3 | WP-14 | `web/src/components/ReachPanel.tsx` | copy test |
| REV-M-018 | S3 | WP-16 | `web/src/components/Sidebar.tsx` | first-load e2e |
| REV-M-019 | S4 | WP-15 | `web/src/components/DetailPanel.tsx` | render snapshot |
| REV-M-020 | S1 | WP-01 | `src/geocymru/infer/build.py` | clean-room CI |
| REV-M-021 | S2 | WP-05, WP-13 | `src/geocymru/precious/build.py` | manifest gate |
| REV-M-022 | S2 | WP-04, WP-10 | `web/src/map/layerPlan.ts` | grid consumer test |
| REV-M-023 | S2 | WP-05 | `src/geocymru/validate/checks.py` | validate count test |
| REV-M-024 | S3 | WP-06 | `README.md` | docs count check |
| REV-M-025 | S4 | WP-06 | `docs/rendering-standard.md` | docs check |
| REV-M-026 | S3 | WP-16 | `web/src/components/Sidebar.tsx` | layout e2e |
| REV-M-027 | S4 | WP-14 | `web/src/lib/colours.ts` | colour audit |
| REV-M-028 | S3 | WP-15 | `web/src/components/DetailPanel.tsx` | empty/error test |
| REV-M-029 | S4 | WP-15 | `web/src/styles.css` | keyboard e2e |
| REV-M-030 | S4 | WP-15 | `web/src/styles.css` | layout test |
| REV-M-031 | S3 | WP-12 | `web/src/components/Sidebar.tsx` | filter state test |
| REV-M-032 | S2 | WP-12 | `web/src/interaction/contracts.ts` | filter URL test |
| REV-M-033 | S4 | WP-15 | `web/src/styles.css` | 390 px layout test |
| REV-M-034 | S4 | WP-15 | `web/src/components/Sidebar.tsx` | keyboard e2e |
| REV-M-035 | S2 | WP-13 | static server config | 404 test |

## Non-goals

- **No new source.** This plan does not add a source outside
  `config/sources.yaml` or a new licence lane.
- **No OSM merge.** OpenStreetMap records never enter the open `sites` table.
- **No coal-tip geometry or attributes.** Link out only.
- **No site-scale geology claim.** The 1:625k host and district model remain
  regional proxies; the plan does not present them as site geology.
- **No reserves/resources language.** Precious estimates remain modelled
  historical output with 80% intervals and recorded floors.
- **No ownership register.** Tenure remains cited, dated assertions; no
  proprietors/officers/PSCs.
- **No new inference without a gate.** Secondary-commodity inference, priors and
  alluvial calibration are `research`; they may not ship without a confidence
  cap, a basis string and an acceptance test.
- **No accessibility conformance claim.** The plan fixes measured barriers; it
  does not certify WCAG conformance without a human audit.
- **No human-expert validation claim.** Owner sign-off is required for the
  geological, estimate, heritage and accessibility items flagged above.
