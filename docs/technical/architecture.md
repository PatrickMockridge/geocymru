# Architecture and pipeline

GeoCymru is a Python data pipeline, a static web client and a local MCP server.
The pipeline produces one published artifact; the web client and the MCP server
read different projections of it.

## Data flow

```text
ingest -> normalize -> geology -> designations -> catchments -> rivers
       -> railways -> ohm -> nmrw -> resolve -> lidar -> terrain -> infer
       -> precious -> history -> tenure -> corpus-index -> build -> tiles
       -> publish -> validate
```

- `ingest` fetches raw source payloads through polite, cached adapters.
- `normalize` writes typed Parquet source tables and the site tables.
- `geology`, `designations`, `nmrw`, `catchments`, `rivers`, `railways` and
  `ohm` normalise the supporting spatial layers. `railways` writes the ODbL OSM
  collection; `ohm` writes the separate CC0 OpenHistoricalMap collection.
- `resolve` deduplicates source records into the published site register and
  writes `site_sources`.
- `lidar`, `terrain`, `infer`, `precious`, `history` and `tenure` derive the
  interpretive layers and the curated history and stewardship data.
- `corpus-index` segments and indexes the rights-cleared text corpus.
- `build` writes the DuckDB warehouse; `tiles` writes PMTiles; `publish` writes
  the static contract under `web/public/data/`; `validate` checks the result.

`make data` runs the chain. `make check` runs the code and data gates.
[Methodology](../methodology.md) explains the semantics of each stage.

## Repository layout

- `src/geocymru/ingest` — one cached adapter per source.
- `src/geocymru/normalize` — vocabularies, source tables, entity resolution.
- `src/geocymru/terrain`, `infer`, `precious`, `history`, `tenure`, `corpus`,
  `guides` — derived models and curated data.
- `src/geocymru/warehouse` — DuckDB build.
- `src/geocymru/tiles` — PMTiles.
- `src/geocymru/publish` — GeoJSON, CSV, Parquet, SQLite, data package,
  `llms.txt` and `layers.json`.
- `src/geocymru/mcp` — the MCP server.
- `config/` — layer, source, dataset, guide, history, tenure and precious
  contracts.
- `web/` — Vite, React and MapLibre client.
- `docs/` — this handbook (mdBook source); `docs-internal/` — unpublished
  working papers.

## The layer contract

`config/layers.yaml` is the single source of layer identity. `publish` writes
it to `web/public/data/layers.json`; the browser registers every id in
`web/src/map/layerPlan.ts` and `web/src/interaction/registry.ts`. Family
membership is defined once and used for visibility.

The rendering law is pure and total:

```text
State × Action            -> State × Effect*      -- ui-interaction.md
UiState × RenderConfig    -> Scene                -- rendering-standard.md
Scene × Map               -> IO
```

`web/src/map/scene.ts:buildScene` is pure. `web/src/map/map.ts:applyScene` is
the only MapLibre mutation boundary and does not move the camera. Camera and
URL changes are effects interpreted once by
`web/src/interaction/effects.ts`.

## Licence separation

The site register and its derived tables are one collection. OpenStreetMap
railway lines are ODbL and are published separately under `data/osm/` and
`web/public/data/osm/`, with their own notice. OpenHistoricalMap railway lines
are CC0 and are published separately under `data/ohm/` and
`web/public/data/ohm/`, with their own notice. Neither source enters the
`sites` table or `site_sources`; `geocymru validate` enforces the separation.

Code is AGPL-3.0-or-later. Data keeps its source licences. See
[Licensing](../licence.md) and [Sources and licences](../sources.md).
