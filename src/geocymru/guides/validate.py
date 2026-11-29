# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Cross-domain validation for guide states, links and citations."""

from __future__ import annotations

from dataclasses import dataclass, field

from geocymru.guides.config import expand_state, validate_structure
from geocymru.guides.models import GuideSpec
from geocymru.guides.parse import iter_links, parse_body


@dataclass(frozen=True)
class SiteRow:
    site_id: str
    name: str
    site_type: str
    commodities: tuple[str, ...]
    district_id: str
    sources: tuple[str, ...]
    n_sources: int
    confidence: float
    first_year: int
    last_year: int


@dataclass
class ReferenceSets:
    sites: dict[str, SiteRow] = field(default_factory=dict)
    districts: set[str] = field(default_factory=set)
    units: set[str] = field(default_factory=set)
    reaches: set[str] = field(default_factory=set)
    themes: dict[str, str] = field(default_factory=dict)
    theme_meta: dict[str, dict[str, object]] = field(default_factory=dict)
    theme_citations: dict[str, list[str]] = field(default_factory=dict)
    stops: dict[str, set[int]] = field(default_factory=dict)
    citations: dict[str, dict[str, object]] = field(default_factory=dict)
    citation_rows: dict[str, dict[str, object]] = field(default_factory=dict)
    entities: set[str] = field(default_factory=set)
    orgs: set[str] = field(default_factory=set)
    assets: set[str] = field(default_factory=set)


def theme_slug(value: str) -> str:
    return value.split(":")[-1]


def unit_id(value: str) -> str:
    return value if value.startswith("unit:") else f"unit:{value}"


def _tier(value: object) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 3


def _site_matches(site: SiteRow, filters: dict[str, object], layers: dict[str, bool]) -> bool:
    if not layers.get("sites", False):
        return False
    types = set(filters["types"])  # type: ignore[index]
    if site.site_type not in types:
        return False
    codes = set(site.commodities) or {"NONE"}
    if not codes & set(filters["commodities"]):  # type: ignore[index]
        return False
    if site.district_id not in set(filters["districts"]):  # type: ignore[index]
        return False
    if site.n_sources < int(filters["minSources"]):  # type: ignore[index]
        return False
    if not set(site.sources) & set(filters["sources"]):  # type: ignore[index]
        return False
    if site.first_year < int(filters["yearMin"]):  # type: ignore[index]
        return False
    if site.last_year > int(filters["yearMax"]):  # type: ignore[index]
        return False
    return site.confidence >= float(filters["minConfidence"])  # type: ignore[index]


def _focus_errors(
    spec_slug: str,
    state_id: str,
    state,
    refs: ReferenceSets,
    model: dict[str, object],
) -> list[str]:
    focus = state.focus
    errors: list[str] = []
    where = f"{spec_slug}/{state_id}"
    if focus.kind == "none":
        return errors
    if focus.kind == "site":
        site = refs.sites.get(focus.id)
        if site is None:
            return [f"{where}: unknown site {focus.id}"]
        if not _site_matches(site, model["filters"], model["layers"]):  # type: ignore[arg-type]
            errors.append(
                f"{where}: focused site {focus.id} is hidden by the state's filters "
                "or the sites layer"
            )
    elif focus.kind == "district":
        if focus.id not in refs.districts:
            errors.append(f"{where}: unknown district {focus.id}")
    elif focus.kind in {"theme", "stop"}:
        slug = theme_slug(focus.id)
        if slug not in refs.themes:
            errors.append(f"{where}: unknown theme {focus.id}")
        elif focus.stop not in refs.stops.get(slug, set()):
            errors.append(f"{where}: theme {slug} has no stop {focus.stop}")
    elif focus.kind == "entity":
        if focus.id not in refs.entities:
            errors.append(f"{where}: unknown history entity {focus.id}")
    elif focus.kind == "unit":
        if unit_id(focus.id) not in refs.units:
            errors.append(f"{where}: unknown precious unit {focus.id}")
    elif focus.kind == "reach":
        if focus.id not in refs.reaches:
            errors.append(f"{where}: unknown alluvial reach {focus.id}")
    elif focus.kind == "org" and focus.id not in refs.orgs:
        errors.append(f"{where}: unknown tenure organisation {focus.id}")
    elif focus.kind == "asset" and focus.id not in refs.assets:
        errors.append(f"{where}: unknown tenure asset {focus.id}")
    return errors


