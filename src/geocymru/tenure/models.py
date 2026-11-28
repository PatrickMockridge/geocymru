# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Typed configuration models for the tenure and stewardship graph."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from geocymru.history.models import Citation, HistoricalDate

EVIDENCE_CLASSES = ("stated", "observed", "inferred", "curated")
EVIDENCE_RANKS = (
    "statutory",
    "regulator",
    "operator_disclosure",
    "independent_site_list",
    "press",
)
ORG_KINDS = ("company", "public_body", "charity", "trust", "crown", "other")
RIGHT_KINDS = (
    "crown_mines_royal",
    "mra_coal_vesting",
    "freehold_minerals",
    "lease",
    "option",
    "exploration_licence",
    "mining_licence",
    "coal_licence",
    "unknown",
)
TENURE_BASES = (
    "registered_title",
    "unregistered_deed",
    "statutory_vesting",
    "licence",
    "option",
    "corporate_disclosure",
    "regulator_record",
    "unknown",
)
REGISTRATION_STATUSES = ("registered", "unregistered", "unknown")
ASSET_TYPES = (
    "mine_complex",
    "mine",
    "quarry",
    "processing_site",
    "licence_area",
    "land_parcel",
    "other",
)
PERMIT_KINDS = (
    "environmental_permit",
    "mine_water_discharge",
    "abstraction",
    "planning_permission",
    "coal_licence",
    "other",
)
PERMIT_STATUSES = ("active", "surrendered", "expired", "unknown")
FILING_TYPES = (
    "annual_report",
    "technical_report",
    "rns",
    "charge",
    "psc",
    "insolvency",
    "other",
)
STATUS_DIMENSIONS = ("operational", "regulatory", "use")
OPERATIONAL_STATUSES = (
    "producing",
    "development",
    "care_and_maintenance",
    "mothballed",
    "dormant_with_support",
    "closed",
    "restoration",
    "unknown",
)
REGULATORY_STATUSES = (
    "permit_active",
    "permit_surrendered",
    "permit_expired",
    "remediation",
    "unknown",
)
USE_STATUSES = (
    "heritage_attraction",
    "museum",
    "power_station",
    "visitor_attraction",
    "none",
    "unknown",
)
STATUS_BY_DIMENSION = {
    "operational": OPERATIONAL_STATUSES,
    "regulatory": REGULATORY_STATUSES,
    "use": USE_STATUSES,
}


class Evidence(BaseModel):
    """Who asserts a fact, on what basis, as of when."""

    evidence_class: Literal["stated", "observed", "inferred", "curated"] = "curated"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    basis: str = ""
    citation_ids: list[str] = Field(default_factory=list)
    as_of: str = ""
    source_snapshot: str = ""
    display: bool = False


class Holder(BaseModel):
    kind: Literal["organisation", "crown", "public_body", "individual", "unknown"] = "unknown"
    org_id: str | None = None
    label: str = ""
    individual_proprietor: bool = False

    @model_validator(mode="after")
    def _redact_individuals(self) -> Holder:
        if self.kind == "individual":
            if not self.individual_proprietor:
                raise ValueError("individual holders must set individual_proprietor")
            if self.label != "Individual proprietor":
                raise ValueError("individual holders must use the redacted label")
            if self.org_id:
                raise ValueError("individual holders must not carry an organisation id")
        return self


class Instrument(BaseModel):
    kind: Literal["lease", "licence", "option", "vesting", "title", "deed", "unknown"] = (
        "unknown"
    )
    reference: str = ""
    citation_ids: list[str] = Field(default_factory=list)


class GeometryRef(BaseModel):
    source_id: str
    layer: str = ""
    feature_id: str = ""
    licence_lane: str = "open"
    display: bool = False


class Organisation(Evidence):
    id: str
    label: str
    aliases: list[str] = Field(default_factory=list)
    kind: Literal["company", "public_body", "charity", "trust", "crown", "other"] = "company"
    history_entity_id: str = ""
    company_number: str = ""
    jurisdiction: str = "England and Wales"
    incorporated: HistoricalDate | None = None
    company_status: Literal[
        "active", "dissolved", "liquidation", "administration", "unknown"
    ] = "unknown"
    sic_codes: list[str] = Field(default_factory=list)
    parent_id: str | None = None
    ultimate_parent_id: str | None = None
    review_status: Literal["draft", "reviewed"] = "draft"


class Asset(Evidence):
    id: str
    label: str
    asset_type: Literal[
        "mine_complex",
        "mine",
        "quarry",
        "processing_site",
        "licence_area",
        "land_parcel",
        "other",
    ] = "mine_complex"
    site_ids: list[str] = Field(default_factory=list)
    district_id: str = ""
    operator_id: str = ""
    unit_ids: list[str] = Field(default_factory=list)
    commodity_focus: list[str] = Field(default_factory=list)
    geometry_ref: GeometryRef | None = None
    review_status: Literal["draft", "reviewed"] = "draft"


