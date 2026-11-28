# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Welsh place-name gazetteer built from the published site and district tables."""

from __future__ import annotations

import polars as pl

from geocymru.corpus.welsh import normalise
from geocymru.settings import NORMALIZED_DIR


def build_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    if sites_path.exists():
        frame = pl.read_parquet(sites_path, columns=["site_id", "canonical_name", "aliases"])
        for row in frame.to_dicts():
            terms = [row["canonical_name"], *(row.get("aliases") or [])]
            for term in terms:
                if not term:
                    continue
                rows.append(
                    {
                        "term_id": f"site:{row['site_id']}:{normalise(term)}",
                        "canonical_name": row["canonical_name"],
                        "alias": term,
                        "term_norm": normalise(term),
                        "kind": "site",
                        "source": "sites",
                    }
                )
    districts_path = NORMALIZED_DIR / "districts.parquet"
    if districts_path.exists():
        frame = pl.read_parquet(districts_path, columns=["district_id", "name"])
        for row in frame.to_dicts():
            name = row.get("name") or ""
            if not name:
                continue
            rows.append(
                {
                    "term_id": f"district:{row['district_id']}:{normalise(name)}",
                    "canonical_name": name,
                    "alias": name,
                    "term_norm": normalise(name),
                    "kind": "district",
                    "source": "districts",
                }
            )
    unique: dict[str, dict[str, str]] = {}
    for row in rows:
        unique.setdefault(row["term_id"], row)
    return sorted(unique.values(), key=lambda row: row["term_id"])
