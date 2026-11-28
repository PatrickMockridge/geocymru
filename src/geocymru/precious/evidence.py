# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Build province-level evidence from existing Geocymru tables."""

from __future__ import annotations

import collections
import itertools
import math

import orjson
import polars as pl
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import shape
from shapely.ops import transform as shapely_transform

from geocymru.precious.config import load_precious_config
from geocymru.precious.models import PreciousConfig, ProvinceSpec
from geocymru.settings import NORMALIZED_DIR

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)

CRITERIA = (
    "host_match",
    "fault_proximity",
    "fault_density",
    "igneous",
    "known_occurrence",
    "pathfinder",
    "workings",
    "surface_indicator",
    "terrain",
)


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _by_site(frame: pl.DataFrame, column: str = "site_id") -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = collections.defaultdict(list)
    if frame.height == 0:
        return grouped
    for row in frame.to_dicts():
        grouped[row[column]].append(row)
    return grouped


def _interp(value: float | None, points: list[tuple[float, float]]) -> float:
    if value is None or not math.isfinite(value):
        return 0.0
    ordered = sorted(points)
    if value <= ordered[0][0]:
        return ordered[0][1]
    for (x0, y0), (x1, y1) in itertools.pairwise(ordered):
        if value <= x1:
            ratio = (value - x0) / (x1 - x0) if x1 != x0 else 0.0
            return y0 + (y1 - y0) * ratio
    return ordered[-1][1]


