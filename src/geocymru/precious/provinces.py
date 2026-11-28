# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Province geometry, confidence fairways, site clusters and surface indicators."""

from __future__ import annotations

import collections
import math

import numpy as np
import polars as pl
from pyproj import Geod, Transformer
from shapely import make_valid, wkt
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union

from geocymru.precious.models import PreciousConfig, ProvinceSpec
from geocymru.settings import NORMALIZED_DIR

GEOD = Geod(ellps="WGS84")
_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
_TO_WGS = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
DEPTHS = {
    "surface": ("surface_0_30m", 0, 30),
    "shallow": ("shallow_0_100m", 0, 100),
    "shallow_to_moderate": ("moderate_30_300m", 30, 300),
    "moderate": ("moderate_30_300m", 30, 300),
    "moderate_to_deep": ("deep_100_500m", 100, 500),
    "deep": ("deep_100_500m", 100, 500),
}


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _parts(geometry) -> list[Polygon]:
    geometry = make_valid(geometry)
    if geometry.is_empty:
        return []
    if isinstance(geometry, Polygon):
        return [geometry]
    if isinstance(geometry, MultiPolygon):
        return list(geometry.geoms)
    return [part for part in getattr(geometry, "geoms", []) if isinstance(part, Polygon)]


def _area_km2(geometry_bng) -> float:
    return round(abs(geometry_bng.area) / 1_000_000, 3)


def province_geometry(districts: pl.DataFrame, province: ProvinceSpec):
    rows = districts.filter(pl.col("district_id").is_in(province.district_ids))
    if rows.height == 0:
        return None
    return make_valid(unary_union([wkt.loads(value) for value in rows["geom_wkt"].to_list()]))


def _host_mask(province_geom, model, bedrock: pl.DataFrame):
    if province_geom is None or bedrock.height == 0 or model is None:
        return province_geom
    periods = [value.casefold() for value in model.host_periods]
    lithologies = [value.casefold() for value in model.host_lithologies]
    selected = []
    for row in bedrock.to_dicts():
        period = (row.get("PERIOD") or "").casefold()
        lithology = (row.get("LITHOLOGY") or "").casefold()
        if any(value in period for value in periods) or any(
            value in lithology for value in lithologies
        ):
            geom = wkt.loads(row["wkt"])
            if geom.intersects(province_geom):
                selected.append(geom)
    if not selected:
        return province_geom
    mask = make_valid(unary_union(selected))
    clipped = make_valid(mask.intersection(province_geom))
    return clipped if not clipped.is_empty else province_geom


def _depth(
    known: list[dict], workings: dict[str, dict], model
) -> tuple[str, int | None, int | None]:
    classes = [
        workings.get(site["site_id"], {}).get("depth_class")
        for site in known
        if workings.get(site["site_id"], {}).get("depth_class")
    ]
    if classes:
        depth = str(collections.Counter(classes).most_common(1)[0][0])
        ranges = {
            "surface_0_30m": (0, 30),
            "shallow_0_100m": (0, 100),
            "moderate_30_300m": (30, 300),
            "deep_100_500m": (100, 500),
            "unknown": (None, None),
        }
        low, high = ranges.get(depth, (None, None))
        return depth, low, high
    band = str(model.depth_band) if model else "shallow_to_moderate"
    depth, low, high = DEPTHS.get(band, ("unknown", None, None))
    return depth, low, high


def _trend(points: list[tuple[float, float]]) -> float:
    if len(points) < 2:
        return 0.0
    xs = np.array([point[0] for point in points])
    ys = np.array([point[1] for point in points])
    xs = xs - xs.mean()
    ys = ys - ys.mean()
    angle = math.degrees(math.atan2(float(np.sum(xs * ys)), float(np.sum(xs * xs))))
    return round(angle % 180, 1)


