# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Expert-lens scoring and Bayesian production estimates."""

from __future__ import annotations

import collections
import json
import math

import numpy as np
import polars as pl

from geocymru.precious.models import PreciousConfig, ProductionEntry
from geocymru.settings import NORMALIZED_DIR

OZ_PER_GRAM = 1 / 31.1034768
TAU = 2 * math.pi


def _features() -> dict[str, int]:
    path = NORMALIZED_DIR / "site_features.parquet"
    if not path.exists():
        return {}
    frame = pl.read_parquet(path)
    counts: collections.Counter[str] = collections.Counter()
    for site_id in frame["site_id"].to_list():
        counts[site_id] += 1
    return dict(counts)


def _score(values: dict[str, tuple[float, bool]], weights: dict[str, float]) -> tuple[float, float]:
    total = sum(max(weight, 0.0) for weight in weights.values())
    if total <= 0:
        return 0.0, 0.0
    score = (
        sum(
            max(weight, 0.0) * values.get(criterion, (0.0, False))[0]
            for criterion, weight in weights.items()
        )
        / total
    )
    known = (
        sum(
            max(weight, 0.0) * float(values.get(criterion, (0.0, False))[1])
            for criterion, weight in weights.items()
        )
        / total
    )
    return max(0.0, min(1.0, score)), max(0.0, min(1.0, known))


def build_scores(
    config: PreciousConfig,
    province_data: dict[str, dict],
    evidence_rows: list[dict],
) -> list[dict]:
    models = {model.id: model for model in config.models}
    evidence_by_province = collections.defaultdict(dict)
    for row in evidence_rows:
        evidence_by_province[row["province_id"]][row["criterion"]] = row
    panel_rows: list[dict] = []

    for province_id, data in province_data.items():
        province = data["spec"]
        values = data["values"]
        candidates = data["candidates"]
        model_scores = {}
        for model_id in province.deposit_models:
            model = models.get(model_id)
            if model is None:
                continue
            score, known = _score(values, model.criteria)
            model_scores[model_id] = (score, known)
        primary_id = (
            province.deposit_models[0] if province.deposit_models else next(iter(model_scores), "")
        )
        if primary_id not in model_scores and model_scores:
            primary_id = max(model_scores, key=lambda key: model_scores[key][0])
        primary = models.get(primary_id)
        favourability, completeness = model_scores.get(primary_id, (0.0, 0.0))
        confidence = min(0.85, favourability * (0.55 + 0.45 * completeness))
        data["model"] = primary
        data["model_scores"] = model_scores
        data["favourability"] = round(favourability, 3)
        data["evidence_completeness"] = round(completeness, 3)
        data["confidence"] = round(confidence, 3)
        data["confidence_band"] = _band(confidence)
        data["prior_only"] = not data["known"]

        for criterion, row in evidence_by_province[province_id].items():
            weight = primary.criteria.get(criterion, 0.0) if primary else 0.0
            row["weight"] = round(weight, 3)
            row["contribution"] = round(weight * row["value"], 4)
            row["note"] = _criterion_note(criterion, row, candidates)

        votes = []
        for lens in config.lenses:
            if lens.model == "records_sceptic" or lens.id == "records-sceptic":
                vote = round(
                    max(
                        0.0,
                        min(
                            1.0,
                            0.55
                            * (1 - config.assumptions.adjustments.prior_only_penalty)
                            * (1 - 0.5 * (1 - completeness)),
                        ),
                    ),
                    3,
                )
                rationale = "Record completeness and prior-only status."
            else:
                weights = lens.criteria_weights or (primary.criteria if primary else {})
                vote, known = _score(values, weights)
                vote = round(vote * (0.75 + 0.25 * known), 3)
                rationale = "Weighted screening criteria for this lens."
            votes.append(vote)
            panel_rows.append(
                {
                    "province_id": province_id,
                    "lens_id": lens.id,
                    "lens_name": lens.name,
                    "deposit_model": lens.model or "",
                    "vote": vote,
                    "confidence": round(min(0.85, vote), 3),
                    "rationale": rationale,
                    "citation_ids": ";".join(lens.citation_ids),
                    "dissent": "",
                }
            )
        if votes:
            consensus = float(np.median(votes))
            spread = float(max(votes) - min(votes))
            for row in panel_rows[-len(votes) :]:
                row["dissent"] = "yes" if spread > 0.20 else ""
            data["panel_consensus"] = round(consensus, 3)
            data["panel_spread"] = round(spread, 3)
        else:
            data["panel_consensus"] = 0.0
            data["panel_spread"] = 0.0
    return panel_rows


