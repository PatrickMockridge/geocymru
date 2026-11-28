# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Mining Remediation Authority metadata adapter.

The authority's coal licence areas are OGL. This adapter records the published
dataset metadata and resource list; it does not copy paid vector data or mine
plans. A per-layer licence check is required before any geometry is used.
"""

from __future__ import annotations

import httpx

from geocymru.settings import USER_AGENT
from geocymru.tenure.snapshot import store

CKAN = "https://ckan.publishing.service.gov.uk/api/3/action/package_show"
DATASET = "coal-mining-licence-area"


def refresh() -> dict:
    url = f"{CKAN}?id={DATASET}"
    with httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=httpx.Timeout(60.0, connect=20.0),
        follow_redirects=True,
    ) as client:
        response = client.get(url)
        response.raise_for_status()
        payload = response.json()
    result = payload.get("result", {})
    derived = {
        "dataset": DATASET,
        "title": result.get("title"),
        "licence_id": result.get("license_id"),
        "licence_title": result.get("license_title"),
        "metadata_modified": result.get("metadata_modified"),
        "resources": [
            {
                "name": row.get("name"),
                "format": row.get("format"),
                "url": row.get("url"),
                "created": row.get("created"),
                "last_modified": row.get("last_modified"),
            }
            for row in result.get("resources", [])
        ],
    }
    record = store("mra", "coal-mining-licence-area", url, derived)
    return {"record": record, "derived": derived}
