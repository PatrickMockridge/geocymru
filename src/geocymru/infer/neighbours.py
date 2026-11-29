# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Infer unresolved commodities from nearby sites and the prevailing geology.

Candidates are sites with stated or observed commodities only; inferred rows are
never fed back in, so repeated builds do not amplify themselves. The rule is
deterministic: fixed radius, fixed weights, fixed thresholds.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

MINE_TYPES = {"mine_underground", "workings", "mineralisation", "unknown"}
QUARRY_TYPES = {"quarry", "opencast"}
QUARRY_ALLOWED = {"SLATE", "STONE", "SAND_GRAVEL", "CALCITE"}
COALFIELDS = {"south_wales_coalfield", "pembrokeshire_anthracite"}


@dataclass
class Candidate:
    easting: float
    northing: float
    site_type: str
    district_id: str
    host_period: str
    host_lithology: str
    commodities: set[str]


@dataclass
class Support:
    commodity: str
    role: str
    basis: str
    confidence: float


def _host_match(host: dict, candidate: Candidate) -> bool:
    period = (host.get("period") or "").casefold()
    lithology = (host.get("lithology") or "").casefold()
    if not period and not lithology:
        return False
    return bool(
        (period and period in candidate.host_period.casefold())
        or (lithology and lithology in candidate.host_lithology.casefold())
    )


def _domain_ok(target_type: str, candidate_type: str) -> bool:
    if target_type in QUARRY_TYPES:
        return candidate_type in QUARRY_TYPES
    return candidate_type in MINE_TYPES


class NeighbourIndex:
    def __init__(
        self,
        sites: list[dict],
        commodities_by_site: dict[str, set[str]],
        geology_by_site: dict[str, dict],
        districts_by_site: dict[str, dict],
        trends_by_site: dict[str, dict] | None = None,
    ):
        self.trends = trends_by_site or {}
        self.candidates: list[Candidate] = []
        for site in sites:
            site_id = site["site_id"]
            codes = commodities_by_site.get(site_id, set())
            east, north = site.get("easting"), site.get("northing")
            if not codes or east is None or north is None:
                continue
            host = geology_by_site.get(site_id, {})
            district = districts_by_site.get(site_id, {})
            self.candidates.append(
                Candidate(
                    easting=float(east),
                    northing=float(north),
                    site_type=site.get("site_type") or "unknown",
                    district_id=district.get("district_id") or "",
                    host_period=host.get("period") or "",
                    host_lithology=host.get("lithology") or "",
                    commodities=set(codes),
                )
            )

    def _near(
        self, site: dict, site_type: str, district_id: str, radius_m: float
    ) -> list[tuple[float, Candidate, bool, float]]:
        east, north = site.get("easting"), site.get("northing")
        if east is None or north is None:
            return []
        trend = self._trend(site.get("site_id") or "")
        found = []
        for candidate in self.candidates:
            if not _domain_ok(site_type, candidate.site_type):
                continue
            distance = math.hypot(
                candidate.easting - float(east), candidate.northing - float(north)
            )
            if distance <= radius_m:
                same_district = bool(district_id) and candidate.district_id == district_id
                bonus = 1.0
                if trend is not None:
                    bearing = math.degrees(
                        math.atan2(
                            candidate.easting - float(east),
                            candidate.northing - float(north),
                        )
                    ) % 180
                    delta = abs(bearing - float(trend["strike_deg"]))
                    delta = min(delta, 180 - delta)
                    alignment = max(0.0, math.cos(math.radians(2 * delta)))
                    bonus = 1.0 + 0.25 * alignment * float(trend["confidence"])
                found.append((distance, candidate, same_district, bonus))
        return found

    def _trend(self, site_id: str) -> dict | None:
        trend = self.trends.get(site_id)
        if (
            trend is None
            or trend.get("strike_deg") is None
            or float(trend.get("confidence") or 0.0) < 0.5
        ):
            return None
        return trend

    def support(
        self,
        site: dict,
        site_type: str,
        district_id: str,
        host: dict,
        district_system: str | None,
    ) -> list[Support]:
        radius_km = 2
        nearby = self._near(site, site_type, district_id, 2000)
        if len(nearby) < 3:
            radius_km = 3
            nearby = self._near(site, site_type, district_id, 3000)
        if len(nearby) < 3:
            return []

        weights: dict[str, float] = {}
        counts: dict[str, int] = {}
        total_weight = 0.0
        host_any = False
        trend = self._trend(site.get("site_id") or "")
        for _distance, candidate, same_district, trend_bonus in nearby:
            match = _host_match(host, candidate)
            host_any = host_any or match
            weight = 1.0 if match else 0.5
            if not same_district:
                weight *= 0.8
            weight *= trend_bonus
            total_weight += weight
            for commodity in candidate.commodities:
                weights[commodity] = weights.get(commodity, 0.0) + weight
                counts[commodity] = counts.get(commodity, 0) + 1

        if total_weight < 2.0:
            return []

        shares = {commodity: weight / total_weight for commodity, weight in weights.items()}
        ordered = sorted(shares, key=lambda commodity: shares[commodity], reverse=True)
        if site_type in QUARRY_TYPES:
            ordered = [commodity for commodity in ordered if commodity in QUARRY_ALLOWED]
        if not ordered:
            return []
        if district_system in COALFIELDS and "COAL" in ordered:
            ordered.remove("COAL")
            ordered.insert(0, "COAL")

        primary = next((c for c in ordered if shares[c] >= 0.5), None)
        if primary is None:
            primary = next((c for c in ordered if shares[c] >= 0.4), None)
        if primary is None:
            return []

        selected = [primary]
        for commodity in ordered:
            if commodity == primary:
                continue
            if shares[commodity] >= 0.35 and counts[commodity] >= 2:
                selected.append(commodity)
            if len(selected) == 2:
                break

        results = []
        trend_suffix = f";trend={trend['cluster_id']}" if trend is not None else ""
        for index, commodity in enumerate(selected):
            confidence = min(0.55, 0.30 + 0.05 * counts[commodity])
            if not host_any:
                confidence *= 0.8
            results.append(
                Support(
                    commodity=commodity,
                    role="primary" if index == 0 else "associated",
                    basis=(
                        f"rule:commodity.neighbour_{radius_km}km:"
                        f"{district_id or 'unassigned'};support={counts[commodity]}"
                        f"{trend_suffix}"
                    ),
                    confidence=round(confidence, 2),
                )
            )
        return results
