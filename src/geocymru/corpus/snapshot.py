# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Content-addressed raw storage for corpus fetches."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from geocymru.settings import RAW_DIR

CORPUS_RAW = RAW_DIR / "corpus"


def work_slug(work_id: str) -> str:
    return work_id.split(":")[-1]


def work_dir(provider: str, work_id: str) -> Path:
    return CORPUS_RAW / provider / work_slug(work_id)


def redact_url(url: str) -> str:
    parts = urlsplit(url)
    query = "&".join(
        item
        for item in parts.query.split("&")
        if item and not item.lower().startswith(("key=", "token=", "api_key="))
    )
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def store(
    provider: str,
    work_id: str,
    role: str,
    url: str,
    data: bytes,
    content_type: str = "",
) -> dict:
    root = work_dir(provider, work_id)
    objects = root / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    path = objects / digest
    if not path.exists():
        path.write_bytes(data)
    fetched_at = datetime.now(UTC).replace(microsecond=0).isoformat()
    record = {
        "provider": provider,
        "work_id": work_id,
        "role": role,
        "url": redact_url(url),
        "fetched_at": fetched_at,
        "bytes": len(data),
        "sha256": digest,
        "content_type": content_type,
    }
    with (root / "snapshots.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return record


def write_manifest(provider: str, work_id: str, roles: dict[str, dict]) -> Path:
    root = work_dir(provider, work_id)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "manifest.json"
    path.write_text(json.dumps(roles, indent=2, sort_keys=True), encoding="utf-8")
    return path


def read_manifest(provider: str, work_id: str) -> dict:
    path = work_dir(provider, work_id) / "manifest.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def object_path(provider: str, work_id: str, digest: str) -> Path:
    return work_dir(provider, work_id) / "objects" / digest
