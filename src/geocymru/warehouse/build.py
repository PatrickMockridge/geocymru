# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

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
    for manifest in sorted(RAW_DIR.glob("tenure/*/snapshots.jsonl")):
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            rows.append(
                {
                    "source_id": row.get("source", ""),
                    "file": f"{row.get('source', '')}/objects/{row.get('sha256', '')}",
                    "url": row.get("url", ""),
                    "fetched_at": row.get("fetched_at", ""),
                    "bytes": row.get("bytes", 0),
                    "sha256": row.get("sha256", ""),
                    "content_type": "application/json",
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
        "mine_clusters",
        "site_structure",
        "site_associations",
        "terrain_contours",
        "wfd_rivers",
        "wfd_river_catchments",
        "geology_igneous",
        "quarry_exposure",
        "site_districts",
        "districts",
        "district_profiles",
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
        "tenure_organisations",
        "tenure_assets",
        "tenure_rights",
        "tenure_permits",
        "tenure_status_events",
        "tenure_status_current",
        "tenure_filings",
        "tenure_site_links",
        "tenure_site_summary",
        "corpus_works",
        "corpus_pages",
        "corpus_passages",
        "corpus_gazetteer",
    ]
    loaded = []
    for name in optional:
        path = NORMALIZED_DIR / f"{name}.parquet"
        if path.exists():
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_parquet('{path}')")
            loaded.append(name)

    if {
        "site_districts", "site_inference", "site_structure",
        "site_workings", "site_terrain",
    } <= set(loaded):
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
                      i.host_source,
                      i.host_probe_id,
                      i.host_basis,
                      i.commodities_stated,
                      i.commodities_observed,
                      i.commodities_inferred,
                      i.feature_period,
                      i.feature_period_precision,
                      i.heritage_evidence,
                      i.basis AS inference_basis,
                      i.confidence AS inference_confidence,
                      st.cluster_id AS structure_id,
                      st.cluster_name AS structure_name,
                      st.role AS structure_role,
                      st.strike_deg AS structure_strike_deg,
                      st.linearity AS structure_linearity,
                      st.fault_alignment AS structure_fault_alignment,
                      st.probe_count AS structure_probe_count,
                      st.probe_host_class AS structure_probe_host_class,
                      st.convergence_score AS structure_convergence,
                      st.convergence_components AS structure_components,
                      st.basis AS structure_basis,
                      st.confidence AS structure_confidence,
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
               LEFT JOIN site_structure st USING (site_id)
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
    if {"precious_site_units", "precious_reporting_units", "precious_estimates"} <= set(loaded):
        con.execute(
            """CREATE VIEW v_site_precious AS
               SELECT s.site_id,
                      s.canonical_name,
                      u.unit_id,
                      r.name AS unit_name,
                      r.parent_region,
                      e.commodity,
                      e.tier,
                      e.recorded_oz,
                      e.p10_oz,
                      e.p50_oz,
                      e.p90_oz,
                      e.prior_only,
                      e.unallocated,
                      e.citation_ids
               FROM sites s
               LEFT JOIN precious_site_units u USING (site_id)
               LEFT JOIN precious_reporting_units r ON r.unit_id = u.unit_id
               LEFT JOIN precious_estimates e
                      ON e.unit_id = u.unit_id AND e.scope = 'unit'"""
        )
    if {"tenure_site_summary", "tenure_assets"} <= set(loaded):
        con.execute(
            """CREATE VIEW v_site_tenure AS
               SELECT s.site_id,
                      s.canonical_name,
                      t.asset_id,
                      t.asset_label,
                      t.operator_id,
                      t.operator_label,
                      t.status,
                      t.status_detail,
                      t.status_as_of,
                      t.status_is_current,
                      t.status_is_stale,
                      t.regulatory_status,
                      t.use_status,
                      t.right_summary,
                      t.citation_ids
               FROM sites s
               LEFT JOIN tenure_site_summary t USING (site_id)"""
        )
    con.close()
    return db_path
