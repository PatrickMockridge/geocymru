# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Geology-only screening surface and thresholded permissive tracts."""

from __future__ import annotations

import collections
import math

import numpy as np
import orjson
import polars as pl
import yaml
from pyproj import Transformer
from shapely import contains_xy, wkt
from shapely.geometry import Point, box, shape
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union
from shapely.strtree import STRtree

from geocymru.ingest.boundary import wales_shape
from geocymru.precious.models import PreciousConfig
from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
_TO_WGS = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)

GEOLOGY_CRITERIA = {
    "host_match",
    "fault_proximity",
    "fault_density",
    "igneous",
    "volcanic_host",
    "surface_indicator",
}
RECORD_CRITERIA = {"known_occurrence", "pathfinder", "workings", "structure"}
SUPPORT_CRITERIA = {"quarry_exposure", "structure_support"}
DEPTHS = {
    "surface": "surface_0_30m",
    "shallow": "shallow_0_100m",
    "shallow_to_moderate": "moderate_30_300m",
    "moderate": "moderate_30_300m",
    "moderate_to_deep": "deep_100_500m",
}


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _read_yaml(name: str) -> dict:
    path = CONFIG_DIR / "precious" / name
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}


def _to_bng_geom(value: str):
    return shapely_transform(_TO_BNG.transform, wkt.loads(value))


def _proximity(distance: float | None, scale: float) -> float | None:
    if distance is None:
        return None
    return math.exp(-max(distance, 0.0) / scale)


def _decayed_max(
    point: Point,
    tree: STRtree | None,
    geometries: list,
    weights: list[float],
    scale: float,
    search_m: float,
) -> float:
    """Strongest exponentially decayed weight within ``search_m``, capped at 1."""
    if tree is None:
        return 0.0
    value = 0.0
    for candidate in tree.query(point.buffer(search_m)):
        index = int(candidate)
        distance = float(geometries[index].distance(point))
        value = max(value, weights[index] * math.exp(-distance / scale))
    return min(1.0, value)


def _blur(counts: np.ndarray, sigma_cells: float = 2.0) -> np.ndarray:
    radius = max(1, round(3 * sigma_cells))
    kernel = np.array(
        [math.exp(-(offset**2) / (2 * sigma_cells**2)) for offset in range(-radius, radius + 1)]
    )
    kernel /= kernel.sum()
    result = counts.astype(float)
    for axis in (0, 1):
        padded = np.pad(result, [(radius, radius) if i == axis else (0, 0) for i in range(2)])
        moved = np.zeros_like(result)
        for index, weight in enumerate(kernel):
            if axis == 0:
                moved += weight * padded[index : index + result.shape[0], :]
            else:
                moved += weight * padded[:, index : index + result.shape[1]]
        result = moved
    return result


