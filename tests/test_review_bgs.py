# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "review"))

import bgs_audit  # noqa: E402  # pyright: ignore[reportMissingImports]
import portfolio_score  # noqa: E402  # pyright: ignore[reportMissingImports]

CAPABILITIES = b"""<?xml version="1.0" encoding="UTF-8"?>
<WMS_Capabilities version="1.3.0">
  <Service>
    <Title>Test service</Title>
    <AccessConstraints>Open Government Licence</AccessConstraints>
    <Fees>none</Fees>
  </Service>
  <Capability>
    <Request>
      <GetMap><Format>image/png</Format></GetMap>
      <GetFeatureInfo><Format>text/plain</Format></GetFeatureInfo>
    </Request>
    <Layer>
      <Title>Root</Title>
      <Layer>
        <Name>BGS.50k.Bedrock</Name>
        <Title>Bedrock</Title>
        <BoundingBox CRS="CRS:84" minx="-5.5" miny="51.3" maxx="-2.6" maxy="53.5"/>
      </Layer>
      <Layer>
        <Name>BGS.50k.Superficial.deposits</Name>
        <Title>Superficial</Title>
      </Layer>
    </Layer>
  </Capability>
</WMS_Capabilities>
"""


def test_parse_capabilities_records_named_layers_once() -> None:
    parsed = bgs_audit.parse_capabilities(CAPABILITIES)
    assert parsed["title"] == "Test service"
    assert parsed["access_constraints"] == "Open Government Licence"
    assert parsed["fees"] == "none"
    assert parsed["getmap_formats"] == ["image/png"]
    assert parsed["getfeatureinfo_formats"] == ["text/plain"]
    names = [layer["name"] for layer in parsed["layers"]]
    assert names == ["BGS.50k.Bedrock", "BGS.50k.Superficial.deposits"]
    assert parsed["layers"][0]["bbox"]["west"] == -5.5


def test_filter_bbox_is_inclusive() -> None:
    frame = pl.DataFrame(
        {
            "lon": [-5.5, -3.0, -2.6, -2.59],
            "lat": [51.3, 52.0, 53.5, 53.5],
        }
    )
    result = bgs_audit.filter_bbox(frame, (-5.5, 51.3, -2.6, 53.5))
    assert result.height == 3


def test_portfolio_score_uses_lower_readiness_and_zeroes_rejects() -> None:
    scored = portfolio_score.score(
        {
            "id": "test",
            "disposition": "pilot",
            "value": 5,
            "evidence_strength": 4,
            "technical_readiness": 5,
            "licence_readiness": 2,
            "risk": 2,
        }
    )
    assert scored["readiness"] == 2
    assert scored["priority"] == 20.0

    rejected = portfolio_score.score(
        {
            "id": "reject",
            "disposition": "reject",
            "value": 5,
            "evidence_strength": 5,
            "technical_readiness": 5,
            "licence_readiness": 5,
            "risk": 1,
        }
    )
    assert rejected["priority"] == 0.0
