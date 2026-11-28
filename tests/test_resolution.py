# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.normalize.entity_resolution import UnionFind


def test_same_source_cannot_merge():
    uf = UnionFind(3, 300, ["minescan", "minescan", "wikidata"])
    positions = {0: (0.0, 0.0), 1: (10.0, 10.0), 2: (20.0, 20.0)}
    assert uf.union(0, 1, positions) is False
    assert uf.find(0) != uf.find(1)


def test_cross_source_merges():
    uf = UnionFind(2, 300, ["minescan", "metal_mines"])
    positions = {0: (0.0, 0.0), 1: (50.0, 50.0)}
    assert uf.union(0, 1, positions) is True
    assert uf.find(0) == uf.find(1)


def test_cluster_diameter_is_bounded():
    uf = UnionFind(2, 100, ["minescan", "metal_mines"])
    positions = {0: (0.0, 0.0), 1: (200.0, 0.0)}
    assert uf.union(0, 1, positions) is False
