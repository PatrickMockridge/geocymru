# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Publish the static data contract consumed by the map, downloads and agents."""

from __future__ import annotations

import collections
import hashlib
import shutil
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import orjson
import polars as pl
import yaml
from shapely import contains_xy, wkt
from shapely.geometry import mapping

from geocymru.history.models import THEME_SUBJECTS
from geocymru.history.quality import CITATION_ORDER_SQL, SCOPE_ORDER, citation_sort_key
from geocymru.normalize.vocabulary import commodity_key
from geocymru.settings import (
    CONFIG_DIR,
    DATA_DIR,
    NORMALIZED_DIR,
    WAREHOUSE_DIR,
    WEB_DATA_DIR,
    ensure_dirs,
)

SITE_FIELDS = [
    "site_id",
    "canonical_name",
    "name_norm",
    "aliases",
    "site_type",
    "status",
    "commodities",
    "lat",
    "lon",
    "easting",
    "northing",
    "first_year",
    "last_year",
    "region",
    "county",
    "geology_raw",
    "geology_code",
    "confidence",
    "n_sources",
    "licence_lane",
    "in_wales",
    "is_published",
]


def _rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    columns = [item[0] for item in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _feature(
    row: dict, commodities: dict[str, list[str]], source_ids: list[str]
) -> dict:
    geometry = None
    if row.get("geom_wkt"):
        geometry = mapping(wkt.loads(row["geom_wkt"]))
    elif row.get("lon") is not None and row.get("lat") is not None:
        geometry = {"type": "Point", "coordinates": [row["lon"], row["lat"]]}
    properties = {key: row.get(key) for key in SITE_FIELDS if key != "geom_wkt"}
    properties["commodities_all"] = ",".join(commodities["all"])
    properties["commodities_stated"] = ",".join(commodities["stated"])
    properties["commodities_observed"] = ",".join(commodities["observed"])
    properties["commodities_inferred"] = ",".join(commodities["inferred"])
    properties["commodities_key"] = commodity_key(commodities["all"])
    properties["district_id"] = row.get("district_id") or ""
    properties["source_ids"] = "|" + "|".join(sorted(source_ids)) + "|" if source_ids else "||"
    properties["p_start"] = row.get("first_year") or 0
    properties["p_end"] = row.get("last_year") or 9999
    return {"type": "Feature", "id": row["site_id"], "geometry": geometry, "properties": properties}


def _search_index_row(
    row: dict, commodities: dict[str, list[str]], source_ids: list[str]
) -> dict:
    return {
        "i": row["site_id"],
        "n": row["canonical_name"],
        "a": row.get("aliases") or [],
        "t": row["site_type"],
        "c": commodities["all"],
        "cs": commodities["stated"],
        "co": commodities["observed"],
        "ci": commodities["inferred"],
        "r": row["region"],
        "y": row["first_year"],
        "lat": row["lat"],
        "lon": row["lon"],
        "s": row["n_sources"],
        "st": row["status"],
        "county": row.get("county") or "",
        "geology": row.get("geology_raw") or "",
        "geology_code": row.get("geology_code") or "",
        "last_year": row.get("last_year"),
        "confidence": row.get("confidence"),
        "district_id": row.get("district_id") or "",
        "source_ids": sorted(source_ids),
    }


def _write_json(path: Path, payload: object) -> None:
    path.write_bytes(orjson.dumps(payload, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS))


def _load_sources() -> dict:
    with (CONFIG_DIR / "sources.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)["sources"]


PUBLISHED_LANES = {"open", "open_sharealike", "derived_display", "per_item"}
NON_PACKAGE_LICENCES = {"per-file", "per-item", "mixed"}
PUBLIC_DOMAIN = {
    "name": "public-domain",
    "path": "https://creativecommons.org/publicdomain/mark/1.0/",
}


def published_licenses(sources: dict) -> list[dict]:
    """Source licences listed in the package metadata.

    Listing a source licence is attribution, not a relicense: ODbL data stays
    in ``osm/`` and Wikipedia-derived text stays in ``descriptions/``. Per-file
    Commons licences are recorded on each image; per-item rights are recorded
    on each item. Published per-item sources can contribute public-domain
    items, so the package names that licence once.
    """
    seen: dict[str, str] = {}
    has_per_item = False
    for meta in sources.values():
        if meta.get("lane") not in PUBLISHED_LANES:
            continue
        if not meta.get("publication_allowed", False):
            continue
        if meta.get("lane") == "per_item":
            has_per_item = True
        name = meta.get("licence")
        url = meta.get("licence_url")
        if not name or name in NON_PACKAGE_LICENCES or not url:
            continue
        seen[name] = url
    if has_per_item:
        seen.setdefault(PUBLIC_DOMAIN["name"], PUBLIC_DOMAIN["path"])
    return [{"name": name, "path": url} for name, url in sorted(seen.items())]


def _write_sqlite(dest: Path, sites: list[dict], links: list[dict]) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    con = sqlite3.connect(dest)
    con.execute(
        """CREATE TABLE sites (
            site_id TEXT PRIMARY KEY, canonical_name TEXT, name_norm TEXT,
            site_type TEXT, status TEXT, commodities TEXT, lat REAL, lon REAL,
            easting REAL, northing REAL, first_year INTEGER, last_year INTEGER,
            region TEXT, county TEXT, geology_raw TEXT, geology_code TEXT,
            confidence REAL, n_sources INTEGER, licence_lane TEXT)"""
    )
    con.execute(
        """CREATE TABLE site_sources (
            site_id TEXT, source_id TEXT, source_record_id TEXT,
            match_method TEXT, match_score REAL, is_primary INTEGER,
            licence_lane TEXT)"""
    )
    for row in sites:
        con.execute(
            "INSERT INTO sites VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["site_id"],
                row["canonical_name"],
                row["name_norm"],
                row["site_type"],
                row["status"],
                ",".join(row.get("commodities") or []),
                row["lat"],
                row["lon"],
                row["easting"],
                row["northing"],
                row["first_year"],
                row["last_year"],
                row["region"],
                row["county"],
                row["geology_raw"],
                row["geology_code"],
                row["confidence"],
                row["n_sources"],
                row["licence_lane"],
            ),
        )
    for row in links:
        con.execute(
            "INSERT INTO site_sources VALUES (?,?,?,?,?,?,?)",
            (
                row["site_id"],
                row["source_id"],
                row["source_record_id"],
                row["match_method"],
                row["match_score"],
                int(row["is_primary"]),
                row["licence_lane"],
            ),
        )
    con.commit()
    con.close()


MAX_SINGLE_FILE_BYTES = 95 * 1024 * 1024


def _export_table(name: str, files: list[str]) -> None:
    path = NORMALIZED_DIR / f"{name}.parquet"
    if not path.exists():
        return
    frame = pl.read_parquet(path)
    csv_frame = frame
    for column, dtype in frame.schema.items():
        if dtype == pl.List(pl.String):
            csv_frame = csv_frame.with_columns(pl.col(column).list.join(";"))
    csv_path = WEB_DATA_DIR / f"{name}.csv"
    csv_frame.write_csv(csv_path)
    if csv_path.stat().st_size <= MAX_SINGLE_FILE_BYTES:
        files.append(f"{name}.csv")
    else:
        # GitHub rejects files over 100 MB. The Parquet copy is the full table.
        csv_path.unlink()
    shutil.copy2(path, WEB_DATA_DIR / f"{name}.parquet")
    files.append(f"{name}.parquet")


def _table_exists(con: duckdb.DuckDBPyConnection, name: str) -> bool:
    row = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [name]
    ).fetchone()
    return bool(row and row[0])


def _history_payloads(con: duckdb.DuckDBPyConnection) -> dict:
    if not _table_exists(con, "history_nodes"):
        return {}
    nodes = _rows(con, "SELECT * FROM history_nodes ORDER BY node_id")
    edges = _rows(con, "SELECT * FROM history_edges ORDER BY edge_id")
    stops = _rows(con, "SELECT * FROM history_stops ORDER BY theme_id, stop_index")
    citations = _rows(con, f"SELECT * FROM history_citations ORDER BY {CITATION_ORDER_SQL}")
    site_history = _rows(con, "SELECT * FROM site_history ORDER BY site_id, theme_id, entity_id")
    return {
        "nodes": nodes,
        "edges": edges,
        "stops": stops,
        "citations": citations,
        "site_history": site_history,
    }


