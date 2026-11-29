# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Assemble the inference tables and district profiles."""

from __future__ import annotations

import collections

import orjson
import polars as pl

from geocymru.infer.districts import build_districts
from geocymru.infer.exposure import build_quarry_exposure
from geocymru.infer.geology import build_site_geology
from geocymru.infer.heritage import build_heritage
from geocymru.infer.models import load_district_specs, load_mineral_systems
from geocymru.infer.neighbours import NeighbourIndex
from geocymru.infer.rules import access_type, depth_class, infer_commodities, match_system
from geocymru.infer.structure import prepare_structure, write_structure
from geocymru.infer.surface import landform, surface_expression
from geocymru.settings import NORMALIZED_DIR, REPORTS_DIR

EVIDENCE_PRIORITY = {"stated": 0, "observed": 1, "inferred": 2}

COMMODITY_COLUMNS = [
    "site_id", "commodity", "role", "evidence_class", "source_id",
    "source_record_id", "raw_value", "basis", "confidence", "model_ref",
    "is_inferred",
]


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _read_commodities() -> pl.DataFrame:
    stated = _load("site_commodities_stated.parquet")
    observed = _load("site_commodities_nmrw.parquet")
    frames = [frame for frame in (stated, observed) if frame.height]
    if not frames:
        return pl.DataFrame(schema={column: pl.String for column in COMMODITY_COLUMNS})
    return pl.concat(frames, how="vertical_relaxed").select(COMMODITY_COLUMNS)


def _dedupe_commodities(frame: pl.DataFrame) -> pl.DataFrame:
    if frame.height == 0:
        return frame
    return (
        frame.with_columns(
            pl.col("evidence_class").replace_strict(EVIDENCE_PRIORITY, default=9).alias("_priority")
        )
        .sort(
            ["site_id", "commodity", "_priority", "confidence"],
            descending=[False, False, False, True],
        )
        .unique(subset=["site_id", "commodity"], keep="first")
        .drop("_priority")
    )


def _by_site(frame: pl.DataFrame, column: str) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = collections.defaultdict(list)
    if frame.height == 0:
        return grouped
    for row in frame.to_dicts():
        grouped[row["site_id"]].append(row)
    return grouped


def _commodity_sets(frame: pl.DataFrame) -> dict[str, set[str]]:
    grouped: dict[str, set[str]] = collections.defaultdict(set)
    if frame.height == 0:
        return grouped
    for row in frame.select("site_id", "commodity").to_dicts():
        grouped[row["site_id"]].add(row["commodity"])
    return grouped


def _modal_text(rows: list[dict], field: str) -> str:
    counts = collections.Counter(
        str(row.get(field) or "") for row in rows if row.get(field)
    )
    return counts.most_common(1)[0][0] if counts else ""


def _observed_display(
    observed: dict[str, set[str]], stated: dict[str, set[str]]
) -> dict[str, set[str]]:
    """Observed codes add to the panel only when they are not already stated."""
    return {
        site_id: codes - stated.get(site_id, set())
        for site_id, codes in observed.items()
    }


def _apply_probe_hosts(
    host_by_site: dict[str, dict], probe_hosts: dict[str, dict]
) -> int:
    """Use a same-unit quarry probe only when the BGS host is missing or weak."""
    fallbacks = 0
    for site_id, probe in probe_hosts.items():
        if not (probe.get("period") or probe.get("lithology")):
            continue
        current = host_by_site.get(site_id)
        if current is not None and float(current.get("confidence") or 0.0) > 0.6:
            continue
        host_by_site[site_id] = {
            "unit_code": probe["unit_code"],
            "unit_name": probe["unit_name"],
            "period": probe["period"],
            "lithology": probe["lithology"],
            "type": current.get("type", "") if current else "",
            "process": current.get("process", "") if current else "",
            "environment": current.get("environment", "") if current else "",
            "method": "quarry_probe",
            "basis": f"rule:host.probe:{probe['association_id']}",
            "confidence": min(0.8, float(probe["confidence"])),
            "host_probe_id": probe["association_id"],
        }
        fallbacks += 1
    return fallbacks


