# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Post-publication checks for authored guides."""

from __future__ import annotations

import json
from pathlib import Path

import polars as pl
import yaml

from geocymru.guides.config import expand_state, load_guide_specs
from geocymru.guides.models import GuideConfigError
from geocymru.guides.validate import (
    ReferenceSets,
    SiteRow,
    theme_slug,
    unit_id,
    validate_specs,
)
from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR, WEB_DATA_DIR


def _frame(name: str, columns: list[str] | None = None) -> pl.DataFrame | None:
    path = NORMALIZED_DIR / f"{name}.parquet"
    return pl.read_parquet(path, columns=columns) if path.exists() else None


def _codes(value: object) -> tuple[str, ...]:
    if isinstance(value, (list, tuple)):
        return tuple(str(item) for item in value if str(item))
    return tuple(item for item in str(value or "").split(";") if item)


def _references() -> tuple[ReferenceSets | None, list[str]]:
    errors: list[str] = []
    sites = _frame("sites")
    districts = _frame("site_districts")
    if sites is None:
        return None, ["guides: sites.parquet is missing"]
    sources: dict[str, list[str]] = {}
    source_frame = _frame("site_sources")
    if source_frame is not None:
        for row in source_frame.iter_rows(named=True):
            sources.setdefault(str(row["site_id"]), []).append(str(row["source_id"]))
    district_by_site: dict[str, str] = {}
    if districts is not None:
        for row in districts.iter_rows(named=True):
            district_by_site[str(row["site_id"])] = str(row["district_id"])

    refs = ReferenceSets()
    districts_path = CONFIG_DIR.parent / "reference" / "districts.yaml"
    if not districts_path.exists():
        return None, ["guides: reference/districts.yaml is missing"]
    payload = yaml.safe_load(districts_path.read_text(encoding="utf-8"))
    for district in payload.get("districts", []):
        if isinstance(district, dict) and district.get("id"):
            refs.districts.add(str(district["id"]))
    refs.districts.add("unassigned")
    for row in sites.filter(pl.col("is_published")).iter_rows(named=True):
        site_id = str(row["site_id"])
        district = district_by_site.get(site_id, "unassigned")
        refs.districts.add(district)
        refs.sites[site_id] = SiteRow(
            site_id=site_id,
            name=str(row.get("canonical_name") or site_id),
            site_type=str(row.get("site_type") or "unknown"),
            commodities=_codes(row.get("commodities")),
            district_id=district,
            sources=tuple(sources.get(site_id, [])),
            n_sources=int(row.get("n_sources") or 1),
            confidence=float(row.get("confidence") or 0.0),
            first_year=int(row.get("first_year") or 0),
            last_year=int(row.get("last_year") or 9999),
        )

    units = _frame("precious_reporting_units")
    if units is not None:
        for row in units.iter_rows(named=True):
            refs.units.add(unit_id(str(row["unit_id"])))
    reaches = _frame("precious_watercourses", ["wbid"])
    if reaches is not None:
        for wbid in reaches.get_column("wbid").unique().to_list():
            if wbid:
                refs.reaches.add(str(wbid))

    nodes = _frame("history_nodes")
    if nodes is None:
        return None, ["guides: history_nodes.parquet is missing"]
    for row in nodes.filter(pl.col("kind") == "theme").iter_rows(named=True):
        slug = theme_slug(str(row["node_id"]))
        refs.themes[slug] = str(row["node_id"])
        refs.theme_meta[slug] = row
        refs.theme_citations[slug] = list(_codes(row.get("citation_ids")))
        refs.stops.setdefault(slug, set())
    for row in nodes.iter_rows(named=True):
        refs.entities.add(str(row["node_id"]))

    stops = _frame("history_stops")
    if stops is not None:
        for row in stops.iter_rows(named=True):
            refs.stops.setdefault(theme_slug(str(row["theme_id"])), set()).add(
                int(row["stop_index"])
            )
    citations = _frame("history_citations")
    if citations is None:
        return None, ["guides: history_citations.parquet is missing"]
    for row in citations.iter_rows(named=True):
        citation_id = str(row["citation_id"])
        refs.citations[citation_id] = row
        refs.citation_rows[citation_id] = row

    orgs = _frame("tenure_organisations")
    if orgs is not None:
        for row in orgs.iter_rows(named=True):
            refs.orgs.add(str(row["id"]))
    assets = _frame("tenure_assets")
    if assets is not None:
        for row in assets.iter_rows(named=True):
            refs.assets.add(str(row["id"]))
    return refs, errors


def _load_json(path: Path) -> object | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def run_guide_checks() -> list[str]:
    specs = load_guide_specs()
    if not specs:
        return []
    refs, errors = _references()
    if refs is None:
        return errors
    try:
        errors.extend(validate_specs(specs, refs))
    except GuideConfigError as exc:
        return [str(exc)]

    root = WEB_DATA_DIR / "guides"
    index = _load_json(root / "index.json")
    if not isinstance(index, dict):
        return [*errors, "guides: index.json is missing or malformed"]
    rows = index.get("guides")
    if not isinstance(rows, list):
        return [*errors, "guides: index.json has no guides"]
    by_slug = {
        str(row.get("slug")): row
        for row in rows
        if isinstance(row, dict) and row.get("slug")
    }
    index_slugs = set(by_slug)
    spec_slugs = {spec.slug for spec in specs}
    if index_slugs != spec_slugs:
        errors.append(
            "guides: index slugs do not match config: "
            f"{sorted(index_slugs)} != {sorted(spec_slugs)}"
        )
    for spec in specs:
        row = by_slug.get(spec.slug)
        if isinstance(row, dict):
            if row.get("group") != spec.group:
                errors.append(
                    f"guides: {spec.slug} index group is stale; "
                    "run `geocymru publish`"
                )
            if spec.start_state in spec.states:
                expected_start = expand_state(spec, spec.states[spec.start_state])
                if row.get("start_state") != expected_start:
                    errors.append(
                        f"guides: {spec.slug} index start_state is stale; "
                        "run `geocymru publish`"
                    )
        detail_path = root / f"{spec.slug}.json"
        detail = _load_json(detail_path)
        if not isinstance(detail, dict):
            errors.append(f"guides: {spec.slug}.json is missing or malformed")
            continue
        if detail.get("slug") != spec.slug:
            errors.append(f"guides: {spec.slug}.json has the wrong slug")
        states = detail.get("states")
        if not isinstance(states, dict):
            errors.append(f"guides: {spec.slug}.json has no states")
            continue
        for state_id, state in spec.states.items():
            published = states.get(state_id)
            if not isinstance(published, dict):
                errors.append(f"guides: {spec.slug}/{state_id} is not published")
                continue
            expected = expand_state(spec, state)
            if published.get("model") != expected:
                errors.append(
                    f"guides: {spec.slug}/{state_id} is stale; run `geocymru publish`"
                )
        sections = detail.get("sections")
        published_ids = {
            str(section.get("id"))
            for section in sections
            if isinstance(section, dict) and section.get("id")
        } if isinstance(sections, list) else set()
        expected_ids = {section.id for section in spec.sections}
        if published_ids != expected_ids:
            errors.append(f"guides: {spec.slug} section ids are stale")
    return errors[:50]
