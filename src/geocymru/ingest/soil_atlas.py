# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Download the open BGS Advanced Soil Geochemical Atlas grids.

The archive is a 20 MB zip of 52 one-kilometre ESRI ASCII grids (EPSG:27700)
plus an acknowledgement/licence file. The product page and the archive licence
both state the Open Government Licence; the data are a joint BGS/Rothamsted
Research product. This is a pilot source, not yet a production precious
criterion.
"""

from __future__ import annotations

from pathlib import Path

from geocymru.ingest.cache import fetch
from geocymru.settings import RAW_DIR

URL = (
    "https://www.bgs.ac.uk/download/"
    "data-for-each-of-the-elements-in-the-advanced-geochemical-atlas-of-england-and-wales/"
    "?wpdmdl=48544"
)


def fetch_archive(*, force: bool = False) -> Path:
    """Download the 52-grid archive to data/raw/bgs/."""
    dest = RAW_DIR / "bgs" / "soil_atlas_nsi_grids.zip"
    return fetch(
        URL,
        dest,
        ttl_hours=8760,
        force=force,
        min_interval=1.0,
    )
