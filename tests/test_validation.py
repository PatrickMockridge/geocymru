# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import json

import polars as pl
import yaml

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


def _dataset(**overrides):
    entry = {
        "id": "BGS-TEST",
        "name": "Test dataset",
        "publisher": "British Geological Survey",
        "lane": "citation",
        "licence_verdict": "restricted_unclear",
        "ingest_allowed": False,
        "publication_allowed": False,
        "display_allowed": True,
        "derive_allowed": False,
        "cache_allowed": False,
        "attribution": "Contains British Geological Survey materials",
        "disposition": "display_only",
        "verified_at": "2026-11-29",
        "evidence": [
            {
                "source": "service",
                "url": "https://example.test/service",
                "accessed": "2026-11-29",
                "quote": "service quote",
            },
            {
                "source": "catalogue",
                "url": "https://example.test/catalogue",
                "accessed": "2026-11-29",
                "quote": "catalogue quote",
            },
        ],
    }
    entry.update(overrides)
    return entry


def _write_registry(tmp_path, entry):
    (tmp_path / "datasets.yaml").write_text(
        yaml.safe_dump({"datasets": [entry]}), encoding="utf-8"
    )
    (tmp_path / "sources.yaml").write_text(
        yaml.safe_dump({"sources": {}}), encoding="utf-8"
    )


def test_dataset_registry_accepts_current_config():
    assert checks.check_dataset_registry() == []


def test_dataset_registry_rejects_no_publication_ingest(monkeypatch, tmp_path):
    entry = _dataset(
        lane="no_publication",
        licence_verdict="commercial",
        ingest_allowed=True,
        display_allowed=False,
        disposition="licence_required",
    )
    _write_registry(tmp_path, entry)
    monkeypatch.setattr(checks, "CONFIG_DIR", tmp_path)

    errors = checks.check_dataset_registry()

    assert any("no_publication cannot be ingested" in error for error in errors)


def test_dataset_registry_requires_two_evidence_items(monkeypatch, tmp_path):
    entry = _dataset(evidence=[_dataset()["evidence"][0]])
    _write_registry(tmp_path, entry)
    monkeypatch.setattr(checks, "CONFIG_DIR", tmp_path)

    errors = checks.check_dataset_registry()

    assert any("at least two evidence items" in error for error in errors)


def test_dataset_registry_rejects_open_verdict_on_citation(monkeypatch, tmp_path):
    entry = _dataset(licence_verdict="open")
    _write_registry(tmp_path, entry)
    monkeypatch.setattr(checks, "CONFIG_DIR", tmp_path)

    errors = checks.check_dataset_registry()

    assert any("open verdict needs an open lane" in error for error in errors)


def test_dataset_registry_accepts_open_verdict_on_sharealike(monkeypatch, tmp_path):
    entry = _dataset(
        lane="open_sharealike",
        licence_verdict="open",
        ingest_allowed=True,
        publication_allowed=True,
        derive_allowed=True,
        cache_allowed=True,
    )
    _write_registry(tmp_path, entry)
    monkeypatch.setattr(checks, "CONFIG_DIR", tmp_path)

    assert checks.check_dataset_registry() == []


def test_sharealike_path_rejects_tile_outside_osm(monkeypatch, tmp_path):
    (tmp_path / "layers.yaml").write_text(
        yaml.safe_dump(
            {
                "layers": [
                    {
                        "id": "rail",
                        "kind": "line",
                        "pmtiles": "tiles/rail.pmtiles",
                        "licence": "ODbL-1.0",
                        "attribution": "© OpenStreetMap contributors",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(checks, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(checks, "WEB_DATA_DIR", tmp_path)

    errors = checks.check_sharealike_paths()

    assert any("must publish under osm/" in error for error in errors)


def test_attribution_totality_accepts_current_config():
    assert checks.check_attribution_totality() == []


def test_attribution_totality_rejects_missing_attribution(monkeypatch, tmp_path):
    (tmp_path / "layers.yaml").write_text(
        yaml.safe_dump(
            {"layers": [{"id": "test", "kind": "line", "licence": "OGL-3.0"}]}
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(checks, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(checks, "WEB_DATA_DIR", tmp_path / "missing")

    errors = checks.check_attribution_totality()

    assert any("missing attribution" in error for error in errors)


def test_precious_criteria_rejects_radon(monkeypatch, tmp_path):
    (tmp_path / "precious").mkdir()
    (tmp_path / "precious" / "deposit_models.yaml").write_text(
        yaml.safe_dump(
            {
                "models": [
                    {
                        "id": "orogenic_gold",
                        "criteria": {"host_match": 1.0, "radon_proximity": 0.2},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(checks, "CONFIG_DIR", tmp_path)

    errors = checks.check_precious_criteria()

    assert any("radon criterion" in error for error in errors)
