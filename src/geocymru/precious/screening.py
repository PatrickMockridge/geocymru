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
from shapely.geometry import MultiPolygon, Point, box, shape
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
    "surface_indicator",
}
RECORD_CRITERIA = {"known_occurrence", "pathfinder", "workings"}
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


def _selected_at(
    lookup: dict[tuple[int, int], int],
    selected: np.ndarray,
    east: float,
    north: float,
    resolution: int,
) -> bool:
    index = lookup.get((int(east // resolution), int(north // resolution)))
    return bool(selected[index]) if index is not None else False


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
    lookup = {
        (int(row["easting"] // resolution), int(row["northing"] // resolution)): index
        for index, row in enumerate(rows)
    }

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

    sites = _load("sites.parquet")
    commodities = _load("site_commodities.parquet")
    groups: dict[str, set[str]] = collections.defaultdict(set)
    for row in commodities.filter(
        pl.col("evidence_class").is_in(["stated", "observed"])
    ).to_dicts():
        groups[row["commodity"]].add(row["site_id"])
    site_rows = {row["site_id"]: row for row in sites.to_dicts()}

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
    nmrw = _load("src_nmrw.parquet")
    workings_points = [
        _TO_BNG.transform(float(row["lon"]), float(row["lat"]))
        for row in nmrw.to_dicts()
        if row.get("lon") is not None and row.get("lat") is not None
    ]
    au_density = _density_grid(au_points, xs, ys)
    ag_density = _density_grid(ag_points, xs, ys)
    pathfinder_density = _density_grid(pathfinder_points, xs, ys)
    workings_density = _density_grid(workings_points, xs, ys)

    def normalized(grid_values: np.ndarray) -> np.ndarray:
        percentile = float(membership.get("occurrence_normalisation_percentile", 95))
        scale = float(np.percentile(grid_values, percentile)) or 1.0
        return np.clip(grid_values / scale, 0.0, 1.0)

    au_density = normalized(au_density)
    ag_density = normalized(ag_density)
    pathfinder_density = normalized(pathfinder_density)
    workings_density = normalized(workings_density)

    model_scores: dict[str, np.ndarray] = {}
    model_brownfield: dict[str, np.ndarray] = {}
    model_completeness: dict[str, np.ndarray] = {}
    for model in config.models:
        geo_weights = {
            key: weight for key, weight in model.criteria.items() if key in GEOLOGY_CRITERIA
        }
        record_weights = {
            key: weight for key, weight in model.criteria.items() if key in RECORD_CRITERIA
        }
        geo_total = sum(geo_weights.values()) or 1.0
        record_total = sum(record_weights.values()) or 1.0
        scores = []
        completeness_values = []
        brownfield = []
        for point in points:
            host_rows = [
                bed_props[int(candidate)]
                for candidate in bed_tree.query(point)
                if bed_geoms[int(candidate)].contains(point)
            ]
            host = host_rows[0] if host_rows else {}
            period = (host.get("PERIOD") or "").casefold()
            lithology = (host.get("LITHOLOGY") or "").casefold()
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
            values = {
                "host_match": (host_match, host_match is not None),
                "fault_proximity": (
                    _proximity(
                        fault_distance, float(membership.get("fault_proximity_scale_m", 1500))
                    ),
                    fault_distance is not None,
                ),
                "fault_density": (fault_density, bool(fault_geoms)),
                "igneous": (
                    _proximity(
                        igneous_distance, float(membership.get("igneous_proximity_scale_m", 3000))
                    ),
                    igneous_distance is not None,
                ),
                "surface_indicator": (
                    _proximity(
                        surface_distance, float(membership.get("surface_proximity_scale_m", 2500))
                    ),
                    surface_distance is not None,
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
            # host cannot be prospective on the wrong host.
            if (model.host_periods or model.host_lithologies) and host_match == 0.0:
                score = 0.0
            scores.append(score)
            completeness_values.append(known / geo_total)
            target_density = au_density if "AU" in model.targets else ag_density
            cell_ix = int((point.x - xs[0]) // resolution)
            cell_iy = int((point.y - ys[0]) // resolution)
            record_values = {
                "known_occurrence": target_density[cell_iy, cell_ix],
                "pathfinder": pathfinder_density[cell_iy, cell_ix],
                "workings": workings_density[cell_iy, cell_ix],
            }
            brownfield.append(
                sum(weight * record_values.get(key, 0.0) for key, weight in record_weights.items())
                / record_total
            )
        model_scores[model.id] = np.array(scores)
        model_brownfield[model.id] = np.array(brownfield)
        model_completeness[model.id] = np.array(completeness_values)

    grid_rows = []
    for index, row in enumerate(rows):
        payload = {
            "cell_id": f"cell:{int(row['easting'])}:{int(row['northing'])}",
            "easting": row["easting"],
            "northing": row["northing"],
            "lon": round(row["lon"], 5),
            "lat": round(row["lat"], 5),
            "au_density": round(float(au_density[row["iy"], row["ix"]]), 4),
            "ag_density": round(float(ag_density[row["iy"], row["ix"]]), 4),
            "pathfinder_density": round(float(pathfinder_density[row["iy"], row["ix"]]), 4),
            "workings_density": round(float(workings_density[row["iy"], row["ix"]]), 4),
        }
        for model in config.models:
            payload[f"geology_{model.id}"] = round(float(model_scores[model.id][index]), 4)
            payload[f"brownfield_{model.id}"] = round(float(model_brownfield[model.id][index]), 4)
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
    unit_geoms = (
        {row["unit_id"]: wkt.loads(row["geom_wkt"]) for row in unit_rows.to_dicts()}
        if unit_rows.height
        else {}
    )

    for model in config.models:
        for layer, score_map in (("geology", model_scores), ("brownfield", model_brownfield)):
            scores = score_map[model.id]
            target_codes = [code for code in model.targets if code in target_sets]
            target_sites = (
                set().union(*(target_sets[code] for code in target_codes))
                if target_codes
                else set()
            )
            target_points = site_points(target_sites)
            control_points = site_points(control)
            if not target_points:
                continue
            chosen = None
            calibration = "capture_target"
            for threshold in tract_cfg.get("thresholds", [0.3, 0.4, 0.5, 0.6, 0.7]):
                selected = scores >= float(threshold)
                area_share = float(selected.sum()) / len(scores)
                capture = sum(
                    1
                    for east, north in target_points
                    if _selected_at(lookup, selected, east, north, resolution)
                ) / len(target_points)
                if capture >= float(tract_cfg.get("capture_target", 0.8)) and area_share <= float(
                    tract_cfg.get("area_cap", 0.25)
                ):
                    chosen = (threshold, selected, area_share, capture)
                    break
            if chosen is None:
                # No threshold satisfies both the capture target and area cap.
                # Publish the top of the surface as an explicitly uncalibrated
                # compromise rather than drawing nothing.
                for fraction in (0.10, 0.08, 0.05):
                    threshold = float(np.quantile(scores, 1.0 - fraction))
                    selected = scores >= threshold
                    area_share = float(selected.sum()) / len(scores)
                    capture = sum(
                        1
                        for east, north in target_points
                        if _selected_at(lookup, selected, east, north, resolution)
                    ) / len(target_points)
                    chosen = (threshold, selected, area_share, capture)
                    calibration = "area_capped_uncalibrated"
                    break
            if chosen is None:
                continue
            threshold, selected, area_share, capture = chosen
            cells = [
                box(
                    row["easting"] - resolution / 2,
                    row["northing"] - resolution / 2,
                    row["easting"] + resolution / 2,
                    row["northing"] + resolution / 2,
                )
                for row, flag in zip(rows, selected, strict=False)
                if flag
            ]
            merged = unary_union(cells)
            parts = list(merged.geoms) if isinstance(merged, MultiPolygon) else [merged]
            parts = [
                part
                for part in parts
                if part.area / 1_000_000 >= float(tract_cfg.get("min_area_km2", 25))
            ]
            parts = sorted(parts, key=lambda part: part.area, reverse=True)[
                : int(tract_cfg.get("max_tracts_per_model", 8))
            ]
            if not parts:
                continue
            if max(part.area for part in parts) / 1_000_000 > float(
                tract_cfg.get("max_area_km2", 1500)
            ):
                continue
            for index, part in enumerate(parts):
                wgs = shapely_transform(_TO_WGS.transform, part)
                label = ""
                best_overlap = 0.0
                best_name = ""
                for unit_id, unit_geom in unit_geoms.items():
                    overlap = wgs.intersection(unit_geom).area / max(wgs.area, 1e-9)
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_name = unit_rows.filter(pl.col("unit_id") == unit_id)["name"][0]
                if best_overlap >= 0.5:
                    label = f"{best_name} {layer} tract"
                else:
                    label = f"Unnamed {layer} {model.id} tract {index + 1}"
                control_capture = sum(
                    1
                    for east, north in control_points
                    if _selected_at(lookup, selected, east, north, resolution)
                ) / max(len(control_points), 1)
                tracts.append(
                    {
                        "tract_id": f"tract:{layer}:{model.id}:{index + 1}",
                        "layer": layer,
                        "model_id": model.id,
                        "label": label,
                        "area_km2": round(part.area / 1_000_000, 3),
                        "threshold": threshold,
                        "capture": round(capture, 3),
                        "area_share": round(area_share, 3),
                        "lift": round(capture / max(area_share, 1e-9), 2),
                        "control_capture": round(control_capture, 3),
                        "discrimination": (
                            "poor" if capture <= control_capture else "better_than_control"
                        ),
                        "n_known": len(target_points),
                        "mean_score": round(float(scores[selected].mean()), 3),
                        "calibration_status": calibration,
                        "depth_class": DEPTHS.get(model.depth_band, "unknown"),
                        "citation_ids": ";".join(model.citation_ids),
                        "geom_wkt": wgs.wkt,
                        "basis": f"screen:{layer}:{model.id}:threshold={threshold}",
                    }
                )
    return grid_frame, tracts
