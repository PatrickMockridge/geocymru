# Command-line reference

All commands run from the repository root through `uv`:

```bash
uv sync --all-groups
uv run geocymru --help
```

`geocymru --help` is the authoritative list for the installed version. The
groups below describe what the commands do and what they need.

## Acquire

| Command | What it does | Needs |
|---|---|---|
| `geocymru ingest --source all` | Fetch raw source payloads into the cache | network |
| `geocymru ingest --source minescan\|metal_mines\|wikidata\|wfd_catchments\|wfd_rivers` | Fetch one source | network |
| `geocymru nmrw` | Fetch and normalise NMRW mining heritage assets | network |
| `geocymru geology` | Fetch and normalise BGS 1:625k geology | network |
| `geocymru designations` | Fetch and normalise GCR and RIGS | network |
| `geocymru catchments` | Normalise WFD river catchments | cached input |
| `geocymru rivers` | Normalise the WFD named river network | cached input |
| `geocymru railways` | Fetch and normalise OSM railway lines | Overpass network |
| `geocymru ohm` | Fetch and normalise OpenHistoricalMap railway lines | OHM Overpass network |
| `geocymru soil-atlas` | Download and pilot the soil geochemical atlas | network |
| `geocymru corpus-fetch [--work ID]` | Fetch rights-cleared corpus works | network |
| `geocymru tenure-refresh` | Refresh public tenure-register metadata | network |

`--force` bypasses a fresh cache where the command supports it. The LiDAR
download is separate and large:

```bash
uv run geocymru lidar     # 3.6 GB into data/raw/lidar/
```

## Derive

| Command | What it does |
|---|---|
| `geocymru normalize` | Typed Parquet source tables and site tables |
| `geocymru resolve` | Deduplicate source records into sites |
| `geocymru terrain` | Sample elevation, slope, aspect, relief and TPI |
| `geocymru infer` | Access, depth, mineral-system, surface and district models |
| `geocymru precious [--workers N]` | Gold and silver screening and production model |
| `geocymru history` | Curated history graph |
| `geocymru tenure [--as-of YYYY-MM-DD]` | Tenure and stewardship tables |
| `geocymru corpus-index` | Segment and index cached corpus works |

`precious` uses `GEOCYMRU_WORKERS` or four worker threads by default.

## Build and publish

| Command | What it does |
|---|---|
| `geocymru build` | Build the DuckDB warehouse |
| `geocymru tiles` | Build PMTiles (requires Docker) |
| `geocymru publish` | Write the static contract to `web/public/data/` |
| `geocymru validate` | Publication, provenance, geometry, licence and drift checks |

## Serve

| Command | What it does |
|---|---|
| `geocymru mcp` | Run the MCP server over stdio (`--transport sse` is also available) |

## Make targets

| Target | Runs |
|---|---|
| `make data` | The full ingest-to-validate chain |
| `make check` | ruff, pyright, pytest and `geocymru validate` |
| `make ci` | lint, typecheck, test, web-check, docs and package (data-free) |
| `make web` | Vite production build |
| `make web-check` | TypeScript, Vitest and the UI gate |
| `make web-e2e` | Production build plus headless Chromium |
| `make docs` | `mdbook clean && mdbook build` into `web/public/docs/` |
| `make site` | Docs and the web build together |
| `make package` | `uv build` (sdist and wheel) |

CI runs the data-free subset. `geocymru validate` and `web-e2e` need generated
data, Docker and Chromium, so run them locally before a data or map change.
