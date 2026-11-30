# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Fetch OpenHistoricalMap railway lines for the separate CC0 overlay.

OpenHistoricalMap is a dated historical map, not a mirror of OpenStreetMap.
The query is bbox-wide and therefore includes parts of England; the normaliser
clips to Wales and keeps only CC0/public-domain elements.
"""

from __future__ import annotations

from pathlib import Path

from geocymru.ingest.cache import fetch
from geocymru.settings import RAW_DIR, WALES_BBOX

OHM_URL = "https://overpass-api.openhistoricalmap.org/api/interpreter"

# Overpass uses south,west,north,east. WALES_BBOX is west,south,east,north.
BBOX = f"{WALES_BBOX[1]},{WALES_BBOX[0]},{WALES_BBOX[3]},{WALES_BBOX[2]}"

OHM_QUERY = (
    "[out:json][timeout:240][maxsize:1073741824];"
    f'way["railway"]({BBOX});'
    "out tags geom;"
)

OHM_DEST = RAW_DIR / "ohm" / "railways.json"


def fetch_ohm_railways(*, force: bool = False) -> Path:
    """Fetch OpenHistoricalMap railway ways."""
    return fetch(
        OHM_URL,
        OHM_DEST,
        method="POST",
        data={"data": OHM_QUERY},
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        expected_marker='"elements"',
        min_interval=10.0,
        ttl_hours=168,
        timeout=300.0,
        force=force,
    )
