# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""MCP server exposing the local geocymru warehouse to AI agents.

Run with ``geocymru mcp`` (stdio). The SQL tool is deliberately narrow: one
read-only SELECT or WITH, no filesystem or extension access, and a hard row cap.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from functools import lru_cache
from typing import Literal, cast

import duckdb
import polars as pl
from shapely import wkt
from shapely.geometry import Point
from shapely.strtree import STRtree

from geocymru.geo import to_bng
from geocymru.history.quality import CITATION_ORDER_SQL
from geocymru.settings import NORMALIZED_DIR, WAREHOUSE_DIR, WEB_DATA_DIR

DB_PATH = WAREHOUSE_DIR / "geocymru.duckdb"
COLUMNS = (
    "site_id, canonical_name, site_type, status, commodities, lat, lon, "
    "easting, northing, first_year, last_year, region, geology_raw, "
    "confidence, n_sources"
)

_FORBIDDEN_SQL = re.compile(
    r"\b(attach|detach|copy|install|load|pragma|export|import|create|insert|"
    r"update|delete|drop|alter|truncate|read_csv|read_parquet|httpfs)\b",
    re.IGNORECASE,
)


def _connect() -> duckdb.DuckDBPyConnection:
    if not DB_PATH.exists():
        raise FileNotFoundError("geocymru warehouse missing; run `geocymru build`")
    return duckdb.connect(str(DB_PATH), read_only=True, config={"enable_external_access": False})


