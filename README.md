# GeoCymru

[![CI](https://github.com/PatrickMockridge/geocymru/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/PatrickMockridge/geocymru/actions/workflows/ci.yml)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/licence-AGPL--3.0--or--later-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](pyproject.toml)
[![Live map](https://img.shields.io/badge/live-map-brightgreen.svg)](https://patrickmockridge.github.io/geocymru/)
[![Documentation](https://img.shields.io/badge/docs-GeoCymru%20handbook-blue.svg)](https://patrickmockridge.github.io/geocymru/docs/)
[![Data licences](https://img.shields.io/badge/data-licences-orange.svg)](DATA_LICENSE.md)

One interactive map and open dataset for the geology and mining history of Wales.

- Map: https://patrickmockridge.github.io/geocymru/
- Handbook: https://patrickmockridge.github.io/geocymru/docs/
- Source: https://github.com/PatrickMockridge/geocymru

GeoCymru consolidates sources that are otherwise split across the British
Geological Survey, DataMapWales, Natural Resources Wales, Wikidata, Wikipedia
and OpenStreetMap into a single, source-attributed register of mine, quarry and
working sites, alongside the BGS 1:625,000 geological base map and geosite
designations.

It ships three things from one pipeline:

1. A static map (Vite + React + MapLibre) with geological layers, site filters,
   search, details and shareable URLs.
2. An open data contract (`GeoJSON`, `CSV`, `Parquet`, `SQLite`, PMTiles,
   Frictionless `datapackage.json`, `llms.txt`) for people and agents.
3. A local MCP server so an AI agent can query the same data directly.

## What is in the first release

- 2,778 published mine, quarry and working sites (2,795 resolved in total) from
  MINESCAN (1,393), NRW Metal Mines (1,470) and Wikidata (1,055), deduplicated
  to 943 two-source and 90 three-source sites.
- **1,944 sites with a stated commodity**, including 531 stated coal and 112
  stated slate, after adding Wikidata P1056 products and NMRW mine types.
  Including inferred and observed evidence, 2,755 sites have a commodity; 23
  published sites remain unresolved and are selectable as `No commodity`.
- **Positive-selection filters:** All/None per group. No site types checked
  means no sites; all checked means every site. Layer visibility and filter
  selection are separate planes. See `docs/state-model.md`.
- **Rendering standard:** every pixel and URL is a pure, total, deterministic
  function of interaction state, with effects as values. See
  `docs/rendering-standard.md`, `docs/state-model.md` and
  `docs/ui-interaction.md`.
- **Railway overlay:** 8,879 current, preserved and former OpenStreetMap
  railway ways clipped to Wales, plus 465 OpenHistoricalMap line ways, 312 of
  them with start or end dates.
  The OSM layers are a separate ODbL collection under `data/osm/`, with current,
  preserved and former toggles; the former layer retains closed industrial
  spurs, sidings, inclines and tramroads and colours them by class. The OHM
  layer is a separate CC0 collection under `data/ohm/`, coloured by era. Neither
  is merged into the site register or a complete railway history.
- **10,607 NMRW heritage records screened**, of which **1,717 are joined to
  1,024 sites** (1,767 feature rows) at the 150 m join with an ambiguity guard:
  adits, shafts, levels, spoil, leats, inclines, engine houses and water wheels.
  Records not matched to a site remain in the heritage layer but are not used as
  site evidence.
- **Per-site host rock** from BGS 1:625k, plus superficial cover and nearest
  fault.
- **Per-site terrain** from the Welsh 1 m LiDAR DTM: elevation, slope, aspect,
  relief, TPI, roughness and landform class.
- **Inferred underground model**: access type, depth class, mineralisation style,
  and surface-expression class, each with a rule basis and confidence.
- **Structural setting**: clusters of stated/observed metal sites with a fitted
  trend and mapped-fault alignment, plus quarry and stoneworking probes that
  expose the mine host. A convergence score combines the evidence. The output
  is interpretive — an alignment of recorded workings, not a mapped vein or a
  resource estimate.
- **18 district profiles** (Central Wales, Dolgellau, Parys Mountain,
  Halkyn–Minera, South Wales Coalfield, Slate Belt and others).
- **A curated history graph** with 22 themes covering copper and Conder tokens,
  Welsh gold, Rheidol lead–zinc–silver and the Aberystwyth mint, coal, slate,
  iron, Halkyn–Minera, Great Orme, Swansea smelting, stone and industrial
  minerals, Roman mining, Mines Royal, labour and community, transport and ports,
  environment and heritage, science and survey, period themes from the Neolithic
  to medieval lead and lordship, and deindustrialisation and after. Every
  published site is a graph node with district and stated-commodity context;
  documented people, organisations, events, artefacts and places are cited.
- **Guided tours**: cited long-form articles beside the map. Inline links apply a
  named, complete map state or open a record panel; the chronological guides are
  *Neolithic Wales*, *Pre-Roman Celtic Wales*, *Roman Wales*, *Post-Roman Wales*,
  *Medieval Wales*, *Early Industrial Wales*, *Victorian Wales* and
  *Twentieth-Century Wales*, followed by *Welsh Gold*, *Silver in the Rheidol
  Valley and Ceredigion*, *Welsh Copper*, *Welsh Coal*, *Welsh Slate*,
  *Anglesey*, *North East Wales*, *The Welsh Valleys*, *Mid Wales*, *South
  Wales* and *Welsh Railways*. The topbar menu groups them as Mineral,
  Geographical and Historical. Each guide separates cited fact from model
  output and labelled GeoCymru inference.
- **Gold and silver prospectivity**: 13 non-overlapping reporting units,
  synthesis targets and a Bayesian historical production model with 80%
  intervals. Recorded output is a floor; the reachable model applies a flat
  under-reporting uplift and does not apply size-class, cluster-sparsity or
  Crown-bias priors. The history theme `precious-metals-and-the-crown` links the
  law, mints, coinage and record loss.
- BGS bedrock, superficial deposits and faults; 474 GCR sites and 840 RIGS.

**Measured vs inferred.** Everything from a source is `stated` or `observed`.
The underground model is `inferred` from rules and cited references. Depth is a
class, not a measurement. Host rock is regional (1:625k), not site-scale. See
`docs/methodology.md`.

**Coverage note.** Coal coverage is much improved (531 sites) but still not a
complete colliery register: the authoritative Coal Authority vector mine-entry
data is sold, and the free service is raster-only. OSM `historic=mine` remains
the next enrichment.

Deliberately excluded: disused coal-tip locations (publisher restricts them to
personal viewing), Mindat localities (no bulk reuse), and BGS 1:50k, BritPits and
BGS Mineral Resources (premium). See `DATA_LICENSE.md`.

## Quick start

```bash
uv sync --all-groups
uv run geocymru ingest --source all
uv run geocymru normalize
uv run geocymru geology          # BGS 625k + Wales boundary
uv run geocymru designations     # GCR + RIGS
uv run geocymru railways         # OSM current/preserved/former lines (ODbL)
uv run geocymru ohm              # OHM historical railway lines (CC0)
uv run geocymru nmrw             # 10k mining heritage features
uv run geocymru resolve
uv run geocymru lidar            # 3.6 GB Welsh 1 m DTM
uv run geocymru terrain
uv run geocymru infer
uv run geocymru precious         # gold/silver prospectivity + estimates
                                 # --workers N or GEOCYMRU_WORKERS (default 4)
uv run geocymru history          # curated history graph
uv run geocymru tiles            # needs Docker
uv run geocymru build
uv run geocymru publish
uv run geocymru validate
make check
```

Then `make docs && cd web && npm install && npm run dev`. The map is at
`http://localhost:5173/` and the handbook at `http://localhost:5173/docs/`.

`make data` runs the whole chain, including tiles and validation. `make site`
builds the handbook and the web client together.

## MCP server

```bash
uv run geocymru mcp              # stdio
```

Example client configuration:

```json
{
  "mcpServers": {
    "geocymru": {
      "command": "uv",
      "args": ["run", "--directory", "/home/patrick/geology", "geocymru", "mcp"]
    }
  }
}
```

Tools: `search_sites`, `get_site`, `get_site_inference`, `commodity_evidence`,
`list_districts`, `district_profile`, `districts_near`, `inference_explain`,
`mine_clusters`, `mine_cluster`, `nearby`, `sites_in_bbox`, `commodity_summary`,
`timeline`, `precious_overview`,
`precious_units`, `precious_unit`, `precious_tracts`, `precious_tract`,
`precious_for_site`, `precious_estimates`, `precious_validation`,
`history_search`,
`history_get`, `history_relations`, `history_neighbourhood`, `site_history`,
`history_themes`, `history_theme`, `history_timeline`, `history_citations`,
`geology_at`, `sources_for_site`, and a guarded read-only `sql_query`. Resources:
`geocymru://datapackage`, `geocymru://sources`,
`geocymru://history/schema`, `geocymru://history/themes`,
`geocymru://history/citations`, `geocymru://precious/schema`,
`geocymru://precious/provinces`, `geocymru://precious/assumptions`.

## Downloads

Published under `web/public/data/`:

| File | Contents |
|---|---|
| `sites.geojson` | All published sites with full properties |
| `sites.csv` | Flat register |
| `sites.parquet` | Typed register |
| `site_sources.csv` | One row per contributing source record |
| `geology_bedrock.geojson` | BGS bedrock polygons |
| `geology_superficial.geojson` | BGS superficial polygons |
| `geology_faults.geojson` | BGS mapped faults |
| `designations.geojson` | GCR and RIGS polygons |
| `site_commodities.csv` | One row per commodity with evidence class, basis and confidence |
| `site_geology.csv` | Host rock, cover and fault distance per site |
| `site_workings.csv` | Access type, depth class and mineralisation style |
| `site_terrain.csv` | Elevation, slope, relief, TPI and landform |
| `site_surface.csv` | Surface-expression class and feature flags |
| `site_features.csv` | NMRW surface features joined to sites |
| `site_inference.csv/json` | The full inferred profile per site |
| `mine_clusters.csv/json` | Interpreted structural clusters and trend midpoints |
| `site_structure.csv` | Cluster role, axis position and convergence per site |
| `site_associations.csv` | Quarry and stoneworking probes linked to metal mines |
| `districts.geojson` | Approximate mining districts |
| `district_profiles.json` | Measured profile and inferred model per district |
| `osm/railways_current.pmtiles` | Current OSM railway lines (ODbL) |
| `osm/railways_heritage.pmtiles` | Preserved and tourist OSM lines (ODbL) |
| `osm/railways_historic.pmtiles` | Former OSM lines, including industrial branches (ODbL) |
| `ohm/railways.pmtiles` | Dated historical railway lines (CC0) |
| `history/index.json` | History themes, counts and period |
| `history/graph.json` | Full history node/edge graph |
| `history/themes/<id>.json` | Story stops, documented sites and citations |
| `history/citations.json` | History bibliography |
| `guides/index.json` | Guided tours and their start states |
| `guides/<slug>.json` | Article blocks, named map states and citations |
| `history_nodes.csv` | History nodes with evidence and citations |
| `history_edges.csv` | Documented, thematic and structural edges |
| `site_history.csv` | Site-to-history links |
| `sqlite/geocymru.sqlite` | Queryable SQLite export, including history tables; `precious_watercourses` is Parquet-only (file-size limit) |
| `datapackage.json` | Frictionless metadata and checksums |
| `llms.txt` | Notes for AI agents |

## Architecture

The map uses one typed, lambda-calculus-style discipline:

```
State × Action            ->  State × Effect*      -- docs/ui-interaction.md
UiState × RenderConfig    ->  Scene                -- docs/rendering-standard.md
Scene × Map               ->  IO
```

- `web/src/interaction/` is the pure interaction core. Components emit a closed
  `Action`; `reduce` is pure and exhaustive; `effects.ts` is the only camera,
  URL and terrain-pitch interpreter.
- `web/src/map/scene.ts` is the pure `buildScene` function. `map.ts` is the
  only MapLibre boundary and interprets the Scene with `applyScene`; paint
  never moves the camera.
- `config/layers.yaml` is the layer contract. `publish` turns it into
  `layers.json`; every layer id is registered in the browser.
- `docs/state-model.md` is the formal filter/layer model,
  `docs/ui-interaction.md` is the action algebra, and
  `docs/rendering-standard.md` is the normative standard that binds them.

## Layout

- `src/geocymru/ingest` — polite cached fetchers, one adapter per source
- `src/geocymru/normalize` — vocabularies, source tables, entity resolution
- `src/geocymru/history` — curated history graph and site linking
- `src/geocymru/warehouse` — DuckDB build
- `src/geocymru/tiles` — PMTiles
- `src/geocymru/publish` — static contract, datapackage, SQLite, llms.txt
- `src/geocymru/mcp` — MCP server
- `web/` — Vite + React + MapLibre map
- `docs/` — the published mdBook: user guide, data notes and technical reference
- `docs-internal/` — internal review and audit working papers, not published

## Deployment

The public site is `https://patrickmockridge.github.io/geocymru/` and the
handbook is at `https://patrickmockridge.github.io/geocymru/docs/`. Create the
empty public repository once, then run `scripts/deploy_pages.sh`. See
`docs/deploy.md`.

## Licence

**Code:** AGPL-3.0-or-later. Copyright (C) 2025-2026 Patrick Mockridge. See
[`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). The deployed map offers
Corresponding Source at https://github.com/PatrickMockridge/geocymru.

**Data:** not relicensed. Each source keeps its own licence, recorded per record
and in `web/public/data/licences.json`. See [`DATA_LICENSE.md`](DATA_LICENSE.md)
and [`docs/sources.md`](docs/sources.md).

## Community

- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Security policy](SECURITY.md)
- [Authors](AUTHORS.md)
- [Changelog](CHANGELOG.md)
