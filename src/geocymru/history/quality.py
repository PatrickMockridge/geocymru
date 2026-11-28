# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Shared source-quality ordering and audit helpers for the history graph."""

from __future__ import annotations

from dataclasses import dataclass

from geocymru.history.models import Citation, HistoryConfig

SCOPE_ORDER = {"national": 0, "regional": 1, "site": 2}
TIER_HEADINGS = {
    1: "Foundational sources",
    2: "Specialist studies",
    3: "General reference",
}
CITATION_ORDER_SQL = (
    "tier ASC, "
    "CASE scope WHEN 'national' THEN 0 WHEN 'regional' THEN 1 "
    "WHEN 'site' THEN 2 ELSE 3 END ASC, "
    "year ASC NULLS LAST, citation_id ASC"
)


def citation_sort_key(citation: Citation) -> tuple[int, int, int, str]:
    year = citation.year if citation.year is not None else 9999
    return (citation.tier, SCOPE_ORDER[citation.scope], year, citation.id)


def sort_citation_ids(ids: list[str], by_id: dict[str, Citation]) -> list[str]:
    return sorted(
        ids,
        key=lambda citation_id: (
            citation_sort_key(by_id[citation_id])
            if citation_id in by_id
            else (99, 99, 9999, citation_id)
        ),
    )


def citation_summary(ids: list[str], by_id: dict[str, Citation]) -> dict:
    known = [by_id[citation_id] for citation_id in ids if citation_id in by_id]
    return {
        "n_citations": len(known),
        "n_tier1": sum(1 for citation in known if citation.tier == 1),
        "n_tier2": sum(1 for citation in known if citation.tier == 2),
        "n_tier3": sum(1 for citation in known if citation.tier == 3),
        "has_tier1": any(citation.tier == 1 for citation in known),
        "has_tier12": any(citation.tier in (1, 2) for citation in known),
        "has_broad_tier1": any(
            citation.tier == 1 and citation.scope in ("national", "regional")
            for citation in known
        ),
    }


@dataclass(frozen=True)
class QualityRow:
    row_type: str
    row_id: str
    label: str
    citation_ids: tuple[str, ...]
    n_citations: int
    n_tier1: int
    n_tier2: int
    n_tier3: int
    has_tier1: bool
    has_tier12: bool
    has_broad_tier1: bool
    status: str

    def as_dict(self) -> dict:
        return {
            "row_type": self.row_type,
            "row_id": self.row_id,
            "label": self.label,
            "citation_ids": list(self.citation_ids),
            "n_citations": self.n_citations,
            "n_tier1": self.n_tier1,
            "n_tier2": self.n_tier2,
            "n_tier3": self.n_tier3,
            "has_tier1": self.has_tier1,
            "has_tier12": self.has_tier12,
            "has_broad_tier1": self.has_broad_tier1,
            "status": self.status,
        }


def _quality_row(
    row_type: str,
    row_id: str,
    label: str,
    ids: list[str],
    by_id: dict[str, Citation],
    *,
    require_broad_tier1: bool = False,
) -> QualityRow:
    summary = citation_summary(ids, by_id)
    if summary["n_citations"] == 0:
        status = "missing"
    elif not summary["has_tier12"]:
        status = "general_only"
    elif require_broad_tier1 and not summary["has_broad_tier1"]:
        status = "no_tier1"
    else:
        status = "strong"
    return QualityRow(
        row_type=row_type,
        row_id=row_id,
        label=label,
        citation_ids=tuple(ids),
        n_citations=summary["n_citations"],
        n_tier1=summary["n_tier1"],
        n_tier2=summary["n_tier2"],
        n_tier3=summary["n_tier3"],
        has_tier1=summary["has_tier1"],
        has_tier12=summary["has_tier12"],
        has_broad_tier1=summary["has_broad_tier1"],
        status=status,
    )


def audit_rows(config: HistoryConfig) -> list[QualityRow]:
    """Return one quality row per curated claim that must be strongly sourced."""
    by_id = {citation.id: citation for citation in config.citations}
    rows: list[QualityRow] = []
    for entity in config.entities:
        rows.append(
            _quality_row("entity", entity.id, entity.id, entity.citation_ids, by_id)
        )
    for theme in config.themes:
        rows.append(
            _quality_row(
                "theme",
                theme.id,
                theme.id,
                theme.citation_ids,
                by_id,
                require_broad_tier1=True,
            )
        )
        for stop in theme.stops:
            label = f"{theme.id}/{stop.id}"
            rows.append(
                _quality_row("stop", label, label, stop.citation_ids, by_id)
            )
    for relation in config.relations:
        label = f"{relation.subject} {relation.predicate} {relation.object}"
        rows.append(
            _quality_row("relation", label, label, relation.citation_ids, by_id)
        )
    for index, link in enumerate(config.site_links):
        target = link.site or link.name or (
            f"{link.site_ref.source}:{link.site_ref.record}" if link.site_ref else ""
        )
        label = f"site link {index} -> {target}"
        rows.append(_quality_row("site_link", label, label, link.citation_ids, by_id))
    for rule in config.rules:
        rows.append(_quality_row("rule", rule.id, rule.id, rule.citation_ids, by_id))
    return rows
