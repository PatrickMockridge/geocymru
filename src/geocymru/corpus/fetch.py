# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Fetch rights-cleared corpus works into immutable raw storage."""

from __future__ import annotations

import json
from urllib.parse import quote

import httpx

from geocymru.corpus.models import Work
from geocymru.corpus.snapshot import read_manifest, store, work_dir, write_manifest
from geocymru.settings import USER_AGENT

TIMEOUT = httpx.Timeout(120.0, connect=30.0)


class CorpusFetchError(ValueError):
    pass


def _get(url: str) -> httpx.Response:
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    with httpx.Client(headers=headers, timeout=TIMEOUT, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()
        return response


def _internet_archive(work: Work, force: bool) -> dict[str, dict]:
    item = work.repository.provider_id
    if not item:
        raise CorpusFetchError(f"{work.work_id}: missing Internet Archive id")
    meta_url = f"https://archive.org/metadata/{item}"
    meta = _get(meta_url).json()
    files = meta.get("files", [])
    names = [row.get("name", "") for row in files]
    text_name = next((name for name in names if name.endswith("_djvu.xml")), "")
    if not text_name:
        text_name = next((name for name in names if name.endswith("_djvu.txt")), "")
    if not text_name:
        raise CorpusFetchError(f"{work.work_id}: no OCR text file in item {item}")
    text_url = f"https://archive.org/download/{item}/{quote(text_name)}"
    roles: dict[str, dict] = {}
    roles["metadata"] = store(
        work.repository.provider,
        work.work_id,
        "metadata",
        meta_url,
        json.dumps(meta, sort_keys=True).encode("utf-8"),
        "application/json",
    )
    text = _get(text_url)
    roles["text"] = store(
        work.repository.provider,
        work.work_id,
        "text",
        text_url,
        text.content,
        text.headers.get("content-type", "application/octet-stream"),
    )
    return roles


def _pdf(work: Work, force: bool) -> dict[str, dict]:
    url = work.repository.item_url
    if not url:
        raise CorpusFetchError(f"{work.work_id}: missing PDF url")
    response = _get(url)
    return {
        "text": store(
            work.repository.provider,
            work.work_id,
            "text",
            url,
            response.content,
            response.headers.get("content-type", "application/pdf"),
        )
    }


def _earthwise(work: Work, force: bool) -> dict[str, dict]:
    page = work.repository.provider_id
    url = f"https://earthwise.bgs.ac.uk/index.php?title={quote(page)}&action=raw"
    response = _get(url)
    return {
        "text": store(
            work.repository.provider,
            work.work_id,
            "text",
            url,
            response.content,
            response.headers.get("content-type", "text/plain"),
        )
    }


def fetch_work(work: Work, force: bool = False) -> dict[str, dict]:
    if work.curation_status != "indexed":
        raise CorpusFetchError(f"{work.work_id}: citation-only works are never fetched")
    existing = read_manifest(work.repository.provider, work.work_id)
    if existing and existing.get("text") and not force:
        return existing
    provider = work.repository.provider
    if provider == "internet_archive":
        roles = _internet_archive(work, force)
    elif provider == "pdf":
        roles = _pdf(work, force)
    elif provider == "bgs_earthwise":
        roles = _earthwise(work, force)
    else:
        raise CorpusFetchError(f"{work.work_id}: provider {provider!r} is not implemented")
    expected = work.checksum.expected_sha256
    if expected and roles["text"]["sha256"] != expected:
        raise CorpusFetchError(
            f"{work.work_id}: checksum {roles['text']['sha256']} does not match {expected}"
        )
    write_manifest(provider, work.work_id, roles)
    return roles


def fetch_all(works: list[Work], force: bool = False) -> dict[str, int]:
    fetched = 0
    skipped = 0
    for work in works:
        if work.curation_status != "indexed":
            skipped += 1
            continue
        if read_manifest(work.repository.provider, work.work_id).get("text") and not force:
            skipped += 1
            continue
        fetch_work(work, force=force)
        fetched += 1
    return {"fetched": fetched, "skipped": skipped}


def raw_root(work: Work):
    return work_dir(work.repository.provider, work.work_id)
