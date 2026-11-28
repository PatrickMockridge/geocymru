# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Alluvial gold screening on the named WFD waterbody network.

Two scores are published separately: a geology/terrain score and a
record-derived evidence score. The geology score never uses known gold sites.
Upstream area is a WFD catchment proxy, not DEM flow accumulation.

Reach scoring is parallelised across threads. Shapely operations release the
GIL and the spatial indexes are immutable, so a shared read-only context is
safe. The DTM sampler uses one dataset handle per worker.
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
import polars as pl
import yaml
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import LineString, MultiLineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union
from shapely.strtree import STRtree

from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR
from geocymru.terrain.sampling import sample_elevations

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
DEFAULT_WORKERS = 12

GEOLOGY_WEIGHTS = {
    "host_fraction": 0.24,
    "alluvium_fraction": 0.22,
    "gradient": 0.18,
    "concavity": 0.10,
    "fault_density": 0.10,
    "catchment_area": 0.10,
    "confluence": 0.06,
}
EVIDENCE_WEIGHTS = {
    "au_catchment_density": 0.40,
    "source_proximity": 0.35,
    "workings_nearby": 0.25,
}
ALLUVIUM_WEIGHTS = {"ALV-CLSS": 1.0, "RTDU-SAGR": 0.8, "GSG-SAGR": 0.3}
FAVOURABLE_PERIODS = {"cambrian", "ordovician", "silurian"}
FAVOURABLE_LITHOLOGIES = ("mudstone", "siltstone", "sandstone", "slate", "greenstone")
CITATIONS = ";".join(
    [
        "cite-bgs-gold-in-britain",
        "cite-source-bgs625k",
        "cite-source-nmrw",
        "cite-source-wfd",
        "cite-welsh-lidar",
    ]
)


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _bng(value: str) -> BaseGeometry:
    return shapely_transform(_TO_BNG.transform, wkt.loads(value))


def _parts(geometry: BaseGeometry) -> list[LineString]:
    if isinstance(geometry, LineString):
        return [geometry] if geometry.length > 0 else []
    if isinstance(geometry, MultiLineString):
        return [part for part in geometry.geoms if part.length > 0]
    return []


def _sample_points(geometry: BaseGeometry, spacing_m: float = 250.0) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for part in _parts(geometry):
        count = max(1, int(part.length // spacing_m))
        for index in range(count + 1):
            point = part.interpolate(index / count, normalized=True)
            points.append((point.x, point.y))
    return points


def _gradient_score(gradient_m_per_km: float) -> float:
    if gradient_m_per_km <= 0:
        return 0.0
    return math.exp(-(((math.log(gradient_m_per_km + 1) - math.log(4)) / 0.9) ** 2))


def _concavity(values: list[float]) -> float:
    if len(values) < 4:
        return 0.0
    half = len(values) // 2
    upper = values[:half]
    lower = values[half:]
    upper_slope = (max(upper) - min(upper)) / max(len(upper) - 1, 1)
    lower_slope = (max(lower) - min(lower)) / max(len(lower) - 1, 1)
    if upper_slope <= 0:
        return 0.0
    return max(0.0, min(1.0, (upper_slope - lower_slope) / upper_slope))


def _confluence_scores(river_geoms: list[BaseGeometry], workers: int) -> list[float]:
    """Score proximity to a different WFD waterbody line (a likely junction)."""
    if not river_geoms:
        return []
    tree = STRtree(river_geoms)

    def score(index: int) -> float:
        geometry = river_geoms[index]
        best = 0.0
        for candidate in tree.query(geometry.buffer(100)):
            other = int(candidate)
            if other == index:
                continue
            distance = geometry.distance(river_geoms[other])
            if distance <= 100:
                best = max(best, math.exp(-distance / 1000.0))
        return best

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(river_geoms)))) as executor:
        return list(executor.map(score, range(len(river_geoms))))


