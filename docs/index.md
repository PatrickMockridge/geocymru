# GeoCymru documentation

GeoCymru is one interactive map and one open dataset for the geology and mining
history of Wales. It consolidates sources that are otherwise split across the
British Geological Survey, DataMapWales, Natural Resources Wales, Wikidata,
Wikipedia and OpenStreetMap into a single, source-attributed register of mine,
quarry and working sites, alongside the regional geological base map, geosite
designations, heritage features, current, preserved and historical railway
lines, and a curated history graph.

It ships three things from one pipeline:

1. a static map with geological layers, site filters, search, record panels and
   shareable URLs;
2. an open data contract in GeoJSON, CSV, Parquet, SQLite, PMTiles, a
   Frictionless data package and `llms.txt`;
3. a local MCP server so an AI agent can query the same data.

**This is a source-attributed register, not a complete inventory.** Coverage
varies by source and period. The book says where it is strong, where it is thin
and how to read a modelled value.

## Three ways in

| I want to… | Start here |
|---|---|
| Use the map | [Navigate the map](user/navigate.md) |
| Understand a value or a caveat | [Reading the map honestly](user/reading-the-map.md) |
| Download or query the data | [Downloads and data access](user/downloads.md), [MCP for agents](user/mcp.md) |
| Understand how the data is made | [Methodology](methodology.md), [Sources and licences](sources.md) |
| Work on the code | [Architecture and pipeline](technical/architecture.md), [Command-line reference](technical/cli.md) |

The live map is at
<https://patrickmockridge.github.io/geocymru/>. The source is at
<https://github.com/PatrickMockridge/geocymru>.

## How the book is organised

- **Using GeoCymru** is task-oriented. It covers the controls, filters, search,
  record panels, overlays, guided tours, URLs, downloads and agent access.
- **Data and method** explains what each source contributes, how sites are
  resolved, and how the interpretive models are constrained.
- **Technical reference** is for contributors: the pipeline, the command line,
  the rendering and interaction standards, validation gates and deployment.
- **Licence** separates the AGPL code from the source-licensed data.

The book is built from the repository's `docs/` directory with mdBook. Internal
review and audit working papers live in `docs-internal/` and are not published.
