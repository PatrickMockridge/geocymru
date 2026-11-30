# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Publication, provenance, geometry and drift checks."""

from __future__ import annotations

import json
import re
from datetime import date

import polars as pl
import yaml
from shapely import wkt

from geocymru.history.models import THEME_LENSES, THEME_SUBJECTS
from geocymru.publish.publish import published_licenses
from geocymru.settings import (
    CONFIG_DIR,
    NORMALIZED_DIR,
    WALES_BBOX,
    WEB_DATA_DIR,
)

FORBIDDEN = ("coal_tips", "mindat", "bgs_premium")
LAYER_KINDS = {"fill", "line", "vector", "image", "raster", "circle"}
RAILWAY_STATUSES = {"current", "heritage", "disused", "abandoned", "razed"}
RAILWAY_GAUGES = {"narrow", "standard", "mixed", "broad", "unknown"}
RAILWAY_CLASSES = {"mainline", "industrial", "incline", "tramroad", "preserved", "unknown"}
RENDER_CLASSES = {
    "narrow",
    "standard",
    "mixed",
    "broad",
    "unknown",
    "industrial",
    "incline",
    "tramroad",
}
RAILWAY_ERAS = {"pre-1850", "1850-1900", "1900-1950", "post-1950", "unknown"}
DATE_BASES = {"start", "end", "start+end", "none"}
DATASET_LANES = {
    "open",
    "open_sharealike",
    "derived_display",
    "citation",
    "per_item",
    "no_publication",
}
DATASET_VERDICTS = {
    "open",
    "ogl_view_only",
    "commercial",
    "restricted_unclear",
    "not_applicable",
}
DATASET_DISPOSITIONS = {
    "integrate",
    "pilot",
    "licence_required",
    "display_only",
    "qa_only",
    "research",
    "reject",
}
DATASET_FLAGS = (
    "ingest_allowed",
    "publication_allowed",
    "display_allowed",
    "derive_allowed",
    "cache_allowed",
)


