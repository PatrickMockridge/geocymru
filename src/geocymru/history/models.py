# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Typed models for the curated history graph."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

HISTORY_KINDS = ("person", "organisation", "event", "artefact", "place")
THEME_SUBJECTS = (
    "Copper",
    "Gold",
    "Lead, zinc and silver",
    "Coal",
    "Slate",
    "Iron and steel",
    "Industrial minerals",
    "Cross-cutting",
)
THEME_LENSES = (
    "resource",
    "place",
    "period",
    "money",
    "labour",
    "transport",
    "environment",
    "science",
    "law",
)
ThemeSubject = Literal[
    "Copper",
    "Gold",
    "Lead, zinc and silver",
    "Coal",
    "Slate",
    "Iron and steel",
    "Industrial minerals",
    "Cross-cutting",
]
ThemeLens = Literal[
    "resource",
    "place",
    "period",
    "money",
    "labour",
    "transport",
    "environment",
    "science",
    "law",
]
EVIDENCE_CLASSES = ("stated", "observed", "inferred", "curated")
LINK_BASES = ("documented", "thematic", "structural")
CITATION_TIERS = (1, 2, 3)
CITATION_SCOPES = ("national", "regional", "site")
CitationTier = Literal[1, 2, 3]
CitationScope = Literal["national", "regional", "site"]

PREDICATES = {
    "located_in",
    "has_resource",
    "in_theme",
    "operated",
    "managed",
    "owned",
    "founded",
    "worked_at",
    "issued",
    "minted_at",
    "minted_by",
    "depicts",
    "commemorates",
    "occurred_at",
    "involved",
    "produced",
    "supplied",
    "part_of",
    "associated_with",
    "preceded_by",
    "succeeded_by",
}


class HistoricalDate(BaseModel):
    start_year: int | None = None
    end_year: int | None = None
    start_iso: str | None = None
    end_iso: str | None = None
    precision: Literal["day", "year", "decade", "century", "range", "circa", "unknown"] = "unknown"
    circa: bool = False
    display: str = ""


class Citation(BaseModel):
    id: str
    tier: CitationTier = 3
    scope: CitationScope = "regional"
    title: str
    authors: str = ""
    year: int | None = None
    publisher: str = ""
    url: str = ""
    doi: str = ""
    isbn: str = ""
    licence: str = "citation-only"
    licence_url: str = ""
    source_id: str = ""
    accessed: str = ""
    quote: str = ""
    note: str = ""
    work_id: str = ""
    locator: str = ""
    passage_id: str = ""


class ImageSpec(BaseModel):
    file: str | None = None
    caption: str = ""


class HistoryEntity(BaseModel):
    id: str
    kind: Literal["person", "organisation", "event", "artefact", "place"]
    label: str
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    wikidata_qid: str | None = None
    wikipedia_url: str | None = None
    lat: float | None = None
    lon: float | None = None
    dates: HistoricalDate | None = None
    citation_ids: list[str] = Field(default_factory=list)
    review_status: Literal["draft", "reviewed"] = "draft"
    image: ImageSpec | None = None


class Relation(BaseModel):
    subject: str
    predicate: str
    object: str
    label: str = ""
    evidence_class: Literal["stated", "curated"] = "curated"
    link_basis: Literal["documented"] = "documented"
    confidence: float = 0.9
    basis: str
    dates: HistoricalDate | None = None
    citation_ids: list[str] = Field(default_factory=list)
    commodity: str | None = None
    note: str = ""


class ThemeStop(BaseModel):
    id: str
    title: str
    node_id: str
    text: list[str] = Field(default_factory=list)
    site_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    lon: float | None = None
    lat: float | None = None
    zoom: float | None = None
    citation_ids: list[str] = Field(default_factory=list)


class ThemeSpec(BaseModel):
    id: str
    title: str
    subtitle: str = ""
    subject: ThemeSubject
    lenses: list[ThemeLens] = Field(min_length=1)
    summary: str
    period: HistoricalDate | None = None
    parent_theme_id: str | None = None
    region: str = ""
    focus_districts: list[str] = Field(default_factory=list)
    focus_commodities: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)
    stops: list[ThemeStop] = Field(default_factory=list)
    review_status: Literal["draft", "reviewed"] = "draft"
    image: ImageSpec | None = None


class SiteRef(BaseModel):
    source: str
    record: str


class SiteLink(BaseModel):
    site: str | None = None
    site_ref: SiteRef | None = None
    name: str | None = None
    district: str | None = None
    theme: str | None = None
    entity: str | None = None
    relation: str = "in_theme"
    note: str = ""
    evidence_class: Literal["curated", "stated"] = "curated"
    confidence: float = 0.9
    citation_ids: list[str] = Field(default_factory=list)
    optional: bool = False


class ThemeRule(BaseModel):
    id: str
    theme: str
    district_in: list[str] = Field(default_factory=list)
    stated_commodity: str | None = None
    stated_commodity_in: list[str] = Field(default_factory=list)
    site_types: list[str] = Field(default_factory=list)
    bbox: list[float] | None = None
    max_sites: int | None = None
    exclude_site_ids: list[str] = Field(default_factory=list)
    confidence: float = 0.6
    citation_ids: list[str] = Field(default_factory=list)
    note: str = ""


class HistoryConfig(BaseModel):
    citations: list[Citation] = Field(default_factory=list)
    entities: list[HistoryEntity] = Field(default_factory=list)
    relations: list[Relation] = Field(default_factory=list)
    themes: list[ThemeSpec] = Field(default_factory=list)
    site_links: list[SiteLink] = Field(default_factory=list)
    rules: list[ThemeRule] = Field(default_factory=list)
