# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Typed models for the authored guide articles."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# The URL layer universe. The last three ids are accepted by the URL codec but
# have no visible layer; the publisher always emits them as false.
URL_LAYER_UNIVERSE = (
    "sites",
    "bedrock",
    "superficial",
    "faults",
    "gcr",
    "rigs",
    "districts",
    "heritage",
    "hillshade",
    "hypsometric",
    "contours",
    "wfd_rivers",
    "alluvial_gold",
    "mine_structure",
    "railways",
    "railways_heritage",
    "railways_historic",
    "railways_historical",
    "gold_targets",
    "silver_targets",
    "quarry_exposure",
)

CONFIG_LAYER_IDS = URL_LAYER_UNIVERSE[:18]

GUIDE_GROUPS = ("mineral", "geographical", "historical")
GuideGroup = Literal["mineral", "geographical", "historical"]

SITE_TYPE_UNIVERSE = (
    "mine_underground",
    "workings",
    "quarry",
    "opencast",
    "mineralisation",
    "unknown",
)

COMMODITY_UNIVERSE = (
    "AU",
    "AG",
    "CU",
    "PB",
    "ZN",
    "FE",
    "MN",
    "CO",
    "NI",
    "SB",
    "AS",
    "BA",
    "CALCITE",
    "COAL",
    "SLATE",
    "STONE",
    "NONE",
)

DISTRICT_UNIVERSE = (
    "great_orme",
    "dolaucothi",
    "coed_y_brenin",
    "dolgellau_gold_belt",
    "anglesey",
    "south_wales_coalfield",
    "pembrokeshire_anthracite",
    "harlech_dome",
    "halkyn_minera",
    "snowdonia",
    "slate_belt",
    "llanharry",
    "welsh_borderland",
    "central_wales",
    "south_wales_limestone",
    "west_wales",
    "north_east_wales",
    "mid_wales",
    "unassigned",
)

SOURCE_UNIVERSE = ("minescan", "metal_mines", "wikidata")

FOCUS_KINDS = (
    "none",
    "site",
    "district",
    "theme",
    "stop",
    "entity",
    "unit",
    "reach",
    "org",
    "asset",
)


class GuideParseError(ValueError):
    """The authored body is not in the restricted guide syntax."""


class GuideConfigError(ValueError):
    """The authored guide is incomplete or references unknown data."""


class StateView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    z: float
    lat: float
    lon: float


class StateFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    types: list[str] | None = None
    commodities: list[str] | None = None
    minSources: int = 1
    districts: list[str] | None = None
    sources: list[str] | None = None
    yearMin: int = 0
    yearMax: int = 9999
    minConfidence: float = 0.0


class StateFocus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal[
        "none",
        "site",
        "district",
        "theme",
        "stop",
        "entity",
        "unit",
        "reach",
        "org",
        "asset",
    ] = "none"
    id: str = ""
    stop: int = 0


class StateSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    view: StateView
    filters: StateFilters = Field(default_factory=StateFilters)
    layers: list[str] | None = None
    query: str = ""
    colourBy: Literal["site_type", "access_type", "depth_class"] = "site_type"
    precious: str = "off"
    terrain3d: bool = False
    synthesis: Literal["off", "gold", "silver"] = "off"
    focus: StateFocus = Field(default_factory=StateFocus)


class GuideSectionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    state: str | None = None
    citation_ids: list[str] = Field(default_factory=list)
    body: str


class GuideSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str
    title: str
    subtitle: str = ""
    summary: str
    order: int = 100
    group: GuideGroup
    theme: str
    subject: str | None = None
    region: str | None = None
    period: dict[str, object] | None = None
    review_status: Literal["draft", "reviewed"] = "draft"
    citation_ids: list[str] = Field(default_factory=list)
    licence: str = "CC-BY-4.0"
    attribution: str = "GeoCymru contributors"
    start_state: str
    default_layers: list[str] | None = None
    states: dict[str, StateSpec]
    sections: list[GuideSectionSpec]
