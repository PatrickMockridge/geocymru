# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import re
from pathlib import Path

import pytest

from geocymru.guides.config import (
    default_layers,
    expand_state,
    load_guide_specs,
    validate_structure,
)
from geocymru.guides.models import (
    COMMODITY_UNIVERSE,
    GUIDE_GROUPS,
    URL_LAYER_UNIVERSE,
    GuideParseError,
    GuideSpec,
)
from geocymru.guides.parse import iter_links, parse_body, parse_target
from geocymru.guides.publish import _documents
from geocymru.guides.validate import ReferenceSets, SiteRow, validate_specs

ROOT = Path(__file__).resolve().parents[1]


def guide_spec(**overrides: object) -> GuideSpec:
    payload = {
        "slug": "test-guide",
        "title": "Test Guide",
        "subtitle": "A test",
        "summary": "A test guide.",
        "group": "mineral",
        "theme": "welsh-gold",
        "start_state": "gold",
        "citation_ids": ["cite-a"],
        "states": {
            "gold": {
                "label": "Gold sites",
                "view": {"z": 8, "lat": 52.4, "lon": -3.8},
                "filters": {"commodities": ["AU"], "districts": ["dolgellau_gold_belt"]},
                "layers": ["sites", "hillshade"],
                "focus": {"kind": "site", "id": "wls:a"},
            }
        },
        "sections": [
            {
                "id": "overview",
                "title": "Overview",
                "state": "gold",
                "citation_ids": ["cite-a"],
                "body": "Open [the site](state:gold).",
            }
        ],
    }
    payload.update(overrides)
    return GuideSpec.model_validate(payload)


def references() -> ReferenceSets:
    refs = ReferenceSets()
    refs.sites["wls:a"] = SiteRow(
        site_id="wls:a",
        name="A",
        site_type="mine_underground",
        commodities=("AU",),
        district_id="dolgellau_gold_belt",
        sources=("minescan",),
        n_sources=2,
        confidence=0.9,
        first_year=1800,
        last_year=1900,
    )
    refs.districts.update({"dolgellau_gold_belt", "central_wales"})
    refs.units.add("unit:rheidol-valley")
    refs.reaches.add("GB110064048710")
    refs.themes["welsh-gold"] = "hist:theme:welsh-gold"
    refs.theme_meta["welsh-gold"] = {
        "node_id": "hist:theme:welsh-gold",
        "label": "Welsh gold",
        "theme_subject": "Gold",
        "region": "Wales",
        "citation_ids": ["cite-theme"],
        "date_display": "Roman period-1998",
    }
    refs.theme_citations["welsh-gold"] = ["cite-theme"]
    refs.stops["welsh-gold"] = {0, 1}
    refs.citations["cite-a"] = {"citation_id": "cite-a", "tier": 1, "scope": "national"}
    refs.citations["cite-theme"] = {
        "citation_id": "cite-theme",
        "tier": 1,
        "scope": "national",
    }
    refs.citation_rows["cite-a"] = {
        "citation_id": "cite-a",
        "tier": 1,
        "scope": "national",
        "title": "A",
    }
    refs.citation_rows["cite-theme"] = {
        "citation_id": "cite-theme",
        "tier": 1,
        "scope": "national",
        "title": "Theme",
    }
    return refs


def test_parse_body_blocks_and_links() -> None:
    blocks = parse_body(
        "First **bold** and [gold](state:gold).\n\n"
        "- one\n- two\n\n"
        "> A caveat.\n\n"
        "### A subhead"
    )
    assert [block["kind"] for block in blocks] == [
        "paragraph",
        "list",
        "callout",
        "subhead",
    ]
    links = list(iter_links(blocks))
    assert links[0]["kind"] == "state"
    assert links[0]["id"] == "gold"