def build_fairways(
    config: PreciousConfig,
    province_data: dict[str, dict],
    districts: pl.DataFrame,
    bedrock: pl.DataFrame,
    faults: pl.DataFrame,
    workings: pl.DataFrame,
) -> list[dict]:
    work_by_site = {row["site_id"]: row for row in workings.to_dicts()}
    rows: list[dict] = []
    for _province_id, data in province_data.items():
        province = data["spec"]
        model = data["model"]
        geometry = data["geometry"]
        if geometry is None:
            continue
        province_bng = shapely_transform(_TO_BNG.transform, geometry)
        known = data["known"]
        host_mask = _host_mask(geometry, model, bedrock)
        if known:
            buffers = []
            for site in known:
                lon, lat = site.get("lon"), site.get("lat")
                if lon is None or lat is None:
                    continue
                point = shapely_transform(_TO_BNG.transform, Point(float(lon), float(lat)))
                buffers.append(point.buffer(750))
            base = unary_union(buffers) if buffers else province_bng
            base = base.intersection(province_bng)
            if host_mask is not None:
                host_bng = shapely_transform(_TO_BNG.transform, host_mask)
                narrowed = base.intersection(host_bng)
                if not narrowed.is_empty:
                    base = narrowed
        else:
            province_faults = []
            for value in faults["wkt"].to_list():
                line = shapely_transform(_TO_BNG.transform, wkt.loads(value))
                if line.intersects(province_bng):
                    province_faults.append(line)
            base = (
                unary_union([line.buffer(500) for line in province_faults]).intersection(
                    province_bng
                )
                if province_faults
                else province_bng
            )
        parts = [part for part in _parts(base) if _area_km2(part) >= 0.05]
        if not parts:
            parts = [part for part in _parts(province_bng) if _area_km2(part) >= 0.05][:1]
        depth, depth_low, depth_high = _depth(known, work_by_site, model)
        trend = _trend(
            [
                (float(site["lon"]), float(site["lat"]))
                for site in known
                if site.get("lon") is not None and site.get("lat") is not None
            ]
        )
        parts.sort(key=lambda part: part.area, reverse=True)
        for index, part in enumerate(parts[:8]):
            area = _area_km2(part)
            known_here = sum(
                1
                for site in known
                if site.get("lon") is not None
                and site.get("lat") is not None
                and part.contains(
                    shapely_transform(
                        _TO_BNG.transform, Point(float(site["lon"]), float(site["lat"]))
                    )
                )
            )
            confidence = round(min(0.85, data["confidence"] * (0.9 if known_here else 0.65)), 2)
            rows.append(
                {
                    "fairway_id": f"pfw:{province.id.split(':', 1)[1]}:{index + 1}",
                    "province_id": province.id,
                    "name": f"{province.name} fairway {index + 1}",
                    "confidence": confidence,
                    "confidence_band": band(confidence),
                    "favourability": round(data["favourability"], 3),
                    "area_km2": area,
                    "length_km": round(math.sqrt(area) * 1.5, 2),
                    "width_m": 1500,
                    "trend_deg": trend,
                    "depth_class": depth,
                    "depth_min_m": depth_low,
                    "depth_max_m": depth_high,
                    "n_known_sites": known_here,
                    "citation_ids": ";".join(province.citation_ids),
                    "geom_wkt": shapely_transform(_TO_WGS.transform, part).wkt,
                    "basis": f"model:{model.id if model else 'unknown'};buffer:750m;host:intersect",
                }
            )
    return rows


def build_clusters(
    province_data: dict[str, dict],
    production_sites: set[str],
    features_by_site: dict[str, list[dict]],
) -> list[dict]:
    rows: list[dict] = []
    for _province_id, data in province_data.items():
        province = data["spec"]
        candidates = data["candidates"]
        if not candidates:
            continue
        points = []
        for site in candidates:
            if site.get("lon") is None or site.get("lat") is None:
                continue
            points.append(
                (
                    site,
                    shapely_transform(
                        _TO_BNG.transform, Point(float(site["lon"]), float(site["lat"]))
                    ),
                )
            )
        if len(points) < 5:
            continue
        merged = unary_union([point.buffer(1000) for _, point in points])
        parts = [part for part in _parts(merged) if _area_km2(part) >= 0.1]
        parts.sort(key=lambda part: part.area, reverse=True)
        for index, part in enumerate(parts[:6]):
            inside = [site for site, point in points if part.contains(point)]
            if len(inside) < 5:
                continue
            small = 0
            recorded = 0
            sparse = 0
            for site in inside:
                feature_count = len(features_by_site.get(site["site_id"], []))
                is_small = feature_count <= 1 and site.get("site_type") in {
                    "workings",
                    "mineralisation",
                }
                small += int(is_small)
                recorded += int(site["site_id"] in production_sites)
                sparse += int(
                    is_small
                    and site["site_id"] not in production_sites
                    and (site.get("n_sources") or 0) <= 1
                )
            sparsity = sparse / len(inside)
            recorded_fraction = recorded / len(inside)
            completeness = sum(min(1.0, (site.get("n_sources") or 0) / 2) for site in inside) / len(
                inside
            )
            under = min(
                1.0, 0.65 * sparsity + 0.25 * (1 - recorded_fraction) + 0.10 * (1 - completeness)
            )
            confidence = round(min(0.85, 0.35 + 0.5 * under), 2)
            rows.append(
                {
                    "cluster_id": f"pcl:{province.id.split(':', 1)[1]}:{index + 1}",
                    "province_id": province.id,
                    "name": f"{province.name} cluster {index + 1}",
                    "n_sites": len(inside),
                    "n_small": small,
                    "n_recorded": recorded,
                    "recorded_fraction": round(recorded_fraction, 3),
                    "data_completeness": round(completeness, 3),
                    "cluster_sparsity": round(sparsity, 3),
                    "underreporting_score": round(under, 3),
                    "confidence": confidence,
                    "citation_ids": ";".join(province.citation_ids),
                    "geom_wkt": shapely_transform(_TO_WGS.transform, part).wkt,
                    "basis": "spatial:site_districts+site_features+production_ledger",
                }
            )
    return rows


