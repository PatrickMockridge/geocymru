# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Build the normalized tenure tables from curated configuration."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import polars as pl

from geocymru.history.quality import citation_sort_key
from geocymru.settings import NORMALIZED_DIR, ensure_dirs
from geocymru.tenure.config import load_tenure_config, require_valid
from geocymru.tenure.models import (
    OPERATIONAL_STATUSES,
    REGULATORY_STATUSES,
    USE_STATUSES,
    Asset,
    Organisation,
    Permit,
    Right,
    StatusEvent,
)
from geocymru.tenure.status import resolve_status

ORG_SCHEMA = {
    "id": pl.String,
    "label": pl.String,
    "aliases": pl.List(pl.String),
    "kind": pl.String,
    "history_entity_id": pl.String,
    "company_number": pl.String,
    "jurisdiction": pl.String,
    "company_status": pl.String,
    "sic_codes": pl.List(pl.String),
    "parent_id": pl.String,
    "ultimate_parent_id": pl.String,
    "citation_ids": pl.List(pl.String),
    "evidence_class": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "as_of": pl.String,
    "source_snapshot": pl.String,
    "display": pl.Boolean,
    "review_status": pl.String,
}

ASSET_SCHEMA = {
    "id": pl.String,
    "label": pl.String,
    "asset_type": pl.String,
    "site_ids": pl.List(pl.String),
    "district_id": pl.String,
    "operator_id": pl.String,
    "unit_ids": pl.List(pl.String),
    "commodity_focus": pl.List(pl.String),
    "citation_ids": pl.List(pl.String),
    "evidence_class": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "as_of": pl.String,
    "display": pl.Boolean,
    "review_status": pl.String,
}

RIGHT_SCHEMA = {
    "id": pl.String,
    "asset_id": pl.String,
    "right_kind": pl.String,
    "holder_kind": pl.String,
    "holder_org_id": pl.String,
    "holder_label": pl.String,
    "grantor_kind": pl.String,
    "grantor_org_id": pl.String,
    "grantor_label": pl.String,
    "minerals": pl.List(pl.String),
    "mineral_scope": pl.String,
    "instrument_kind": pl.String,
    "instrument_reference": pl.String,
    "title_number": pl.String,
    "area_ha": pl.Float64,
    "valid_from_year": pl.Int64,
    "valid_to_year": pl.Int64,
    "tenure_basis": pl.String,
    "registration_status": pl.String,
    "citation_ids": pl.List(pl.String),
    "evidence_class": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "as_of": pl.String,
    "display": pl.Boolean,
    "note": pl.String,
}

PERMIT_SCHEMA = {
    "id": pl.String,
    "asset_id": pl.String,
    "permit_kind": pl.String,
    "regulator": pl.String,
    "permit_reference": pl.String,
    "holder_kind": pl.String,
    "holder_org_id": pl.String,
    "holder_label": pl.String,
    "status": pl.String,
    "valid_from_year": pl.Int64,
    "valid_to_year": pl.Int64,
    "citation_ids": pl.List(pl.String),
    "evidence_class": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "as_of": pl.String,
    "display": pl.Boolean,
    "note": pl.String,
}

EVENT_SCHEMA = {
    "id": pl.String,
    "asset_id": pl.String,
    "site_ids": pl.List(pl.String),
    "dimension": pl.String,
    "status": pl.String,
    "status_detail": pl.String,
    "event_from_year": pl.Int64,
    "event_from_display": pl.String,
    "event_to_year": pl.Int64,
    "announced": pl.String,
    "evidence_rank": pl.String,
    "confidence": pl.Float64,
    "citation_ids": pl.List(pl.String),
    "basis": pl.String,
    "as_of": pl.String,
    "display": pl.Boolean,
    "note": pl.String,
}

CURRENT_SCHEMA = {
    "asset_id": pl.String,
    "dimension": pl.String,
    "status": pl.String,
    "status_detail": pl.String,
    "is_current": pl.Boolean,
    "is_stale": pl.Boolean,
    "conflict": pl.Boolean,
    "conflict_ids": pl.List(pl.String),
    "as_of": pl.String,
    "evidence_rank": pl.String,
    "confidence": pl.Float64,
    "citation_ids": pl.List(pl.String),
    "event_id": pl.String,
    "event_display": pl.String,
}