def test_parse_inference_block_and_links() -> None:
    blocks = parse_body(
        "!> **Basis:** [Hansard](cite:cite-a) records five royalties.\n"
        "!> **Confidence:** Medium — direction supported, magnitude modelled.\n"
        "!> **Caveat:** No independent output audit."
    )
    assert [block["kind"] for block in blocks] == ["inference"]
    block = blocks[0]
    assert block["label"] == "GeoCymru inference"
    assert block["basis"][0]["kind"] == "link"
    assert block["confidence"][0]["kind"] == "text"
    links = list(iter_links(blocks))
    assert links[0]["kind"] == "citation"
    assert links[0]["id"] == "cite-a"


@pytest.mark.parametrize(
    "body",
    [
        "!> **Basis:** A\n!> **Confidence:** B",
        "!> **Basis:** A\n!> **Basis:** B\n!> **Caveat:** C",
        "!> **Caveat:** C\n!> **Basis:** A\n!> **Confidence:** B",
        "!> **Basis:** A\n> **Confidence:** B\n!> **Caveat:** C",
        "!> **Basis:** A\n!> **Confidence:** B\n!> **Unknown:** C",
    ],
)
def test_parse_inference_block_rejects_bad_shape(body: str) -> None:
    with pytest.raises(GuideParseError):
        parse_body(body)


def test_parse_targets() -> None:
    assert parse_target("state:gold")["kind"] == "state"
    assert parse_target("theme:welsh-gold?stop=4")["stop"] == 4
    assert parse_target("guide:rheidol-silver?section=mint")["section"] == "mint"
    assert parse_target("cite:cite-a")["kind"] == "citation"
    assert parse_target("https://example.org/a")["kind"] == "external"


@pytest.mark.parametrize(
    "target",
    [
        "http://example.org/a",
        "//example.org/a",
        "javascript:alert(1)",
        "data:text/html,x",
        "state:",
        "theme:welsh-gold?stop=99",
        "guide:rheidol-silver?section=Bad Slug",
        "unknown:value",
    ],
)
def test_parse_target_rejects_unsafe_or_unknown(target: str) -> None:
    with pytest.raises(GuideParseError):
        parse_target(target)


def test_parser_rejects_raw_html() -> None:
    with pytest.raises(GuideParseError):
        parse_body("<script>alert(1)</script>")
    with pytest.raises(GuideParseError):
        parse_body("<b>bold</b>")


def test_state_expansion_is_complete() -> None:
    spec = guide_spec()
    model = expand_state(spec, spec.states["gold"])
    assert set(model) == {
        "view",
        "filters",
        "layers",
        "query",
        "colourBy",
        "precious",
        "terrain3d",
        "synthesis",
        "focus",
    }
    assert model["filters"]["types"]
    assert model["filters"]["sources"] == ["minescan", "metal_mines", "wikidata"]
    assert set(model["layers"]) == set(URL_LAYER_UNIVERSE)
    assert model["layers"]["sites"] is True
    assert model["layers"]["hillshade"] is True
    assert model["layers"]["bedrock"] is False
    assert model["focus"] == {"kind": "site", "id": "wls:a"}


def test_validate_accepts_a_cited_guide() -> None:
    assert validate_specs([guide_spec()], references(), default_layers()) == []


def test_validate_rejects_unknown_state_link() -> None:
    spec = guide_spec(
        sections=[
            {
                "id": "overview",
                "title": "Overview",
                "state": "gold",
                "citation_ids": ["cite-a"],
                "body": "Open [missing](state:missing).",
            }
        ]
    )
    errors = validate_specs([spec], references(), default_layers())
    assert any("unknown state link" in error for error in errors)


def test_validate_rejects_focused_site_hidden_by_filters() -> None:
    spec = guide_spec(
        states={
            "gold": {
                "label": "Gold",
                "view": {"z": 8, "lat": 52.4, "lon": -3.8},
                "filters": {"commodities": ["AG"]},
                "layers": ["sites"],
                "focus": {"kind": "site", "id": "wls:a"},
            }
        }
    )
    errors = validate_specs([spec], references(), default_layers())
    assert any("hidden by the state's filters" in error for error in errors)


