# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Typed models for the source corpus."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

RIGHTS_STATUSES = (
    "public_domain",
    "cc0",
    "cc_by",
    "cc_by_sa",
    "ogl",
    "in_copyright",
    "permission",
    "unknown",
)
ALLOWED_INDEXED_RIGHTS = {"public_domain", "cc0", "cc_by", "cc_by_sa", "ogl"}
PROVIDERS = (
    "internet_archive",
    "hathitrust",
    "wikisource",
    "bgs_earthwise",
    "bhl",
    "google_books",
    "pdf",
)
ACCESS_MODES = ("full_text", "page_images", "metadata_only", "citation_only")
CURATION_STATUSES = ("indexed", "citation_only", "rights_blocked")


class Rights(BaseModel):
    status: Literal[
        "public_domain",
        "cc0",
        "cc_by",
        "cc_by_sa",
        "ogl",
        "in_copyright",
        "permission",
        "unknown",
    ]
    jurisdiction: str = ""
    basis: str = ""
    licence: str = ""
    licence_url: str = ""
    evidence_url: str = ""
    determined_by: str = "curator"
    determined_on: str = ""


class Repository(BaseModel):
    provider: Literal[
        "internet_archive",
        "hathitrust",
        "wikisource",
        "bgs_earthwise",
        "bhl",
        "google_books",
        "pdf",
    ]
    provider_id: str = ""
    item_url: str = ""
    access_mode: Literal["full_text", "page_images", "metadata_only", "citation_only"] = (
        "citation_only"
    )
    text_source: str = ""


class Checksum(BaseModel):
    expected_sha256: str = ""
    bytes: int = 0


class Work(BaseModel):
    work_id: str
    citation_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    publisher: str = ""
    edition: str = ""
    language: str = "en"
    rights: Rights
    repository: Repository
    checksum: Checksum = Field(default_factory=Checksum)
    relevance: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    tier: Literal[1, 2, 3] = 3
    scope: Literal["national", "regional", "site"] = "regional"
    curation_status: Literal["indexed", "citation_only", "rights_blocked"] = "citation_only"
    note: str = ""

    @model_validator(mode="after")
    def _rights_gate(self) -> Work:
        if self.curation_status == "indexed":
            if self.rights.status not in ALLOWED_INDEXED_RIGHTS:
                raise ValueError("indexed work has non-open rights")
            if self.repository.access_mode not in {"full_text", "page_images"}:
                raise ValueError("indexed work needs full text or page images")
        if self.rights.status in {"in_copyright", "permission", "unknown"}:
            if self.curation_status == "indexed":
                raise ValueError("in-copyright work cannot be indexed")
            if self.repository.access_mode != "citation_only":
                raise ValueError("in-copyright work must be citation_only")
        return self


class Excluded(BaseModel):
    work_id: str = ""
    title: str = ""
    reason: str
    rights_url: str = ""


class Takedown(BaseModel):
    work_id: str
    received: str
    basis: str
    action: Literal["remove_text", "remove_work", "citation_only"] = "remove_text"
    note: str = ""


class CorpusConfig(BaseModel):
    works: list[Work] = Field(default_factory=list)
    excluded: list[Excluded] = Field(default_factory=list)
    takedowns: list[Takedown] = Field(default_factory=list)