def _refresh_joins(sites: pl.DataFrame) -> None:
    """Rebuild every join that inference reads, so a clean `infer` is whole."""
    build_site_geology(sites)
    build_districts(sites)
    build_quarry_exposure()
    build_heritage(sites)


def build_inference() -> dict[str, int]:
    sites = pl.read_parquet(NORMALIZED_DIR / "sites.parquet")
    # These joins are inputs to inference and were previously built only by
    # hand or by an older pipeline; refresh them so a clean `infer` is whole.
    _refresh_joins(sites)
    geology = _load("site_geology.parquet")
    terrain = _load("site_terrain.parquet")
    districts = _load("site_districts.parquet")
    features = _load("site_features.parquet")

    systems = load_mineral_systems()
    district_specs = load_district_specs()
    district_names = {
        district_id: str(spec.get("name") or district_id)
        for district_id, spec in district_specs.items()
    }

    geology_by_site = _by_site(geology, "site_id")
    terrain_by_site = {row["site_id"]: row for row in terrain.to_dicts()} if terrain.height else {}
    district_by_site = (
        {row["site_id"]: row for row in districts.to_dicts()} if districts.height else {}
    )
    features_by_site = _by_site(features, "site_id")

    commodities_frame = _read_commodities()
    stated_by_site = _commodity_sets(_load("site_commodities_stated.parquet"))
    observed_by_site = _commodity_sets(_load("site_commodities_nmrw.parquet"))
    # Show an observed commodity only when it adds to the stated set; a stated
    # commodity always wins the display. The union remains the anchor set.
    observed_display_by_site = _observed_display(observed_by_site, stated_by_site)
    # Structural anchors and neighbour inference use stated OR observed
    # commodities; only the published evidence fields are split by class.
    anchor_by_site: dict[str, set[str]] = collections.defaultdict(set)
    for source in (stated_by_site, observed_by_site):
        for site_id, codes in source.items():
            anchor_by_site[site_id] |= codes

    host_by_site: dict[str, dict] = {}
    for site_id, rows in geology_by_site.items():
        hosts = [row for row in rows if row["role"] == "host"]
        if hosts:
            host_by_site[site_id] = max(hosts, key=lambda row: row["confidence"])

    structure = prepare_structure(
        sites,
        geology_by_site,
        terrain_by_site,
        district_by_site,
        anchor_by_site,
        district_names,
    )
    host_probe_fallbacks = _apply_probe_hosts(
        host_by_site, structure.probe_host_by_site
    )
    neighbour_index = NeighbourIndex(
        sites.to_dicts(),
        dict(anchor_by_site),
        host_by_site,
        district_by_site,
        trends_by_site=structure.trend_by_site,
    )
    unresolved_before = sum(
        1 for site in sites.to_dicts() if not anchor_by_site.get(site["site_id"])
    )

    inferred_rows: list[dict] = []
    conflict_rows: list[dict] = []
    working_rows: list[dict] = []
    surface_rows: list[dict] = []
    inference_rows: list[dict] = []

    for site in sites.to_dicts():
        site_id = site["site_id"]
        host = host_by_site.get(site_id, {})
        ground = terrain_by_site.get(site_id, {})
        district = district_by_site.get(site_id, {"district_id": "unassigned"})
        district_id = district["district_id"]
        district_system = district_specs.get(district_id, {}).get("system_id")
        site_features = features_by_site.get(site_id, [])
        feature_types = {row["feature_type"] for row in site_features}
        feature_period = _modal_text(site_features, "feature_period")
        feature_period_precision = _modal_text(
            site_features, "feature_period_precision"
        )
        heritage_evidence = _modal_text(site_features, "evidence_class")
        anchor_set = anchor_by_site.get(site_id, set())
        stated_set = stated_by_site.get(site_id, set())
        observed_set = observed_display_by_site.get(site_id, set())

        style_id, style_basis, style_conf = match_system(
            site, host, anchor_set, district_system, systems
        )
        host_period = (host.get("period") or "").casefold()
        host_lithology = (host.get("lithology") or "").casefold()
        system = systems.get(style_id, {})
        host_match = any(
            value.casefold() in host_period for value in system.get("host_periods", [])
        ) or any(
            value.casefold() in host_lithology for value in system.get("host_lithologies", [])
        )
        landform_class = landform(
            ground.get("tpi_100m"), ground.get("slope_deg"),
            site.get("site_type") or "unknown", ground.get("roughness"),
        )
        system_access = systems.get(district_system or "", {}).get("access_style", "")
        access, access_basis, access_conf = access_type(
            site, feature_types, district_id, landform_class,
            ground.get("slope_deg"), anchor_set, system_access,
        )
        depth, depth_min, depth_max, depth_basis, depth_conf = depth_class(
            access, district_id, anchor_set
        )
        surface, surface_conf = surface_expression(
            access, landform_class, feature_types, site.get("site_type") or ""
        )

        system_commodities = set(systems.get(district_system or "", {}).get("commodities", []))
        if district_system and anchor_set and not (anchor_set & system_commodities):
            conflict_rows.append(
                {
                    "site_id": site_id,
                    "name": site["canonical_name"],
                    "district_id": district_id,
                    "district_system": district_system,
                    "commodities": ",".join(sorted(anchor_set)),
                }
            )

        support = (
            neighbour_index.support(
                site, site.get("site_type") or "unknown", district_id, host, district_system
            )
            if not anchor_set
            else None
        )
        for row in infer_commodities(
            site, host, district_system, systems, anchor_set, support
        ):
            inferred_rows.append(
                {
                    "site_id": site_id,
                    "commodity": row["commodity"],
                    "role": row["role"],
                    "evidence_class": "inferred",
                    "source_id": "geocymru",
                    "source_record_id": site_id,
                    "raw_value": "",
                    "basis": row["basis"],
                    "confidence": row["confidence"],
                    "model_ref": district_system or "",
                    "is_inferred": True,
                }
            )

        working_rows.append(
            {
                "site_id": site_id,
                "access_type": access,
                "access_detail": ",".join(sorted(feature_types)),
                "depth_class": depth,
                "depth_min_m": depth_min,
                "depth_max_m": depth_max,
                "style_id": style_id,
                "working_geometry": "",
                "basis": f"{access_basis};{depth_basis};{style_basis}",
                "confidence": round(min(access_conf, depth_conf, style_conf), 2),
                "model_ref": district_system or "",
                "is_inferred": True,
            }
        )
        surface_rows.append(
            {
                "site_id": site_id,
                "terrain_position": landform_class,
                "landform_class": landform_class,
                "surface_expression": surface,
                "spoil_present": "spoil" in feature_types,
                "adit_present": "adit" in feature_types,
                "shaft_present": "shaft" in feature_types,
                "leat_present": "leat" in feature_types,
                "incline_present": "incline" in feature_types,
                "n_features": len(feature_types),
                "basis": "aggregate:site_features+dem:lidar_dtm_1m",
                "confidence": round(min(0.85, max(surface_conf, 0.4)), 2),
            }
        )
        inferred_here = [row["commodity"] for row in inferred_rows if row["site_id"] == site_id]
        host_source = (
            "probe"
            if host.get("method") == "quarry_probe"
            else "bgs"
            if host
            else "none"
        )
        host_probe_id = str(host.get("host_probe_id") or "") if host else ""
        host_basis = str(host.get("basis") or "") if host else ""
        inference_rows.append(
            {
                "site_id": site_id,
                "district_id": district_id,
                "access_type": access,
                "depth_class": depth,
                "style_id": style_id,
                "landform": landform_class,
                "surface_expression": surface,
                "host_period": host.get("period") or "",
                "host_lithology": host.get("lithology") or "",
                "feature_period": feature_period,
                "feature_period_precision": feature_period_precision,
                "heritage_evidence": heritage_evidence,
                "host_system_match": host_match,
                "host_source": host_source,
                "host_probe_id": host_probe_id,
                "host_basis": host_basis,
                "commodities_stated": sorted(stated_set),
                "commodities_observed": sorted(observed_set),
                "commodities_inferred": sorted(set(inferred_here)),
                "confidence": round(min(access_conf, depth_conf, style_conf), 2),
                "basis": f"{access_basis};{depth_basis};{style_basis}",
            }
        )

    all_commodities = _dedupe_commodities(
        pl.concat(
            [commodities_frame, pl.DataFrame(inferred_rows, schema={
                "site_id": pl.String, "commodity": pl.String, "role": pl.String,
                "evidence_class": pl.String, "source_id": pl.String,
                "source_record_id": pl.String, "raw_value": pl.String,
                "basis": pl.String, "confidence": pl.Float64,
                "model_ref": pl.String, "is_inferred": pl.Boolean,
            })],
            how="vertical_relaxed",
        )
    ) if inferred_rows else commodities_frame
    all_commodities.write_parquet(NORMALIZED_DIR / "site_commodities.parquet")

    resolved_sites = set(all_commodities["site_id"].to_list())
    unresolved_after = sites.height - len(resolved_sites)
    coverage_rows = [
        {"metric": "unresolved", "before": unresolved_before, "after": unresolved_after}
    ]
    for site_type in sorted({site["site_type"] for site in sites.to_dicts()}):
        before = sum(
            1
            for site in sites.to_dicts()
            if site["site_type"] == site_type and not stated_by_site.get(site["site_id"])
        )
        after = sum(
            1
            for site in sites.to_dicts()
            if site["site_type"] == site_type and site["site_id"] not in resolved_sites
        )
        coverage_rows.append(
            {"metric": f"unresolved_{site_type}", "before": before, "after": after}
        )
    pl.DataFrame(coverage_rows).write_csv(REPORTS_DIR / "commodity_coverage.csv")

    workings = pl.DataFrame(working_rows)
    surfaces = pl.DataFrame(surface_rows)
    inference = pl.DataFrame(inference_rows)
    workings.write_parquet(NORMALIZED_DIR / "site_workings.parquet")
    surfaces.write_parquet(NORMALIZED_DIR / "site_surface.parquet")
    inference.write_parquet(NORMALIZED_DIR / "site_inference.parquet")
    structure_counts = write_structure(structure)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(conflict_rows).write_csv(REPORTS_DIR / "inference_conflicts.csv")

    profiles = _district_profiles(
        sites, all_commodities, inference, surfaces, ground_by_site=terrain_by_site,
        district_specs=district_specs, systems=systems,
    )
    profiles.write_parquet(NORMALIZED_DIR / "district_profiles.parquet")
    (NORMALIZED_DIR / "district_profiles.json").write_bytes(
        orjson.dumps(profiles.to_dicts(), option=orjson.OPT_INDENT_2)
    )
    return {
        "sites": sites.height,
        "commodity_rows": all_commodities.height,
        "inferred_commodities": len(inferred_rows),
        "unresolved_before": unresolved_before,
        "unresolved_after": unresolved_after,
        "conflicts": len(conflict_rows),
        "districts": profiles.height,
        "host_probe_fallbacks": host_probe_fallbacks,
        **structure_counts,
    }