def _expected() -> dict:
    with (CONFIG_DIR / "expected_counts.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)["counts"]


def check_counts() -> list[str]:
    errors: list[str] = []
    for source_id, spec in _expected().items():
        table = spec.get("table") or spec.get("path") or f"src_{source_id}.parquet"
        path = NORMALIZED_DIR / table
        if not path.exists():
            if not spec.get("required", True):
                continue
            errors.append(f"{source_id}: normalised table missing")
            continue
        count = pl.read_parquet(path).height
        if count == 0 and spec.get("allow_empty"):
            continue
        expected = spec["records"]
        if spec.get("exact"):
            if count != expected:
                errors.append(f"{source_id}: expected {expected} records, found {count}")
        else:
            tolerance = spec.get("tolerance", 0.05)
            if abs(count - expected) / expected > tolerance:
                errors.append(
                    f"{source_id}: expected ~{expected} (±{tolerance:.0%}), found {count}"
                )
    return errors


def check_manifest() -> list[str]:
    """Every advertised published file must exist and match the site count."""
    errors: list[str] = []
    path = WEB_DATA_DIR / "manifest.json"
    if not path.exists():
        return ["manifest.json missing"]
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for relative in (manifest.get("files") or {}):
        if not (WEB_DATA_DIR / relative).exists():
            errors.append(f"manifest advertises missing file: {relative}")

    sites_path = NORMALIZED_DIR / "sites.parquet"
    if sites_path.exists():
        published = pl.read_parquet(sites_path).filter(pl.col("is_published")).height
        if manifest.get("site_count") != published:
            errors.append(
                f"manifest site_count {manifest.get('site_count')} != published {published}"
            )

    layers_path = WEB_DATA_DIR / "layers.json"
    if layers_path.exists():
        layers = json.loads(layers_path.read_text(encoding="utf-8"))
        for layer in layers.get("layers", []):
            relative = layer.get("pmtiles")
            if (
                layer.get("available") is not False
                and relative
                and not (WEB_DATA_DIR / relative).exists()
            ):
                errors.append(f"layers.json advertises missing tile: {relative}")
    return errors


def check_provenance() -> list[str]:
    errors: list[str] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    links_path = NORMALIZED_DIR / "site_sources.parquet"
    if not sites_path.exists() or not links_path.exists():
        return ["resolved tables missing"]
    sites = pl.read_parquet(sites_path)
    links = pl.read_parquet(links_path)
    if sites["site_id"].n_unique() != sites.height:
        errors.append("site_id is not unique")
    linked = set(links["site_id"].to_list())
    for site_id in set(sites["site_id"].to_list()) - linked:
        errors.append(f"{site_id}: no source record")
    if set(links["site_id"].to_list()) - set(sites["site_id"].to_list()):
        errors.append("site_sources references unknown sites")
    return errors


def check_geometry() -> list[str]:
    errors: list[str] = []
    path = NORMALIZED_DIR / "sites.parquet"
    if not path.exists():
        return ["sites table missing"]
    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    guard = 0.05
    frame = pl.read_parquet(path).filter(pl.col("is_published"))
    for row in frame.select("site_id", "lat", "lon").to_dicts():
        lat, lon = row["lat"], row["lon"]
        if lat is None or lon is None:
            errors.append(f"{row['site_id']}: missing coordinates")
            continue
        if not (min_lon - guard <= lon <= max_lon + guard):
            errors.append(f"{row['site_id']}: longitude {lon} outside Wales")
        if not (min_lat - guard <= lat <= max_lat + guard):
            errors.append(f"{row['site_id']}: latitude {lat} outside Wales")
    return errors[:50]


DATA_FILES = {
    "sites.csv",
    "sites.geojson",
    "sites.parquet",
    "site_sources.csv",
    "search-index.json",
}


def check_inference_coverage() -> list[str]:
    errors: list[str] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    if not sites_path.exists():
        return ["sites table missing"]
    published = pl.read_parquet(sites_path).filter(pl.col("is_published"))
    total = published.height or 1

    terrain = NORMALIZED_DIR / "site_terrain.parquet"
    geology = NORMALIZED_DIR / "site_geology.parquet"
    districts = NORMALIZED_DIR / "site_districts.parquet"
    commodities = NORMALIZED_DIR / "site_commodities.parquet"

    if not terrain.exists():
        errors.append("site_terrain.parquet missing")
    else:
        coverage = pl.read_parquet(terrain).height / total
        if coverage < 0.97:
            errors.append(f"terrain coverage {coverage:.1%} < 97%")
    if not geology.exists():
        errors.append("site_geology.parquet missing")
    else:
        hosts = pl.read_parquet(geology).filter(pl.col("role") == "host")["site_id"].n_unique()
        coverage = hosts / total
        if coverage < 0.90:
            errors.append(f"host-rock coverage {coverage:.1%} < 90%")
    if not districts.exists():
        errors.append("site_districts.parquet missing")
    else:
        assigned = pl.read_parquet(districts).filter(pl.col("district_id") != "unassigned").height
        coverage = assigned / total
        if coverage < 0.85:
            errors.append(f"district coverage {coverage:.1%} < 85%")
    if not commodities.exists():
        errors.append("site_commodities.parquet missing")
    else:
        stated = (
            pl.read_parquet(commodities)
            .filter(pl.col("evidence_class") == "stated")["site_id"]
            .n_unique()
        )
        if stated < 1084:
            errors.append(f"stated commodity sites fell to {stated} (was 1,084)")
    return errors


def check_basis() -> list[str]:
    errors: list[str] = []
    for name in (
        "site_inference",
        "site_workings",
        "site_surface",
        "site_commodities",
        "mine_clusters",
        "site_structure",
        "site_associations",
    ):
        path = NORMALIZED_DIR / f"{name}.parquet"
        if not path.exists():
            errors.append(f"{name}.parquet missing")
            continue
        frame = pl.read_parquet(path)
        if "basis" not in frame.columns:
            continue
        inferred = frame.filter(pl.col("is_inferred")) if "is_inferred" in frame.columns else frame
        if inferred.height == 0:
            continue
        if inferred.filter(pl.col("basis").is_null() | (pl.col("basis") == "")).height:
            errors.append(f"{name}: inferred row without basis")
        if inferred.filter(pl.col("confidence") > 0.85).height:
            errors.append(f"{name}: inferred confidence above 0.85")
        needs_model = inferred.filter(pl.col("basis").str.contains("model:"))
        if (
            "model_ref" in inferred.columns
            and needs_model.filter(
                pl.col("model_ref").is_null() | (pl.col("model_ref") == "")
            ).height
        ):
            errors.append(f"{name}: model basis without model_ref")
    return errors


def check_separation() -> list[str]:
    errors: list[str] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    commodities_path = NORMALIZED_DIR / "site_commodities.parquet"
    if not sites_path.exists() or not commodities_path.exists():
        return ["separation tables missing"]
    sites = pl.read_parquet(sites_path)
    commodities = pl.read_parquet(commodities_path)
    stated: dict[str, set[str]] = {}
    inferred: dict[str, set[str]] = {}
    for row in commodities.to_dicts():
        if row["evidence_class"] == "inferred":
            inferred.setdefault(row["site_id"], set()).add(row["commodity"])
        elif row["evidence_class"] == "stated":
            stated.setdefault(row["site_id"], set()).add(row["commodity"])
        # observed rows come from mapped heritage features and are deliberately
        # not promoted into the measured site register.
    for site in sites.to_dicts():
        actual = set(site.get("commodities") or [])
        expected = stated.get(site["site_id"], set())
        if actual != expected:
            errors.append(f"{site['site_id']}: sites.commodities differs from stated evidence")
        leaked = actual & inferred.get(site["site_id"], set())
        if leaked:
            errors.append(f"{site['site_id']}: inferred commodity in sites.commodities")
    return errors[:50]


def check_terrain_sanity() -> list[str]:
    errors: list[str] = []
    path = NORMALIZED_DIR / "site_terrain.parquet"
    if not path.exists():
        return ["site_terrain.parquet missing"]
    frame = pl.read_parquet(path)
    bad = frame.filter(
        (pl.col("elevation_m") < -10)
        | (pl.col("elevation_m") > 1200)
        | (pl.col("slope_deg") < 0)
        | (pl.col("slope_deg") > 90)
        | (pl.col("tpi_100m").abs() > 500)
    )
    if bad.height:
        errors.append(f"terrain: {bad.height} sites outside plausible ranges")
    workings = NORMALIZED_DIR / "site_workings.parquet"
    if workings.exists():
        depths = pl.read_parquet(workings)
        inverted = depths.filter(
            pl.col("depth_min_m").is_not_null()
            & pl.col("depth_max_m").is_not_null()
            & (pl.col("depth_min_m") > pl.col("depth_max_m"))
        )
        if inverted.height:
            errors.append(f"workings: {inverted.height} rows with depth_min > depth_max")
    return errors


def check_districts() -> list[str]:
    errors: list[str] = []
    path = NORMALIZED_DIR / "site_districts.parquet"
    districts_path = NORMALIZED_DIR / "districts.parquet"
    if not path.exists() or not districts_path.exists():
        return ["district tables missing"]
    assignments = pl.read_parquet(path)
    if assignments["site_id"].n_unique() != assignments.height:
        errors.append("a site is assigned to more than one district")
    districts = pl.read_parquet(districts_path)
    if districts["district_id"].n_unique() != districts.height:
        errors.append("duplicate district ids")
    from shapely import wkt

    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    guard = 0.2
    for row in districts.to_dicts():
        geometry = wkt.loads(row["geom_wkt"])
        if not geometry.is_valid:
            errors.append(f"{row['district_id']}: invalid district geometry")
        cx, cy = geometry.centroid.x, geometry.centroid.y
        inside = (
            min_lon - guard <= cx <= max_lon + guard and min_lat - guard <= cy <= max_lat + guard
        )
        if not inside:
            errors.append(f"{row['district_id']}: district centroid outside Wales")
    return errors


def check_structure() -> list[str]:
    errors: list[str] = []
    required = ("mine_clusters", "site_structure", "site_associations")
    for name in required:
        if not (NORMALIZED_DIR / f"{name}.parquet").exists():
            errors.append(f"{name}.parquet missing")
    if errors:
        return errors

    clusters = pl.read_parquet(NORMALIZED_DIR / "mine_clusters.parquet")
    structure = pl.read_parquet(NORMALIZED_DIR / "site_structure.parquet")
    associations = pl.read_parquet(NORMALIZED_DIR / "site_associations.parquet")

    if clusters.height:
        if clusters["cluster_id"].n_unique() != clusters.height:
            errors.append("duplicate cluster ids")
        if clusters.filter(pl.col("n_anchors") < 3).height:
            errors.append("cluster with fewer than three anchors")
        if clusters.filter(pl.col("confidence") > 0.85).height:
            errors.append("cluster confidence above 0.85")
        if clusters.filter(
            pl.col("trend_confidence").is_not_null() & (pl.col("trend_confidence") > 0.85)
        ).height:
            errors.append("trend confidence above 0.85")
        if clusters.filter(
            pl.col("strike_deg").is_not_null()
            & ((pl.col("strike_deg") < 0) | (pl.col("strike_deg") >= 180))
        ).height:
            errors.append("cluster strike outside [0, 180)")
        if clusters.filter(
            (pl.col("linearity") < 0) | (pl.col("linearity") > 1)
        ).height:
            errors.append("cluster linearity outside [0, 1]")
        trend_rows = clusters.filter(pl.col("strike_deg").is_not_null())
        if trend_rows.filter(pl.col("n_anchors") < 4).height:
            errors.append("trend published with fewer than four anchors")
        if trend_rows.filter(pl.col("linearity") < 0.60).height:
            errors.append("trend published below linearity 0.60")
        if trend_rows.filter(
            pl.col("geom_wkt").is_null() | (pl.col("geom_wkt") == "")
        ).height:
            errors.append("trend row without a line geometry")

    cluster_ids = set(clusters["cluster_id"].to_list()) if clusters.height else set()
    if structure.height:
        if structure["site_id"].n_unique() != structure.height:
            errors.append("a site has more than one structure row")
        if structure.filter(pl.col("confidence") > 0.85).height:
            errors.append("structure confidence above 0.85")
        if structure.filter(pl.col("convergence_score") > 0.85).height:
            errors.append("convergence score above 0.85")
        referenced = structure.filter(pl.col("cluster_id") != "")
        if referenced.filter(~pl.col("cluster_id").is_in(sorted(cluster_ids))).height:
            errors.append("structure row references an unknown cluster")

    if associations.height:
        if associations["association_id"].n_unique() != associations.height:
            errors.append("duplicate association ids")
        if associations.filter(pl.col("site_id") == pl.col("probe_site_id")).height:
            errors.append("association links a site to itself")
        if associations.filter(pl.col("confidence") > 0.85).height:
            errors.append("association confidence above 0.85")
        if associations.filter(
            pl.col("distance_m").is_null() | (pl.col("distance_m") < 0)
        ).height:
            errors.append("association distance missing or negative")
        from geocymru.infer.models import load_structure_config

        rules = {rule.id: rule for rule in load_structure_config().rules}
        for row in associations.to_dicts():
            rule = rules.get(row["rule_id"])
            if rule is None:
                errors.append(f"{row['association_id']}: unknown rule {row['rule_id']!r}")
                continue
            if float(row["distance_m"]) > float(rule.max_distance_m) + 1.0:
                errors.append(
                    f"{row['association_id']}: distance beyond rule maximum"
                )
    return errors


HISTORY_KINDS = {"person", "organisation", "event", "artefact", "place"}
CITATION_TIERS = {1, 2, 3}
CITATION_SCOPES = {"national", "regional", "site"}
HISTORY_PREDICATES = {
    "located_in",
    "has_resource",
    "in_theme",
    "operated",
    "managed",
    "owned",
    "founded",
    "worked_at",
    "issued",
    "minted_at",
    "minted_by",
    "depicts",
    "commemorates",
    "occurred_at",
    "involved",
    "produced",
    "supplied",
    "part_of",
    "associated_with",
    "preceded_by",
    "succeeded_by",
}
HISTORY_SOURCE_CITATION = {
    "minescan": "cite-source-minescan",
    "metal_mines": "cite-source-metal-mines",
    "wikidata": "cite-source-wikidata",
    "nmrw": "cite-source-nmrw",
    "bgs_625k": "cite-source-bgs625k",
    "wikipedia": "cite-source-wikipedia",
    "wikimedia_commons": "cite-source-commons",
    "geocymru_curated": "cite-geocymru-districts",
}


def _history_frames() -> (
    tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame] | None
):
    paths = {
        name: NORMALIZED_DIR / f"{name}.parquet"
        for name in (
            "history_nodes",
            "history_edges",
            "history_citations",
            "history_stops",
            "site_history",
        )
    }
    if not paths["history_nodes"].exists():
        return None
    missing = [name for name, path in paths.items() if not path.exists()]
    if missing:
        raise ValueError(f"history tables missing: {', '.join(missing)}")
    return tuple(pl.read_parquet(path) for path in paths.values())  # type: ignore[return-value]


