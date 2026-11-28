# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import polars as pl

from geocymru.precious.config import load_precious_config, validate_config
from geocymru.precious.estimates import _size_class
from geocymru.settings import NORMALIZED_DIR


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


def test_size_classes():
    assert _size_class(0) == "small"
    assert _size_class(2) == "medium"
    assert _size_class(5) == "large"
