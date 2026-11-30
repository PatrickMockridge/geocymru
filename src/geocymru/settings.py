# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Paths and constants for geocymru."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
REFERENCE_DIR = ROOT / "reference"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
NORMALIZED_DIR = DATA_DIR / "normalized"
WAREHOUSE_DIR = DATA_DIR / "warehouse"
TILES_DIR = DATA_DIR / "tiles"
OSM_DIR = DATA_DIR / "osm"
OHM_DIR = DATA_DIR / "ohm"
REPORTS_DIR = ROOT / "reports"
CACHE_DIR = ROOT / ".cache"
WEB_DATA_DIR = ROOT / "web" / "public" / "data"

USER_AGENT = os.environ.get(
    "GEOCYMRU_USER_AGENT",
    "geocymru/0.1 (+https://github.com/PatrickMockridge/geocymru; open geodata research)",
)

# Wales bounding box in WGS84, with a 5 km guard applied in validation.
WALES_BBOX = (-5.5, 51.3, -2.6, 53.5)


def env_secret(name: str) -> str | None:
    """Read a secret from the environment; never from config files."""
    value = os.environ.get(name, "").strip()
    return value or None


def ensure_dirs() -> None:
    for path in (
        RAW_DIR,
        NORMALIZED_DIR,
        WAREHOUSE_DIR,
        TILES_DIR,
        OSM_DIR,
        OHM_DIR,
        REPORTS_DIR,
        CACHE_DIR,
        WEB_DATA_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