FILING_SCHEMA = {
    "id": pl.String,
    "org_id": pl.String,
    "asset_ids": pl.List(pl.String),
    "source_id": pl.String,
    "filing_type": pl.String,
    "external_id": pl.String,
    "title": pl.String,
    "filed_at": pl.String,
    "url": pl.String,
    "citation_id": pl.String,
    "evidence_class": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "as_of": pl.String,
    "display": pl.Boolean,
    "note": pl.String,
}

SITE_LINK_SCHEMA = {
    "asset_id": pl.String,
    "site_id": pl.String,
    "district_id": pl.String,
}

SITE_SUMMARY_SCHEMA = {
    "site_id": pl.String,
    "asset_id": pl.String,
    "asset_label": pl.String,
    "operator_id": pl.String,
    "operator_label": pl.String,
    "status": pl.String,
    "status_detail": pl.String,
    "status_as_of": pl.String,
    "status_event_display": pl.String,
    "status_is_current": pl.Boolean,
    "status_is_stale": pl.Boolean,
    "regulatory_status": pl.String,
    "use_status": pl.String,
    "right_summary": pl.List(pl.String),
    "citation_ids": pl.List(pl.String),
}


def _known_sites() -> tuple[set[str], set[str]]:
    sites_path = NORMALIZED_DIR / "sites.parquet"
    districts_path = NORMALIZED_DIR / "districts.parquet"
    sites = (
        set(pl.read_parquet(sites_path, columns=["site_id"])["site_id"].to_list())
        if sites_path.exists()
        else set()
    )
    districts = (
        set(
            pl.read_parquet(districts_path, columns=["district_id"])["district_id"].to_list()
        )
        if districts_path.exists()
        else set()
    )
    return sites, districts


def _citation_order(ids: list[str], citations: dict) -> list[str]:
    return sorted(set(ids), key=lambda item: citation_sort_key(citations[item]))


def _org_row(org: Organisation) -> dict:
    return {
        "id": org.id,
        "label": org.label,
        "aliases": org.aliases,
        "kind": org.kind,
        "history_entity_id": org.history_entity_id,
        "company_number": org.company_number,
        "jurisdiction": org.jurisdiction,
        "company_status": org.company_status,
        "sic_codes": org.sic_codes,
        "parent_id": org.parent_id or "",
        "ultimate_parent_id": org.ultimate_parent_id or "",
        "citation_ids": org.citation_ids,
        "evidence_class": org.evidence_class,
        "confidence": org.confidence,
        "basis": org.basis,
        "as_of": org.as_of,
        "source_snapshot": org.source_snapshot,
        "display": org.display,
        "review_status": org.review_status,
    }


def _asset_row(asset: Asset) -> dict:
    return {
        "id": asset.id,
        "label": asset.label,
        "asset_type": asset.asset_type,
        "site_ids": asset.site_ids,
        "district_id": asset.district_id,
        "operator_id": asset.operator_id,
        "unit_ids": asset.unit_ids,
        "commodity_focus": asset.commodity_focus,
        "citation_ids": asset.citation_ids,
        "evidence_class": asset.evidence_class,
        "confidence": asset.confidence,
        "basis": asset.basis,
        "as_of": asset.as_of,
        "display": asset.display,
        "review_status": asset.review_status,
    }


def _right_row(right: Right) -> dict:
    return {
        "id": right.id,
        "asset_id": right.asset_id,
        "right_kind": right.right_kind,
        "holder_kind": right.holder.kind,
        "holder_org_id": right.holder.org_id or "",
        "holder_label": right.holder.label,
        "grantor_kind": right.grantor.kind if right.grantor else "",
        "grantor_org_id": right.grantor.org_id if right.grantor and right.grantor.org_id else "",
        "grantor_label": right.grantor.label if right.grantor else "",
        "minerals": right.minerals,
        "mineral_scope": right.mineral_scope,
        "instrument_kind": right.instrument.kind,
        "instrument_reference": right.instrument.reference,
        "title_number": right.title_number,
        "area_ha": right.area_ha,
        "valid_from_year": right.valid_from.start_year if right.valid_from else None,
        "valid_to_year": right.valid_to.start_year if right.valid_to else None,
        "tenure_basis": right.tenure_basis,
        "registration_status": right.registration_status,
        "citation_ids": right.citation_ids,
        "evidence_class": right.evidence_class,
        "confidence": right.confidence,
        "basis": right.basis,
        "as_of": right.as_of,
        "display": right.display,
        "note": right.note,
    }


