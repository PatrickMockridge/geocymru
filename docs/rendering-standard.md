# Rendering standard

**The lambda-calculus discipline for the map.**

Status: normative (version 1.0). This document uses the key words MUST,
MUST NOT, SHOULD and MAY as defined in RFC 2119.

## 1. Scope and relationship to the other standards

This standard defines how interaction state becomes a rendered map and a URL.
It is the umbrella document for three existing specifications:

- [Map state model](state-model.md) owns `UiState`, the filter and layer
  universes, transitions and invariants I1–I10.
- [UI interaction standard](ui-interaction.md) owns the action algebra
  `State × Action -> State × Effect*`.
- This standard binds them into one render law, fixes the imperative boundary
  and lists the conformance gates.

It does not redefine either document. Where they disagree with this one about
filter state or actions, `state-model.md` and `ui-interaction.md` win; this
standard wins on the render boundary and on attributions.

Out of scope: data semantics and source methodology
([methodology.md](methodology.md)), upstream source accuracy, and the
algorithms that generate tiles.

## 2. Why this is the load-bearing rule

Every visible pixel and every URL parameter is the result of a pure, total,
deterministic function of state. Effects are values, interpreted once at the
edge. This is the same discipline as the interaction core, carried through the
renderer:

```
reduce : UiState × Action  -> UiState × Effect*
render : RenderState       -> Scene
paint  : Scene             -> IO
encode / decode            : UiState <-> URL
```

The formal notation is deliberate. It gives the implementation three
properties that are testable rather than aspirational: totality (every state
renders), purity (the same state renders the same scene) and separation
(effects never hide inside a renderer).

## 3. Terms

```
RenderState = <UiState, RenderConfig, PublishedData>
Scene       = <LayerPatch*, Chrome>
LayerPatch  = <layerId, visible, filter, paint, z>
```

- **`UiState`** — the closed record in
  `web/src/interaction/model.ts` (focus, filters, layers, colour, overlays,
  view, notice).
- **`RenderConfig`** — the parsed `web/public/data/layers.json`, generated
  from `config/layers.yaml`.
- **`PublishedData`** — the files under `web/public/data/` that the map
  fetches (site index, precious index, history graph, terrain tiles).
- **`LayerPatch`** — a declarative change to one MapLibre layer: visibility,
  filter, paint and z-order.
- **`Chrome`** — attribution, legend, notices and the AGPL source offer.
- **`Effect`** — a one-shot camera, URL or notice value, never a paint change.
- **Pure core** — `web/src/interaction/{model,reduce,url,registry,contracts,
  labels,legend,match,selectors}.ts`, `web/src/lib/filters.ts`,
  `web/src/map/layerPlan.ts`.
- **Interpreter** — the only code allowed to perform side effects:
  `web/src/interaction/effects.ts`, `web/src/interaction/runtime.tsx` and
  `web/src/map/map.ts`.

Two id spaces MUST remain distinct:

- **`ConfigLayerId`** — exactly the `id` set in `config/layers.yaml`
  (currently 12 ids). It is the user-facing toggle plane.
- **`MapLayerId`** — the closed 36-id union in
  `web/src/interaction/registry.ts`, one entry per MapLibre layer (symbols,
  halos, hit layers and labels are separate ids). `layerPlan.ts` maps one
  `ConfigLayerId` to one or more `MapLayerId`s.

## 4. The render algebra

```
render = compose(chrome, overlays, paint, layerPlan)
layerPlan : RenderConfig × DataAvailability -> LayerPlan
paint     : UiState × LayerPlan             -> LayerPatch*
overlays  : UiState × LayerPlan             -> LayerPatch*
chrome    : UiState × LegalConfig           -> Chrome
```

Each layer family is an independent total function. A scene is the declared
fold over those functions:

```
Scene.layerPatches = fold over CONFIG_LAYER_IDS of family_patches
```

Adding a layer adds a family function and a registry entry. It MUST NOT edit a
sibling family. The z-order is a declared total order, not the order in which
MapLibre happens to return features.

`render` produces no camera moves and no URL writes. Those are `Effect` values
interpreted exactly once by `effects.ts`.

## 5. Laws

### R1 — Totality

`render` MUST be defined for every `UiState` and every declared layer kind. An
unknown `kind` in `config/layers.yaml` is a validation error, never silently
dropped. `check_layers` in `src/geocymru/validate/checks.py` enforces the
closed kind set.

### R2 — Purity

The pure core MUST NOT call `fetch`, `window`, `document`, `localStorage`,
`Date`, `Math.random`, `performance.now`, MapLibre, or mutate module-level
state. Data lookups are injected at the React edge (`Lookups`,
`web/src/interaction/model.ts`). The `ui-gate.mjs` static gate enforces this.

### R3 — Determinism and order