def _top(values: list[str], limit: int = 3) -> list[str]:
    return [value for value, _ in collections.Counter(values).most_common(limit) if value]


def _district_profiles(
    sites: pl.DataFrame,
    commodities: pl.DataFrame,
    inference: pl.DataFrame,
    surfaces: pl.DataFrame,
    *,
    ground_by_site: dict[str, dict],
    district_specs: dict[str, dict],
    systems: dict[str, dict],
) -> pl.DataFrame:
    membership = pl.read_parquet(NORMALIZED_DIR / "site_districts.parquet")
    site_district = {row["site_id"]: row["district_id"] for row in membership.to_dicts()}
    commodity_by_site = _by_site(commodities, "site_id")
    inference_by_site = {row["site_id"]: row for row in inference.to_dicts()}
    surface_by_site = {row["site_id"]: row for row in surfaces.to_dicts()}

    rows = []
    for district_id, spec in district_specs.items():
        members = [
            site
            for site in sites.to_dicts()
            if site_district.get(site["site_id"]) == district_id
        ]
        if not members:
            continue
        site_ids = {site["site_id"] for site in members}
        commodity_counts = collections.Counter()
        inferred_counts = collections.Counter()
        for site_id in site_ids:
            for row in commodity_by_site.get(site_id, []):
                counter = (
                    inferred_counts
                    if row["evidence_class"] == "inferred"
                    else commodity_counts
                )
                counter[row["commodity"]] += 1
        styles = collections.Counter(
            inference_by_site[sid]["style_id"] for sid in site_ids if sid in inference_by_site
        )
        access = collections.Counter(
            inference_by_site[sid]["access_type"] for sid in site_ids if sid in inference_by_site
        )
        depth = collections.Counter(
            inference_by_site[sid]["depth_class"] for sid in site_ids if sid in inference_by_site
        )
        surface = collections.Counter(
            surface_by_site[sid]["surface_expression"] for sid in site_ids if sid in surface_by_site
        )
        periods = collections.Counter(
            inference_by_site[sid]["host_period"] for sid in site_ids
            if sid in inference_by_site and inference_by_site[sid]["host_period"]
        )
        elevations = [
            ground_by_site[sid]["elevation_m"]
            for sid in site_ids
            if sid in ground_by_site and ground_by_site[sid].get("elevation_m") is not None
        ]
        years = [site["first_year"] for site in members if site.get("first_year")]
        top_system = styles.most_common(1)[0][0] if styles else "unknown"
        system_name = systems.get(top_system, {}).get("name", top_system)
        style_text = systems.get(top_system, {}).get("surface_expression", "unknown")
        narrative = (
            f"{spec['name']}: {len(members)} sites. "
            f"Main commodities: {', '.join(_top(list(commodity_counts.elements())))}. "
            f"Host periods: {', '.join(_top(list(periods.elements())))}. "
            f"Inferred style: {system_name}. "
            f"Access: {', '.join(_top(list(access.elements())))}. "
            f"Depth class: {', '.join(_top(list(depth.elements())))}. "
            f"Surface: {', '.join(_top(list(surface.elements())))} ({style_text})."
        )
        coverage = len(elevations) / len(members)
        rows.append(
            {
                "district_id": district_id,
                "name": spec["name"],
                "kind": spec["kind"],
                "n_sites": len(members),
                "commodities": orjson.dumps(dict(commodity_counts.most_common(10))).decode(),
                "inferred_commodities": orjson.dumps(
                    dict(inferred_counts.most_common(10))
                ).decode(),
                "styles": orjson.dumps(dict(styles.most_common(5))).decode(),
                "access_mix": orjson.dumps(dict(access.most_common(5))).decode(),
                "depth_mix": orjson.dumps(dict(depth.most_common(5))).decode(),
                "surface_mix": orjson.dumps(dict(surface.most_common(5))).decode(),
                "elevation_min": round(min(elevations), 1) if elevations else None,
                "elevation_median": (
                    round(sorted(elevations)[len(elevations) // 2], 1) if elevations else None
                ),
                "elevation_max": round(max(elevations), 1) if elevations else None,
                "first_year": min(years) if years else None,
                "last_year": max(years) if years else None,
                "confidence": round(min(0.8, len(members) / 50) * (0.7 + 0.3 * coverage), 2),
                "basis": "aggregate:site_commodities+site_workings+site_surface+site_terrain",
                "model_ref": spec["system_id"],
                "citation": spec["citation"],
                "narrative": narrative,
            }
        )
    return pl.DataFrame(rows)
