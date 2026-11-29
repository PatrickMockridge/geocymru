# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Production records, reporting units and reconciled estimates."""

from __future__ import annotations

import collections
import json
import math

import numpy as np
import polars as pl

from geocymru.precious.models import PreciousConfig, ProductionEntry

OZ_PER_GRAM = 1 / 31.1034768
INTERVAL_QUANTILES = (0.10, 0.50, 0.90)
UNDERREPORTING_UPLIFT_MEDIAN = 0.08
UNDERREPORTING_UPLIFT_SIGMA = 0.8

PARENTS = {
    "au-harlech-dome": {
        "record_id": "rec:harlech-gold",
        "unit_id": "unit:harlech-gold",
        "commodity": "AU",
        "children": ["unit:harlech-gold"],
    },
    "ag-central-wales": {
        "record_id": "rec:central-wales-silver",
        "unit_id": "unit:central-wales",
        "commodity": "AG",
        "children": [
            "unit:rheidol-valley",
            "unit:ystwyth-valley",
            "unit:goginan-melindwr",
            "unit:dylife",
            "unit:van-llanidloes",
            "unit:nantymwyn",
        ],
    },
    "ag-halkyn-minera": {
        "record_id": "rec:ne-wales-silver",
        "unit_id": "unit:ne-wales",
        "commodity": "AG",
        "children": ["unit:ne-wales"],
    },
    "ag-anglesey-parys": {
        "record_id": "rec:parys-silver",
        "unit_id": "unit:parys",
        "commodity": "AG",
        "children": ["unit:parys"],
    },
    "au-dolaucothi": {
        "record_id": "rec:dolaucothi-gold",
        "unit_id": "unit:dolaucothi",
        "commodity": "AU",
        "children": ["unit:dolaucothi"],
    },
}

PRIOR_ONLY_UNITS = {
    "unit:great-orme": ("AG", "carbonate_hosted_cu_ag"),
    "unit:llangynog": ("AG", "polymetallic_vein_ag"),
    "unit:llanrwst": ("AG", "polymetallic_vein_ag"),
}


def _quantiles(draw: np.ndarray) -> tuple[float, float, float]:
    p10, p50, p90 = (
        float(value) for value in np.quantile(draw, INTERVAL_QUANTILES)
    )
    return p10, p50, p90


def _row(
    *,
    estimate_id: str,
    scope: str,
    unit_id: str,
    parent_record_id: str,
    region_id: str,
    commodity: str,
    tier: str,
    recorded_oz: float,
    draw: np.ndarray,
    prior_only: bool,
    allocation_share: float,
    unallocated: bool,
    anchors: int,
    assumptions: dict,
    confidence: float,
    citation_ids: str,
    basis: str,
) -> dict:
    p10, p50, p90 = _quantiles(draw)
    return {
        "estimate_id": estimate_id,
        "scope": scope,
        "unit_id": unit_id,
        "parent_record_id": parent_record_id,
        "region_id": region_id,
        "commodity": commodity,
        "tier": tier,
        "recorded_oz": round(float(recorded_oz), 2),
        "p10_oz": round(p10, 2),
        "p50_oz": round(p50, 2),
        "p90_oz": round(p90, 2),
        "mean_oz": round(float(np.mean(draw)), 2),
        "n_draws": len(draw),
        "method": "bayesian_monte_carlo",
        "prior_only": bool(prior_only),
        "allocation_share": round(float(allocation_share), 4),
        "unallocated": bool(unallocated),
        "anchors": int(anchors),
        "assumptions": json.dumps(assumptions, sort_keys=True),
        "confidence": round(min(0.85, confidence), 2),
        "citation_ids": citation_ids,
        "basis": basis,
        "_draw": draw,
    }


