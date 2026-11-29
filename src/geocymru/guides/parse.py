# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Restricted Markdown-lite parser for guide bodies.

The parser emits typed blocks and spans. React renders those spans as text
nodes; no HTML is ever produced or trusted.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any
from urllib.parse import parse_qs

from geocymru.guides.models import GuideParseError

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CITATION_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
RAW_HTML = re.compile(r"<[A-Za-z/!]")
WHITESPACE = re.compile(r"\s")
INFERENCE_FIELDS = ("Basis", "Confidence", "Caveat")
INFERENCE_FIELD = re.compile(r"^\*\*(Basis|Confidence|Caveat):\*\*\s+(.+)$")


def _slug(value: str, what: str) -> str:
    if not SLUG.fullmatch(value):
        raise GuideParseError(f"{what} is not a lower-case slug: {value!r}")
    return value


def _citation(value: str) -> str:
    if not CITATION_ID.fullmatch(value):
        raise GuideParseError(f"citation id is not valid: {value!r}")
    return value


def _query(value: str, allowed: set[str]) -> dict[str, str]:
    parsed = parse_qs(value, keep_blank_values=True, strict_parsing=False)
    if not parsed:
        raise GuideParseError("empty link query")
    result: dict[str, str] = {}
    for key, values in parsed.items():
        if key not in allowed:
            raise GuideParseError(f"unknown link query key: {key!r}")
        if len(values) != 1:
            raise GuideParseError(f"link query key {key!r} must appear once")
        result[key] = values[0]
    return result


def parse_target(target: str) -> dict[str, Any]:
    """Parse a link target into the published typed target shape."""
    target = target.strip()
    if not target:
        raise GuideParseError("empty link target")
    if target.startswith("https://"):
        if WHITESPACE.search(target):
            raise GuideParseError("external link contains whitespace")
        return {
            "kind": "external",
            "id": "",
            "stop": 0,
            "section": "",
            "href": target,
        }
    if target.startswith("http://") or target.startswith("//"):
        raise GuideParseError("guide links must use https, not http or protocol-relative URLs")
    scheme, separator, rest = target.partition(":")
    if not separator or not scheme:
        raise GuideParseError(f"link target has no recognised scheme: {target!r}")
    if scheme == "state":
        return {
            "kind": "state",
            "id": _slug(rest, "state id"),
            "stop": 0,
            "section": "",
            "href": "",
        }
    if scheme == "cite":
        return {
            "kind": "citation",
            "id": _citation(rest),
            "stop": 0,
            "section": "",
            "href": "",
        }
    if scheme in {"theme", "guide"}:
        path, marker, query = rest.partition("?")
        if scheme == "theme":
            stop = 0
            if marker:
                values = _query(query, {"stop"})
                try:
                    stop = int(values["stop"])
                except ValueError as exc:
                    raise GuideParseError("theme stop must be an integer") from exc
                if not 0 <= stop <= 20:
                    raise GuideParseError("theme stop must be between 0 and 20")
            return {
                "kind": "theme",
                "id": _slug(path, "theme slug"),
                "stop": stop,
                "section": "",
                "href": "",
            }
        section = ""
        if marker:
            values = _query(query, {"section"})
            section = _slug(values["section"], "guide section")
        return {
            "kind": "guide",
            "id": _slug(path, "guide slug"),
            "stop": 0,
            "section": section,
            "href": "",
        }
    if scheme in {"javascript", "data", "mailto", "file"}:
        raise GuideParseError(f"unsafe link scheme: {scheme}")
    raise GuideParseError(f"unknown link scheme: {scheme}")


def _flush(buffer: list[str], spans: list[dict[str, Any]]) -> None:
    if not buffer:
        return
    text = "".join(buffer)
    buffer.clear()
    if text:
        spans.append({"kind": "text", "text": text})


def parse_inline(value: str) -> list[dict[str, Any]]:
    """Parse bold, italic and typed links into a span list."""
    if RAW_HTML.search(value):
        raise GuideParseError("raw HTML is not allowed in guide prose")
    spans: list[dict[str, Any]] = []
    buffer: list[str] = []
    index = 0
    while index < len(value):
        if value.startswith("**", index):
            end = value.find("**", index + 2)
            if end < 0:
                raise GuideParseError("unbalanced bold marker")
            inner = value[index + 2 : end]
            if not inner.strip():
                raise GuideParseError("empty bold span")
            _flush(buffer, spans)
            spans.append(
                {
                    "kind": "strong",
                    "text": plain_text(parse_inline(inner)),
                    "spans": parse_inline(inner),
                }
            )
            index = end + 2
            continue
        if value[index] == "*":
            end = value.find("*", index + 1)
            if end < 0:
                raise GuideParseError("unbalanced italic marker")
            inner = value[index + 1 : end]
            if not inner.strip():
                raise GuideParseError("empty italic span")
            _flush(buffer, spans)
            spans.append(
                {
                    "kind": "em",
                    "text": plain_text(parse_inline(inner)),
                    "spans": parse_inline(inner),
                }
            )
            index = end + 1
            continue
        if value[index] == "[":
            label_end = value.find("](", index + 1)
            if label_end < 0:
                raise GuideParseError("unbalanced link label")
            target_end = value.find(")", label_end + 2)
            if target_end < 0:
                raise GuideParseError("unbalanced link target")
            label = value[index + 1 : label_end]
            target = value[label_end + 2 : target_end]
            if not label.strip():
                raise GuideParseError("empty link label")
            _flush(buffer, spans)
            inner = parse_inline(label)
            spans.append(
                {
                    "kind": "link",
                    "text": plain_text(inner),
                    "spans": inner,
                    "link": parse_target(target),
                }
            )
            index = target_end + 1
            continue
        buffer.append(value[index])
        index += 1
    _flush(buffer, spans)
    if not spans:
        raise GuideParseError("empty inline text")
    return spans


