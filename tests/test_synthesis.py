# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests for the gold/silver synthesis ranking."""

from __future__ import annotations

import numpy as np

from geocymru.precious.config import load_precious_config
from geocymru.precious.synthesis import (
    SYNTHESIS_THRESHOLD,
    aggregate_cells,
    load_analogues,
    target_models,
    validate_analogues,
)


def _arrays(scores: list[float], geology: list[list[float]]) -> dict:
    values = np.array(geology, dtype=float).reshape(len(scores), -1)
    return {
        "scores": np.array(scores, dtype=float),
        "geology": values,
        "evidence": np.zeros(len(scores)),
        "support": np.zeros(len(scores)),
        "max_confidence": np.full(len(scores), 0.7),
    }


def test_aggregate_cells_selects_supported_target() -> None:
    arrays = _arrays([0.5, 0.6], [[0.5], [0.7]])
    result = aggregate_cells(
        np.array([True, True]),
        arrays["scores"],
        arrays["geology"],
        arrays["evidence"],
        arrays["support"],
        arrays["max_confidence"],
        ["orogenic_gold"],
    )
    assert result is not None
    assert result["dominant_model"] == "orogenic_gold"
    assert result["n_models"] == 1
    assert result["score"] == 0.55


def test_aggregate_cells_rejects_weak_score() -> None:
    arrays = _arrays([0.2, 0.3], [[0.5], [0.7]])
    assert (
        aggregate_cells(
            np.array([True, True]),
            arrays["scores"],
            arrays["geology"],
            arrays["evidence"],
            arrays["support"],
            arrays["max_confidence"],
            ["orogenic_gold"],
        )
        is None
    )


def test_aggregate_cells_rejects_without_supporting_model() -> None:
    arrays = _arrays([0.6], [[SYNTHESIS_THRESHOLD - 0.1]])
    assert (
        aggregate_cells(
            np.array([True]),
            arrays["scores"],
            arrays["geology"],
            arrays["evidence"],
            arrays["support"],
            arrays["max_confidence"],
            ["orogenic_gold"],
        )
        is None
    )


def test_aggregate_cells_rejects_empty_mask() -> None:
    arrays = _arrays([0.6], [[0.7]])
    assert (
        aggregate_cells(
            np.array([False]),
            arrays["scores"],
            arrays["geology"],
            arrays["evidence"],
            arrays["support"],
            arrays["max_confidence"],
            ["orogenic_gold"],
        )
        is None
    )


def test_target_models_keep_metals_separate() -> None:
    config = load_precious_config()
    gold = target_models(config, "gold")
    silver = target_models(config, "silver")
    assert "orogenic_gold" in gold
    assert "orogenic_gold" not in silver
    assert "mvt_pb_zn_ag" in silver
    assert "mvt_pb_zn_ag" not in gold
    assert "placer_gold" not in gold
    assert "placer_gold" not in silver


def test_analogues_are_valid() -> None:
    config = load_precious_config()
    analogues = load_analogues()
    assert analogues
    assert validate_analogues(config, analogues) == []
    witwatersrand = [entry for entry in analogues if entry["id"] == "analogue:witwatersrand"]
    assert witwatersrand[0]["transfer_status"] == "not_transferable"
