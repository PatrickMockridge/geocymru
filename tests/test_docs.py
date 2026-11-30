# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""The published handbook is a closed, link-checked mdBook source tree."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SUMMARY = DOCS / "SUMMARY.md"

LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE = re.compile(r"`[^`]*`")
EXTERNAL = ("http://", "https://", "mailto:", "#")


def summary_targets() -> list[str]:
    text = SUMMARY.read_text(encoding="utf-8")
    targets: list[str] = []
    for target in LINK.findall(text):
        target = target.split(" ", 1)[0].strip()
        if target.startswith(EXTERNAL):
            continue
        targets.append(target)
    return targets


def test_summary_chapters_exist_and_stay_in_the_book() -> None:
    targets = summary_targets()
    assert targets, "SUMMARY.md has no chapters"
    for target in targets:
        assert target.endswith(".md"), f"SUMMARY chapter is not Markdown: {target}"
        path = (DOCS / target).resolve()
        assert path.is_relative_to(DOCS.resolve()), f"chapter escapes docs/: {target}"
        assert path.is_file(), f"missing SUMMARY chapter: {target}"


def test_every_public_markdown_file_is_a_chapter() -> None:
    targets = {str((DOCS / target).resolve()) for target in summary_targets()}
    for path in DOCS.rglob("*.md"):
        if path == SUMMARY:
            continue
        assert str(path.resolve()) in targets, f"orphan chapter: {path.relative_to(ROOT)}"


def test_internal_papers_are_outside_the_book_source() -> None:
    assert not (DOCS / "reviews").exists()
    assert (ROOT / "docs-internal" / "reviews").is_dir()
    assert (ROOT / "docs-internal" / "audits" / "audit-precious-v1.md").is_file()
    for target in summary_targets():
        assert "docs-internal" not in target, f"SUMMARY points at internal material: {target}"


def test_relative_chapter_links_resolve() -> None:
    for path in DOCS.rglob("*.md"):
        if path == SUMMARY:
            continue
        text = path.read_text(encoding="utf-8")
        text = FENCE.sub("", text)
        text = INLINE_CODE.sub("", text)
        for target in LINK.findall(text):
            target = target.split(" ", 1)[0].strip()
            if target.startswith(EXTERNAL) or ":" in target.split("/", 1)[0]:
                continue
            target = target.split("#", 1)[0].split("?", 1)[0]
            if not target.endswith(".md"):
                continue
            resolved = (path.parent / target).resolve()
            assert resolved.is_relative_to(DOCS.resolve()), (
                f"{path.relative_to(ROOT)} links outside docs/: {target}"
            )
            assert resolved.is_file(), (
                f"{path.relative_to(ROOT)} links to a missing chapter: {target}"
            )
