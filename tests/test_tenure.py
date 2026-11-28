# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tenure configuration, display gate and status resolution."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from geocymru.history.models import HistoricalDate
from geocymru.tenure.config import load_tenure_config, validate_config
from geocymru.tenure.models import DisplayPolicy, Holder, Right, StatusEvent, StatusRules
from geocymru.tenure.status import resolve_status


def event(
    event_id: str,
    dimension: Literal["operational", "regulatory", "use"],
    status: str,
    rank: Literal[
        "statutory",
        "regulator",
        "operator_disclosure",
        "independent_site_list",
        "press",
    ],
    year: int,
    confidence: float = 0.9,
) -> StatusEvent:
    return StatusEvent(
        id=event_id,
        asset_id="tenure:asset:test",
        dimension=dimension,
        status=status,
        event_from=HistoricalDate(start_year=year, precision="year", display=str(year)),
        announced=f"{year}-01-01",
        evidence_rank=rank,
        evidence_class="stated",
        confidence=confidence,
        citation_ids=["cite-crown-estate-mines-royal"],
        as_of="2026-11-28",
        display=True,
    )


def test_seed_config_is_valid() -> None:
    config = load_tenure_config()
    assert validate_config(config) == []
    assert len(config.assets) >= 10


def test_individual_holder_must_be_redacted() -> None:
    with pytest.raises(ValidationError):
        Holder(kind="individual", label="A named person", individual_proprietor=True)


def test_freehold_right_needs_registered_title() -> None:
    with pytest.raises(ValidationError):
        Right(
            id="tenure:right:test",
            asset_id="tenure:asset:test",
            right_kind="freehold_minerals",
            tenure_basis="registered_title",
            minerals=["COAL"],
        )


def test_higher_evidence_rank_wins() -> None:
    events = [
        event("e1", "operational", "development", "operator_disclosure", 2026),
        event("e2", "operational", "producing", "regulator", 2025),
    ]
    rows = resolve_status(
        "tenure:asset:test", events, "2026-11-28", DisplayPolicy(), StatusRules()
    )
    operational = next(row for row in rows if row.dimension == "operational")
    assert operational.status == "producing"
    assert operational.evidence_rank == "regulator"


def test_same_rank_conflict_becomes_unknown() -> None:
    events = [
        event("e1", "operational", "producing", "operator_disclosure", 2026),
        event("e2", "operational", "care_and_maintenance", "operator_disclosure", 2026),
    ]
    rows = resolve_status(
        "tenure:asset:test", events, "2026-11-28", DisplayPolicy(), StatusRules()
    )
    operational = next(row for row in rows if row.dimension == "operational")
    assert operational.status == "unknown"
    assert operational.conflict
    assert set(operational.conflict_ids) == {"e1", "e2"}


def test_no_current_event_is_reported_as_last_recorded() -> None:
    closed = event("e1", "operational", "closed", "independent_site_list", 1969)
    closed.event_to = HistoricalDate(
        start_year=1970, precision="year", display="1970"
    )
    events = [closed]
    rows = resolve_status(
        "tenure:asset:test", events, "2026-11-28", DisplayPolicy(), StatusRules()
    )
    operational = next(row for row in rows if row.dimension == "operational")
    assert operational.status == "closed"
    assert not operational.is_current
    assert operational.is_stale