def build_estimates(
    config: PreciousConfig,
    site_units: pl.DataFrame,
) -> tuple[list[dict], list[dict], list[dict]]:
    rng = np.random.default_rng(config.assumptions.model.seed)
    draws = config.assumptions.model.draws
    site_unit = {
        row["site_id"]: row["unit_id"]
        for row in site_units.to_dicts()
        if row["unit_id"] and row["unit_id"] != "unit:unassigned"
    }
    entries = config.production
    anchor_rows: list[dict] = []
    rows: list[dict] = []
    validation: list[dict] = []

    for parent_key, parent in PARENTS.items():
        parent_entries = [entry for entry in entries if entry.accounting_unit == parent_key]
        aggregates = [
            entry
            for entry in parent_entries
            if entry.scope != "site"
            and entry.estimate_kind in {"recorded_total", "recorded_sample"}
        ]
        grade_entries = [entry for entry in parent_entries if entry.estimate_kind == "grade_based"]
        scenarios = [entry for entry in parent_entries if entry.estimate_kind == "scenario"]
        site_entries = [entry for entry in parent_entries if entry.scope == "site"]
        unit_anchors: dict[str, float] = collections.defaultdict(float)
        for entry in site_entries:
            if not entry.site_id or entry.ounces is None:
                continue
            unit_id = site_unit.get(entry.site_id, "unit:unassigned")
            unit_anchors[unit_id] += float(entry.ounces)
            anchor_rows.append(
                {
                    "site_id": entry.site_id,
                    "unit_id": unit_id,
                    "parent_record_id": parent["record_id"],
                    "commodity": entry.commodity,
                    "recorded_oz": float(entry.ounces),
                    "period_start": entry.period_start,
                    "period_end": entry.period_end,
                    "quality": entry.quality,
                    "citation_ids": ";".join(entry.citation_ids),
                }
            )
        total_site_anchor = sum(unit_anchors.values())
        recorded_parent = sum(float(entry.ounces or 0.0) for entry in aggregates)
        if grade_entries:
            grade = grade_entries[0]
            tonnes = rng.uniform(
                float(grade.tonnes_low or 0.0),
                float(grade.tonnes_high or grade.tonnes_low or 0.0),
                draws,
            )
            grade_draw = rng.triangular(
                float(grade.grade_low_g_t or 0.0),
                float(grade.grade_mid_g_t or grade.grade_low_g_t or 0.0),
                float(grade.grade_high_g_t or grade.grade_mid_g_t or 0.0),
                draws,
            )
            total_draw = tonnes * grade_draw * OZ_PER_GRAM
            tier = "grade_based"
            prior_only = parent_key == "ag-anglesey-parys"
            confidence = 0.45 if prior_only else 0.55
            assumptions = {
                "tonnes_low": grade.tonnes_low,
                "tonnes_high": grade.tonnes_high,
                "grade_low_g_t": grade.grade_low_g_t,
                "grade_mid_g_t": grade.grade_mid_g_t,
                "grade_high_g_t": grade.grade_high_g_t,
                "draws": draws,
                "seed": config.assumptions.model.seed,
                "note": "grade-based model, not a recorded total",
            }
        elif aggregates:
            aggregate = aggregates[0]
            recorded = float(aggregate.ounces or total_site_anchor)
            uplift = rng.lognormal(
                mean=math.log(UNDERREPORTING_UPLIFT_MEDIAN),
                sigma=UNDERREPORTING_UPLIFT_SIGMA,
                size=draws,
            )
            total_draw = recorded * (1 + uplift)
            tier = "anchored"
            prior_only = False
            confidence = 0.7
            assumptions = {
                "recorded_oz": recorded,
                "underreporting_uplift_median": UNDERREPORTING_UPLIFT_MEDIAN,
                "underreporting_uplift_sigma": UNDERREPORTING_UPLIFT_SIGMA,
                "draws": draws,
                "seed": config.assumptions.model.seed,
            }
        elif scenarios:
            for scenario in scenarios:
                constant = np.full(draws, float(scenario.ounces or 0.0))
                rows.append(
                    _row(
                        estimate_id=f"pest:scenario:{parent['unit_id']}:{scenario.id.split(':')[-1]}",
                        scope="scenario",
                        unit_id=parent["unit_id"],
                        parent_record_id=parent["record_id"],
                        region_id=parent["unit_id"],
                        commodity=parent["commodity"],
                        tier="scenario",
                        recorded_oz=0.0,
                        draw=constant,
                        prior_only=True,
                        allocation_share=0.0,
                        unallocated=False,
                        anchors=0,
                        assumptions={"scenario": scenario.id, "draws": draws},
                        confidence=0.3,
                        citation_ids=";".join(scenario.citation_ids),
                        basis=f"scenario:{scenario.id}",
                    )
                )
            validation.append(
                {
                    "unit_id": parent["unit_id"],
                    "parent_record_id": parent["record_id"],
                    "n_anchors": 0,
                    "recorded_oz": 0.0,
                    "p50_oz": None,
                    "capture": None,
                    "status": "scenario_only",
                }
            )
            continue
        else:
            continue

        children = parent["children"]
        share_sum = 0.0
        child_draws: dict[str, np.ndarray] = {}
        for child in children:
            anchor = unit_anchors.get(child, 0.0)
            if len(children) == 1:
                share = 1.0
            elif recorded_parent > 0:
                share = anchor / recorded_parent
            else:
                share = 0.0
            share_sum += share
            draw = total_draw * share if share > 0 else np.zeros(draws)
            child_draws[child] = draw
            rows.append(
                _row(
                    estimate_id=f"pest:unit:{child}:{parent_key}",
                    scope="unit",
                    unit_id=child,
                    parent_record_id=parent["record_id"],
                    region_id=parent["unit_id"],
                    commodity=parent["commodity"],
                    tier=tier,
                    recorded_oz=recorded_parent if len(children) == 1 else anchor,
                    draw=draw,
                    prior_only=prior_only or (anchor == 0 and len(children) > 1),
                    allocation_share=share,
                    unallocated=False,
                    anchors=1 if anchor > 0 else 0,
                    assumptions={**assumptions, "allocation_method": "recorded_anchor_share"},
                    confidence=confidence if anchor > 0 else 0.25,
                    citation_ids=_parent_citations(
                        [*aggregates, *grade_entries, *scenarios], site_entries
                    ),
                    basis="parent_record_share:recorded_anchor",
                )
            )
        unallocated_share = max(0.0, 1.0 - share_sum)
        unallocated_draw = total_draw * unallocated_share
        if unallocated_share > 1e-6:
            rows.append(
                _row(
                    estimate_id=f"pest:unallocated:{parent_key}",
                    scope="unallocated",
                    unit_id=parent["unit_id"],
                    parent_record_id=parent["record_id"],
                    region_id=parent["unit_id"],
                    commodity=parent["commodity"],
                    tier=tier,
                    recorded_oz=max(0.0, recorded_parent - total_site_anchor),
                    draw=unallocated_draw,
                    prior_only=True,
                    allocation_share=unallocated_share,
                    unallocated=True,
                    anchors=0,
                    assumptions={
                        **assumptions,
                        "allocation_method": "unallocated_residual",
                    },
                    confidence=0.25,
                    citation_ids=_parent_citations(
                        [*aggregates, *grade_entries, *scenarios], site_entries
                    ),
                    basis="parent_residual:unallocated",
                )
            )
        rows.append(
            _row(
                estimate_id=f"pest:parent:{parent['record_id']}",
                scope="parent_record",
                unit_id=parent["unit_id"],
                parent_record_id=parent["record_id"],
                region_id=parent["unit_id"],
                commodity=parent["commodity"],
                tier=tier,
                recorded_oz=recorded_parent,
                draw=total_draw,
                prior_only=prior_only,
                allocation_share=1.0,
                unallocated=False,
                anchors=len(site_entries),
                assumptions=assumptions,
                confidence=confidence,
                citation_ids=_parent_citations(
                    [*aggregates, *grade_entries, *scenarios], site_entries
                ),
                basis="parent_record",
            )
        )
        validation.append(
            {
                "unit_id": parent["unit_id"],
                "parent_record_id": parent["record_id"],
                "n_anchors": len(site_entries),
                "recorded_oz": recorded_parent,
                "p50_oz": round(float(np.median(total_draw)), 2),
                "capture": None,
                "status": "reconciled" if unallocated_share >= 0 else "error",
            }
        )

    # Prior-only units: no documented production record. Wide lognormal prior.
    for unit_id, (commodity, model_id) in PRIOR_ONLY_UNITS.items():
        model = next((item for item in config.models if item.id == model_id), None)
        prior = model.output_prior if model else None
        median = prior.medium_oz if prior else 5000.0
        sigma = prior.sigma if prior else 1.8
        draw = rng.lognormal(mean=math.log(max(median, 1.0)), sigma=sigma, size=draws)
        rows.append(
            _row(
                estimate_id=f"pest:unit:{unit_id}:prior",
                scope="unit",
                unit_id=unit_id,
                parent_record_id="",
                region_id=unit_id,
                commodity=commodity,
                tier="prior_only",
                recorded_oz=0.0,
                draw=draw,
                prior_only=True,
                allocation_share=1.0,
                unallocated=False,
                anchors=0,
                assumptions={
                    "prior_median_oz": median,
                    "prior_sigma": sigma,
                    "draws": draws,
                    "seed": config.assumptions.model.seed,
                },
                confidence=0.25,
                citation_ids=";".join(
                    next((unit.citation_ids for unit in config.units if unit.id == unit_id), [])
                ),
                basis=f"prior:{model_id}",
            )
        )

    for row in rows:
        row.pop("_draw", None)
    return rows, validation, anchor_rows


def _parent_citations(aggregates: list[ProductionEntry], sites: list[ProductionEntry]) -> str:
    ids: list[str] = []
    for entry in [*aggregates, *sites]:
        ids.extend(entry.citation_ids)
    return ";".join(sorted(set(ids)))