def _history_index(payload: dict) -> dict:
    subject_order = {subject: index for index, subject in enumerate(THEME_SUBJECTS)}
    themes = sorted(
        [node for node in payload["nodes"] if node["kind"] == "theme"],
        key=lambda node: (
            subject_order.get(node["theme_subject"], len(THEME_SUBJECTS)),
            node["label"],
        ),
    )
    documented: dict[str, int] = {}
    thematic: dict[str, int] = {}
    context: dict[str, int] = {}
    for row in payload["site_history"]:
        if row["theme_id"]:
            target = documented if row["link_basis"] == "documented" else thematic
            target.setdefault(row["theme_id"], 0)
            target[row["theme_id"]] += 1
    coverage_path = NORMALIZED_DIR / "history_coverage.json"
    if coverage_path.exists():
        coverage = orjson.loads(coverage_path.read_bytes())
        for row in coverage.get("themes", []):
            context[row["theme_id"]] = row.get("n_sites_context", 0)
    citations_by_id = {row["citation_id"]: row for row in payload["citations"]}

    def citation_tiers(node: dict) -> dict:
        known = [
            citations_by_id[citation_id]
            for citation_id in node["citation_ids"]
            if citation_id in citations_by_id
        ]
        return {
            "tier1": sum(1 for citation in known if citation["tier"] == 1),
            "tier2": sum(1 for citation in known if citation["tier"] == 2),
            "tier3": sum(1 for citation in known if citation["tier"] == 3),
            "has_broad_tier1": any(
                citation["tier"] == 1 and citation["scope"] in ("national", "regional")
                for citation in known
            ),
        }

    theme_tiers = {node["node_id"]: citation_tiers(node) for node in themes}
    return {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "counts": {
            "themes": len(themes),
            "nodes": len(payload["nodes"]),
            "edges": len(payload["edges"]),
            "stops": len(payload["stops"]),
            "citations": len(payload["citations"]),
            "citations_by_tier": {
                str(tier): count
                for tier, count in Counter(row["tier"] for row in payload["citations"]).items()
            },
            "citations_by_scope": dict(Counter(row["scope"] for row in payload["citations"])),
            "themes_with_tier1": sum(
                1 for value in theme_tiers.values() if value["has_broad_tier1"]
            ),
            "documented_site_links": sum(
                1 for row in payload["site_history"] if row["link_basis"] == "documented"
            ),
            "thematic_site_links": sum(
                1 for row in payload["site_history"] if row["link_basis"] == "thematic"
            ),
        },
        "themes": [
            {
                "id": node["node_id"],
                "title": node["label"],
                "subtitle": node["subtitle"],
                "summary": node["description"],
                "subject": node["theme_subject"],
                "lenses": node["theme_lenses"],
                "region": node["region"],
                "period": {
                    "start_year": node["date_start"],
                    "end_year": node["date_end"],
                    "precision": node["date_precision"],
                    "display": node["date_display"],
                },
                "citation_ids": node["citation_ids"],
                "citation_tiers": theme_tiers[node["node_id"]],
                "image_url": node["image_url"],
                "image_page_url": node["image_page_url"],
                "image_title": node["image_title"],
                "image_licence": node["image_licence"],
                "image_licence_url": node["image_licence_url"],
                "image_attribution": node["image_attribution"],
                "stops": sum(1 for stop in payload["stops"] if stop["theme_id"] == node["node_id"]),
                "documented_sites": documented.get(node["node_id"], 0),
                "thematic_sites": thematic.get(node["node_id"], 0),
                "context_sites": context.get(node["node_id"], 0),
                "focus_districts": [
                    edge["subject_id"].split(":", 1)[1]
                    for edge in payload["edges"]
                    if edge["predicate"] == "in_theme"
                    and edge["object_id"] == node["node_id"]
                    and edge["subject_id"].startswith("district:")
                ],
            }
            for node in themes
        ],
    }


def _compact_node(node: dict) -> dict:
    payload: dict = {
        "id": node["node_id"],
        "kind": node["kind"],
        "label": node["label"],
    }
    if node.get("subtitle"):
        payload["subtitle"] = node["subtitle"]
    if node["kind"] == "site":
        payload.update(
            {
                "lat": node["lat"],
                "lon": node["lon"],
                "district_id": node["district_id"],
                "site_type": node["site_type"],
                "commodities": node["commodities"],
                "evidence_class": node["evidence_class"],
            }
        )
        return payload
    if node["description"]:
        payload["description"] = node["description"]
    if node["aliases"]:
        payload["aliases"] = node["aliases"]
    for key in ("lat", "lon", "date_start", "date_end"):
        if node[key] is not None:
            payload[key] = node[key]
    if node["date_display"]:
        payload["date_display"] = node["date_display"]
    for key in ("district_id", "site_type", "region"):
        if node[key]:
            payload[key] = node[key]
    if node["kind"] == "theme":
        payload["subject"] = node["theme_subject"]
        payload["lenses"] = node["theme_lenses"]
    if node["commodities"]:
        payload["commodities"] = node["commodities"]
    for key in (
        "wikidata_qid",
        "wikipedia_url",
        "image_url",
        "image_page_url",
        "image_title",
        "image_licence",
        "image_licence_url",
        "image_attribution",
    ):
        if node[key]:
            payload[key] = node[key]
    payload["evidence_class"] = node["evidence_class"]
    payload["confidence"] = node["confidence"]
    if node["citation_ids"]:
        payload["citation_ids"] = node["citation_ids"]
    return payload


def _compact_edge(edge: dict) -> dict:
    payload: dict = {
        "id": edge["edge_id"],
        "subject": edge["subject_id"],
        "predicate": edge["predicate"],
        "object": edge["object_id"],
    }
    for key in ("label", "basis", "commodity", "date_display"):
        if edge[key]:
            payload[key] = edge[key]
    for key in ("confidence", "date_start", "date_end"):
        if edge[key] is not None:
            payload[key] = edge[key]
    payload["evidence_class"] = edge["evidence_class"]
    payload["link_basis"] = edge["link_basis"]
    if edge["citation_ids"]:
        payload["citation_ids"] = edge["citation_ids"]
    return payload


def _theme_payload(node: dict, payload: dict) -> dict:
    theme_id = node["node_id"]
    stops = [stop for stop in payload["stops"] if stop["theme_id"] == theme_id]
    documented = [
        row
        for row in payload["site_history"]
        if row["theme_id"] == theme_id and row["link_basis"] == "documented"
    ]
    thematic = [
        row
        for row in payload["site_history"]
        if row["theme_id"] == theme_id and row["link_basis"] == "thematic"
    ]
    site_nodes = {row["node_id"]: row for row in payload["nodes"] if row["kind"] == "site"}

    def site_rows(rows: list[dict]) -> list[dict]:
        result = []
        for row in rows:
            site = site_nodes.get(row["site_id"], {})
            result.append(
                {
                    "site_id": row["site_id"],
                    "name": site.get("label", row["site_id"]),
                    "lat": site.get("lat"),
                    "lon": site.get("lon"),
                    "site_type": site.get("site_type"),
                    "confidence": row["confidence"],
                    "basis": row["basis"],
                    "citation_ids": row["citation_ids"],
                }
            )
        return result

    citation_ids = set(node["citation_ids"])
    for stop in stops:
        citation_ids.update(stop["citation_ids"])
    return {
        "theme": _compact_node(node),
        "stops": stops,
        "documented_sites": site_rows(documented),
        "thematic_sites": site_rows(thematic),
        "context_sites": [],
        "citations": sorted(
            [
                citation
                for citation in payload["citations"]
                if citation["citation_id"] in citation_ids
            ],
            key=lambda citation: (
                citation["tier"],
                SCOPE_ORDER.get(citation["scope"], 3),
                citation["year"] if citation["year"] is not None else 9999,
                citation["citation_id"],
            ),
        ),
    }


def _write_history_sqlite(dest: Path, con: duckdb.DuckDBPyConnection) -> None:
    tables = [
        "history_nodes",
        "history_edges",
        "history_citations",
        "history_stops",
        "site_history",
    ]
    connection = sqlite3.connect(dest)
    try:
        for table in tables:
            if not _table_exists(con, table):
                continue
            rows = _rows(con, f"SELECT * FROM {table}")
            if not rows:
                continue
            columns = list(rows[0].keys())
            connection.execute(f"DROP TABLE IF EXISTS {table}")
            connection.execute(
                f"CREATE TABLE {table} (" + ", ".join(f'"{col}" TEXT' for col in columns) + ")"
            )
            placeholders = ",".join("?" for _ in columns)
            for row in rows:
                values = [
                    ";".join(str(item) for item in value)
                    if isinstance(value, list)
                    else int(value)
                    if isinstance(value, bool)
                    else value
                    for value in (row[column] for column in columns)
                ]
                connection.execute(f"INSERT INTO {table} VALUES ({placeholders})", values)
        for statement in (
            "CREATE INDEX IF NOT EXISTS history_edges_subject_idx ON history_edges(subject_id)",
            "CREATE INDEX IF NOT EXISTS history_edges_object_idx ON history_edges(object_id)",
            "CREATE INDEX IF NOT EXISTS site_history_site_idx ON site_history(site_id)",
            "CREATE INDEX IF NOT EXISTS history_stops_theme_idx ON history_stops(theme_id)",
        ):
            try:
                connection.execute(statement)
            except sqlite3.OperationalError:
                continue
        connection.commit()
    finally:
        connection.close()


def _publish_history(con: duckdb.DuckDBPyConnection, files: list[str]) -> dict[str, int]:
    payload = _history_payloads(con)
    if not payload:
        return {}
    root = WEB_DATA_DIR / "history"
    root.mkdir(parents=True, exist_ok=True)
    index = _history_index(payload)
    _write_json(root / "index.json", index)
    files.append("history/index.json")
    _write_json(
        root / "graph.json",
        {
            "generated_at": index["generated_at"],
            "nodes": [_compact_node(node) for node in payload["nodes"]],
            "edges": [_compact_edge(edge) for edge in payload["edges"]],
        },
    )
    files.append("history/graph.json")
    _write_json(
        root / "citations.json",
        [
            {
                "citation_id": row["citation_id"],
                "tier": row["tier"],
                "scope": row["scope"],
                "title": row["title"],
                "authors": row["authors"],
                "year": row["year"],
                "publisher": row["publisher"],
                "url": row["url"],
                "doi": row["doi"],
                "isbn": row["isbn"],
                "licence": row["licence"],
                "licence_url": row["licence_url"],
                "source_id": row["source_id"],
                "accessed": row["accessed"],
                "quote": row["quote"],
                "note": row["note"],
                "work_id": row.get("work_id", ""),
                "locator": row.get("locator", ""),
                "passage_id": row.get("passage_id", ""),
            }
            for row in payload["citations"]
        ],
    )
    files.append("history/citations.json")
    themes_dir = root / "themes"
    themes_dir.mkdir(parents=True, exist_ok=True)
    for node in (item for item in payload["nodes"] if item["kind"] == "theme"):
        slug = node["node_id"].split(":")[-1]
        _write_json(themes_dir / f"{slug}.json", _theme_payload(node, payload))
        files.append(f"history/themes/{slug}.json")
    coverage = NORMALIZED_DIR / "history_coverage.json"
    if coverage.exists():
        shutil.copy2(coverage, root / "coverage.json")
        files.append("history/coverage.json")
    _write_history_sqlite(WEB_DATA_DIR / "sqlite" / "geocymru.sqlite", con)
    return {
        "themes": index["counts"]["themes"],
        "nodes": index["counts"]["nodes"],
        "edges": index["counts"]["edges"],
        "documented_site_links": index["counts"]["documented_site_links"],
        "thematic_site_links": index["counts"]["thematic_site_links"],
    }


