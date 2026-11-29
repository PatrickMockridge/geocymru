# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import numpy as np
import pytest

from geocymru.normalize import soil_atlas

GRID = b"""ncols 2
nrows 2
xllcorner 1000.0
yllcorner 2000.0
cellsize 1000.0
NODATA_value -1
1.5 2.5
-1 4.5
"""


def test_element_order_is_52_unique():
    assert len(soil_atlas.ELEMENTS) == 52
    assert len(set(soil_atlas.ELEMENTS)) == 52
    assert "Au" not in soil_atlas.ELEMENTS
    assert "Ag" in soil_atlas.ELEMENTS


def test_read_ascii_grid_parses_header_and_values():
    header, values = soil_atlas.read_ascii_grid(GRID)
    assert header["ncols"] == 2
    assert header["nrows"] == 2
    assert header["cellsize"] == 1000.0
    assert values.shape == (2, 2)
    assert values[0, 0] == 1.5
    assert values[1, 0] == -1.0
    assert values[1, 1] == 4.5


def test_read_ascii_grid_rejects_wrong_value_count():
    with pytest.raises(ValueError):
        soil_atlas.read_ascii_grid(b"ncols 2\nnrows 2\ncellsize 1\n1 2 3\n")


def test_grid_origin_accepts_centre_header():
    header = {"xllcenter": 1500.0, "yllcenter": 2500.0, "cellsize": 1000.0}
    assert soil_atlas.grid_origin(header) == (1000.0, 2000.0)


def test_member_matches_case_insensitively():
    names = ["Ag_grid.txt", "Pb_grid.txt", "acknowledgements_and_licence.txt"]
    assert soil_atlas._member(names, "ag") == "Ag_grid.txt"
    assert soil_atlas._member(names, "Pb") == "Pb_grid.txt"


def test_stats_ignores_nan():
    stat = soil_atlas._stats(np.array([1.0, np.nan, 3.0]))
    assert stat["count"] == 2
    assert stat["median"] == 2.0
    assert stat["max"] == 3.0
