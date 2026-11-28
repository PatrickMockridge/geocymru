# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Acquire the Welsh Government 1 m LiDAR DTM."""

from __future__ import annotations

from pathlib import Path

from geocymru.ingest.cache import fetch_stream
from geocymru.settings import RAW_DIR

URL = "https://dmwproductionblob.blob.core.windows.net/cogs/lidar/wales_dtm_16bit_cog.tif"
EXPECTED_BYTES = 3_601_904_014
DEST = RAW_DIR / "lidar" / "wales_dtm_16bit_cog.tif"


def download_dtm(*, force: bool = False) -> Path:
    return fetch_stream(URL, DEST, expected_size=EXPECTED_BYTES, force=force)