def _criterion_note(criterion: str, row: dict, candidates: list[dict]) -> str:
    if criterion == "surface_indicator" and not row["known"]:
        return "Quartz and gossan are not mapped at 1:625k; no indicator recorded."
    if criterion == "known_occurrence":
        return "Absence of records is not absence of mineralisation."
    if criterion == "workings":
        return "Recorded features only; absence is not proof of no working."
    return ""


def _band(value: float) -> str:
    if value >= 0.7:
        return "high"
    if value >= 0.5:
        return "moderate"
    if value >= 0.3:
        return "low"
    return "very_low"


def _size_class(feature_count: int) -> str:
    if feature_count <= 1:
        return "small"
    if feature_count <= 3:
        return "medium"
    return "large"


def _bias_pi(province_data: dict[str, dict], unit_provinces: list[str]) -> tuple[float, str]:
    biases = {province_data[province_id]["spec"].reporting_bias for province_id in unit_provinces}
    if "crown_silver_not_recorded" in biases:
        return 0.35, "crown_silver_not_recorded"
    if "crown_and_incomplete_records" in biases:
        return 0.30, "crown_and_incomplete_records"
    if "copper_dominant_silver_unrecorded" in biases:
        return 0.20, "copper_dominant_silver_unrecorded"
    if "ancient_and_incomplete_records" in biases:
        return 0.20, "ancient_and_incomplete_records"
    return 0.45, "incomplete_records"


def _unit_entries(
    entries: list[ProductionEntry], unit: str
) -> tuple[list[ProductionEntry], list[ProductionEntry], list[ProductionEntry]]:
    unit_entries = [entry for entry in entries if entry.accounting_unit == unit]
    aggregates = [
        entry
        for entry in unit_entries
        if entry.scope != "site"
        and entry.estimate_kind in {"recorded_total", "recorded_sample", "grade_based"}
    ]
    sites = [entry for entry in unit_entries if entry.scope == "site"]
    scenarios = [entry for entry in unit_entries if entry.estimate_kind == "scenario"]
    return aggregates, sites, scenarios


def _model_for_unit(province_data: dict[str, dict], provinces: list[str]):
    for province_id in provinces:
        model = province_data[province_id].get("model")
        if model is not None:
            return model
    return None


