# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""The publication gate for tenure facts.

Only broadly certain, cited facts reach the published views. The gate can hide
more than the configuration asks for; it can never force a hidden or weak claim
into publication.
"""

from __future__ import annotations

from collections.abc import Iterable

from geocymru.history.models import Citation
from geocymru.tenure.models import (
    Asset,
    DisplayPolicy,
    Organisation,
    Permit,
    Right,
    StatusEvent,
    StatusRules,
)

FACT_KINDS = {"right", "permit", "event"}


def _tiers(citation_ids: Iterable[str], citations: dict[str, Citation]) -> set[int]:
    return {
        citations[citation_id].tier
        for citation_id in citation_ids
        if citation_id in citations
    }


def _forbidden_basis(basis: str, policy: DisplayPolicy) -> bool:
    prefix = basis.split(":", 1)[0].strip().lower()
    return prefix in {item.lower() for item in policy.forbid_basis_prefixes}


def check_display(
    record: Right | Permit | StatusEvent | Asset | Organisation,
    kind: str,
    citations: dict[str, Citation],
    policy: DisplayPolicy,
    rules: StatusRules,
) -> list[str]:
    label = getattr(record, "id", kind)
    if not record.display:
        return []
    errors: list[str] = []
    if kind in FACT_KINDS:
        allowed_evidence = set(policy.fact_evidence)
        minimum = policy.min_confidence
    else:
        allowed_evidence = set(policy.asset_evidence)
        minimum = policy.asset_min_confidence
    if record.evidence_class not in allowed_evidence:
        errors.append(f"{label}: display evidence {record.evidence_class!r} is not allowed")
    if record.confidence < minimum:
        errors.append(f"{label}: display confidence {record.confidence:.2f} < {minimum:.2f}")
    if policy.require_as_of and not record.as_of:
        errors.append(f"{label}: display requires as_of")
    if not record.basis:
        errors.append(f"{label}: display requires basis")
    elif _forbidden_basis(record.basis, policy):
        errors.append(f"{label}: display basis {record.basis!r} is not evidential")
    tiers = _tiers(record.citation_ids, citations)
    if kind in FACT_KINDS and not any(
        tier <= policy.require_tier_at_most for tier in tiers
    ):
        errors.append(
            f"{label}: display needs a tier-{policy.require_tier_at_most} or better citation"
        )

    if isinstance(record, Right):
        if record.right_kind not in policy.allowed_right_kinds:
            errors.append(f"{label}: right kind {record.right_kind!r} is not displayable")
        if record.right_kind in policy.require_tier1_for and 1 not in tiers:
            errors.append(f"{label}: {record.right_kind} requires a tier-1 citation")
        if record.holder.kind == "individual" and policy.forbid_individual_holders:
            errors.append(f"{label}: individual holders are never displayed")
        if record.personal_data:
            errors.append(f"{label}: personal data is never displayed")
        if record.right_kind == "freehold_minerals" and (
            record.registration_status != "registered" or not record.title_number
        ):
            errors.append(f"{label}: freehold minerals need a registered title")
        if record.tenure_basis == "unknown" and record.holder.kind not in {"unknown", "crown"}:
            errors.append(f"{label}: unknown tenure basis cannot display a holder")
        if record.basis.startswith("source:hmlr_inspire"):
            errors.append(f"{label}: INSPIRE polygons never establish a proprietor")

    if isinstance(record, StatusEvent):
        if record.evidence_rank == "press":
            errors.append(f"{label}: press reports are never displayed as current status")
        if record.status == "producing" and record.evidence_rank not in set(
            rules.producing_requires
        ):
            errors.append(f"{label}: producing needs statutory, regulator or operator evidence")

    return errors