def _rows(sql: str, params: list[object] | None = None) -> list[dict]:
    con = _connect()
    try:
        cursor = con.execute(sql, params or [])
        columns = [item[0] for item in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    finally:
        con.close()


def _safe_sql(query: str) -> str:
    text = query.strip().rstrip(";").strip()
    if not text:
        raise ValueError("empty query")
    if ";" in text:
        raise ValueError("only a single statement is allowed")
    if not re.match(r"^(select|with)\b", text, re.IGNORECASE):
        raise ValueError("only SELECT and WITH queries are allowed")
    if _FORBIDDEN_SQL.search(text):
        raise ValueError("query contains a forbidden keyword")
    return f"SELECT * FROM ({text}) AS result LIMIT 1000"


def search_sites(query: str, limit: int = 20) -> list[dict]:
    """Find sites whose name, alias or region contains the query."""
    like = f"%{query}%"
    return _rows(
        f"""SELECT {COLUMNS} FROM sites
            WHERE canonical_name ILIKE ?
               OR array_to_string(aliases, ' ') ILIKE ?
               OR region ILIKE ?
            ORDER BY n_sources DESC, canonical_name
            LIMIT ?""",
        [like, like, like, min(max(limit, 1), 100)],
    )


def _inference_row(site_id: str) -> dict | None:
    rows = _rows("SELECT * FROM v_site_inference WHERE site_id = ?", [site_id])
    return rows[0] if rows else None


def get_site(site_id: str) -> dict:
    """Return one site with its source records and inferred model."""
    sites = _rows("SELECT * FROM sites WHERE site_id = ?", [site_id])
    if not sites:
        raise ValueError(f"no site {site_id!r}")
    site = sites[0]
    site["sources"] = _rows(
        """SELECT source_id, source_record_id, match_method, is_primary, licence_lane
           FROM site_sources WHERE site_id = ? ORDER BY is_primary DESC, source_id""",
        [site_id],
    )
    site["inference"] = _inference_row(site_id)
    try:
        site["history"] = site_history(site_id)
    except ValueError:
        site["history"] = []
    try:
        site["precious"] = precious_for_site(site_id)
    except ValueError:
        site["precious"] = None
    return site


def get_site_inference(site_id: str) -> dict:
    """Resources, host rock, underground model, surface evidence and district."""
    row = _inference_row(site_id)
    if row is None:
        raise ValueError(f"no inference for site {site_id!r}")
    return {
        "site_id": site_id,
        "canonical_name": row.get("canonical_name"),
        "district_id": row.get("district_id"),
        "district_name": row.get("district_name"),
        "access_type": row.get("access_type"),
        "depth_class": row.get("depth_class"),
        "depth_min_m": row.get("depth_min_m"),
        "depth_max_m": row.get("depth_max_m"),
        "style_id": row.get("style_id"),
        "landform": row.get("landform"),
        "surface_expression": row.get("surface_expression"),
        "host_period": row.get("host_period"),
        "host_lithology": row.get("host_lithology"),
        "host_system_match": row.get("host_system_match"),
        "elevation_m": row.get("elevation_m"),
        "slope_deg": row.get("slope_deg"),
        "confidence": row.get("inference_confidence"),
        "basis": row.get("inference_basis"),
        "commodities": _rows(
            """SELECT commodity, role, evidence_class, is_inferred, confidence, basis
               FROM site_commodities WHERE site_id = ?
               ORDER BY is_inferred, commodity""",
            [site_id],
        ),
        "host_rock": _rows(
            "SELECT * FROM site_geology WHERE site_id = ? ORDER BY role, confidence DESC",
            [site_id],
        ),
        "surface_features": _rows(
            """SELECT feature_type, name, url, distance_m, confidence
               FROM site_features WHERE site_id = ?
               ORDER BY distance_m""",
            [site_id],
        ),
    }


def commodity_evidence(
    commodity: str, stated_only: bool = True, min_confidence: float = 0.5
) -> list[dict]:
    """Sites with evidence for a commodity, with basis and confidence."""
    clause = "AND c.is_inferred = false" if stated_only else ""
    return _rows(
        f"""SELECT c.site_id, s.canonical_name, c.commodity, c.evidence_class,
                   c.role, c.confidence, c.basis, s.n_sources
            FROM site_commodities c JOIN sites s USING (site_id)
            WHERE c.commodity = ? AND c.confidence >= ? {clause}
            ORDER BY c.confidence DESC, s.n_sources DESC
            LIMIT 500""",
        [commodity.upper(), min_confidence],
    )


def list_districts() -> list[dict]:
    """Mining districts with site counts."""
    return _rows(
        """SELECT d.district_id, d.name, d.kind, d.area_km2, d.system_id,
                  d.citation, p.n_sites, p.confidence
           FROM districts d LEFT JOIN district_profiles p USING (district_id)
           ORDER BY p.n_sites DESC NULLS LAST"""
    )


def district_profile(district_id: str) -> dict:
    """Measured profile and inferred model for one district."""
    rows = _rows("SELECT * FROM district_profiles WHERE district_id = ?", [district_id])
    if not rows:
        raise ValueError(f"no district {district_id!r}")
    profile = rows[0]
    for key in (
        "commodities",
        "inferred_commodities",
        "styles",
        "access_mix",
        "depth_mix",
        "surface_mix",
    ):
        try:
            profile[key] = json.loads(profile[key] or "{}")
        except (TypeError, json.JSONDecodeError):
            profile[key] = {}
    return profile


def districts_near(lat: float, lon: float) -> list[dict]:
    """Districts whose approximate polygon contains the point."""
    from shapely import wkt as shapely_wkt
    from shapely.geometry import Point

    point = Point(lon, lat)
    matches = []
    for row in _rows("SELECT district_id, name, kind, system_id, geom_wkt FROM districts"):
        try:
            geometry = shapely_wkt.loads(row["geom_wkt"])
        except Exception:
            continue
        if geometry.contains(point):
            matches.append(
                {
                    "district_id": row["district_id"],
                    "name": row["name"],
                    "kind": row["kind"],
                    "system_id": row["system_id"],
                }
            )
    return matches


def inference_explain(site_id: str, field: str) -> dict:
    """Explain one inferred field: value, rule basis, confidence and model."""
    allowed = {
        "access_type",
        "depth_class",
        "style_id",
        "landform",
        "surface_expression",
        "host_period",
        "host_lithology",
        "host_source",
        "depth_min_m",
        "depth_max_m",
    }
    structure_fields = {
        "structure_id",
        "structure_name",
        "structure_role",
        "structure_strike_deg",
        "structure_linearity",
        "structure_fault_alignment",
        "structure_probe_count",
        "structure_probe_host_class",
        "structure_convergence",
        "structure_components",
    }
    if field not in allowed | structure_fields:
        raise ValueError(f"field must be one of {sorted(allowed | structure_fields)}")
    row = _inference_row(site_id)
    if row is None:
        raise ValueError(f"no inference for site {site_id!r}")
    is_structure = field in structure_fields
    return {
        "site_id": site_id,
        "field": field,
        "value": row.get(field),
        "basis": row.get("structure_basis" if is_structure else "inference_basis"),
        "confidence": row.get(
            "structure_confidence" if is_structure else "inference_confidence"
        ),
        "model_ref": row.get("model_ref"),
    }


def nearby(lat: float, lon: float, radius_km: float = 5.0) -> list[dict]:
    """Sites within ``radius_km`` of a WGS84 point, nearest first."""
    easting, northing = to_bng(lon, lat)
    radius_m = max(radius_km, 0.1) * 1000
    return _rows(
        f"""SELECT {COLUMNS},
                   sqrt(
                       (easting - ?) * (easting - ?)
                       + (northing - ?) * (northing - ?)
                   ) AS distance_m
            FROM sites
            WHERE easting BETWEEN ? AND ? AND northing BETWEEN ? AND ?
              AND sqrt((easting - ?) * (easting - ?) + (northing - ?) * (northing - ?)) <= ?
            ORDER BY distance_m
            LIMIT 200""",
        [
            easting,
            easting,
            northing,
            northing,
            easting - radius_m,
            easting + radius_m,
            northing - radius_m,
            northing + radius_m,
            easting,
            easting,
            northing,
            northing,
            radius_m,
        ],
    )


def sites_in_bbox(min_lon: float, min_lat: float, max_lon: float, max_lat: float) -> list[dict]:
    """Sites inside a WGS84 bounding box."""
    return _rows(
        f"""SELECT {COLUMNS} FROM sites
            WHERE lon BETWEEN ? AND ? AND lat BETWEEN ? AND ?
            ORDER BY n_sources DESC, canonical_name""",
        [min_lon, max_lon, min_lat, max_lat],
    )


def commodity_summary() -> list[dict]:
    """Count sites by commodity, most common first."""
    return _rows(
        """SELECT commodity, count(*) AS sites
           FROM (SELECT unnest(commodities) AS commodity FROM sites)
           GROUP BY commodity ORDER BY sites DESC"""
    )


def timeline(start_year: int, end_year: int) -> list[dict]:
    """Sites whose recorded working period overlaps the given years."""
    return _rows(
        f"""SELECT {COLUMNS} FROM sites
            WHERE first_year IS NOT NULL
              AND first_year <= ?
              AND coalesce(last_year, first_year) >= ?
            ORDER BY first_year, canonical_name""",
        [end_year, start_year],
    )


def _history_rows(sql: str, params: Sequence[object] | None = None) -> list[dict]:
    try:
        return _rows(sql, list(params) if params is not None else None)
    except duckdb.Error as error:
        if "history_" in str(error) or "site_history" in str(error):
            raise ValueError(
                "history tables missing; run `geocymru history` and `geocymru build`"
            ) from error
        raise


def _theme_id(value: str) -> str:
    return value if value.startswith("hist:theme:") else f"hist:theme:{value}"


def _history_node_row(node_id: str) -> dict:
    rows = _history_rows("SELECT * FROM history_nodes WHERE node_id = ?", [node_id])
    if not rows:
        raise ValueError(f"no history node {node_id!r}")
    return rows[0]


def history_search(query: str, kind: str | None = None, limit: int = 20) -> list[dict]:
    """Search history labels, aliases and descriptions."""
    limit = min(max(limit, 1), 100)
    clause = "AND kind = ?" if kind else ""
    params: list[object] = [f"%{query}%", f"%{query}%", f"%{query}%"]
    if kind:
        params.append(kind)
    params.append(limit)
    return _history_rows(
        f"""SELECT node_id, kind, label, description, date_start, date_end,
                   date_display, district_id, theme_subject, theme_lenses, region
            FROM history_nodes
            WHERE (label ILIKE ? OR array_to_string(aliases, ' ') ILIKE ?
                   OR description ILIKE ?) {clause}
            ORDER BY kind, label LIMIT ?""",
        params,
    )


def history_get(entity_id: str) -> dict:
    """Return one history node with citations and its immediate relations."""
    node = _history_node_row(entity_id)
    node["citations"] = _history_rows(
        f"""SELECT * FROM history_citations
           WHERE citation_id IN (
               SELECT unnest(citation_ids) FROM history_nodes WHERE node_id = ?
           ) ORDER BY {CITATION_ORDER_SQL}""",
        [entity_id],
    )
    node["outgoing"] = _history_rows(
        """SELECT e.*, n.label AS neighbour_label, n.kind AS neighbour_kind
           FROM history_edges e LEFT JOIN history_nodes n ON n.node_id = e.object_id
           WHERE e.subject_id = ? ORDER BY e.predicate, neighbour_label""",
        [entity_id],
    )
    node["incoming"] = _history_rows(
        """SELECT e.*, n.label AS neighbour_label, n.kind AS neighbour_kind
           FROM history_edges e LEFT JOIN history_nodes n ON n.node_id = e.subject_id
           WHERE e.object_id = ? ORDER BY e.predicate, neighbour_label""",
        [entity_id],
    )
    return node


def _history_edges_for(node_id: str) -> list[dict]:
    return _history_rows(
        """SELECT e.*, s.label AS subject_label, o.label AS object_label
           FROM history_edges e
           LEFT JOIN history_nodes s ON s.node_id = e.subject_id
           LEFT JOIN history_nodes o ON o.node_id = e.object_id
           WHERE e.subject_id = ? OR e.object_id = ?""",
        [node_id, node_id],
    )


def history_relations(
    entity_id: str,
    predicate: str | None = None,
    direction: str = "both",
    depth: int = 1,
) -> dict:
    """Traverse documented, thematic and structural relations from a node."""
    if direction not in {"in", "out", "both"}:
        raise ValueError("direction must be 'in', 'out' or 'both'")
    depth = min(max(depth, 1), 2)
    node_ids = {entity_id}
    edges: dict[str, dict] = {}
    frontier = {entity_id}
    for _ in range(depth):
        next_frontier: set[str] = set()
        for node_id in frontier:
            for edge in _history_edges_for(node_id):
                if predicate and edge["predicate"] != predicate:
                    continue
                if direction == "out" and edge["subject_id"] != node_id:
                    continue
                if direction == "in" and edge["object_id"] != node_id:
                    continue
                edges.setdefault(edge["edge_id"], edge)
                next_frontier.add(edge["subject_id"])
                next_frontier.add(edge["object_id"])
        frontier = next_frontier
        node_ids |= next_frontier
        if len(node_ids) > 200:
            break
    ids = sorted(node_ids)[:200]
    placeholders = ",".join("?" for _ in ids)
    nodes = _history_rows(
        f"SELECT * FROM history_nodes WHERE node_id IN ({placeholders}) ORDER BY node_id",
        ids,
    )
    return {"nodes": nodes, "edges": list(edges.values())}


def history_neighbourhood(entity_id: str, depth: int = 1, limit: int = 100) -> dict:
    """Ego graph around a history node, capped for agent use."""
    limit = min(max(limit, 1), 200)
    result = history_relations(entity_id, depth=depth)
    result["nodes"] = result["nodes"][:limit]
    result["edges"] = result["edges"][:limit]
    return result


def site_history(site_id: str) -> list[dict]:
    """Documented first, then thematic and context links for a site."""
    return _history_rows(
        """SELECT h.*, t.label AS theme_label, n.label AS entity_label,
                  n.kind AS entity_kind
           FROM site_history h
           LEFT JOIN history_nodes t ON t.node_id = h.theme_id
           LEFT JOIN history_nodes n ON n.node_id = h.entity_id
           WHERE h.site_id = ?
           ORDER BY h.link_basis = 'documented' DESC, h.confidence DESC,
                    theme_label, entity_label""",
        [site_id],
    )


def history_themes(subject: str | None = None, lens: str | None = None) -> list[dict]:
    """Curated history themes, optionally filtered by subject or lens."""
    clauses = ["kind = 'theme'"]
    params: list[object] = []
    if subject:
        clauses.append("theme_subject = ?")
        params.append(subject)
    if lens:
        clauses.append("list_contains(theme_lenses, ?)")
        params.append(lens)
    return _history_rows(
        f"""SELECT node_id, label, description, theme_subject, theme_lenses, region,
                   date_start, date_end, date_display, citation_ids
            FROM history_nodes WHERE {" AND ".join(clauses)}
            ORDER BY theme_subject, label""",
        params,
    )


def history_theme(theme_id: str) -> dict:
    """Theme summary, stops, documented sites and citations."""
    theme_id = _theme_id(theme_id)
    node = _history_node_row(theme_id)
    node["stops"] = _history_rows(
        "SELECT * FROM history_stops WHERE theme_id = ? ORDER BY stop_index",
        [theme_id],
    )
    node["site_links"] = site_history_for_theme(theme_id)
    node["citations"] = _history_rows(
        f"""SELECT * FROM history_citations
           WHERE citation_id IN (
               SELECT unnest(citation_ids) FROM history_nodes WHERE node_id = ?
               UNION
               SELECT unnest(citation_ids) FROM history_stops WHERE theme_id = ?
           ) ORDER BY {CITATION_ORDER_SQL}""",
        [theme_id, theme_id],
    )
    return node


def site_history_for_theme(theme_id: str) -> list[dict]:
    return _history_rows(
        """SELECT h.*, s.canonical_name
           FROM site_history h LEFT JOIN sites s USING (site_id)
           WHERE h.theme_id = ?
           ORDER BY h.link_basis = 'documented' DESC, h.confidence DESC,
                    s.canonical_name
           LIMIT 500""",
        [_theme_id(theme_id)],
    )


def history_timeline(start_year: int, end_year: int, theme_id: str | None = None) -> list[dict]:
    """History nodes whose dates overlap a year range."""
    clause = ""
    params: list[object] = [end_year, start_year]
    if theme_id:
        clause = """AND EXISTS (
            SELECT 1 FROM history_edges e
            WHERE e.predicate = 'in_theme' AND e.object_id = ?
              AND (e.subject_id = history_nodes.node_id)
        )"""
        params.append(_theme_id(theme_id))
    return _history_rows(
        f"""SELECT node_id, kind, label, description, date_start, date_end,
                   date_display, theme_subject, theme_lenses
            FROM history_nodes
            WHERE date_start IS NOT NULL
              AND date_start <= ?
              AND coalesce(date_end, date_start) >= ? {clause}
            ORDER BY date_start, label""",
        params,
    )


def history_citations(entity_id: str) -> list[dict]:
    """Citations attached to a history node or edge."""
    return _history_rows(
        f"""SELECT * FROM history_citations
           WHERE citation_id IN (
               SELECT unnest(citation_ids) FROM history_nodes WHERE node_id = ?
               UNION
               SELECT unnest(citation_ids) FROM history_edges WHERE edge_id = ?
           ) ORDER BY {CITATION_ORDER_SQL}""",
        [entity_id, entity_id],
    )


@lru_cache(maxsize=1)
def _bedrock():
    frame = pl.read_parquet(NORMALIZED_DIR / "geology_bedrock.parquet")
    geometries = [wkt.loads(value) for value in frame["wkt"]]
    properties = frame.drop("wkt").to_dicts()
    return STRtree(geometries), properties


def geology_at(lat: float, lon: float) -> dict:
    """BGS bedrock unit at a WGS84 point."""
    tree, properties = _bedrock()
    point = Point(lon, lat)
    hits = tree.query(point)
    for index in hits:
        if properties[index].get("PERIOD"):
            match = dict(properties[int(index)])
            match.pop("min_lon", None)
            match.pop("min_lat", None)
            match.pop("max_lon", None)
            match.pop("max_lat", None)
            return match
    raise ValueError("no bedrock unit found at that point")


def sources_for_site(site_id: str) -> list[dict]:
    """Source records behind a site."""
    return _rows(
        """SELECT source_id, source_record_id, is_primary, licence_lane
           FROM site_sources WHERE site_id = ? ORDER BY is_primary DESC""",
        [site_id],
    )


def sql_query(query: str) -> list[dict]:
    """Run a guarded, read-only SQL query against the warehouse."""
    return _rows(_safe_sql(query))


def _datapackage() -> str:
    path = WEB_DATA_DIR / "datapackage.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _licences() -> str:
    path = WEB_DATA_DIR / "licences.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _precious_rows(sql: str, params: Sequence[object] | None = None) -> list[dict]:
    try:
        return _rows(sql, list(params) if params is not None else None)
    except duckdb.Error as error:
        if "precious_" in str(error) or "v_site_precious" in str(error):
            raise ValueError(
                "precious tables missing; run `geocymru precious` and `geocymru build`"
            ) from error
        raise


def precious_overview() -> dict:
    """Counts, method and caveats for the gold/silver screening and accounting layers."""
    counts = {}
    for table in (
        "precious_reporting_units",
        "precious_tracts",
        "precious_grid",
        "precious_estimates",
    ):
        counts[table] = _precious_rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]
    return {
        "counts": counts,
        "method": "geology-only screening tracts; reconciled unit production records",
        "caveats": [
            "Tracts are screening judgements, not resource estimates.",
            "Production is modelled historical output, not remaining resources.",
            "Reporting units do not carry independent totals; parent records do.",
            "Capture is descriptive and may be marked uncalibrated.",
        ],
    }


