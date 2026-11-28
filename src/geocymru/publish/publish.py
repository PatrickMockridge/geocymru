"""Publish the static data contract consumed by the map, downloads and agents."""

from __future__ import annotations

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
from shapely import wkt
from shapely.geometry import mapping

from geocymru.history.models import THEME_SUBJECTS
from geocymru.history.quality import CITATION_ORDER_SQL, SCOPE_ORDER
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


def _feature(row: dict, commodities_all: list[str]) -> dict:
    geometry = None
    if row.get("geom_wkt"):
        geometry = mapping(wkt.loads(row["geom_wkt"]))
    elif row.get("lon") is not None and row.get("lat") is not None:
        geometry = {"type": "Point", "coordinates": [row["lon"], row["lat"]]}
    properties = {key: row.get(key) for key in SITE_FIELDS if key != "geom_wkt"}
    properties["commodities_all"] = ",".join(commodities_all)
    properties["commodities_key"] = commodity_key(commodities_all)
    return {"type": "Feature", "id": row["site_id"], "geometry": geometry, "properties": properties}


def _write_json(path: Path, payload: object) -> None:
    path.write_bytes(orjson.dumps(payload, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS))


def _load_sources() -> dict:
    with (CONFIG_DIR / "sources.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)["sources"]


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


def _export_table(name: str, files: list[str]) -> None:
    path = NORMALIZED_DIR / f"{name}.parquet"
    if not path.exists():
        return
    frame = pl.read_parquet(path)
    csv_frame = frame
    for column, dtype in frame.schema.items():
        if dtype == pl.List(pl.String):
            csv_frame = csv_frame.with_columns(pl.col(column).list.join(";"))
    csv_frame.write_csv(WEB_DATA_DIR / f"{name}.csv")
    shutil.copy2(path, WEB_DATA_DIR / f"{name}.parquet")
    files.extend([f"{name}.csv", f"{name}.parquet"])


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
        for row in [*units, *tracts, *estimates, *production]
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
        "production": "Bayesian Monte Carlo at parent-record and unit level",
        "recorded_floor": "recorded output is a floor; unallocated residual is explicit",
        "intervals": "80% credible interval P10-P90",
    }
    _write_json(root / "assumptions.json", assumptions)
    files.append("precious/assumptions.json")

    _write_json(root / "validation.json", validation)
    files.append("precious/validation.json")
    coverage_path = NORMALIZED_DIR / "precious_coverage.json"
    if coverage_path.exists():
        shutil.copy2(coverage_path, root / "coverage.json")
        files.append("precious/coverage.json")

    units_dir = root / "units"
    units_dir.mkdir(parents=True, exist_ok=True)
    for row in units:
        unit_id = row["unit_id"]
        slug = _unit_slug(unit_id)
        unit_estimates = [
            estimate
            for estimate in estimates
            if estimate["unit_id"] == unit_id
            or estimate["parent_record_id"]
            in {item["parent_record_id"] for item in estimates if item["unit_id"] == unit_id}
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
            },
        )
        files.append(f"precious/units/{slug}.json")

    _write_sqlite_tables(
        WEB_DATA_DIR / "sqlite" / "geocymru.sqlite",
        con,
        PRECIOUS_TABLES,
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
    }


def _site_inference_json() -> dict:
    inference = pl.read_parquet(NORMALIZED_DIR / "site_inference.parquet")
    workings = pl.read_parquet(NORMALIZED_DIR / "site_workings.parquet")
    terrain = pl.read_parquet(NORMALIZED_DIR / "site_terrain.parquet")
    geology = pl.read_parquet(NORMALIZED_DIR / "site_geology.parquet")
    districts = pl.read_parquet(NORMALIZED_DIR / "districts.parquet")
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
            "host_period": row["host_period"],
            "host_lithology": row["host_lithology"],
            "host_unit": host.get("unit_name") or "",
            "host_code": host.get("unit_code") or "",
            "host_distance_m": host.get("distance_m"),
            "host_confidence": host.get("confidence"),
            "host_system_match": row["host_system_match"],
            "cover": bool(cover),
            "cover_description": cover.get("unit_name") or "",
            "commodities_stated": row["commodities_stated"],
            "commodities_inferred": row["commodities_inferred"],
            "elevation_m": ground.get("elevation_m"),
            "slope_deg": ground.get("slope_deg"),
            "confidence": row["confidence"],
            "basis": row["basis"],
        }
    return payload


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
- /data/districts.geojson — approximate mining districts
- /data/district_profiles.json — measured profile and inferred model per district
- /data/history/index.json — curated history themes and counts
- /data/history/graph.json — full history node/edge graph
- /data/history/themes/<id>.json — theme stops, documented sites and citations
- /data/history/citations.json — bibliography
- /data/history_edges.csv — flat edge list
- /data/history_nodes.csv — flat node list
- /data/site_history.csv — site-to-history links
- /data/precious/index.json — gold/silver province catalogue and Wales totals
- /data/precious/provinces.geojson — interpretive deposit provinces
- /data/precious/fairways.geojson — confidence fairways
- /data/precious/clusters.geojson — under-recorded site clusters
- /data/precious/indicators.geojson — surface indicators
- /data/precious/sites.geojson — per-site modelled output and interval
- /data/precious_provinces.csv — province evidence and confidence
- /data/precious_estimates.csv — province, accounting-unit and site estimates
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