def _node_prefix_ok(kind: str, node_id: str) -> bool:
    if kind == "site":
        return node_id.startswith("wls:")
    if kind == "district":
        return node_id.startswith("district:")
    if kind == "commodity":
        return node_id.startswith("commodity:")
    if kind == "theme":
        return node_id.startswith("hist:theme:")
    if kind == "province":
        return node_id.startswith(("prov:", "unit:"))
    if kind in HISTORY_KINDS:
        return node_id.startswith(f"hist:{kind}:")
    return False


def check_history_ids() -> list[str]:
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, citations, _stops, _site_history = frames
    errors: list[str] = []
    if nodes["node_id"].n_unique() != nodes.height:
        errors.append("history_nodes: node_id is not unique")
    for row in nodes.to_dicts():
        if row["kind"] not in {
            "site",
            "district",
            "commodity",
            "theme",
            "province",
            *HISTORY_KINDS,
        }:
            errors.append(f"{row['node_id']}: unknown kind {row['kind']!r}")
        elif not _node_prefix_ok(row["kind"], row["node_id"]):
            errors.append(f"{row['node_id']}: id does not match kind {row['kind']!r}")
    if citations["citation_id"].n_unique() != citations.height:
        errors.append("history_citations: citation_id is not unique")
    if edges["edge_id"].n_unique() != edges.height:
        errors.append("history_edges: edge_id is not unique")
    duplicate = edges.group_by(["subject_id", "predicate", "object_id", "source_id"]).len()
    if duplicate.filter(pl.col("len") > 1).height:
        errors.append("history_edges: duplicate (subject, predicate, object, source) rows")

    sites_path = NORMALIZED_DIR / "sites.parquet"
    if sites_path.exists():
        published = set(
            pl.read_parquet(sites_path).filter(pl.col("is_published"))["site_id"].to_list()
        )
        site_nodes = set(nodes.filter(pl.col("kind") == "site")["node_id"].to_list())
        missing = site_nodes - published
        if missing:
            errors.append(f"history_nodes: {len(missing)} site nodes are not published sites")
        absent = published - site_nodes
        if absent:
            errors.append(f"history_nodes: {len(absent)} published sites have no history node")
    districts_path = NORMALIZED_DIR / "districts.parquet"
    if districts_path.exists():
        known = set(pl.read_parquet(districts_path)["district_id"].to_list()) | {"unassigned"}
        for node_id in nodes.filter(pl.col("kind") == "district")["node_id"].to_list():
            if node_id.split(":", 1)[1] not in known:
                errors.append(f"{node_id}: unknown district")
    return errors


def check_history_endpoints() -> list[str]:
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, _citations, _stops, _site_history = frames
    errors: list[str] = []
    node_ids = set(nodes["node_id"].to_list())
    for row in edges.to_dicts():
        if row["subject_id"] not in node_ids:
            errors.append(f"{row['edge_id']}: unknown subject {row['subject_id']}")
        if row["object_id"] not in node_ids:
            errors.append(f"{row['edge_id']}: unknown object {row['object_id']}")
        if row["subject_id"] == row["object_id"]:
            errors.append(f"{row['edge_id']}: self-loop")
        if row["predicate"] not in HISTORY_PREDICATES:
            errors.append(f"{row['edge_id']}: unknown predicate {row['predicate']}")
    sites = nodes.filter(pl.col("kind") == "site")["node_id"].to_list()
    structural = (
        edges.filter(
            (pl.col("predicate") == "located_in")
            & (pl.col("link_basis") == "structural")
            & pl.col("object_id").str.starts_with("district:")
        )
        .group_by("subject_id")
        .len()
    )
    counts = dict(
        zip(
            structural["subject_id"].to_list(),
            structural["len"].to_list(),
            strict=False,
        )
    )
    for site_id in sites:
        if counts.get(site_id, 0) != 1:
            errors.append(
                f"{site_id}: expected one structural district edge, found {counts.get(site_id, 0)}"
            )
    return errors[:100]


def check_history_citations() -> list[str]:
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, citations, stops, _site_history = frames
    errors: list[str] = []
    known = set(citations["citation_id"].to_list())
    for row in citations.to_dicts():
        if not row["title"]:
            errors.append(f"{row['citation_id']}: citation needs a title")
        if not (row["url"] or row["doi"] or row["isbn"]):
            errors.append(f"{row['citation_id']}: citation needs a URL, DOI or ISBN")
    for _table, rows in (
        ("node", nodes.to_dicts()),
        ("edge", edges.to_dicts()),
        ("stop", stops.to_dicts()),
    ):
        for row in rows:
            citation_ids = row["citation_ids"] or []
            label = (
                row.get("node_id")
                or row.get("edge_id")
                or f"{row.get('theme_id')}/{row.get('stop_index')}"
            )
            if not citation_ids:
                errors.append(f"{label}: no citations")
            for citation_id in citation_ids:
                if citation_id not in known:
                    errors.append(f"{label}: unknown citation {citation_id}")
    for row in edges.filter(pl.col("link_basis") == "thematic").to_dicts():
        if not str(row["basis"]).startswith("rule:"):
            errors.append(f"{row['edge_id']}: thematic edge needs a rule basis")
    return errors[:100]


def check_history_source_quality() -> list[str]:
    """Enforce tier-1/2 sourcing on curated history claims."""
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, citations, stops, site_history = frames
    errors: list[str] = []
    if "tier" not in citations.columns or "scope" not in citations.columns:
        return ["history_citations: missing tier/scope; rebuild history tables"]

    by_id: dict[str, tuple[int, str]] = {}
    for row in citations.to_dicts():
        tier = row.get("tier")
        scope = row.get("scope")
        citation_id = row["citation_id"]
        if tier not in CITATION_TIERS:
            errors.append(f"{citation_id}: unknown citation tier {tier!r}")
        if scope not in CITATION_SCOPES:
            errors.append(f"{citation_id}: unknown citation scope {scope!r}")
        if tier in CITATION_TIERS and scope in CITATION_SCOPES:
            by_id[citation_id] = (tier, scope)

    def check(label: str, ids: list[str], *, require_broad_tier1: bool = False) -> None:
        known = [by_id[citation_id] for citation_id in ids if citation_id in by_id]
        if not known:
            errors.append(f"{label}: no citations")
            return
        if not any(tier in (1, 2) for tier, _scope in known):
            errors.append(f"{label}: needs at least one tier-1 or tier-2 citation")
        if require_broad_tier1 and not any(
            tier == 1 and scope in ("national", "regional") for tier, scope in known
        ):
            errors.append(f"{label}: needs at least one national or regional tier-1 citation")

    for row in nodes.filter(pl.col("kind") == "theme").to_dicts():
        check(row["node_id"], row.get("citation_ids") or [], require_broad_tier1=True)
    for row in nodes.filter(pl.col("kind").is_in(list(HISTORY_KINDS))).to_dicts():
        check(row["node_id"], row.get("citation_ids") or [])
    curated = (pl.col("link_basis") == "documented") & (
        pl.col("source_id") == "geocymru_curated"
    )
    for row in edges.filter(curated).to_dicts():
        check(row["edge_id"], row.get("citation_ids") or [])
    for row in stops.to_dicts():
        check(
            f"{row['theme_id']}/{row['stop_index']}",
            row.get("citation_ids") or [],
        )
    for row in site_history.filter(pl.col("link_basis") == "documented").to_dicts():
        check(
            f"{row['site_id']}/{row['theme_id']}",
            row.get("citation_ids") or [],
        )
    return errors[:100]


def check_history_dates() -> list[str]:
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, _citations, _stops, _site_history = frames
    errors: list[str] = []
    precisions = {"day", "year", "decade", "century", "range", "circa", "unknown"}
    for _table, rows in (("node", nodes.to_dicts()), ("edge", edges.to_dicts())):
        for row in rows:
            label = row.get("node_id") or row.get("edge_id")
            if row["date_precision"] not in precisions:
                errors.append(f"{label}: invalid date_precision {row['date_precision']}")
            start, end = row["date_start"], row["date_end"]
            if start is not None and not (-4000 <= start <= 2100):
                errors.append(f"{label}: date_start outside range")
            if end is not None and not (-4000 <= end <= 2100):
                errors.append(f"{label}: date_end outside range")
            if start is not None and end is not None and start > end:
                errors.append(f"{label}: date_start after date_end")
            if (
                row["date_precision"] == "circa"
                and row["date_display"]
                and not str(row["date_display"]).lower().startswith(("c.", "c ", "circa"))
            ):
                errors.append(f"{label}: circa display should begin 'c.'")
    return errors[:100]