def precious_units(parent: str | None = None, commodity: str | None = None) -> list[dict]:
    """List documented reporting units."""
    clauses: list[str] = []
    params: list[object] = []
    if parent:
        clauses.append("parent_region = ?")
        params.append(parent)
    if commodity:
        clauses.append("commodity = ?")
        params.append(commodity.upper())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _precious_rows(
        f"""SELECT unit_id, name, parent_region, commodity, deposit_model,
                   boundary_source, source_feature_id, boundary_basis, priority,
                   area_km2, citation_ids, notes
            FROM precious_reporting_units {where}
            ORDER BY parent_region, name""",
        params,
    )


def precious_provinces(model: str | None = None, commodity: str | None = None) -> list[dict]:
    """Compatibility alias for the documented reporting units."""
    if model:
        return [row for row in precious_units(commodity=commodity) if row["deposit_model"] == model]
    return precious_units(commodity=commodity)


def precious_unit(unit_id: str) -> dict:
    """One reporting unit with its estimates and cited anchors."""
    unit_id = unit_id if unit_id.startswith("unit:") else f"unit:{unit_id}"
    rows = _precious_rows("SELECT * FROM precious_reporting_units WHERE unit_id = ?", [unit_id])
    if not rows:
        raise ValueError(f"no reporting unit {unit_id!r}")
    unit = rows[0]
    unit["estimates"] = _precious_rows(
        """SELECT * FROM precious_estimates
           WHERE unit_id = ? OR parent_record_id = (
               SELECT parent_record_id FROM precious_estimates
               WHERE unit_id = ? AND scope = 'unit' LIMIT 1
           )
           ORDER BY scope, p50_oz DESC""",
        [unit_id, unit_id],
    )
    unit["anchors"] = _precious_rows(
        "SELECT * FROM precious_site_anchors WHERE unit_id = ? ORDER BY recorded_oz DESC",
        [unit_id],
    )
    unit["tracts"] = _precious_rows(
        """SELECT tract_id, layer, model_id, label, area_km2, threshold,
                  capture, area_share, lift, control_capture, calibration_status,
                  depth_class, citation_ids
           FROM precious_tracts
           WHERE label ILIKE ? OR label ILIKE ?
           ORDER BY layer, model_id, area_km2 DESC""",
        [f"%{unit['name']}%", "%unnamed%"],
    )
    return unit