PRECIOUS_TABLES = [
    "precious_reporting_units",
    "precious_regions",
    "precious_site_units",
    "precious_estimates",
    "precious_site_anchors",
    "precious_production",
    "precious_validation",
    "precious_grid",
    "precious_tracts",
    "precious_watercourses",
    "precious_watercourse_validation",
    "precious_gold_targets",
    "precious_silver_targets",
    "precious_analogues",
]

# precious_watercourses is about 99 MB and pushes the single-file SQLite export
# over GitHub's 100 MB file limit. The full table is still published as
# precious_watercourses.parquet; only the SQLite convenience copy omits it.
SQLITE_PRECIOUS_TABLES = [
    name for name in PRECIOUS_TABLES if name != "precious_watercourses"
]


def _precious_payloads(con: duckdb.DuckDBPyConnection) -> dict:
    if not _table_exists(con, "precious_reporting_units"):
        return {}
    return {name: _rows(con, f"SELECT * FROM {name}") for name in PRECIOUS_TABLES}


def _wkt_feature(row: dict, properties: dict) -> dict:
    return {
        "type": "Feature",
        "geometry": mapping(wkt.loads(row["geom_wkt"])),
        "properties": properties,
    }


def _unit_slug(unit_id: str) -> str:
    return unit_id.split(":", 1)[-1]


def _write_sqlite_tables(
    dest: Path,
    con: duckdb.DuckDBPyConnection,
    tables: list[str],
    indexes: tuple[str, ...],
) -> None:
    connection = sqlite3.connect(dest)
    try:
        for table in tables:
            if not _table_exists(con, table):
                continue
            rows = _rows(con, f"SELECT * FROM {table}")
            if not rows:
                continue
            columns = list(rows[0].keys())
            connection.execute(f"DROP TABLE IF EXISTS {table}")
            connection.execute(
                f"CREATE TABLE {table} (" + ", ".join(f'"{col}" TEXT' for col in columns) + ")"
            )
            placeholders = ",".join("?" for _ in columns)
            for row in rows:
                values = [
                    ";".join(str(item) for item in value)
                    if isinstance(value, list)
                    else int(value)
                    if isinstance(value, bool)
                    else value
                    for value in (row[column] for column in columns)
                ]
                connection.execute(f"INSERT INTO {table} VALUES ({placeholders})", values)
        for statement in indexes:
            try:
                connection.execute(statement)
            except sqlite3.OperationalError:
                continue
        connection.commit()
    finally:
        connection.close()