def check_history_confidence() -> list[str]:
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, _citations, _stops, _site_history = frames
    errors: list[str] = []
    for _table, rows in (("node", nodes.to_dicts()), ("edge", edges.to_dicts())):
        for row in rows:
            label = row.get("node_id") or row.get("edge_id")
            confidence = row.get("confidence")
            if confidence is None:
                continue
            if not (0.0 <= confidence <= 1.0):
                errors.append(f"{label}: confidence outside 0..1")
            if row["evidence_class"] in {"inferred"} and confidence > 0.85:
                errors.append(f"{label}: inferred confidence above 0.85")
            if row["evidence_class"] not in {"stated", "observed", "inferred", "curated"}:
                errors.append(f"{label}: unknown evidence_class {row['evidence_class']}")
            if row.get("link_basis") == "thematic" and confidence > 0.85:
                errors.append(f"{label}: thematic confidence above 0.85")
    return errors[:100]


def check_history_licences() -> list[str]:
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, citations, _stops, _site_history = frames
    errors: list[str] = []
    with (CONFIG_DIR / "sources.yaml").open(encoding="utf-8") as handle:
        sources = yaml.safe_load(handle)["sources"]
    allowed = set(sources) | {"geocymru_curated"}
    for _table, rows in (("node", nodes.to_dicts()), ("edge", edges.to_dicts())):
        for row in rows:
            source_id = row.get("source_id") or ""
            label = row.get("node_id") or row.get("edge_id")
            if source_id and source_id not in allowed:
                errors.append(f"{label}: unknown source {source_id}")
            if source_id in {"coal_tips", "mindat", "bgs_premium"}:
                errors.append(f"{label}: restricted source {source_id}")
    for row in citations.to_dicts():
        source_id = row.get("source_id") or ""
        if source_id and source_id not in allowed:
            errors.append(f"{row['citation_id']}: unknown citation source {source_id}")
    allowed_licences = ("public domain", "cc0", "cc by", "cc-by", "cc by-sa", "cc-by-sa", "pd")
    for row in nodes.filter(pl.col("image_url") != "").to_dicts():
        licence = str(row.get("image_licence") or "").casefold()
        forbidden = any(token in licence for token in ("nc", "nd", "noncommercial", "no-deriv"))
        if not licence or forbidden:
            errors.append(f"{row['node_id']}: incompatible or missing image licence")
        elif not any(token in licence for token in allowed_licences):
            errors.append(
                f"{row['node_id']}: image licence {row['image_licence']!r} not allowlisted"
            )
        if not row.get("image_attribution"):
            errors.append(f"{row['node_id']}: image needs attribution")
    return errors[:100]


def check_history_coverage() -> list[str]:
    frames = _history_frames()
    if frames is None:
        return []
    nodes, edges, _citations, stops, site_history = frames
    errors: list[str] = []
    themes = nodes.filter(pl.col("kind") == "theme").to_dicts()
    theme_ids = {theme["node_id"] for theme in themes}
    for theme in themes:
        theme_id = theme["node_id"]
        if not theme["theme_subject"] or not theme["theme_lenses"]:
            errors.append(f"{theme_id}: missing theme subject or lenses")
        if theme["theme_subject"] not in THEME_SUBJECTS:
            errors.append(f"{theme_id}: unknown theme subject {theme['theme_subject']!r}")
        for lens in theme["theme_lenses"] or []:
            if lens not in THEME_LENSES:
                errors.append(f"{theme_id}: unknown theme lens {lens!r}")
        theme_stops = stops.filter(pl.col("theme_id") == theme_id)
        if theme_stops.height == 0:
            errors.append(f"{theme_id}: no stops")
        if len(theme["citation_ids"] or []) < 2:
            errors.append(f"{theme_id}: needs at least two citations")
        documented = site_history.filter(
            (pl.col("theme_id") == theme_id) & (pl.col("link_basis") == "documented")
        ).height
        has_place = (
            edges.filter(
                (pl.col("subject_id") == theme_id) | (pl.col("object_id") == theme_id)
            ).height
            > 0
        )
        if documented == 0 and not has_place:
            errors.append(f"{theme_id}: no documented site or representative place")
    history_nodes = nodes.filter(pl.col("kind").is_in([*list(HISTORY_KINDS), "theme", "province"]))
    for node in history_nodes.to_dicts():
        connected = edges.filter(
            (pl.col("subject_id") == node["node_id"]) | (pl.col("object_id") == node["node_id"])
        ).height
        if connected == 0:
            errors.append(f"{node['node_id']}: orphan history node")
    documented_total = site_history.filter(pl.col("link_basis") == "documented").height
    thematic_total = site_history.filter(pl.col("link_basis") == "thematic").height
    if documented_total < 60:
        errors.append(f"history: documented site links fell to {documented_total} (floor 60)")
    if thematic_total < 1000:
        errors.append(f"history: thematic site links fell to {thematic_total} (floor 1000)")
    if len(theme_ids) < 16:
        errors.append(f"history: expected at least 16 themes, found {len(theme_ids)}")
    return errors[:100]


def check_licences() -> list[str]:
    """Forbidden sources must not appear in data files.

    Documentation files are expected to name restricted sources so readers can
    see what was excluded; only the data outputs are scanned.
    """
    errors: list[str] = []
    if not WEB_DATA_DIR.exists():
        return ["published data directory missing"]
    scan = set(DATA_FILES)
    for path in WEB_DATA_DIR.glob("history_*.csv"):
        scan.add(path.name)
    for path in WEB_DATA_DIR.glob("precious_*.csv"):
        scan.add(path.name)
    history_dir = WEB_DATA_DIR / "history"
    if history_dir.exists():
        for path in history_dir.rglob("*.json"):
            scan.add(str(path.relative_to(WEB_DATA_DIR)))
    precious_dir = WEB_DATA_DIR / "precious"
    if precious_dir.exists():
        for path in precious_dir.rglob("*.json"):
            scan.add(str(path.relative_to(WEB_DATA_DIR)))
    for name in scan:
        path = WEB_DATA_DIR / name
        if not path.exists():
            continue
        if path.suffix == ".parquet":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for token in FORBIDDEN:
            if token in text:
                errors.append(f"{name}: contains forbidden source {token}")
    licences = WEB_DATA_DIR / "licences.json"
    if not licences.exists():
        errors.append("licences.json missing")
    else:
        payload = json.loads(licences.read_text(encoding="utf-8"))
        for key in FORBIDDEN:
            meta = payload.get(key)
            if meta and meta.get("published"):
                errors.append(f"{key}: restricted source marked published")
    datapackage = WEB_DATA_DIR / "datapackage.json"
    if not datapackage.exists():
        errors.append("datapackage.json missing")
    else:
        package = json.loads(datapackage.read_text(encoding="utf-8"))
        sources = yaml.safe_load(
            (CONFIG_DIR / "sources.yaml").read_text(encoding="utf-8")
        )["sources"]
        expected = {item["name"] for item in published_licenses(sources)}
        listed = {item.get("name") for item in package.get("licenses", [])}
        missing = sorted(expected - listed)
        if missing:
            errors.append(f"datapackage.json: missing licences {', '.join(missing)}")
        forbidden = {"restricted", "commercial", "all-rights-reserved"} & listed
        if forbidden:
            errors.append(
                f"datapackage.json: restricted licences listed {', '.join(sorted(forbidden))}"
            )
    return errors


def check_attribution_totality() -> list[str]:
    """Every layer must declare a licence and an attribution string."""
    errors: list[str] = []
    path = CONFIG_DIR / "layers.yaml"
    try:
        layers = yaml.safe_load(path.read_text(encoding="utf-8"))["layers"]
    except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        return [f"layers.yaml unreadable: {exc}"]
    for layer in layers:
        layer_id = layer.get("id", "<unknown>")
        if not layer.get("licence"):
            errors.append(f"layers: {layer_id} missing licence")
        if not layer.get("attribution"):
            errors.append(f"layers: {layer_id} missing attribution")
    published = WEB_DATA_DIR / "layers.json"
    if published.exists():
        payload = json.loads(published.read_text(encoding="utf-8"))
        for layer in payload.get("layers", []):
            layer_id = layer.get("id", "<unknown>")
            if not layer.get("licence"):
                errors.append(f"layers.json: {layer_id} missing licence")
            if not layer.get("attribution"):
                errors.append(f"layers.json: {layer_id} missing attribution")
    return errors


