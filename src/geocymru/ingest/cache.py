# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Polite HTTP downloads with a content-addressed cache.

Adapted from the sibling footballstats project. No WAF bypass, no proxy
rotation, no headless browsers. A source that blocks us is a source we do not
use.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from geocymru.settings import USER_AGENT

TIMEOUT = httpx.Timeout(90.0, connect=20.0)
RETRY_STATUS = {429, 500, 502, 503, 504}

_last_request: dict[str, float] = {}


class SourceBlockedError(RuntimeError):
    """The source returned a page that is not the expected data."""


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _fresh(path: Path, ttl_hours: float | None) -> bool:
    if not path.exists():
        return False
    if ttl_hours is None:
        return True
    age = datetime.now(UTC).timestamp() - path.stat().st_mtime
    return age < ttl_hours * 3600


def _throttle(url: str, min_interval: float) -> None:
    host = httpx.URL(url).host
    last = _last_request.get(host)
    if last is not None:
        wait = min_interval - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
    _last_request[host] = time.monotonic()


@retry(
    retry=retry_if_exception_type((httpx.HTTPError, SourceBlockedError)),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=20),
    reraise=True,
)
def fetch(
    url: str,
    dest: Path,
    *,
    ttl_hours: float | None = 168,
    force: bool = False,
    expected_marker: str | None = None,
    method: str = "GET",
    data: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    min_interval: float = 1.0,
    timeout: float | None = None,
) -> Path:
    """Download ``url`` to ``dest`` unless a fresh copy exists.

    Writes a sidecar ``.meta.json`` with URL, timestamp, bytes and checksum.
    """
    if not force and _fresh(dest, ttl_hours):
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    request_headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        request_headers.update(headers)
    _throttle(url, min_interval)
    request_timeout = httpx.Timeout(timeout, connect=20.0) if timeout else TIMEOUT
    with httpx.Client(
        headers=request_headers,
        timeout=request_timeout,
        follow_redirects=True,
    ) as client:
        response = client.request(method, url, data=data)
        if response.status_code in RETRY_STATUS:
            raise httpx.HTTPStatusError(
                f"retryable status {response.status_code}",
                request=response.request,
                response=response,
            )
        response.raise_for_status()
        payload = response.content
        if expected_marker is not None:
            text = payload.decode("utf-8", errors="ignore").lstrip("﻿")
            if expected_marker not in text:
                raise SourceBlockedError(
                    f"{url} did not contain expected marker {expected_marker!r}; "
                    "the source may be blocking automated access"
                )
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        tmp.write_bytes(payload)
        os.replace(tmp, dest)

    meta = {
        "url": url,
        "method": method,
        "fetched_at": utc_now(),
        "bytes": len(payload),
        "sha256": sha256_bytes(payload),
        "content_type": response.headers.get("content-type", ""),
    }
    dest.with_suffix(dest.suffix + ".meta.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )
    return dest


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_stream(
    url: str,
    dest: Path,
    *,
    expected_size: int | None = None,
    force: bool = False,
    chunk_size: int = 1 << 20,
) -> Path:
    """Stream a large download with resume, then write a checksum sidecar."""
    if (
        not force
        and dest.exists()
        and expected_size is not None
        and dest.stat().st_size == expected_size
    ):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    resume = part.stat().st_size if part.exists() else 0
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if resume:
        headers["Range"] = f"bytes={resume}-"
    timeout = httpx.Timeout(connect=30.0, read=300.0, write=300.0, pool=30.0)
    with httpx.stream("GET", url, headers=headers, timeout=timeout) as response:
        if resume and response.status_code == 200:
            resume = 0
        elif resume and response.status_code != 206:
            response.raise_for_status()
        else:
            response.raise_for_status()
        mode = "ab" if resume else "wb"
        with part.open(mode) as handle:
            for chunk in response.iter_bytes(chunk_size):
                handle.write(chunk)
    os.replace(part, dest)
    meta = {
        "url": url,
        "method": "GET",
        "fetched_at": utc_now(),
        "bytes": dest.stat().st_size,
        "sha256": _sha256_file(dest),
        "content_type": "image/tiff",
    }
    dest.with_suffix(dest.suffix + ".meta.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )
    return dest


def read_meta(path: Path) -> dict[str, object]:
    meta_path = path.with_suffix(path.suffix + ".meta.json")
    if not meta_path.exists():
        return {}
    return json.loads(meta_path.read_text(encoding="utf-8"))


def cache_path(*parts: str) -> Path:
    from geocymru.settings import CACHE_DIR

    return CACHE_DIR.joinpath(*parts)
