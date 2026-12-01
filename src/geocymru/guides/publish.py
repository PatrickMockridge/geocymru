# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Publish authored guides as complete, canonical map states."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import orjson
import yaml

from geocymru.guides.config import (
    GUIDES_DIR,
    default_layers,
    expand_state,
    load_guide_specs,
)
from geocymru.guides.models import GuideConfigError, GuideSpec
from geocymru.guides.parse import iter_links, parse_body
from geocymru.guides.validate import (
    ReferenceSets,
    SiteRow,
    theme_slug,
    unit_id,
    validate_specs,
)
from geocymru.settings import CONFIG_DIR, WEB_DATA_DIR


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        orjson.dumps(payload, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS)
    )


def _has_table(con: duckdb.DuckDBPyConnection, name: str) -> bool:
    row = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
        [name],
    ).fetchone()
    return bool(row and row[0])


def _rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict[str, Any]]:
    cursor = con.execute(sql)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=False)) for row in cursor.fetchall()]


def _codes(value: object) -> tuple[str, ...]:
    if isinstance(value, (list, tuple)):
        return tuple(str(item) for item in value if str(item))
    return tuple(item for item in str(value or "").split(";") if item)


def _theme_rows(con: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    if not _has_table(con, "history_nodes"):
        raise GuideConfigError("run `geocymru history` before `geocymru publish`")
    return _rows(con, "SELECT * FROM history_nodes WHERE kind = 'theme' ORDER BY node_id")


def _reference_sets(con: duckdb.DuckDBPyConnection) -> ReferenceSets:
    if not _has_table(con, "sites"):
        raise GuideConfigError("run `geocymru build` before `geocymru publish`")
    refs = ReferenceSets()
    districts_path = CONFIG_DIR.parent / "reference" / "districts.yaml"
    if districts_path.exists():
        payload = yaml.safe_load(districts_path.read_text(encoding="utf-8"))
        for district in payload.get("districts", []):
            if isinstance(district, dict) and district.get("id"):
                refs.districts.add(str(district["id"]))
    else:
        raise GuideConfigError("reference/districts.yaml is missing")

    site_rows = _rows(
        con,
        """SELECT s.site_id, s.canonical_name, s.site_type, s.commodities,
                  s.n_sources, s.confidence, s.first_year, s.last_year,
                  d.district_id
           FROM sites s
           LEFT JOIN site_districts d USING (site_id)
           WHERE s.is_published
           ORDER BY s.site_id""",
    )
    sources: dict[str, list[str]] = {}
    if _has_table(con, "site_sources"):
        for row in _rows(con, "SELECT site_id, source_id FROM site_sources"):
            sources.setdefault(str(row["site_id"]), []).append(str(row["source_id"]))
    for row in site_rows:
        site_id = str(row["site_id"])
        district = str(row.get("district_id") or "unassigned")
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

    if _has_table(con, "precious_reporting_units"):
        for row in _rows(con, "SELECT unit_id FROM precious_reporting_units"):
            refs.units.add(unit_id(str(row["unit_id"])))
    if _has_table(con, "precious_watercourses"):
        for row in _rows(con, "SELECT DISTINCT wbid FROM precious_watercourses"):
            if row.get("wbid"):
                refs.reaches.add(str(row["wbid"]))

    for row in _theme_rows(con):
        slug = theme_slug(str(row["node_id"]))
        refs.themes[slug] = str(row["node_id"])
        refs.theme_meta[slug] = row
        refs.theme_citations[slug] = list(_codes(row.get("citation_ids")))
        refs.stops.setdefault(slug, set())
    if _has_table(con, "history_stops"):
        for row in _rows(con, "SELECT theme_id, stop_index FROM history_stops"):
            refs.stops.setdefault(theme_slug(str(row["theme_id"])), set()).add(
                int(row["stop_index"])
            )
    if not _has_table(con, "history_citations"):
        raise GuideConfigError("run `geocymru history` before `geocymru publish`")
    for row in _rows(con, "SELECT * FROM history_citations"):
        citation_id = str(row["citation_id"])
        refs.citations[citation_id] = row
        refs.citation_rows[citation_id] = row
    for row in _rows(con, "SELECT node_id FROM history_nodes"):
        refs.entities.add(str(row["node_id"]))
    if _has_table(con, "tenure_organisations"):
        for row in _rows(con, "SELECT id FROM tenure_organisations"):
            refs.orgs.add(str(row["id"]))
    if _has_table(con, "tenure_assets"):
        for row in _rows(con, "SELECT id FROM tenure_assets"):
            refs.assets.add(str(row["id"]))
    return refs


def _period(spec: GuideSpec, theme: dict[str, Any]) -> dict[str, Any]:
    if spec.period is not None:
        return dict(spec.period)
    return {
        "display": str(theme.get("date_display") or ""),
        "start_year": theme.get("date_start"),
        "end_year": theme.get("date_end"),
    }


def _image(theme: dict[str, Any]) -> dict[str, str]:
    return {
        "url": str(theme.get("image_url") or ""),
        "page_url": str(theme.get("image_page_url") or ""),
        "title": str(theme.get("image_title") or ""),
        "licence": str(theme.get("image_licence") or ""),
        "licence_url": str(theme.get("image_licence_url") or ""),
        "attribution": str(theme.get("image_attribution") or ""),
    }


def _citation_ids(
    spec: GuideSpec,
    theme: dict[str, Any],
    blocks_by_section: dict[str, list[dict[str, Any]]],
) -> list[str]:
    ids: set[str] = set(spec.citation_ids)
    ids.update(_codes(theme.get("citation_ids")))
    for section in spec.sections:
        ids.update(section.citation_ids)
        for link in iter_links(blocks_by_section.get(section.id, [])):
            if link.get("kind") == "citation":
                ids.add(str(link["id"]))
    return sorted(ids)


def _documents(
    specs: Iterable[GuideSpec],
    refs: ReferenceSets,
    layers: list[str],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    index_rows: list[dict[str, Any]] = []
    details: dict[str, dict[str, Any]] = {}
    total_sections = 0
    total_links = 0
    for spec in specs:
        theme = refs.theme_meta[theme_slug(spec.theme)]
        states = {
            state_id: {
                "label": state.label,
                "model": expand_state(spec, state, layers),
            }
            for state_id, state in spec.states.items()
        }
        blocks_by_section: dict[str, list[dict[str, Any]]] = {
            section.id: parse_body(section.body) for section in spec.sections
        }
        sections = [
            {
                "id": section.id,
                "title": section.title,
                "state_id": section.state,
                "citation_ids": section.citation_ids,
                "blocks": blocks_by_section[section.id],
            }
            for section in spec.sections
        ]
        links = sum(
            sum(1 for _ in iter_links(blocks)) for blocks in blocks_by_section.values()
        )
        citation_ids = _citation_ids(spec, theme, blocks_by_section)
        citations = [
            refs.citation_rows[citation_id]
            for citation_id in citation_ids
            if citation_id in refs.citation_rows
        ]
        period = _period(spec, theme)
        subject = spec.subject or str(theme.get("theme_subject") or "")
        region = spec.region or str(theme.get("region") or "")
        detail = {
            "slug": spec.slug,
            "title": spec.title.strip(),
            "subtitle": spec.subtitle.strip(),
            "summary": spec.summary.strip(),
            "subject": subject,
            "region": region,
            "period": period,
            "theme": {
                "id": str(theme["node_id"]),
                "slug": theme_slug(str(theme["node_id"])),
                "label": str(theme.get("label") or ""),
                "image": _image(theme),
            },
            "citation_ids": citation_ids,
            "start_state": states[spec.start_state]["model"],
            "states": states,
            "sections": sections,
            "citations": citations,
            "licence": spec.licence,
            "attribution": spec.attribution,
        }
        details[spec.slug] = detail
        index_rows.append(
            {
                "slug": spec.slug,
                "title": spec.title.strip(),
                "subtitle": spec.subtitle.strip(),
                "summary": spec.summary.strip(),
                "group": spec.group,
                "subject": subject,
                "region": region,
                "period": period,
                "theme_slug": theme_slug(spec.theme),
                "citation_ids": citation_ids,
                "start_state": states[spec.start_state]["model"],
                "section_count": len(sections),
                "state_count": len(states),
                "link_count": links,
                "licence": spec.licence,
                "attribution": spec.attribution,
            }
        )
        total_sections += len(sections)
        total_links += links
    index = {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "counts": {
            "guides": len(index_rows),
            "sections": total_sections,
            "links": total_links,
        },
        "guides": index_rows,
    }
    return index, details


def publish_guides(
    con: duckdb.DuckDBPyConnection,
    files: list[str],
    directory: Path = GUIDES_DIR,
) -> dict[str, int]:
    """Validate and publish every authored guide; returns counts for the manifest."""
    specs = load_guide_specs(directory)
    if not specs:
        return {}
    refs = _reference_sets(con)
    layers = default_layers()
    errors = validate_specs(specs, refs, layers)
    if errors:
        raise GuideConfigError("\n".join(errors[:50]))
    index, details = _documents(specs, refs, layers)
    root = WEB_DATA_DIR / "guides"
    _write_json(root / "index.json", index)
    files.append("guides/index.json")
    for slug, detail in sorted(details.items()):
        _write_json(root / f"{slug}.json", detail)
        files.append(f"guides/{slug}.json")
    expected = {"index.json", *(f"{slug}.json" for slug in details)}
    for path in root.glob("*.json"):
        if path.name not in expected:
            path.unlink()
    return {
        "guides": int(index["counts"]["guides"]),
        "guide_sections": int(index["counts"]["sections"]),
        "guide_links": int(index["counts"]["links"]),
    }