## Gold and silver prospectivity
The precious-metals layer groups Welsh gold and silver occurrences into 13
interpretive provinces and confidence fairways, then models historical output
with a Bayesian Monte Carlo. Recorded output is a floor; small mines and sparse
clusters lower the reporting prior. Intervals are 80% credible intervals
(P10-P90). Overlapping gold provinces share accounting units so they are not
double counted. Upstream sources are BGS 1:625k, LiDAR, NMRW, GCR/RIG and cited
production anchors. See `docs/precious-metals.md`.

MCP precious tools: `precious_overview`, `precious_provinces`,
`precious_province`, `precious_for_site`, `precious_estimates`,
`precious_evidence`, `precious_clusters`, `precious_validation`. Resources:
`geocymru://precious/schema`, `geocymru://precious/provinces`,
`geocymru://precious/assumptions`.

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
    sites = _rows(con, "SELECT * FROM sites WHERE is_published ORDER BY site_id")
    links = _rows(
        con,
        """SELECT l.* FROM site_sources l
           JOIN sites s USING (site_id)
           WHERE s.is_published
           ORDER BY l.site_id, l.source_id""",
    )
    snapshots = _rows(con, "SELECT * FROM source_snapshots ORDER BY source_id")
    commodity_rows = _rows(
        con,
        """SELECT c.site_id, c.commodity FROM site_commodities c
           JOIN sites s USING (site_id)
           WHERE s.is_published ORDER BY c.site_id, c.commodity""",
    )
    commodities_by_site: dict[str, list[str]] = {}
    for row in commodity_rows:
        commodities_by_site.setdefault(row["site_id"], []).append(row["commodity"])

    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    sites_geojson = {
        "type": "FeatureCollection",
        "name": "geocymru_sites",
        "features": [_feature(row, commodities_by_site.get(row["site_id"], [])) for row in sites],
    }
    _write_json(WEB_DATA_DIR / "sites.geojson", sites_geojson)
    _write_json(
        WEB_DATA_DIR / "search-index.json",
        [
            {
                "i": row["site_id"],
                "n": row["canonical_name"],
                "a": row.get("aliases") or [],
                "t": row["site_type"],
                "c": commodities_by_site.get(row["site_id"], []),
                "r": row["region"],
                "y": row["first_year"],
                "lat": row["lat"],
                "lon": row["lon"],
                "s": row["n_sources"],
                "st": row["status"],
            }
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
    ):
        _export_table(name, files)

    for name in ("districts.geojson", "district_profiles.json"):
        source = NORMALIZED_DIR / name
        if source.exists():
            shutil.copy2(source, WEB_DATA_DIR / name)
            files.append(name)
    _write_json(WEB_DATA_DIR / "site_inference.json", _site_inference_json())
    history_counts = _publish_history(con, files)
    precious_counts = _publish_precious(con, files)
    con.close()

    for stale in ("hillshade.png", "hillshade.json"):
        (WEB_DATA_DIR / stale).unlink(missing_ok=True)
    tile_source = NORMALIZED_DIR / "hillshade_tiles"
    tile_dest = WEB_DATA_DIR / "hillshade_tiles"
    hillshade_stats = {"count": 0, "bytes": 0}
    if tile_source.exists():
        shutil.copytree(tile_source, tile_dest, dirs_exist_ok=True)
        for tile in tile_dest.glob("*/*/*.png"):
            hillshade_stats["count"] += 1
            hillshade_stats["bytes"] += tile.stat().st_size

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
        "hillshade_tiles": hillshade_stats,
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
            "licenses": [
                {
                    "name": "OGL-3.0",
                    "path": (
                        "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
                    ),
                },
                {
                    "name": "CC0-1.0",
                    "path": "https://creativecommons.org/publicdomain/zero/1.0/",
                },
                {
                    "name": "CC-BY-4.0",
                    "path": "https://creativecommons.org/licenses/by/4.0/",
                },
            ],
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
    }