def check_precious_criteria() -> list[str]:
    """Radon is not a mineral predictor and must never be a criterion."""
    path = CONFIG_DIR / "precious" / "deposit_models.yaml"
    if not path.exists():
        return ["precious/deposit_models.yaml missing"]
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return [f"precious/deposit_models.yaml unreadable: {exc}"]
    models = payload.get("models", payload) if isinstance(payload, dict) else payload
    if not isinstance(models, list):
        return ["precious/deposit_models.yaml has no models list"]
    errors: list[str] = []
    for model in models:
        if not isinstance(model, dict):
            continue
        criteria = model.get("criteria") or {}
        if not isinstance(criteria, dict):
            continue
        for key in criteria:
            if "radon" in str(key).lower():
                errors.append(
                    f"precious: model {model.get('id', '<unknown>')} uses a radon criterion"
                )
    return errors


def check_layers() -> list[str]:
    """The layer contract is closed and matches the generated projection."""
    errors: list[str] = []
    path = CONFIG_DIR / "layers.yaml"
    try:
        layers = yaml.safe_load(path.read_text(encoding="utf-8"))["layers"]
    except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        return [f"layers.yaml unreadable: {exc}"]
    ids: list[str] = []
    for layer in layers:
        layer_id = layer.get("id")
        if not layer_id:
            errors.append("layers: entry missing id")
            continue
        if layer_id in ids:
            errors.append(f"layers: duplicate id {layer_id}")
        ids.append(layer_id)
        kind = layer.get("kind")
        if kind not in LAYER_KINDS:
            errors.append(f"layers: {layer_id} has unknown kind {kind!r}")
    published = WEB_DATA_DIR / "layers.json"
    if published.exists() and not errors:
        payload = json.loads(published.read_text(encoding="utf-8"))
        projected = [layer.get("id") for layer in payload.get("layers", [])]
        if projected != ids:
            errors.append("layers.json is stale: run `uv run geocymru publish`")
    return errors


PRECIOUS_TABLES = (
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
)


def _precious_frames():
    paths = {name: NORMALIZED_DIR / f"{name}.parquet" for name in PRECIOUS_TABLES}
    if not paths["precious_reporting_units"].exists():
        return None
    missing = [name for name, path in paths.items() if not path.exists()]
    if missing:
        raise ValueError(f"precious tables missing: {', '.join(missing)}")
    return {name: pl.read_parquet(path) for name, path in paths.items()}


def check_precious_ids() -> list[str]:
    frames = _precious_frames()
    if frames is None:
        return []
    errors: list[str] = []
    units = frames["precious_reporting_units"]
    unit_ids = set(units["unit_id"].to_list())
    sites_path = NORMALIZED_DIR / "sites.parquet"
    sites = set(pl.read_parquet(sites_path)["site_id"].to_list()) if sites_path.exists() else set()
    for table, column, prefix in (
        ("precious_reporting_units", "unit_id", "unit:"),
        ("precious_tracts", "tract_id", "tract:"),
        ("precious_estimates", "estimate_id", "pest:"),
        ("precious_production", "record_id", "prod:"),
    ):
        values = frames[table][column].to_list()
        if len(values) != len(set(values)):
            errors.append(f"{table}: duplicate ids")
        for value in values:
            if not str(value).startswith(prefix):
                errors.append(f"{table}: id {value!r} lacks prefix {prefix!r}")
    for row in frames["precious_site_units"].to_dicts():
        if row["site_id"] not in sites:
            errors.append(f"precious_site_units: unknown site {row['site_id']}")
        if row["unit_id"] not in unit_ids and row["unit_id"] != "unit:unassigned":
            errors.append(f"precious_site_units: unknown unit {row['unit_id']}")
    links = frames["precious_site_units"].group_by("site_id").len()
    if links.filter(pl.col("len") > 1).height:
        errors.append("precious_site_units: a site has more than one primary unit")
    for row in frames["precious_estimates"].to_dicts():
        if row["unit_id"] not in unit_ids and not row["parent_record_id"]:
            errors.append(f"{row['estimate_id']}: unknown unit {row['unit_id']}")
    return errors[:100]


def _inside_wales(lon: float, lat: float) -> bool:
    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    return min_lon - 0.2 <= lon <= max_lon + 0.2 and min_lat - 0.2 <= lat <= max_lat + 0.2


def check_precious_geometry() -> list[str]:
    frames = _precious_frames()
    if frames is None:
        return []
    errors: list[str] = []
    for table, column in (
        ("precious_reporting_units", "geom_wkt"),
        ("precious_tracts", "geom_wkt"),
    ):
        for row in frames[table].to_dicts():
            try:
                geom = wkt.loads(row[column])
            except Exception:
                errors.append(f"{table}: invalid WKT")
                continue
            if not geom.is_valid:
                errors.append(f"{table}: invalid geometry")
            min_lon, min_lat, max_lon, max_lat = geom.bounds
            if not _inside_wales(min_lon, min_lat) or not _inside_wales(max_lon, max_lat):
                errors.append(f"{table}: geometry outside Wales")
    if frames["precious_tracts"].height:
        for row in frames["precious_tracts"].to_dicts():
            if row["area_km2"] < 25 or row["area_km2"] > 1500:
                errors.append(f"{row['tract_id']}: area outside 25..1500 km2")
    return errors[:100]


def check_precious_confidence() -> list[str]:
    frames = _precious_frames()
    if frames is None:
        return []
    errors: list[str] = []
    allowed_tiers = {"anchored", "grade_based", "prior_only", "scenario"}
    allowed_scopes = {"unit", "parent_record", "unallocated", "scenario"}
    for row in frames["precious_estimates"].to_dicts():
        values = [row["p10_oz"], row["p50_oz"], row["p90_oz"]]
        if any(value is None for value in values):
            errors.append(f"{row['estimate_id']}: missing interval")
            continue
        if not (0 <= row["p10_oz"] <= row["p50_oz"] <= row["p90_oz"]):
            errors.append(f"{row['estimate_id']}: interval is not ordered")
        if row["p50_oz"] < row["recorded_oz"]:
            errors.append(f"{row['estimate_id']}: P50 below recorded floor")
        if row["tier"] not in allowed_tiers:
            errors.append(f"{row['estimate_id']}: unknown tier {row['tier']!r}")
        if row["scope"] not in allowed_scopes:
            errors.append(f"{row['estimate_id']}: unknown scope {row['scope']!r}")
        if row["commodity"] not in {"AU", "AG"}:
            errors.append(f"{row['estimate_id']}: commodity must be AU or AG")
        if not row["method"]:
            errors.append(f"{row['estimate_id']}: missing method")
        if row["n_draws"] <= 0:
            errors.append(f"{row['estimate_id']}: missing draws")
    return errors[:100]


def check_precious_citations() -> list[str]:
    frames = _precious_frames()
    if frames is None:
        return []
    citations_path = NORMALIZED_DIR / "history_citations.parquet"
    if not citations_path.exists():
        return ["history_citations.parquet missing"]
    known = set(pl.read_parquet(citations_path)["citation_id"].to_list())
    errors: list[str] = []
    for table in (
        "precious_reporting_units",
        "precious_tracts",
        "precious_estimates",
        "precious_production",
    ):
        for row in frames[table].to_dicts():
            ids = [value for value in str(row.get("citation_ids") or "").split(";") if value]
            if not ids:
                errors.append(f"{table}: missing citations")
            for citation_id in ids:
                if citation_id not in known:
                    errors.append(f"{table}: unknown citation {citation_id}")
    for row in frames["precious_production"].to_dicts():
        if row["estimate_kind"] in {"recorded_total", "recorded_sample"} and row["ounces"] is None:
            errors.append(f"{row['record_id']}: recorded entry has no ounces")
        if row["estimate_kind"] == "grade_based" and (
            row["tonnes_low"] is None or row["grade_mid_g_t"] is None
        ):
            errors.append(f"{row['record_id']}: grade-based entry incomplete")
    return errors[:100]


