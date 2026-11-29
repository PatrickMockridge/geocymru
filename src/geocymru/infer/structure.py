# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Cluster recorded metal sites and link quarry/stoneworking probes.

The model is record-derived. Anchors are sites with stated or observed metal
commodities; inferred commodities never seed a cluster, a probe or a trend.
Distances are metres in EPSG:27700. A published trend is an alignment of
recorded workings, not a mapped vein.
"""

from __future__ import annotations

import collections
import math
from dataclasses import dataclass, field

import numpy as np
import polars as pl
import yaml
from pyproj import Transformer
from shapely import make_valid, wkt
from shapely.geometry import LineString, MultiLineString, Point
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union
from shapely.strtree import STRtree

from geocymru.geo import to_bng
from geocymru.infer.exposure import host_class
from geocymru.infer.models import load_structure_config
from geocymru.infer.neighbours import MINE_TYPES
from geocymru.infer.rules import METAL_COMMODITIES
from geocymru.infer.structure_models import (
    AssociationRule,
    StructureConfig,
    validate_structure_config,
)
from geocymru.infer.surface import landform
from geocymru.ingest.boundary import wales_shape
from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR, REPORTS_DIR

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
_TO_WGS = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)

PROBE_SITE_TYPES = {
    "quarry", "opencast", "processing", "workings", "mine_underground"
}
NON_METAL_COMMODITIES = {
    "SLATE", "STONE", "CALCITE", "SAND_GRAVEL", "CLAY", "OCHRE", "SILICA", "COAL"
}
CONFIDENCE_CAP = 0.85


@dataclass(frozen=True)
class Trend:
    strike_deg: float | None
    linearity: float
    length_km: float
    width_km: float
    aspect: float


@dataclass(frozen=True)
class Anchor:
    site_id: str
    east: float
    north: float
    site_type: str
    district_id: str
    host_unit: str
    host_unit_name: str
    host_period: str
    host_lithology: str
    host_confidence: float
    fault_distance_m: float | None
    commodities: frozenset[str]
    landform_class: str

    @property
    def point(self) -> Point:
        return Point(self.east, self.north)


@dataclass(frozen=True)
class Probe:
    probe_id: str
    name: str
    site_type: str
    east: float
    north: float
    lon: float
    lat: float
    host_unit: str
    host_unit_name: str
    host_period: str
    host_lithology: str
    exposure_class: str
    commodities: frozenset[str]

    @property
    def point(self) -> Point:
        return Point(self.east, self.north)


@dataclass
class StructurePrep:
    clusters: list[dict] = field(default_factory=list)
    associations: list[dict] = field(default_factory=list)
    sensitivity: list[dict] = field(default_factory=list)
    cluster_of_site: dict[str, str] = field(default_factory=dict)
    role_of_site: dict[str, str] = field(default_factory=dict)
    trend_by_site: dict[str, dict] = field(default_factory=dict)
    probe_host_by_site: dict[str, dict] = field(default_factory=dict)
    anchor_commodity: dict[str, str] = field(default_factory=dict)
    cluster_anchor_counts: dict[str, int] = field(default_factory=dict)
    cluster_commodity_counts: dict[str, collections.Counter] = field(default_factory=dict)


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _to_bng(value: str):
    return shapely_transform(_TO_BNG.transform, wkt.loads(value))


def _to_wgs(value):
    return shapely_transform(_TO_WGS.transform, value)


def _coords(site: dict) -> tuple[float, float] | None:
    east, north = site.get("easting"), site.get("northing")
    if east is not None and north is not None:
        return float(east), float(north)
    lon, lat = site.get("lon"), site.get("lat")
    if lon is not None and lat is not None:
        return to_bng(float(lon), float(lat))
    return None


def trend_metrics(points: list[tuple[float, float]]) -> Trend:
    """Fit a principal axis to BNG points; strike is clockwise from north."""
    if len(points) < 2:
        return Trend(None, 0.0, 0.0, 0.0, 0.0)
    array = np.asarray(points, dtype=float)
    centred = array - array.mean(axis=0)
    covariance = np.cov(centred, rowvar=False, bias=True)
    values, vectors = np.linalg.eigh(covariance)
    order = np.argsort(values)[::-1]
    values = values[order]
    vectors = vectors[:, order]
    total = float(values.sum())
    linearity = float(values[0] / total) if total > 0 else 0.0
    vx, vy = vectors[:, 0]
    if abs(vx) < 1e-12 and abs(vy) < 1e-12:
        return Trend(None, 0.0, 0.0, 0.0, 0.0)
    strike = math.degrees(math.atan2(float(vx), float(vy))) % 180
    along = centred @ np.array([vx, vy])
    across = centred @ np.array([-vy, vx])
    length_km = float(along.max() - along.min()) / 1000
    width_km = float(across.max() - across.min()) / 1000
    return Trend(
        strike_deg=round(strike, 1),
        linearity=round(linearity, 4),
        length_km=round(length_km, 3),
        width_km=round(width_km, 3),
        aspect=round(length_km / max(width_km, 0.1), 3),
    )


def _line_bearing(geometry) -> float | None:
    parts = (
        [geometry]
        if isinstance(geometry, LineString)
        else list(getattr(geometry, "geoms", []))
    )
    best: tuple[float, float] | None = None
    best_length = -1.0
    for part in parts:
        if not isinstance(part, LineString):
            continue
        coords = list(part.coords)
        if len(coords) < 2:
            continue
        dx = coords[-1][0] - coords[0][0]
        dy = coords[-1][1] - coords[0][1]
        length = math.hypot(dx, dy)
        if length > best_length and length > 0:
            best_length = length
            best = (dx, dy)
    if best is None:
        return None
    return math.degrees(math.atan2(best[0], best[1])) % 180


def fault_alignment(
    points: list[tuple[float, float]],
    strike: float | None,
    fault_geometries: list,
    fault_tree: STRtree | None,
    fault_properties: list[dict],
    search_m: float,
) -> tuple[float, list[str]]:
    if strike is None or fault_tree is None or not points:
        return 0.0, []
    found: dict[int, float] = {}
    for east, north in points:
        point = Point(east, north)
        for candidate in fault_tree.query(point.buffer(search_m)):
            index = int(candidate)
            distance = float(fault_geometries[index].distance(point))
            if distance <= search_m:
                found[index] = min(found.get(index, math.inf), distance)
    scored: list[tuple[float, float, float, str]] = []
    for index, distance in found.items():
        bearing = _line_bearing(fault_geometries[index])
        if bearing is None:
            continue
        delta = abs(strike - bearing)
        delta = min(delta, 180 - delta)
        alignment = max(0.0, math.cos(math.radians(2 * delta)))
        weight = 1 / (1 + distance / 500)
        fault_type = str(fault_properties[index].get("Fault_type") or "")
        scored.append((alignment, weight, distance, fault_type))
    if not scored:
        return 0.0, []
    scored.sort(key=lambda item: item[2])
    scored = scored[:3]
    total_weight = sum(item[1] for item in scored) or 1.0
    value = sum(item[0] * item[1] for item in scored) / total_weight
    types = sorted({item[3] for item in scored if item[3]})
    return round(value, 4), types


def cluster_points(
    points: list[tuple[float, float]],
    *,
    link_m: float,
    max_span_m: float,
    min_size: int,
) -> list[list[int]]:
    """Single-link clusters with a diameter guard, deterministic order."""
    count = len(points)
    if count < min_size:
        return []
    array = np.asarray(points, dtype=float)
    parent = list(range(count))
    size = [1] * count
    members = {index: [index] for index in range(count)}
    diameter = {index: 0.0 for index in range(count)}

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    pairs: list[tuple[float, int, int]] = []
    for first in range(count):
        if first + 1 >= count:
            continue
        deltas = array[first + 1 :] - array[first]
        distances = np.hypot(deltas[:, 0], deltas[:, 1])
        for offset in np.where(distances <= link_m)[0]:
            pairs.append((float(distances[offset]), first, first + 1 + int(offset)))
    pairs.sort()

    for distance, first, second in pairs:
        root_first = find(first)
        root_second = find(second)
        if root_first == root_second:
            continue
        cross = max(
            math.hypot(array[a, 0] - array[b, 0], array[a, 1] - array[b, 1])
            for a in members[root_first]
            for b in members[root_second]
        )
        new_diameter = max(diameter[root_first], diameter[root_second], cross, distance)
        if new_diameter > max_span_m:
            continue
        if size[root_first] < size[root_second]:
            root_first, root_second = root_second, root_first
        parent[root_second] = root_first
        size[root_first] += size[root_second]
        members[root_first].extend(members[root_second])
        diameter[root_first] = new_diameter
        del members[root_second]

    groups = [
        sorted(group)
        for root, group in members.items()
        if find(root) == root and len(group) >= min_size
    ]
    groups.sort(key=lambda group: (-len(group), group[0]))
    return groups


def _cluster_confidence(
    *,
    n_anchors: int,
    linearity: float,
    fault_alignment_value: float,
    probe_fraction: float,
    valley_share: float,
    weights,
    valley_threshold: float,
) -> float:
    value = (
        weights.base
        + weights.per_anchor * min(n_anchors, weights.anchor_cap)
        + weights.linearity * linearity
        + weights.fault_alignment * fault_alignment_value
        + weights.probe_fraction * probe_fraction
    )
    value = min(CONFIDENCE_CAP, value)
    if valley_share >= valley_threshold:
        value *= 0.85
    return round(value, 2)


def _trend_line(
    centroid: tuple[float, float],
    strike: float,
    length_km: float,
    wales_bng: BaseGeometry,
) -> LineString | None:
    radians = math.radians(strike)
    unit = (math.sin(radians), math.cos(radians))
    half = min(5000.0, max(500.0, length_km * 1000 * 0.55))
    start = (
        centroid[0] - unit[0] * half,
        centroid[1] - unit[1] * half,
    )
    end = (
        centroid[0] + unit[0] * half,
        centroid[1] + unit[1] * half,
    )
    line = LineString([start, end])
    clipped = make_valid(line.intersection(wales_bng))
    if clipped.is_empty:
        return None
    if isinstance(clipped, MultiLineString):
        clipped = max(clipped.geoms, key=lambda part: part.length)
    if not isinstance(clipped, LineString) or clipped.length < 1:
        return None
    return clipped


def _load_indicators() -> tuple[list[dict], set[str]]:
    path = CONFIG_DIR / "precious" / "surface_indicators.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    rows = []
    for item in (data or {}).get("indicators", []):
        lon, lat = item.get("lon"), item.get("lat")
        if lon is None or lat is None:
            continue
        east, north = _TO_BNG.transform(float(lon), float(lat))
        rows.append(
            {
                "id": str(item.get("id") or ""),
                "kind": str(item.get("kind") or ""),
                "east": float(east),
                "north": float(north),
                "citation_ids": list(item.get("citation_ids") or []),
            }
        )
    return rows, {row["kind"] for row in rows if row["kind"]}


def _unit_names(bedrock: pl.DataFrame) -> dict[str, str]:
    names: dict[str, str] = {}
    if bedrock.height == 0:
        return names
    for row in bedrock.to_dicts():
        code = str(row.get("LEX_RCS") or "")
        if code and code not in names:
            names[code] = str(row.get("BASE_TERM") or "")
    return names


def build_probes(
    sites: pl.DataFrame,
    geology_by_site: dict[str, list[dict]],
    commodities_by_site: dict[str, set[str]],
    quarry_exposure: pl.DataFrame,
) -> list[Probe]:
    bedrock = _load("geology_bedrock.parquet")
    units = _unit_names(bedrock)
    probes: list[Probe] = []
    for row in quarry_exposure.to_dicts() if quarry_exposure.height else []:
        lon, lat = row.get("lon"), row.get("lat")
        if lon is None or lat is None:
            continue
        east, north = _TO_BNG.transform(float(lon), float(lat))
        code = str(row.get("host_unit_code") or "")
        probes.append(
            Probe(
                probe_id=f"quarry:{row.get('nprn') or len(probes)}",
                name=str(row.get("name") or "Quarry"),
                site_type="quarry",
                east=east,
                north=north,
                lon=float(lon),
                lat=float(lat),
                host_unit=code,
                host_unit_name=units.get(code, ""),
                host_period=str(row.get("host_period") or ""),
                host_lithology=str(row.get("host_lithology") or ""),
                exposure_class=str(row.get("exposure_class") or "unknown"),
                commodities=frozenset(),
            )
        )

    for site in sites.to_dicts():
        if (site.get("site_type") or "") not in PROBE_SITE_TYPES:
            continue
        coords = _coords(site)
        if coords is None:
            continue
        east, north = coords
        host_rows = [
            row for row in geology_by_site.get(site["site_id"], []) if row["role"] == "host"
        ]
        host = max(host_rows, key=lambda row: row["confidence"]) if host_rows else {}
        lithology = str(host.get("lithology") or "")
        codes = commodities_by_site.get(site["site_id"], set())
        if not (codes & NON_METAL_COMMODITIES) and not any(
            term in lithology.casefold() for term in ("slate", "stone", "limestone", "sandstone")
        ):
            continue
        exposure_class = (
            host_class(
                {
                    "TYPE": host.get("type") or "",
                    "BASE_TERM": host.get("unit_name") or "",
                    "LITHOLOGY": lithology,
                }
            )
            if host
            else "unknown"
        )
        lon, lat = site.get("lon"), site.get("lat")
        if lon is None or lat is None:
            lon, lat = _TO_WGS.transform(east, north)
        existing = next(
            (
                index
                for index, probe in enumerate(probes)
                if math.hypot(east - probe.east, north - probe.north) <= 100
            ),
            None,
        )
        if existing is not None:
            probe = probes[existing]
            probes[existing] = Probe(
                probe_id=probe.probe_id,
                name=probe.name,
                site_type=probe.site_type,
                east=probe.east,
                north=probe.north,
                lon=probe.lon,
                lat=probe.lat,
                host_unit=probe.host_unit or str(host.get("unit_code") or ""),
                host_unit_name=(
                    probe.host_unit_name or str(host.get("unit_name") or "")
                ),
                host_period=probe.host_period or str(host.get("period") or ""),
                host_lithology=probe.host_lithology or lithology,
                exposure_class=(
                    probe.exposure_class
                    if probe.exposure_class != "unknown"
                    else exposure_class
                ),
                commodities=frozenset(set(probe.commodities) | set(codes)),
            )
            continue
        probes.append(
            Probe(
                probe_id=str(site["site_id"]),
                name=str(site.get("canonical_name") or "Quarry"),
                site_type=str(site.get("site_type") or "quarry"),
                east=east,
                north=north,
                lon=float(lon),
                lat=float(lat),
                host_unit=str(host.get("unit_code") or ""),
                host_unit_name=str(host.get("unit_name") or ""),
                host_period=str(host.get("period") or ""),
                host_lithology=lithology,
                exposure_class=exposure_class,
                commodities=frozenset(codes),
            )
        )
    return probes


def _probe_matches_rule(probe: Probe, rule: AssociationRule, anchor: Anchor) -> bool:
    if not (anchor.commodities & set(rule.mine_commodities)):
        return False
    if probe.site_type not in rule.probe_site_types:
        return False
    if rule.probe_host_classes and probe.exposure_class not in rule.probe_host_classes:
        return False
    if rule.probe_commodities:
        commodity_ok = bool(probe.commodities & set(rule.probe_commodities))
        lithology_ok = any(
            term.casefold() in probe.host_lithology.casefold()
            for term in rule.probe_lithologies
        )
        if not commodity_ok and not lithology_ok:
            return False
    return True


def _same_unit(anchor: Anchor, probe: Probe) -> bool:
    return bool(
        anchor.host_unit
        and probe.host_unit
        and anchor.host_unit == probe.host_unit
    )


def match_associations(
    anchors: list[Anchor],
    probes: list[Probe],
    rules: list[AssociationRule],
    *,
    indicator_search_m: float,
    distance_penalty: float,
) -> tuple[list[dict], dict[str, dict]]:
    if not anchors or not probes or not rules:
        return [], {}
    indicators, _ = _load_indicators()
    indicator_points = [Point(row["east"], row["north"]) for row in indicators]
    indicator_tree = STRtree(indicator_points) if indicator_points else None
    probe_points = [probe.point for probe in probes]
    probe_tree = STRtree(probe_points)
    max_search = max(rule.max_distance_m for rule in rules)
    rows: list[dict] = []
    best_same_unit: dict[str, dict] = {}

    for anchor in anchors:
        candidates = probe_tree.query(anchor.point.buffer(max_search))
        for candidate in candidates:
            index = int(candidate)
            probe = probes[index]
            distance = float(probe_points[index].distance(anchor.point))
            for rule in rules:
                if distance > rule.max_distance_m:
                    continue
                if not _probe_matches_rule(probe, rule, anchor):
                    continue
                same_unit = _same_unit(anchor, probe)
                if rule.same_unit and not same_unit:
                    continue
                indicator_ids: list[str] = []
                indicator_citations: list[str] = []
                if rule.requires_indicator and indicator_tree is not None:
                    allowed = set(rule.requires_indicator)
                    found = set()
                    for target in (anchor.point, probe.point):
                        for item in indicator_tree.query(target.buffer(indicator_search_m)):
                            item_index = int(item)
                            indicator = indicators[item_index]
                            if indicator["kind"] not in allowed:
                                continue
                            if indicator_points[item_index].distance(target) <= indicator_search_m:
                                found.add(item_index)
                                indicator_citations.extend(indicator["citation_ids"])
                    if not found:
                        continue
                    indicator_ids = sorted(indicators[item]["id"] for item in found)
                confidence = rule.confidence * (
                    1 - distance_penalty * distance / rule.max_distance_m
                )
                if same_unit and anchor.host_confidence < 0.9:
                    confidence = min(confidence, 0.75)
                confidence = round(min(CONFIDENCE_CAP, confidence), 2)
                basis = (
                    f"rule:{rule.id};distance={round(distance)}m;"
                    f"same_unit={str(same_unit).lower()};"
                    f"host={anchor.host_unit or 'unknown'}"
                )
                citation_ids = sorted(
                    set(rule.citation_ids) | set(indicator_citations)
                )
                row = {
                    "association_id": f"assoc:{rule.id}:{anchor.site_id}:{probe.probe_id}",
                    "site_id": anchor.site_id,
                    "probe_site_id": probe.probe_id,
                    "probe_name": probe.name,
                    "probe_site_type": probe.site_type,
                    "rule_id": rule.id,
                    "distance_m": round(distance, 1),
                    "same_unit": same_unit,
                    "mine_host_unit": anchor.host_unit,
                    "probe_host_unit": probe.host_unit,
                    "probe_host_class": probe.exposure_class,
                    "indicator_ids": ";".join(indicator_ids),
                    "probe_lon": round(probe.lon, 6),
                    "probe_lat": round(probe.lat, 6),
                    "basis": basis,
                    "confidence": confidence,
                    "citation_ids": ";".join(citation_ids),
                    "is_inferred": True,
                }
                rows.append(row)
                if same_unit:
                    current = best_same_unit.get(anchor.site_id)
                    if current is None or confidence > current["confidence"]:
                        best_same_unit[anchor.site_id] = {
                            "association_id": row["association_id"],
                            "unit_code": probe.host_unit,
                            "unit_name": probe.host_unit_name,
                            "period": probe.host_period,
                            "lithology": probe.host_lithology,
                            "confidence": confidence,
                        }
    rows.sort(key=lambda row: (row["site_id"], -row["confidence"], row["probe_site_id"]))
    return rows, best_same_unit


def _anchors(
    sites: pl.DataFrame,
    geology_by_site: dict[str, list[dict]],
    terrain_by_site: dict[str, dict],
    district_by_site: dict[str, dict],
    stated_by_site: dict[str, set[str]],
) -> list[Anchor]:
    anchors: list[Anchor] = []
    for site in sites.to_dicts():
        site_id = str(site["site_id"])
        codes = {
            code for code in stated_by_site.get(site_id, set()) if code in METAL_COMMODITIES
        }
        if not codes:
            continue
        site_type = str(site.get("site_type") or "unknown")
        if site_type not in MINE_TYPES and not (site_type == "opencast" and codes):
            continue
        coords = _coords(site)
        if coords is None:
            continue
        host_rows = [
            row for row in geology_by_site.get(site_id, []) if row["role"] == "host"
        ]
        host = max(host_rows, key=lambda row: row["confidence"]) if host_rows else {}
        ground = terrain_by_site.get(site_id, {})
        district = district_by_site.get(site_id, {"district_id": "unassigned"})
        anchors.append(
            Anchor(
                site_id=site_id,
                east=coords[0],
                north=coords[1],
                site_type=site_type,
                district_id=str(district.get("district_id") or "unassigned"),
                host_unit=str(host.get("unit_code") or ""),
                host_unit_name=str(host.get("unit_name") or ""),
                host_period=str(host.get("period") or ""),
                host_lithology=str(host.get("lithology") or ""),
                host_confidence=float(host.get("confidence") or 0.0),
                fault_distance_m=(
                    float(host["fault_distance_m"])
                    if host.get("fault_distance_m") is not None
                    else None
                ),
                commodities=frozenset(codes),
                landform_class=landform(
                    ground.get("tpi_100m"),
                    ground.get("slope_deg"),
                    site_type,
                    ground.get("roughness"),
                ),
            )
        )
    anchors.sort(key=lambda anchor: anchor.site_id)
    return anchors


def _cluster_sites(
    sites: pl.DataFrame,
    anchors: list[Anchor],
    groups: list[list[int]],
    link_m: float,
) -> dict[int, list[str]]:
    """Assign MINE_TYPES non-anchor sites to the nearest anchor group."""
    anchor_ids = {anchor.site_id for anchor in anchors}
    assignments: dict[int, list[str]] = collections.defaultdict(list)
    for site in sites.to_dicts():
        site_id = str(site["site_id"])
        if site_id in anchor_ids:
            continue
        if (site.get("site_type") or "") not in MINE_TYPES:
            continue
        coords = _coords(site)
        if coords is None:
            continue
        best: tuple[float, int] | None = None
        for group_index, group in enumerate(groups):
            for member in group:
                anchor = anchors[member]
                distance = math.hypot(coords[0] - anchor.east, coords[1] - anchor.north)
                if distance <= link_m and (best is None or distance < best[0]):
                    best = (distance, group_index)
        if best is not None:
            assignments[best[1]].append(site_id)
    return assignments


def _cluster_row(
    *,
    anchor_rows: list[Anchor],
    member_ids: list[str],
    associations: list[dict],
    district_names: dict[str, str],
    fault_geometries: list,
    fault_tree: STRtree | None,
    fault_properties: list[dict],
    wales_bng: BaseGeometry,
    weights,
    trend_weights,
    config,
) -> tuple[dict, dict]:
    points = [(anchor.east, anchor.north) for anchor in anchor_rows]
    array = np.asarray(points, dtype=float)
    centroid = (float(array[:, 0].mean()), float(array[:, 1].mean()))
    trend = trend_metrics(points)
    districts = collections.Counter(anchor.district_id for anchor in anchor_rows)
    district_id = sorted(districts.items(), key=lambda item: (-item[1], item[0]))[0][0]
    commodity_counts: collections.Counter[str] = collections.Counter()
    for anchor in anchor_rows:
        for commodity in anchor.commodities:
            commodity_counts[commodity] += 1
    dominant = sorted(
        commodity_counts.items(), key=lambda item: (-item[1], item[0])
    )[0][0]
    host_units = collections.Counter(
        anchor.host_unit or anchor.host_period or "unknown" for anchor in anchor_rows
    )
    host_count = sorted(
        host_units.items(), key=lambda item: (-item[1], item[0])
    )[0][1]
    host_coherence = round(host_count / len(anchor_rows), 4)
    period_counts = collections.Counter(
        anchor.host_period for anchor in anchor_rows if anchor.host_period
    )
    host_period = (
        sorted(period_counts.items(), key=lambda item: (-item[1], item[0]))[0][0]
        if period_counts
        else ""
    )
    valley_share = round(
        sum(1 for anchor in anchor_rows if anchor.landform_class == "valley_floor")
        / len(anchor_rows),
        4,
    )
    anchor_ids = {anchor.site_id for anchor in anchor_rows}
    anchor_associations = [
        row for row in associations if row["site_id"] in anchor_ids
    ]
    probe_ids = {row["probe_site_id"] for row in anchor_associations}
    anchored_with_probe = {row["site_id"] for row in anchor_associations}
    probe_fraction = round(len(anchored_with_probe) / len(anchor_rows), 4)
    fault_value, fault_types = fault_alignment(
        points,
        trend.strike_deg,
        fault_geometries,
        fault_tree,
        fault_properties,
        config.fault_search_m,
    )
    fault_distances = [
        anchor.fault_distance_m
        for anchor in anchor_rows
        if anchor.fault_distance_m is not None
    ]
    fault_distance = round(float(np.median(fault_distances)), 1) if fault_distances else None
    cluster_conf = _cluster_confidence(
        n_anchors=len(anchor_rows),
        linearity=trend.linearity,
        fault_alignment_value=fault_value,
        probe_fraction=probe_fraction,
        valley_share=valley_share,
        weights=weights,
        valley_threshold=config.valley_bias_threshold,
    )
    has_trend = (
        trend.strike_deg is not None
        and len(anchor_rows) >= config.trend_min_anchors
        and trend.linearity >= config.trend_min_linearity
    )
    trend_conf = None
    if has_trend:
        trend_conf = _cluster_confidence(
            n_anchors=len(anchor_rows),
            linearity=trend.linearity,
            fault_alignment_value=fault_value,
            probe_fraction=probe_fraction,
            valley_share=valley_share,
            weights=trend_weights,
            valley_threshold=config.valley_bias_threshold,
        )
    hull = make_valid(
        unary_union([Point(east, north).buffer(250) for east, north in points])
    )
    line = (
        _trend_line(centroid, trend.strike_deg, trend.length_km, wales_bng)
        if has_trend and trend.strike_deg is not None
        else None
    )
    district_name = district_names.get(district_id, district_id.replace("_", " "))
    centroid_lon, centroid_lat = _TO_WGS.transform(*centroid)
    basis = (
        f"rule:structure.cluster;anchors={len(anchor_rows)};"
        f"linearity={trend.linearity};fault_alignment={fault_value}"
    )
    if valley_share >= config.valley_bias_threshold:
        basis += ";valley_bias"
    if has_trend:
        basis += f";trend={trend.strike_deg}"
    row = {
        "cluster_id": "",
        "district_id": district_id,
        "name": f"{district_name} {dominant} cluster",
        "n_anchors": len(anchor_rows),
        "n_sites": len(anchor_rows) + len(member_ids),
        "n_quarry_probes": len(probe_ids),
        "dominant_commodity": dominant,
        "commodities": ";".join(sorted(commodity_counts)),
        "host_unit_codes": ";".join(
            sorted({anchor.host_unit for anchor in anchor_rows if anchor.host_unit})
        ),
        "host_period": host_period,
        "host_coherence": host_coherence,
        "probe_fraction": probe_fraction,
        "centroid_lon": round(float(centroid_lon), 6),
        "centroid_lat": round(float(centroid_lat), 6),
        "east_m": round(centroid[0], 1),
        "north_m": round(centroid[1], 1),
        "length_km": trend.length_km,
        "width_km": trend.width_km,
        "aspect": trend.aspect,
        "strike_deg": trend.strike_deg if has_trend else None,
        "linearity": trend.linearity,
        "fault_alignment": fault_value,
        "fault_distance_m": fault_distance,
        "fault_types": ";".join(fault_types),
        "valley_share": valley_share,
        "confidence": cluster_conf,
        "trend_confidence": trend_conf,
        "basis": basis,
        "citation_ids": "cite-source-bgs625k",
        "geom_wkt": _to_wgs(line).wkt if line is not None else "",
        "hull_wkt": _to_wgs(hull).wkt,
        "is_inferred": True,
    }
    meta = {
        "centroid": centroid,
        "trend": trend,
        "has_trend": has_trend,
        "trend_conf": trend_conf,
        "cluster_conf": cluster_conf,
        "anchor_ids": anchor_ids,
        "member_ids": member_ids,
        "commodity_counts": commodity_counts,
        "anchor_rows": anchor_rows,
    }
    return row, meta


def prepare_structure(
    sites: pl.DataFrame,
    geology_by_site: dict[str, list[dict]],
    terrain_by_site: dict[str, dict],
    district_by_site: dict[str, dict],
    stated_by_site: dict[str, set[str]],
    district_names: dict[str, str],
    *,
    config: StructureConfig | None = None,
) -> StructurePrep:
    config = config or load_structure_config()
    indicators, indicator_kinds = _load_indicators()
    errors = validate_structure_config(config, indicator_kinds=indicator_kinds)
    if errors:
        raise ValueError("; ".join(errors))
    del indicators

    anchors = _anchors(
        sites, geology_by_site, terrain_by_site, district_by_site, stated_by_site
    )
    points = [(anchor.east, anchor.north) for anchor in anchors]
    groups = cluster_points(
        points,
        link_m=config.clusters.link_radius_m,
        max_span_m=config.clusters.max_span_m,
        min_size=config.clusters.min_anchors,
    )
    member_assignments = _cluster_sites(
        sites, anchors, groups, config.clusters.link_radius_m
    )

    faults = _load("geology_faults.parquet")
    fault_geometries = (
        [_to_bng(value) for value in faults["wkt"].to_list()]
        if faults.height
        else []
    )
    fault_properties = faults.drop("wkt").to_dicts() if faults.height else []
    fault_tree = STRtree(fault_geometries) if fault_geometries else None

    quarry_exposure = _load("quarry_exposure.parquet")
    commodities_by_site = {
        site_id: set(codes) for site_id, codes in stated_by_site.items()
    }
    probes = build_probes(sites, geology_by_site, commodities_by_site, quarry_exposure)
    associations, probe_hosts = match_associations(
        anchors,
        probes,
        config.rules,
        indicator_search_m=config.associations.indicator_search_m,
        distance_penalty=config.associations.distance_penalty,
    )

    wales = wales_shape()
    wales_bng = make_valid(shapely_transform(_TO_BNG.transform, wales))

    prep = StructurePrep(associations=associations, probe_host_by_site=probe_hosts)
    for anchor in anchors:
        codes = sorted(anchor.commodities)
        if codes:
            prep.anchor_commodity[anchor.site_id] = codes[0]

    coords_by_site: dict[str, tuple[float, float]] = {}
    for site in sites.to_dicts():
        coords = _coords(site)
        if coords is not None:
            coords_by_site[str(site["site_id"])] = coords

    pairs: list[tuple[dict, dict]] = []
    for group_index, group in enumerate(groups):
        anchor_rows = [anchors[index] for index in group]
        member_ids = member_assignments.get(group_index, [])
        row, meta = _cluster_row(
            anchor_rows=anchor_rows,
            member_ids=member_ids,
            associations=associations,
            district_names=district_names,
            fault_geometries=fault_geometries,
            fault_tree=fault_tree,
            fault_properties=fault_properties,
            wales_bng=wales_bng,
            weights=config.clusters.weights,
            trend_weights=config.clusters.trend_weights,
            config=config.clusters,
        )
        pairs.append((row, meta))

    pairs.sort(
        key=lambda pair: (
            pair[0]["district_id"],
            -pair[0]["n_anchors"],
            min(anchor.site_id for anchor in pair[1]["anchor_rows"]),
        )
    )
    district_indices: collections.Counter[str] = collections.Counter()
    for row, meta in pairs:
        district = row["district_id"]
        district_indices[district] += 1
        row["cluster_id"] = f"cl:{district}:{district_indices[district]}"
        row["name"] = f"{row['name']} {district_indices[district]}"
        prep.clusters.append(row)
        prep.cluster_anchor_counts[row["cluster_id"]] = len(meta["anchor_rows"])
        prep.cluster_commodity_counts[row["cluster_id"]] = meta["commodity_counts"]
        for anchor in meta["anchor_rows"]:
            prep.cluster_of_site[anchor.site_id] = row["cluster_id"]
            prep.role_of_site[anchor.site_id] = "anchor"
        for site_id in meta["member_ids"]:
            prep.cluster_of_site[site_id] = row["cluster_id"]
            prep.role_of_site[site_id] = "member"
        if meta["has_trend"] and meta["trend_conf"] is not None:
            strike = meta["trend"].strike_deg or 0.0
            radians = math.radians(strike)
            unit_x, unit_y = math.sin(radians), math.cos(radians)
            for site_id in list(meta["anchor_ids"]) + list(meta["member_ids"]):
                coords = coords_by_site.get(site_id)
                if coords is None:
                    distance_to_axis = None
                    along_km = None
                else:
                    dx = coords[0] - meta["centroid"][0]
                    dy = coords[1] - meta["centroid"][1]
                    along_km = round((dx * unit_x + dy * unit_y) / 1000, 3)
                    distance_to_axis = round(abs(dx * -unit_y + dy * unit_x), 1)
                prep.trend_by_site[site_id] = {
                    "cluster_id": row["cluster_id"],
                    "strike_deg": meta["trend"].strike_deg,
                    "confidence": meta["trend_conf"],
                    "linearity": meta["trend"].linearity,
                    "distance_to_axis_m": distance_to_axis,
                    "along_axis_km": along_km,
                }

    prep.sensitivity = _sensitivity(points, config.clusters, wales_bng)
    for row in associations:
        prep.role_of_site.setdefault(row["site_id"], "probe_only")
    return prep


def _sensitivity(points, config, wales_bng: BaseGeometry) -> list[dict]:
    rows = []
    area_m2 = max(float(wales_bng.area), 1.0)
    count = len(points)
    for link_m in config.sensitivity_link_m:
        groups = cluster_points(
            points,
            link_m=float(link_m),
            max_span_m=config.max_span_m,
            min_size=config.min_anchors,
        )
        sizes = sorted(len(group) for group in groups)
        with_trend = sum(
            1
            for group in groups
            if len(group) >= config.trend_min_anchors
            and trend_metrics([points[index] for index in group]).linearity
            >= config.trend_min_linearity
        )
        lam = (count - 1) * math.pi * float(link_m) ** 2 / area_m2 if count > 1 else 0.0
        expected = (
            count
            * (1 - math.exp(-lam) * (1 + lam + lam**2 / 2))
            if lam > 0
            else 0.0
        )
        rows.append(
            {
                "link_m": int(link_m),
                "n_clusters": len(groups),
                "n_anchor_sites_in_clusters": sum(sizes),
                "median_anchors": float(np.median(sizes)) if sizes else 0.0,
                "n_clusters_with_trend": with_trend,
                "expected_three_plus_sites_null": round(expected, 1),
                "note": "descriptive Poisson null, not a significance test",
            }
        )
    return rows


def _empty_frame(name: str) -> pl.DataFrame:
    schemas = {
        "mine_clusters": {
            "cluster_id": pl.String, "name": pl.String, "district_id": pl.String,
            "n_anchors": pl.Int64, "n_sites": pl.Int64, "n_quarry_probes": pl.Int64,
            "dominant_commodity": pl.String, "commodities": pl.String,
            "host_unit_codes": pl.String, "host_period": pl.String,
            "host_coherence": pl.Float64, "probe_fraction": pl.Float64,
            "centroid_lon": pl.Float64, "centroid_lat": pl.Float64,
            "east_m": pl.Float64, "north_m": pl.Float64,
            "length_km": pl.Float64, "width_km": pl.Float64, "aspect": pl.Float64,
            "strike_deg": pl.Float64, "linearity": pl.Float64,
            "fault_alignment": pl.Float64, "fault_distance_m": pl.Float64,
            "fault_types": pl.String, "valley_share": pl.Float64,
            "confidence": pl.Float64, "trend_confidence": pl.Float64,
            "basis": pl.String, "citation_ids": pl.String,
            "geom_wkt": pl.String, "hull_wkt": pl.String, "is_inferred": pl.Boolean,
        },
        "site_structure": {
            "site_id": pl.String, "cluster_id": pl.String, "cluster_name": pl.String,
            "role": pl.String, "strike_deg": pl.Float64, "linearity": pl.Float64,
            "distance_to_axis_m": pl.Float64, "along_axis_km": pl.Float64,
            "cluster_confidence": pl.Float64, "trend_confidence": pl.Float64,
            "fault_alignment": pl.Float64, "probe_count": pl.Int64,
            "probe_host_class": pl.String, "probe_host_unit_code": pl.String,
            "probe_host_unit_name": pl.String, "probe_host_period": pl.String,
            "probe_host_lithology": pl.String, "probe_confidence": pl.Float64,
            "association_ids": pl.String, "commodity_coherence": pl.Float64,
            "convergence_score": pl.Float64, "convergence_components": pl.String,
            "basis": pl.String, "confidence": pl.Float64, "is_inferred": pl.Boolean,
        },
        "site_associations": {
            "association_id": pl.String, "site_id": pl.String,
            "probe_site_id": pl.String, "probe_name": pl.String,
            "probe_site_type": pl.String, "rule_id": pl.String,
            "distance_m": pl.Float64, "same_unit": pl.Boolean,
            "mine_host_unit": pl.String, "probe_host_unit": pl.String,
            "probe_host_class": pl.String, "indicator_ids": pl.String,
            "probe_lon": pl.Float64, "probe_lat": pl.Float64,
            "basis": pl.String, "confidence": pl.Float64,
            "citation_ids": pl.String, "is_inferred": pl.Boolean,
        },
    }
    return pl.DataFrame(schema=schemas[name])


def write_structure(prep: StructurePrep) -> dict[str, int]:
    if not prep.clusters:
        _empty_frame("mine_clusters").write_parquet(NORMALIZED_DIR / "mine_clusters.parquet")
    else:
        pl.DataFrame(prep.clusters).write_parquet(NORMALIZED_DIR / "mine_clusters.parquet")
    if not prep.associations:
        _empty_frame("site_associations").write_parquet(
            NORMALIZED_DIR / "site_associations.parquet"
        )
    else:
        pl.DataFrame(prep.associations).write_parquet(
            NORMALIZED_DIR / "site_associations.parquet"
        )

    cluster_by_id = {row["cluster_id"]: row for row in prep.clusters}
    associations_by_site: dict[str, list[dict]] = collections.defaultdict(list)
    for row in prep.associations:
        associations_by_site[row["site_id"]].append(row)
    rows: list[dict] = []
    all_sites = set(prep.cluster_of_site) | set(associations_by_site)
    for site_id in sorted(all_sites):
        cluster_id = prep.cluster_of_site.get(site_id, "")
        cluster = cluster_by_id.get(cluster_id)
        trend = prep.trend_by_site.get(site_id)
        site_associations = associations_by_site.get(site_id, [])
        probe_confidence = max(
            (row["confidence"] for row in site_associations), default=0.0
        )
        same_unit_rows = [row for row in site_associations if row["same_unit"]]
        best_probe = (
            max(same_unit_rows, key=lambda row: row["confidence"])
            if same_unit_rows
            else None
        )
        commodity = prep.anchor_commodity.get(site_id, "")
        coherence = 0.0
        if cluster is not None and commodity:
            counter = prep.cluster_commodity_counts.get(cluster["cluster_id"], {})
            total = prep.cluster_anchor_counts.get(cluster["cluster_id"], 0)
            if total:
                coherence = round(counter.get(commodity, 0) / total, 4)
        cluster_conf = float(cluster["confidence"]) if cluster else 0.0
        trend_conf = (
            float(trend["confidence"])
            if trend
            else float(cluster.get("trend_confidence") or 0.0)
            if cluster
            else 0.0
        )
        convergence = min(
            CONFIDENCE_CAP,
            0.35 * cluster_conf
            + 0.25 * trend_conf
            + 0.25 * probe_confidence
            + 0.15 * coherence,
        )
        components = (
            f"cluster={cluster_conf:.2f};trend={trend_conf:.2f};"
            f"probe={probe_confidence:.2f};coherence={coherence:.2f}"
        )
        rule_ids = sorted({row["rule_id"] for row in site_associations})
        basis = (
            f"{cluster['basis']};probe={','.join(rule_ids)}"
            if cluster and rule_ids
            else cluster["basis"]
            if cluster
            else f"rule:structure.probe:{site_associations[0]['association_id']}"
            if site_associations
            else "rule:structure.unknown"
        )
        rows.append(
            {
                "site_id": site_id,
                "cluster_id": cluster_id,
                "cluster_name": cluster["name"] if cluster else "",
                "role": prep.role_of_site.get(site_id, "probe_only"),
                "strike_deg": (
                    trend["strike_deg"]
                    if trend
                    else cluster.get("strike_deg")
                    if cluster
                    else None
                ),
                "linearity": (
                    trend["linearity"]
                    if trend
                    else cluster.get("linearity")
                    if cluster
                    else None
                ),
                "distance_to_axis_m": trend["distance_to_axis_m"] if trend else None,
                "along_axis_km": trend["along_axis_km"] if trend else None,
                "cluster_confidence": cluster_conf,
                "trend_confidence": (
                    trend_conf if cluster or trend else None
                ),
                "fault_alignment": cluster["fault_alignment"] if cluster else None,
                "probe_count": len({row["probe_site_id"] for row in site_associations}),
                "probe_host_class": ";".join(
                    sorted({row["probe_host_class"] for row in site_associations})
                ),
                "probe_host_unit_code": best_probe["probe_host_unit"] if best_probe else "",
                "probe_host_unit_name": (
                    prep.probe_host_by_site.get(site_id, {}).get("unit_name") or ""
                ),
                "probe_host_period": (
                    prep.probe_host_by_site.get(site_id, {}).get("period") or ""
                ),
                "probe_host_lithology": (
                    prep.probe_host_by_site.get(site_id, {}).get("lithology") or ""
                ),
                "probe_confidence": probe_confidence,
                "association_ids": ";".join(
                    sorted(row["association_id"] for row in site_associations)
                ),
                "commodity_coherence": coherence,
                "convergence_score": round(convergence, 2),
                "convergence_components": components,
                "basis": basis,
                "confidence": round(convergence, 2),
                "is_inferred": True,
            }
        )
    if rows:
        pl.DataFrame(rows).write_parquet(NORMALIZED_DIR / "site_structure.parquet")
    else:
        _empty_frame("site_structure").write_parquet(
            NORMALIZED_DIR / "site_structure.parquet"
        )
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if prep.sensitivity:
        pl.DataFrame(prep.sensitivity).write_csv(
            REPORTS_DIR / "structure_sensitivity.csv"
        )
    return {
        "clusters": len(prep.clusters),
        "cluster_sites": len(prep.cluster_of_site),
        "associations": len(prep.associations),
        "structure_sites": len(rows),
        "trend_sites": len(prep.trend_by_site),
    }