Structurally equal inputs MUST produce structurally equal scenes. Layer
z-order and click arbitration MUST be declared total orders. The result order
of `queryRenderedFeatures` MUST NOT decide which feature wins; `arbitrate` uses
`CLICK_PRIORITY`.

### R4 — Composition

A scene MUST be a fold over independent layer families. Adding a layer MUST add
a spec and a family entry, not mutate another family's visibility, filter or
paint.

### R5 — Effects as values

Camera moves, URL writes and notices MUST be `Effect` values. Components MUST
emit `Action` values. Only `effects.ts` (and the browser port implementation in
`runtime.tsx`) may interpret them.

### R6 — Single renderer boundary

`web/src/map/map.ts` MUST be the only module that mutates MapLibre. Any
`addLayer`, `addSource`, `removeLayer`, `removeSource`, `setFilter`,
`setPaintProperty`, `setLayoutProperty` or camera call outside `map.ts` is a
conformance failure. The one-time `addSource`/`addLayer` calls in `createMap`
are allowed only there.

### R7 — Registry totality

Every `MapLayerId` MUST have a `LAYER_KIND`. Every selectable kind MUST have a
`toAction`; every informational kind MUST have a `toPopover`; every kind with a
legend entry MUST have a `LegendRef`. The registry and contract tests enforce
this.

### R8 — Config coverage

Every `ConfigLayerId` MUST appear in `CONFIG_LAYER_IDS` and have a
`CONFIG_LAYER_FAMILY`. Every family member MUST be a `MapLayerId`. The union of
all families plus `DERIVED_LAYER_IDS` MUST equal `MAP_LAYER_IDS`, with no
duplicates. `web/src/map/layerPlan.test.ts` and `ui-gate.mjs` enforce this.

### R9 — Serialisation

`decode(encode(S)) = S` for canonical `S`. Exactly one focus key is emitted;
`province=` is accepted as a legacy alias but never emitted. This is invariant
I9 in `state-model.md`.

### R10 — Idempotence

`applyPaint(S)` applied twice MUST be observationally identical to one call.
Layer visibility MUST use a total fallback:
`visibility[id] ?? defaults[id] ?? false`.

### R11 — Data contract

`render` MUST read `layers.json` and published files only. It MUST NOT read
`config/layers.yaml` at runtime. A layer whose tile file is missing is emitted
with `available: false` and skipped deterministically. `generated_at` is
publication metadata and MUST NOT be a render input.

### R12 — Click-class totality

Every rendered layer MUST be selectable (`select`), informational (`info`) or
decorative (`none`). A clickable layer without a feature spec is a conformance
failure. Decorative layers MUST NOT set a pointer cursor or open a panel.

### R13 — Licence and attribution totality

Every layer in `config/layers.yaml` MUST declare `licence` and `attribution`.
The map attribution and the sidebar MUST surface them. The data licences are
not code licences and MUST link to `data/licences.json`.

### R14 — Source offer

The deployed application MUST expose a visible "Source code
(AGPL-3.0-or-later)" link to
`https://github.com/PatrickMockridge/geocymru`. This is the AGPL section 13
offer of Corresponding Source. The link is rendered in the MapLibre attribution
control and in the sidebar footer.

## 6. Boundary table

| Layer | Modules | Allowed side effects |
|---|---|---|
| Pure core | `interaction/{model,reduce,url,registry,contracts,labels,legend,match,selectors}.ts`, `lib/filters.ts`, `map/layerPlan.ts` | none |
| Effects interpreter | `interaction/effects.ts` | camera and URL through ports |
| Runtime port | `interaction/runtime.tsx` | `pushState`, `replaceState`, `window` |
| Map interpreter | `map/map.ts` | MapLibre sources, layers, paint, filters, camera |
| Data readout | `map/terrain.ts` | `fetch` for elevation samples, DOM readout |
| Components | `components/*.tsx`, `App.tsx` | DOM; they MUST emit actions |

Events enter the system only as `Action`. No component calls `flyTo`,
`fitBounds`, `pushState` or `replaceState`.

## 7. Layer plan

```
config/layers.yaml
  -> publish.py (deterministic projection, available: false if a tile is missing)
  -> web/public/data/layers.json
  -> createMap (map.ts)
```

- `config/layers.yaml` is the source of truth for layer ids, titles, kinds,
  zoom ranges, defaults, colours, licences and attributions.
- `publish.py` MUST NOT add render-time data to `layers.json`; it adds only
  `available`.
- `web/src/map/layerPlan.ts` is the static bridge between the config ids and
  the 36 MapLibre ids. It is constants only; it performs no I/O.
- Colours are single-sourced in `web/src/lib/colours.ts`; the sidebar legend is
  generated from the registry and the active colour mode.
- The site filter is `buildSiteFilter` in `web/src/lib/filters.ts`; it MUST
  agree with the JavaScript predicate `siteMatches` (invariant I7).

## 8. Data and tile determinism

The following transforms MUST be pure functions of their array or geometry
inputs:

- `src/geocymru/terrain/hypsometric.py:hypsometric_rgba`
- `src/geocymru/terrain/hillshade.py:_hillshade`, `hillshade_rgba`
- `src/geocymru/terrain/terrain_rgb.py:encode_terrain_rgb`,
  `decode_terrain_rgb`
- the tile-grid helpers in `src/geocymru/terrain/tiling.py`
- `src/geocymru/terrain/contours.py` given the DTM and config

Effectful wrappers may read rasters and write PNG, parquet or JSON files, but
MUST NOT add wall-clock or random inputs. `publish.py` is deterministic given
the warehouse and tiles, except for `generated_at`.

Known deviation D1: `src/geocymru/tiles/build.py` uses
`klokantech/tippecanoe:latest` through Docker. The image is unpinned and the
build is therefore not reproducible at the toolchain level. Pinning by digest
is a follow-up, not part of this standard's version 1.0.

## 9. Conformance

| Law | Test or gate | Command |
|---|---|---|
| R1 totality | `check_layers` in `validate/checks.py` | `make check` |
| R2 purity | `web/scripts/ui-gate.mjs` | `make web-check` |
| R3 order, arbitration | `web/src/interaction/registry.test.ts` | `make web-check` |
| R4 composition | `web/src/interaction/reduce.test.ts` | `make web-check` |
| R5 effects | `reduce.test.ts`, `contracts.test.ts`, `ui-gate.mjs` | `make web-check` |
| R6 boundary | `ui-gate.mjs` | `make web-check` |
| R7 registry | `registry.test.ts`, `contracts.test.ts` | `make web-check` |
| R8 config coverage | `web/src/map/layerPlan.test.ts`, `ui-gate.mjs` | `make web-check` |
| R9 serialisation | `property.test.ts`, `url.test.ts` | `make web-check` |
| R10 idempotence | `reduce.test.ts`, `filterEquivalence.test.ts` | `make web-check` |
| R11 data contract | `validate/checks.py`, `publish.py` tests | `make check` |
| R12 click classes | `registry.test.ts`, `ui-gate.mjs` | `make web-check` |
| R13 attribution | `registry.test.ts`, `web/src/lib/attribution.test.ts` | `make web-check` |
| R14 source offer | `attribution.test.ts`, `cdp-smoke.mjs` | `make web-e2e` |

The end-to-end behaviour (click, camera, URL) is covered by
`web/scripts/cdp-smoke.mjs`. Rendering changes without tests are not
conforming.

## 10. Current conformance and staged target

The interaction core, the filter model, the registry and the static gates
conform to R2–R10 and R12. Two gaps remain and are declared rather than
ignored:

- **D2 — imperative layer construction.** `createMap` still calls
  `addSource`/`addLayer` imperatively inside `map.once('load')`.
  `MapController.applyPaint` is the reference projection of `UiState` onto the
  existing layers and is idempotent, but it is not yet a value-level `Scene`.
- **D1 — unpinned tippecanoe image.** See section 8.

Stage 2 (a separate change) will extract
`web/src/map/scene.ts: buildScene(state, config, data) -> Scene` and reduce
`applyPaint` to `applyScene(map, buildScene(...))`. This standard MUST NOT be
read as claiming that a pure `Scene` value already exists.

## 11. Change process

Before changing `web/src/map/**`, `web/src/interaction/**`,
`web/src/lib/filters.ts`, `config/layers.yaml`, the `layers.json` emission in
`publish.py`, `src/geocymru/tiles/**` or `src/geocymru/terrain/**`:

1. Read this standard and the two documents it binds.
2. Add or update the registry, contracts, labels, legend and conformance tests.
3. Run `make web-check`; run `make web-e2e` when click, camera or URL
   behaviour changes.
4. If a law changes, update this document and `docs/SUMMARY.md` in the same
   change.

An exception to a law MUST be recorded as a known deviation with an expiry
date or a follow-up, not left as an undocumented special case.

## 12. Non-goals

- Keyboard access to individual map canvas features.
- A CI workflow (the full pipeline needs the 3.6 GB LiDAR download and Docker).
- Relicensing data.
- Per-file SPDX headers.

## Appendix: a small scene

State: site types all on, commodities `{COAL}`, minimum sources 1, bedrock
hidden, no focus.

```
LayerPatch { layerId: 'sites-circles', visible: true,
             filter: ['all', ['>=', ['get','n_sources'], 1],
                            ['in', '|COAL|', ['get','commodities_key']]],
             paint: { 'circle-color': <type colour> }, z: 5 }
LayerPatch { layerId: 'geo-bedrock-fill', visible: false, z: 2 }
LayerPatch { layerId: 'selection-site-halo', visible: false, z: 6 }
Chrome { attribution: '…', sourceOffer: 'https://github.com/…' }
```

The exact filter expression is produced by `buildSiteFilter`; the example is
illustrative, not a second source of truth.
