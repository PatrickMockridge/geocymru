# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Typed configuration for the site-structure and association model."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from geocymru.infer.exposure import EXPOSURE_WEIGHTS
from geocymru.normalize.vocabulary import COMMODITY_WORDS, SITE_TYPES

CONFIDENCE_CAP = 0.85


class ClusterWeights(BaseModel):
    base: float = 0.15
    per_anchor: float = 0.03
    anchor_cap: int = 6
    linearity: float = 0.20
    fault_alignment: float = 0.20
    probe_fraction: float = 0.10

    @model_validator(mode="after")
    def _non_negative(self) -> ClusterWeights:
        if any(
            value < 0
            for value in (
                self.base,
                self.per_anchor,
                self.linearity,
                self.fault_alignment,
                self.probe_fraction,
            )
        ):
            raise ValueError("cluster weights must be non-negative")
        if self.anchor_cap < 1:
            raise ValueError("anchor_cap must be at least 1")
        return self


class ClusterSpec(BaseModel):
    link_radius_m: float = 2000
    max_span_m: float = 8000
    min_anchors: int = 3
    trend_min_anchors: int = 4
    trend_min_linearity: float = 0.60
    fault_search_m: float = 2000
    valley_bias_threshold: float = 0.60
    weights: ClusterWeights = Field(default_factory=ClusterWeights)
    trend_weights: ClusterWeights = Field(
        default_factory=lambda: ClusterWeights(per_anchor=0.03, fault_alignment=0.15)
    )
    sensitivity_link_m: list[float] = Field(default_factory=lambda: [1000, 2000, 3000])

    @model_validator(mode="after")
    def _sane(self) -> ClusterSpec:
        if self.link_radius_m <= 0 or self.max_span_m < self.link_radius_m:
            raise ValueError("require 0 < link_radius_m <= max_span_m")
        if self.min_anchors < 3:
            raise ValueError("min_anchors must be at least 3")
        if self.trend_min_anchors < self.min_anchors:
            raise ValueError("trend_min_anchors must be at least min_anchors")
        if not 0.0 <= self.trend_min_linearity <= 1.0:
            raise ValueError("trend_min_linearity must be in [0, 1]")
        if not 0.0 <= self.valley_bias_threshold <= 1.0:
            raise ValueError("valley_bias_threshold must be in [0, 1]")
        if not self.sensitivity_link_m:
            raise ValueError("sensitivity_link_m must not be empty")
        return self


class AssociationSpec(BaseModel):
    indicator_search_m: float = 2000
    distance_penalty: float = 0.15

    @model_validator(mode="after")
    def _sane(self) -> AssociationSpec:
        if self.indicator_search_m <= 0:
            raise ValueError("indicator_search_m must be positive")
        if not 0.0 <= self.distance_penalty < 1.0:
            raise ValueError("distance_penalty must be in [0, 1)")
        return self


class AssociationRule(BaseModel):
    id: str
    label: str
    mine_commodities: list[str] = Field(default_factory=list)
    probe_site_types: list[str] = Field(default_factory=list)
    probe_commodities: list[str] = Field(default_factory=list)
    probe_lithologies: list[str] = Field(default_factory=list)
    probe_host_classes: list[str] = Field(default_factory=list)
    same_unit: bool = False
    requires_indicator: list[str] = Field(default_factory=list)
    max_distance_m: float
    confidence: float
    basis: str
    citation_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _sane(self) -> AssociationRule:
        if not self.id or not self.label or not self.basis:
            raise ValueError("association rule needs id, label and basis")
        if not self.mine_commodities:
            raise ValueError(f"{self.id}: mine_commodities must not be empty")
        if not self.probe_site_types:
            raise ValueError(f"{self.id}: probe_site_types must not be empty")
        if self.max_distance_m <= 0:
            raise ValueError(f"{self.id}: max_distance_m must be positive")
        if not 0.0 < self.confidence <= CONFIDENCE_CAP:
            raise ValueError(f"{self.id}: confidence must be in (0, {CONFIDENCE_CAP}]")
        return self


class StructureConfig(BaseModel):
    clusters: ClusterSpec = Field(default_factory=ClusterSpec)
    associations: AssociationSpec = Field(default_factory=AssociationSpec)
    rules: list[AssociationRule] = Field(default_factory=list)


def validate_structure_config(
    config: StructureConfig, *, indicator_kinds: set[str] | None = None
) -> list[str]:
    """Return human-readable configuration errors, empty when valid."""
    errors: list[str] = []
    ids = [rule.id for rule in config.rules]
    if len(ids) != len(set(ids)):
        errors.append("duplicate association rule ids")
    known_site_types = set(SITE_TYPES) | {"quarry"}
    known_host_classes = set(EXPOSURE_WEIGHTS)
    known_commodities = set(COMMODITY_WORDS.values())
    for rule in config.rules:
        for commodity in rule.mine_commodities + rule.probe_commodities:
            if commodity not in known_commodities:
                errors.append(f"{rule.id}: unknown commodity {commodity!r}")
        for site_type in rule.probe_site_types:
            if site_type not in known_site_types:
                errors.append(f"{rule.id}: unknown probe site type {site_type!r}")
        for host_class in rule.probe_host_classes:
            if host_class not in known_host_classes:
                errors.append(f"{rule.id}: unknown host class {host_class!r}")
        if indicator_kinds is not None:
            for kind in rule.requires_indicator:
                if kind not in indicator_kinds:
                    errors.append(f"{rule.id}: unknown surface indicator {kind!r}")
    return errors
