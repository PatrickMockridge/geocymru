# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Load and validate ``config/history/*.yaml``."""

from __future__ import annotations

from pathlib import Path

import yaml

from geocymru.history.dates import validate_date
from geocymru.history.models import (
    CITATION_SCOPES,
    CITATION_TIERS,
    HISTORY_KINDS,
    PREDICATES,
    THEME_LENSES,
    THEME_SUBJECTS,
    HistoryConfig,
)
from geocymru.settings import CONFIG_DIR


class HistoryConfigError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_history_config(config_dir: Path | None = None) -> HistoryConfig:
    root = config_dir or (CONFIG_DIR / "history")
    citations = _read(root / "citations.yaml").get("citations", [])
    entities = _read(root / "entities.yaml").get("entities", [])
    relations = _read(root / "relations.yaml").get("relations", [])
    themes = _read(root / "themes.yaml").get("themes", [])
    site_links = _read(root / "site_links.yaml").get("links", [])
    rules = _read(root / "rules.yaml").get("rules", [])
    return HistoryConfig.model_validate(
        {
            "citations": citations,
            "entities": entities,
            "relations": relations,
            "themes": themes,
            "site_links": site_links,
            "rules": rules,
        }
    )


def _known_ids(config: HistoryConfig) -> tuple[set[str], set[str], set[str]]:
    citations = {citation.id for citation in config.citations}
    entities = {entity.id for entity in config.entities}
    themes = {theme.id for theme in config.themes}
    return citations, entities, themes


