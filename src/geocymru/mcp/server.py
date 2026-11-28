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
        "depth_min_m",
        "depth_max_m",
    }
    if field not in allowed:
        raise ValueError(f"field must be one of {sorted(allowed)}")
    row = _inference_row(site_id)
    if row is None:
        raise ValueError(f"no inference for site {site_id!r}")
    return {
        "site_id": site_id,
        "field": field,
        "value": row.get(field),
        "basis": row.get("inference_basis"),
        "confidence": row.get("inference_confidence"),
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
                   date_display, district_id, theme_kind, theme_group, region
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
        """SELECT * FROM history_citations
           WHERE citation_id IN (
               SELECT unnest(citation_ids) FROM history_nodes WHERE node_id = ?
           ) ORDER BY citation_id""",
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


def history_themes(kind: str | None = None, group: str | None = None) -> list[dict]:
    """Curated history themes, optionally filtered by kind or group."""
    clauses = ["kind = 'theme'"]
    params: list[object] = []
    if kind:
        clauses.append("theme_kind = ?")
        params.append(kind)
    if group:
        clauses.append("theme_group = ?")
        params.append(group)
    return _history_rows(
        f"""SELECT node_id, label, description, theme_kind, theme_group, region,
                   date_start, date_end, date_display, citation_ids
            FROM history_nodes WHERE {" AND ".join(clauses)}
            ORDER BY theme_group, label""",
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
        """SELECT * FROM history_citations
           WHERE citation_id IN (
               SELECT unnest(citation_ids) FROM history_nodes WHERE node_id = ?
               UNION
               SELECT unnest(citation_ids) FROM history_stops WHERE theme_id = ?
           ) ORDER BY citation_id""",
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
                   date_display, theme_kind, theme_group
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
        """SELECT * FROM history_citations
           WHERE citation_id IN (
               SELECT unnest(citation_ids) FROM history_nodes WHERE node_id = ?
               UNION
               SELECT unnest(citation_ids) FROM history_edges WHERE edge_id = ?
           ) ORDER BY citation_id""",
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
    """Counts, method and caveats for the gold/silver prospectivity layer."""
    counts = {}
    for table in (
        "precious_provinces",
        "precious_fairways",
        "precious_clusters",
        "precious_indicators",
        "precious_estimates",
    ):
        counts[table] = _precious_rows(f"SELECT count(*) AS n FROM {table}")[0]["n"]
    return {
        "counts": counts,
        "method": "evidence-weighted prospectivity; Bayesian historical production",
        "caveats": [
            "Prospectivity is a screening judgement, not a resource estimate.",
            "Modelled production is historical output, not remaining resources.",
            "80% credible intervals; prior-only rows are not measurements.",
        ],
        "tools": [
            "precious_provinces",
            "precious_province",
            "precious_for_site",
            "precious_estimates",
            "precious_evidence",
            "precious_clusters",
            "precious_validation",
        ],
    }


def precious_provinces(model: str | None = None, commodity: str | None = None) -> list[dict]:
    """List gold/silver prospectivity provinces."""
    clauses: list[str] = []
    params: list[object] = []
    if model:
        clauses.append("deposit_model = ?")
        params.append(model)
    if commodity:
        clauses.append("targets ILIKE ?")
        params.append(f"%{commodity.upper()}%")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _precious_rows(
        f"""SELECT province_id, name, deposit_model, targets, accounting_unit,
                   n_candidate_sites, n_known_au, n_known_ag, favourability,
                   evidence_completeness, confidence, confidence_band,
                   reporting_bias, crown_interest, area_km2
            FROM precious_provinces {where}
            ORDER BY confidence DESC, name""",
        params,
    )


def precious_province(province_id: str) -> dict:
    """Full prospectivity record for one province."""
    province_id = province_id if province_id.startswith("prov:") else f"prov:{province_id}"
    rows = _precious_rows("SELECT * FROM precious_provinces WHERE province_id = ?", [province_id])
    if not rows:
        raise ValueError(f"no precious province {province_id!r}")
    province = rows[0]
    province["evidence"] = _precious_rows(
        "SELECT * FROM precious_evidence WHERE province_id = ? ORDER BY weight DESC",
        [province_id],
    )
    province["panel"] = _precious_rows(
        "SELECT * FROM precious_panel WHERE province_id = ? ORDER BY vote DESC",
        [province_id],
    )
    province["estimates"] = _precious_rows(
        """SELECT * FROM precious_estimates
           WHERE province_id = ? OR (scope = 'accounting_unit' AND accounting_unit = ?)
           ORDER BY scope, p50_oz DESC""",
        [province_id, province["accounting_unit"]],
    )
    province["clusters"] = _precious_rows(
        "SELECT * FROM precious_clusters WHERE province_id = ?", [province_id]
    )
    province["indicators"] = _precious_rows(
        "SELECT * FROM precious_indicators WHERE province_id = ?", [province_id]
    )
    province["fairways"] = _precious_rows(
        "SELECT * FROM precious_fairways WHERE province_id = ?", [province_id]
    )
    province["known_sites"] = _precious_rows(
        """SELECT l.site_id, s.canonical_name, l.role, l.target_commodity,
                  l.confidence, l.note
           FROM precious_site_links l
           JOIN sites s USING (site_id)
           WHERE l.province_id = ? AND l.role LIKE 'known%'
           ORDER BY s.canonical_name""",
        [province_id],
    )
    return province


def precious_for_site(site_id: str) -> dict | None:
    """Province link and modelled output for one site."""
    rows = _precious_rows("""SELECT * FROM v_site_precious WHERE site_id = ?""", [site_id])
    if not rows:
        return None
    row = rows[0]
    return {
        "site_id": row["site_id"],
        "province_id": row["province_id"],
        "province_name": row["province_name"],
        "deposit_model": row["deposit_model"],
        "role": row["role"],
        "commodity": row["commodity"],
        "estimate_kind": row["estimate_kind"],
        "total_tier": row["total_tier"],
        "recorded_oz": row["recorded_oz"],
        "p10_oz": row["p10_oz"],
        "p50_oz": row["p50_oz"],
        "p90_oz": row["p90_oz"],
        "prior_only": row["prior_only"],
        "link_confidence": row["link_confidence"],
    }


def precious_estimates(
    province_id: str | None = None,
    commodity: str | None = None,
    min_p50: float | None = None,
    scope: str | None = None,
) -> list[dict]:
    """Modelled historical output with intervals."""
    clauses: list[str] = []
    params: list[object] = []
    if province_id:
        province_id = province_id if province_id.startswith("prov:") else f"prov:{province_id}"
        clauses.append(
            "(province_id = ? OR accounting_unit = "
            "(SELECT accounting_unit FROM precious_provinces WHERE province_id = ?))"
        )
        params.extend([province_id, province_id])
    if commodity:
        clauses.append("commodity = ?")
        params.append(commodity.upper())
    if min_p50 is not None:
        clauses.append("p50_oz >= ?")
        params.append(min_p50)
    if scope:
        if scope not in {"site", "province", "accounting_unit", "wales"}:
            raise ValueError("scope must be site, province, accounting_unit or wales")
        clauses.append("scope = ?")
        params.append(scope)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _precious_rows(
        f"""SELECT estimate_id, scope, site_id, province_id, accounting_unit,
                   commodity, estimate_kind, total_tier, recorded_oz,
                   p10_oz, p50_oz, p90_oz, mean_oz, n_draws, prior_only,
                   anchors, source_variants, assumptions, confidence, citation_ids, basis
            FROM precious_estimates {where}
            ORDER BY p50_oz DESC LIMIT 1000""",
        params,
    )


def precious_evidence(province_id: str) -> list[dict]:
    """Evidence criteria and weights for one province."""
    province_id = province_id if province_id.startswith("prov:") else f"prov:{province_id}"
    return _precious_rows(
        "SELECT * FROM precious_evidence WHERE province_id = ? ORDER BY weight DESC",
        [province_id],
    )


def precious_clusters(province_id: str | None = None) -> list[dict]:
    """Under-recorded site clusters."""
    if province_id:
        province_id = province_id if province_id.startswith("prov:") else f"prov:{province_id}"
        return _precious_rows(
            "SELECT * FROM precious_clusters WHERE province_id = ? "
            "ORDER BY underreporting_score DESC",
            [province_id],
        )
    return _precious_rows(
        "SELECT * FROM precious_clusters ORDER BY underreporting_score DESC LIMIT 200"
    )


def precious_validation() -> list[dict]:
    """Internal coherence and anchor diagnostics."""
    return _precious_rows("SELECT * FROM precious_validation ORDER BY accounting_unit")


def _precious_schema() -> str:
    return """# GeoCymru gold/silver prospectivity schema

Node ids: prov:<slug> for provinces; pfw:/pcl:/pind: for fairways, clusters and
indicators; pest:<scope>:<...> for estimates. Accounting units group overlapping
provinces so the same historical gold population is counted once.

Scopes: site, province, accounting_unit, wales.
estimate_kind: recorded_total, recorded_sample, grade_based, prior_only, scenario.
total_tier: anchored, grade_based, prior_only, scenario.
Intervals are 80% credible intervals (P10-P90). `recorded_oz` is a floor, not a
total. `prior_only` means no cited production anchor. All outputs are screening
estimates, not reserves, resources, grades or investment advice.
"""


def _precious_provinces_resource() -> str:
    path = WEB_DATA_DIR / "precious" / "index.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _precious_assumptions_resource() -> str:
    path = WEB_DATA_DIR / "precious" / "assumptions.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _history_schema() -> str:
    return """# GeoCymru history graph schema

Node kinds: site, district, commodity, theme, person, organisation, event,
artefact, place, province. Site ids are the existing wls:... ids. History nodes use
hist:<kind>:<slug>; districts use district:<id>; commodities use commodity:<CODE>.

Predicates: located_in, has_resource, in_theme, operated, managed, owned,
founded, worked_at, issued, minted_at, minted_by, depicts, commemorates,
occurred_at, involved, produced, supplied, part_of, associated_with,
preceded_by, succeeded_by.

evidence_class: stated | observed | inferred | curated.
link_basis: documented (cited) | thematic (rule-based, inferred, confidence
<= 0.85) | structural (district context, not a site-level historical claim).
Curated prose is project-authored synthesis with citations. No Wikipedia article
text, no coal-tip geometry, and no Mindat bulk data are published.
"""


def _history_themes_resource() -> str:
    path = WEB_DATA_DIR / "history" / "index.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


def _history_citations_resource() -> str:
    path = WEB_DATA_DIR / "history" / "citations.json"
    return path.read_text(encoding="utf-8") if path.exists() else "{}"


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
        nearby,
        sites_in_bbox,
        commodity_summary,
        timeline,
        precious_overview,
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
    server.resource("geocymru://precious/provinces")(_precious_provinces_resource)
    server.resource("geocymru://precious/assumptions")(_precious_assumptions_resource)
    return server


def main(transport: str = "stdio") -> None:
    allowed = cast(Literal["stdio", "sse", "streamable-http"], transport)
    build_server().run(transport=allowed)


if __name__ == "__main__":
    main()
