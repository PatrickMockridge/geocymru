# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Companies House adapter: corporate identity only, never individuals."""

from __future__ import annotations

import time

import httpx

from geocymru.settings import USER_AGENT, env_secret
from geocymru.tenure.models import Organisation
from geocymru.tenure.snapshot import store

BASE = "https://api.company-information.service.gov.uk"
MIN_INTERVAL = 0.5


class SkipSource(RuntimeError):
    """Raised when a source cannot run (for example, no API key)."""


def _client() -> httpx.Client:
    key = env_secret("COMPANIES_HOUSE_API_KEY")
    if not key:
        raise SkipSource("COMPANIES_HOUSE_API_KEY is not set")
    return httpx.Client(
        base_url=BASE,
        auth=(key, ""),
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=httpx.Timeout(60.0, connect=20.0),
        follow_redirects=True,
    )


def _get(client: httpx.Client, path: str, params: dict | None = None) -> dict:
    response = client.get(path, params=params)
    response.raise_for_status()
    time.sleep(MIN_INTERVAL)
    return response.json()


def fetch_company(org: Organisation) -> dict:
    if not org.company_number:
        raise ValueError(f"{org.id}: no company number")
    with _client() as client:
        profile = _get(client, f"/company/{org.company_number}")
        psc_payload = _get(
            client, f"/company/{org.company_number}/persons-with-significant-control"
        )
        charges = _get(client, f"/company/{org.company_number}/charges")
        filings = _get(
            client,
            f"/company/{org.company_number}/filing-history",
            {"items_per_page": 50},
        )
    corporate = []
    individual_count = 0
    for item in psc_payload.get("items", []):
        kind = str(item.get("kind", ""))
        if kind.startswith("corporate"):
            corporate.append(
                {
                    "name": item.get("name"),
                    "kind": kind,
                    "natures_of_control": item.get("natures_of_control", []),
                }
            )
        else:
            individual_count += 1
    derived = {
        "company_number": profile.get("company_number"),
        "company_name": profile.get("company_name"),
        "company_status": profile.get("company_status"),
        "jurisdiction": profile.get("jurisdiction"),
        "date_of_creation": profile.get("date_of_creation"),
        "sic_codes": profile.get("sic_codes", []),
        "corporate_pscs": sorted(corporate, key=lambda row: row["name"] or ""),
        "individual_pscs_discarded": individual_count,
        "charges": [
            {
                "charge_code": item.get("charge_code"),
                "status": item.get("status"),
                "created_on": item.get("created_on"),
                "delivered_on": item.get("delivered_on"),
                "classification": item.get("classification", {}),
            }
            for item in charges.get("items", [])
        ],
        "filings": [
            {
                "transaction_id": item.get("transaction_id"),
                "type": item.get("type"),
                "description": item.get("description"),
                "date": item.get("date"),
                "category": item.get("category"),
            }
            for item in filings.get("items", [])
        ],
    }
    url = f"{BASE}/company/{org.company_number}"
    record = store("companies_house", f"company:{org.company_number}", url, derived)
    return {"record": record, "derived": derived}


def refresh(organisations: list[Organisation]) -> list[dict]:
    results: list[dict] = []
    for org in organisations:
        if not org.company_number:
            continue
        try:
            result = fetch_company(org)
        except SkipSource:
            raise
        except (httpx.HTTPError, ValueError) as error:
            results.append({"org_id": org.id, "status": "error", "error": str(error)})
            continue
        derived = result["derived"]
        conflicts = []
        if derived["company_name"] and derived["company_name"] != org.label:
            conflicts.append(
                {
                    "org_id": org.id,
                    "field": "label",
                    "curated": org.label,
                    "snapshot": derived["company_name"],
                    "snapshot_id": result["record"]["snapshot_id"],
                }
            )
        if (
            derived["company_status"]
            and org.company_status != "unknown"
            and derived["company_status"] != org.company_status
        ):
            conflicts.append(
                {
                    "org_id": org.id,
                    "field": "company_status",
                    "curated": org.company_status,
                    "snapshot": derived["company_status"],
                    "snapshot_id": result["record"]["snapshot_id"],
                }
            )
        results.append(
            {
                "org_id": org.id,
                "status": "ok",
                "snapshot_id": result["record"]["snapshot_id"],
                "conflicts": conflicts,
            }
        )
    return results
