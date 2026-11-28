# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Typed records exchanged between pipeline stages."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SourceRecord(BaseModel):
    """One record exactly as a source describes it, normalised to common fields."""

    source_id: str
    source_record_id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    site_type: str = "unknown"
    status: str = "unknown"
    commodities_raw: str = ""
    commodities: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    products_raw: str = ""
    period_raw: str = ""
    first_year: int | None = None
    last_year: int | None = None
    lat: float | None = None
    lon: float | None = None
    easting: float | None = None
    northing: float | None = None
    geom_wkt: str = ""
    region: str = ""
    county: str = ""
    geology_raw: str = ""
    geology_code: str = ""
    source_url: str = ""
    licence_lane: str = "open"
    payload_sha256: str = ""
    raw: dict[str, object] = Field(default_factory=dict)


class Site(BaseModel):
    """A deduplicated site assembled from one or more source records."""

    site_id: str
    canonical_name: str
    name_norm: str
    aliases: list[str] = Field(default_factory=list)
    site_type: str = "unknown"
    status: str = "unknown"
    commodities: list[str] = Field(default_factory=list)
    lat: float | None = None
    lon: float | None = None
    easting: float | None = None
    northing: float | None = None
    geom_wkt: str = ""
    first_year: int | None = None
    last_year: int | None = None
    region: str = ""
    county: str = ""
    geology_raw: str = ""
    geology_code: str = ""
    confidence: float = 0.0
    n_sources: int = 1
    licence_lane: str = "open"
    in_wales: bool = True
    is_published: bool = True


class SiteSource(BaseModel):
    site_id: str
    source_id: str
    source_record_id: str
    match_method: str
    match_score: float
    is_primary: bool
    licence_lane: str