def _permit_row(permit: Permit) -> dict:
    return {
        "id": permit.id,
        "asset_id": permit.asset_id,
        "permit_kind": permit.permit_kind,
        "regulator": permit.regulator,
        "permit_reference": permit.permit_reference,
        "holder_kind": permit.holder.kind,
        "holder_org_id": permit.holder.org_id or "",
        "holder_label": permit.holder.label,
        "status": permit.status,
        "valid_from_year": permit.valid_from.start_year if permit.valid_from else None,
        "valid_to_year": permit.valid_to.start_year if permit.valid_to else None,
        "citation_ids": permit.citation_ids,
        "evidence_class": permit.evidence_class,
        "confidence": permit.confidence,
        "basis": permit.basis,
        "as_of": permit.as_of,
        "display": permit.display,
        "note": permit.note,
    }


def _event_row(event: StatusEvent) -> dict:
    return {
        "id": event.id,
        "asset_id": event.asset_id,
        "site_ids": event.site_ids,
        "dimension": event.dimension,
        "status": event.status,
        "status_detail": event.status_detail,
        "event_from_year": event.event_from.start_year,
        "event_from_display": event.event_from.display,
        "event_to_year": event.event_to.start_year if event.event_to else None,
        "announced": event.announced,
        "evidence_rank": event.evidence_rank,
        "confidence": event.confidence,
        "citation_ids": event.citation_ids,
        "basis": event.basis,
        "as_of": event.as_of,
        "display": event.display,
        "note": event.note,
    }


def _filing_row(filing) -> dict:
    return {
        "id": filing.id,
        "org_id": filing.org_id,
        "asset_ids": filing.asset_ids,
        "source_id": filing.source_id,
        "filing_type": filing.filing_type,
        "external_id": filing.external_id,
        "title": filing.title,
        "filed_at": filing.filed_at,
        "url": filing.url,
        "citation_id": filing.citation_id,
        "evidence_class": filing.evidence_class,
        "confidence": filing.confidence,
        "basis": filing.basis,
        "as_of": filing.as_of,
        "display": filing.display,
        "note": filing.note,
    }


def _write(name: str, rows: list[dict], schema: dict) -> None:
    NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, schema=schema, strict=False).write_parquet(
        NORMALIZED_DIR / f"{name}.parquet"
    )


