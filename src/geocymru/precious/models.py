# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Typed configuration models for gold and silver prospectivity."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from geocymru.history.models import Citation


class OutputPrior(BaseModel):
    small_oz: float = 500.0
    medium_oz: float = 5000.0
    large_oz: float = 50000.0
    sigma: float = 1.6


class DepositModel(BaseModel):
    id: str
    name: str
    targets: list[str]
    primary_target: str | None = None
    associated: list[str] = Field(default_factory=list)
    host_periods: list[str] = Field(default_factory=list)
    host_lithologies: list[str] = Field(default_factory=list)
    host_gate: Literal["strict", "volcanic", "none"] = "strict"
    host_gate_distance_m: float = 5000.0
    depth_band: str = "unknown"
    criteria: dict[str, float]
    output_prior: OutputPrior = Field(default_factory=OutputPrior)
    citation_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _default_primary_target(self) -> DepositModel:
        if self.primary_target is None:
            self.primary_target = self.targets[0] if self.targets else None
        return self


class ProvinceSpec(BaseModel):
    id: str
    name: str
    district_ids: list[str]
    accounting_unit: str
    deposit_models: list[str]
    targets: list[str]
    theme_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    crown_interest: bool = True
    reporting_bias: str = "incomplete_records"
    citation_ids: list[str] = Field(default_factory=list)
    notes: str = ""


class LensSpec(BaseModel):
    id: str
    name: str
    model: str | None = None
    criteria_weights: dict[str, float] = Field(default_factory=dict)
    penalty: float = 0.0
    description: str = ""
    citation_ids: list[str] = Field(default_factory=list)


class ProductionEntry(BaseModel):
    id: str
    scope: Literal["accounting_unit", "province", "site"]
    accounting_unit: str
    province_id: str
    site_id: str | None = None
    commodity: Literal["AU", "AG"]
    ounces: float | None = None
    period_start: int | None = None
    period_end: int | None = None
    quality: Literal["recorded", "partial", "aggregate", "grade_based", "scenario"]
    estimate_kind: Literal[
        "recorded_total", "recorded_sample", "grade_based", "prior_only", "scenario"
    ]
    tonnes_low: float | None = None
    tonnes_high: float | None = None
    grade_low_g_t: float | None = None
    grade_mid_g_t: float | None = None
    grade_high_g_t: float | None = None
    grade_max_g_t: float | None = None
    source_variants: str = ""
    citation_ids: list[str] = Field(default_factory=list)
    note: str = ""


class BoundarySpec(BaseModel):
    type: Literal["wfd_op_catch", "wfd_wb_name", "site_envelope", "polygon"]
    name: str | None = None
    op_catch: str | None = None
    name_contains: list[str] = Field(default_factory=list)
    bbox: list[float] | None = None
    buffer_km: float = 0.0
    commodity: str | None = None
    polygon: list[list[float]] | None = None


class ReportingUnitSpec(BaseModel):
    id: str
    name: str
    parent_region: str
    commodity: Literal["AU", "AG"]
    deposit_model: str
    priority: int = 0
    boundary: BoundarySpec
    citation_ids: list[str] = Field(default_factory=list)
    notes: str = ""


class RegionSpec(BaseModel):
    id: str
    name: str
    citation_ids: list[str] = Field(default_factory=list)


class SurfaceIndicator(BaseModel):
    id: str
    province_id: str
    kind: str
    name: str
    lon: float
    lat: float
    description: str = ""
    confidence: float = 0.7
    citation_ids: list[str] = Field(default_factory=list)


class SizeClass(BaseModel):
    max_recorded_features: int
    q_prior_mean: float
    pi_prior_mean: float
    pi_concentration: float
    output_sigma: float


class ModelAssumptions(BaseModel):
    draws: int = 20000
    seed: int = 20261128
    interval: list[float] = Field(default_factory=lambda: [0.10, 0.90])
    min_prior_mean: float = 0.05
    max_prior_mean: float = 0.95


class Candidates(BaseModel):
    site_types: list[str] = Field(
        default_factory=lambda: ["mine_underground", "workings", "mineralisation"]
    )
    exclude_commodities: list[str] = Field(default_factory=list)
    pathfinder_commodities: list[str] = Field(default_factory=list)
    max_distance_to_province_km: float = 0.0


class Adjustments(BaseModel):
    cluster_sparsity_weight: float = 0.35
    crown_bias_weight: float = 0.20
    prior_only_penalty: float = 0.25
    size_bias: dict[str, float] = Field(default_factory=dict)


class Scenarios(BaseModel):
    low_multiplier: float = 0.75
    high_multiplier: float = 1.35


class Assumptions(BaseModel):
    model: ModelAssumptions = Field(default_factory=ModelAssumptions)
    candidates: Candidates = Field(default_factory=Candidates)
    size_classes: dict[str, SizeClass]
    adjustments: Adjustments = Field(default_factory=Adjustments)
    scenarios: Scenarios = Field(default_factory=Scenarios)
    reporting_bias_notes: dict[str, str] = Field(default_factory=dict)


class PreciousConfig(BaseModel):
    citations: list[Citation] = Field(default_factory=list)
    models: list[DepositModel] = Field(default_factory=list)
    provinces: list[ProvinceSpec] = Field(default_factory=list)
    lenses: list[LensSpec] = Field(default_factory=list)
    production: list[ProductionEntry] = Field(default_factory=list)
    indicators: list[SurfaceIndicator] = Field(default_factory=list)
    units: list[ReportingUnitSpec] = Field(default_factory=list)
    regions: list[RegionSpec] = Field(default_factory=list)
    assumptions: Assumptions
