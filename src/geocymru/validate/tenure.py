# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Validation for the tenure and stewardship graph."""

from __future__ import annotations

import polars as pl

from geocymru.settings import NORMALIZED_DIR
from geocymru.tenure.build import _known_sites
from geocymru.tenure.config import load_tenure_config, validate_config

TENURE_TABLES = (
    "tenure_organisations",
    "tenure_assets",
    "tenure_rights",
    "tenure_permits",
    "tenure_status_events",
    "tenure_status_current",
    "tenure_filings",
    "tenure_site_links",
    "tenure_site_summary",
)
PERSONAL_KEYS = ("officer", "psc_name", "forename", "surname", "proprietor_name")


def _read(name: str) -> pl.DataFrame | None:
    path = NORMALIZED_DIR / f"{name}.parquet"
    return pl.read_parquet(path) if path.exists() else None


def check_tenure_config() -> list[str]:
    config = load_tenure_config()
    sites, districts = _known_sites()
    return validate_config(config, known_sites=sites, known_districts=districts)


def check_tenure_ids() -> list[str]:
    errors: list[str] = []
    expected = {
        "tenure_organisations": "tenure:org:",
        "tenure_assets": "tenure:asset:",
        "tenure_rights": "tenure:right:",
        "tenure_permits": "tenure:permit:",
        "tenure_status_events": "tenure:event:",
        "tenure_filings": "tenure:filing:",
    }
    for table, prefix in expected.items():
        frame = _read(table)
        if frame is None:
            continue
        ids = frame["id"].to_list()
        if len(ids) != len(set(ids)):
            errors.append(f"{table}: duplicate id")
        for value in ids:
            if not value.startswith(prefix):
                errors.append(f"{table}: id {value!r} does not start {prefix!r}")
            if value.startswith("tenure:person:"):
                errors.append(f"{table}: personal identifier {value!r}")
    return errors


def check_tenure_refs() -> list[str]:
    errors: list[str] = []
    assets = _read("tenure_assets")
    orgs = _read("tenure_organisations")
    rights = _read("tenure_rights")
    permits = _read("tenure_permits")
    events = _read("tenure_status_events")
    filings = _read("tenure_filings")
    if assets is None or orgs is None:
        return errors
    asset_ids = set(assets["id"].to_list())
    org_ids = set(orgs["id"].to_list())
    sites_path = NORMALIZED_DIR / "sites.parquet"
    site_ids = (
        set(pl.read_parquet(sites_path, columns=["site_id"])["site_id"].to_list())
        if sites_path.exists()
        else set()
    )
    for row in assets.to_dicts():
        for site_id in row.get("site_ids") or []:
            if site_ids and site_id not in site_ids:
                errors.append(f"{row['id']}: unknown site {site_id}")
        if row.get("operator_id") and row["operator_id"] not in org_ids:
            errors.append(f"{row['id']}: unknown operator {row['operator_id']}")
    for frame in (rights, permits, events):
        if frame is None:
            continue
        for row in frame.to_dicts():
            if row["asset_id"] not in asset_ids:
                errors.append(f"{row['id']}: unknown asset {row['asset_id']}")
    for filing in (filings.to_dicts() if filings is not None else []):
        if filing.get("org_id") and filing["org_id"] not in org_ids:
            errors.append(f"{filing['id']}: unknown organisation {filing['org_id']}")
        for asset_id in filing.get("asset_ids") or []:
            if asset_id not in asset_ids:
                errors.append(f"{filing['id']}: unknown asset {asset_id}")
    return errors


def check_tenure_personal_data() -> list[str]:
    errors: list[str] = []
    for table in TENURE_TABLES:
        frame = _read(table)
        if frame is None:
            continue
        for column in frame.columns:
            lowered = column.lower()
            if any(key in lowered for key in PERSONAL_KEYS):
                errors.append(f"{table}.{column}: personal-data column is not allowed")
        for row in frame.to_dicts():
            if row.get("holder_kind") == "individual":
                errors.append(f"{table}: individual holder row {row.get('id')} is published")
    return errors


def check_tenure_separation() -> list[str]:
    errors: list[str] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    if sites_path.exists():
        columns = set(pl.read_parquet(sites_path, n_rows=0).columns)
        leaked = columns & {"status_source", "tenure", "right_kind", "operator_id"}
        if leaked:
            errors.append(f"sites: tenure fields leaked into stated table ({sorted(leaked)})")
    commodities_path = NORMALIZED_DIR / "site_commodities.parquet"
    if commodities_path.exists():
        frame = pl.read_parquet(commodities_path)
        if "basis" in frame.columns:
            bad = frame.filter(pl.col("basis").str.starts_with("tenure:"))
            if bad.height:
                errors.append("site_commodities: tenure rows were promoted")
    return errors


def check_tenure_coverage() -> list[str]:
    assets = _read("tenure_assets")
    orgs = _read("tenure_organisations")
    if assets is None or orgs is None:
        return []
    errors: list[str] = []
    if assets.height == 0:
        errors.append("tenure: no displayable assets")
    if orgs.height == 0:
        errors.append("tenure: no displayable organisations")
    status = _read("tenure_status_current")
    if status is not None:
        duplicates = status.group_by(["asset_id", "dimension"]).len().filter(
            pl.col("len") > 1
        )
        if duplicates.height:
            errors.append("tenure_status_current: multiple rows per asset/dimension")
    return errors


def run_tenure_checks() -> list[str]:
    errors: list[str] = []
    errors.extend(check_tenure_config())
    errors.extend(check_tenure_ids())
    errors.extend(check_tenure_refs())
    errors.extend(check_tenure_personal_data())
    errors.extend(check_tenure_separation())
    errors.extend(check_tenure_coverage())
    return errors