def precious_region(region_id: str) -> dict:
    """A parent region with its reporting units; it carries no independent total."""
    rows = _precious_rows("SELECT * FROM precious_regions WHERE region_id = ?", [region_id])
    if not rows:
        raise ValueError(f"no parent region {region_id!r}")
    region = rows[0]
    region["units"] = precious_units(parent=region_id)
    region["estimates"] = _precious_rows(
        "SELECT * FROM precious_estimates WHERE region_id = ? ORDER BY commodity, p50_oz DESC",
        [region_id],
    )
    region["note"] = (
        "Parent region groups units for display and history. It carries no "
        "independent production total; use the unit or parent-record estimates."
    )
    return region


def precious_province(province_id: str) -> dict:
    """Compatibility alias for a reporting unit or parent region."""
    if province_id.startswith("prov:"):
        legacy = {
            "prov:dolgellau-gold-belt": "unit:harlech-gold",
            "prov:coed-y-brenin": "unit:harlech-gold",
            "prov:harlech-dome": "unit:harlech-gold",
            "prov:halkyn-minera": "unit:ne-wales",
            "prov:anglesey-parys": "unit:parys",
            "prov:dolaucothi": "unit:dolaucothi",
            "prov:great-orme": "unit:great-orme",
            "prov:llangynog": "unit:llangynog",
            "prov:llanrwst": "unit:llanrwst",
            "prov:north-east-wales": "unit:ne-wales",
        }
        regions = {
            "prov:central-wales": "central-wales",
            "prov:mid-wales": "central-wales",
            "prov:snowdonia": "snowdonia",
            "prov:west-wales": "west-wales",
        }
        if province_id in regions:
            return precious_region(regions[province_id])
        province_id = legacy.get(province_id, province_id)
    return precious_unit(province_id)


