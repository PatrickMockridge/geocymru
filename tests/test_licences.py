# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.publish.publish import published_licenses


def test_package_licences_cover_published_lanes_and_exclude_restricted() -> None:
    sources = {
        "open": {
            "lane": "open",
            "publication_allowed": True,
            "licence": "OGL-3.0",
            "licence_url": "https://example.test/ogl",
        },
        "osm": {
            "lane": "open_sharealike",
            "publication_allowed": True,
            "licence": "ODbL-1.0",
            "licence_url": "https://example.test/odbl",
        },
        "wikipedia": {
            "lane": "derived_display",
            "publication_allowed": True,
            "licence": "CC-BY-SA-4.0",
            "licence_url": "https://example.test/cc-by-sa",
        },
        "archive": {
            "lane": "per_item",
            "publication_allowed": True,
            "licence": "per-item",
            "licence_url": "",
        },
        "restricted": {
            "lane": "citation",
            "publication_allowed": False,
            "licence": "restricted",
            "licence_url": "",
        },
        "unpublished": {
            "lane": "open",
            "publication_allowed": False,
            "licence": "CC0-1.0",
            "licence_url": "https://example.test/cc0",
        },
    }

    result = published_licenses(sources)

    assert [item["name"] for item in result] == [
        "CC-BY-SA-4.0",
        "ODbL-1.0",
        "OGL-3.0",
        "public-domain",
    ]
    assert result == published_licenses(sources)
