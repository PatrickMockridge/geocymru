# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Load and validate authored guide YAML, and expand named map states."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from geocymru.guides.models import (
    COMMODITY_UNIVERSE,
    CONFIG_LAYER_IDS,
    DISTRICT_UNIVERSE,
    SITE_TYPE_UNIVERSE,
    SOURCE_UNIVERSE,
    URL_LAYER_UNIVERSE,
    GuideConfigError,
    GuideSpec,
    StateFocus,
    StateSpec,
)
from geocymru.guides.parse import SLUG, parse_body, parse_inline
from geocymru.settings import CONFIG_DIR

GUIDES_DIR = CONFIG_DIR / "guides"


def default_layers() -> list[str]:
    path = CONFIG_DIR / "layers.yaml"
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise GuideConfigError(f"cannot read config/layers.yaml: {exc}") from exc
    layers = payload.get("layers") if isinstance(payload, dict) else None
    if not isinstance(layers, list):
        raise GuideConfigError("config/layers.yaml has no layers")
    return [
        str(layer["id"])
        for layer in layers
        if isinstance(layer, dict) and layer.get("id") and layer.get("default")
    ]


def load_guide_specs(directory: Path = GUIDES_DIR) -> list[GuideSpec]:
    """Load every ``*.yaml`` guide in a directory, sorted by slug."""
    if not directory.exists():
        return []
    specs: list[GuideSpec] = []
    for path in sorted(directory.glob("*.yaml")):
        try:
            payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise GuideConfigError(f"{path.name}: {exc}") from exc
        if not isinstance(payload, dict):
            raise GuideConfigError(f"{path.name}: guide must be an object")
        try:
            spec = GuideSpec.model_validate(payload)
        except ValidationError as exc:
            raise GuideConfigError(f"{path.name}: {exc}") from exc
        specs.append(spec)
    slugs = [spec.slug for spec in specs]
    if len(slugs) != len(set(slugs)):
        raise GuideConfigError("duplicate guide slug")
    return sorted(specs, key=lambda spec: (spec.order, spec.slug))


def _check_state(spec: GuideSpec, state_id: str, state: StateSpec) -> list[str]:
    errors: list[str] = []
    if not state.label.strip():
        errors.append(f"{spec.slug}/{state_id}: state label is empty")
    if not SLUG.fullmatch(state_id):
        errors.append(f"{spec.slug}/{state_id}: state id is not a slug")
    if not 0 <= state.view.z <= 16:
        errors.append(f"{spec.slug}/{state_id}: view.z outside 0..16")
    if not 51 <= state.view.lat <= 54:
        errors.append(f"{spec.slug}/{state_id}: view.lat outside Wales")
    if not -6 <= state.view.lon <= -2:
        errors.append(f"{spec.slug}/{state_id}: view.lon outside Wales")
    if not 1 <= state.filters.minSources <= 3:
        errors.append(f"{spec.slug}/{state_id}: minSources outside 1..3")
    if not 0 <= state.filters.minConfidence <= 1:
        errors.append(f"{spec.slug}/{state_id}: minConfidence outside 0..1")
    if state.filters.yearMin > state.filters.yearMax:
        errors.append(f"{spec.slug}/{state_id}: yearMin is after yearMax")
    for name, values, universe in (
        ("types", state.filters.types, SITE_TYPE_UNIVERSE),
        ("commodities", state.filters.commodities, COMMODITY_UNIVERSE),
        ("districts", state.filters.districts, DISTRICT_UNIVERSE),
        ("sources", state.filters.sources, SOURCE_UNIVERSE),
    ):
        if values is None:
            continue
        unknown = sorted(set(values) - set(universe))
        if unknown:
            errors.append(f"{spec.slug}/{state_id}: unknown {name}: {', '.join(unknown)}")
    if state.layers is not None:
        unknown = sorted(set(state.layers) - set(CONFIG_LAYER_IDS))
        if unknown:
            errors.append(
                f"{spec.slug}/{state_id}: layers are not visible config layers: "
                f"{', '.join(unknown)}"
            )
    if state.precious not in {"off", "all"} and (
        not state.precious.startswith("unit:")
        or not SLUG.fullmatch(state.precious.removeprefix("unit:"))
    ):
        errors.append(f"{spec.slug}/{state_id}: precious must be off, all or unit:<slug>")
    if state.focus.kind != "none" and not state.focus.id:
        errors.append(f"{spec.slug}/{state_id}: focus needs an id")
    if state.focus.kind in {"theme", "stop"} and not 0 <= state.focus.stop <= 20:
        errors.append(f"{spec.slug}/{state_id}: focus stop outside 0..20")
    return errors


