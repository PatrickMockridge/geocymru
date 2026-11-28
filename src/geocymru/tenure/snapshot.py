# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Content-addressed snapshots for tenure refresh metadata."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from geocymru.settings import RAW_DIR

TENURE_RAW = RAW_DIR / "tenure"


def source_dir(source: str) -> Path:
    return TENURE_RAW / source


def redact_url(url: str) -> str:
    parts = urlsplit(url)
    query = "&".join(
        item
        for item in parts.query.split("&")
        if item and not item.lower().startswith(("key=", "token=", "api_key="))
    )
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def store(source: str, role: str, url: str, payload: object) -> dict:
    root = source_dir(source)
    objects = root / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()
    path = objects / digest
    if not path.exists():
        path.write_bytes(data)
    fetched_at = datetime.now(UTC).replace(microsecond=0).isoformat()
    record = {
        "snapshot_id": f"snap:{source}:{fetched_at}:{digest[:12]}",
        "source": source,
        "role": role,
        "url": redact_url(url),
        "fetched_at": fetched_at,
        "bytes": len(data),
        "sha256": digest,
    }
    with (root / "snapshots.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return record


def latest(source: str, role: str | None = None) -> dict | None:
    path = source_dir(source) / "snapshots.jsonl"
    if not path.exists():
        return None
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if role:
        rows = [row for row in rows if row.get("role") == role]
    return rows[-1] if rows else None


def verify(record: dict) -> bool:
    path = source_dir(record["source"]) / "objects" / record["sha256"]
    if not path.exists():
        return False
    return hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
