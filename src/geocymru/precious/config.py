# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Load and validate ``config/precious/*.yaml``."""

from __future__ import annotations

from pathlib import Path

import yaml

from geocymru.history.models import Citation
from geocymru.precious.models import PreciousConfig
from geocymru.settings import CONFIG_DIR


class PreciousConfigError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_citations(path: Path | None = None) -> list[Citation]:
    source = path or (CONFIG_DIR / "history" / "citations.yaml")
    rows = []
    for raw in _read(source).get("citations", []):
        row = dict(raw)
        # The shared bibliography is migrating to tier/scope metadata. Keep the
        # precious stage buildable while that curation is in progress.
        row.setdefault("tier", 3)
        row.setdefault("scope", "regional")
        rows.append(Citation.model_validate(row))
    return rows


def load_precious_config(config_dir: Path | None = None) -> PreciousConfig:
    root = config_dir or (CONFIG_DIR / "precious")
    return PreciousConfig.model_validate(
        {
            "citations": load_citations(),
            "models": _read(root / "deposit_models.yaml").get("models", []),
            "provinces": _read(root / "provinces.yaml").get("provinces", []),
            "lenses": _read(root / "specialist_lenses.yaml").get("lenses", []),
            "production": _read(root / "production.yaml").get("entries", []),
            "indicators": _read(root / "surface_indicators.yaml").get("indicators", []),
            "units": _read(root / "reporting_units.yaml").get("units", []),
            "regions": _read(root / "reporting_units.yaml").get("regions", []),
            "assumptions": _read(root / "assumptions.yaml"),
        }
    )