class Right(Evidence):
    id: str
    asset_id: str
    right_kind: Literal[
        "crown_mines_royal",
        "mra_coal_vesting",
        "freehold_minerals",
        "lease",
        "option",
        "exploration_licence",
        "mining_licence",
        "coal_licence",
        "unknown",
    ]
    holder: Holder = Field(default_factory=Holder)
    grantor: Holder | None = None
    minerals: list[str] = Field(default_factory=list)
    mineral_scope: str = ""
    instrument: Instrument = Field(default_factory=Instrument)
    title_number: str = ""
    area_ha: float | None = None
    geometry_ref: GeometryRef | None = None
    valid_from: HistoricalDate | None = None
    valid_to: HistoricalDate | None = None
    tenure_basis: Literal[
        "registered_title",
        "unregistered_deed",
        "statutory_vesting",
        "licence",
        "option",
        "corporate_disclosure",
        "regulator_record",
        "unknown",
    ] = "unknown"
    registration_status: Literal["registered", "unregistered", "unknown"] = "unknown"
    personal_data: bool = False
    display_reason: str = ""
    note: str = ""

    @model_validator(mode="after")
    def _check_kind(self) -> Right:
        if self.right_kind == "crown_mines_royal" and not set(self.minerals) & {"AU", "AG"}:
            raise ValueError("Crown Mines Royal must name gold or silver")
        if self.right_kind == "mra_coal_vesting" and self.minerals != ["COAL"]:
            raise ValueError("MRA coal vesting must name COAL")
        if self.tenure_basis == "registered_title" and not self.title_number:
            raise ValueError("registered title needs a title_number")
        return self


class Permit(Evidence):
    id: str
    asset_id: str
    permit_kind: Literal[
        "environmental_permit",
        "mine_water_discharge",
        "abstraction",
        "planning_permission",
        "coal_licence",
        "other",
    ]
    regulator: str = ""
    permit_reference: str = ""
    holder: Holder = Field(default_factory=Holder)
    status: Literal["active", "surrendered", "expired", "unknown"] = "unknown"
    valid_from: HistoricalDate | None = None
    valid_to: HistoricalDate | None = None
    note: str = ""


class StatusEvent(Evidence):
    id: str
    asset_id: str
    site_ids: list[str] = Field(default_factory=list)
    dimension: Literal["operational", "regulatory", "use"]
    status: str
    status_detail: str = ""
    event_from: HistoricalDate
    event_to: HistoricalDate | None = None
    announced: str = ""
    evidence_rank: Literal[
        "statutory",
        "regulator",
        "operator_disclosure",
        "independent_site_list",
        "press",
    ] = "operator_disclosure"
    supersedes: list[str] = Field(default_factory=list)
    note: str = ""

    @model_validator(mode="after")
    def _check_status(self) -> StatusEvent:
        allowed = STATUS_BY_DIMENSION[self.dimension]
        if self.status not in allowed:
            raise ValueError(f"{self.status!r} is not valid for {self.dimension}")
        return self


class Filing(Evidence):
    id: str
    org_id: str = ""
    asset_ids: list[str] = Field(default_factory=list)
    source_id: str = ""
    filing_type: Literal[
        "annual_report", "technical_report", "rns", "charge", "psc", "insolvency", "other"
    ] = "other"
    external_id: str = ""
    title: str = ""
    filed_at: str = ""
    period_end: str = ""
    url: str = ""
    document_url: str = ""
    form_type: str = ""
    jurisdiction: str = "UK"
    citation_id: str = ""
    note: str = ""


class DisplayCopy(BaseModel):
    ownership: str = (
        "Mineral ownership in England and Wales is not a single register. "
        "This is a cited record, not a definitive ownership statement."
    )


class DisplayPolicy(BaseModel):
    allowed_evidence: list[str] = Field(
        default_factory=lambda: ["stated", "observed", "curated"]
    )
    fact_evidence: list[str] = Field(default_factory=lambda: ["stated", "observed"])
    asset_evidence: list[str] = Field(
        default_factory=lambda: ["stated", "observed", "curated"]
    )
    min_confidence: float = 0.9
    asset_min_confidence: float = 0.8
    require_tier_at_most: int = 2
    require_tier1_for: list[str] = Field(
        default_factory=lambda: ["crown_mines_royal", "mra_coal_vesting"]
    )
    allowed_right_kinds: list[str] = Field(default_factory=lambda: list(RIGHT_KINDS))
    forbid_basis_prefixes: list[str] = Field(default_factory=lambda: ["model", "rule"])
    forbid_individual_holders: bool = True
    require_as_of: bool = True
    freshness_days: dict[str, int] = Field(
        default_factory=lambda: {
            "statutory": 3650,
            "regulator": 730,
            "operator_disclosure": 365,
            "independent_site_list": 730,
            "press": 90,
            "curated": 730,
        }
    )
    allow_stale_display: bool = True
    notice: DisplayCopy = Field(default_factory=DisplayCopy)


class StatusRules(BaseModel):
    evidence_ranks: list[str] = Field(default_factory=lambda: list(EVIDENCE_RANKS))
    producing_requires: list[str] = Field(
        default_factory=lambda: ["statutory", "regulator", "operator_disclosure"]
    )
    conflict_status: str = "unknown"


class TenureConfig(BaseModel):
    citations: list[Citation] = Field(default_factory=list)
    organisations: list[Organisation] = Field(default_factory=list)
    assets: list[Asset] = Field(default_factory=list)
    rights: list[Right] = Field(default_factory=list)
    permits: list[Permit] = Field(default_factory=list)
    events: list[StatusEvent] = Field(default_factory=list)
    filings: list[Filing] = Field(default_factory=list)
    display: DisplayPolicy = Field(default_factory=DisplayPolicy)
    status_rules: StatusRules = Field(default_factory=StatusRules)
