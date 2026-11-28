# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""NMRW heritage assets (Coflein) filtered to mining and quarrying records.

10,368 of the 112,894 records match the CQL filter. These are points; they are
joined to sites later and never create or merge sites themselves.
"""

from __future__ import annotations

from urllib.parse import urlencode

import orjson
import polars as pl

from geocymru.geo import to_bng
from geocymru.ingest.cache import fetch
from geocymru.settings import NORMALIZED_DIR, RAW_DIR

WFS = "https://datamap.gov.wales/geoserver/ows"
TYPE_NAME = "geonode:rcahmw_nmrw_terrestrialsites_rcahmw_bng"
PAGE_SIZE = 5000

TERMS = [
    "MINE", "QUARRY", "COAL", "SLATE", "LEVEL", "ADIT", "SHAFT", "SPOIL",
    "HEAP", "INCLINE", "LEAT", "HUSH", "TRAM", "PIT", "IRON", "GOLD",
    "LIMESTONE", "CLAY", "COLLIERY",
]
CQL_FILTER = " OR ".join(f"site_type LIKE '%{term}%'" for term in TERMS)

COLUMNS = [
    "nprn", "name", "site_type", "period", "evidence",
    "easting", "northing", "lat", "lon", "url", "unitary_au",
]


def page_url(start_index: int) -> str:
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": TYPE_NAME,
        "outputFormat": "json",
        "count": PAGE_SIZE,
        "startIndex": start_index,
        "sortBy": "nprn",
        "CQL_FILTER": CQL_FILTER,
    }
    return f"{WFS}?{urlencode(params)}"


def fetch_pages(*, force: bool = False) -> list:
    pages = []
    start = 0
    while True:
        dest = RAW_DIR / "nmrw" / f"page_{start:06d}.geojson"
        fetch(
            page_url(start),
            dest,
            ttl_hours=168,
            force=force,
            expected_marker='"type":"FeatureCollection"',
            min_interval=1.0,
        )
        payload = orjson.loads(dest.read_bytes())
        features = payload.get("features", [])
        pages.append(dest)
        if len(features) < PAGE_SIZE:
            break
        start += PAGE_SIZE
    return pages


def _float(value: object) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def parse_pages(pages: list) -> pl.DataFrame:
    rows = []
    for path in pages:
        payload = orjson.loads(path.read_bytes())
        for feature in payload.get("features", []):
            props = feature.get("properties") or {}
            easting = _float(props.get("osgb36east"))
            northing = _float(props.get("osgb36notr"))
            lat = _float(props.get("lat"))
            lon = _float(props.get("long"))
            if (easting is None or northing is None) and lon is not None and lat is not None:
                easting, northing = to_bng(lon, lat)
            rows.append(
                {
                    "nprn": str(props.get("nprn") or ""),
                    "name": str(props.get("name") or ""),
                    "site_type": str(props.get("site_type") or ""),
                    "period": str(props.get("period") or ""),
                    "evidence": str(props.get("evidence") or ""),
                    "easting": easting,
                    "northing": northing,
                    "lat": lat,
                    "lon": lon,
                    "url": str(props.get("url") or ""),
                    "unitary_au": str(props.get("unitary_au") or ""),
                }
            )
    frame = pl.DataFrame(rows, schema={
        "nprn": pl.String, "name": pl.String, "site_type": pl.String,
        "period": pl.String, "evidence": pl.String,
        "easting": pl.Float64, "northing": pl.Float64,
        "lat": pl.Float64, "lon": pl.Float64,
        "url": pl.String, "unitary_au": pl.String,
    }).unique(subset=["nprn"], keep="first")
    return frame


def normalize_nmrw(*, force: bool = False) -> int:
    pages = fetch_pages(force=force)
    frame = parse_pages(pages)
    NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(NORMALIZED_DIR / "src_nmrw.parquet")
    return frame.height