def precious_tracts(
    layer: str | None = None,
    model: str | None = None,
    min_capture: float | None = None,
) -> list[dict]:
    """List screening tracts."""
    clauses: list[str] = []
    params: list[object] = []
    if layer:
        if layer not in {"geology", "brownfield"}:
            raise ValueError("layer must be geology or brownfield")
        clauses.append("layer = ?")
        params.append(layer)
    if model:
        clauses.append("model_id = ?")
        params.append(model)
    if min_capture is not None:
        clauses.append("capture >= ?")
        params.append(min_capture)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _precious_rows(
        f"""SELECT tract_id, layer, model_id, label, area_km2, threshold,
                   capture, area_share, lift, control_capture, discrimination,
                   calibration_status, mean_score, depth_class, citation_ids
            FROM precious_tracts {where}
            ORDER BY layer, model_id, area_km2 DESC""",
        params,
    )


def precious_tract(tract_id: str) -> dict:
    rows = _precious_rows("SELECT * FROM precious_tracts WHERE tract_id = ?", [tract_id])
    if not rows:
        raise ValueError(f"no tract {tract_id!r}")
    return rows[0]


def precious_for_site(site_id: str) -> dict | None:
    """Reporting unit and modelled output for one site."""
    rows = _precious_rows("SELECT * FROM v_site_precious WHERE site_id = ?", [site_id])
    if not rows:
        return None
    return rows[0]


def precious_estimates(
    unit_id: str | None = None,
    commodity: str | None = None,
) -> list[dict]:
    """Reconciled production estimates by unit, parent record and unallocated residual."""
    clauses: list[str] = []
    params: list[object] = []
    if unit_id:
        unit_id = unit_id if unit_id.startswith("unit:") else f"unit:{unit_id}"
        clauses.append(
            "(unit_id = ? OR parent_record_id = "
            "(SELECT parent_record_id FROM precious_estimates "
            "WHERE unit_id = ? LIMIT 1))"
        )
        params.extend([unit_id, unit_id])
    if commodity:
        clauses.append("commodity = ?")
        params.append(commodity.upper())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _precious_rows(
        f"""SELECT estimate_id, scope, unit_id, parent_record_id, region_id,
                   commodity, tier, recorded_oz, p10_oz, p50_oz, p90_oz,
                   mean_oz, n_draws, prior_only, allocation_share, unallocated,
                   anchors, assumptions, confidence, citation_ids, basis
            FROM precious_estimates {where}
            ORDER BY unit_id, scope, p50_oz DESC LIMIT 1000""",
        params,
    )


def precious_evidence(unit_id: str) -> dict:
    """Cited anchors, estimates and screening tracts for one reporting unit."""
    unit = precious_unit(unit_id)
    return {
        "unit_id": unit_id,
        "anchors": unit.get("anchors", []),
        "estimates": unit.get("estimates", []),
        "tracts": unit.get("tracts", []),
        "notes": unit.get("notes", ""),
    }


def precious_clusters(unit_id: str | None = None) -> list[dict]:
    """Compatibility placeholder; sparsity clusters are not yet published."""
    del unit_id
    return []


def precious_validation() -> list[dict]:
    return _precious_rows("SELECT * FROM precious_validation ORDER BY unit_id")


def _has_table(name: str) -> bool:
    try:
        row = _connect().execute(
            "SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [name]
        ).fetchone()
    except duckdb.Error:
        return False
    return bool(row and row[0])


def tenure_for_site(site_id: str) -> dict:
    """Stewardship summary for one published site."""
    if not _has_table("v_site_tenure"):
        raise ValueError("tenure graph not built; run `geocymru tenure`")
    rows = _rows("SELECT * FROM v_site_tenure WHERE site_id = ?", [site_id])
    if not rows:
        raise ValueError(f"no stewardship record for site {site_id!r}")
    summary = rows[0]
    asset = tenure_asset(summary["asset_id"]) if summary.get("asset_id") else None
    return {"site_id": site_id, "summary": summary, "asset": asset}


