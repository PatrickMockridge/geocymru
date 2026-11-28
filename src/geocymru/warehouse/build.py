"""Build the DuckDB warehouse from normalised parquet tables."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import polars as pl

from geocymru.settings import NORMALIZED_DIR, RAW_DIR, WAREHOUSE_DIR, ensure_dirs


def _snapshot_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for meta_path in sorted(RAW_DIR.glob("**/*.meta.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        data_path = meta_path.with_suffix("")
        parent = data_path.parent.name
        rows.append(
            {
                "source_id": "wikidata" if parent in {"history", "entities"} else parent,
                "file": str(data_path.relative_to(RAW_DIR)),
                "url": meta.get("url", ""),
                "fetched_at": meta.get("fetched_at", ""),
                "bytes": meta.get("bytes", 0),
                "sha256": meta.get("sha256", ""),
                "content_type": meta.get("content_type", ""),
            }
        )
    return rows


def build() -> Path:
    ensure_dirs()
    db_path = WAREHOUSE_DIR / "geocymru.duckdb"
    if db_path.exists():
        db_path.unlink()
    sites_path = NORMALIZED_DIR / "sites.parquet"
    links_path = NORMALIZED_DIR / "site_sources.parquet"
    if not sites_path.exists() or not links_path.exists():
        raise FileNotFoundError("run `geocymru resolve` before `geocymru build`")

    con = duckdb.connect(str(db_path))
    con.execute(f"CREATE TABLE sites AS SELECT * FROM read_parquet('{sites_path}')")
    con.execute(f"CREATE TABLE site_sources AS SELECT * FROM read_parquet('{links_path}')")
    snapshots = pl.DataFrame(_snapshot_rows())
    con.register("snapshot_frame", snapshots)
    con.execute("CREATE TABLE source_snapshots AS SELECT * FROM snapshot_frame")
    con.execute("CREATE INDEX sites_id_idx ON sites (site_id)")

    optional = [
        "site_commodities",
        "site_geology",
        "site_workings",
        "site_surface",
        "site_terrain",
        "site_features",
        "site_inference",
        "site_districts",
        "districts",
        "district_profiles",
        "history_nodes",
        "history_edges",
        "history_citations",
        "history_stops",
        "site_history",
        "precious_provinces",
        "precious_fairways",
        "precious_clusters",
        "precious_indicators",
        "precious_evidence",
        "precious_panel",
        "precious_site_links",
        "precious_estimates",
        "precious_production",
        "precious_validation",
    ]
    loaded = []
    for name in optional:
        path = NORMALIZED_DIR / f"{name}.parquet"
        if path.exists():
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_parquet('{path}')")
            loaded.append(name)

    if {"site_districts", "site_inference", "site_workings", "site_terrain"} <= set(loaded):
        con.execute(
            """CREATE VIEW v_site_inference AS
               SELECT s.*,
                      d.district_id,
                      di.name AS district_name,
                      i.access_type,
                      i.depth_class,
                      i.style_id,
                      i.landform,
                      i.surface_expression,
                      i.host_period,
                      i.host_lithology,
                      i.host_system_match,
                      i.commodities_stated,
                      i.commodities_inferred,
                      i.basis AS inference_basis,
                      i.confidence AS inference_confidence,
                      w.access_detail,
                      w.depth_min_m,
                      w.depth_max_m,
                      w.model_ref,
                      t.elevation_m,
                      t.slope_deg,
                      t.aspect_deg,
                      t.relief_300m,
                      t.tpi_100m,
                      t.roughness
               FROM sites s
               LEFT JOIN site_districts d USING (site_id)
               LEFT JOIN site_inference i USING (site_id)
               LEFT JOIN site_workings w USING (site_id)
               LEFT JOIN site_terrain t USING (site_id)
               LEFT JOIN districts di ON di.district_id = d.district_id"""
        )
    if {"history_nodes", "site_history"} <= set(loaded):
        con.execute(
            """CREATE VIEW v_site_history AS
               SELECT s.site_id,
                      s.canonical_name,
                      h.theme_id,
                      t.label AS theme_label,
                      h.entity_id,
                      n.label AS entity_label,
                      h.relation,
                      h.evidence_class,
                      h.link_basis,
                      h.confidence,
                      h.basis,
                      h.citation_ids
               FROM sites s
               LEFT JOIN site_history h USING (site_id)
               LEFT JOIN history_nodes t ON t.node_id = h.theme_id
               LEFT JOIN history_nodes n ON n.node_id = h.entity_id"""
        )
    if {"precious_site_links", "precious_provinces", "precious_estimates"} <= set(loaded):
        con.execute(
            """CREATE VIEW v_site_precious AS
               SELECT s.site_id,
                      s.canonical_name,
                      l.province_id,
                      p.name AS province_name,
                      p.deposit_model,
                      l.role,
                      l.target_commodity,
                      l.confidence AS link_confidence,
                      e.commodity,
                      e.estimate_kind,
                      e.total_tier,
                      e.recorded_oz,
                      e.p10_oz,
                      e.p50_oz,
                      e.p90_oz,
                      e.prior_only,
                      e.citation_ids
               FROM sites s
               LEFT JOIN precious_site_links l USING (site_id)
               LEFT JOIN precious_provinces p ON p.province_id = l.province_id
               LEFT JOIN precious_estimates e
                      ON e.site_id = s.site_id AND e.scope = 'site'"""
        )
    con.close()
    return db_path
