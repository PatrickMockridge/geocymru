# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.history.config import load_history_config, validate_config
from geocymru.history.dates import validate_date
from geocymru.history.link import SiteIndex, resolve_link, rule_matches
from geocymru.history.models import (
    Citation,
    HistoricalDate,
    HistoryConfig,
    HistoryEntity,
    Relation,
    SiteLink,
    SiteRef,
    ThemeRule,
    ThemeSpec,
    ThemeStop,
)
from geocymru.history.quality import audit_rows, citation_sort_key, citation_summary
from geocymru.history.wikidata import _time_value, licence_allowed


def _citation(
    citation_id: str,
    *,
    tier: int,
    scope: str = "national",
    year: int | None = None,
) -> Citation:
    return Citation(
        id=citation_id,
        tier=tier,  # type: ignore[arg-type]
        scope=scope,  # type: ignore[arg-type]
        title=citation_id,
        url="https://example.com",
        year=year,
    )


def test_curated_config_is_valid():
    config = load_history_config()
    assert len(config.themes) == 22
    assert len(config.entities) >= 60
    assert validate_config(config) == []
    assert {theme.subject for theme in config.themes} == {
        "Copper",
        "Gold",
        "Lead, zinc and silver",
        "Coal",
        "Slate",
        "Iron and steel",
        "Industrial minerals",
        "Cross-cutting",
    }
    assert all(theme.lenses for theme in config.themes)
    rows = audit_rows(config)
    assert rows
    assert all(row.status == "strong" for row in rows)


def test_config_rejects_duplicate_ids_and_missing_citations():
    citation = Citation(
        id="cite-x", tier=1, scope="national", title="Example", url="https://example.com"
    )
    entity = HistoryEntity(
        id="hist:person:example",
        kind="person",
        label="Example",
        citation_ids=["cite-x"],
    )
    config = HistoryConfig(
        citations=[citation],
        entities=[entity, entity.model_copy()],
    )
    errors = validate_config(config)
    assert any("duplicate history entity ids" in error for error in errors)

    missing = entity.model_copy(update={"id": "hist:person:missing", "citation_ids": []})
    errors = validate_config(HistoryConfig(citations=[citation], entities=[missing]))
    assert any("needs at least 1 citation" in error for error in errors)


def test_general_only_entity_fails_source_quality():
    general = _citation("cite-general", tier=3)
    entity = HistoryEntity(
        id="hist:person:example",
        kind="person",
        label="Example",
        citation_ids=["cite-general"],
    )
    errors = validate_config(HistoryConfig(citations=[general], entities=[entity]))
    assert any("needs at least one tier-1 or tier-2 citation" in error for error in errors)


def test_theme_requires_broad_tier1():
    specialist = _citation("cite-specialist", tier=2, scope="regional")
    general = _citation("cite-general", tier=3)
    entity = HistoryEntity(
        id="hist:person:example",
        kind="person",
        label="Example",
        citation_ids=["cite-specialist"],
    )
    stop = ThemeStop(
        id="s",
        title="Stop",
        node_id="hist:person:example",
        text=["Text"],
        citation_ids=["cite-specialist"],
    )
    theme = ThemeSpec(
        id="hist:theme:x",
        title="X",
        subject="Gold",
        lenses=["resource"],
        summary="S",
        citation_ids=["cite-specialist", "cite-general"],
        stops=[stop],
    )
    errors = validate_config(
        HistoryConfig(citations=[specialist, general], entities=[entity], themes=[theme])
    )
    assert any("national or regional tier-1 citation" in error for error in errors)


def test_theme_with_broad_tier1_passes():
    foundational = _citation("cite-foundational", tier=1, scope="national")
    general = _citation("cite-general", tier=3)
    entity = HistoryEntity(
        id="hist:person:example",
        kind="person",
        label="Example",
        citation_ids=["cite-foundational"],
    )
    stop = ThemeStop(
        id="s",
        title="Stop",
        node_id="hist:person:example",
        text=["Text"],
        citation_ids=["cite-foundational"],
    )
    theme = ThemeSpec(
        id="hist:theme:x",
        title="X",
        subject="Gold",
        lenses=["resource"],
        summary="S",
        citation_ids=["cite-foundational", "cite-general"],
        stops=[stop],
    )
    assert (
        validate_config(
            HistoryConfig(
                citations=[foundational, general], entities=[entity], themes=[theme]
            )
        )
        == []
    )


def test_citation_quality_helpers():
    general = _citation("general", tier=3, year=2020)
    specialist = _citation("specialist", tier=2, scope="site", year=2000)
    foundational = _citation("foundational", tier=1, scope="national", year=1990)
    ordered = sorted([general, specialist, foundational], key=citation_sort_key)
    assert ordered[0].id == "foundational"
    summary = citation_summary(
        ["general", "specialist", "foundational"],
        {citation.id: citation for citation in (general, specialist, foundational)},
    )
    assert summary["n_tier1"] == 1
    assert summary["n_tier2"] == 1
    assert summary["n_tier3"] == 1
    assert summary["has_broad_tier1"] is True


