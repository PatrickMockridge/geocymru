# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Deterministic site linking and thematic rules.

No fuzzy matching. A link must be explicit, resolve through a source record, or
match a unique normalised name within a district.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import polars as pl

from geocymru.history.models import SiteLink, ThemeRule
from geocymru.normalize.vocabulary import normalise_name


@dataclass
class SiteIndex:
    sites: dict[str, dict] = field(default_factory=dict)
    by_source: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    by_name_district: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    districts: dict[str, str] = field(default_factory=dict)
    commodities: dict[str, set[str]] = field(default_factory=dict)

    def district(self, site_id: str) -> str:
        return self.districts.get(site_id, "unassigned")

    def stated(self, site_id: str) -> set[str]:
        return self.commodities.get(site_id, set())


def build_index(
    sites: pl.DataFrame,
    site_sources: pl.DataFrame,
    site_districts: pl.DataFrame,
    site_commodities: pl.DataFrame,
) -> SiteIndex:
    index = SiteIndex()
    published = sites.filter(pl.col("is_published"))
    for row in published.to_dicts():
        index.sites[row["site_id"]] = row
        index.by_name_district.setdefault(
            (row["name_norm"], ""), []
        ).append(row["site_id"])
    for row in site_sources.to_dicts():
        key = (row["source_id"], row["source_record_id"])
        index.by_source.setdefault(key, []).append(row["site_id"])
    for row in site_districts.to_dicts():
        index.districts[row["site_id"]] = row["district_id"]
    # Rebuild the name index with the district now known.
    index.by_name_district.clear()
    for site_id, row in index.sites.items():
        key = (row["name_norm"], index.district(site_id))
        index.by_name_district.setdefault(key, []).append(site_id)
    for row in site_commodities.to_dicts():
        if row["evidence_class"] not in {"stated", "observed"}:
            continue
        index.commodities.setdefault(row["site_id"], set()).add(row["commodity"])
    return index


def resolve_link(link: SiteLink, index: SiteIndex) -> tuple[str | None, str]:
    if link.site:
        if link.site not in index.sites:
            return None, f"unknown site {link.site!r}"
        return link.site, ""
    if link.site_ref:
        key = (link.site_ref.source, link.site_ref.record)
        matches = sorted(set(index.by_source.get(key, [])))
        if not matches:
            return None, f"source record {key!r} did not resolve to a published site"
        if len(matches) > 1:
            return None, f"source record {key!r} resolves to multiple sites: {matches}"
        return matches[0], ""
    if link.name:
        needle = normalise_name(link.name)
        if link.district:
            matches = sorted(set(index.by_name_district.get((needle, link.district), [])))
            if not matches:
                return None, f"name {link.name!r} not found in district {link.district!r}"
        else:
            matches = sorted(
                {
                    site_id
                    for (name, _district), site_ids in index.by_name_district.items()
                    if name == needle
                    for site_id in site_ids
                }
            )
            if not matches:
                return None, f"name {link.name!r} not found"
        if len(matches) > 1:
            return None, f"name {link.name!r} is ambiguous: {matches}"
        return matches[0], ""
    return None, "site link has no site, site_ref or name"


def rule_matches(rule: ThemeRule, site_id: str, row: dict, index: SiteIndex) -> bool:
    if site_id in rule.exclude_site_ids:
        return False
    if rule.district_in and index.district(site_id) not in rule.district_in:
        return False
    if rule.site_types and row.get("site_type") not in rule.site_types:
        return False
    stated = index.stated(site_id)
    if rule.stated_commodity and rule.stated_commodity not in stated:
        return False
    if rule.stated_commodity_in and not (stated & set(rule.stated_commodity_in)):
        return False
    if rule.bbox is not None:
        lon, lat = row.get("lon"), row.get("lat")
        if lon is None or lat is None:
            return False
        min_lon, min_lat, max_lon, max_lat = rule.bbox
        if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
            return False
    return True