def _publish_precious(con: duckdb.DuckDBPyConnection, files: list[str]) -> dict[str, int]:
    payload = _precious_payloads(con)
    if not payload:
        return {}
    root = WEB_DATA_DIR / "precious"
    root.mkdir(parents=True, exist_ok=True)
    units = payload["precious_reporting_units"]
    regions = payload["precious_regions"]
    site_units = payload["precious_site_units"]
    estimates = payload["precious_estimates"]
    anchors = payload["precious_site_anchors"]
    production = payload["precious_production"]
    validation = payload["precious_validation"]
    tracts = payload["precious_tracts"]
    watercourses = payload["precious_watercourses"]
    watercourse_validation = payload["precious_watercourse_validation"]

    site_rows = _rows(con, "SELECT site_id, canonical_name, lon, lat FROM sites WHERE is_published")
    region_by_id = {row["region_id"]: row for row in regions}
    unit_by_id = {row["unit_id"]: row for row in units}
    unit_estimate = {row["unit_id"]: row for row in estimates if row["scope"] == "unit"}
    anchor_by_site = {row["site_id"]: row for row in anchors}
    unit_by_site = {row["site_id"]: row["unit_id"] for row in site_units}

    unit_props = [
        {
            "id": row["unit_id"],
            "name": row["name"],
            "parent_region": row["parent_region"],
            "region_name": region_by_id.get(row["parent_region"], {}).get("name", ""),
            "commodity": row["commodity"],
            "deposit_model": row["deposit_model"],
            "boundary_source": row["boundary_source"],
            "boundary_basis": row["boundary_basis"],
            "area_km2": row["area_km2"],
            "recorded_oz": unit_estimate.get(row["unit_id"], {}).get("recorded_oz"),
            "p10_oz": unit_estimate.get(row["unit_id"], {}).get("p10_oz"),
            "p50_oz": unit_estimate.get(row["unit_id"], {}).get("p50_oz"),
            "p90_oz": unit_estimate.get(row["unit_id"], {}).get("p90_oz"),
            "prior_only": unit_estimate.get(row["unit_id"], {}).get("prior_only"),
        }
        for row in units
    ]
    _write_json(
        root / "units.geojson",
        {
            "type": "FeatureCollection",
            "features": [
                _wkt_feature(row, props) for row, props in zip(units, unit_props, strict=False)
            ],
        },
    )
    files.append("precious/units.geojson")

    _write_json(
        root / "tracts.geojson",
        {
            "type": "FeatureCollection",
            "features": [
                _wkt_feature(
                    row,
                    {
                        "id": row["tract_id"],
                        "layer": row["layer"],
                        "model_id": row["model_id"],
                        "label": row["label"],
                        "area_km2": row["area_km2"],
                        "threshold": row["threshold"],
                        "capture": row["capture"],
                        "area_share": row["area_share"],
                        "lift": row["lift"],
                        "control_capture": row["control_capture"],
                        "discrimination": row["discrimination"],
                        "calibration_status": row["calibration_status"],
                        "depth_class": row["depth_class"],
                    },
                )
                for row in tracts
            ],
        },
    )
    files.append("precious/tracts.geojson")

    site_features = []
    for site in site_rows:
        site_id = site["site_id"]
        unit_id = unit_by_site.get(site_id, "unit:unassigned")
        unit = unit_by_id.get(unit_id, {})
        estimate = unit_estimate.get(unit_id, {})
        anchor = anchor_by_site.get(site_id, {})
        if site.get("lon") is None or site.get("lat") is None:
            continue
        site_features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [site["lon"], site["lat"]]},
                "properties": {
                    "site_id": site_id,
                    "name": site["canonical_name"],
                    "unit_id": unit_id,
                    "unit_name": unit.get("name", ""),
                    "parent_region": unit.get("parent_region", ""),
                    "commodity": estimate.get("commodity") or anchor.get("commodity") or "",
                    "tier": estimate.get("tier", ""),
                    "recorded_oz": anchor.get("recorded_oz", 0.0),
                    "unit_p10_oz": estimate.get("p10_oz"),
                    "unit_p50_oz": estimate.get("p50_oz"),
                    "unit_p90_oz": estimate.get("p90_oz"),
                    "prior_only": estimate.get("prior_only"),
                },
            }
        )
    _write_json(
        root / "sites.geojson",
        {"type": "FeatureCollection", "features": site_features},
    )
    files.append("precious/sites.geojson")

    _write_json(
        root / "index.json",
        {
            "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
            "method": "geology-only screening tracts; reconciled unit production records",
            "regions": regions,
            "units": unit_props,
            "counts": {
                "regions": len(regions),
                "units": len(units),
                "tracts": len(tracts),
                "grid_cells": len(payload["precious_grid"]),
                "site_links": len(site_units),
                "anchors": len(anchors),
                "estimates": len(estimates),
            },
            "caveats": [
                "Screening tracts are favourability judgements, not resources.",
                "Capture is descriptive; area-capped tracts are marked uncalibrated.",
                "Production is modelled historical output, not remaining resources.",
                "Parent records are not summed with child units.",
                "Au and Ag are separate ledgers.",
            ],
        },
    )
    files.append("precious/index.json")

    citations_path = CONFIG_DIR / "history" / "citations.yaml"
    citation_rows = []
    if citations_path.exists():
        with citations_path.open(encoding="utf-8") as handle:
            citation_rows = yaml.safe_load(handle).get("citations", [])
    used = {
        citation
        for row in [*units, *tracts, *estimates, *production, *watercourses]
        for citation in str(row.get("citation_ids") or "").split(";")
        if citation
    }
    _write_json(
        root / "citations.json",
        [row for row in citation_rows if row.get("id") in used],
    )
    files.append("precious/citations.json")

    assumptions_path = CONFIG_DIR / "precious" / "assumptions.yaml"
    screening_path = CONFIG_DIR / "precious" / "screening.yaml"
    assumptions = {}
    for path in (assumptions_path, screening_path):
        if path.exists():
            with path.open(encoding="utf-8") as handle:
                assumptions[path.stem] = yaml.safe_load(handle)
    assumptions["method"] = {
        "screening": "geology-only membership model; record-derived brownfield layer separate",
        "production": (
            "Bayesian Monte Carlo at parent-record and unit level; flat lognormal "
            "under-reporting uplift on recorded totals"
        ),
        "recorded_floor": "recorded output is a floor; unallocated residual is explicit",
        "intervals": "80% percentile interval P10-P90 (quantiles 0.10/0.50/0.90)",
        "priors": "size-class, cluster-sparsity and Crown-bias priors are not applied",
    }
    _write_json(root / "assumptions.json", assumptions)
    files.append("precious/assumptions.json")

    _write_json(root / "validation.json", validation)
    files.append("precious/validation.json")
    coverage_path = NORMALIZED_DIR / "precious_coverage.json"
    if coverage_path.exists():
        shutil.copy2(coverage_path, root / "coverage.json")
        files.append("precious/coverage.json")

    class_counts = {"high": 0, "moderate": 0, "low": 0}
    reach_records = []
    for row in watercourses:
        try:
            min_lon, min_lat, max_lon, max_lat = wkt.loads(row["geom_wkt"]).bounds
        except Exception:
            continue
        river_class = row["class"]
        class_counts[river_class] = class_counts.get(river_class, 0) + 1
        reach_records.append(
            {
                "reach_id": row["reach_id"],
                "wbid": row["wbid"],
                "wb_name": row["wb_name"],
                "class": river_class,
                "length_km": row["length_km"],
                "upstream_area_km2": row.get("upstream_area_km2"),
                "mean_elevation_m": row.get("mean_elevation_m"),
                "gradient_m_per_km": row.get("gradient_m_per_km"),
                "concavity": row.get("concavity"),
                "host_fraction": row.get("host_fraction"),
                "alluvium_fraction": row.get("alluvium_fraction"),
                "fault_density": row.get("fault_density"),
                "confluence": row.get("confluence"),
                "au_catchment_density": row.get("au_catchment_density"),
                "au_source_distance_m": row.get("au_source_distance_m"),
                "workings_within_1km": row.get("workings_within_1km"),
                "geology_score": row["geology_score"],
                "evidence_score": row["evidence_score"],
                "confidence": row["confidence"],
                "rank_geology": row.get("rank_geology"),
                "rank_evidence": row.get("rank_evidence"),
                "op_catch": row.get("op_catch") or "",
                "calibration_status": row.get("calibration_status") or "",
                "basis": row.get("basis") or "",
                "citation_ids": row.get("citation_ids") or "",
                "bounds": [min_lon, min_lat, max_lon, max_lat],
            }
        )
    calibration = sorted({row.get("calibration_status") or "" for row in watercourses})
    localities = [
        {
            "locality_id": row["locality_id"],
            "name": row["name"],
            "wb_name": row.get("wb_name") or "",
            "snap_distance_km": row.get("snap_distance_km"),
            "class": row.get("class") or "",
            "citation_ids": row.get("citation_ids") or "",
        }
        for row in watercourse_validation
    ]
    _write_json(
        root / "alluvial.json",
        {
            "method": (
                "Named WFD waterbody reaches. Geology/terrain score: host-rock fraction, "
                "alluvium within 250 m, 250 m DTM gradient and concavity, fault density, "
                "catchment area and confluence. Evidence score: Au occurrence density in "
                "the catchment, distance to the nearest Au occurrence and NMRW workings "
                "within 1 km."
            ),
            "calibration_status": calibration[0] if len(calibration) == 1 else "mixed",
            "counts": {
                "reaches": len(reach_records),
                "high": class_counts.get("high", 0),
                "moderate": class_counts.get("moderate", 0),
                "low": class_counts.get("low", 0),
                "documented_localities": len(localities),
            },
            "localities": localities,
            "caveats": [
                "A screening estimate, not a resource estimate.",
                "Direct alluvial gold deposit information is not available as a public "
                "layer; the score is inferred from open geology, terrain, catchment and "
                "recorded occurrences.",
                "Uncalibrated: fewer than five documented alluvial localities, so no "
                "capture or lift claim is made.",
                "Absence of a high class is not evidence of absence.",
                "Not a guide to panning: access needs the landowner's permission and "
                "protected sites and river rules apply.",
                "Never added to a cell or unit score; Au and Ag remain separate.",
            ],
            "reaches": reach_records,
        },
    )
    files.append("precious/alluvial.json")

    target_features: list[dict] = []
    for synthesis_name, filename in (
        ("gold", "precious_gold_targets.parquet"),
        ("silver", "precious_silver_targets.parquet"),
    ):
        source = NORMALIZED_DIR / filename
        if not source.exists():
            continue
        for target in pl.read_parquet(source).to_dicts():
            if not target.get("geom_wkt"):
                continue
            target_features.append(
                _wkt_feature(
                    target,
                    {
                        "target_id": target.get("target_id"),
                        "synthesis": synthesis_name,
                        "target_kind": target.get("target_kind"),
                        "label": target.get("label"),
                        "area_km2": target.get("area_km2"),
                        "score": target.get("score"),
                        "score_geology": target.get("score_geology"),
                        "score_evidence": target.get("score_evidence"),
                        "score_support": target.get("score_support"),
                        "dominant_model": target.get("dominant_model"),
                        "confidence": target.get("confidence"),
                        "calibration_status": target.get("calibration_status"),
                        "rank": target.get("rank"),
                        "caveats": target.get("caveats"),
                        "basis": target.get("basis"),
                    },
                )
            )
    if target_features:
        _write_json(
            root / "targets.geojson",
            {"type": "FeatureCollection", "features": target_features},
        )
        files.append("precious/targets.geojson")

    grid = payload.get("precious_grid") or []
    model_names = sorted(
        {
            column.split("_", 1)[1]
            for column in (grid[0].keys() if grid else [])
            if column.startswith("geology_")
        }
    )
    units_dir = root / "units"
    units_dir.mkdir(parents=True, exist_ok=True)
    for row in units:
        unit_id = row["unit_id"]
        slug = _unit_slug(unit_id)
        unit_geom = wkt.loads(row["geom_wkt"]) if row.get("geom_wkt") else None
        cells = (
            [cell for cell in grid if contains_xy(unit_geom, cell["lon"], cell["lat"])]
            if unit_geom is not None
            else []
        )
        model_evidence = []
        for model in model_names:
            geology = [float(cell[f"geology_{model}"]) for cell in cells]
            brownfield = [float(cell[f"brownfield_{model}"]) for cell in cells]
            support = [float(cell[f"support_{model}"]) for cell in cells]
            confidence = [float(cell[f"confidence_{model}"]) for cell in cells]
            if not cells:
                continue
            model_evidence.append(
                {
                    "model": model,
                    "cells": len(cells),
                    "mean_geology": round(sum(geology) / len(geology), 4),
                    "mean_brownfield": round(sum(brownfield) / len(brownfield), 4),
                    "mean_support": round(sum(support) / len(support), 4),
                    "mean_confidence": round(sum(confidence) / len(confidence), 4),
                }
            )
        model_evidence.sort(
            key=lambda item: (-item["mean_geology"], item["model"])
        )
        own_estimates = [
            estimate for estimate in estimates if estimate["unit_id"] == unit_id
        ]
        parent_records = {
            estimate["parent_record_id"]
            for estimate in own_estimates
            if estimate["parent_record_id"]
        }
        unit_estimates = own_estimates + [
            estimate
            for estimate in estimates
            if estimate["parent_record_id"] in parent_records
            and estimate["scope"] in {"parent_record", "unallocated"}
        ]
        unit_anchors = [anchor for anchor in anchors if anchor["unit_id"] == unit_id]
        unit_tracts = [tract for tract in tracts if row["name"] in tract["label"]]
        _write_json(
            units_dir / f"{slug}.json",
            {
                "unit": row,
                "region": region_by_id.get(row["parent_region"], {}),
                "estimates": unit_estimates,
                "anchors": unit_anchors,
                "tracts": unit_tracts,
                "model_evidence": model_evidence,
            },
        )
        files.append(f"precious/units/{slug}.json")

    _write_sqlite_tables(
        WEB_DATA_DIR / "sqlite" / "geocymru.sqlite",
        con,
        SQLITE_PRECIOUS_TABLES,
        (
            "CREATE INDEX IF NOT EXISTS precious_estimates_unit_idx ON precious_estimates(unit_id)",
            "CREATE INDEX IF NOT EXISTS precious_site_units_site_idx "
            "ON precious_site_units(site_id)",
            "CREATE INDEX IF NOT EXISTS precious_tracts_model_idx ON precious_tracts(model_id)",
        ),
    )
    return {
        "units": len(units),
        "tracts": len(tracts),
        "estimates": len(estimates),
        "alluvial_reaches": len(reach_records),
    }


TENURE_TABLES = [
    "tenure_organisations",
    "tenure_assets",
    "tenure_rights",
    "tenure_permits",
    "tenure_status_events",
    "tenure_status_current",
    "tenure_filings",
    "tenure_site_links",
    "tenure_site_summary",
]


def _tenure_citations(config: dict) -> dict:
    from geocymru.history.models import Citation

    return {row["id"]: Citation.model_validate(row) for row in config.get("citations", [])}


def _tenure_citation_payload(citation) -> dict:
    return {
        "citation_id": citation.id,
        "tier": citation.tier,
        "scope": citation.scope,
        "title": citation.title,
        "authors": citation.authors,
        "year": citation.year,
        "publisher": citation.publisher,
        "url": citation.url,
        "doi": citation.doi,
        "isbn": citation.isbn,
        "licence": citation.licence,
        "licence_url": citation.licence_url,
        "source_id": citation.source_id,
        "accessed": citation.accessed,
        "quote": citation.quote,
        "note": citation.note,
        "work_id": citation.work_id,
        "locator": citation.locator,
        "passage_id": citation.passage_id,
    }


