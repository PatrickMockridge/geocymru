# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Quarry-host exposure evidence, an outcrop proxy rather than mineralisation."""

from __future__ import annotations

from typing import Any

import polars as pl
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import Point
from shapely.strtree import STRtree

from geocymru.settings import NORMALIZED_DIR

_TO_WGS = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)

EXPOSURE_WEIGHTS = {
    "felsic_volcanic": 1.0,
    "mafic_volcanic": 0.6,
    "felsic_intrusive": 0.5,
    "mafic_intrusive": 0.35,
    "carbonate": 0.4,
    "other_sedimentary": 0.15,
    "metamorphic": 0.1,
    "unknown": 0.05,
}


def host_class(row: dict[str, Any]) -> str:
    rock_type = str(row.get("TYPE") or "").casefold()
    base_term = str(row.get("BASE_TERM") or "").casefold()
    lithology = str(row.get("LITHOLOGY") or "").casefold()
    if "limestone" in lithology or "dolomite" in lithology or "calc" in lithology:
        return "carbonate"
    if rock_type == "igneous":
        felsic = "felsic" in base_term or "felsic" in lithology or "rhyolite" in lithology
        volcanic = (
            "extrusive" in base_term
            or "tuff" in lithology
            or "lava" in lithology
            or "volcanic" in lithology
        )
        if felsic and volcanic:
            return "felsic_volcanic"
        if volcanic:
            return "mafic_volcanic"
        return "felsic_intrusive" if felsic else "mafic_intrusive"
    if rock_type == "metamorphic":
        return "metamorphic"
    if rock_type == "sedimentary":
        return "other_sedimentary"
    return "unknown"


def build_quarry_exposure() -> int:
    nmrw_path = NORMALIZED_DIR / "src_nmrw.parquet"
    bedrock_path = NORMALIZED_DIR / "geology_bedrock.parquet"
    if not nmrw_path.exists() or not bedrock_path.exists():
        return 0
    nmrw = pl.read_parquet(nmrw_path)
    bedrock = pl.read_parquet(bedrock_path)
    geoms = [wkt.loads(value) for value in bedrock["wkt"].to_list()]
    props = bedrock.drop("wkt").to_dicts()
    tree = STRtree(geoms)

    seen: set[tuple[str, int, int]] = set()
    rows: list[dict[str, Any]] = []
    for record in nmrw.to_dicts():
        types = {
            token.strip().upper()
            for token in str(record.get("site_type") or "").replace(";", " ").split()
        }
        if "QUARRY" not in types:
            continue
        easting = record.get("easting")
        northing = record.get("northing")
        if easting is None or northing is None:
            continue
        easting = float(easting)
        northing = float(northing)
        key = (
            str(record.get("name") or record.get("nprn") or "").casefold().strip(),
            int(easting // 100),
            int(northing // 100),
        )
        if key in seen:
            continue
        seen.add(key)
        lon, lat = _TO_WGS.transform(easting, northing)
        point = Point(lon, lat)
        host_rows = [
            props[int(index)] for index in tree.query(point) if geoms[int(index)].contains(point)
        ]
        host = host_rows[0] if host_rows else {}
        exposure_class = host_class(host) if host else "unknown"
        rows.append(
            {
                "quarry_id": f"quarry:{record.get('nprn') or len(rows)}",
                "nprn": str(record.get("nprn") or ""),
                "name": str(record.get("name") or ""),
                "lon": round(lon, 6),
                "lat": round(lat, 6),
                "host_unit_code": str(host.get("LEX_RCS") or ""),
                "host_period": str(host.get("PERIOD") or ""),
                "host_lithology": str(host.get("LITHOLOGY") or ""),
                "exposure_class": exposure_class,
                "exposure_weight": EXPOSURE_WEIGHTS[exposure_class],
                "basis": "exposure:quarry-host:bgs625k",
                "confidence": 0.6 if host else 0.4,
                "citation_ids": "cite-source-nmrw;cite-source-bgs625k",
            }
        )

    frame = pl.DataFrame(rows)
    frame.write_parquet(NORMALIZED_DIR / "quarry_exposure.parquet")
    return frame.height