def _density_grid(points: list[tuple[float, float]], xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    if not points:
        return np.zeros((len(ys), len(xs)))
    px = np.array([point[0] for point in points])
    py = np.array([point[1] for point in points])
    ix = np.clip(np.searchsorted(xs, px) - 1, 0, len(xs) - 1)
    iy = np.clip(np.searchsorted(ys, py) - 1, 0, len(ys) - 1)
    counts = np.zeros((len(ys), len(xs)))
    np.add.at(counts, (iy, ix), 1.0)
    return _blur(counts)


def _surface_points(config: PreciousConfig) -> list[tuple[float, float]]:
    points = [(item.lon, item.lat) for item in config.indicators]
    for kind in ("gcr", "rigs"):
        path = NORMALIZED_DIR / f"designations_{kind}.geojson"
        if not path.exists():
            continue
        payload = orjson.loads(path.read_bytes())
        for feature in payload.get("features", []):
            geometry = feature.get("geometry")
            if not geometry:
                continue
            centroid = shape(geometry).centroid
            east, north = _TO_BNG.transform(centroid.x, centroid.y)
            points.append((east, north))
    return points


def _igneous_geosite_points() -> list[tuple[float, float]]:
    path = NORMALIZED_DIR / "designations_gcr.geojson"
    if not path.exists():
        return []
    payload = orjson.loads(path.read_bytes())
    points: list[tuple[float, float]] = []
    for feature in payload.get("features", []):
        props = feature.get("properties") or {}
        block = str(props.get("block") or props.get("full_block") or "").casefold()
        if "igneous" not in block:
            continue
        geometry = feature.get("geometry")
        if not geometry:
            continue
        centroid = shape(geometry).centroid
        points.append(_TO_BNG.transform(centroid.x, centroid.y))
    return points


def _selected_at(
    lookup: dict[tuple[int, int], int],
    selected: np.ndarray,
    east: float,
    north: float,
    resolution: int,
) -> bool:
    index = lookup.get((int(east // resolution), int(north // resolution)))
    return bool(selected[index]) if index is not None else False


def _cell_components(
    rows: list[dict], selected: np.ndarray, resolution: int
) -> list[list[tuple[int, int]]]:
    """Four-connected components of selected grid cells, as absolute (north, east) indices."""
    cells = {
        (int(row["northing"] // resolution), int(row["easting"] // resolution))
        for row, flag in zip(rows, selected, strict=False)
        if flag
    }
    seen: set[tuple[int, int]] = set()
    components: list[list[tuple[int, int]]] = []
    for cell in sorted(cells):
        if cell in seen:
            continue
        stack = [cell]
        seen.add(cell)
        component: list[tuple[int, int]] = []
        while stack:
            cy, cx = stack.pop()
            component.append((cy, cx))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                neighbour = (cy + dy, cx + dx)
                if neighbour in cells and neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        components.append(component)
    return components


def _capture(
    cells: set[tuple[int, int]],
    points: list[tuple[float, float]],
    resolution: int,
) -> float:
    if not points:
        return 0.0
    hits = sum(
        1 for east, north in points if (int(north // resolution), int(east // resolution)) in cells
    )
    return hits / len(points)


def _smooth_surface(values: np.ndarray, inside: np.ndarray, sigma_cells: float) -> np.ndarray:
    """Gaussian-smooth a cell score over the grid, renormalising at the coast.

    Known camps are small compared with the 1 km sampling frame, so an
    unsmoothed per-cell threshold fragments them into components below the
    minimum tract area. The smoothing kernel is part of the screening model and
    is published as such; it does not add known-site density.
    """
    if sigma_cells <= 0:
        return values
    grid = np.zeros(inside.shape, dtype=float)
    grid[inside] = values
    weight = _blur(inside.astype(float), sigma_cells)
    smoothed = _blur(grid, sigma_cells) / np.maximum(weight, 1e-9)
    return np.clip(smoothed[inside], 0.0, 1.0)


def build_screening(config: PreciousConfig):
    """Build the grid and geology-only/brownfield tracts."""
    settings = _read_yaml("screening.yaml")
    grid_cfg = settings.get("grid", {})
    membership = settings.get("membership", {})
    tract_cfg = settings.get("tracts", {})
    resolution = int(grid_cfg.get("resolution_m", 1000))

    wales = wales_shape()
    wales_bng = shapely_transform(_TO_BNG.transform, wales)
    minx, miny, maxx, maxy = wales_bng.bounds
    xs = np.arange(math.floor(minx / resolution) * resolution, maxx + resolution, resolution)
    ys = np.arange(math.floor(miny / resolution) * resolution, maxy + resolution, resolution)
    xx, yy = np.meshgrid(xs + resolution / 2, ys + resolution / 2)
    inside = contains_xy(wales_bng, xx, yy)
    rows = []
    for iy, ix in zip(*np.where(inside), strict=False):
        east = float(xx[iy, ix])
        north = float(yy[iy, ix])
        lon, lat = _TO_WGS.transform(east, north)
        rows.append(
            {"easting": east, "northing": north, "lon": lon, "lat": lat, "iy": iy, "ix": ix}
        )
    pl.DataFrame(rows)
    points = [Point(row["easting"], row["northing"]) for row in rows]

    bedrock = _load("geology_bedrock.parquet")
    bed_geoms = [_to_bng_geom(value) for value in bedrock["wkt"].to_list()]
    bed_props = bedrock.drop("wkt").to_dicts()
    bed_tree = STRtree(bed_geoms)

    faults = _load("geology_faults.parquet")
    fault_geoms = [_to_bng_geom(value) for value in faults["wkt"].to_list()]
    fault_tree = STRtree(fault_geoms)

    igneous_idx = [
        i for i, row in enumerate(bed_props) if (row.get("TYPE") or "").casefold() == "igneous"
    ]
    igneous_geoms = [bed_geoms[i] for i in igneous_idx]
    igneous_tree = STRtree(igneous_geoms) if igneous_geoms else None

    surface_raw = _surface_points(config)
    surface_bng = [Point(east, north) for east, north in surface_raw if east is not None]
    surface_tree = STRtree(surface_bng) if surface_bng else None

    # Volcanic-host classification: BGS igneous polygons plus GCR igneous sites.
    igneous_class = _load("geology_igneous.parquet")
    volcanic_geoms = []
    volcanic_ag: list[float] = []
    volcanic_au: list[float] = []
    felsic_geoms = []
    if igneous_class.height:
        for row in igneous_class.to_dicts():
            geometry = _to_bng_geom(row["geom_wkt"])
            volcanic_geoms.append(geometry)
            volcanic_ag.append(float(row["ag_affinity"]))
            volcanic_au.append(float(row["au_affinity"]))
            if row["composition"] == "felsic" and row["is_volcanic"]:
                felsic_geoms.append(geometry)
    volcanic_tree = STRtree(volcanic_geoms) if volcanic_geoms else None
    felsic_tree = STRtree(felsic_geoms) if felsic_geoms else None
    gcr_igneous = [Point(east, north) for east, north in _igneous_geosite_points()]
    gcr_igneous_tree = STRtree(gcr_igneous) if gcr_igneous else None

    quarry = _load("quarry_exposure.parquet")
    quarry_points: list[Point] = []
    quarry_weights: list[float] = []
    quarry_classes: list[str] = []
    if quarry.height:
        for row in quarry.to_dicts():
            if row.get("lon") is None or row.get("lat") is None:
                continue
            east, north = _TO_BNG.transform(float(row["lon"]), float(row["lat"]))
            quarry_points.append(Point(east, north))
            quarry_weights.append(float(row["exposure_weight"]))
            quarry_classes.append(str(row["exposure_class"]))
    quarry_tree = STRtree(quarry_points) if quarry_points else None

    sites = _load("sites.parquet")
    commodities = _load("site_commodities.parquet")
    groups: dict[str, set[str]] = collections.defaultdict(set)
    for row in commodities.filter(
        pl.col("evidence_class").is_in(["stated", "observed"])
    ).to_dicts():
        groups[row["commodity"]].add(row["site_id"])
    site_rows = {row["site_id"]: row for row in sites.to_dicts()}

    structure_scale = float(membership.get("structure_proximity_scale_m", 2000))
    structure_search = float(membership.get("structure_search_m", 5000))
    clusters = _load("mine_clusters.parquet")
    cluster_geoms = []
    cluster_confidences = []
    if clusters.height:
        for row in clusters.to_dicts():
            if not row.get("geom_wkt"):
                continue
            try:
                cluster_geoms.append(_to_bng_geom(row["geom_wkt"]))
            except Exception:
                continue
            cluster_confidences.append(
                float(row.get("trend_confidence") or row.get("confidence") or 0.0)
            )
    cluster_tree = STRtree(cluster_geoms) if cluster_geoms else None
    association_points = []
    association_confidences = []
    associations = _load("site_associations.parquet")
    if associations.height:
        for row in associations.to_dicts():
            site = site_rows.get(row["site_id"])
            if not site or site.get("easting") is None or site.get("northing") is None:
                continue
            association_points.append(
                Point(float(site["easting"]), float(site["northing"]))
            )
            association_confidences.append(float(row["confidence"]))
    association_tree = STRtree(association_points) if association_points else None

    def site_points(site_ids: set[str]) -> list[tuple[float, float]]:
        result = []
        for site_id in site_ids:
            site = site_rows.get(site_id)
            if not site or site.get("lon") is None:
                continue
            east, north = _TO_BNG.transform(float(site["lon"]), float(site["lat"]))
            result.append((east, north))
        return result

    au_points = site_points(groups.get("AU", set()))
    ag_points = site_points(groups.get("AG", set()))
    pathfinder_points = site_points(
        set().union(*(groups.get(code, set()) for code in ("CU", "PB", "ZN", "AS", "BA")))
    )
    pb_zn_points = site_points(groups.get("PB", set()) | groups.get("ZN", set()))
    cu_points = site_points(groups.get("CU", set()))
    nmrw = _load("src_nmrw.parquet")
    workings_points = [
        _TO_BNG.transform(float(row["lon"]), float(row["lat"]))
        for row in nmrw.to_dicts()
        if row.get("lon") is not None and row.get("lat") is not None
    ]
    au_density = _density_grid(au_points, xs, ys)
    ag_density = _density_grid(ag_points, xs, ys)
    pathfinder_density = _density_grid(pathfinder_points, xs, ys)
    pb_zn_density = _density_grid(pb_zn_points, xs, ys)
    cu_density = _density_grid(cu_points, xs, ys)
    workings_density = _density_grid(workings_points, xs, ys)

    def normalized(grid_values: np.ndarray) -> np.ndarray:
        percentile = float(membership.get("occurrence_normalisation_percentile", 95))
        scale = float(np.percentile(grid_values, percentile)) or 1.0
        return np.clip(grid_values / scale, 0.0, 1.0)

    au_density = normalized(au_density)
    ag_density = normalized(ag_density)
    pathfinder_density = normalized(pathfinder_density)
    pb_zn_density = normalized(pb_zn_density)
    cu_density = normalized(cu_density)
    workings_density = normalized(workings_density)

    volcanic_scale = float(membership.get("volcanic_proximity_scale_m", 3000))
    quarry_scale = float(membership.get("quarry_proximity_scale_m", 2000))
    cell_features = []
    for point in points:
        host_rows = [
            bed_props[int(candidate)]
            for candidate in bed_tree.query(point)
            if bed_geoms[int(candidate)].contains(point)
        ]
        host = host_rows[0] if host_rows else {}
        period = (host.get("PERIOD") or "").casefold()
        lithology = (host.get("LITHOLOGY") or "").casefold()
        nearest_fault = fault_tree.nearest(point) if fault_geoms else None
        fault_distance = (
            float(fault_geoms[int(nearest_fault)].distance(point))
            if nearest_fault is not None
            else None
        )
        fault_buffer = point.buffer(2000)
        fault_length = sum(
            fault_geoms[int(candidate)].intersection(fault_buffer).length
            for candidate in fault_tree.query(fault_buffer)
        )
        fault_density = min(
            1.0,
            (fault_length / 1000)
            / (math.pi * 2.0**2)
            / float(membership.get("fault_density_max_km_per_km2", 0.5)),
        )
        igneous_distance = None
        if igneous_tree is not None:
            nearest_igneous = igneous_tree.nearest(point)
            igneous_distance = (
                float(igneous_geoms[int(nearest_igneous)].distance(point))
                if nearest_igneous is not None
                else None
            )
        surface_distance = None
        if surface_tree is not None:
            nearest_surface = surface_tree.nearest(point)
            surface_distance = (
                float(surface_bng[int(nearest_surface)].distance(point))
                if nearest_surface is not None
                else None
            )

        volcanic_ag_value = 0.0
        volcanic_au_value = 0.0
        volcanic_distance = None
        if volcanic_tree is not None:
            for candidate in volcanic_tree.query(point.buffer(10000)):
                distance = float(volcanic_geoms[int(candidate)].distance(point))
                volcanic_distance = (
                    distance if volcanic_distance is None else min(volcanic_distance, distance)
                )
                decay = math.exp(-distance / volcanic_scale)
                volcanic_ag_value = max(volcanic_ag_value, volcanic_ag[int(candidate)] * decay)
                volcanic_au_value = max(volcanic_au_value, volcanic_au[int(candidate)] * decay)
        if gcr_igneous_tree is not None:
            nearest_geosite = gcr_igneous_tree.nearest(point)
            if nearest_geosite is not None:
                distance = float(gcr_igneous[int(nearest_geosite)].distance(point))
                decay = _proximity(distance, volcanic_scale) or 0.0
                volcanic_ag_value = max(volcanic_ag_value, decay)
                volcanic_au_value = max(volcanic_au_value, decay)
                volcanic_distance = (
                    distance if volcanic_distance is None else min(volcanic_distance, distance)
                )
        felsic_distance = None
        if felsic_tree is not None:
            nearest_felsic = felsic_tree.nearest(point)
            felsic_distance = (
                float(felsic_geoms[int(nearest_felsic)].distance(point))
                if nearest_felsic is not None
                else None
            )

        quarry_generic = 0.0
        quarry_volcanic = 0.0
        quarry_carbonate = 0.0
        if quarry_tree is not None:
            for candidate in quarry_tree.query(point.buffer(5000)):
                distance = float(quarry_points[int(candidate)].distance(point))
                contribution = quarry_weights[int(candidate)] * math.exp(-distance / quarry_scale)
                quarry_generic += contribution
                if quarry_classes[int(candidate)] in {"felsic_volcanic", "mafic_volcanic"}:
                    quarry_volcanic += contribution
                elif quarry_classes[int(candidate)] == "carbonate":
                    quarry_carbonate += contribution

        structure_proximity = _decayed_max(
            point,
            cluster_tree,
            cluster_geoms,
            cluster_confidences,
            structure_scale,
            structure_search,
        )
        probe_support = _decayed_max(
            point,
            association_tree,
            association_points,
            association_confidences,
            structure_scale,
            structure_search,
        )
        structure_support = max(structure_proximity, probe_support)

        cell_features.append(
            {
                "host": host,
                "period": period,
                "lithology": lithology,
                "fault_distance": fault_distance,
                "fault_density": fault_density,
                "igneous_distance": igneous_distance,
                "surface_distance": surface_distance,
                "volcanic_ag": min(1.0, volcanic_ag_value),
                "volcanic_au": min(1.0, volcanic_au_value),
                "volcanic_distance": volcanic_distance,
                "felsic_distance": felsic_distance,
                "quarry_generic": 1.0 - math.exp(-quarry_generic),
                "quarry_volcanic": 1.0 - math.exp(-quarry_volcanic),
                "quarry_carbonate": 1.0 - math.exp(-quarry_carbonate),
                "structure_proximity": structure_proximity,
                "probe_support": probe_support,
                "structure_support": structure_support,
                "cell_ix": int((point.x - xs[0]) // resolution),
                "cell_iy": int((point.y - ys[0]) // resolution),
            }
        )

    model_scores: dict[str, np.ndarray] = {}
    model_brownfield: dict[str, np.ndarray] = {}
    model_support: dict[str, np.ndarray] = {}
    model_completeness: dict[str, np.ndarray] = {}
    for model in config.models:
        geo_weights = {
            key: weight for key, weight in model.criteria.items() if key in GEOLOGY_CRITERIA
        }
        record_weights = {
            key: weight for key, weight in model.criteria.items() if key in RECORD_CRITERIA
        }
        support_weights = {
            key: weight for key, weight in model.criteria.items() if key in SUPPORT_CRITERIA
        }
        geo_total = sum(geo_weights.values()) or 1.0
        record_total = sum(record_weights.values()) or 1.0
        use_carbonate = any(
            term.casefold() in {"limestone", "dolomite"} for term in model.host_lithologies
        )
        volcanic_model = "volcanic_host" in model.criteria or any(
            term.casefold() in {"tuff", "rhyolite", "dacite", "felsic lava", "mafic lava"}
            for term in model.host_lithologies
        )
        scores = []
        completeness_values = []
        brownfield = []
        support = []
        for feature in cell_features:
            host = feature["host"]
            period = feature["period"]
            lithology = feature["lithology"]
            host_match = None
            if host:
                host_match = (
                    1.0
                    if (
                        any(value.casefold() in period for value in model.host_periods)
                        or any(value.casefold() in lithology for value in model.host_lithologies)
                    )
                    else 0.0
                )
            values = {
                "host_match": (host_match, host_match is not None),
                "fault_proximity": (
                    _proximity(
                        feature["fault_distance"],
                        float(membership.get("fault_proximity_scale_m", 1500)),
                    ),
                    feature["fault_distance"] is not None,
                ),
                "fault_density": (feature["fault_density"], bool(fault_geoms)),
                "igneous": (
                    _proximity(
                        feature["igneous_distance"],
                        float(membership.get("igneous_proximity_scale_m", 3000)),
                    ),
                    feature["igneous_distance"] is not None,
                ),
                "volcanic_host": (
                    feature["volcanic_ag"] if "AG" in model.targets else feature["volcanic_au"],
                    volcanic_tree is not None or gcr_igneous_tree is not None,
                ),
                "surface_indicator": (
                    _proximity(
                        feature["surface_distance"],
                        float(membership.get("surface_proximity_scale_m", 2500)),
                    ),
                    feature["surface_distance"] is not None,
                ),
            }
            known = sum(
                weight for key, weight in geo_weights.items() if values.get(key, (None, False))[1]
            )
            score = sum(
                weight * (values.get(key, (0.0, False))[0] or 0.0)
                for key, weight in geo_weights.items()
            ) / max(known, 1e-9)
            # Host is a permit, not just another vote: a model with a defined
            # host cannot be prospective on the wrong host. The volcanic gate
            # also permits a cell within the stated distance of a volcanic host.
            if model.host_gate == "strict" and (
                model.host_periods or model.host_lithologies
            ) and host_match == 0.0:
                score = 0.0
            elif model.host_gate == "volcanic":
                near_volcanic = (
                    feature["volcanic_distance"] is not None
                    and feature["volcanic_distance"] <= model.host_gate_distance_m
                )
                if host_match == 0.0 and not near_volcanic:
                    score = 0.0
            scores.append(score)
            completeness_values.append(known / geo_total)
            target_density = au_density if model.primary_target == "AU" else ag_density
            record_values = {
                "known_occurrence": target_density[feature["cell_iy"], feature["cell_ix"]],
                "pathfinder": pathfinder_density[feature["cell_iy"], feature["cell_ix"]],
                "workings": workings_density[feature["cell_iy"], feature["cell_ix"]],
                "structure": feature["structure_proximity"],
            }
            brownfield.append(
                sum(weight * record_values.get(key, 0.0) for key, weight in record_weights.items())
                / record_total
            )
            support_value = (
                feature["quarry_carbonate"]
                if use_carbonate
                else feature["quarry_volcanic"]
                if volcanic_model
                else feature["quarry_generic"]
            )
            support_value = max(support_value, feature["structure_support"])
            support.append(support_value if support_weights else 0.0)
        sigma = float(tract_cfg.get("score_smoothing_cells", 1.5))
        model_scores[model.id] = _smooth_surface(np.array(scores), inside, sigma)
        model_brownfield[model.id] = _smooth_surface(np.array(brownfield), inside, sigma)
        model_support[model.id] = np.array(support)
        model_completeness[model.id] = np.array(completeness_values)

    ag_models = [model.id for model in config.models if "AG" in model.targets]
    au_models = [
        model.id
        for model in config.models
        if "AU" in model.targets and model.id != "placer_gold"
    ]
    grid_rows = []
    for index, row in enumerate(rows):
        feature = cell_features[index]
        au_value = float(au_density[row["iy"], row["ix"]])
        ag_value = float(ag_density[row["iy"], row["ix"]])
        pathfinder_value = float(pathfinder_density[row["iy"], row["ix"]])
        workings_value = float(workings_density[row["iy"], row["ix"]])
        pb_zn_value = float(pb_zn_density[row["iy"], row["ix"]])
        cu_value = float(cu_density[row["iy"], row["ix"]])
        ag_geology = max((model_scores[model_id][index] for model_id in ag_models), default=0.0)
        au_geology = max((model_scores[model_id][index] for model_id in au_models), default=0.0)
        ag_dominant = max(ag_models, key=lambda model_id: model_scores[model_id][index], default="")
        au_dominant = max(au_models, key=lambda model_id: model_scores[model_id][index], default="")
        ag_evidence = (
            0.45 * ag_value + 0.25 * pb_zn_value + 0.15 * cu_value + 0.15 * workings_value
        )
        au_evidence = 0.60 * au_value + 0.20 * pathfinder_value + 0.20 * workings_value
        ag_support = max(feature["quarry_generic"], feature["structure_support"])
        payload = {
            "cell_id": f"cell:{int(row['easting'])}:{int(row['northing'])}",
            "easting": row["easting"],
            "northing": row["northing"],
            "lon": round(row["lon"], 5),
            "lat": round(row["lat"], 5),
            "au_density": round(au_value, 4),
            "ag_density": round(ag_value, 4),
            "pathfinder_density": round(pathfinder_value, 4),
            "pb_zn_density": round(pb_zn_value, 4),
            "cu_density": round(cu_value, 4),
            "workings_density": round(workings_value, 4),
            "volcanic_host_ag": round(feature["volcanic_ag"], 4),
            "volcanic_host_au": round(feature["volcanic_au"], 4),
            "volcanic_distance_m": (
                round(feature["volcanic_distance"], 1)
                if feature["volcanic_distance"] is not None
                else None
            ),
            "igneous_felsic_distance_m": (
                round(feature["felsic_distance"], 1)
                if feature["felsic_distance"] is not None
                else None
            ),
            "quarry_exposure": round(feature["quarry_generic"], 4),
            "quarry_volcanic": round(feature["quarry_volcanic"], 4),
            "quarry_carbonate": round(feature["quarry_carbonate"], 4),
            "structure_proximity": round(feature["structure_proximity"], 4),
            "probe_support": round(feature["probe_support"], 4),
            "structure_support": round(feature["structure_support"], 4),
            "ag_synthesis": round(0.68 * ag_geology + 0.20 * ag_evidence + 0.12 * ag_support, 4),
            "au_synthesis": round(0.78 * au_geology + 0.22 * au_evidence, 4),
            "ag_dominant_model": ag_dominant,
            "au_dominant_model": au_dominant,
        }
        for model in config.models:
            payload[f"geology_{model.id}"] = round(float(model_scores[model.id][index]), 4)
            payload[f"brownfield_{model.id}"] = round(float(model_brownfield[model.id][index]), 4)
            payload[f"support_{model.id}"] = round(float(model_support[model.id][index]), 4)
            payload[f"confidence_{model.id}"] = round(
                min(
                    0.85,
                    model_scores[model.id][index]
                    * (0.55 + 0.45 * model_completeness[model.id][index]),
                ),
                4,
            )
        grid_rows.append(payload)
    grid_frame = pl.DataFrame(grid_rows)

    tracts = []
    target_sets = {"AU": groups.get("AU", set()), "AG": groups.get("AG", set())}
    control = (
        set(groups.get("PB", set())) | set(groups.get("ZN", set())) | set(groups.get("CU", set()))
    )
    control -= target_sets["AU"] | target_sets["AG"]
    unit_rows = _load("precious_reporting_units.parquet")

    unit_meta = (
        {
            row["unit_id"]: (row["name"], row["commodity"], wkt.loads(row["geom_wkt"]))
            for row in unit_rows.to_dicts()
        }
        if unit_rows.height
        else {}
    )
    # Validation targets come from the documented accounting units, not from a
    # blanket commodity group. A VMS model is tested on the VMS unit's sites, an
    # orogenic model on the orogenic-gold unit's sites, and so on. This keeps a
    # model with one documented camp from being diluted by every silver site in
    # Wales.
    site_units = _load("precious_site_units.parquet")
    unit_sites: dict[str, set[str]] = collections.defaultdict(set)
    for row in site_units.to_dicts() if site_units.height else []:
        if row["unit_id"] != "unit:unassigned":
            unit_sites[row["unit_id"]].add(row["site_id"])
    model_unit_sites: dict[str, set[str]] = collections.defaultdict(set)
    for row in unit_rows.to_dicts() if unit_rows.height else []:
        model_unit_sites[row["deposit_model"]] |= unit_sites.get(row["unit_id"], set())
    precious_sites = set(groups.get("AU", set())) | set(groups.get("AG", set()))
    cell_km2 = (resolution * resolution) / 1_000_000
    cell_to_row = {
        (int(row["northing"] // resolution), int(row["easting"] // resolution)): index
        for index, row in enumerate(rows)
    }
    cell_center = {
        (int(row["northing"] // resolution), int(row["easting"] // resolution)): (
            row["easting"],
            row["northing"],
        )
        for row in rows
    }
    thresholds = sorted(
        float(value)
        for value in tract_cfg.get("thresholds", [0.3, 0.4, 0.5, 0.6, 0.7])
    )
    area_cap = float(tract_cfg.get("area_cap", 0.25))
    min_area = float(tract_cfg.get("min_area_km2", 25))
    max_area = float(tract_cfg.get("max_area_km2", 1500))
    max_tracts = int(tract_cfg.get("max_tracts_per_model", 8))
    capture_target = float(tract_cfg.get("capture_target", 0.8))

    for model in config.models:
        for layer, score_map in (("geology", model_scores), ("brownfield", model_brownfield)):
            scores = score_map[model.id]
            target_codes = [code for code in model.targets if code in target_sets]
            fallback_sites = (
                set().union(*(target_sets[code] for code in target_codes))
                if target_codes
                else set()
            )
            target_sites = (
                model_unit_sites.get(model.id, set()) & precious_sites
            ) or fallback_sites
            target_points = site_points(target_sites)
            control_points = site_points(control)
            if not target_points:
                continue
            # A geological tract is only published where the unit-derived
            # target population can support a claim: at least five documented
            # sites and capture above both the area share and the base-metal
            # control. Otherwise the model is uncalibrated/concept-only and no
            # tract is drawn, rather than publishing an anti-correlated zone.
            if len(target_points) < 5:
                continue

            # Pick the lowest threshold whose selection fits the area cap and
            # whose largest connected tract fits the per-tract size cap. Raising
            # the threshold shrinks the selection and eventually splits a blob
            # into separate tracts; that is preferred to publishing a component
            # larger than the model cap. The capture target is then reported
            # against the *published* tracts, not the unmerged selection.
            chosen = None
            oversized = False
            for threshold in thresholds:
                selected = scores >= threshold
                area_share = float(selected.sum()) / len(scores)
                if area_share > area_cap:
                    continue
                components = _cell_components(rows, selected, resolution)
                kept = [part for part in components if len(part) * cell_km2 >= min_area]
                if not kept:
                    continue
                kept.sort(
                    key=lambda part: float(
                        np.mean([scores[cell_to_row[cell]] for cell in part])
                    ),
                    reverse=True,
                )
                kept = kept[:max_tracts]
                if max(len(part) for part in kept) * cell_km2 > max_area:
                    continue
                chosen = (threshold, selected, kept)
                break
            if chosen is None:
                # No threshold satisfies the size caps. Publish the smallest
                # selection and drop oversized components, explicitly flagged.
                for threshold in reversed(thresholds):
                    selected = scores >= threshold
                    if float(selected.sum()) / len(scores) > area_cap:
                        continue
                    components = _cell_components(rows, selected, resolution)
                    kept = [part for part in components if len(part) * cell_km2 >= min_area]
                    kept.sort(
                        key=lambda part: float(
                            np.mean([scores[cell_to_row[cell]] for cell in part])
                        ),
                        reverse=True,
                    )
                    kept = [part for part in kept if len(part) * cell_km2 <= max_area][:max_tracts]
                    if kept:
                        chosen = (threshold, selected, kept)
                        oversized = True
                        break
            if chosen is None:
                continue
            threshold, selected, kept = chosen
            kept_cells = {cell for part in kept for cell in part}
            published_area_share = len(kept_cells) / len(rows)
            published_capture = _capture(kept_cells, target_points, resolution)
            selection_cells = {
                (int(row["northing"] // resolution), int(row["easting"] // resolution))
                for row, flag in zip(rows, selected, strict=False)
                if flag
            }
            selection_capture = _capture(selection_cells, target_points, resolution)
            control_capture = _capture(kept_cells, control_points, resolution)
            if layer == "geology" and (
                published_capture <= published_area_share or published_capture <= control_capture
            ):
                continue
            calibration = (
                "capture_target"
                if published_capture >= capture_target and published_area_share <= area_cap
                else "area_capped_uncalibrated"
            )
            if oversized:
                calibration = "oversized_review_uncalibrated"
            for index, component in enumerate(kept):
                boxes = [
                    box(
                        cell_center[cell][0] - resolution / 2,
                        cell_center[cell][1] - resolution / 2,
                        cell_center[cell][0] + resolution / 2,
                        cell_center[cell][1] + resolution / 2,
                    )
                    for cell in component
                ]
                merged = unary_union(boxes)
                part = merged if merged.geom_type == "Polygon" else max(
                    getattr(merged, "geoms", [merged]), key=lambda item: item.area
                )
                wgs = shapely_transform(_TO_WGS.transform, part)
                label = ""
                best_overlap = 0.0
                best_name = ""
                for _unit_id, (unit_name, unit_commodity, unit_geom) in unit_meta.items():
                    if unit_commodity not in model.targets:
                        continue
                    overlap = wgs.intersection(unit_geom).area / max(wgs.area, 1e-9)
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_name = unit_name
                if best_overlap >= 0.5:
                    label = f"{best_name} {layer} tract"
                else:
                    label = f"Unnamed {layer} {model.id} tract {index + 1}"
                tract_cells = set(component)
                tract_capture = _capture(tract_cells, target_points, resolution)
                tracts.append(
                    {
                        "tract_id": f"tract:{layer}:{model.id}:{index + 1}",
                        "layer": layer,
                        "model_id": model.id,
                        "label": label,
                        "area_km2": round(part.area / 1_000_000, 3),
                        "threshold": threshold,
                        "capture": round(published_capture, 3),
                        "selection_capture": round(selection_capture, 3),
                        "area_share": round(published_area_share, 3),
                        "selection_area_share": round(
                            float(selected.sum()) / len(rows), 3
                        ),
                        "tract_capture": round(tract_capture, 3),
                        "tract_area_share": round(len(component) / len(rows), 3),
                        "lift": round(published_capture / max(published_area_share, 1e-9), 2),
                        "control_capture": round(control_capture, 3),
                        "discrimination": (
                            "poor"
                            if published_capture <= control_capture
                            else "better_than_control"
                        ),
                        "n_known": len(target_points),
                        "mean_score": round(
                            float(np.mean([scores[cell_to_row[cell]] for cell in component])), 3
                        ),
                        "calibration_status": calibration,
                        "depth_class": DEPTHS.get(model.depth_band, "unknown"),
                        "citation_ids": ";".join(model.citation_ids),
                        "geom_wkt": wgs.wkt,
                        "basis": f"screen:{layer}:{model.id}:threshold={threshold}",
                    }
                )
    return grid_frame, tracts