def _publish_tenure(con: duckdb.DuckDBPyConnection, files: list[str]) -> dict[str, int]:
    if not _table_exists(con, "tenure_assets"):
        return {}
    root = WEB_DATA_DIR / "tenure"
    root.mkdir(parents=True, exist_ok=True)
    orgs = _rows(con, "SELECT * FROM tenure_organisations ORDER BY id")
    assets = _rows(con, "SELECT * FROM tenure_assets ORDER BY id")
    rights = _rows(con, "SELECT * FROM tenure_rights ORDER BY id")
    permits = _rows(con, "SELECT * FROM tenure_permits ORDER BY id")
    events = _rows(
        con,
        "SELECT * FROM tenure_status_events "
        "ORDER BY asset_id, dimension, event_from_year",
    )
    current = _rows(con, "SELECT * FROM tenure_status_current ORDER BY asset_id, dimension")
    filings = _rows(con, "SELECT * FROM tenure_filings ORDER BY filed_at, id")
    sites = _rows(con, "SELECT * FROM tenure_site_summary ORDER BY site_id")
    coverage_path = NORMALIZED_DIR / "tenure_coverage.json"
    coverage = (
        orjson.loads(coverage_path.read_bytes()) if coverage_path.exists() else {}
    )

    citation_config = yaml.safe_load(
        (CONFIG_DIR / "tenure" / "citations.yaml").read_text(encoding="utf-8")
    )
    citations = _tenure_citations(citation_config)
    used: set[str] = set()
    for rows in (orgs, assets, rights, permits, events, filings):
        for row in rows:
            used.update(row.get("citation_ids") or [])
            if row.get("citation_id"):
                used.add(row["citation_id"])
    citation_rows = [
        citations[citation_id]
        for citation_id in sorted(
            used,
            key=lambda item: citation_sort_key(citations[item])
            if item in citations
            else (9, 9, 9999, item),
        )
        if citation_id in citations
    ]
    _write_json(
        root / "citations.json",
        [_tenure_citation_payload(citation) for citation in citation_rows],
    )
    files.append("tenure/citations.json")

    org_by_id = {org["id"]: org for org in orgs}
    asset_by_id = {asset["id"]: asset for asset in assets}
    rights_by_asset: dict[str, list[dict]] = {}
    for right in rights:
        rights_by_asset.setdefault(right["asset_id"], []).append(right)
    permits_by_asset: dict[str, list[dict]] = {}
    for permit in permits:
        permits_by_asset.setdefault(permit["asset_id"], []).append(permit)
    current_by_asset: dict[str, list[dict]] = {}
    for row in current:
        current_by_asset.setdefault(row["asset_id"], []).append(row)
    events_by_asset: dict[str, list[dict]] = {}
    for event in events:
        events_by_asset.setdefault(event["asset_id"], []).append(event)
    filings_by_asset: dict[str, list[dict]] = {}
    for filing in filings:
        for asset_id in filing.get("asset_ids") or []:
            filings_by_asset.setdefault(asset_id, []).append(filing)
    filings_by_org: dict[str, list[dict]] = {}
    for filing in filings:
        if filing.get("org_id"):
            filings_by_org.setdefault(filing["org_id"], []).append(filing)

    def compact_org(org: dict) -> dict:
        return {
            "id": org["id"],
            "label": org["label"],
            "aliases": org.get("aliases") or [],
            "kind": org["kind"],
            "company_number": org.get("company_number") or "",
            "jurisdiction": org.get("jurisdiction") or "",
            "company_status": org.get("company_status") or "",
            "history_entity_id": org.get("history_entity_id") or "",
            "as_of": org.get("as_of") or "",
            "citation_ids": org.get("citation_ids") or [],
        }

    def asset_status(asset_id: str) -> dict:
        rows = current_by_asset.get(asset_id, [])
        return {
            row["dimension"]: {
                "status": row["status"],
                "detail": row.get("status_detail") or "",
                "as_of": row.get("as_of") or "",
                "is_current": bool(row.get("is_current")),
                "is_stale": bool(row.get("is_stale")),
                "conflict": bool(row.get("conflict")),
                "evidence_rank": row.get("evidence_rank") or "",
                "citation_ids": row.get("citation_ids") or [],
            }
            for row in rows
        }

    def compact_asset(asset: dict) -> dict:
        operator = org_by_id.get(asset.get("operator_id") or "")
        return {
            "id": asset["id"],
            "label": asset["label"],
            "asset_type": asset["asset_type"],
            "site_ids": asset.get("site_ids") or [],
            "district_id": asset.get("district_id") or "",
            "operator_id": asset.get("operator_id") or "",
            "operator_label": operator["label"] if operator else "",
            "commodity_focus": asset.get("commodity_focus") or [],
            "status": asset_status(asset["id"]),
            "as_of": asset.get("as_of") or "",
            "citation_ids": asset.get("citation_ids") or [],
        }

    _write_json(root / "organisations.json", [compact_org(org) for org in orgs])
    _write_json(root / "assets.json", [compact_asset(asset) for asset in assets])
    _write_json(
        root / "sites.json",
        {
            row["site_id"]: {
                "asset_id": row["asset_id"],
                "asset_label": row["asset_label"],
                "operator_id": row.get("operator_id") or "",
                "operator_label": row.get("operator_label") or "",
                "status": row.get("status") or "",
                "status_detail": row.get("status_detail") or "",
                "status_as_of": row.get("status_as_of") or "",
                "status_event_display": row.get("status_event_display") or "",
                "status_is_current": bool(row.get("status_is_current")),
                "status_is_stale": bool(row.get("status_is_stale")),
                "regulatory_status": row.get("regulatory_status") or "",
                "use_status": row.get("use_status") or "",
                "rights": row.get("right_summary") or [],
                "citation_ids": row.get("citation_ids") or [],
            }
            for row in sites
        },
    )
    _write_json(root / "status.json", {
        "taxonomy": coverage.get("status_taxonomy", {}),
        "counts": coverage.get("status_counts", {}),
        "conflicts": coverage.get("conflicts", []),
    })
    _write_json(root / "coverage.json", coverage)
    _write_json(
        root / "index.json",
        {
            "generated_at": coverage.get("generated_at", ""),
            "as_of": coverage.get("as_of", ""),
            "counts": {
                "organisations": len(orgs),
                "assets": len(assets),
                "rights": len(rights),
                "permits": len(permits),
                "status_events": len(events),
                "sites": len(sites),
                "filings": len(filings),
            },
            "notice": coverage.get("notice", {}),
            "status": coverage.get("status_counts", {}),
        },
    )
    snapshot_rows = [
        row
        for row in _rows(con, "SELECT * FROM source_snapshots ORDER BY source_id")
        if row.get("source_id") in {"companies_house", "mra"}
    ]
    _write_json(root / "snapshots.json", snapshot_rows)
    for name in (
        "organisations.json",
        "assets.json",
        "sites.json",
        "status.json",
        "coverage.json",
        "index.json",
        "snapshots.json",
    ):
        files.append(f"tenure/{name}")

    orgs_dir = root / "orgs"
    orgs_dir.mkdir(parents=True, exist_ok=True)
    for org in orgs:
        slug = org["id"].split(":")[-1]
        held_assets = sorted(
            {
                right["asset_id"]
                for right in rights
                if right.get("holder_org_id") == org["id"]
            }
            | {
                asset["id"]
                for asset in assets
                if asset.get("operator_id") == org["id"]
            }
        )
        _write_json(
            orgs_dir / f"{slug}.json",
            {
                "organisation": compact_org(org),
                "assets": [
                    compact_asset(asset_by_id[asset_id])
                    for asset_id in held_assets
                    if asset_id in asset_by_id
                ],
                "filings": filings_by_org.get(org["id"], []),
                "citation_ids": org.get("citation_ids") or [],
            },
        )
        files.append(f"tenure/orgs/{slug}.json")

    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    for asset in assets:
        slug = asset["id"].split(":")[-1]
        _write_json(
            assets_dir / f"{slug}.json",
            {
                "asset": compact_asset(asset),
                "rights": rights_by_asset.get(asset["id"], []),
                "permits": permits_by_asset.get(asset["id"], []),
                "status": current_by_asset.get(asset["id"], []),
                "status_history": events_by_asset.get(asset["id"], []),
                "filings": filings_by_asset.get(asset["id"], []),
                "citation_ids": asset.get("citation_ids") or [],
            },
        )
        files.append(f"tenure/assets/{slug}.json")

    for name in TENURE_TABLES:
        _export_table(name, files)
    _write_sqlite_tables(
        WEB_DATA_DIR / "sqlite" / "geocymru.sqlite",
        con,
        TENURE_TABLES,
        (
            "CREATE INDEX IF NOT EXISTS tenure_assets_id_idx ON tenure_assets(id)",
            "CREATE INDEX IF NOT EXISTS tenure_rights_asset_idx ON tenure_rights(asset_id)",
            "CREATE INDEX IF NOT EXISTS tenure_status_asset_idx "
            "ON tenure_status_current(asset_id)",
        ),
    )
    return {
        "tenure_organisations": len(orgs),
        "tenure_assets": len(assets),
        "tenure_rights": len(rights),
        "tenure_sites": len(sites),
    }


CORPUS_TABLES = ["corpus_works", "corpus_pages", "corpus_passages", "corpus_gazetteer"]
CORPUS_SQLITE_TABLES = ["corpus_works", "corpus_pages", "corpus_gazetteer"]


def _write_corpus_fts(dest: Path, passages: list[dict]) -> None:
    con = sqlite3.connect(dest)
    try:
        con.execute("DROP TABLE IF EXISTS corpus_passages_fts")
        con.execute(
            """CREATE VIRTUAL TABLE corpus_passages_fts USING fts5(
                passage_id UNINDEXED,
                work_id UNINDEXED,
                locator UNINDEXED,
                text,
                tokenize="unicode61 remove_diacritics 2 tokenchars '-'''"
            )"""
        )
        con.executemany(
            "INSERT INTO corpus_passages_fts "
            "(passage_id, work_id, locator, text) VALUES (?,?,?,?)",
            [
                (row["passage_id"], row["work_id"], row["locator"], row["text"])
                for row in passages
            ],
        )
        con.commit()
    except sqlite3.OperationalError as error:
        raise RuntimeError(
            "SQLite FTS5 is required for the corpus passage index"
        ) from error
    finally:
        con.close()


