"""MCP server exposing the local geocymru warehouse to AI agents.

Run with ``geocymru mcp`` (stdio). The SQL tool is deliberately narrow: one
read-only SELECT or WITH, no filesystem or extension access, and a hard row cap.
"""

from __future__ import annotations

import json
import re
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
    return duckdb.connect(
        str(DB_PATH), read_only=True, config={"enable_external_access": False}
    )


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
            easting, easting, northing, northing,
            easting - radius_m, easting + radius_m, northing - radius_m, northing + radius_m,
            easting, easting, northing, northing, radius_m,
        ],
    )


def sites_in_bbox(
    min_lon: float, min_lat: float, max_lon: float, max_lat: float
) -> list[dict]:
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
        geology_at,
        sources_for_site,
        sql_query,
    ):
        server.tool()(tool)
    server.resource("geocymru://datapackage")(_datapackage)
    server.resource("geocymru://sources")(_licences)
    return server


def main(transport: str = "stdio") -> None:
    allowed = cast(Literal["stdio", "sse", "streamable-http"], transport)
    build_server().run(transport=allowed)


if __name__ == "__main__":
    main()