def check_precious_coverage() -> list[str]:
    frames = _precious_frames()
    if frames is None:
        return []
    errors: list[str] = []
    units = frames["precious_reporting_units"]
    estimates = frames["precious_estimates"]
    unit_ids = set(units["unit_id"].to_list())
    estimated = set(
        estimates.filter(pl.col("scope").is_in(["unit", "scenario"]))["unit_id"].to_list()
    )
    missing = unit_ids - estimated
    if missing:
        errors.append(f"precious: reporting units without estimates: {sorted(missing)}")
    if "AU+AG" in set(estimates["commodity"].to_list()):
        errors.append("precious: Au and Ag must not be summed as AU+AG")
    parents = estimates.filter(pl.col("scope") == "parent_record")
    for parent in parents.to_dicts():
        children = estimates.filter(
            (pl.col("parent_record_id") == parent["parent_record_id"])
            & (pl.col("scope").is_in(["unit", "unallocated"]))
        )
        recorded = float(children["recorded_oz"].sum())
        if abs(recorded - float(parent["recorded_oz"])) > 1.0:
            errors.append(
                f"{parent['parent_record_id']}: child recorded sum {recorded} "
                f"!= parent {parent['recorded_oz']}"
            )
    if frames["precious_tracts"].height == 0:
        errors.append("precious: no screening tracts")
    if frames["precious_grid"].height == 0:
        errors.append("precious: screening grid missing")
    return errors[:100]


def check_precious_watercourses() -> list[str]:
    frames = _precious_frames()
    if frames is None:
        return []
    frame = frames["precious_watercourses"]
    validation = frames["precious_watercourse_validation"]
    errors: list[str] = []
    if frame.height == 0:
        return ["precious: no alluvial reaches"]
    if frame["reach_id"].n_unique() != frame.height:
        errors.append("precious_watercourses: duplicate reach ids")
    for row in frame.head(500).to_dicts():
        if not str(row["reach_id"]).startswith("reach:"):
            errors.append(f"{row['reach_id']}: reach id must start with 'reach:'")
        if row["class"] not in {"high", "moderate", "low"}:
            errors.append(f"{row['reach_id']}: unknown class {row['class']!r}")
        for column in ("geology_score", "evidence_score", "confidence"):
            if not (0.0 <= row[column] <= 1.0):
                errors.append(f"{row['reach_id']}: {column} outside 0..1")
        if row["confidence"] > 0.85:
            errors.append(f"{row['reach_id']}: confidence above 0.85")
        if row["length_km"] <= 0:
            errors.append(f"{row['reach_id']}: non-positive length")
        try:
            geometry = wkt.loads(row["geom_wkt"])
        except Exception:
            errors.append(f"{row['reach_id']}: invalid WKT")
            continue
        min_lon, min_lat, max_lon, max_lat = geometry.bounds
        if not _inside_wales(min_lon, min_lat) or not _inside_wales(max_lon, max_lat):
            errors.append(f"{row['reach_id']}: geometry outside Wales")
    if validation.height < 5:
        claimed = frame.filter(
            pl.col("calibration_status") != "uncalibrated_insufficient_validation"
        )
        if claimed.height:
            errors.append("precious_watercourses: capture claim without five documented localities")
    return errors[:100]


def check_precious_targets() -> list[str]:
    frames = _precious_frames()
    if frames is None:
        return []
    errors: list[str] = []
    for table, commodity in (
        ("precious_gold_targets", "gold"),
        ("precious_silver_targets", "silver"),
    ):
        frame = frames[table]
        if frame["target_id"].n_unique() != frame.height:
            errors.append(f"{table}: duplicate target ids")
        for row in frame.to_dicts():
            if not str(row["target_id"]).startswith("target:"):
                errors.append(f"{row['target_id']}: target id lacks 'target:' prefix")
            if row["synthesis"] != commodity:
                errors.append(f"{row['target_id']}: synthesis is not {commodity}")
            model_ids = [value for value in str(row["model_ids"]).split(";") if value]
            if not model_ids:
                errors.append(f"{row['target_id']}: no supporting model")
            if row["n_models"] != len(model_ids):
                errors.append(f"{row['target_id']}: n_models does not match model_ids")
            if row["dominant_model"] not in model_ids:
                errors.append(f"{row['target_id']}: dominant model is not supporting")
            for column in (
                "score",
                "score_max",
                "score_geology",
                "score_evidence",
                "score_support",
                "confidence",
            ):
                if not (0.0 <= row[column] <= 1.0):
                    errors.append(f"{row['target_id']}: {column} outside 0..1")
            if row["confidence"] > 0.85:
                errors.append(f"{row['target_id']}: confidence above 0.85")
            try:
                geometry = wkt.loads(row["geom_wkt"])
            except Exception:
                errors.append(f"{row['target_id']}: invalid WKT")
                continue
            min_lon, min_lat, max_lon, max_lat = geometry.bounds
            if not _inside_wales(min_lon, min_lat) or not _inside_wales(max_lon, max_lat):
                errors.append(f"{row['target_id']}: geometry outside Wales")
    return errors[:100]


def check_rivers() -> list[str]:
    errors: list[str] = []
    raw_path = NORMALIZED_DIR / "src_wfd_rivers.parquet"
    path = NORMALIZED_DIR / "wfd_rivers.parquet"
    if not raw_path.exists() or not path.exists():
        errors.append("rivers: normalised tables missing")
        return errors
    raw = pl.read_parquet(raw_path)
    rivers = pl.read_parquet(path)
    if raw.height == 0 or rivers.height == 0:
        errors.append("rivers: empty table")
        return errors
    if rivers["river_id"].n_unique() != rivers.height:
        errors.append("rivers: duplicate river ids")
    if rivers.filter(pl.col("wb_type").str.to_lowercase() != "river").height:
        errors.append("rivers: non-river waterbody in the river table")
    if rivers.filter(pl.col("length_km") <= 0).height:
        errors.append("rivers: non-positive length")
    invalid_area = rivers.filter(
        pl.col("upstream_area_km2").is_not_null() & (pl.col("upstream_area_km2") <= 0)
    )
    if invalid_area.height:
        errors.append("rivers: non-positive catchment area")
    for row in rivers.head(100).to_dicts():
        geometry = wkt.loads(row["geom_wkt"])
        min_lon, min_lat, max_lon, max_lat = geometry.bounds
        if not _inside_wales(min_lon, min_lat) or not _inside_wales(max_lon, max_lat):
            errors.append("rivers: geometry outside Wales")
            break
    return errors[:50]


def _railway_service_invalid(service: str, railway_class: str, status: str) -> bool:
    values = {
        part.strip().casefold()
        for part in re.split(r"[;|]", service or "")
        if part.strip()
    }
    if values & {"crossover", "loop"}:
        return True
    if "yard" in values and railway_class != "industrial":
        return True
    closed = status in {"disused", "abandoned", "razed"}
    return bool(
        values & {"siding", "spur"}
        and not (closed or railway_class == "industrial")
    )