def build(as_of: str | None = None) -> dict[str, int]:
    ensure_dirs()
    config = load_tenure_config()
    known_sites, known_districts = _known_sites()
    if known_sites:
        require_valid(
            config, known_sites=known_sites, known_districts=known_districts
        )
    else:
        require_valid(config)
    as_of = as_of or datetime.now(UTC).date().isoformat()
    citations = {citation.id: citation for citation in config.citations}

    orgs = [org for org in config.organisations if org.display]
    assets = [asset for asset in config.assets if asset.display]
    rights = [right for right in config.rights if right.display]
    permits = [permit for permit in config.permits if permit.display]
    events = [event for event in config.events if event.display]
    filings = [filing for filing in config.filings if filing.display]

    org_by_id = {org.id: org for org in config.organisations}

    _write("tenure_organisations", [_org_row(org) for org in orgs], ORG_SCHEMA)
    _write("tenure_assets", [_asset_row(asset) for asset in assets], ASSET_SCHEMA)
    _write("tenure_rights", [_right_row(right) for right in rights], RIGHT_SCHEMA)
    _write("tenure_permits", [_permit_row(permit) for permit in permits], PERMIT_SCHEMA)
    _write("tenure_status_events", [_event_row(event) for event in events], EVENT_SCHEMA)
    _write("tenure_filings", [_filing_row(filing) for filing in filings], FILING_SCHEMA)

    current_rows: list[dict] = []
    for asset in assets:
        for resolution in resolve_status(
            asset.id, events, as_of, config.display, config.status_rules
        ):
            row = resolution.to_row()
            row["citation_ids"] = _citation_order(
                list(resolution.citation_ids), citations
            )
            current_rows.append(row)
    _write("tenure_status_current", current_rows, CURRENT_SCHEMA)

    site_links: list[dict] = []
    for asset in assets:
        for site_id in asset.site_ids:
            site_links.append(
                {
                    "asset_id": asset.id,
                    "site_id": site_id,
                    "district_id": asset.district_id,
                }
            )
    _write("tenure_site_links", site_links, SITE_LINK_SCHEMA)

    current_by_asset: dict[str, dict[str, dict]] = {}
    for row in current_rows:
        current_by_asset.setdefault(row["asset_id"], {})[row["dimension"]] = row

    rights_by_asset: dict[str, list[Right]] = {}
    for right in rights:
        rights_by_asset.setdefault(right.asset_id, []).append(right)

    site_rows: list[dict] = []
    for asset in assets:
        current = current_by_asset.get(asset.id, {})
        operational = current.get("operational", {})
        rights_for_asset = rights_by_asset.get(asset.id, [])
        summary = [
            f"{right.right_kind}:{right.holder.label}:{','.join(right.minerals)}"
            for right in rights_for_asset
        ]
        citation_ids = _citation_order(
            [
                *asset.citation_ids,
                *[
                    cid
                    for row in current.values()
                    for cid in row["citation_ids"]
                ],
            ],
            citations,
        )
        operator = org_by_id.get(asset.operator_id)
        for site_id in asset.site_ids:
            site_rows.append(
                {
                    "site_id": site_id,
                    "asset_id": asset.id,
                    "asset_label": asset.label,
                    "operator_id": asset.operator_id,
                    "operator_label": operator.label if operator else "",
                    "status": operational.get("status", ""),
                    "status_detail": operational.get("status_detail", ""),
                    "status_as_of": operational.get("as_of", ""),
                    "status_event_display": operational.get("event_display", ""),
                    "status_is_current": bool(operational.get("is_current", False)),
                    "status_is_stale": bool(operational.get("is_stale", True)),
                    "regulatory_status": current.get("regulatory", {}).get("status", ""),
                    "use_status": current.get("use", {}).get("status", ""),
                    "right_summary": summary,
                    "citation_ids": citation_ids,
                }
            )
    _write("tenure_site_summary", site_rows, SITE_SUMMARY_SCHEMA)

    status_counts: dict[str, dict[str, int]] = {
        "operational": {},
        "regulatory": {},
        "use": {},
    }
    for row in current_rows:
        bucket = status_counts[row["dimension"]]
        bucket[row["status"]] = bucket.get(row["status"], 0) + 1

    coverage = {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "as_of": as_of,
        "organisations": len(orgs),
        "organisations_hidden": len(config.organisations) - len(orgs),
        "assets": len(assets),
        "assets_hidden": len(config.assets) - len(assets),
        "rights": len(rights),
        "rights_hidden": len(config.rights) - len(rights),
        "permits": len(permits),
        "permits_hidden": len(config.permits) - len(permits),
        "status_events": len(events),
        "status_events_hidden": len(config.events) - len(events),
        "filings": len(filings),
        "filings_hidden": len(config.filings) - len(filings),
        "sites_covered": len({row["site_id"] for row in site_rows}),
        "assets_without_current_operational_status": sorted(
            asset.id
            for asset in assets
            if current_by_asset.get(asset.id, {}).get("operational") is None
        ),
        "assets_without_any_right": sorted(
            asset.id for asset in assets if asset.id not in rights_by_asset
        ),
        "status_counts": status_counts,
        "status_taxonomy": {
            "operational": list(OPERATIONAL_STATUSES),
            "regulatory": list(REGULATORY_STATUSES),
            "use": list(USE_STATUSES),
        },
        "notice": {"ownership": config.display.notice.ownership},
        "conflicts": sorted(
            row["asset_id"] for row in current_rows if row.get("conflict")
        ),
    }
    (NORMALIZED_DIR / "tenure_coverage.json").write_text(
        json.dumps(coverage, indent=2, sort_keys=True), encoding="utf-8"
    )

    return {
        "organisations": len(orgs),
        "assets": len(assets),
        "rights": len(rights),
        "permits": len(permits),
        "status_events": len(events),
        "filings": len(filings),
        "sites": len(site_rows),
    }