def tenure_asset(asset_id: str) -> dict:
    """One mining asset with rights, permits, status history and filings."""
    if not _has_table("tenure_assets"):
        raise ValueError("tenure graph not built; run `geocymru tenure`")
    rows = _rows("SELECT * FROM tenure_assets WHERE id = ?", [asset_id])
    if not rows:
        raise ValueError(f"no asset {asset_id!r}")
    asset = rows[0]
    return {
        "asset": asset,
        "rights": _rows(
            "SELECT * FROM tenure_rights WHERE asset_id = ? ORDER BY id", [asset_id]
        ),
        "permits": _rows(
            "SELECT * FROM tenure_permits WHERE asset_id = ? ORDER BY id", [asset_id]
        ),
        "status": _rows(
            "SELECT * FROM tenure_status_current WHERE asset_id = ? ORDER BY dimension",
            [asset_id],
        ),
        "status_history": _rows(
            "SELECT * FROM tenure_status_events WHERE asset_id = ? "
            "ORDER BY dimension, event_from_year",
            [asset_id],
        ),
        "filings": _rows(
            "SELECT * FROM tenure_filings WHERE list_contains(asset_ids, ?) "
            "ORDER BY filed_at, id",
            [asset_id],
        ),
    }


def tenure_organisation(org_id: str) -> dict:
    """One organisation with its operated assets, held rights and filings."""
    if not _has_table("tenure_organisations"):
        raise ValueError("tenure graph not built; run `geocymru tenure`")
    rows = _rows("SELECT * FROM tenure_organisations WHERE id = ?", [org_id])
    if not rows:
        raise ValueError(f"no organisation {org_id!r}")
    asset_ids = {
        row["asset_id"]
        for row in _rows(
            "SELECT asset_id FROM tenure_rights WHERE holder_org_id = ?", [org_id]
        )
    } | {
        row["id"]
        for row in _rows(
            "SELECT id FROM tenure_assets WHERE operator_id = ?", [org_id]
        )
    }
    assets = [
        row
        for asset_id in sorted(asset_ids)
        for row in _rows("SELECT * FROM tenure_assets WHERE id = ?", [asset_id])
    ]
    return {
        "organisation": rows[0],
        "assets": assets,
        "filings": _rows(
            "SELECT * FROM tenure_filings WHERE org_id = ? ORDER BY filed_at, id",
            [org_id],
        ),
    }


def tenure_status(
    asset_id: str | None = None,
    status: str | None = None,
    as_of: str | None = None,
) -> list[dict]:
    """Current or last-recorded status, with conflicts and staleness."""
    if not _has_table("tenure_status_current"):
        return []
    clauses: list[str] = []
    params: list[object] = []
    if asset_id:
        clauses.append("c.asset_id = ?")
        params.append(asset_id)
    if status:
        clauses.append("c.status = ?")
        params.append(status)
    if as_of:
        clauses.append("c.as_of = ?")
        params.append(as_of)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _rows(
        f"""SELECT c.*, a.label AS asset_label
            FROM tenure_status_current c
            LEFT JOIN tenure_assets a ON a.id = c.asset_id
            {where}
            ORDER BY c.asset_id, c.dimension""",
        params,
    )