def check_railways() -> list[str]:
    """The separate ODbL railway layer is present, clean and bounded."""
    errors: list[str] = []
    raw_path = NORMALIZED_DIR / "src_osm_railways.parquet"
    path = NORMALIZED_DIR / "railways.parquet"
    if not raw_path.exists() or not path.exists():
        errors.append("railways: normalised tables missing")
        return errors
    raw = pl.read_parquet(raw_path)
    railways = pl.read_parquet(path)
    if raw.height == 0 or railways.height == 0:
        errors.append("railways: empty table")
        return errors
    if railways["railway_id"].n_unique() != railways.height:
        errors.append("railways: duplicate railway ids")
    if railways.filter(~pl.col("layer").is_in(["current", "historic"])).height:
        errors.append("railways: unknown layer group")
    if railways.filter(~pl.col("status").is_in(list(RAILWAY_STATUSES))).height:
        errors.append("railways: unknown status")
    invalid_layer = railways.filter(
        (
            pl.col("status").is_in(["current", "heritage"])
            & (pl.col("layer") != "current")
        )
        | (
            pl.col("status").is_in(["disused", "abandoned", "razed"])
            & (pl.col("layer") != "historic")
        )
    )
    if invalid_layer.height:
        errors.append("railways: status and layer group disagree")
    if railways.filter(~pl.col("gauge_class").is_in(list(RAILWAY_GAUGES))).height:
        errors.append("railways: unknown gauge class")
    if railways.filter(~pl.col("railway_class").is_in(list(RAILWAY_CLASSES))).height:
        errors.append("railways: unknown railway class")
    if railways.filter(~pl.col("render_class").is_in(list(RENDER_CLASSES))).height:
        errors.append("railways: unknown render class")
    if railways.filter(~pl.col("era").is_in(list(RAILWAY_ERAS))).height:
        errors.append("railways: unknown era")
    if railways.filter(~pl.col("date_basis").is_in(list(DATE_BASES))).height:
        errors.append("railways: unknown date basis")
    if railways.filter(pl.col("length_km") <= 0).height:
        errors.append("railways: non-positive length")
    if railways.filter(pl.col("n_parts") < 1).height:
        errors.append("railways: empty geometry")
    if railways.filter(pl.col("licence") != "ODbL-1.0").height:
        errors.append("railways: wrong licence")
    if railways.filter(pl.col("licence_lane") != "open_sharealike").height:
        errors.append("railways: wrong licence lane")
    if railways.filter(pl.col("attribution").str.len_chars() == 0).height:
        errors.append("railways: missing attribution")
    invalid_service = [
        row
        for row in railways.select(["service", "railway_class", "status"]).to_dicts()
        if _railway_service_invalid(
            row["service"] or "", row["railway_class"] or "", row["status"] or ""
        )
    ]
    if invalid_service:
        errors.append("railways: excluded service in clean table")
    for row in railways.head(200).to_dicts():
        geometry = wkt.loads(row["geom_wkt"])
        min_lon, min_lat, max_lon, max_lat = geometry.bounds
        if not _inside_wales(min_lon, min_lat) or not _inside_wales(max_lon, max_lat):
            errors.append("railways: geometry outside Wales")
            break
    current = railways.filter(pl.col("layer") == "current").height
    historic = railways.filter(pl.col("layer") == "historic").height
    narrow = railways.filter(pl.col("gauge_class") == "narrow").height
    industrial = railways.filter(pl.col("railway_class") == "industrial").height
    recovered = railways.filter(pl.col("service_recovered")).height
    named = railways.filter(pl.col("name").str.len_chars() > 0).height
    dated = railways.filter(
        pl.col("start_year").is_not_null() | pl.col("end_year").is_not_null()
    ).height
    if (
        current < 1200
        or historic < 3200
        or narrow < 200
        or industrial < 300
        or recovered < 700
        or named < 2000
        or dated < 120
    ):
        errors.append(
            "railways: coverage floors not met "
            f"(current {current}, historic {historic}, narrow {narrow}, "
            f"industrial {industrial}, recovered {recovered}, named {named}, "
            f"dated {dated})"
        )
    site_sources = NORMALIZED_DIR / "site_sources.parquet"
    if site_sources.exists():
        sources = pl.read_parquet(site_sources)
        if "source_id" in sources.columns and sources.filter(
            pl.col("source_id") == "osm"
        ).height:
            errors.append("railways: OSM leaked into site_sources")
    return errors[:50]


def check_ohm() -> list[str]:
    """The separate CC0 OpenHistoricalMap railway table is clean and bounded."""
    errors: list[str] = []
    raw_path = NORMALIZED_DIR / "src_ohm_railways.parquet"
    path = NORMALIZED_DIR / "ohm_railways.parquet"
    if not raw_path.exists() or not path.exists():
        errors.append("ohm: normalised tables missing")
        return errors
    raw = pl.read_parquet(raw_path)
    ohm = pl.read_parquet(path)
    if raw.height == 0 or ohm.height == 0:
        errors.append("ohm: empty table")
        return errors
    if ohm["ohm_id"].n_unique() != ohm.height:
        errors.append("ohm: duplicate OHM ids")
    if ohm["source_record_id"].n_unique() != ohm.height:
        errors.append("ohm: duplicate source record ids")
    if ohm.filter(pl.col("licence") != "CC0-1.0").height:
        errors.append("ohm: wrong licence")
    if ohm.filter(pl.col("licence_lane") != "open").height:
        errors.append("ohm: wrong licence lane")
    if ohm.filter(pl.col("attribution").str.len_chars() == 0).height:
        errors.append("ohm: missing attribution")
    for column in ("railway_class", "gauge_class", "status", "era", "date_basis"):
        values = {
            "railway_class": RAILWAY_CLASSES,
            "gauge_class": RAILWAY_GAUGES,
            "status": RAILWAY_STATUSES,
            "era": RAILWAY_ERAS,
            "date_basis": DATE_BASES,
        }[column]
        if ohm.filter(~pl.col(column).is_in(list(values))).height:
            errors.append(f"ohm: unknown {column}")
    if ohm.filter(pl.col("length_km") <= 0).height:
        errors.append("ohm: non-positive length")
    if ohm.filter(pl.col("n_parts") < 1).height:
        errors.append("ohm: empty geometry")
    if ohm.filter(~pl.col("in_wales")).height:
        errors.append("ohm: feature outside Wales")
    if ohm.filter(pl.col("railway").is_in(["platform", "turntable", "subway"])).height:
        errors.append("ohm: non-line railway feature")
    if ohm.filter(
        (pl.col("start_year").is_not_null() & (pl.col("start_year") < 1500))
        | (pl.col("end_year").is_not_null() & (pl.col("end_year") > 2100))
    ).height:
        errors.append("ohm: implausible year")
    if ohm.filter(
        pl.col("start_year").is_not_null()
        & pl.col("end_year").is_not_null()
        & (pl.col("start_year") > pl.col("end_year"))
    ).height:
        errors.append("ohm: start year after end year")
    invalid_service = [
        row
        for row in ohm.select(["service", "railway_class", "status"]).to_dicts()
        if _railway_service_invalid(
            row["service"] or "", row["railway_class"] or "", row["status"] or ""
        )
    ]
    if invalid_service:
        errors.append("ohm: excluded service in clean table")
    for row in ohm.head(200).to_dicts():
        geometry = wkt.loads(row["geom_wkt"])
        min_lon, min_lat, max_lon, max_lat = geometry.bounds
        if not _inside_wales(min_lon, min_lat) or not _inside_wales(max_lon, max_lat):
            errors.append("ohm: geometry outside Wales")
            break
    named = ohm.filter(pl.col("name").str.len_chars() > 0).height
    dated = ohm.filter(
        pl.col("start_year").is_not_null() | pl.col("end_year").is_not_null()
    ).height
    if ohm.height < 400 or named < 200 or dated < 200:
        errors.append(
            f"ohm: coverage floors not met (rows {ohm.height}, named {named}, "
            f"dated {dated})"
        )
    site_sources = NORMALIZED_DIR / "site_sources.parquet"
    if site_sources.exists():
        sources = pl.read_parquet(site_sources)
        if "source_id" in sources.columns and sources.filter(
            pl.col("source_id") == "ohm"
        ).height:
            errors.append("ohm: OHM leaked into site_sources")
    return errors[:50]


def check_ohm_paths() -> list[str]:
    """The CC0 OHM layer is published under ohm/ with its own notice."""
    errors: list[str] = []
    try:
        layers = yaml.safe_load(
            (CONFIG_DIR / "layers.yaml").read_text(encoding="utf-8")
        )["layers"]
    except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        return [f"layers.yaml unreadable for OHM check: {exc}"]
    ohm_layers = [
        layer
        for layer in layers
        if layer.get("licence") == "CC0-1.0"
        and str(layer.get("id", "")).startswith("railways")
    ]
    if not ohm_layers:
        return ["ohm: no CC0 railway layer"]
    for layer in ohm_layers:
        relative = str(layer.get("pmtiles") or "")
        if not relative.startswith("ohm/"):
            errors.append(
                f"{layer.get('id')}: CC0 layer must publish under ohm/, "
                f"found {relative!r}"
            )
        if not layer.get("attribution"):
            errors.append(f"{layer.get('id')}: CC0 layer missing attribution")
    for root in (WEB_DATA_DIR, NORMALIZED_DIR.parent):
        notice = root / "ohm" / "NOTICE.txt"
        if not notice.exists():
            errors.append(f"ohm: {notice} missing")
            continue
        text = notice.read_text(encoding="utf-8")
        if "OpenHistoricalMap" not in text or "CC0" not in text:
            errors.append(f"ohm: {notice} lacks OpenHistoricalMap/CC0 attribution")
    return errors