def build_estimates(
    config: PreciousConfig,
    province_data: dict[str, dict],
    entries: list[ProductionEntry],
) -> tuple[list[dict], list[dict]]:
    rng = np.random.default_rng(config.assumptions.model.seed)
    draws = config.assumptions.model.draws
    p10, p90 = config.assumptions.model.interval
    feature_counts = _features()
    {model.id: model for model in config.models}
    units = sorted({province.accounting_unit for province in config.provinces})
    rows: list[dict] = []
    validation: list[dict] = []

    for unit in units:
        unit_provinces = sorted(
            {province.id for province in config.provinces if province.accounting_unit == unit}
        )
        unit_candidates: list[dict] = []
        seen: set[str] = set()
        for province_id in unit_provinces:
            for site in province_data[province_id]["candidates"]:
                if site["site_id"] in seen:
                    continue
                seen.add(site["site_id"])
                unit_candidates.append(site)
        if not unit_candidates:
            continue
        aggregates, site_entries, scenarios = _unit_entries(entries, unit)
        unit_citations = _unit_citations(aggregates, site_entries) or _fallback_citations(
            province_data, unit_provinces
        )
        model = _model_for_unit(province_data, unit_provinces)
        if model is None:
            continue
        if scenarios and not aggregates and not site_entries:
            for scenario in scenarios:
                constant = np.full(draws, float(scenario.ounces or 0.0), dtype=np.float32)
                rows.append(
                    _estimate_row(
                        scope="accounting_unit",
                        province_id="",
                        accounting_unit=unit,
                        site_id=None,
                        commodity=scenario.commodity,
                        estimate_kind="scenario",
                        total_tier="scenario",
                        recorded_oz=0.0,
                        draw=constant,
                        p10=p10,
                        p90=p90,
                        prior_only=True,
                        anchors=0,
                        assumptions={"scenario": scenario.id, "draws": draws},
                        confidence=0.3,
                        citation_ids=";".join(scenario.citation_ids),
                        basis="scenario",
                        source_variants=scenario.source_variants,
                    )
                )
                rows[-1]["estimate_id"] = f"{rows[-1]['estimate_id']}:{scenario.id.split(':')[-1]}"
                for province_id in unit_provinces:
                    rows.append(
                        _estimate_row(
                            scope="province",
                            province_id=province_id,
                            accounting_unit=unit,
                            site_id=None,
                            commodity=scenario.commodity,
                            estimate_kind="scenario",
                            total_tier="scenario",
                            recorded_oz=0.0,
                            draw=constant,
                            p10=p10,
                            p90=p90,
                            prior_only=True,
                            anchors=0,
                            assumptions={"scenario": scenario.id, "draws": draws},
                            confidence=0.3,
                            citation_ids=";".join(scenario.citation_ids),
                            basis="scenario",
                            source_variants=scenario.source_variants,
                        )
                    )
                    rows[-1]["estimate_id"] = (
                        f"{rows[-1]['estimate_id']}:{scenario.id.split(':')[-1]}"
                    )
            validation.append(
                {
                    "province_id": "",
                    "accounting_unit": unit,
                    "n_known": len(province_data[unit_provinces[0]]["known"]),
                    "capture_rate": None,
                    "area_share": None,
                    "lift": None,
                    "loo_coverage": None,
                    "n_anchors": 0,
                    "interval_coverage": None,
                    "notes": "Scenario only; excluded from Wales totals.",
                }
            )
            continue
        output_prior = model.output_prior
        pi_mean, bias_label = _bias_pi(province_data, unit_provinces)
        pi_concentration = 8.0
        pi_draw = rng.beta(pi_mean * pi_concentration, (1 - pi_mean) * pi_concentration, draws)
        recorded_anchor = sum(
            float(entry.ounces or 0.0)
            for entry in aggregates
            if entry.estimate_kind == "recorded_total"
        )
        site_anchor = {
            entry.site_id: float(entry.ounces or 0.0)
            for entry in site_entries
            if entry.site_id and entry.ounces is not None
        }
        n_candidates = len(unit_candidates)
        n_recorded = len(site_anchor)
        q_mean = (
            min(
                config.assumptions.model.max_prior_mean,
                max(
                    config.assumptions.model.min_prior_mean,
                    n_recorded / max(n_candidates * float(np.mean(pi_draw)), 1e-9),
                ),
            )
            if n_recorded
            else 0.25
        )
        q_concentration = 8.0
        q_draw = rng.beta(q_mean * q_concentration, (1 - q_mean) * q_concentration, draws)
        size_classes = [
            _size_class(feature_counts.get(site["site_id"], 0)) for site in unit_candidates
        ]
        medians = np.array(
            [getattr(output_prior, f"{size}_oz") for size in size_classes],
            dtype=float,
        )
        sigmas = np.full(len(unit_candidates), output_prior.sigma, dtype=float)
        latent = np.zeros((draws, len(unit_candidates)), dtype=np.float32)
        for index, _size in enumerate(size_classes):
            latent[:, index] = rng.lognormal(
                mean=math.log(max(medians[index], 1.0)), sigma=sigmas[index], size=draws
            )
        producer = rng.random((draws, len(unit_candidates))) < q_draw[:, None]
        latent = latent * producer
        site_draws: dict[str, np.ndarray] = {}
        for index, site in enumerate(unit_candidates):
            site_id = site["site_id"]
            if site_id in site_anchor:
                site_draws[site_id] = np.full(draws, site_anchor[site_id], dtype=np.float32)
            else:
                site_draws[site_id] = latent[:, index]
        recorded_total = sum(site_anchor.values())
        unrecorded = [
            site["site_id"] for site in unit_candidates if site["site_id"] not in site_anchor
        ]
        latent_unrecorded = (
            np.sum(np.stack([site_draws[site_id] for site_id in unrecorded], axis=1), axis=1)
            if unrecorded
            else np.zeros(draws)
        )
        # If the accounting-unit anchor exceeds the sum of site anchors, keep the
        # difference in the unrecorded component so site draws reconcile.
        unrecorded_draws = latent_unrecorded.copy()
        if recorded_anchor > recorded_total:
            unrecorded_draws = unrecorded_draws + (recorded_anchor - recorded_total)
        if any(entry.estimate_kind == "grade_based" for entry in aggregates):
            grade = next(entry for entry in aggregates if entry.estimate_kind == "grade_based")
            tonnes_low = float(grade.tonnes_low or 0.0)
            tonnes_high = float(grade.tonnes_high or tonnes_low)
            tonnes = rng.uniform(tonnes_low, tonnes_high, draws)
            grade_draw = rng.triangular(
                float(grade.grade_low_g_t or 0.0),
                float(grade.grade_mid_g_t or grade.grade_low_g_t or 0.0),
                float(grade.grade_high_g_t or grade.grade_mid_g_t or 0.0),
                draws,
            )
            total_draw = tonnes * grade_draw * OZ_PER_GRAM
            codes_by_site = {}
            for province_id in unit_provinces:
                codes_by_site.update(province_data[province_id].get("commodities", {}))
            weighting = []
            for site in unit_candidates:
                codes = codes_by_site.get(site["site_id"], set())
                known = 1.0 if codes & {"AU", "AG"} else 0.0
                pathfinder = len(codes & set(config.assumptions.candidates.pathfinder_commodities))
                base = 0.4 + 0.6 * min(1.0, feature_counts.get(site["site_id"], 0) / 3)
                weighting.append(base * (1.0 + 2.0 * known + 0.25 * pathfinder))
            weights = np.array(weighting, dtype=float)
            weights *= rng.lognormal(mean=0.0, sigma=0.35, size=len(weights))
            weights = weights / weights.sum()
            for index, site in enumerate(unit_candidates):
                site_draws[site["site_id"]] = (total_draw * weights[index]).astype(np.float32)
            estimate_kind = "grade_based"
            total_tier = "grade_based"
            prior_only = False
            confidence = 0.6
        elif recorded_anchor > 0:
            total_draw = recorded_anchor + latent_unrecorded
            estimate_kind = "recorded_total"
            total_tier = "anchored"
            prior_only = False
            confidence = 0.8
        else:
            total_draw = np.sum(
                np.stack([site_draws[site["site_id"]] for site in unit_candidates], axis=1),
                axis=1,
            )
            estimate_kind = "prior_only"
            total_tier = "prior_only"
            prior_only = True
            confidence = 0.4

        total_draw = np.maximum(total_draw, recorded_total)
        assumptions = {
            "n_candidates": n_candidates,
            "n_recorded": n_recorded,
            "q_mean": round(q_mean, 4),
            "pi_mean": pi_mean,
            "bias": bias_label,
            "draws": draws,
            "seed": config.assumptions.model.seed,
            "interval": [p10, p90],
            "model": model.id,
        }
        rows.append(
            _estimate_row(
                scope="accounting_unit",
                province_id="",
                accounting_unit=unit,
                site_id=None,
                commodity=_commodity_for_unit(config, unit),
                estimate_kind=estimate_kind,
                total_tier=total_tier,
                recorded_oz=recorded_anchor,
                draw=total_draw,
                p10=p10,
                p90=p90,
                prior_only=prior_only,
                anchors=len(site_entries),
                assumptions=assumptions,
                confidence=confidence,
                citation_ids=unit_citations,
                basis=f"model:{model.id};prior:{bias_label};draws:{draws}",
                source_variants=_variants(aggregates),
            )
        )
        for province_id in unit_provinces:
            province_sites = [
                site["site_id"]
                for site in unit_candidates
                if site.get("district_id") in province_data[province_id]["spec"].district_ids
            ]
            # Candidate membership is by district; fall back to province candidates.
            if not province_sites:
                province_sites = [
                    site["site_id"] for site in province_data[province_id]["candidates"]
                ]
            province_sites = [site_id for site_id in province_sites if site_id in site_draws]
            if not province_sites:
                continue
            province_draw = np.sum(
                np.stack([site_draws[site_id] for site_id in province_sites], axis=1), axis=1
            )
            province_draw = np.maximum(
                province_draw, sum(site_anchor.get(site_id, 0.0) for site_id in province_sites)
            )
            rows.append(
                _estimate_row(
                    scope="province",
                    province_id=province_id,
                    accounting_unit=unit,
                    site_id=None,
                    commodity=_commodity_for_unit(config, unit),
                    estimate_kind=estimate_kind,
                    total_tier=total_tier,
                    recorded_oz=sum(site_anchor.get(site_id, 0.0) for site_id in province_sites),
                    draw=province_draw,
                    p10=p10,
                    p90=p90,
                    prior_only=prior_only,
                    anchors=len(site_entries),
                    assumptions=assumptions,
                    confidence=confidence,
                    citation_ids=unit_citations,
                    basis=f"model:{model.id};allocation:site_weights",
                    source_variants=_variants(aggregates),
                )
            )
        for site in unit_candidates:
            site_id = site["site_id"]
            draw = site_draws[site_id]
            rows.append(
                _estimate_row(
                    scope="site",
                    province_id=_province_for_site(config, site.get("district_id") or ""),
                    accounting_unit=unit,
                    site_id=site_id,
                    commodity=_commodity_for_unit(config, unit),
                    estimate_kind=estimate_kind,
                    total_tier=total_tier,
                    recorded_oz=site_anchor.get(site_id, 0.0),
                    draw=draw,
                    p10=p10,
                    p90=p90,
                    prior_only=prior_only or site_id not in site_anchor,
                    anchors=1 if site_id in site_anchor else 0,
                    assumptions=assumptions,
                    confidence=confidence,
                    citation_ids=unit_citations,
                    basis=f"model:{model.id};allocation:lognormal",
                    source_variants="",
                )
            )
        for scenario in scenarios:
            draw = np.full(draws, float(scenario.ounces or 0.0), dtype=np.float32)
            rows.append(
                _estimate_row(
                    scope="accounting_unit",
                    province_id="",
                    accounting_unit=unit,
                    site_id=None,
                    commodity=scenario.commodity,
                    estimate_kind="scenario",
                    total_tier="scenario",
                    recorded_oz=0.0,
                    draw=draw,
                    p10=p10,
                    p90=p90,
                    prior_only=True,
                    anchors=0,
                    assumptions={**assumptions, "scenario": scenario.id},
                    confidence=0.3,
                    citation_ids=";".join(scenario.citation_ids),
                    basis="scenario",
                    source_variants=scenario.source_variants,
                )
            )
            rows[-1]["estimate_id"] = f"{rows[-1]['estimate_id']}:{scenario.id.split(':')[-1]}"
        validation.append(
            {
                "province_id": "",
                "accounting_unit": unit,
                "n_known": len(province_data[unit_provinces[0]]["known"]),
                "capture_rate": None,
                "area_share": None,
                "lift": None,
                "loo_coverage": None,
                "n_anchors": len(site_entries),
                "interval_coverage": None,
                "notes": "Internal coherence only; not a predictive validation.",
            }
        )

    # Wales totals by tier, never a single headline.
    for tier in ("anchored", "grade_based", "prior_only"):
        tier_rows = [
            row for row in rows if row["scope"] == "accounting_unit" and row["total_tier"] == tier
        ]
        if not tier_rows:
            continue
        total = np.zeros(draws)
        for row in tier_rows:
            total += np.array(row["_draw"], dtype=float)
        rows.append(
            _estimate_row(
                scope="wales",
                province_id="",
                accounting_unit="wales",
                site_id=None,
                commodity="AU+AG",
                estimate_kind=(
                    "recorded_total"
                    if tier == "anchored"
                    else "grade_based"
                    if tier == "grade_based"
                    else "prior_only"
                ),
                total_tier=tier,
                recorded_oz=sum(float(row["recorded_oz"]) for row in tier_rows),
                draw=total,
                p10=p10,
                p90=p90,
                prior_only=tier == "prior_only",
                anchors=sum(int(row["anchors"]) for row in tier_rows),
                assumptions={"tier": tier, "draws": draws},
                confidence=0.7 if tier == "anchored" else 0.5,
                citation_ids=";".join(
                    sorted(
                        {
                            citation
                            for row in tier_rows
                            for citation in str(row["citation_ids"]).split(";")
                            if citation
                        }
                    )
                ),
                basis=f"aggregate:{tier}",
                source_variants="",
            )
        )
    for row in rows:
        row.pop("_draw", None)
    return rows, validation