def _load_alluvial_localities() -> list[dict[str, Any]]:
    path = CONFIG_DIR / "precious" / "alluvial_localities.yaml"
    if not path.exists():
        return []
    return yaml.safe_load(path.read_text(encoding="utf-8")).get("localities", [])


def build_watercourses(workers: int = DEFAULT_WORKERS) -> tuple[int, int]:
    rivers = _load("wfd_rivers.parquet")
    if rivers.height == 0:
        return (0, 0)
    superficial = _load("geology_superficial.parquet")
    bedrock = _load("geology_bedrock.parquet")
    faults = _load("geology_faults.parquet")
    catchments = _load("wfd_catchments.parquet")
    sites = _load("sites.parquet")
    commodities = _load("site_commodities.parquet")
    nmrw = _load("src_nmrw.parquet")

    sup_geoms = []
    sup_weights = []
    for row in superficial.to_dicts():
        code = str(row.get("LEX_ROCK") or "")
        if code in ALLUVIUM_WEIGHTS:
            sup_geoms.append(_bng(row["wkt"]))
            sup_weights.append(ALLUVIUM_WEIGHTS[code])
    sup_tree = STRtree(sup_geoms) if sup_geoms else None

    favourable = []
    for row in bedrock.to_dicts():
        period = str(row.get("PERIOD") or "").casefold()
        lithology = str(row.get("LITHOLOGY") or "").casefold()
        if period in FAVOURABLE_PERIODS or any(
            term in lithology for term in FAVOURABLE_LITHOLOGIES
        ):
            favourable.append(_bng(row["wkt"]))
    favourable_union = unary_union(favourable) if favourable else None

    fault_geoms = [_bng(row["wkt"]) for row in faults.to_dicts()]
    fault_tree = STRtree(fault_geoms) if fault_geoms else None

    catchment_geoms: list[BaseGeometry] = []
    catchment_areas: list[float] = []
    catchment_ops: list[str] = []
    for row in catchments.to_dicts():
        geometry = _bng(row["geom_wkt"])
        catchment_geoms.append(geometry)
        catchment_areas.append(geometry.area / 1_000_000.0)
        catchment_ops.append(str(row.get("op_catch") or "").casefold())
    op_union: dict[str, BaseGeometry] = {}
    for key in set(catchment_ops):
        geoms = [
            catchment_geoms[index]
            for index, value in enumerate(catchment_ops)
            if value == key
        ]
        if geoms:
            op_union[key] = unary_union(geoms)
    op_area = {
        key: sum(
            catchment_areas[index]
            for index, value in enumerate(catchment_ops)
            if value == key
        )
        for key in op_union
    }

    au_ids = set(
        commodities.filter(
            (pl.col("commodity") == "AU")
            & pl.col("evidence_class").is_in(["stated", "observed"])
        )["site_id"].to_list()
    )
    au_points = [
        _TO_BNG.transform(float(row["lon"]), float(row["lat"]))
        for row in sites.filter(pl.col("site_id").is_in(au_ids)).to_dicts()
        if row.get("lon") is not None
    ]
    workings_points = [
        Point(*_TO_BNG.transform(float(row["lon"]), float(row["lat"])))
        for row in nmrw.to_dicts()
        if row.get("lon") is not None and row.get("lat") is not None
    ]
    workings_tree = STRtree(workings_points) if workings_points else None

    rows = rivers.to_dicts()
    river_parts = [_parts(_bng(row["geom_wkt"])) for row in rows]
    river_geoms = [unary_union(parts) if parts else LineString() for parts in river_parts]
    junctions = _confluence_scores(river_geoms, workers)

    sample_coords: list[tuple[float, float]] = []
    sample_ranges: list[tuple[int, int]] = []
    for parts in river_parts:
        start = len(sample_coords)
        for part in parts:
            sample_coords.extend(_sample_points(part))
        sample_ranges.append((start, len(sample_coords)))
    elevations = sample_elevations(sample_coords, workers=workers)

    def score_river(index: int, row: dict[str, Any]) -> dict[str, Any] | None:
        parts = river_parts[index]
        if not parts:
            return None
        river_geom = river_geoms[index]
        length_km = float(row["length_km"])
        start, end = sample_ranges[index]
        values = [value for value in elevations[start:end] if value is not None]
        if values:
            elevation_range = float(np.percentile(values, 90) - np.percentile(values, 10))
            gradient = elevation_range / max(length_km, 0.1)
            concavity = _concavity(values)
            mean_elevation = float(np.mean(values))
        else:
            gradient = 0.0
            concavity = 0.0
            mean_elevation = None

        buffer = river_geom.buffer(250)
        alluvium = None
        if sup_tree is not None and buffer.area > 0:
            weighted = 0.0
            for candidate in sup_tree.query(buffer):
                weighted += (
                    sup_geoms[int(candidate)].intersection(buffer).area
                    * sup_weights[int(candidate)]
                )
            alluvium = min(1.0, weighted / buffer.area)

        op_key = str(row.get("op_catch") or "").casefold()
        catchment = op_union.get(op_key)
        catchment_area = op_area.get(op_key)
        host_fraction = None
        fault_density = 0.0
        if catchment is not None and favourable_union is not None:
            host_fraction = min(
                1.0,
                favourable_union.intersection(catchment).area / max(catchment.area, 1e-9),
            )
        if catchment is not None and fault_tree is not None and catchment_area:
            fault_length = sum(
                fault_geoms[int(candidate)].intersection(catchment).length
                for candidate in fault_tree.query(catchment)
            )
            fault_density = min(1.0, (fault_length / 1000.0) / catchment_area / 0.5)

        au_in_catchment = 0
        if catchment is not None:
            au_in_catchment = sum(
                1 for east, north in au_points if catchment.contains(Point(east, north))
            )
        if catchment_area and catchment_area > 0:
            au_catchment_density = min(1.0, (au_in_catchment / catchment_area * 100.0) / 8.0)
        else:
            au_catchment_density = 0.0

        source_distance = min(
            (float(river_geom.distance(Point(east, north))) for east, north in au_points),
            default=None,
        )
        source_proximity = (
            math.exp(-source_distance / 5000.0) if source_distance is not None else 0.0
        )
        workings_count = 0
        if workings_tree is not None:
            workings_count = sum(
                1
                for candidate in workings_tree.query(river_geom.buffer(1000))
                if workings_points[int(candidate)].distance(river_geom) <= 1000
            )
        workings_nearby = 1.0 - math.exp(-workings_count)

        values_map = {
            "host_fraction": host_fraction,
            "alluvium_fraction": alluvium,
            "gradient": _gradient_score(gradient),
            "concavity": concavity,
            "fault_density": fault_density,
            "catchment_area": (
                min(1.0, math.log1p(catchment_area) / math.log(501))
                if catchment_area and catchment_area > 0
                else None
            ),
            "confluence": junctions[index],
        }
        available = {key: value for key, value in values_map.items() if value is not None}
        geology_score = sum(
            GEOLOGY_WEIGHTS[key] * value for key, value in available.items()
        ) / max(sum(GEOLOGY_WEIGHTS[key] for key in available), 1e-9)
        evidence_score = (
            EVIDENCE_WEIGHTS["au_catchment_density"] * au_catchment_density
            + EVIDENCE_WEIGHTS["source_proximity"] * source_proximity
            + EVIDENCE_WEIGHTS["workings_nearby"] * workings_nearby
        )
        completeness = sum(GEOLOGY_WEIGHTS[key] for key in available) / sum(
            GEOLOGY_WEIGHTS.values()
        )
        confidence = min(
            0.85,
            0.50 + 0.25 * completeness + (0.10 if evidence_score >= 0.40 else 0.0),
        )

        if geology_score < 0.35 or length_km < 0.5:
            return None
        if host_fraction in (0.0, None) and alluvium in (0.0, None):
            return None
        if catchment is None and evidence_score < 0.20:
            return None

        if geology_score >= 0.62:
            river_class = "high"
        elif geology_score >= 0.48:
            river_class = "moderate"
        else:
            river_class = "low"

        return {
            "reach_id": f"reach:{row['wbid']}",
            "river_id": row["river_id"],
            "wbid": row["wbid"],
            "wb_name": row["wb_name"],
            "hm_desig": row.get("hm_desig") or "",
            "op_catch": row.get("op_catch") or "",
            "man_catch": row.get("man_catch") or "",
            "rbd": row.get("rbd") or "",
            "length_km": round(length_km, 3),
            "upstream_area_km2": catchment_area,
            "mean_elevation_m": (
                round(mean_elevation, 2) if mean_elevation is not None else None
            ),
            "gradient_m_per_km": round(gradient, 3),
            "host_fraction": round(host_fraction, 4) if host_fraction is not None else None,
            "alluvium_fraction": round(alluvium, 4) if alluvium is not None else None,
            "fault_density": round(fault_density, 4),
            "confluence": round(junctions[index], 4),
            "au_catchment_density": round(au_catchment_density, 4),
            "au_source_distance_m": (
                round(source_distance, 1) if source_distance is not None else None
            ),
            "workings_within_1km": workings_count,
            "geology_score": round(geology_score, 4),
            "evidence_score": round(evidence_score, 4),
            "confidence": round(confidence, 4),
            "class": river_class,
            "calibration_status": "uncalibrated_insufficient_validation",
            "basis": "model:placer_gold:reach",
            "citation_ids": CITATIONS,
            "geom_wkt": row["geom_wkt"],
        }

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(lambda item: score_river(*item), enumerate(rows)))
    output = [result for result in results if result is not None]

    frame = pl.DataFrame(output)
    if frame.height:
        geology_rank = frame.sort("geology_score", descending=True).with_row_index("rank_geology")
        evidence_rank = frame.sort("evidence_score", descending=True).with_row_index(
            "rank_evidence"
        )
        frame = frame.join(
            geology_rank.select("reach_id", "rank_geology"), on="reach_id", how="left"
        ).join(evidence_rank.select("reach_id", "rank_evidence"), on="reach_id", how="left")
    frame.write_parquet(NORMALIZED_DIR / "precious_watercourses.parquet")

    validation_rows: list[dict[str, Any]] = []
    if frame.height:
        geoms = [wkt.loads(value) for value in frame["geom_wkt"].to_list()]
        river_tree = STRtree(geoms)
        frame_rows = frame.to_dicts()
        for locality in _load_alluvial_localities():
            point = Point(float(locality["lon"]), float(locality["lat"]))
            nearest = river_tree.nearest(point)
            if nearest is None:
                continue
            row = frame_rows[int(nearest)]
            point_bng = Point(*_TO_BNG.transform(point.x, point.y))
            river_bng = shapely_transform(_TO_BNG.transform, geoms[int(nearest)])
            validation_rows.append(
                {
                    "locality_id": locality["id"],
                    "name": locality["name"],
                    "river_id": row["river_id"],
                    "wb_name": row["wb_name"],
                    "snap_distance_km": round(float(river_bng.distance(point_bng)) / 1000.0, 2),
                    "geology_score": row["geology_score"],
                    "evidence_score": row["evidence_score"],
                    "class": row["class"],
                    "in_top_decile": bool(
                        row.get("rank_geology", 10**9) <= max(1, frame.height // 10)
                    ),
                    "citation_ids": ";".join(locality.get("citation_ids", [])),
                }
            )
    validation = pl.DataFrame(validation_rows)
    validation.write_parquet(NORMALIZED_DIR / "precious_watercourse_validation.parquet")
    if frame.height and len(validation_rows) >= 5:
        frame = frame.with_columns(pl.lit("descriptive_capture").alias("calibration_status"))
        frame.write_parquet(NORMALIZED_DIR / "precious_watercourses.parquet")
    return (frame.height, validation.height)