def test_validate_requires_citations() -> None:
    spec = guide_spec(citation_ids=[], sections=[
        {
            "id": "overview",
            "title": "Overview",
            "citation_ids": [],
            "body": "No citation.",
        }
    ])
    errors = validate_specs([spec], references(), default_layers())
    assert any("citation" in error for error in errors)


def test_documents_publish_complete_states() -> None:
    index, details = _documents([guide_spec()], references(), default_layers())
    assert index["counts"]["guides"] == 1
    assert index["guides"][0]["group"] == "mineral"
    detail = details["test-guide"]
    assert detail["start_state"] == detail["states"]["gold"]["model"]
    assert detail["states"]["gold"]["model"]["filters"]["commodities"] == ["AU"]
    assert detail["sections"][0]["blocks"][0]["kind"] == "paragraph"
    assert detail["citations"][0]["citation_id"] in {"cite-a", "cite-theme"}


def test_authored_guides_are_structurally_valid() -> None:
    specs = load_guide_specs()
    assert {spec.slug for spec in specs} == {
        "neolithic",
        "pre-roman",
        "roman",
        "post-roman",
        "medieval",
        "early-industrial",
        "victorian",
        "twentieth-century",
        "welsh-gold",
        "rheidol-silver",
        "welsh-copper",
        "welsh-coal",
        "welsh-slate",
        "anglesey",
        "north-east-wales",
        "welsh-valleys",
        "mid-wales",
        "south-wales",
        "welsh-railways",
    }
    assert [spec.order for spec in specs] == list(range(1, 20))
    assert {spec.slug for spec in specs if spec.group == "historical"} == {
        "neolithic",
        "pre-roman",
        "roman",
        "post-roman",
        "medieval",
        "early-industrial",
        "victorian",
        "twentieth-century",
        "welsh-railways",
    }
    assert {spec.slug for spec in specs if spec.group == "mineral"} == {
        "welsh-gold",
        "rheidol-silver",
        "welsh-copper",
        "welsh-coal",
        "welsh-slate",
    }
    assert {spec.slug for spec in specs if spec.group == "geographical"} == {
        "anglesey",
        "north-east-wales",
        "welsh-valleys",
        "mid-wales",
        "south-wales",
    }
    assert validate_structure(specs, default_layers()) == []


def test_welsh_railways_guide_uses_every_railway_layer() -> None:
    spec = next(item for item in load_guide_specs() if item.slug == "welsh-railways")
    railway_layers = {
        "railways",
        "railways_heritage",
        "railways_historic",
        "railways_historical",
    }
    assert any(
        state.layers is not None and railway_layers <= set(state.layers)
        for state in spec.states.values()
    )


def test_guide_groups_match_web_menu() -> None:
    text = (ROOT / "web/src/lib/guides.ts").read_text(encoding="utf-8")
    block = re.search(r"GUIDE_GROUP_ORDER = \[(.*?)\] as const;", text, re.S)
    assert block is not None
    web_groups = re.findall(r"'([^']+)'", block.group(1))
    assert tuple(web_groups) == GUIDE_GROUPS


def test_layer_universe_matches_web_filters() -> None:
    text = (ROOT / "web/src/lib/filters.ts").read_text(encoding="utf-8")
    block = re.search(r"LAYER_UNIVERSE: string\[\] = \[(.*?)\];", text, re.S)
    assert block is not None
    web_layers = re.findall(r"'([^']+)'", block.group(1))
    assert web_layers == list(URL_LAYER_UNIVERSE)


def test_commodity_universe_matches_web_data() -> None:
    text = (ROOT / "web/src/lib/data.ts").read_text(encoding="utf-8")
    block = re.search(r"export const COMMODITIES = \[(.*?)\];", text, re.S)
    assert block is not None
    web_codes = re.findall(r"id: '([^']+)'", block.group(1))
    assert (*tuple(web_codes), "NONE") == COMMODITY_UNIVERSE
