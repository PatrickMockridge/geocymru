# Downloads and data access

The **Data** section at the bottom of the sidebar links the published files.
This page explains what each format is for. The authoritative file list,
checksums and row counts are in the live
[data package](../../data/datapackage.json), not in this page.

## Formats

- **GeoJSON** — `sites.geojson` for maps and simple spatial tools.
- **CSV** — `sites.csv` for spreadsheets and flat joins.
- **Parquet** — `sites.parquet` for typed, columnar analysis.
- **SQLite** — `sqlite/geocymru.sqlite` for SQL without a warehouse build.
- **Data package** — `datapackage.json`, the Frictionless manifest and
  checksums for the whole contract.
- **History** — `history/graph.json`, `history_edges.csv`,
  `site_history.csv` and the per-theme files.
- **Gold and silver** — `precious/index.json`, `precious/targets.geojson` and
  `precious_estimates.csv`.
- **Agent notes** — `llms.txt`, a short guide for AI agents.

The site tables, per-site geology, terrain, inference, structure and features
are published as separate CSV files. The manifest is the place to check what
exists in a given release.

## Licences and caveats

The data is **not relicensed**. Each source keeps its own licence; the
per-record attribution is in the data and the licence inventory is in
[`licences.json`](../../data/licences.json). See
[Sources and licences](../sources.md) and [Licensing](../licence.md).

OpenStreetMap railway PMTiles are a separate ODbL collection under `osm/`,
with their own `NOTICE.txt`. OpenHistoricalMap railway PMTiles are a separate
CC0 collection under `ohm/`, with their own notice. Neither is merged into the
site register.

Inferred fields keep their `basis` and `confidence`. A downloaded inference is
still an inference: see [Reading the map honestly](reading-the-map.md).
