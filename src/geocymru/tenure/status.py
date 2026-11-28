# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Deterministic resolution of operating, regulatory and after-use status."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from geocymru.history.models import HistoricalDate
from geocymru.tenure.models import DisplayPolicy, StatusEvent, StatusRules

RANK_ORDER = {
    "statutory": 0,
    "regulator": 1,
    "operator_disclosure": 2,
    "independent_site_list": 3,
    "press": 4,
}
DIMENSIONS = ("operational", "regulatory", "use")


@dataclass(frozen=True)
class StatusResolution:
    asset_id: str
    dimension: str
    status: str
    status_detail: str = ""
    is_current: bool = False
    is_stale: bool = False
    conflict: bool = False
    conflict_ids: tuple[str, ...] = field(default_factory=tuple)
    as_of: str = ""
    evidence_rank: str = ""
    confidence: float = 0.0
    citation_ids: tuple[str, ...] = field(default_factory=tuple)
    event_id: str = ""
    event_display: str = ""

    def to_row(self) -> dict[str, object]:
        return {
            "asset_id": self.asset_id,
            "dimension": self.dimension,
            "status": self.status,
            "status_detail": self.status_detail,
            "is_current": self.is_current,
            "is_stale": self.is_stale,
            "conflict": self.conflict,
            "conflict_ids": list(self.conflict_ids),
            "as_of": self.as_of,
            "evidence_rank": self.evidence_rank,
            "confidence": self.confidence,
            "citation_ids": list(self.citation_ids),
            "event_id": self.event_id,
            "event_display": self.event_display,
        }


def _tuple(value: HistoricalDate | None) -> tuple[int, int, int] | None:
    if value is None or value.start_year is None:
        return None
    year = value.start_year
    month = day = 1
    if value.start_iso:
        try:
            iso = date.fromisoformat(value.start_iso)
            month, day = iso.month, iso.day
        except ValueError:
            pass
    return year, month, day


def _end_tuple(value: HistoricalDate | None) -> tuple[int, int, int] | None:
    if value is None:
        return None
    year = value.end_year if value.end_year is not None else value.start_year
    if year is None:
        return None
    if value.precision == "day":
        month, day = 12, 31
    else:
        month, day = 12, 12
    if value.end_iso:
        try:
            iso = date.fromisoformat(value.end_iso)
            month, day = iso.month, iso.day
        except ValueError:
            pass
    return year, month, day


def _as_of(value: str) -> tuple[int, int, int]:
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return (9999, 12, 31)
    return parsed.year, parsed.month, parsed.day


def _covers(event: StatusEvent, as_of: tuple[int, int, int]) -> bool:
    start = _tuple(event.event_from)
    if start is None:
        return False
    end = _end_tuple(event.event_to) or (9999, 12, 31)
    return start <= as_of <= end


def _sort_key(event: StatusEvent) -> tuple:
    start = _tuple(event.event_from) or (0, 1, 1)
    return (
        RANK_ORDER.get(event.evidence_rank, 9),
        -start[0],
        -start[1],
        -start[2],
        -event.confidence,
        event.id,
    )


def _stale(
    event: StatusEvent,
    as_of: str,
    policy: DisplayPolicy,
) -> bool:
    start = _tuple(event.event_from)
    if start is None:
        return True
    current = _as_of(as_of)
    days = (
        date(current[0], current[1], current[2])
        - date(start[0], start[1], start[2])
    ).days
    limit = policy.freshness_days.get(event.evidence_rank, 365)
    return days > limit


def resolve_status(
    asset_id: str,
    events: list[StatusEvent],
    as_of: str,
    policy: DisplayPolicy,
    rules: StatusRules,
) -> list[StatusResolution]:
    """Resolve one current (or last recorded) row per dimension."""
    current_point = _as_of(as_of)
    resolutions: list[StatusResolution] = []
    for dimension in DIMENSIONS:
        candidates = [
            event
            for event in events
            if event.asset_id == asset_id
            and event.dimension == dimension
            and event.display
        ]
        live = [event for event in candidates if _covers(event, current_point)]
        pool = live or candidates
        if not pool:
            continue
        pool.sort(key=_sort_key)
        top = pool[0]
        conflict = False
        conflict_ids: tuple[str, ...] = ()
        status = top.status
        if live:
            same_rank = [
                event
                for event in live
                if RANK_ORDER.get(event.evidence_rank, 9)
                == RANK_ORDER.get(top.evidence_rank, 9)
                and event.status != top.status
            ]
            if same_rank:
                conflict = True
                status = rules.conflict_status
                conflict_ids = tuple(sorted({top.id, *(event.id for event in same_rank)}))
        resolutions.append(
            StatusResolution(
                asset_id=asset_id,
                dimension=dimension,
                status=status,
                status_detail=top.status_detail,
                is_current=bool(live) and not conflict,
                is_stale=_stale(top, as_of, policy) if live else True,
                conflict=conflict,
                conflict_ids=conflict_ids,
                as_of=as_of,
                evidence_rank=top.evidence_rank,
                confidence=top.confidence,
                citation_ids=tuple(top.citation_ids),
                event_id=top.id,
                event_display=top.event_from.display,
            )
        )
    return resolutions