def _norm(value: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    return max(0.0, min(1.0, (value - low) / (high - low)))


def _province_geometry(districts: pl.DataFrame, district_ids: list[str]):
    rows = districts.filter(pl.col("district_id").is_in(district_ids))
    if rows.height == 0:
        return None
    geoms = [wkt.loads(value) for value in rows["geom_wkt"].to_list()]
    result = geoms[0]
    for geom in geoms[1:]:
        result = result.union(geom)
    return result


def _fault_density(province_geom, faults: pl.DataFrame) -> float | None:
    if province_geom is None or faults.height == 0:
        return None
    province_bng = shapely_transform(_TO_BNG.transform, province_geom)
    area_km2 = province_bng.area / 1_000_000
    if area_km2 <= 0:
        return None
    length_m = 0.0
    for value in faults["wkt"].to_list():
        line = shapely_transform(_TO_BNG.transform, wkt.loads(value))
        if line.intersects(province_bng):
            length_m += line.intersection(province_bng).length
    return round(length_m / 1000 / area_km2, 4)


def _geosite_names(kind: str) -> list[dict]:
    path = NORMALIZED_DIR / f"designations_{kind}.geojson"
    if not path.exists():
        return []
    payload = orjson.loads(path.read_bytes())
    rows = []
    for feature in payload.get("features", []):
        props = feature.get("properties") or {}
        geometry = feature.get("geometry")
        if not geometry:
            continue
        rows.append(
            {
                "name": props.get("name") or "",
                "block": props.get("block") or "",
                "geometry": shape(geometry),
            }
        )
    return rows


def _indicator_evidence(
    config: PreciousConfig, province: ProvinceSpec, province_geom, geosites: list[dict]
) -> tuple[int, list[dict]]:
    count = 0
    details: list[dict] = []
    for indicator in config.indicators:
        if indicator.province_id != province.id:
            continue
        count += 1
        details.append(
            {
                "kind": indicator.kind,
                "name": indicator.name,
                "lon": indicator.lon,
                "lat": indicator.lat,
                "citation_ids": indicator.citation_ids,
            }
        )
    if province_geom is not None:
        for site in geosites:
            if site["geometry"].intersects(province_geom):
                count += 1
                details.append(
                    {
                        "kind": "geosite",
                        "name": site["name"],
                        "block": site["block"],
                        "citation_ids": [],
                    }
                )
    return count, details


def _candidate(
    site: dict,
    commodities: list[dict],
    candidates: dict,
) -> bool:
    if site.get("site_type") not in candidates.get("site_types", []):
        return False
    codes = {
        row["commodity"]
        for row in commodities
        if row.get("evidence_class") in {"stated", "observed"}
    }
    excluded = set(candidates.get("exclude_commodities", []))
    return not (codes and codes <= excluded)


def _known_targets(commodities: list[dict], targets: set[str]) -> set[str]:
    return {
        row["commodity"]
        for row in commodities
        if row.get("evidence_class") in {"stated", "observed"} and row.get("commodity") in targets
    }


def build_evidence(
    config: PreciousConfig | None = None,
) -> tuple[dict[str, dict], list[dict]]:
    """Return per-province evidence plus a flat list of evidence rows."""
    config = config or load_precious_config()
    sites = _load("sites.parquet")
    districts = _load("districts.parquet")
    site_districts = _load("site_districts.parquet")
    commodities = _load("site_commodities.parquet")
    geology = _load("site_geology.parquet")
    features = _load("site_features.parquet")
    terrain = _load("site_terrain.parquet")
    faults = _load("geology_faults.parquet")
    geosites = _geosite_names("gcr") + _geosite_names("rigs")

    commodity_by_site = _by_site(commodities)
    geology_by_site = _by_site(geology)
    features_by_site = _by_site(features)
    terrain_by_site = {row["site_id"]: row for row in terrain.to_dicts()}
    district_by_site = {row["site_id"]: row["district_id"] for row in site_districts.to_dicts()}
    site_rows = {row["site_id"]: row for row in sites.to_dicts()}
    models = {model.id: model for model in config.models}

    evidence_rows: list[dict] = []
    result: dict[str, dict] = {}
    for province in config.provinces:
        district_ids = set(province.district_ids)
        members = [
            {**site_rows[site_id], "district_id": district_id}
            for site_id, district_id in district_by_site.items()
            if district_id in district_ids and site_id in site_rows
        ]
        candidates = [
            site
            for site in members
            if _candidate(
                site,
                commodity_by_site.get(site["site_id"], []),
                config.assumptions.candidates.model_dump(),
            )
        ]
        targets = set(province.targets)
        known = [
            site
            for site in candidates
            if _known_targets(commodity_by_site.get(site["site_id"], []), targets)
        ]
        primary_model = models.get(province.deposit_models[0])
        host_periods = [
            value.casefold() for value in (primary_model.host_periods if primary_model else [])
        ]
        host_lithologies = [
            value.casefold() for value in (primary_model.host_lithologies if primary_model else [])
        ]

        host_hits = 0
        fault_distances: list[float] = []
        igneous_hits = 0
        workings_hits = 0
        slope_values: list[float] = []
        relief_values: list[float] = []
        for site in candidates:
            rows = geology_by_site.get(site["site_id"], [])
            host_rows = [row for row in rows if row.get("role") == "host"]
            if host_rows:
                host = max(host_rows, key=lambda row: row.get("confidence") or 0)
                period = (host.get("period") or "").casefold()
                lithology = (host.get("lithology") or "").casefold()
                if any(value in period for value in host_periods) or any(
                    value in lithology for value in host_lithologies
                ):
                    host_hits += 1
                if (host.get("type") or "").casefold() == "igneous" or any(
                    token in lithology for token in ("igneous", "lava", "tuff", "greenstone")
                ):
                    igneous_hits += 1
                if host.get("fault_distance_m") is not None:
                    fault_distances.append(float(host["fault_distance_m"]))
            feature_types = {
                row.get("feature_type") for row in features_by_site.get(site["site_id"], [])
            }
            if feature_types & {"adit", "shaft", "spoil", "leat", "incline"}:
                workings_hits += 1
            ground = terrain_by_site.get(site["site_id"], {})
            if ground.get("slope_deg") is not None:
                slope_values.append(float(ground["slope_deg"]))
            if ground.get("relief_300m") is not None:
                relief_values.append(float(ground["relief_300m"]))

        count = max(len(candidates), 1)
        host_match = host_hits / count if candidates else 0.0
        known_occurrence = (
            len(known)
            / max(
                (
                    districts.filter(pl.col("district_id").is_in(list(district_ids)))[
                        "area_km2"
                    ].sum()
                    or 1.0
                ),
                1.0,
            )
            * 100
        )
        fault_proximity_value = (
            sum(fault_distances) / len(fault_distances) if fault_distances else None
        )
        fault_proximity = _interp(
            fault_proximity_value,
            [(0, 1.0), (500, 0.75), (1000, 0.5), (2000, 0.2), (5000, 0.0)],
        )
        province_geom = _province_geometry(districts, province.district_ids)
        density_value = _fault_density(province_geom, faults)
        fault_density = _norm(density_value or 0.0, 0.0, 0.8)
        pathfinder_hits = sum(
            1
            for site in candidates
            if {
                row["commodity"]
                for row in commodity_by_site.get(site["site_id"], [])
                if row.get("evidence_class") in {"stated", "observed"}
            }
            & set(config.assumptions.candidates.pathfinder_commodities)
        )
        pathfinder = pathfinder_hits / count if candidates else 0.0
        igneous = _norm(igneous_hits / count if candidates else 0.0, 0.0, 0.5)
        workings = workings_hits / count if candidates else 0.0
        indicator_count, indicator_details = _indicator_evidence(
            config, province, province_geom, geosites
        )
        surface_indicator = min(1.0, indicator_count / 3)
        slope = sum(slope_values) / len(slope_values) if slope_values else None
        relief = sum(relief_values) / len(relief_values) if relief_values else None
        terrain_score = (_norm(slope or 0.0, 0.0, 20.0) + _norm(relief or 0.0, 0.0, 150.0)) / 2

        values = {
            "host_match": (host_match, bool(candidates and geology_by_site)),
            "fault_proximity": (
                fault_proximity,
                fault_proximity_value is not None,
            ),
            "fault_density": (fault_density, density_value is not None),
            "igneous": (igneous, bool(candidates and geology_by_site)),
            "known_occurrence": (
                _norm(float(known_occurrence), 0.0, 8.0),
                True,
            ),
            "pathfinder": (pathfinder, bool(candidates)),
            "workings": (workings, bool(candidates and features_by_site)),
            "surface_indicator": (surface_indicator, indicator_count > 0),
            "terrain": (terrain_score, bool(slope_values or relief_values)),
        }
        result[province.id] = {
            "spec": province,
            "model": primary_model,
            "candidates": candidates,
            "known": known,
            "known_counts": collections.Counter(
                row["commodity"]
                for site in known
                for row in commodity_by_site.get(site["site_id"], [])
                if row.get("evidence_class") in {"stated", "observed"}
                and row.get("commodity") in targets
            ),
            "values": values,
            "indicator_details": indicator_details,
            "geometry": province_geom,
        }

        for criterion in CRITERIA:
            score, known_flag = values[criterion]
            evidence_rows.append(
                {
                    "evidence_id": f"pev:{province.id.split(':')[-1]}:{criterion}",
                    "province_id": province.id,
                    "fairway_id": "",
                    "criterion": criterion,
                    "layer": _layer_for(criterion),
                    "value": round(float(score), 4),
                    "value_text": "",
                    "present": bool(score > 0),
                    "weight": 0.0,
                    "contribution": 0.0,
                    "known": bool(known_flag),
                    "resolution": _resolution_for(criterion),
                    "source_id": _source_for(criterion),
                    "citation_ids": ";".join(province.citation_ids),
                    "note": "",
                    "basis": f"aggregate:{_layer_for(criterion)}",
                }
            )
    return result, evidence_rows


def _layer_for(criterion: str) -> str:
    return {
        "host_match": "bgs625k_bedrock",
        "fault_proximity": "bgs625k_faults",
        "fault_density": "bgs625k_faults",
        "igneous": "bgs625k_bedrock",
        "known_occurrence": "minescan+metal_mines+nmrw",
        "pathfinder": "minescan+metal_mines+nmrw",
        "workings": "nmrw",
        "surface_indicator": "gcr+rigs+bgs625k+curated",
        "terrain": "lidar_dtm_1m",
    }.get(criterion, "unknown")


def _resolution_for(criterion: str) -> str:
    return {
        "host_match": "1:625000",
        "fault_proximity": "1:625000",
        "fault_density": "1:625000",
        "igneous": "1:625000",
        "known_occurrence": "site",
        "pathfinder": "site",
        "workings": "site",
        "surface_indicator": "1:625000 / site",
        "terrain": "1 m DTM, 500 m window",
    }.get(criterion, "unknown")


def _source_for(criterion: str) -> str:
    return {
        "host_match": "bgs_625k",
        "fault_proximity": "bgs_625k",
        "fault_density": "bgs_625k",
        "igneous": "bgs_625k",
        "known_occurrence": "geocymru_curated",
        "pathfinder": "geocymru_curated",
        "workings": "nmrw",
        "surface_indicator": "geocymru_curated",
        "terrain": "lidar_wales",
    }.get(criterion, "geocymru_curated")
