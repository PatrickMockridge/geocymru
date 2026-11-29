# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Reference vocabulary loaders for the inference layer."""

from __future__ import annotations

import yaml

from geocymru.infer.structure_models import StructureConfig
from geocymru.settings import REFERENCE_DIR


def load_mineral_systems() -> dict[str, dict]:
    with (REFERENCE_DIR / "mineral_systems.yaml").open(encoding="utf-8") as handle:
        systems = yaml.safe_load(handle)["systems"]
    return {
        system_id: {**system, "id": system_id} for system_id, system in systems.items()
    }


def load_district_specs() -> dict[str, dict]:
    with (REFERENCE_DIR / "districts.yaml").open(encoding="utf-8") as handle:
        specs = yaml.safe_load(handle)["districts"]
    return {spec["id"]: spec for spec in specs}


def load_structure_config() -> StructureConfig:
    with (REFERENCE_DIR / "structure.yaml").open(encoding="utf-8") as handle:
        spec = yaml.safe_load(handle) or {}
    with (REFERENCE_DIR / "associations.yaml").open(encoding="utf-8") as handle:
        rules = yaml.safe_load(handle) or {}
    return StructureConfig.model_validate(
        {**spec, "rules": rules.get("rules", [])}
    )
