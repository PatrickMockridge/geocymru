# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import json

import polars as pl

from geocymru.validate import checks


def test_counts_fail_when_site_features_is_missing(monkeypatch, tmp_path):
    pl.DataFrame({"site_id": ["wls:test"], "is_published": [True]}).write_parquet(
        tmp_path / "sites.parquet"
    )
    monkeypatch.setattr(checks, "NORMALIZED_DIR", tmp_path)

    errors = checks.check_counts()

    assert any("site_features" in error for error in errors)


def test_manifest_fails_when_an_advertised_file_is_missing(monkeypatch, tmp_path):
    (tmp_path / "manifest.json").write_text(
        json.dumps({"files": {"missing.csv": {"bytes": 1}}, "site_count": 1}),
        encoding="utf-8",
    )
    monkeypatch.setattr(checks, "WEB_DATA_DIR", tmp_path)
    monkeypatch.setattr(checks, "NORMALIZED_DIR", tmp_path)

    errors = checks.check_manifest()

    assert any("missing.csv" in error for error in errors)