def _igneous_kind(base_term: str, lithology: str) -> str:
    text = f"{base_term} {lithology}".casefold()
    if "felsic intrusive" in text:
        return "felsic_intrusion"
    if "mafic extrusive" in text or "basalt" in text or "mafic lava" in text:
        return "basalt_lava"
    if "felsic extrusive" in text or "rhyolite" in text:
        return "rhyolite_tuff"
    if "mafic intrusive" in text or "dolerite" in text:
        return "mafic_intrusion"
    if "ultramafic" in text:
        return "ultramafic_intrusion"
    return "igneous_unit"


def build_indicators(
    config: PreciousConfig,
    province_data: dict[str, dict],
    bedrock: pl.DataFrame,
    faults: pl.DataFrame,
) -> list[dict]:
    rows: list[dict] = []
    for _province_id, data in province_data.items():
        province = data["spec"]
        geometry = data["geometry"]
        if geometry is None:
            continue
        for indicator in config.indicators:
            if indicator.province_id != province.id:
                continue
            rows.append(
                {
                    "indicator_id": indicator.id,
                    "province_id": province.id,
                    "kind": indicator.kind,
                    "name": indicator.name,
                    "description": indicator.description,
                    "lon": indicator.lon,
                    "lat": indicator.lat,
                    "geom_wkt": Point(indicator.lon, indicator.lat).wkt,
                    "evidence_class": "curated",
                    "confidence": indicator.confidence,
                    "resolution": "site",
                    "source_id": "geocymru_curated",
                    "citation_ids": ";".join(indicator.citation_ids),
                    "basis": "curated:surface_indicators",
                }
            )
        for row in bedrock.to_dicts():
            if (row.get("TYPE") or "").casefold() != "igneous":
                continue
            geom = wkt.loads(row["wkt"])
            if not geom.intersects(geometry):
                continue
            clipped = make_valid(geom.intersection(geometry))
            if clipped.is_empty:
                continue
            centroid = clipped.centroid
            base_term = row.get("BASE_TERM") or "Igneous unit"
            period = row.get("PERIOD") or "unknown"
            rows.append(
                {
                    "indicator_id": (
                        f"pind:{province.id.split(':', 1)[1]}:"
                        f"{row.get('LEX_RCS', 'igneous')}:{len(rows)}"
                    ),
                    "province_id": province.id,
                    "kind": _igneous_kind(
                        row.get("BASE_TERM") or "", row.get("LITHOLOGY") or ""
                    ),
                    "name": f"{base_term} ({period})",
                    "description": row.get("LITHOLOGY") or "",
                    "lon": round(centroid.x, 5),
                    "lat": round(centroid.y, 5),
                    "geom_wkt": centroid.wkt,
                    "evidence_class": "observed",
                    "confidence": 0.6,
                    "resolution": "1:625000",
                    "source_id": "bgs_625k",
                    "citation_ids": "cite-source-bgs625k",
                    "basis": "spatial:bgs625k:bedrock:igneous",
                }
            )
        for value in faults["wkt"].to_list():
            line = wkt.loads(value)
            if not line.intersects(geometry):
                continue
            clipped = line.intersection(geometry)
            if clipped.is_empty:
                continue
            # Sample the line's midpoint; the full fault layer is already on the map.
            midpoint = clipped.interpolate(0.5, normalized=True)
            rows.append(
                {
                    "indicator_id": f"pind:{province.id.split(':', 1)[1]}:fault:{len(rows)}",
                    "province_id": province.id,
                    "kind": "mineralised_fault",
                    "name": "Mapped fault at rockhead",
                    "description": "BGS 1:625k fault trace; proximity only, no kinematic claim.",
                    "lon": round(midpoint.x, 5),
                    "lat": round(midpoint.y, 5),
                    "geom_wkt": midpoint.wkt,
                    "evidence_class": "observed",
                    "confidence": 0.55,
                    "resolution": "1:625000",
                    "source_id": "bgs_625k",
                    "citation_ids": "cite-source-bgs625k",
                    "basis": "spatial:bgs625k:faults",
                }
            )
    return rows


def band(confidence: float) -> str:
    if confidence >= 0.7:
        return "high"
    if confidence >= 0.5:
        return "moderate"
    if confidence >= 0.3:
        return "low"
    return "very_low"