def validate_config(
    config: PreciousConfig,
    *,
    known_sites: set[str] | None = None,
    known_districts: set[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    citations = {citation.id for citation in config.citations}
    models = {model.id for model in config.models}
    provinces = {province.id for province in config.provinces}
    accounting_units = {province.accounting_unit for province in config.provinces}

    def check_citations(ids: list[str], label: str, minimum: int = 1) -> None:
        if len(ids) < minimum:
            errors.append(f"{label}: needs at least {minimum} citation(s)")
        for citation_id in ids:
            if citation_id not in citations:
                errors.append(f"{label}: unknown citation {citation_id!r}")

    def check_targets(targets: list[str], label: str) -> None:
        if not targets:
            errors.append(f"{label}: needs at least one target commodity")
        for target in targets:
            if target not in {"AU", "AG"}:
                errors.append(f"{label}: target {target!r} must be AU or AG")

    model_ids = [model.id for model in config.models]
    if len(model_ids) != len(set(model_ids)):
        errors.append("duplicate deposit model ids")
    for model in config.models:
        check_targets(model.targets, model.id)
        if model.primary_target not in model.targets:
            errors.append(f"{model.id}: primary_target must be one of targets")
        check_citations(model.citation_ids, model.id)
        if not model.criteria:
            errors.append(f"{model.id}: no criteria weights")
        if any(weight < 0 for weight in model.criteria.values()):
            errors.append(f"{model.id}: negative criterion weight")
        if sum(model.criteria.values()) <= 0:
            errors.append(f"{model.id}: criteria weights sum to zero")

    province_ids = [province.id for province in config.provinces]
    if len(province_ids) != len(set(province_ids)):
        errors.append("duplicate province ids")
    for province in config.provinces:
        if not province.id.startswith("prov:"):
            errors.append(f"{province.id}: province id must start with 'prov:'")
        if not province.district_ids:
            errors.append(f"{province.id}: no district ids")
        for district_id in province.district_ids:
            if known_districts is not None and district_id not in known_districts:
                errors.append(f"{province.id}: unknown district {district_id!r}")
        for model_id in province.deposit_models:
            if model_id not in models:
                errors.append(f"{province.id}: unknown deposit model {model_id!r}")
        check_targets(province.targets, province.id)
        check_citations(province.citation_ids, province.id)
        if province.accounting_unit not in accounting_units:
            errors.append(f"{province.id}: unknown accounting unit")

    lens_ids = [lens.id for lens in config.lenses]
    if len(lens_ids) != len(set(lens_ids)):
        errors.append("duplicate lens ids")
    for lens in config.lenses:
        if lens.model is not None and lens.model not in models:
            errors.append(f"{lens.id}: unknown model {lens.model!r}")
        if lens.model is not None and not lens.criteria_weights:
            errors.append(f"{lens.id}: lens has no criteria weights")
        check_citations(lens.citation_ids, lens.id)

    entry_ids = [entry.id for entry in config.production]
    if len(entry_ids) != len(set(entry_ids)):
        errors.append("duplicate production entry ids")
    for entry in config.production:
        if entry.province_id not in provinces:
            errors.append(f"{entry.id}: unknown province {entry.province_id!r}")
        if entry.accounting_unit not in accounting_units:
            errors.append(f"{entry.id}: unknown accounting unit")
        if (
            entry.site_id is not None
            and known_sites is not None
            and entry.site_id not in known_sites
        ):
            errors.append(f"{entry.id}: unknown site {entry.site_id!r}")
        if entry.commodity not in {"AU", "AG"}:
            errors.append(f"{entry.id}: commodity must be AU or AG")
        if entry.estimate_kind in {"recorded_total", "recorded_sample"} and entry.ounces is None:
            errors.append(f"{entry.id}: recorded entry needs ounces")
        if entry.estimate_kind == "grade_based":
            required = (
                entry.tonnes_low,
                entry.tonnes_high,
                entry.grade_low_g_t,
                entry.grade_mid_g_t,
                entry.grade_high_g_t,
            )
            if any(value is None for value in required):
                errors.append(f"{entry.id}: grade_based entry needs tonnes and grades")
            if (
                entry.tonnes_low is not None
                and entry.tonnes_high is not None
                and entry.tonnes_low > entry.tonnes_high
            ):
                errors.append(f"{entry.id}: tonnes_low exceeds tonnes_high")
            if (
                entry.grade_low_g_t is not None
                and entry.grade_high_g_t is not None
                and entry.grade_low_g_t > entry.grade_high_g_t
            ):
                errors.append(f"{entry.id}: grade_low exceeds grade_high")
        if entry.estimate_kind == "scenario" and entry.ounces is None:
            errors.append(f"{entry.id}: scenario entry needs ounces")
        check_citations(entry.citation_ids, entry.id)

    indicator_ids = [indicator.id for indicator in config.indicators]
    if len(indicator_ids) != len(set(indicator_ids)):
        errors.append("duplicate surface indicator ids")
    for indicator in config.indicators:
        if indicator.province_id not in provinces:
            errors.append(f"{indicator.id}: unknown province {indicator.province_id!r}")
        if not (-8.0 <= indicator.lon <= -2.0 and 51.0 <= indicator.lat <= 54.0):
            errors.append(f"{indicator.id}: coordinates outside Wales")
        if not (0.0 <= indicator.confidence <= 1.0):
            errors.append(f"{indicator.id}: confidence outside 0..1")
        check_citations(indicator.citation_ids, indicator.id)

    unit_ids = [unit.id for unit in config.units]
    if len(unit_ids) != len(set(unit_ids)):
        errors.append("duplicate reporting unit ids")
    region_ids = {region.id for region in config.regions}
    for unit in config.units:
        if not unit.id.startswith("unit:"):
            errors.append(f"{unit.id}: reporting unit id must start with 'unit:'")
        if unit.parent_region not in region_ids:
            errors.append(f"{unit.id}: unknown parent region {unit.parent_region!r}")
        if unit.deposit_model not in models:
            errors.append(f"{unit.id}: unknown deposit model {unit.deposit_model!r}")
        check_citations(unit.citation_ids, unit.id)
        boundary = unit.boundary
        if boundary.type == "wfd_op_catch" and not boundary.name:
            errors.append(f"{unit.id}: wfd_op_catch needs a name")
        if boundary.type == "wfd_wb_name" and not (boundary.op_catch and boundary.name_contains):
            errors.append(f"{unit.id}: wfd_wb_name needs op_catch and name_contains")
        if boundary.type == "site_envelope" and not boundary.bbox:
            errors.append(f"{unit.id}: site_envelope needs bbox")
        if boundary.type == "polygon" and not boundary.polygon:
            errors.append(f"{unit.id}: polygon boundary needs coordinates")
    if not config.citations:
        errors.append("no citations loaded")
    return errors


def require_valid(
    config: PreciousConfig,
    *,
    known_sites: set[str] | None = None,
    known_districts: set[str] | None = None,
) -> None:
    errors = validate_config(config, known_sites=known_sites, known_districts=known_districts)
    if errors:
        raise PreciousConfigError(errors)
