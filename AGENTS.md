# Agent notes

## Commands

- Python: `uv run ...` from the repo root.
- Web: `cd web && npm ...`.
- Gate: `make check` runs ruff, pyright, pytest and the data checks.
- Data-free gate: `make ci` runs lint, typecheck, tests, web-check, docs and
  packaging; this is what CI runs.
- Web gate: `make web-check` runs TypeScript, Vitest and `web/scripts/ui-gate.mjs`.
- E2E: `make web-e2e` builds and drives headless Chromium; it needs data and
  Chromium.
- Docs: `make docs` cleans and builds the handbook into `web/public/docs/`;
  `make site` builds docs and the web client together.
- Docs gate: `tests/test_docs.py` checks SUMMARY, orphan chapters, the
  `docs-internal/` separation and relative chapter links.
- Data chain: `ingest -> normalize -> geology -> designations -> catchments ->
  rivers -> railways -> ohm -> nmrw -> resolve -> lidar -> terrain -> infer ->
  precious -> history -> tenure -> corpus-index -> build -> tiles -> publish ->
  validate`.
- `geocymru lidar` downloads 3.6 GB into `data/raw/lidar/`; never commit it.

## Required reading

- Read `docs/rendering-standard.md` before changing `web/src/map/**`,
  `web/src/interaction/**`, `web/src/lib/filters.ts`, `config/layers.yaml`, the
  `layers.json` emission in `src/geocymru/publish/publish.py`,
  `src/geocymru/tiles/**` or `src/geocymru/terrain/**`.
- Read `docs/state-model.md` for filter state and `docs/ui-interaction.md` for
  actions and effects. The rendering standard binds them; it does not replace
  them.
- Read `docs/index.md` and `docs/SUMMARY.md` before adding or moving
  documentation.

## Rules

- Never hand-edit `web/public/data/`, `web/public/docs/` or `data/`. Regenerate
  through the CLI or `make docs`.
- `docs/` is the published mdBook source; internal review and audit papers live
  in `docs-internal/` and must never be added to `docs/SUMMARY.md`.
- Do not hard-code data counts or full tool/download tables in user docs; link
  to the live data, `datapackage.json`, `licences.json` or `llms.txt`.
- Never add a source that is not in `config/sources.yaml` with a licence lane.
- Never merge OSM records into the open `sites` table. ODbL contamination is a
  release blocker.
- Never republish coal-tip geometry or attributes. Link out only.
- Every published site must have at least one row in `site_sources`.
- Never promote an inferred commodity into `sites.commodities`. Stated and
  observed evidence goes in `site_commodities`; inferred rows stay flagged.
- Every inferred row needs `basis` and `confidence`; inferred confidence is
  capped at 0.85. Depth is a class, never a point measurement.
- Precious-metal estimates are modelled historical output with 80% intervals,
  never reserves or resources. Recorded output is a floor. Keep accounting units
  distinct so overlapping gold provinces are not double counted.
- Small mines and sparse clusters lower the reporting-probability prior; state
  the assumption and publish the sensitivity. Do not present a prior-only row as
  a measurement.
- Every history entity, relation, theme and stop needs a citation in
  `config/history/citations.yaml`; every theme needs at least two. `curated`
  history never enters the stated site tables. Documented site links must be
  explicit, source-resolved or a unique exact name + district; never fuzzy.
- No Wikipedia article text and no coal-tip geometry/attributes in history data.
  Commons images are allowlisted PD/CC0/CC BY/CC BY-SA only, hotlinked with
  per-file attribution.
- Do not present the 1:625k host rock or the district model as site-scale
  geology.
- Tenure records are cited, dated assertions, not an ownership register. Never
  publish individual proprietors, officers or PSCs; never bulk-copy an HMLR
  title register; a licence, option, permit or operating company is not mineral
  ownership.
- Corpus text must be public domain, OGL, CC0, CC BY or CC BY-SA. Never fetch a
  citation-only or in-copyright work; OCR is not a factual authority and never
  writes a graph claim.
- When a source refresh changes a count, update `config/expected_counts.yaml`
  deliberately and say why in the commit message.
- Do not commit as an agent; the repo owner commits.

## Licence rules

- Code is AGPL-3.0-or-later (`LICENSE`, `NOTICE`). Data keeps its source
  licences; never relicense data or add code under an incompatible licence.
- Do not edit `LICENSE`; it is the verbatim FSF text. The copyright line and
  the "or later" grant live in `NOTICE`.
- New dependencies must be AGPL-compatible. Update the lockfiles and state the
  licence impact in the commit or pull request.
- Every first-party source file under `src/`, `tests/`, `web/src/`,
  `web/scripts/`, `scripts/` and the `Makefile` carries the SPDX header
  (`SPDX-FileCopyrightText` + `SPDX-License-Identifier: AGPL-3.0-or-later`).
  `tests/test_spdx.py` enforces it; do not add headers to docs, config,
  generated data, lockfiles or vendored code.
- Keep the AGPL section 13 source link visible when deploying. Deploy a build
  of this public source.

## Rendering rules

- Rendering is a pure, total, deterministic function of state. The same state
  produces the same `Scene`. `web/src/map/scene.ts:buildScene` is the pure
  function; no `fetch`, DOM, MapLibre, clock, random or mutable module state in
  it or in `layerPlan.ts`.
- Effects are values interpreted once by `web/src/interaction/effects.ts`.
  `web/src/map/map.ts:applyScene` is the only MapLibre mutation boundary and
  must not move the camera; terrain pitch is the `terrainPitch` effect.
- Every `ConfigLayerId` in `config/layers.yaml` must appear in
  `web/src/map/layerPlan.ts`; every family member must be in `MAP_LAYER_IDS`.
  Every `MapLayerId` must have a `LAYER_KIND`. Use `familyOf(id)` for
  visibility; do not re-encode the mapping.
- New actions and layer specs update `contracts.ts`, labels, legend and
  conformance tests. Run `make web-check`; run `make web-e2e` when click,
  camera or URL behaviour changes. Rendering changes without tests are not
  mergeable.
- Every clickable point mark is a pin: it must resolve to its own stable
  record, outrank area polygons, and open a record-specific panel or popover.
  Co-located pins list their records; no pin may open a district, unit or theme
  area panel.

## Community and security

- Follow `CODE_OF_CONDUCT.md`; contributions follow `CONTRIBUTING.md`; report
  vulnerabilities privately per `SECURITY.md`.