def _publish_corpus(con: duckdb.DuckDBPyConnection, files: list[str]) -> dict[str, int]:
    if not _table_exists(con, "corpus_works"):
        return {}
    works = _rows(con, "SELECT * FROM corpus_works ORDER BY work_id")
    passages = _rows(con, "SELECT * FROM corpus_passages ORDER BY passage_id")
    pages = _rows(con, "SELECT * FROM corpus_pages ORDER BY work_id, page_no")
    coverage_path = NORMALIZED_DIR / "corpus_coverage.json"
    coverage = (
        orjson.loads(coverage_path.read_bytes()) if coverage_path.exists() else {}
    )
    root = WEB_DATA_DIR / "corpus"
    root.mkdir(parents=True, exist_ok=True)

    def compact_work(row: dict) -> dict:
        return {
        "work_id": row["work_id"],
        "citation_id": row["citation_id"],
        "title": row["title"],
        "authors": row["authors"],
        "year": row["year"],
        "publisher": row["publisher"],
        "topics": row.get("topics", []),
        "relevance": row.get("relevance", []),
        "rights_status": row["rights_status"],
        "rights_jurisdiction": row["rights_jurisdiction"],
        "licence": row["licence"],
        "licence_url": row["licence_url"],
        "source_url": row["source_url"],
        "attribution": row["attribution"],
        "provider": row["provider"],
        "access_mode": row["access_mode"],
        "n_pages": row["n_pages"],
        "n_passages": row["n_passages"],
        "curation_status": row["curation_status"],
        "index_status": row.get("index_status", ""),
        "tier": row["tier"],
        "scope": row["scope"],
        "note": row.get("note", ""),
        }

    _write_json(root / "works.json", [compact_work(row) for row in works])
    _write_json(
        root / "rights.json",
        [
            {
                "work_id": row["work_id"],
                "status": row["rights_status"],
                "jurisdiction": row["rights_jurisdiction"],
                "basis": row["rights_basis"],
                "licence": row["licence"],
                "licence_url": row["licence_url"],
            }
            for row in works
        ],
    )
    _write_json(root / "coverage.json", coverage)
    _write_json(root / "takedowns.json", coverage.get("takedowns", []))
    _write_json(
        root / "index.json",
        {
            "generated_at": coverage.get("generated_at", ""),
            "counts": {
                "works": len(works),
                "indexed": coverage.get("indexed", 0),
                "citation_only": coverage.get("citation_only", 0),
                "pages": len(pages),
                "passages": len(passages),
            },
            "rights": coverage.get("rights", {}),
            "attribution": "OCR text is labelled as OCR and is not a factual authority.",
        },
    )
    for name in ("works.json", "rights.json", "coverage.json", "takedowns.json", "index.json"):
        files.append(f"corpus/{name}")

    works_dir = root / "works"
    works_dir.mkdir(parents=True, exist_ok=True)
    by_work: dict[str, list[dict]] = {}
    for row in passages:
        by_work.setdefault(row["work_id"], []).append(row)
    for row in works:
        slug = row["work_id"].split(":")[-1]
        _write_json(
            works_dir / f"{slug}.json",
            {
                "work": compact_work(row),
                "passages": by_work.get(row["work_id"], []),
            },
        )
        files.append(f"corpus/works/{slug}.json")

    for name in CORPUS_TABLES:
        _export_table(name, files)
    _write_sqlite_tables(
        WEB_DATA_DIR / "sqlite" / "geocymru.sqlite",
        con,
        CORPUS_SQLITE_TABLES,
        (
            "CREATE INDEX IF NOT EXISTS corpus_works_id_idx ON corpus_works(work_id)",
            "CREATE INDEX IF NOT EXISTS corpus_pages_work_idx ON corpus_pages(work_id)",
        ),
    )
    _write_corpus_fts(WEB_DATA_DIR / "sqlite" / "geocymru.sqlite", passages)
    return {"corpus_works": len(works), "corpus_passages": len(passages)}


def _site_inference_json() -> dict:
    inference = pl.read_parquet(NORMALIZED_DIR / "site_inference.parquet")
    workings = pl.read_parquet(NORMALIZED_DIR / "site_workings.parquet")
    terrain = pl.read_parquet(NORMALIZED_DIR / "site_terrain.parquet")
    geology = pl.read_parquet(NORMALIZED_DIR / "site_geology.parquet")
    districts = pl.read_parquet(NORMALIZED_DIR / "districts.parquet")

    def optional(name: str) -> pl.DataFrame:
        path = NORMALIZED_DIR / f"{name}.parquet"
        return pl.read_parquet(path) if path.exists() else pl.DataFrame()

    structure = optional("site_structure")
    clusters = optional("mine_clusters")
    associations = optional("site_associations")
    surfaces = optional("site_surface")
    commodity_rows = optional("site_commodities")
    commodity_evidence: dict[str, list[dict]] = collections.defaultdict(list)
    if commodity_rows.height:
        for row in commodity_rows.to_dicts():
            commodity_evidence[row["site_id"]].append(
                {
                    "commodity": row.get("commodity"),
                    "evidence_class": row.get("evidence_class"),
                    "basis": row.get("basis"),
                    "confidence": row.get("confidence"),
                    "model_ref": row.get("model_ref"),
                }
            )
    structure_by_site = (
        {row["site_id"]: row for row in structure.to_dicts()} if structure.height else {}
    )
    surface_by_site = (
        {row["site_id"]: row for row in surfaces.to_dicts()} if surfaces.height else {}
    )
    cluster_by_id = (
        {row["cluster_id"]: row for row in clusters.to_dicts()} if clusters.height else {}
    )
    associations_by_site: dict[str, list[dict]] = collections.defaultdict(list)
    for row in associations.to_dicts() if associations.height else []:
        associations_by_site[row["site_id"]].append(row)

    work_by_site = {row["site_id"]: row for row in workings.to_dicts()}
    ground_by_site = {row["site_id"]: row for row in terrain.to_dicts()}
    district_names = {row["district_id"]: row["name"] for row in districts.to_dicts()}
    host_by_site = {}
    cover_by_site = {}
    for row in geology.to_dicts():
        if row["role"] == "host":
            current = host_by_site.get(row["site_id"])
            if current is None or row["confidence"] > current["confidence"]:
                host_by_site[row["site_id"]] = row
        elif row["role"] == "cover":
            cover_by_site[row["site_id"]] = row
    payload = {}
    for row in inference.to_dicts():
        site_id = row["site_id"]
        work = work_by_site.get(site_id, {})
        ground = ground_by_site.get(site_id, {})
        host = host_by_site.get(site_id, {})
        cover = cover_by_site.get(site_id, {})
        st = structure_by_site.get(site_id)
        surface = surface_by_site.get(site_id, {})
        host_source = row.get("host_source") or ("bgs" if host else "none")
        host_unit = host.get("unit_name") or ""
        host_code = host.get("unit_code") or ""
        host_period = row.get("host_period") or ""
        host_lithology = row.get("host_lithology") or ""
        host_confidence = host.get("confidence")
        if host_source == "probe" and st is not None:
            host_unit = st.get("probe_host_unit_name") or st.get("probe_host_unit_code") or ""
            host_code = st.get("probe_host_unit_code") or ""
            host_period = st.get("probe_host_period") or host_period
            host_lithology = st.get("probe_host_lithology") or host_lithology
            host_confidence = st.get("probe_confidence")
        structure_payload = None
        if st is not None:
            cluster = cluster_by_id.get(st.get("cluster_id") or "", {})
            site_associations = sorted(
                associations_by_site.get(site_id, []),
                key=lambda item: (-float(item["confidence"]), str(item["probe_name"])),
            )[:3]
            structure_payload = {
                "cluster_id": st.get("cluster_id") or "",
                "cluster_name": st.get("cluster_name") or "",
                "role": st.get("role") or "",
                "n_sites": cluster.get("n_sites"),
                "n_anchors": cluster.get("n_anchors"),
                "dominant_commodity": cluster.get("dominant_commodity") or "",
                "strike_deg": st.get("strike_deg"),
                "linearity": st.get("linearity"),
                "fault_alignment": st.get("fault_alignment"),
                "cluster_confidence": st.get("cluster_confidence"),
                "trend_confidence": st.get("trend_confidence"),
                "length_km": cluster.get("length_km"),
                "width_km": cluster.get("width_km"),
                "valley_share": cluster.get("valley_share"),
                "fault_distance_m": cluster.get("fault_distance_m"),
                "distance_to_axis_m": st.get("distance_to_axis_m"),
                "along_axis_km": st.get("along_axis_km"),
                "probe_count": st.get("probe_count"),
                "probe_host_class": st.get("probe_host_class") or "",
                "convergence_score": st.get("convergence_score"),
                "convergence_components": st.get("convergence_components") or "",
                "associations": [
                    {
                        "probe_name": item.get("probe_name") or "",
                        "rule_id": item.get("rule_id") or "",
                        "distance_m": item.get("distance_m"),
                        "same_unit": bool(item.get("same_unit")),
                        "probe_host_class": item.get("probe_host_class") or "",
                        "confidence": item.get("confidence"),
                    }
                    for item in site_associations
                ],
                "basis": st.get("basis") or "",
                "confidence": st.get("confidence"),
            }
        payload[site_id] = {
            "district_id": row["district_id"],
            "district_name": district_names.get(row["district_id"], ""),
            "access_type": row["access_type"],
            "depth_class": row["depth_class"],
            "depth_min_m": work.get("depth_min_m"),
            "depth_max_m": work.get("depth_max_m"),
            "style_id": row["style_id"],
            "landform": row["landform"],
            "surface_expression": row["surface_expression"],
            "surface_confidence": surface.get("confidence"),
            "surface_basis": surface.get("basis") or "",
            "host_period": host_period,
            "host_lithology": host_lithology,
            "host_process": host.get("process") or "",
            "host_environment": host.get("environment") or "",
            "feature_period": row.get("feature_period") or "",
            "feature_period_precision": row.get("feature_period_precision") or "",
            "heritage_evidence": row.get("heritage_evidence") or "",
            "host_unit": host_unit,
            "host_code": host_code,
            "host_distance_m": (
                host.get("distance_m") if host_source != "probe" else None
            ),
            "host_confidence": host_confidence,
            "host_source": host_source,
            "host_basis": row.get("host_basis") or host.get("basis") or "",
            "host_system_match": row["host_system_match"],
            "cover": bool(cover),
            "cover_description": cover.get("unit_name") or "",
            "commodities_stated": row["commodities_stated"],
            "commodities_observed": row.get("commodities_observed") or [],
            "commodities_inferred": row["commodities_inferred"],
            "commodities_all": sorted(
                set(row["commodities_stated"])
                | set(row.get("commodities_observed") or [])
                | set(row["commodities_inferred"])
            ),
            "commodity_evidence": commodity_evidence.get(site_id, []),
            "elevation_m": ground.get("elevation_m"),
            "slope_deg": ground.get("slope_deg"),
            "aspect_class": ground.get("aspect_class") or "",
            "tpi_500m": ground.get("tpi_500m"),
            "relative_elev_1km": ground.get("relative_elev_1km"),
            "confidence": row["confidence"],
            "basis": row["basis"],
            "structure": structure_payload,
        }
    return payload