def test_config_rejects_unknown_predicate():
    citation = Citation(
        id="cite-x", tier=1, scope="national", title="Example", url="https://example.com"
    )
    entity = HistoryEntity(
        id="hist:person:example",
        kind="person",
        label="Example",
        citation_ids=["cite-x"],
    )
    relation = Relation.model_validate(
        {
            "subject": "hist:person:example",
            "predicate": "teleported_to",
            "object": "hist:person:example",
            "basis": "curated:test",
            "citation_ids": ["cite-x"],
        }
    )
    errors = validate_config(
        HistoryConfig(citations=[citation], entities=[entity], relations=[relation])
    )
    assert any("unknown predicate" in error for error in errors)


def test_date_validation():
    assert validate_date(
        HistoricalDate(
            start_year=1900,
            end_year=1800,
            precision="range",
            display="1900-1800",
        )
    )
    assert validate_date(
        HistoricalDate(start_year=-5000, end_year=-5000, precision="year", display="5000 BC")
    )
    assert validate_date(HistoricalDate(precision="circa", display="1900", circa=False))
    assert not validate_date(HistoricalDate(precision="circa", display="c. 1900", circa=True))


def test_link_precedence_and_ambiguity():
    index = SiteIndex(
        sites={
            "wls:a": {
                "site_id": "wls:a",
                "name_norm": "a",
                "site_type": "mine_underground",
                "lat": 52.0,
                "lon": -3.0,
            },
            "wls:b": {
                "site_id": "wls:b",
                "name_norm": "a",
                "site_type": "workings",
                "lat": 52.1,
                "lon": -3.1,
            },
        },
        by_source={("wikidata", "Q1"): ["wls:a"]},
        by_name_district={("a", "d"): ["wls:a"], ("a", "e"): ["wls:b"]},
        districts={"wls:a": "d", "wls:b": "e"},
        commodities={"wls:a": {"CU"}},
    )
    explicit = SiteLink(site="wls:a", theme="hist:theme:x", citation_ids=["cite-x"])
    assert resolve_link(explicit, index) == ("wls:a", "")
    ref = SiteLink(
        site_ref=SiteRef(source="wikidata", record="Q1"),
        theme="hist:theme:x",
        citation_ids=["cite-x"],
    )
    assert resolve_link(ref, index) == ("wls:a", "")
    name = SiteLink(
        name="A",
        district="d",
        theme="hist:theme:x",
        citation_ids=["cite-x"],
    )
    assert resolve_link(name, index) == ("wls:a", "")
    ambiguous = SiteLink(
        name="A",
        theme="hist:theme:x",
        citation_ids=["cite-x"],
    )
    site_id, error = resolve_link(ambiguous, index)
    assert site_id is None
    assert "ambiguous" in error


def test_rule_matching():
    index = SiteIndex(
        sites={
            "wls:a": {
                "site_id": "wls:a",
                "site_type": "mine_underground",
                "lat": 52.0,
                "lon": -3.0,
            }
        },
        districts={"wls:a": "d"},
        commodities={"wls:a": {"CU"}},
    )
    rule = ThemeRule(
        id="r",
        theme="hist:theme:x",
        district_in=["d"],
        stated_commodity="CU",
        citation_ids=["cite-x"],
        confidence=0.8,
    )
    assert rule_matches(rule, "wls:a", index.sites["wls:a"], index)
    assert not rule_matches(
        rule.model_copy(update={"district_in": ["other"]}),
        "wls:a",
        index.sites["wls:a"],
        index,
    )
    bbox_rule = rule.model_copy(
        update={"district_in": [], "stated_commodity": None, "bbox": [-4, 51, -2, 53]}
    )
    assert rule_matches(bbox_rule, "wls:a", index.sites["wls:a"], index)
    outside = bbox_rule.model_copy(update={"bbox": [-2, 51, -1, 53]})
    assert not rule_matches(outside, "wls:a", index.sites["wls:a"], index)


def test_wikidata_time_and_licence():
    assert _time_value(
        {"mainsnak": {"datavalue": {"value": {"time": "+1737-00-00T00:00:00Z", "precision": 9}}}}
    ) == (1737, "year")
    assert _time_value(
        {"mainsnak": {"datavalue": {"value": {"time": "-0044-00-00T00:00:00Z", "precision": 9}}}}
    ) == (-44, "year")
    assert licence_allowed("Public domain")
    assert licence_allowed("CC BY-SA 4.0")
    assert not licence_allowed("CC BY-NC 4.0")
    assert not licence_allowed("CC BY-ND 4.0")
