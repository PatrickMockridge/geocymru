#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Score the BGS dataset portfolio deterministically.

priority = value * evidence_strength * readiness / risk

readiness is the lower of technical_readiness and licence_readiness: a dataset
that is technically easy but licence-blocked is not ready. Datasets whose
disposition is reject or out_of_scope score zero.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
ZERO = {"reject", "out_of_scope"}


def clamp(value: Any, low: int = 1, high: int = 5) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return low
    return max(low, min(high, number))


def score(dataset: dict[str, Any]) -> dict[str, Any]:
    disposition = str(dataset.get("disposition", "research"))
    value = clamp(dataset.get("value"))
    evidence = clamp(dataset.get("evidence_strength"))
    technical = clamp(dataset.get("technical_readiness"))
    licence = clamp(dataset.get("licence_readiness"))
    risk = clamp(dataset.get("risk"))
    readiness = min(technical, licence)
    if dataset.get("control") or disposition in ZERO:
        priority = 0.0
    else:
        priority = value * evidence * readiness / risk
    return {
        **dataset,
        "readiness": readiness,
        "priority": round(priority, 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("portfolio", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    payload = yaml.safe_load(args.portfolio.read_text(encoding="utf-8"))
    datasets = payload.get("datasets", payload) if isinstance(payload, dict) else payload
    if not isinstance(datasets, list):
        print("portfolio must be a list or a mapping with a datasets list", file=sys.stderr)
        return 2

    scored = [score(dataset) for dataset in datasets]
    scored.sort(key=lambda item: (-item["priority"], item.get("id", "")))
    output = {"datasets": scored}
    destination = args.out or args.portfolio.with_suffix(".scored.yaml")
    destination.write_text(
        yaml.safe_dump(output, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    summary = [
        {"id": item["id"], "priority": item["priority"]} for item in scored
    ]
    print(json.dumps(summary, indent=2))
    print(f"scored -> {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
