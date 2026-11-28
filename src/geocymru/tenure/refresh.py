# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Network-only refresh of public-register metadata."""

from __future__ import annotations

import csv
import json

from geocymru.settings import REPORTS_DIR
from geocymru.tenure.adapters import companies_house, mra
from geocymru.tenure.config import load_tenure_config


def refresh() -> dict:
    config = load_tenure_config()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    results: dict[str, object] = {}
    conflicts: list[dict] = []

    try:
        company_results = companies_house.refresh(config.organisations)
        results["companies_house"] = {"status": "ok", "results": company_results}
        for row in company_results:
            conflicts.extend(row.get("conflicts", []))
    except companies_house.SkipSource as error:
        results["companies_house"] = {"status": "skipped", "reason": str(error)}
    except Exception as error:
        results["companies_house"] = {"status": "error", "error": str(error)}

    try:
        mra_result = mra.refresh()
        results["mra"] = {
            "status": "ok",
            "snapshot_id": mra_result["record"]["snapshot_id"],
            "resources": len(mra_result["derived"]["resources"]),
        }
    except Exception as error:
        results["mra"] = {"status": "error", "error": str(error)}

    (REPORTS_DIR / "tenure_refresh.json").write_text(
        json.dumps(results, indent=2, sort_keys=True), encoding="utf-8"
    )
    with (REPORTS_DIR / "tenure_conflicts.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["org_id", "field", "curated", "snapshot", "snapshot_id"]
        )
        writer.writeheader()
        writer.writerows(conflicts)
    return {
        "companies_house": results["companies_house"]["status"],
        "mra": results["mra"]["status"],
        "conflicts": len(conflicts),
    }
