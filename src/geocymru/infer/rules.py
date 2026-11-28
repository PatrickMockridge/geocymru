# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Rule-based access, depth, mineral-system and commodity inference."""

from __future__ import annotations

from geocymru.infer.neighbours import Support

METAL_COMMODITIES = {"PB", "ZN", "CU", "AG", "AU", "FE", "MN", "BA", "AS", "SB", "NI"}


def access_type(
    site: dict,
    features: set[str],
    district_id: str,
    landform: str,
    slope: float | None,
    commodities: set[str],
    system_access_style: str = "",
) -> tuple[str, str, float]:
    site_type = site.get("site_type") or "unknown"
    has_adit = "adit" in features
    has_shaft = "shaft" in features
    if has_adit and has_shaft:
        return "mixed", "rule:access.nmrw_adit_shaft", 0.7
    if has_adit:
        return "adit_drainage", "rule:access.nmrw_adit", 0.75
    if has_shaft:
        return "shaft", "rule:access.nmrw_shaft", 0.8
    if "incline" in features:
        return "incline", "rule:access.nmrw_incline", 0.8

    name = (site.get("canonical_name") or "").casefold()
    if "adit" in name or "level" in name:
        return "adit_drainage", "rule:access.name_adit", 0.7
    if "shaft" in name:
        return "shaft", "rule:access.name_shaft", 0.7

    if site_type == "opencast":
        return "opencast", "rule:access.site_type", 0.85
    if site_type == "quarry":
        return "quarry_bench", "rule:access.site_type", 0.75
    if (
        site_type == "mine_underground"
        and (slope or 0) > 12
        and landform in {"hillslope", "spur", "lower_slope"}
        and district_id in {"central_wales", "dolgellau_gold_belt", "harlech_dome"}
    ):
        return "adit_drainage", "rule:access.terrain_adit", 0.6
    if site_type == "mine_underground" and (slope or 0) < 5 and landform == "plateau":
        return "shaft", "rule:access.terrain_shaft", 0.5
    if "COAL" in commodities and district_id in {
        "south_wales_coalfield", "pembrokeshire_anthracite"
    }:
        return "shaft_or_drift", "rule:access.coal_district", 0.55
    if (
        site_type == "mine_underground"
        and system_access_style in {"adit_or_shaft", "adit_or_opencast"}
    ):
        return "adit_or_shaft", "rule:access.model", 0.45
    return "unknown", "rule:access.unknown", 0.2


def depth_class(
    access: str, district_id: str, commodities: set[str]
) -> tuple[str, int | None, int | None, str, float]:
    if access in {"quarry_bench", "opencast"}:
        return "surface_0_30m", 0, 30, "rule:depth.surface", 0.7
    if access == "adit_drainage":
        return "shallow_0_100m", 0, 100, "rule:depth.adit", 0.55
    if access == "shaft":
        if "COAL" in commodities and district_id in {
            "south_wales_coalfield", "pembrokeshire_anthracite"
        }:
            return "deep_100_500m", 100, 500, "rule:depth.coal_shaft", 0.5
        return "moderate_30_300m", 30, 300, "rule:depth.shaft", 0.45
    if access == "shaft_or_drift":
        return "moderate_30_300m", 30, 300, "rule:depth.coal_access", 0.4
    if access == "mixed":
        return "unknown", 0, 300, "rule:depth.mixed", 0.3
    if access == "adit_or_shaft":
        return "unknown", 0, 300, "rule:depth.adit_or_shaft", 0.35
    return "unknown", None, None, "rule:depth.unknown", 0.2


def _host_matches(system: dict, host: dict) -> bool:
    period = (host.get("period") or "").casefold()
    lithology = (host.get("lithology") or "").casefold()
    period_ok = any(value.casefold() in period for value in system.get("host_periods", []))
    lithology_ok = any(
        value.casefold() in lithology for value in system.get("host_lithologies", [])
    )
    return period_ok or lithology_ok


def match_system(
    site: dict,
    host: dict,
    commodities: set[str],
    district_system: str | None,
    systems: dict[str, dict],
) -> tuple[str, str, float]:
    if district_system and district_system in systems:
        system = systems[district_system]
        overlap = commodities & set(system.get("commodities", []))
        if overlap:
            confidence = 0.7 if _host_matches(system, host) else 0.55
            return district_system, f"model:{district_system}", confidence
        if commodities:
            # Commodities disagree with the district model: keep a low-confidence
            # generic style and let the conflict report surface it.
            return "generic_metal_veins", "rule:style.conflict", 0.3
        return district_system, f"model:{district_system}", 0.45

    if "COAL" in commodities:
        return "generic_coal", "rule:style.coal", 0.5
    site_type = site.get("site_type") or "unknown"
    if site_type == "quarry":
        if "SLATE" in commodities:
            return "slate_quarry", "rule:style.slate", 0.6
        return "generic_quarry", "rule:style.quarry", 0.5
    if commodities & METAL_COMMODITIES:
        return "generic_metal_veins", "rule:style.metal", 0.35
    return "unknown", "rule:style.unknown", 0.2


def infer_commodities(
    site: dict,
    host: dict,
    district_system: str | None,
    systems: dict[str, dict],
    stated: set[str],
    support: list[Support] | None = None,
) -> list[dict]:
    if stated:
        return []
    site_type = site.get("site_type") or "unknown"
    lithology = (host.get("lithology") or "").casefold()
    period = (host.get("period") or "").casefold()
    rows: list[dict] = []

    def add(commodity: str, confidence: float, basis: str) -> None:
        rows.append(
            {
                "commodity": commodity,
                "role": "primary" if len(rows) == 0 else "associated",
                "basis": basis,
                "confidence": confidence,
            }
        )

    if "coal" in lithology or "coal measures" in period:
        add("COAL", 0.7, "rule:commodity.coal_measures")
        return rows
    if site_type == "quarry":
        if "slate" in lithology or district_system == "slate_quarry":
            add("SLATE", 0.7, "rule:commodity.slate_lithology")
        elif "limestone" in lithology:
            add("STONE", 0.65, "rule:commodity.limestone")
        else:
            add("STONE", 0.55, "rule:commodity.quarry")
        return rows

    if support and site_type in {
        "mine_underground", "workings", "mineralisation", "unknown"
    }:
        return [
            {
                "commodity": item.commodity,
                "role": item.role,
                "basis": item.basis,
                "confidence": item.confidence,
            }
            for item in support
        ]

    if site_type in {"mine_underground", "workings", "mineralisation", "unknown"} and (
        district_system in systems
    ):
        system = systems[district_system]
        metals = [value for value in system.get("commodities", []) if value in METAL_COMMODITIES]
        confidence = 0.5 if site_type == "mine_underground" else 0.45
        if site_type == "unknown":
            confidence = 0.35
        for commodity in metals[:2]:
            add(commodity, confidence, f"rule:commodity.district:{district_system}")
    return rows