def plain_text(spans: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for span in spans:
        kind = span.get("kind")
        if kind == "text":
            parts.append(str(span.get("text", "")))
        elif kind in {"strong", "em", "link"}:
            nested = span.get("spans")
            if isinstance(nested, list):
                parts.append(plain_text(nested))
            else:
                parts.append(str(span.get("text", "")))
    return "".join(parts)


def parse_body(body: str) -> list[dict[str, Any]]:
    """Parse a guide body into typed blocks."""
    text = body.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise GuideParseError("guide section body is empty")
    blocks: list[dict[str, Any]] = []
    for raw in re.split(r"\n\s*\n", text):
        lines = [line.rstrip() for line in raw.split("\n") if line.strip()]
        if not lines:
            continue
        if lines[0].startswith("## ") and not lines[0].startswith("### "):
            raise GuideParseError("use '###' for subheads; section titles live in YAML")
        if lines[0].startswith("### "):
            for line in lines:
                if not line.startswith("### "):
                    raise GuideParseError("a subhead block must contain only '###' lines")
                title = line[4:].strip()
                if not title:
                    raise GuideParseError("empty subhead")
                blocks.append(
                    {
                        "kind": "subhead",
                        "tone": "note",
                        "spans": parse_inline(title),
                    }
                )
            continue
        if all(line.startswith("- ") for line in lines):
            items = []
            for line in lines:
                item = line[2:].strip()
                if not item:
                    raise GuideParseError("empty list item")
                items.append(parse_inline(item))
            blocks.append({"kind": "list", "items": items})
            continue
        if any(line.startswith("!>") for line in lines):
            if not all(line.startswith("!> ") for line in lines):
                raise GuideParseError(
                    "an inference block must contain only '!> ' lines"
                )
            values: dict[str, list[dict[str, Any]]] = {}
            order: list[str] = []
            for line in lines:
                content = line[3:].strip()
                match = INFERENCE_FIELD.fullmatch(content)
                if not match:
                    raise GuideParseError(
                        "an inference line must be **Basis:**, **Confidence:** "
                        "or **Caveat:** followed by text"
                    )
                field, value = match.groups()
                if field in values:
                    raise GuideParseError(f"duplicate inference field: {field}")
                values[field] = parse_inline(value)
                order.append(field)
            if tuple(order) != INFERENCE_FIELDS:
                raise GuideParseError(
                    "an inference block must contain Basis, Confidence and "
                    "Caveat, in that order"
                )
            blocks.append(
                {
                    "kind": "inference",
                    "label": "GeoCymru inference",
                    "basis": values["Basis"],
                    "confidence": values["Confidence"],
                    "caveat": values["Caveat"],
                }
            )
            continue
        if all(line.startswith("> ") for line in lines):
            joined = " ".join(line[2:].strip() for line in lines)
            if not joined:
                raise GuideParseError("empty callout")
            blocks.append(
                {
                    "kind": "callout",
                    "tone": "note",
                    "spans": parse_inline(joined),
                }
            )
            continue
        joined = " ".join(line.strip() for line in lines)
        blocks.append(
            {
                "kind": "paragraph",
                "tone": "note",
                "spans": parse_inline(joined),
            }
        )
    if not blocks:
        raise GuideParseError("guide section body has no blocks")
    return blocks


def iter_links(blocks: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    """Yield every typed link in a parsed block list."""

    def spans(values: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
        for span in values:
            if span.get("kind") == "link":
                link = span.get("link")
                if isinstance(link, dict):
                    yield link
            nested = span.get("spans")
            if isinstance(nested, list):
                yield from spans(nested)

    for block in blocks:
        values = block.get("spans")
        if isinstance(values, list):
            yield from spans(values)
        items = block.get("items")
        if isinstance(items, list):
            for item in items:
                if isinstance(item, list):
                    yield from spans(item)
        for key in ("basis", "confidence", "caveat"):
            field = block.get(key)
            if isinstance(field, list):
                yield from spans(field)