def check_sharealike_paths() -> list[str]:
    """ODbL layers must live in the separate osm/ collection."""
    errors: list[str] = []
    try:
        layers = yaml.safe_load(
            (CONFIG_DIR / "layers.yaml").read_text(encoding="utf-8")
        )["layers"]
    except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        return [f"layers.yaml unreadable for share-alike check: {exc}"]
    odbl = [layer for layer in layers if layer.get("licence") == "ODbL-1.0"]
    for layer in odbl:
        relative = str(layer.get("pmtiles") or "")
        if not relative.startswith("osm/"):
            errors.append(
                f"{layer.get('id')}: ODbL layer must publish under osm/, found {relative!r}"
            )
        if not layer.get("attribution"):
            errors.append(f"{layer.get('id')}: ODbL layer missing attribution")
    notice = WEB_DATA_DIR / "osm" / "NOTICE.txt"
    if odbl and not notice.exists():
        errors.append("railways: osm/NOTICE.txt missing")
    elif odbl:
        text = notice.read_text(encoding="utf-8")
        if "OpenStreetMap" not in text or "ODbL" not in text:
            errors.append("railways: osm/NOTICE.txt lacks OSM/ODbL attribution")
    return errors


def check_terrain_products() -> list[str]:
    errors: list[str] = []
    for name in ("hillshade_tiles", "hypsometric_tiles", "terrain_rgb_tiles"):
        directory = NORMALIZED_DIR / name
        meta_path = NORMALIZED_DIR / f"{name}.json"
        if not directory.exists() or not meta_path.exists():
            errors.append(f"terrain: {name} missing")
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        tiles = list(directory.glob("*/*/*.png"))
        if not tiles:
            errors.append(f"terrain: {name} has no tiles")
        if int(meta.get("tiles", 0)) != len(tiles):
            errors.append(f"terrain: {name} tile count {meta.get('tiles')} != {len(tiles)}")
    rgb_meta = NORMALIZED_DIR / "terrain_rgb_tiles.json"
    if rgb_meta.exists():
        meta = json.loads(rgb_meta.read_text(encoding="utf-8"))
        if meta.get("encoding") != "mapbox":
            errors.append("terrain: terrain_rgb encoding must be mapbox")

    contours_path = NORMALIZED_DIR / "terrain_contours.parquet"
    if contours_path.exists():
        frame = pl.read_parquet(contours_path)
        if frame.height == 0:
            errors.append("terrain: no contours")
        levels = set(frame["level_m"].to_list())
        for level in levels:
            if float(level) % 50.0 != 0.0:
                errors.append(f"terrain: contour level {level} is not a 50 m interval")
                break
        indexed = frame.filter(pl.col("index_contour"))
        for level in indexed["level_m"].unique().to_list():
            if float(level) % 250.0 != 0.0:
                errors.append(f"terrain: index contour at {level} is not a 250 m interval")
                break
        if frame["contour_id"].n_unique() != frame.height:
            errors.append("terrain: duplicate contour ids")
        for row in frame.head(500).to_dicts():
            geometry = wkt.loads(row["geom_wkt"])
            min_lon, min_lat, max_lon, max_lat = geometry.bounds
            if not _inside_wales(min_lon, min_lat) or not _inside_wales(max_lon, max_lat):
                errors.append("terrain: contour outside Wales")
                break
    return errors[:50]


def check_dataset_registry() -> list[str]:
    """The external-dataset registry is complete and lane-consistent."""
    path = CONFIG_DIR / "datasets.yaml"
    if not path.exists():
        return ["datasets.yaml missing"]
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return [f"datasets.yaml unreadable: {exc}"]
    datasets = payload.get("datasets") if isinstance(payload, dict) else None
    if not isinstance(datasets, list) or not datasets:
        return ["datasets.yaml has no datasets"]

    try:
        sources = yaml.safe_load(
            (CONFIG_DIR / "sources.yaml").read_text(encoding="utf-8")
        )["sources"]
    except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        return [f"sources.yaml unreadable for dataset registry: {exc}"]

    errors: list[str] = []
    seen: set[str] = set()
    for item in datasets:
        if not isinstance(item, dict):
            errors.append("datasets: entry is not an object")
            continue
        dataset_id = item.get("id")
        if not dataset_id:
            errors.append("datasets: entry missing id")
            continue
        if dataset_id in seen:
            errors.append(f"datasets: duplicate id {dataset_id}")
            continue
        seen.add(dataset_id)

        for field in ("name", "publisher", "attribution", "verified_at"):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{dataset_id}: missing {field}")

        lane = item.get("lane")
        if lane not in DATASET_LANES:
            errors.append(f"{dataset_id}: unknown lane {lane!r}")
        verdict = item.get("licence_verdict")
        if verdict not in DATASET_VERDICTS:
            errors.append(f"{dataset_id}: unknown licence_verdict {verdict!r}")
        disposition = item.get("disposition")
        if disposition not in DATASET_DISPOSITIONS:
            errors.append(f"{dataset_id}: unknown disposition {disposition!r}")

        flags: dict[str, bool] = {}
        for flag in DATASET_FLAGS:
            value = item.get(flag)
            if not isinstance(value, bool):
                errors.append(f"{dataset_id}: {flag} must be boolean")
                flags[flag] = False
            else:
                flags[flag] = value

        if lane == "no_publication" and (
            flags["ingest_allowed"] or flags["publication_allowed"]
        ):
            errors.append(
                f"{dataset_id}: no_publication cannot be ingested or published"
            )
        if lane in {"citation", "no_publication"}:
            for flag in ("publication_allowed", "derive_allowed", "cache_allowed"):
                if flags[flag]:
                    errors.append(f"{dataset_id}: {lane} cannot set {flag}")
        if verdict == "open" and lane not in {
            "open",
            "open_sharealike",
            "derived_display",
        }:
            errors.append(f"{dataset_id}: open verdict needs an open lane")
        if verdict == "commercial" and lane != "no_publication":
            errors.append(f"{dataset_id}: commercial verdict needs no_publication")
        if verdict == "restricted_unclear" and lane == "open":
            errors.append(f"{dataset_id}: restricted_unclear cannot be open")

        source_id = item.get("source_id")
        if source_id and source_id not in sources:
            errors.append(f"{dataset_id}: unknown source_id {source_id}")

        evidence = item.get("evidence")
        if not isinstance(evidence, list) or len(evidence) < 2:
            errors.append(f"{dataset_id}: needs at least two evidence items")
        else:
            for evidence_item in evidence:
                if not isinstance(evidence_item, dict):
                    errors.append(f"{dataset_id}: evidence item is not an object")
                    continue
                for field in ("source", "url", "accessed", "quote"):
                    value = evidence_item.get(field)
                    if not isinstance(value, str) or not value.strip():
                        errors.append(f"{dataset_id}: evidence missing {field}")

        try:
            date.fromisoformat(str(item.get("verified_at")))
        except ValueError:
            errors.append(f"{dataset_id}: verified_at is not an ISO date")
    return errors[:50]


def run_all() -> list[str]:
    errors: list[str] = []
    errors.extend(check_counts())
    errors.extend(check_provenance())
    errors.extend(check_geometry())
    errors.extend(check_licences())
    errors.extend(check_dataset_registry())
    errors.extend(check_layers())
    errors.extend(check_attribution_totality())
    errors.extend(check_precious_criteria())
    errors.extend(check_manifest())
    errors.extend(check_inference_coverage())
    errors.extend(check_basis())
    errors.extend(check_separation())
    errors.extend(check_terrain_sanity())
    errors.extend(check_terrain_products())
    errors.extend(check_rivers())
    errors.extend(check_railways())
    errors.extend(check_ohm())
    errors.extend(check_sharealike_paths())
    errors.extend(check_ohm_paths())
    errors.extend(check_districts())
    errors.extend(check_structure())
    errors.extend(check_history_ids())
    errors.extend(check_history_endpoints())
    errors.extend(check_history_citations())
    errors.extend(check_history_source_quality())
    errors.extend(check_history_dates())
    errors.extend(check_history_confidence())
    errors.extend(check_history_licences())
    errors.extend(check_history_coverage())
    errors.extend(check_precious_ids())
    errors.extend(check_precious_geometry())
    errors.extend(check_precious_confidence())
    errors.extend(check_precious_citations())
    errors.extend(check_precious_coverage())
    errors.extend(check_precious_watercourses())
    errors.extend(check_precious_targets())
    from geocymru.validate.corpus import run_corpus_checks
    from geocymru.validate.guides import run_guide_checks
    from geocymru.validate.tenure import run_tenure_checks

    errors.extend(run_tenure_checks())
    errors.extend(run_corpus_checks())
    errors.extend(run_guide_checks())
    return errors
