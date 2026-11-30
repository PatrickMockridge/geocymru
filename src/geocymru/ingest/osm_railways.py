# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Fetch OSM railway lines for the separate ODbL overlay.

The query is bbox-wide and therefore includes parts of England; the normaliser
clips to Wales. Current and historic lines are cached separately so a refresh
of one does not discard the other.
"""

from __future__ import annotations

from pathlib import Path

from geocymru.ingest.cache import fetch
from geocymru.settings import RAW_DIR, WALES_BBOX

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# Overpass uses south,west,north,east. WALES_BBOX is west,south,east,north.
BBOX = (
    f"{WALES_BBOX[1]},{WALES_BBOX[0]},{WALES_BBOX[3]},{WALES_BBOX[2]}"
)

CURRENT_QUERY = (
    "[out:json][timeout:240][maxsize:1073741824];"
    "("
    f'way["railway"~"^(rail|narrow_gauge|light_rail|preserved|rack|funicular)$"]({BBOX});'
    f'way["railway:preserved"="yes"]({BBOX});'
    ");"
    "out tags geom;"
)

HISTORIC_QUERY = (
    "[out:json][timeout:240][maxsize:1073741824];"
    "("
    f'way["railway"~"^(disused|abandoned|razed)$"]({BBOX});'
    f'way["historic:railway"~"^(rail|narrow_gauge|light_rail)$"]({BBOX});'
    ");"
    "out tags geom;"
)

CURRENT_DEST = RAW_DIR / "osm" / "railways_current.json"
HISTORIC_DEST = RAW_DIR / "osm" / "railways_historic.json"


def _fetch(query: str, dest: Path, *, force: bool) -> Path:
    return fetch(
        OVERPASS_URL,
        dest,
        method="POST",
        data={"data": query},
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


def fetch_railways_current(*, force: bool = False) -> Path:
    """Fetch current, heritage and preserved railway ways."""
    return _fetch(CURRENT_QUERY, CURRENT_DEST, force=force)


def fetch_railways_historic(*, force: bool = False) -> Path:
    """Fetch disused, abandoned and razed railway ways."""
    return _fetch(HISTORIC_QUERY, HISTORIC_DEST, force=force)


def fetch_railways(*, force: bool = False) -> list[Path]:
    """Fetch both railway payloads."""
    return [
        fetch_railways_current(force=force),
        fetch_railways_historic(force=force),
    ]
