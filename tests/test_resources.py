# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests for the worker and GDAL cache budget."""

from __future__ import annotations

import pytest

from geocymru.resources import (
    DEFAULT_WORKERS,
    MAX_WORKERS,
    TOTAL_GDAL_CACHE_MB,
    gdal_cachemax_mb,
    resolve_workers,
)


def test_default_is_conservative() -> None:
    assert DEFAULT_WORKERS == 4
    assert resolve_workers(environ={}) == 4


def test_env_override() -> None:
    assert resolve_workers(environ={"GEOCYMRU_WORKERS": "6"}) == 6


def test_explicit_beats_env() -> None:
    assert resolve_workers(2, environ={"GEOCYMRU_WORKERS": "6"}) == 2


def test_blank_env_uses_default() -> None:
    assert resolve_workers(environ={"GEOCYMRU_WORKERS": "  "}) == DEFAULT_WORKERS


@pytest.mark.parametrize("bad", ["0", "-2", "many"])
def test_invalid_env_raises(bad: str) -> None:
    with pytest.raises(ValueError):
        resolve_workers(environ={"GEOCYMRU_WORKERS": bad})


def test_non_positive_explicit_raises() -> None:
    with pytest.raises(ValueError):
        resolve_workers(0)


def test_workers_are_capped() -> None:
    assert resolve_workers(100, environ={}) == MAX_WORKERS


def test_gdal_cache_total_is_bounded() -> None:
    for workers in (1, 2, 4, 8, 16, MAX_WORKERS):
        assert gdal_cachemax_mb(workers) * workers <= TOTAL_GDAL_CACHE_MB
    assert gdal_cachemax_mb(DEFAULT_WORKERS) == 128


def test_gdal_cache_rejects_zero() -> None:
    with pytest.raises(ValueError):
        gdal_cachemax_mb(0)
