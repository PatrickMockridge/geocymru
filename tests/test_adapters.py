# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from pathlib import Path

from geocymru.ingest import datamapwales

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_minescan_fixture():
    records = datamapwales.parse_layer("minescan", FIXTURES / "minescan.geojson")
    assert len(records) == 1
    record = records[0]
    assert record.name == "Abbey Consols"
    assert record.aliases == ["Florida"]
    assert record.source_record_id == "minescan:M1:SN743661"
    assert record.site_type == "workings"
    assert record.commodities == ["PB", "ZN", "AG"]
    assert record.lat is not None and 51.3 < record.lat < 53.5
    assert record.lon is not None and -5.5 < record.lon < -2.6
    assert record.licence_lane == "open"


def test_parse_metal_mines_fixture():
    records = datamapwales.parse_layer("metal_mines", FIXTURES / "metal_mines.geojson")
    assert len(records) == 1
    record = records[0]
    assert record.name == "ABBEY CONSOLS"
    assert record.source_record_id == "metal_mines:M0423"
    assert record.commodities == ["PB", "ZN"]
    assert (record.first_year, record.last_year) == (1850, 1890)
