# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGPL_SHA256 = "0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_licence_is_canonical_agpl() -> None:
    digest = hashlib.sha256((ROOT / "LICENSE").read_bytes()).hexdigest()
    assert digest == AGPL_SHA256
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in read("LICENSE")
    assert "Version 3, 19 November 2007" in read("LICENSE")


def test_notice_states_code_scope_and_source_offer() -> None:
    notice = read("NOTICE")
    assert "Copyright (C) 2025-2026 Patrick Mockridge" in notice
    assert "AGPL-3.0-or-later" in notice
    assert "Corresponding Source" in notice
    assert "DATA_LICENSE.md" in notice


def test_community_documents_exist_and_name_the_policy() -> None:
    conduct = read("CODE_OF_CONDUCT.md")
    assert "Contributor Covenant" in conduct
    assert "patrickmockridge@gmail.com" in conduct

    contributing = read("CONTRIBUTING.md")
    assert "AGPL-3.0-or-later" in contributing
    assert "make web-check" in contributing

    security = read("SECURITY.md")
    assert "security/advisories" in security


def test_package_metadata_and_docs_link_the_standard() -> None:
    assert 'license = "AGPL-3.0-or-later"' in read("pyproject.toml")
    assert '"license": "AGPL-3.0-or-later"' in read("web/package.json")
    assert "rendering-standard.md" in read("docs/SUMMARY.md")

    readme = read("README.md")
    for name in (
        "LICENSE",
        "NOTICE",
        "CODE_OF_CONDUCT.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "AUTHORS.md",
        "CHANGELOG.md",
        "docs/rendering-standard.md",
    ):
        assert name in readme


def test_ci_workflow_is_data_free() -> None:
    workflow = read(".github/workflows/ci.yml")
    assert "make web-check" in workflow
    assert "make test" in workflow
    assert "geocymru validate" not in workflow
    assert "web-e2e" not in workflow


def test_changelog_and_authors() -> None:
    changelog = read("CHANGELOG.md")
    assert changelog.startswith("# Changelog")
    assert "Keep a Changelog" in changelog
    assert "## [Unreleased]" in changelog
    assert "## [0.1.0] - 2026-11-28" in changelog

    authors = read("AUTHORS.md")
    assert "Patrick Mockridge" in authors
    assert "AGPL-3.0-or-later" in authors
