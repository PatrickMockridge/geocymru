# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Structural reference configuration validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from geocymru.infer.models import load_structure_config
from geocymru.infer.structure_models import AssociationRule, validate_structure_config


def test_structure_config_is_valid():
    config = load_structure_config()
    assert len(config.rules) == 6
    assert {
        "quarry_on_mine",
        "quarry_same_host",
        "quarry_adjacent_mine",
        "volcanic_probe_base_metal",
        "volcanic_probe_quartz_base_metal",
        "slate_probe_gold",
    } <= {rule.id for rule in config.rules}
    assert validate_structure_config(
        config, indicator_kinds={"quartz_vein", "gossan", "igneous_host"}
    ) == []


def test_unknown_commodity_is_rejected():
    config = load_structure_config()
    config.rules[0].mine_commodities = ["NOT_A_COMMODITY"]
    errors = validate_structure_config(config)
    assert any("unknown commodity" in error for error in errors)


def test_duplicate_rule_ids_are_rejected():
    config = load_structure_config()
    config.rules.append(config.rules[0])
    errors = validate_structure_config(config)
    assert any("duplicate association rule ids" in error for error in errors)


def test_unknown_host_class_is_rejected():
    config = load_structure_config()
    config.rules[0].probe_host_classes = ["not_a_host"]
    errors = validate_structure_config(config)
    assert any("unknown host class" in error for error in errors)


def test_unknown_indicator_kind_is_rejected():
    config = load_structure_config()
    config.rules[0].requires_indicator = ["not_an_indicator"]
    errors = validate_structure_config(
        config, indicator_kinds={"quartz_vein", "gossan", "igneous_host"}
    )
    assert any("unknown surface indicator" in error for error in errors)


def test_confidence_above_the_cap_is_rejected():
    with pytest.raises(ValidationError):
        AssociationRule(
            id="too_confident",
            label="Too confident",
            mine_commodities=["PB"],
            probe_site_types=["quarry"],
            max_distance_m=100,
            confidence=0.9,
            basis="rule:test",
        )