def validate_config(
    config: HistoryConfig,
    *,
    known_sites: set[str] | None = None,
    known_districts: set[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    citations, entities, themes = _known_ids(config)
    citations_by_id = {citation.id: citation for citation in config.citations}

    for citation in config.citations:
        if (citation.locator or citation.passage_id) and not citation.work_id:
            errors.append(f"{citation.id}: locator/passage requires work_id")
        if citation.work_id and not citation.work_id.startswith("work:"):
            errors.append(f"{citation.id}: work_id must start 'work:'")
        if citation.passage_id and not citation.passage_id.startswith(
            f"{citation.work_id}:"
        ):
            errors.append(f"{citation.id}: passage_id does not belong to work_id")

    def check_citations(ids: list[str], label: str, minimum: int = 1) -> None:
        if len(ids) < minimum:
            errors.append(f"{label}: needs at least {minimum} citation(s)")
        for citation_id in ids:
            if citation_id not in citations:
                errors.append(f"{label}: unknown citation {citation_id!r}")

    def check_citation_strength(
        ids: list[str],
        label: str,
        *,
        require_tier1: bool = False,
        require_broad_tier1: bool = False,
    ) -> None:
        known = [
            citations_by_id[citation_id]
            for citation_id in ids
            if citation_id in citations_by_id
        ]
        if not known:
            return
        if not any(citation.tier in (1, 2) for citation in known):
            errors.append(f"{label}: needs at least one tier-1 or tier-2 citation")
        if require_tier1 and not any(citation.tier == 1 for citation in known):
            errors.append(f"{label}: needs at least one tier-1 citation")
        if require_broad_tier1 and not any(
            citation.tier == 1 and citation.scope in ("national", "regional")
            for citation in known
        ):
            errors.append(
                f"{label}: needs at least one national or regional tier-1 citation"
            )

    def check_node(node_id: str, label: str) -> None:
        if node_id in entities or node_id in themes:
            return
        if node_id.startswith(("wls:", "district:", "commodity:")):
            if (
                known_sites is not None
                and node_id.startswith("wls:")
                and node_id not in known_sites
            ):
                errors.append(f"{label}: unknown site {node_id!r}")
            if (
                known_districts is not None
                and node_id.startswith("district:")
                and node_id.split(":", 1)[1] not in known_districts
            ):
                errors.append(f"{label}: unknown district {node_id!r}")
            return
        errors.append(f"{label}: unknown node {node_id!r}")

    citation_ids = [citation.id for citation in config.citations]
    if len(citation_ids) != len(set(citation_ids)):
        errors.append("duplicate citation ids")
    for citation in config.citations:
        if not citation.title:
            errors.append(f"{citation.id}: citation needs a title")
        if not (citation.url or citation.doi or citation.isbn):
            errors.append(f"{citation.id}: citation needs a URL, DOI or ISBN")
        if citation.tier not in CITATION_TIERS:
            errors.append(f"{citation.id}: unknown citation tier {citation.tier!r}")
        if citation.scope not in CITATION_SCOPES:
            errors.append(f"{citation.id}: unknown citation scope {citation.scope!r}")

    entity_ids = [entity.id for entity in config.entities]
    if len(entity_ids) != len(set(entity_ids)):
        errors.append("duplicate history entity ids")
    for entity in config.entities:
        prefix = f"hist:{entity.kind}:"
        if not entity.id.startswith(prefix):
            errors.append(f"{entity.id}: id must start with {prefix!r}")
        if entity.kind not in HISTORY_KINDS:
            errors.append(f"{entity.id}: unknown kind {entity.kind!r}")
        check_citations(entity.citation_ids, entity.id)
        check_citation_strength(entity.citation_ids, entity.id)
        if entity.dates:
            errors.extend(validate_date(entity.dates, entity.id))
        if entity.wikidata_qid and not entity.wikidata_qid.startswith("Q"):
            errors.append(f"{entity.id}: wikidata_qid must start with Q")
        if (entity.lat is None) != (entity.lon is None):
            errors.append(f"{entity.id}: lat and lon must both be set or both be null")

    theme_ids = [theme.id for theme in config.themes]
    if len(theme_ids) != len(set(theme_ids)):
        errors.append("duplicate theme ids")
    for theme in config.themes:
        if not theme.id.startswith("hist:theme:"):
            errors.append(f"{theme.id}: theme id must start with 'hist:theme:'")
        if theme.subject not in THEME_SUBJECTS:
            errors.append(f"{theme.id}: unknown theme subject {theme.subject!r}")
        if not theme.lenses:
            errors.append(f"{theme.id}: theme needs at least one lens")
        if len(set(theme.lenses)) != len(theme.lenses):
            errors.append(f"{theme.id}: duplicate theme lenses")
        for lens in theme.lenses:
            if lens not in THEME_LENSES:
                errors.append(f"{theme.id}: unknown theme lens {lens!r}")
        check_citations(theme.citation_ids, theme.id, minimum=2)
        check_citation_strength(
            theme.citation_ids,
            theme.id,
            require_tier1=True,
            require_broad_tier1=True,
        )
        if theme.period:
            errors.extend(validate_date(theme.period, theme.id))
        if not theme.stops:
            errors.append(f"{theme.id}: theme has no stops")
        if theme.parent_theme_id and theme.parent_theme_id not in themes:
            errors.append(f"{theme.id}: unknown parent theme {theme.parent_theme_id!r}")
        for district_id in theme.focus_districts:
            if known_districts is not None and district_id not in known_districts:
                errors.append(f"{theme.id}: unknown focus district {district_id!r}")
        for stop in theme.stops:
            label = f"{theme.id}/{stop.id}"
            check_node(stop.node_id, label)
            check_citations(stop.citation_ids, label)
            check_citation_strength(stop.citation_ids, label)
            if not stop.text:
                errors.append(f"{label}: stop has no text")
            for site_id in stop.site_ids:
                check_node(site_id, label)
            for entity_id in stop.entity_ids:
                check_node(entity_id, label)
            if (stop.lat is None) != (stop.lon is None):
                errors.append(f"{label}: lat and lon must both be set or both be null")

    for relation in config.relations:
        label = f"relation {relation.subject} {relation.predicate} {relation.object}"
        if relation.predicate not in PREDICATES:
            errors.append(f"{label}: unknown predicate {relation.predicate!r}")
        check_node(relation.subject, label)
        check_node(relation.object, label)
        check_citations(relation.citation_ids, label)
        check_citation_strength(relation.citation_ids, label)
        if not relation.basis:
            errors.append(f"{label}: documented relation needs a basis")
        if not (0.0 <= relation.confidence <= 1.0):
            errors.append(f"{label}: confidence outside 0..1")
        if relation.dates:
            errors.extend(validate_date(relation.dates, label))

    for index, link in enumerate(config.site_links):
        label = f"site link {index}"
        targets = [link.site, link.site_ref, link.name]
        if sum(value is not None for value in targets) != 1:
            errors.append(f"{label}: needs exactly one of site, site_ref or name")
        if link.site:
            check_node(link.site, label)
        if bool(link.theme) == bool(link.entity):
            errors.append(f"{label}: needs exactly one of theme or entity")
        if link.theme and link.theme not in themes:
            errors.append(f"{label}: unknown theme {link.theme!r}")
        if link.entity and link.entity not in entities:
            errors.append(f"{label}: unknown entity {link.entity!r}")
        if link.relation not in PREDICATES:
            errors.append(f"{label}: unknown predicate {link.relation!r}")
        check_citations(link.citation_ids, label)
        check_citation_strength(link.citation_ids, label)
        if not (0.0 <= link.confidence <= 1.0):
            errors.append(f"{label}: confidence outside 0..1")

    for rule in config.rules:
        label = f"rule {rule.id}"
        if rule.theme not in themes:
            errors.append(f"{label}: unknown theme {rule.theme!r}")
        for district_id in rule.district_in:
            if known_districts is not None and district_id not in known_districts:
                errors.append(f"{label}: unknown district {district_id!r}")
        for commodity in [rule.stated_commodity, *rule.stated_commodity_in]:
            if commodity and commodity != commodity.upper():
                errors.append(f"{label}: commodity {commodity!r} must be uppercase")
        if rule.bbox is not None:
            if len(rule.bbox) != 4:
                errors.append(f"{label}: bbox must be [min_lon, min_lat, max_lon, max_lat]")
            elif not (rule.bbox[0] < rule.bbox[2] and rule.bbox[1] < rule.bbox[3]):
                errors.append(f"{label}: bbox is inverted")
        if not (0.0 <= rule.confidence <= 0.85):
            errors.append(f"{label}: thematic confidence must be 0..0.85")
        check_citations(rule.citation_ids, label)
        check_citation_strength(rule.citation_ids, label)

    return errors


def require_valid(
    config: HistoryConfig,
    *,
    known_sites: set[str] | None = None,
    known_districts: set[str] | None = None,
) -> None:
    errors = validate_config(
        config, known_sites=known_sites, known_districts=known_districts
    )
    if errors:
        raise HistoryConfigError(errors)