def _province_for_site(config: PreciousConfig, district_id: str) -> str:
    for province in config.provinces:
        if district_id in province.district_ids:
            return province.id
    return ""


def _commodity_for_unit(config: PreciousConfig, unit: str) -> str:
    if unit.startswith("ag-"):
        return "AG"
    if unit.startswith("au-"):
        return "AU"
    provinces = [province for province in config.provinces if province.accounting_unit == unit]
    targets = sorted({target for province in provinces for target in province.targets})
    return "+".join(targets) or "AU"


def _fallback_citations(province_data: dict[str, dict], provinces: list[str]) -> str:
    ids: list[str] = []
    for province_id in provinces:
        ids.extend(province_data[province_id]["spec"].citation_ids)
    return ";".join(sorted(set(ids)))


def _unit_citations(aggregates: list[ProductionEntry], sites: list[ProductionEntry]) -> str:
    ids: list[str] = []
    for entry in [*aggregates, *sites]:
        ids.extend(entry.citation_ids)
    return ";".join(sorted(set(ids)))


def _variants(aggregates: list[ProductionEntry]) -> str:
    return " | ".join(entry.source_variants for entry in aggregates if entry.source_variants)


def _estimate_row(
    *,
    scope: str,
    province_id: str,
    accounting_unit: str,
    site_id: str | None,
    commodity: str,
    estimate_kind: str,
    total_tier: str,
    recorded_oz: float,
    draw: np.ndarray,
    p10: float,
    p90: float,
    prior_only: bool,
    anchors: int,
    assumptions: dict,
    confidence: float,
    citation_ids: str,
    basis: str,
    source_variants: str,
) -> dict:
    q10, q50, q90 = np.quantile(draw, [p10, 0.5, p90])
    return {
        "estimate_id": (
            f"pest:{scope}:{province_id}:{accounting_unit}:"
            f"{site_id or 'total'}:{estimate_kind}"
        ),
        "scope": scope,
        "site_id": site_id or "",
        "province_id": province_id,
        "accounting_unit": accounting_unit,
        "commodity": commodity,
        "unit": "troy_oz",
        "estimate_kind": estimate_kind,
        "total_tier": total_tier,
        "recorded_oz": round(float(recorded_oz), 2),
        "p10_oz": round(float(q10), 2),
        "p50_oz": round(float(q50), 2),
        "p90_oz": round(float(q90), 2),
        "mean_oz": round(float(np.mean(draw)), 2),
        "n_draws": len(draw),
        "method": "bayesian_monte_carlo",
        "prior_only": bool(prior_only),
        "anchors": int(anchors),
        "source_variants": source_variants,
        "assumptions": json.dumps(assumptions, sort_keys=True),
        "confidence": round(min(0.85, confidence), 2),
        "citation_ids": citation_ids,
        "basis": basis,
        "_draw": draw,
    }
