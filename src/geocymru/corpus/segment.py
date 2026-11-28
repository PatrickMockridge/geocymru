# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Page and passage segmentation."""

from __future__ import annotations

import re
from dataclasses import dataclass

from geocymru.corpus.welsh import clean_text, normalise

MIN_CHARS = 300
MAX_CHARS = 1200
HARD_MAX = 2000
SENTENCE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Passage:
    passage_id: str
    work_id: str
    page_no: int
    page_label: str
    para_no: int
    char_start: int
    char_end: int
    locator: str
    text: str
    text_norm: str


def _split_long(value: str) -> list[str]:
    if len(value) <= HARD_MAX:
        return [value]
    sentences = SENTENCE.split(value)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > MAX_CHARS and current:
            chunks.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks or [value[:HARD_MAX]]


def segment_page(
    work_id: str,
    page_no: int,
    page_label: str,
    text: str,
) -> list[Passage]:
    cleaned = clean_text(text)
    if not cleaned:
        return []
    raw_parts = [part.strip() for part in re.split(r"\n\s*\n", cleaned) if part.strip()]
    merged: list[str] = []
    buffer = ""
    for part in raw_parts:
        candidate = f"{buffer}\n\n{part}".strip() if buffer else part
        if buffer and len(candidate) < MIN_CHARS:
            buffer = candidate
            continue
        if buffer:
            merged.append(buffer)
        buffer = part
    if buffer:
        merged.append(buffer)

    passages: list[Passage] = []
    cursor = 0
    para_no = 1
    for part in merged:
        for chunk in _split_long(part):
            start = cleaned.find(chunk, cursor)
            if start < 0:
                start = cursor
            end = start + len(chunk)
            passages.append(
                Passage(
                    passage_id=f"{work_id}:p{page_no}:{para_no}",
                    work_id=work_id,
                    page_no=page_no,
                    page_label=page_label,
                    para_no=para_no,
                    char_start=start,
                    char_end=end,
                    locator=f"p. {page_label} para {para_no}",
                    text=chunk,
                    text_norm=normalise(chunk),
                )
            )
            cursor = end
            para_no += 1
    return passages
