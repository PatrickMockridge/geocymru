# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Landform and surface-expression classification."""

from __future__ import annotations

import yaml

from geocymru.settings import REFERENCE_DIR


def load_thresholds() -> dict:
    with (REFERENCE_DIR / "landforms.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


THRESHOLDS = {
    "ridge_tpi": 5.0,
    "spur_tpi": 2.0,
    "slope_flat_deg": 3.0,
    "lower_slope_tpi": -2.0,
    "valley_tpi": -5.0,
    "pit_roughness": 6.0,
}


def landform(
    tpi_100: float | None,
    slope: float | None,
    site_type: str,
    roughness: float | None,
) -> str:
    if tpi_100 is None:
        return "unknown"
    slope = slope or 0.0
    if (
        site_type in {"quarry", "opencast"}
        and tpi_100 < THRESHOLDS["lower_slope_tpi"]
        and (roughness or 0) >= THRESHOLDS["pit_roughness"]
    ):
        return "pit"
    if tpi_100 > THRESHOLDS["ridge_tpi"]:
        return "ridge"
    if tpi_100 > THRESHOLDS["spur_tpi"]:
        return "spur"
    if tpi_100 >= THRESHOLDS["lower_slope_tpi"]:
        return "plateau" if slope < THRESHOLDS["slope_flat_deg"] else "hillslope"
    if tpi_100 >= THRESHOLDS["valley_tpi"]:
        return "lower_slope"
    return "valley_floor"


def surface_expression(
    access_type: str,
    landform_class: str,
    features: set[str],
    site_type: str,
) -> tuple[str, float]:
    if access_type in {"adit_drainage", "adit_or_shaft"} and landform_class in {
        "valley_floor", "lower_slope", "hillslope"
    }:
        return "valley_side_adit", 0.6 if access_type == "adit_or_shaft" else 0.7
    if access_type == "shaft" and landform_class in {"ridge", "spur"}:
        return "ridge_shaft_field", 0.6
    if access_type == "quarry_bench" and landform_class in {"plateau", "hillslope", "pit"}:
        return "quarry_terrace", 0.7
    if access_type == "opencast" and landform_class in {"pit", "plateau", "hillslope"}:
        return "opencast_bench", 0.7
    if "spoil" in features:
        return "spoil_mound", 0.55
    if {"engine_house", "water_wheel", "tramway"} & features:
        return "processing_floor", 0.5
    if len(features) >= 2:
        return "mixed", 0.45
    if site_type == "quarry":
        return "quarry_terrace", 0.5
    if landform_class in {"valley_floor", "lower_slope"}:
        return "valley_workings", 0.35
    if landform_class in {"ridge", "spur"}:
        return "ridge_workings", 0.35
    if landform_class == "hillslope":
        return "hillside_workings", 0.4
    if landform_class == "plateau":
        return "plateau_workings", 0.35
    return "unknown", 0.2