def _mine_clusters_json() -> list[dict]:
    path = NORMALIZED_DIR / "mine_clusters.parquet"
    if not path.exists():
        return []
    fields = (
        "cluster_id", "name", "district_id", "n_anchors", "n_sites",
        "n_quarry_probes", "dominant_commodity", "commodities", "host_period",
        "host_coherence", "probe_fraction", "centroid_lon", "centroid_lat",
        "length_km", "width_km", "aspect", "strike_deg", "linearity",
        "fault_alignment", "fault_distance_m", "valley_share", "confidence",
        "trend_confidence", "basis",
    )
    rows = []
    for row in pl.read_parquet(path).to_dicts():
        payload = {field: row.get(field) for field in fields}
        midpoint = None
        if row.get("geom_wkt"):
            try:
                midpoint = wkt.loads(row["geom_wkt"]).interpolate(0.5, normalized=True)
            except Exception:
                midpoint = None
        payload["trend_mid_lon"] = round(midpoint.x, 6) if midpoint is not None else None
        payload["trend_mid_lat"] = round(midpoint.y, 6) if midpoint is not None else None
        rows.append(payload)
    return rows


def _llms_txt(count: int, sources: dict) -> str:
    return (
        f"""# GeoCymru — consolidated open geology and mining data for Wales

{count} deduplicated mine, quarry and working sites, assembled from open sources.
Canonical coordinates are WGS84. British National Grid eastings/northings are
retained on every record.

## Data files
- /data/sites.geojson — all published sites
- /data/sites.csv — flat register
- /data/sites.parquet — typed register
- /data/site_sources.csv — one row per source record behind each site
- /data/search-index.json — compact client search index
- /data/sqlite/geocymru.sqlite — queryable SQLite export
- /data/datapackage.json — Frictionless metadata and checksums
- /data/layers.json — map layers with licences
- /data/site_commodities.csv — commodity evidence with basis and confidence
- /data/site_geology.csv — host rock, cover and fault distance
- /data/site_workings.csv — access type, depth class and mineralisation style
- /data/site_terrain.csv — elevation, slope, relief, TPI and landform
- /data/site_surface.csv — surface-expression class and feature flags
- /data/site_inference.json — full inferred profile per site
- /data/mine_clusters.csv — interpreted structural clusters and their trend
- /data/mine_clusters.json — cluster summaries with trend midpoints
- /data/site_structure.csv — per-site cluster role, axis position and convergence
- /data/site_associations.csv — quarry/stoneworking probes linked to metal mines
- /data/districts.geojson — approximate mining districts
- /data/district_profiles.json — measured profile and inferred model per district
- /data/history/index.json — curated history themes and counts
- /data/history/graph.json — full history node/edge graph
- /data/history/themes/<id>.json — theme stops, documented sites and citations
- /data/history/citations.json — bibliography
- /data/guides/index.json — guided tours catalogue and their start states
- /data/guides/<slug>.json — article blocks, named canonical map states and citations
- /data/history_edges.csv — flat edge list
- /data/history_nodes.csv — flat node list
- /data/site_history.csv — site-to-history links
- /data/precious/index.json — gold/silver reporting-unit catalogue and Wales totals
- /data/precious/targets.geojson — current gold/silver synthesis targets
- /data/precious/sites.geojson — per-site modelled output and interval
- /data/precious/assumptions.json — draws, seed and the reachable method
- /data/precious_estimates.csv — unit and parent-record estimates
- /data/precious_production.csv — cited production ledger

## History graph
The curated history graph links every published site to its district and stated
commodities, and links documented sites, people, organisations, events, artefacts
and places to curated history themes. Rows use:
- `evidence_class`: `stated`, `observed`, `inferred` or `curated`.
- `link_basis`: `documented` (cited), `thematic` (rule-based, inferred, confidence
  <= 0.85) or `structural` (district context, not a site-level historical claim).
Curated prose is project-authored synthesis with citations. No Wikipedia article
text and no coal-tip geometry are published. Images are hotlinked from Wikimedia
Commons with per-file licence and attribution.

## Guides
`guides/index.json` lists the guided tours, each tagged with a `group`
(`mineral`, `geographical` or `historical`). Each `guides/<slug>.json` contains
typed article blocks, resolved citations and named map states. A state is a
complete canonical map state (`view`, `filters`, `layers`, `query`, `colourBy`,
`precious`, `terrain3d`, `synthesis`, `focus`); apply it atomically rather than
merging its filters. Guide prose is original GeoCymru synthesis, CC BY 4.0, with
per-section citations; images keep their per-file Commons licence. See
`docs/guides.md`.

## Gold and silver prospectivity
The precious-metals layer groups Welsh gold and silver occurrences into 13
non-overlapping reporting units, then models historical output with a Bayesian
Monte Carlo. Recorded output is a floor; the reachable model applies a flat
lognormal under-reporting uplift and hardcoded P10/P50/P90 quantiles. Size-class,
cluster-sparsity and Crown-bias priors are not applied. Intervals are 80%
percentile intervals (P10-P90), not reserves or resources. Upstream sources are
BGS 1:625k, LiDAR, NMRW, GCR/RIG and cited production anchors. See
`docs/precious-metals.md`.

MCP precious tools: `precious_overview`, `precious_units`, `precious_unit`,
`precious_tracts`, `precious_tract`, `precious_for_site`,
`precious_estimates`, `precious_validation`. Resources:
`geocymru://precious/schema`, `geocymru://precious/assumptions`.

MCP history tools: `history_search`, `history_get`, `history_relations`,
`history_neighbourhood`, `site_history`, `history_themes`, `history_theme`,
`history_timeline`, `history_citations`. Resources:
`geocymru://history/schema`, `geocymru://history/themes`,
`geocymru://history/citations`.

## Rules
- Coal-tip locations are NOT included. The publisher restricts them to personal
  viewing, so the map links out to the official GOV.WALES viewer instead.
- OpenStreetMap features are never merged into this register; they are published
  separately under ODbL 1.0 with attribution.
- OpenHistoricalMap railway lines are a separate CC0 collection under `ohm/`;
  they are not OpenStreetMap and are never merged into the register.
- BGS 1:50k geology, BritPits and BGS Mineral Resources are premium products and
  are excluded. The geology layer is BGS 1:625k under the Open Government Licence.
- Every site carries `n_sources` and `confidence`. Treat `confidence < 0.7` as a
  single-source record, not an established fact.
- Map filters are positive selections: a checked set is the set of allowed
  values. `commodities_key` is a delimited token such as `|AU|PB|`; `|NONE|`
  means no commodity evidence after inference. The full model is in the
  repository's `docs/state-model.md`.

## Measured vs inferred

Source fields are measured or stated. The underground model is inferred:
- `evidence_class` is `stated`, `observed` or `inferred`.
- `basis` records why: `source:<id>:<field>`, `spatial:<id>:<feature>`,
  `rule:<rule_id>`, `model:<system_id>`, `dem:lidar_dtm_1m`.
- Inferred confidence never exceeds 0.85.
- `depth_class` is a band, not a measurement. There is no open 3D void geometry.
- Host rock comes from BGS 1:625k point-in-polygon; it is regional, not site-scale.
- A heritage feature that is not recorded is "not recorded", not necessarily absent.

## Site structure
`mine_clusters` groups stated/observed metal sites within 1 km, capped at a 4 km
span and at least three anchors. A principal-axis trend is published only with
at least four anchors and linearity >= 0.60; `site_associations` links quarries
and stoneworkings to nearby metal mines as outcrop proxies. `site_structure`
combines cluster, trend, probe and commodity coherence into a convergence score.
Stated/observed commodities are the only anchors: inferred commodities never
seed a cluster or a probe. A trend is an alignment of recorded workings, not a
mapped vein, and none of these layers is a resource estimate. MCP tools:
`mine_clusters`, `mine_cluster`.

## Stewardship and mineral tenure

`tenure/` records cited, dated assertions, not an ownership register. Rights are
Crown Mines Royal, MRA coal vesting, freehold minerals, lease, option or licence.
Status dimensions are operational, regulatory and use. Same-rank conflicts resolve
to unknown; stale records say "last recorded". Individual proprietors, officers
and PSCs are never published. MCP: `tenure_for_site`, `tenure_asset`,
`tenure_organisation`, `tenure_status`, `tenure_rights`, `tenure_search`.

## Source corpus

`corpus/` contains page-level OCR passages for public-domain and openly licensed
works only. In-copyright works are citation-only and never expose text. A passage
carries a work id, page locator, licence and attribution; OCR is not a factual
authority. MCP: `corpus_search`, `corpus_passage`, `corpus_work`.

## Sources
"""
        + "\n".join(
            f"- {key}: {meta['name']} — {meta['licence']} (lane: {meta['lane']})"
            for key, meta in sorted(sources.items())
        )
        + """

## Example queries
- "Which sites produced gold?" → filter commodities contains AU
- "What was mined near Dolgellau between 1850 and 1900?" → bbox + first_year/last_year
- "Which GCR sites are within 5 km of a metal mine?" → designations + site proximity
"""
    )


