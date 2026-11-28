# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Bound worker threads and GDAL block-cache use.

The default is deliberately conservative: four threads and a 512 MB total GDAL
cache budget. The target workstation has little swap, so a memory spike must
not reach the OOM killer. Override the count with ``--workers`` or the
``GEOCYMRU_WORKERS`` environment variable; explicit values still pass through
:func:`gdal_cachemax_mb` so the total cache stays bounded.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

DEFAULT_WORKERS = 4
MAX_WORKERS = 32
ENV_WORKERS = "GEOCYMRU_WORKERS"

TOTAL_GDAL_CACHE_MB = 512
MIN_GDAL_CACHE_MB = 16
MAX_GDAL_CACHE_MB = 256


def _positive_workers(value: int, source: str) -> int:
    if value < 1:
        raise ValueError(f"{source} must be a positive integer, got {value}")
    return min(value, MAX_WORKERS)


def resolve_workers(
    requested: int | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> int:
    """Resolve the worker count: explicit argument, then env, then the default."""
    env = os.environ if environ is None else environ
    if requested is not None:
        return _positive_workers(requested, "--workers")
    raw = env.get(ENV_WORKERS, "").strip()
    if raw:
        try:
            value = int(raw)
        except ValueError as error:
            raise ValueError(
                f"{ENV_WORKERS} must be an integer, got {raw!r}"
            ) from error
        return _positive_workers(value, ENV_WORKERS)
    return DEFAULT_WORKERS


def gdal_cachemax_mb(workers: int) -> int:
    """Per-worker GDAL cache size so the total across workers stays bounded."""
    if workers < 1:
        raise ValueError(f"workers must be positive, got {workers}")
    return max(MIN_GDAL_CACHE_MB, min(MAX_GDAL_CACHE_MB, TOTAL_GDAL_CACHE_MB // workers))
