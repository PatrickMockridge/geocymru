# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import json

import polars as pl

from geocymru.precious.config import load_precious_config, validate_config
from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR, WEB_DATA_DIR


def test_precious_config_is_valid():
    config = load_precious_config()
    assert len(config.provinces) == 13
    assert len(config.models) >= 8
    assert len(config.production) >= 20
    assert validate_config(config) == []
    assert {province.accounting_unit for province in config.provinces} >= {
        "au-harlech-dome",
        "ag-central-wales",
        "ag-halkyn-minera",
    }


def test_published_assumptions_only_contain_reachable_keys():
    config = load_precious_config()
    assert set(config.assumptions.model.model_dump()) == {"draws", "seed"}
    path = WEB_DATA_DIR / "precious" / "assumptions.json"
    if path.exists():
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert set(payload.get("assumptions", {}).get("model", {})) == {"draws", "seed"}
    assert not (CONFIG_DIR / "precious" / "criteria.yaml").exists()


def test_precious_config_rejects_unknown_model():
    config = load_precious_config()
    broken = config.model_copy(deep=True)
    broken.provinces[0].deposit_models = ["not_a_model"]
    errors = validate_config(broken)
    assert any("unknown deposit model" in error for error in errors)


def test_estimate_outputs_if_built():
    path = NORMALIZED_DIR / "precious_estimates.parquet"
    if not path.exists():
        return
    frame = pl.read_parquet(path)
    assert frame.height > 0
    assert not frame.filter(
        ~((pl.col("p10_oz") <= pl.col("p50_oz")) & (pl.col("p50_oz") <= pl.col("p90_oz")))
    ).height
    assert not frame.filter(pl.col("p50_oz") < pl.col("recorded_oz")).height
    units = frame.filter((pl.col("scope") == "unit") & (pl.col("tier") != "scenario"))
    assert units["unit_id"].n_unique() == units.height
    assert frame.filter(pl.col("scope") == "parent_record").height >= 1


def test_published_unit_details_do_not_include_sibling_units():
    directory = WEB_DATA_DIR / "precious" / "units"
    if not directory.exists():
        return
    for path in directory.glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        unit_id = payload["unit"]["unit_id"]
        for estimate in payload["estimates"]:
            if estimate["scope"] in {"unit", "scenario"}:
                assert estimate["unit_id"] == unit_id, (path.name, estimate["estimate_id"])
            else:
                assert estimate["scope"] in {"parent_record", "unallocated"}, (
                    path.name,
                    estimate["estimate_id"],
                )


def test_published_unit_has_model_evidence():
    path = WEB_DATA_DIR / "precious" / "units" / "rheidol-valley.json"
    if not path.exists():
        return
    payload = json.loads(path.read_text(encoding="utf-8"))
    evidence = payload.get("model_evidence") or []
    assert evidence
    assert all(row["cells"] > 0 for row in evidence)
    assert {row["model"] for row in evidence} >= {
        "orogenic_gold",
        "polymetallic_vein_ag_au",
    }
