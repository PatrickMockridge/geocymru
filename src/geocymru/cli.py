# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""geocymru command line."""

from __future__ import annotations

import typer
from rich.console import Console

app = typer.Typer(help="Consolidated open geology and mining data for Wales", no_args_is_help=True)
console = Console()


@app.command()
def ingest(source: str = typer.Option("all", help="source id or 'all'"), force: bool = False):
    """Fetch raw source payloads into the cache."""
    from functools import partial

    from geocymru.ingest import datamapwales, wikidata

    fetchers = {
        "minescan": partial(datamapwales.fetch_layer, "minescan"),
        "metal_mines": partial(datamapwales.fetch_layer, "metal_mines"),
        "wikidata": wikidata.fetch_wikidata,
        "wfd_catchments": partial(datamapwales.fetch_layer, "wfd_catchments"),
        "wfd_rivers": partial(datamapwales.fetch_layer, "wfd_rivers"),
    }
    targets = fetchers if source == "all" else {source: fetchers[source]}
    for name, fetch in targets.items():
        path = fetch(force=force)
        console.print(f"[green]{name}[/green] -> {path}")


@app.command()
def normalize(source: str = typer.Option("all", help="source id or 'all'"), force: bool = False):
    """Convert raw payloads to typed parquet tables."""
    from geocymru.normalize import sites

    if source == "all":
        counts = sites.normalize_all(force=force)
        for name, count in counts.items():
            console.print(f"[green]{name}[/green]: {count} records")
    else:
        path = sites.normalize_source(source, force=force)
        console.print(f"[green]{source}[/green] -> {path}")


@app.command()
def geology(force: bool = False):
    """Fetch and normalise the BGS 625k geology layers."""
    from geocymru.normalize.geology import normalize_geology

    counts = normalize_geology(force=force)
    for name, count in counts.items():
        console.print(f"[green]{name}[/green]: {count} features")


@app.command()
def soil_atlas(force: bool = False):
    """Download and pilot the open 1 km soil geochemical atlas."""
    from geocymru.normalize.soil_atlas import build_soil_atlas

    console.print(build_soil_atlas(force=force))


@app.command()
def infer():
    """Build access, depth, mineral-system, surface and district inference."""
    from geocymru.infer.build import build_inference

    console.print(build_inference())


@app.command()
def precious(
    force: bool = False,
    workers: int = typer.Option(
        0,
        "--workers",
        "-w",
        help="worker threads; 0 uses GEOCYMRU_WORKERS or the default of 4",
    ),
):
    """Build gold and silver prospectivity and modelled production."""
    from geocymru.precious.build import build_precious

    console.print(build_precious(force=force, workers=workers or None))


@app.command()
def lidar(force: bool = False):
    """Download the 3.6 GB Welsh 1 m LiDAR DTM."""
    from geocymru.terrain.lidar import download_dtm

    console.print(f"[green]lidar[/green] -> {download_dtm(force=force)}")


@app.command()
def terrain():
    """Sample elevation, slope, relief and TPI from the Welsh 1 m LiDAR DTM."""
    from geocymru.terrain.build import build_terrain

    frame = build_terrain()
    console.print(f"[green]terrain[/green]: {frame.height} sites")


@app.command()
def nmrw(force: bool = False):
    """Fetch NMRW heritage assets filtered to mining and quarrying."""
    from geocymru.ingest.nmrw import normalize_nmrw

    console.print(f"[green]nmrw[/green]: {normalize_nmrw(force=force)} records")


@app.command()
def designations(force: bool = False):
    """Fetch and normalise GCR and RIGS geosite designations."""
    from geocymru.normalize.designations import normalize_designations

    counts = normalize_designations(force=force)
    for name, count in counts.items():
        console.print(f"[green]{name}[/green]: {count} features")


@app.command()
def catchments(force: bool = False):
    """Normalise the NRW WFD river catchments used as valley reporting units."""
    from geocymru.normalize.catchments import normalize_catchments

    console.print(f"[green]catchments[/green]: {normalize_catchments(force=force)} records")


@app.command()
def rivers(force: bool = False):
    """Normalise the WFD named river waterbody network."""
    from geocymru.normalize.rivers import normalize_rivers

    console.print(f"[green]rivers[/green]: {normalize_rivers(force=force)}")


@app.command()
def railways(force: bool = False):
    """Fetch and normalise OSM current, heritage and historic railway lines."""
    from geocymru.normalize.railways import normalize_railways

    console.print(f"[green]railways[/green]: {normalize_railways(force=force)}")


@app.command()
def ohm(force: bool = False):
    """Fetch and normalise OpenHistoricalMap railway lines."""
    from geocymru.normalize.ohm_railways import normalize_ohm_railways

    console.print(f"[green]ohm railways[/green]: {normalize_ohm_railways(force=force)}")


@app.command()
def resolve():
    """Deduplicate source records into sites."""
    from geocymru.normalize.entity_resolution import resolve as run

    sites, links = run()
    console.print(f"sites: {sites.height}, source links: {links.height}")


@app.command()
def history(force: bool = False):
    """Build the curated Welsh mining history graph."""
    from geocymru.history.build import build_history

    console.print(build_history(force=force))


@app.command()
def tenure(as_of: str = typer.Option("", help="as-of date, YYYY-MM-DD")):
    """Build the mineral tenure and stewardship tables."""
    from geocymru.tenure.build import build as run

    console.print(run(as_of=as_of or None))


@app.command()
def tenure_refresh():
    """Refresh public-register metadata for tenure (network)."""
    from geocymru.tenure.refresh import refresh as run

    console.print(run())


@app.command()
def corpus_fetch(
    force: bool = False,
    work: str = typer.Option("all", help="work id, slug or 'all'"),
):
    """Fetch rights-cleared corpus works (network)."""
    from geocymru.corpus.config import load_corpus_config
    from geocymru.corpus.fetch import fetch_all

    works = load_corpus_config().works
    if work != "all":
        works = [
            item
            for item in works
            if item.work_id == work or item.work_id.split(":")[-1] == work
        ]
        if not works:
            raise typer.BadParameter(f"unknown work {work!r}")
    console.print(fetch_all(works, force=force))


@app.command()
def corpus_index():
    """Segment and index cached corpus works."""
    from geocymru.corpus.index import build as run

    console.print(run())


@app.command()
def build():
    """Build the DuckDB warehouse."""
    from geocymru.warehouse.build import build as run

    console.print(f"[green]warehouse[/green] -> {run()}")


@app.command()
def tiles():
    """Build PMTiles (requires Docker)."""
    from geocymru.tiles.build import build_tiles

    console.print(f"[green]tiles[/green] -> {build_tiles()}")


@app.command()
def publish():
    """Write the static data contract to web/public/data."""
    from geocymru.publish.publish import publish as run

    console.print(run())


@app.command()
def validate():
    """Run publication, provenance, geometry and drift checks."""
    from geocymru.validate.checks import run_all

    errors = run_all()
    if errors:
        for error in errors:
            console.print(f"[red]FAIL[/red] {error}")
        raise typer.Exit(code=1)
    console.print("[green]all checks passed[/green]")


@app.command()
def mcp(transport: str = typer.Option("stdio", help="stdio or sse")):
    """Run the MCP server over the local warehouse."""
    from geocymru.mcp.server import main

    main(transport=transport)
