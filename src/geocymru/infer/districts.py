# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Assign sites to approximate mining districts and build district geometry."""

from __future__ import annotations

import polars as pl
import yaml
from pyproj import Geod, Transformer
from shapely.geometry import Point, Polygon, mapping
from shapely.ops import transform as shapely_transform

from geocymru.geo import to_bng
from geocymru.settings import NORMALIZED_DIR, REFERENCE_DIR

GEOD = Geod(ellps="WGS84")
_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)


def _circle(centre: list[float], radius_km: float) -> Polygon:
    lon, lat = centre
    points = []
    for bearing in range(0, 360, 6):
        plon, plat, _ = GEOD.fwd(lon, lat, bearing, radius_km * 1000)
        points.append((plon, plat))
    return Polygon(points)


def load_districts() -> list[dict]:
    with (REFERENCE_DIR / "districts.yaml").open(encoding="utf-8") as handle:
        specs = yaml.safe_load(handle)["districts"]
    for spec in specs:
        if spec.get("polygon"):
            geometry = Polygon(spec["polygon"])
        else:
            geometry = _circle(spec["centre"], float(spec["radius_km"]))
        spec["geometry"] = geometry
        spec["geometry_bng"] = shapely_transform(_TO_BNG.transform, geometry)
        area_m2, _ = GEOD.geometry_area_perimeter(geometry)
        spec["area_km2"] = round(abs(area_m2) / 1_000_000, 1)
    return specs


def _alias_match(region: str, districts: list[dict]) -> dict | None:
    text = (region or "").casefold()
    if not text.strip():
        return None
    matches = [
        spec
        for spec in districts
        if any(alias.casefold() in text for alias in spec.get("region_aliases", []))
    ]
    return max(matches, key=lambda spec: spec["priority"]) if matches else None


def build_districts(sites: pl.DataFrame | None = None) -> pl.DataFrame:
    if sites is None:
        sites = pl.read_parquet(NORMALIZED_DIR / "sites.parquet")
    districts = load_districts()

    rows = []
    for site in sites.to_dicts():
        lon, lat = site.get("lon"), site.get("lat")
        if lon is None or lat is None:
            rows.append(
                {"site_id": site["site_id"], "district_id": "unassigned",
                 "method": "none", "distance_m": None, "confidence": 0.0}
            )
            continue
        point = Point(float(lon), float(lat))
        east, north = site.get("easting"), site.get("northing")
        if east is None or north is None:
            east, north = to_bng(lon, lat)
        point_bng = Point(float(east), float(north))

        containing = [spec for spec in districts if spec["geometry"].contains(point)]
        if containing:
            chosen = max(containing, key=lambda spec: spec["priority"])
            rows.append(
                {"site_id": site["site_id"], "district_id": chosen["id"],
                 "method": "polygon", "distance_m": 0.0, "confidence": 0.9}
            )
            continue

        nearest = min(districts, key=lambda spec: spec["geometry_bng"].distance(point_bng))
        distance = nearest["geometry_bng"].distance(point_bng)
        if distance <= 2000:
            rows.append(
                {"site_id": site["site_id"], "district_id": nearest["id"],
                 "method": "nearest_boundary", "distance_m": round(distance, 1),
                 "confidence": 0.6}
            )
            continue

        alias = _alias_match(site.get("region") or "", districts)
        if alias is not None:
            rows.append(
                {"site_id": site["site_id"], "district_id": alias["id"],
                 "method": "region_alias", "distance_m": None, "confidence": 0.45}
            )
            continue

        rows.append(
            {"site_id": site["site_id"], "district_id": "unassigned",
             "method": "none", "distance_m": None, "confidence": 0.0}
        )

    frame = pl.DataFrame(rows, schema={
        "site_id": pl.String, "district_id": pl.String, "method": pl.String,
        "distance_m": pl.Float64, "confidence": pl.Float64,
    })
    frame.write_parquet(NORMALIZED_DIR / "site_districts.parquet")

    district_rows = [
        {
            "district_id": spec["id"],
            "name": spec["name"],
            "kind": spec["kind"],
            "geom_wkt": spec["geometry"].wkt,
            "area_km2": spec["area_km2"],
            "system_id": spec["system_id"],
            "priority": spec["priority"],
            "citation": spec["citation"],
            "basis": "curated_approximate",
        }
        for spec in districts
    ]
    pl.DataFrame(district_rows).write_parquet(NORMALIZED_DIR / "districts.parquet")
    features = [
        {
            "type": "Feature",
            "geometry": mapping(spec["geometry"]),
            "properties": {
                "district_id": spec["id"],
                "name": spec["name"],
                "kind": spec["kind"],
                "area_km2": spec["area_km2"],
                "system_id": spec["system_id"],
                "citation": spec["citation"],
            },
        }
        for spec in districts
    ]
    import orjson

    (NORMALIZED_DIR / "districts.geojson").write_bytes(
        orjson.dumps({"type": "FeatureCollection", "features": features})
    )
    return frame