def validate_specs(
    specs: list[GuideSpec],
    refs: ReferenceSets,
    default_layers: list[str] | None = None,
) -> list[str]:
    errors = validate_structure(specs, default_layers)
    slugs = {spec.slug for spec in specs}
    spec_by_slug = {spec.slug: spec for spec in specs}
    states_by_slug = {
        spec.slug: {
            state_id: expand_state(spec, state, default_layers)
            for state_id, state in spec.states.items()
        }
        for spec in specs
    }

    for spec in specs:
        slug = spec.slug
        theme = theme_slug(spec.theme)
        if theme not in refs.themes:
            errors.append(f"{slug}: unknown history theme {spec.theme}")
        if not spec.citation_ids:
            errors.append(f"{slug}: guide needs at least one citation")
        declared = [
            *spec.citation_ids,
            *refs.theme_citations.get(theme, []),
        ]
        for section in spec.sections:
            declared.extend(section.citation_ids)
            try:
                blocks = parse_body(section.body)
            except ValueError:
                continue
            for link in iter_links(blocks):
                if link["kind"] == "citation":
                    declared.append(str(link["id"]))
        anchor = any(
            _tier(refs.citations.get(citation_id, {}).get("tier", 3)) <= 2
            for citation_id in declared
        )
        if not anchor:
            errors.append(f"{slug}: no tier-1/2 citation anchor")
        for citation_id in sorted(set(declared)):
            if citation_id not in refs.citations:
                errors.append(f"{slug}: unknown citation {citation_id}")

        for state_id, state in spec.states.items():
            model = states_by_slug[slug][state_id]
            errors.extend(_focus_errors(slug, state_id, state, refs, model))
            if state.precious not in {"off", "all"}:
                precious_id = unit_id(state.precious.removeprefix("unit:"))
                if precious_id not in refs.units:
                    errors.append(f"{slug}/{state_id}: unknown precious unit {precious_id}")

        for section in spec.sections:
            try:
                blocks = parse_body(section.body)
            except ValueError as exc:
                errors.append(f"{slug}/{section.id}: {exc}")
                continue
            section_citations = set(section.citation_ids)
            for link in iter_links(blocks):
                kind = link["kind"]
                target = str(link.get("id", ""))
                if kind == "state":
                    if target not in spec.states:
                        errors.append(f"{slug}/{section.id}: unknown state link {target}")
                elif kind == "theme":
                    theme_id = theme_slug(target)
                    if theme_id not in refs.themes:
                        errors.append(f"{slug}/{section.id}: unknown theme link {target}")
                    elif int(link.get("stop", 0)) not in refs.stops.get(theme_id, set()):
                        errors.append(
                            f"{slug}/{section.id}: theme {theme_id} has no stop {link.get('stop')}"
                        )
                elif kind == "guide":
                    if target not in slugs:
                        errors.append(f"{slug}/{section.id}: unknown guide link {target}")
                    else:
                        target_spec = spec_by_slug[target]
                        section_id = str(link.get("section", ""))
                        if section_id and section_id not in {
                            item.id for item in target_spec.sections
                        }:
                            errors.append(
                                f"{slug}/{section.id}: guide {target} has no section "
                                f"{section_id}"
                            )
                elif kind == "citation":
                    if target not in refs.citations:
                        errors.append(f"{slug}/{section.id}: unknown citation link {target}")
                    if target not in section_citations:
                        errors.append(
                            f"{slug}/{section.id}: citation link {target} is not listed "
                            "on the section"
                        )
            if not section_citations:
                errors.append(f"{slug}/{section.id}: section needs a citation")
    return errors