def publish() -> dict[str, int]:
    ensure_dirs()
    db_path = WAREHOUSE_DIR / "geocymru.duckdb"
    if not db_path.exists():
        raise FileNotFoundError("run `geocymru build` before `geocymru publish`")

    con = duckdb.connect(str(db_path), read_only=True)
    sites = _rows(
        con,
        """SELECT s.*, d.district_id
           FROM sites s LEFT JOIN site_districts d USING (site_id)
           WHERE s.is_published ORDER BY s.site_id""",
    )
    links = _rows(
        con,
        """SELECT l.* FROM site_sources l
           JOIN sites s USING (site_id)
           WHERE s.is_published
           ORDER BY l.site_id, l.source_id""",
    )
    snapshots = _rows(con, "SELECT * FROM source_snapshots ORDER BY source_id")
    sources_by_site: dict[str, list[str]] = {}
    for row in links:
        sources_by_site.setdefault(row["site_id"], []).append(row["source_id"])
    commodity_rows = _rows(
        con,
        """SELECT c.site_id, c.commodity, c.evidence_class FROM site_commodities c
           JOIN sites s USING (site_id)
           WHERE s.is_published ORDER BY c.site_id, c.commodity""",
    )
    commodities_by_site: dict[str, dict[str, list[str]]] = {}
    for row in commodity_rows:
        bucket = commodities_by_site.setdefault(
            row["site_id"],
            {"all": [], "stated": [], "observed": [], "inferred": []},
        )
        bucket["all"].append(row["commodity"])
        if row["evidence_class"] in {"stated", "observed", "inferred"}:
            bucket[row["evidence_class"]].append(row["commodity"])

    def commodities_for(site_id: str) -> dict[str, list[str]]:
        return commodities_by_site.get(
            site_id, {"all": [], "stated": [], "observed": [], "inferred": []}
        )

    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    sites_geojson = {
        "type": "FeatureCollection",
        "name": "geocymru_sites",
        "features": [
            _feature(
                row,
                commodities_for(row["site_id"]),
                sources_by_site.get(row["site_id"], []),
            )
            for row in sites
        ],
    }
    _write_json(WEB_DATA_DIR / "sites.geojson", sites_geojson)
    _write_json(
        WEB_DATA_DIR / "search-index.json",
        [
            _search_index_row(
                row,
                commodities_for(row["site_id"]),
                sources_by_site.get(row["site_id"], []),
            )
            for row in sites
        ],
    )

    sites_frame = pl.DataFrame(sites)
    csv_frame = sites_frame.with_columns(
        pl.col("commodities").list.join(";"),
        pl.col("aliases").list.join(";"),
    )
    csv_frame.write_csv(WEB_DATA_DIR / "sites.csv")
    sites_frame.write_parquet(WEB_DATA_DIR / "sites.parquet")
    pl.DataFrame(links).write_csv(WEB_DATA_DIR / "site_sources.csv")

    sources = _load_sources()
    _write_json(
        WEB_DATA_DIR / "licences.json",
        {
            key: {
                "name": meta["name"],
                "publisher": meta["publisher"],
                "licence": meta["licence"],
                "licence_url": meta["licence_url"],
                "attribution": meta["attribution"],
                "lane": meta["lane"],
                "published": meta["lane"] in {"open", "open_sharealike", "derived_display"},
                "publication_mode": "per_item" if meta["lane"] == "per_item" else "source",
            }
            for key, meta in sources.items()
        },
    )

    _write_sqlite(WEB_DATA_DIR / "sqlite" / "geocymru.sqlite", sites, links)

    with (CONFIG_DIR / "layers.yaml").open(encoding="utf-8") as handle:
        layers = yaml.safe_load(handle)["layers"]
    for layer in layers:
        relative = layer.get("pmtiles")
        if not relative:
            continue
        source = DATA_DIR / relative
        destination = WEB_DATA_DIR / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.exists():
            shutil.copy2(source, destination)
        else:
            layer["available"] = False
    _write_json(WEB_DATA_DIR / "layers.json", {"layers": layers})

    if any(layer.get("licence") == "ODbL-1.0" for layer in layers):
        notice = (
            "OpenStreetMap data\n"
            "© OpenStreetMap contributors, ODbL 1.0\n"
            "https://www.openstreetmap.org/copyright\n"
            "https://opendatacommons.org/licenses/odbl/1-0/\n\n"
            "These derived PMTiles are a separate ODbL collection. They are "
            "not part of the GeoCymru site register. They record OpenStreetMap "
            "coverage, not a complete network or a complete historical "
            "reconstruction.\n"
        )
        for root in (WEB_DATA_DIR, DATA_DIR):
            destination = root / "osm" / "NOTICE.txt"
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(notice, encoding="utf-8")

    if any(layer.get("licence") == "CC0-1.0" for layer in layers):
        notice = (
            "OpenHistoricalMap data\n"
            "OpenHistoricalMap contributors, CC0 1.0\n"
            "https://www.openhistoricalmap.org/copyright\n"
            "https://creativecommons.org/publicdomain/zero/1.0/\n\n"
            "These derived PMTiles are a separate CC0 collection. They are not "
            "part of the GeoCymru site register and are not the OpenStreetMap "
            "ODbL collection. Elements with explicit non-CC0 licences are "
            "excluded. They record OpenHistoricalMap coverage, not a complete "
            "railway history.\n"
        )
        for root in (WEB_DATA_DIR, DATA_DIR):
            destination = root / "ohm" / "NOTICE.txt"
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(notice, encoding="utf-8")

    files = [
        "sites.geojson",
        "sites.csv",
        "sites.parquet",
        "site_sources.csv",
        "search-index.json",
        "licences.json",
        "layers.json",
        "sqlite/geocymru.sqlite",
    ]
    if (WEB_DATA_DIR / "osm" / "NOTICE.txt").exists():
        files.append("osm/NOTICE.txt")
    if (WEB_DATA_DIR / "ohm" / "NOTICE.txt").exists():
        files.append("ohm/NOTICE.txt")
    for name in (
        "geology_bedrock.geojson",
        "geology_superficial.geojson",
        "geology_faults.geojson",
        "geology_legend.json",
        "designations.geojson",
        "hillshade_tiles.json",
    ):
        source = NORMALIZED_DIR / name
        if source.exists():
            shutil.copy2(source, WEB_DATA_DIR / name)
            files.append(name)
    for name in (
        "site_commodities",
        "site_geology",
        "site_workings",
        "site_surface",
        "site_terrain",
        "site_features",
        "site_inference",
        "mine_clusters",
        "site_structure",
        "site_associations",
        "terrain_contours",
        "wfd_rivers",
        "wfd_river_catchments",
        "geology_igneous",
        "quarry_exposure",
        "history_nodes",
        "history_edges",
        "history_citations",
        "history_stops",
        "site_history",
        "precious_reporting_units",
        "precious_regions",
        "precious_site_units",
        "precious_estimates",
        "precious_site_anchors",
        "precious_production",
        "precious_validation",
        "precious_grid",
        "precious_tracts",
        "precious_watercourses",
        "precious_watercourse_validation",
        "precious_gold_targets",
        "precious_silver_targets",
        "precious_analogues",
    ):
        _export_table(name, files)

    for name in ("districts.geojson", "district_profiles.json"):
        source = NORMALIZED_DIR / name
        if source.exists():
            shutil.copy2(source, WEB_DATA_DIR / name)
            files.append(name)
    _write_json(WEB_DATA_DIR / "site_inference.json", _site_inference_json())
    _write_json(WEB_DATA_DIR / "mine_clusters.json", _mine_clusters_json())
    files.append("mine_clusters.json")
    history_counts = _publish_history(con, files)
    precious_counts = _publish_precious(con, files)
    tenure_counts = _publish_tenure(con, files)
    corpus_counts = _publish_corpus(con, files)
    from geocymru.guides.publish import publish_guides

    guide_counts = publish_guides(con, files)
    con.close()

    for stale in ("hillshade.png", "hillshade.json"):
        (WEB_DATA_DIR / stale).unlink(missing_ok=True)
    terrain_stats: dict[str, dict[str, int]] = {}
    for tile_name in ("hillshade_tiles", "hypsometric_tiles", "terrain_rgb_tiles"):
        tile_source = NORMALIZED_DIR / tile_name
        tile_dest = WEB_DATA_DIR / tile_name
        stats = {"count": 0, "bytes": 0}
        if tile_source.exists():
            shutil.copytree(tile_source, tile_dest, dirs_exist_ok=True)
            for tile in tile_dest.glob("*/*/*.png"):
                stats["count"] += 1
                stats["bytes"] += tile.stat().st_size
        terrain_stats[tile_name] = stats
    for name in ("hillshade_tiles.json", "hypsometric_tiles.json",
                 "terrain_rgb_tiles.json", "terrain_products.json"):
        source = NORMALIZED_DIR / name
        if source.exists():
            shutil.copy2(source, WEB_DATA_DIR / name)
            files.append(name)

    files.extend(
        layer["pmtiles"]
        for layer in layers
        if layer.get("pmtiles") and (WEB_DATA_DIR / layer["pmtiles"]).exists()
    )
    manifest = {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "site_count": len(sites),
        "source_records": len(links),
        "files": {
            name: {
                "bytes": (WEB_DATA_DIR / name).stat().st_size,
                "sha256": _sha256(WEB_DATA_DIR / name),
            }
            for name in files
        },
        "source_snapshots": snapshots,
        "terrain_tiles": terrain_stats,
        "tenure": tenure_counts,
        "corpus": corpus_counts,
        "guides": guide_counts,
    }
    _write_json(WEB_DATA_DIR / "manifest.json", manifest)

    resources = []
    for name in files:
        entry = manifest["files"][name]
        resources.append(
            {
                "name": name.replace("/", "_").replace(".", "_"),
                "path": name,
                "bytes": entry["bytes"],
                "hash": f"sha256:{entry['sha256']}",
            }
        )
    _write_json(
        WEB_DATA_DIR / "datapackage.json",
        {
            "name": "geocymru",
            "title": "Consolidated open geology and mining data for Wales",
            "version": "0.1.0",
            "licenses": published_licenses(sources),
            "resources": resources,
            "sources": [{"title": meta["name"], "path": meta["url"]} for meta in sources.values()],
        },
    )
    (WEB_DATA_DIR / "llms.txt").write_text(_llms_txt(len(sites), sources), encoding="utf-8")
    return {
        "sites": len(sites),
        "source_records": len(links),
        **history_counts,
        **precious_counts,
        **tenure_counts,
        **corpus_counts,
        **guide_counts,
    }
