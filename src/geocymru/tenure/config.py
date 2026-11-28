# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Load and validate ``config/tenure/*.yaml``."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from geocymru.history.dates import validate_date
from geocymru.settings import CONFIG_DIR
from geocymru.tenure.display import check_display
from geocymru.tenure.models import Holder, TenureConfig

AS_OF = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_PREFIXES = {
    "organisation": "tenure:org:",
    "asset": "tenure:asset:",
    "right": "tenure:right:",
    "permit": "tenure:permit:",
    "event": "tenure:event:",
    "filing": "tenure:filing:",
}


class TenureConfigError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_tenure_config(config_dir: Path | None = None) -> TenureConfig:
    root = config_dir or (CONFIG_DIR / "tenure")
    return TenureConfig.model_validate(
        {
            "citations": _read(root / "citations.yaml").get("citations", []),
            "organisations": _read(root / "organisations.yaml").get("organisations", []),
            "assets": _read(root / "assets.yaml").get("assets", []),
            "rights": _read(root / "rights.yaml").get("rights", []),
            "permits": _read(root / "permits.yaml").get("permits", []),
            "events": _read(root / "status_events.yaml").get("events", []),
            "filings": _read(root / "filings.yaml").get("filings", []),
            "display": _read(root / "display.yaml").get("display", {}),
            "status_rules": _read(root / "status_rules.yaml"),
        }
    )


def load_unverified(config_dir: Path | None = None) -> list[dict]:
    root = config_dir or (CONFIG_DIR / "tenure")
    return _read(root / "unverified.yaml").get("unverified", [])