def validate_structure(
    specs: list[GuideSpec],
    layer_defaults: list[str] | None = None,
) -> list[str]:
    """Checks that need only the authored config, not the warehouse."""
    errors: list[str] = []
    defaults = layer_defaults if layer_defaults is not None else default_layers()
    unknown_defaults = sorted(set(defaults) - set(CONFIG_LAYER_IDS))
    if unknown_defaults:
        errors.append(f"default_layers: unknown config layers: {', '.join(unknown_defaults)}")
    for spec in specs:
        if not SLUG.fullmatch(spec.slug):
            errors.append(f"{spec.slug}: guide slug is not a slug")
        if not spec.title.strip() or not spec.summary.strip():
            errors.append(f"{spec.slug}: title and summary are required")
        if not spec.theme.strip():
            errors.append(f"{spec.slug}: a history theme is required")
        if not spec.states:
            errors.append(f"{spec.slug}: no states")
        if not spec.sections:
            errors.append(f"{spec.slug}: no sections")
        if spec.start_state not in spec.states:
            errors.append(f"{spec.slug}: start_state {spec.start_state!r} is not a state")
        if spec.review_status not in {"draft", "reviewed"}:
            errors.append(f"{spec.slug}: unknown review_status")
        if spec.default_layers is not None:
            unknown = sorted(set(spec.default_layers) - set(CONFIG_LAYER_IDS))
            if unknown:
                errors.append(f"{spec.slug}: unknown default layer: {', '.join(unknown)}")
        for state_id, state in spec.states.items():
            errors.extend(_check_state(spec, state_id, state))
        section_ids: set[str] = set()
        for section in spec.sections:
            if not SLUG.fullmatch(section.id):
                errors.append(f"{spec.slug}/{section.id}: section id is not a slug")
            if section.id in section_ids:
                errors.append(f"{spec.slug}: duplicate section id {section.id}")
            section_ids.add(section.id)
            if not section.title.strip():
                errors.append(f"{spec.slug}/{section.id}: section title is empty")
            if section.state is not None and section.state not in spec.states:
                errors.append(
                    f"{spec.slug}/{section.id}: unknown state {section.state!r}"
                )
            if not section.citation_ids:
                errors.append(f"{spec.slug}/{section.id}: section needs a citation")
            try:
                blocks = parse_body(section.body)
            except ValueError as exc:
                errors.append(f"{spec.slug}/{section.id}: {exc}")
                continue
            if not blocks:
                errors.append(f"{spec.slug}/{section.id}: no blocks")
            for raw in section.citation_ids:
                try:
                    parse_inline(f"[x](cite:{raw})")
                except ValueError as exc:
                    errors.append(f"{spec.slug}/{section.id}: {exc}")
    return errors


def expand_state(
    spec: GuideSpec,
    state: StateSpec,
    layer_defaults: list[str] | None = None,
) -> dict[str, Any]:
    """Expand an authored state into the complete canonical URL state shape."""
    defaults = layer_defaults if layer_defaults is not None else (
        spec.default_layers if spec.default_layers is not None else default_layers()
    )
    filters = state.filters
    types = (
        list(filters.types)
        if filters.types is not None
        else list(SITE_TYPE_UNIVERSE)
    )
    commodities = (
        list(filters.commodities)
        if filters.commodities is not None
        else list(COMMODITY_UNIVERSE)
    )
    districts = (
        list(filters.districts)
        if filters.districts is not None
        else list(DISTRICT_UNIVERSE)
    )
    sources = (
        list(filters.sources)
        if filters.sources is not None
        else list(SOURCE_UNIVERSE)
    )
    visible = set(defaults if state.layers is None else state.layers)
    layers = {layer_id: layer_id in visible for layer_id in URL_LAYER_UNIVERSE}
    if state.precious == "off":
        precious: dict[str, Any] = {"kind": "off"}
    elif state.precious == "all":
        precious = {"kind": "all"}
    else:
        precious = {
            "kind": "unit",
            "unitId": f"unit:{state.precious.removeprefix('unit:')}",
        }
    focus = expand_focus(state.focus)
    return {
        "view": {
            "z": state.view.z,
            "lat": state.view.lat,
            "lon": state.view.lon,
        },
        "filters": {
            "types": types,
            "commodities": commodities,
            "minSources": min(3, max(1, int(filters.minSources))),
            "districts": districts,
            "sources": sources,
            "yearMin": max(0, int(filters.yearMin)),
            "yearMax": min(9999, int(filters.yearMax)),
            "minConfidence": min(1.0, max(0.0, float(filters.minConfidence))),
        },
        "layers": layers,
        "query": state.query,
        "colourBy": state.colourBy,
        "precious": precious,
        "terrain3d": state.terrain3d,
        "synthesis": state.synthesis,
        "focus": focus,
    }


def expand_focus(focus: StateFocus) -> dict[str, Any]:
    if focus.kind == "none":
        return {"kind": "none"}
    if focus.kind in {"theme", "stop"}:
        return {"kind": focus.kind, "id": focus.id, "stop": focus.stop}
    if focus.kind == "unit":
        unit_id = focus.id if focus.id.startswith("unit:") else f"unit:{focus.id}"
        return {"kind": "unit", "id": unit_id}
    return {"kind": focus.kind, "id": focus.id}