def tenure_rights(
    asset_id: str | None = None,
    mineral: str | None = None,
    holder_id: str | None = None,
) -> list[dict]:
    """Displayable rights, optionally filtered by asset, mineral or holder."""
    if not _has_table("tenure_rights"):
        return []
    clauses: list[str] = []
    params: list[object] = []
    if asset_id:
        clauses.append("asset_id = ?")
        params.append(asset_id)
    if mineral:
        clauses.append("list_contains(minerals, ?)")
        params.append(mineral.upper())
    if holder_id:
        clauses.append("holder_org_id = ?")
        params.append(holder_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _rows(f"SELECT * FROM tenure_rights {where} ORDER BY asset_id, id", params)


def tenure_search(query: str, limit: int = 20) -> list[dict]:
    """Search displayable organisations and assets by label or alias."""
    if not _has_table("tenure_assets"):
        return []
    like = f"%{query}%"
    rows = _rows(
        """SELECT 'asset' AS kind, id, label, asset_type AS detail
           FROM tenure_assets
           WHERE label ILIKE ?
           ORDER BY label LIMIT ?""",
        [like, min(max(limit, 1), 100)],
    )
    rows.extend(
        _rows(
            """SELECT 'organisation' AS kind, id, label, kind AS detail
               FROM tenure_organisations
               WHERE label ILIKE ? OR array_to_string(aliases, ' ') ILIKE ?
               ORDER BY label LIMIT ?""",
            [like, like, min(max(limit, 1), 100)],
        )
    )
    return rows[: min(max(limit, 1), 100)]


def tenure_snapshot_info(source: str | None = None) -> list[dict]:
    """Snapshot provenance recorded by the tenure refresh, if any."""
    if not _has_table("source_snapshots"):
        return []
    if source:
        return _rows(
            "SELECT * FROM source_snapshots WHERE source_id = ? ORDER BY fetched_at",
            [source],
        )
    return _rows("SELECT * FROM source_snapshots ORDER BY source_id, fetched_at")


def corpus_search(query: str, work_id: str | None = None, limit: int = 20) -> list[dict]:
    """Search indexed OCR passages; returns locators and licence metadata."""
    if not _has_table("corpus_passages"):
        return []
    like = f"%{query.casefold()}%"
    clauses = ["p.text_norm LIKE ?"]
    params: list[object] = [like]
    if work_id:
        clauses.append("p.work_id = ?")
        params.append(work_id)
    params.append(min(max(limit, 1), 100))
    return _rows(
        f"""SELECT p.passage_id, p.work_id, w.title, p.locator,
                   substr(p.text, 1, 400) AS snippet, p.citation_id,
                   w.licence, w.source_url, w.attribution
            FROM corpus_passages p
            LEFT JOIN corpus_works w ON w.work_id = p.work_id
            WHERE {' AND '.join(clauses)}
            ORDER BY p.work_id, p.page_no, p.para_no
            LIMIT ?""",
        params,
    )


def corpus_passage(passage_id: str) -> dict:
    """One OCR passage with work metadata, locator and licence."""
    if not _has_table("corpus_passages"):
        raise ValueError("corpus index not built; run `geocymru corpus-index`")
    rows = _rows(
        """SELECT p.*, w.title, w.authors, w.year, w.publisher, w.licence,
                  w.licence_url, w.source_url, w.attribution
           FROM corpus_passages p
           LEFT JOIN corpus_works w ON w.work_id = p.work_id
           WHERE p.passage_id = ?""",
        [passage_id],
    )
    if not rows:
        raise ValueError(f"no passage {passage_id!r}")
    return rows[0]


def corpus_work(work_id: str) -> dict:
    """Bibliographic record, rights and index coverage for one work."""
    if not _has_table("corpus_works"):
        raise ValueError("corpus index not built; run `geocymru corpus-index`")
    rows = _rows("SELECT * FROM corpus_works WHERE work_id = ?", [work_id])
    if not rows:
        raise ValueError(f"no corpus work {work_id!r}")
    work = rows[0]
    work["passages"] = _rows(
        "SELECT passage_id, page_no, locator, n_chars FROM corpus_passages "
        "WHERE work_id = ? ORDER BY passage_id",
        [work_id],
    )
    return work


def corpus_citations(citation_id: str) -> list[dict]:
    """Passages attached to one bibliography citation."""
    if not _has_table("corpus_passages"):
        return []
    return _rows(
        "SELECT * FROM corpus_passages WHERE citation_id = ? ORDER BY passage_id",
        [citation_id],
    )


def _corpus_schema() -> str:
    return """# GeoCymru source corpus schema

Only public-domain, OGL, CC0, CC BY and CC BY-SA works are fetched and indexed.
In-copyright works remain bibliography entries and are never downloaded.

Work ids are work:<slug>; passage ids are work:<slug>:p<page>:<para>. A passage
carries the original OCR text, a normalised search text, a page locator, the
citation id and the work's licence. OCR is not a factual authority: facts remain
human-curated with a work id and page locator.

Corpus tools: corpus_search, corpus_passage, corpus_work, corpus_citations.
"""


def _corpus_works_resource() -> str:
    path = WEB_DATA_DIR / "corpus" / "works.json"
    return path.read_text(encoding="utf-8") if path.exists() else "[]"


def _corpus_rights_resource() -> str:
    path = WEB_DATA_DIR / "corpus" / "rights.json"
    return path.read_text(encoding="utf-8") if path.exists() else "[]"


def _tenure_schema() -> str:
    return """# GeoCymru tenure and stewardship schema

This is not a mineral-ownership register. It records cited, dated assertions:
who holds a right, which regulator permits a site, and what the site is doing.

Organisations: tenure:org:<slug>. Assets group one or more wls: sites:
tenure:asset:<slug>. Rights: tenure:right:<slug>. Permits:
tenure:permit:<slug>. Status events: tenure:event:<asset>:<date>:<seq>.
Filings: tenure:filing:<source>:<id>. Snapshots: snap:<source>:<time>:<sha12>.

Right kinds: crown_mines_royal, mra_coal_vesting, freehold_minerals, lease,
option, exploration_licence, mining_licence, coal_licence, unknown. A licence
or option is never ownership. Crown Mines Royal covers gold and silver and
grants no land access. MRA vesting covers unworked coal only.

Status dimensions: operational (producing, development, care_and_maintenance,
mothballed, dormant_with_support, closed, restoration, unknown), regulatory
(permit_active, permit_surrendered, permit_expired, remediation, unknown), use
(heritage_attraction, museum, power_station, visitor_attraction, none, unknown).
Evidence rank: statutory > regulator > operator_disclosure >
independent_site_list > press. Same-rank disagreement resolves to unknown plus
a conflict row. A stale event is labelled "last recorded", never present tense.

Display gate: facts need stated/observed evidence, confidence >= 0.9, a tier-1/2
citation, an as_of date and no conflict. Individual proprietors, officers and
PSCs are never published. Permits and operating companies do not establish
mineral ownership.
"""


def _tenure_display_policy() -> str:
    path = WEB_DATA_DIR / "tenure" / "coverage.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _tenure_index() -> str:
    path = WEB_DATA_DIR / "tenure" / "index.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _precious_schema() -> str:
    return """# GeoCymru gold/silver prospectivity schema

Three separate entities:
- unit:<slug>  non-overlapping reporting units for site assignment and shares;
               a unit carries no independent production total.
- tract:<...>  geology-only screening tracts, plus a separate brownfield layer.
- rec:<slug>   documented accounting records; parent records hold totals.

Scopes: unit, parent_record, unallocated, scenario.
interval: 80% credible interval (P10-P90) around modelled historical output.
`recorded_oz` is a floor, not a total. `prior_only` means no cited production
anchor. Au and Ag are separate ledgers and are never summed. All outputs are
screening estimates, not reserves, resources, grades or investment advice.
"""


def _precious_index_resource() -> str:
    path = WEB_DATA_DIR / "precious" / "index.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _precious_units_resource() -> str:
    path = WEB_DATA_DIR / "precious" / "units.geojson"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _precious_assumptions_resource() -> str:
    path = WEB_DATA_DIR / "precious" / "assumptions.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _history_schema() -> str:
    return """# GeoCymru history graph schema

Node kinds: site, district, commodity, theme, person, organisation, event,
artefact, place, province. Site ids are the existing wls:... ids. History nodes use
hist:<kind>:<slug>; districts use district:<id>; commodities use commodity:<CODE>.

Themes carry a subject (Copper, Gold, Lead, zinc and silver, Coal, Slate,
Iron and steel, Industrial minerals, Cross-cutting) and one or more lenses
(resource, place, period, money, labour, transport, environment, science, law).

Predicates: located_in, has_resource, in_theme, operated, managed, owned,
founded, worked_at, issued, minted_at, minted_by, depicts, commemorates,
occurred_at, involved, produced, supplied, part_of, associated_with,
preceded_by, succeeded_by.

evidence_class: stated | observed | inferred | curated.
link_basis: documented (cited) | thematic (rule-based, inferred, confidence
<= 0.85) | structural (district context, not a site-level historical claim).
citation tier: 1 foundational (national surveys, statutory records, scholarly
syntheses), 2 specialist (peer-reviewed/technical studies, catalogues), 3
general reference (encyclopedia/news/tourism; supporting only). citation scope:
national | regional | site. Citations are ordered tier, then scope, then year.
Curated prose is project-authored synthesis with citations. No Wikipedia article
text, no coal-tip geometry, and no Mindat bulk data are published.
"""


def _history_themes_resource() -> str:
    path = WEB_DATA_DIR / "history" / "index.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _history_citations_resource() -> str:
    path = WEB_DATA_DIR / "history" / "citations.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


CLUSTER_COLUMNS = (
    "cluster_id, name, district_id, n_anchors, n_sites, n_quarry_probes, "
    "dominant_commodity, commodities, host_period, host_coherence, "
    "probe_fraction, centroid_lon, centroid_lat, length_km, width_km, "
    "aspect, strike_deg, linearity, fault_alignment, fault_distance_m, "
    "valley_share, confidence, trend_confidence, basis"
)


def mine_clusters(
    near_lon: float | None = None,
    near_lat: float | None = None,
    radius_km: float = 50.0,
) -> list[dict]:
    """Interpreted structural clusters, optionally nearest to a WGS84 point."""
    if near_lon is None or near_lat is None:
        return _rows(
            f"SELECT {CLUSTER_COLUMNS} FROM mine_clusters "
            "ORDER BY n_anchors DESC, cluster_id LIMIT 200"
        )
    easting, northing = to_bng(near_lon, near_lat)
    radius_m = max(radius_km, 0.1) * 1000
    return _rows(
        f"""SELECT {CLUSTER_COLUMNS},
                   sqrt(
                       (east_m - ?) * (east_m - ?)
                       + (north_m - ?) * (north_m - ?)
                   ) AS distance_m
            FROM mine_clusters
            WHERE sqrt(
                (east_m - ?) * (east_m - ?) + (north_m - ?) * (north_m - ?)
            ) <= ?
            ORDER BY distance_m LIMIT 100""",
        [
            easting, easting, northing, northing,
            easting, easting, northing, northing, radius_m,
        ],
    )


def mine_cluster(cluster_id: str) -> dict:
    """One structural cluster with its member sites and quarry associations."""
    clusters = _rows(
        f"SELECT {CLUSTER_COLUMNS}, geom_wkt, hull_wkt FROM mine_clusters "
        "WHERE cluster_id = ?",
        [cluster_id],
    )
    if not clusters:
        raise ValueError(f"no cluster {cluster_id!r}")
    members = _rows(
        """SELECT ss.site_id, s.canonical_name, ss.role, ss.strike_deg,
                  ss.linearity, ss.distance_to_axis_m, ss.along_axis_km,
                  ss.probe_count, ss.probe_host_class, ss.convergence_score,
                  ss.convergence_components, ss.basis, ss.confidence
           FROM site_structure ss
           LEFT JOIN sites s USING (site_id)
           WHERE ss.cluster_id = ?
           ORDER BY ss.role, ss.site_id""",
        [cluster_id],
    )
    associations = _rows(
        """SELECT a.* FROM site_associations a
           JOIN site_structure ss USING (site_id)
           WHERE ss.cluster_id = ?
           ORDER BY a.site_id, a.confidence DESC""",
        [cluster_id],
    )
    return {
        "cluster": clusters[0],
        "members": members,
        "associations": associations,
    }


def build_server():
    from mcp.server.mcpserver import MCPServer

    server = MCPServer("geocymru")
    for tool in (
        search_sites,
        get_site,
        get_site_inference,
        commodity_evidence,
        list_districts,
        district_profile,
        districts_near,
        inference_explain,
        mine_clusters,
        mine_cluster,
        nearby,
        sites_in_bbox,
        commodity_summary,
        timeline,
        precious_overview,
        precious_units,
        precious_unit,
        precious_tracts,
        precious_tract,
        precious_provinces,
        precious_province,
        precious_for_site,
        precious_estimates,
        precious_evidence,
        precious_clusters,
        precious_validation,
        history_search,
        history_get,
        history_relations,
        history_neighbourhood,
        site_history,
        history_themes,
        history_theme,
        history_timeline,
        history_citations,
        tenure_for_site,
        tenure_asset,
        tenure_organisation,
        tenure_status,
        tenure_rights,
        tenure_search,
        tenure_snapshot_info,
        corpus_search,
        corpus_passage,
        corpus_work,
        corpus_citations,
        geology_at,
        sources_for_site,
        sql_query,
    ):
        server.tool()(tool)
    server.resource("geocymru://datapackage")(_datapackage)
    server.resource("geocymru://sources")(_licences)
    server.resource("geocymru://history/schema")(_history_schema)
    server.resource("geocymru://history/themes")(_history_themes_resource)
    server.resource("geocymru://history/citations")(_history_citations_resource)
    server.resource("geocymru://precious/schema")(_precious_schema)
    server.resource("geocymru://precious/units")(_precious_units_resource)
    server.resource("geocymru://precious/provinces")(_precious_index_resource)
    server.resource("geocymru://precious/assumptions")(_precious_assumptions_resource)
    server.resource("geocymru://tenure/schema")(_tenure_schema)
    server.resource("geocymru://tenure/display-policy")(_tenure_display_policy)
    server.resource("geocymru://tenure/index")(_tenure_index)
    server.resource("geocymru://corpus/schema")(_corpus_schema)
    server.resource("geocymru://corpus/works")(_corpus_works_resource)
    server.resource("geocymru://corpus/rights")(_corpus_rights_resource)
    return server


def main(transport: str = "stdio") -> None:
    allowed = cast(Literal["stdio", "sse", "streamable-http"], transport)
    build_server().run(transport=allowed)


if __name__ == "__main__":
    main()