def validate_config(
    config: TenureConfig,
    *,
    known_sites: set[str] | None = None,
    known_districts: set[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    citations = {citation.id: citation for citation in config.citations}

    def check_id(value: str, kind: str, label: str) -> None:
        if not value.startswith(ID_PREFIXES[kind]):
            errors.append(f"{label}: id must start {ID_PREFIXES[kind]!r}")
        if value.startswith("tenure:person:"):
            errors.append(f"{label}: personal identifiers are never tenure nodes")

    def check_citations(
        ids: list[str], label: str, display: bool, *, require_tier: bool = True
    ) -> None:
        if not ids:
            errors.append(f"{label}: needs at least one citation")
        for citation_id in ids:
            if citation_id not in citations:
                errors.append(f"{label}: unknown citation {citation_id!r}")
        if display and require_tier and not any(
            citations[citation_id].tier <= 2
            for citation_id in ids
            if citation_id in citations
        ):
            errors.append(f"{label}: display needs a tier-1 or tier-2 citation")

    def check_as_of(value: str, label: str, display: bool) -> None:
        if value and not AS_OF.match(value):
            errors.append(f"{label}: as_of must be YYYY-MM-DD")
        elif display and not value:
            errors.append(f"{label}: display requires as_of")

    def check_date(value, label: str) -> None:
        if value is not None:
            errors.extend(validate_date(value, label))

    def check_holder(holder: Holder, label: str) -> None:
        if holder.kind == "individual":
            if not holder.individual_proprietor:
                errors.append(f"{label}: individual holder must be redacted")
            if holder.org_id:
                errors.append(f"{label}: individual holder must not name an organisation")
        if holder.org_id and holder.org_id not in org_ids:
            errors.append(f"{label}: unknown holder {holder.org_id!r}")
        if holder.kind in {"organisation", "public_body"} and not holder.org_id:
            errors.append(f"{label}: organisation holder needs an org_id")

    org_ids = {org.id for org in config.organisations}
    asset_ids = {asset.id for asset in config.assets}

    for org in config.organisations:
        check_id(org.id, "organisation", org.id)
        check_citations(org.citation_ids, org.id, org.display, require_tier=False)
        check_as_of(org.as_of, org.id, org.display)
        check_date(org.incorporated, f"{org.id}.incorporated")
        if org.history_entity_id and not org.history_entity_id.startswith(
            "hist:organisation:"
        ):
            errors.append(f"{org.id}: history_entity_id must be a history organisation")
        errors.extend(
            check_display(org, "organisation", citations, config.display, config.status_rules)
        )

    for asset in config.assets:
        check_id(asset.id, "asset", asset.id)
        check_citations(asset.citation_ids, asset.id, asset.display, require_tier=False)
        check_as_of(asset.as_of, asset.id, asset.display)
        for site_id in asset.site_ids:
            if known_sites is not None and site_id not in known_sites:
                errors.append(f"{asset.id}: unknown site {site_id!r}")
        if asset.operator_id and asset.operator_id not in org_ids:
            errors.append(f"{asset.id}: unknown operator {asset.operator_id!r}")
        if asset.district_id:
            if not asset.district_id.startswith("district:"):
                errors.append(f"{asset.id}: district_id must start 'district:'")
            elif (
                known_districts is not None
                and asset.district_id.split(":", 1)[1] not in known_districts
            ):
                errors.append(f"{asset.id}: unknown district {asset.district_id!r}")
        for unit_id in asset.unit_ids:
            if not unit_id.startswith(("unit:", "prov:")):
                errors.append(f"{asset.id}: unit id must start 'unit:' or 'prov:'")
        errors.extend(
            check_display(asset, "asset", citations, config.display, config.status_rules)
        )

    for right in config.rights:
        check_id(right.id, "right", right.id)
        if right.asset_id not in asset_ids:
            errors.append(f"{right.id}: unknown asset {right.asset_id!r}")
        check_citations(right.citation_ids, right.id, right.display)
        check_as_of(right.as_of, right.id, right.display)
        check_date(right.valid_from, f"{right.id}.valid_from")
        check_date(right.valid_to, f"{right.id}.valid_to")
        check_holder(right.holder, right.id)
        if right.grantor is not None:
            check_holder(right.grantor, f"{right.id}.grantor")
        if right.right_kind in {
            "lease",
            "option",
            "exploration_licence",
            "mining_licence",
            "coal_licence",
        } and not right.instrument.reference:
            errors.append(f"{right.id}: licence/lease/option needs an instrument reference")
        if right.personal_data:
            errors.append(f"{right.id}: personal data is never published")
        errors.extend(
            check_display(right, "right", citations, config.display, config.status_rules)
        )

    for permit in config.permits:
        check_id(permit.id, "permit", permit.id)
        if permit.asset_id not in asset_ids:
            errors.append(f"{permit.id}: unknown asset {permit.asset_id!r}")
        check_citations(permit.citation_ids, permit.id, permit.display)
        check_as_of(permit.as_of, permit.id, permit.display)
        check_date(permit.valid_from, f"{permit.id}.valid_from")
        check_date(permit.valid_to, f"{permit.id}.valid_to")
        check_holder(permit.holder, permit.id)
        errors.extend(
            check_display(permit, "permit", citations, config.display, config.status_rules)
        )

    for event in config.events:
        check_id(event.id, "event", event.id)
        if event.asset_id not in asset_ids:
            errors.append(f"{event.id}: unknown asset {event.asset_id!r}")
        for site_id in event.site_ids:
            if known_sites is not None and site_id not in known_sites:
                errors.append(f"{event.id}: unknown site {site_id!r}")
        check_citations(event.citation_ids, event.id, event.display)
        check_as_of(event.as_of, event.id, event.display)
        check_date(event.event_from, f"{event.id}.event_from")
        check_date(event.event_to, f"{event.id}.event_to")
        if (
            event.event_to is not None
            and event.event_from.start_year is not None
            and event.event_to.start_year is not None
        ):
            start = event.event_from.start_year
            end = event.event_to.start_year
            if start > end:
                errors.append(f"{event.id}: event_to precedes event_from")
        errors.extend(
            check_display(event, "event", citations, config.display, config.status_rules)
        )

    for filing in config.filings:
        check_id(filing.id, "filing", filing.id)
        if filing.org_id and filing.org_id not in org_ids:
            errors.append(f"{filing.id}: unknown organisation {filing.org_id!r}")
        for asset_id in filing.asset_ids:
            if asset_id not in asset_ids:
                errors.append(f"{filing.id}: unknown asset {asset_id!r}")
        if filing.citation_id and filing.citation_id not in citations:
            errors.append(f"{filing.id}: unknown citation {filing.citation_id!r}")
        if not filing.citation_id:
            errors.append(f"{filing.id}: needs a citation")
        check_as_of(filing.as_of, filing.id, filing.display)

    for item in load_unverified():
        if item.get("do_not_publish") is not True:
            errors.append(f"{item.get('id', 'unverified')}: must set do_not_publish: true")

    return errors


def require_valid(
    config: TenureConfig,
    *,
    known_sites: set[str] | None = None,
    known_districts: set[str] | None = None,
) -> None:
    errors = validate_config(
        config, known_sites=known_sites, known_districts=known_districts
    )
    if errors:
        raise TenureConfigError(errors)
