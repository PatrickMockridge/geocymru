# GeoCymru

One interactive map and open dataset for the geology and mining history of Wales.

Source: https://github.com/PatrickMockridge/geocymru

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

- 2,778 published mine, quarry and working sites from MINESCAN (1,393), NRW
  Metal Mines (1,470) and Wikidata (1,055), deduplicated to 937 two-source and
  92 three-source sites.
- **1,944 sites with a stated commodity**, including 531 stated coal and 112
  stated slate, after adding Wikidata P1056 products and NMRW mine types.
  Including inferred and observed evidence, 2,755 sites have a commodity; 23
  published sites remain unresolved and are selectable as `No commodity`.
- **Positive-selection filters:** All/None per group. No site types checked
  means no sites; all checked means every site. Layer visibility and filter
  selection are separate planes. See `docs/state-model.md`.
- **10,607 NMRW heritage features** joined to sites: adits, shafts, levels,
  spoil, leats, inclines, engine houses and water wheels.
- **Per-site host rock** from BGS 1:625k, plus superficial cover and nearest
  fault.
- **Per-site terrain** from the Welsh 1 m LiDAR DTM: elevation, slope, aspect,
  relief, TPI, roughness and landform class.
- **Inferred underground model**: access type, depth class, mineralisation style,
  and surface-expression class, each with a rule basis and confidence.
- **18 district profiles** (Central Wales, Dolgellau, Parys Mountain,
  Halkyn–Minera, South Wales Coalfield, Slate Belt and others).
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
uv run geocymru nmrw             # 10k mining heritage features
uv run geocymru resolve
uv run geocymru lidar            # 3.6 GB Welsh 1 m DTM
uv run geocymru terrain
uv run geocymru infer
uv run geocymru tiles            # needs Docker
uv run geocymru build
uv run geocymru publish
uv run geocymru validate
make check
```

Then `cd web && npm install && npm run dev`.

`make data` runs the whole chain, including tiles and validation.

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
`nearby`, `sites_in_bbox`, `commodity_summary`, `timeline`, `geology_at`,
`sources_for_site`, and a guarded read-only `sql_query`. Resources:
`geocymru://datapackage`, `geocymru://sources`.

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
| `districts.geojson` | Approximate mining districts |
| `district_profiles.json` | Measured profile and inferred model per district |
| `sqlite/geocymru.sqlite` | Queryable SQLite export |
| `datapackage.json` | Frictionless metadata and checksums |
| `llms.txt` | Notes for AI agents |

## Layout

- `src/geocymru/ingest` — polite cached fetchers, one adapter per source
- `src/geocymru/normalize` — vocabularies, source tables, entity resolution
- `src/geocymru/warehouse` — DuckDB build
- `src/geocymru/tiles` — PMTiles
- `src/geocymru/publish` — static contract, datapackage, SQLite, llms.txt
- `src/geocymru/mcp` — MCP server
- `web/` — Vite + React + MapLibre map
- `docs/` — methodology and source notes (`mdbook build`)

## Deployment

The public site is `https://patrickmockridge.github.io/geocymru/`. Create the
empty public repository once, then run `scripts/deploy_pages.sh`. See
`docs/deploy.md`.

## Data licence

Code is AGPL-3.0-or-later. Data is published under the licence of its source as
recorded per record and in `web/public/data/licences.json`. See
`DATA_LICENSE.md` and `docs/sources.md`.
