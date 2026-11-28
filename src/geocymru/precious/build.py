"""Build the gold and silver prospectivity tables."""

from __future__ import annotations

import collections

import orjson
import polars as pl
from pyproj import Transformer
from shapely.ops import transform as shapely_transform

from geocymru.precious.config import load_precious_config, require_valid
from geocymru.precious.estimates import build_estimates, build_scores
from geocymru.precious.evidence import build_evidence
from geocymru.precious.provinces import (
    build_clusters,
    build_fairways,
    build_indicators,
)
from geocymru.settings import NORMALIZED_DIR, REPORTS_DIR

_TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _write(frame: pl.DataFrame, name: str) -> int:
    frame.write_parquet(NORMALIZED_DIR / f"{name}.parquet")
    return frame.height


def _province_rows(
    config,
    province_data: dict[str, dict],
    clusters: list[dict],
) -> list[dict]:
    cluster_counts = collections.Counter(row["province_id"] for row in clusters)
    rows = []
    for province_id, data in province_data.items():
        province = data["spec"]
        geometry = data["geometry"]
        if geometry is None:
            continue
        area_km2 = abs(shapely_transform(_TO_BNG.transform, geometry).area) / 1_000_000
        model_id = data["model"].id if data.get("model") else "unknown"
        rows.append(
            {
                "province_id": province_id,
                "name": province.name,
                "deposit_model": data["model"].id if data.get("model") else "",
                "targets": ";".join(province.targets),
                "accounting_unit": province.accounting_unit,
                "district_ids": ";".join(province.district_ids),
                "host_periods": ";".join(data["model"].host_periods if data.get("model") else []),
                "host_lithologies": ";".join(
                    data["model"].host_lithologies if data.get("model") else []
                ),
                "n_candidate_sites": len(data["candidates"]),
                "n_known_au": int(data["known_counts"].get("AU", 0)),
                "n_known_ag": int(data["known_counts"].get("AG", 0)),
                "n_pathfinder": sum(
                    1
                    for site in data["candidates"]
                    if data.get("commodities", {}).get(site["site_id"], set())
                    & set(config.assumptions.candidates.pathfinder_commodities)
                ),
                "n_clusters": cluster_counts.get(province_id, 0),
                "favourability": data.get("favourability", 0.0),
                "evidence_completeness": data.get("evidence_completeness", 0.0),
                "confidence": data.get("confidence", 0.0),
                "confidence_band": data.get("confidence_band", "very_low"),
                "reporting_bias": province.reporting_bias,
                "crown_interest": province.crown_interest,
                "citation_ids": ";".join(province.citation_ids),
                "geom_wkt": geometry.wkt,
                "area_km2": round(area_km2, 3),
                "basis": f"model:{model_id};district:{';'.join(province.district_ids)}",
                "method": "evidence_weighted_screening",
            }
        )
    return rows


def _site_links(
    config,
    province_data: dict[str, dict],
    commodities,
) -> list[dict]:
    pathfinders = set(config.assumptions.candidates.pathfinder_commodities)
    rows = []
    for province_id, data in province_data.items():
        province = data["spec"]
        model_id = data["model"].id if data.get("model") else "unknown"
        for site in data["candidates"]:
            codes = {
                row["commodity"]
                for row in commodities.get(site["site_id"], [])
                if row.get("evidence_class") in {"stated", "observed"}
            }
            targets = codes & set(province.targets)
            if "AU" in targets and "AG" in targets:
                role = "known_gold_silver"
            elif "AU" in targets:
                role = "known_gold"
            elif "AG" in targets:
                role = "known_silver"
            elif codes & pathfinders:
                role = "pathfinder"
            else:
                role = "context"
            rows.append(
                {
                    "site_id": site["site_id"],
                    "province_id": province_id,
                    "role": role,
                    "target_commodity": ";".join(sorted(targets)),
                    "confidence": round(min(0.85, data.get("confidence", 0.3)), 2),
                    "basis": f"spatial:site_districts;model:{model_id}",
                    "citation_ids": ";".join(province.citation_ids),
                    "note": (
                        ""
                        if targets
                        else "Province context only; no stated precious-metal commodity."
                    ),
                }
            )
    return rows


def _production_rows(config) -> list[dict]:
    rows = []
    for entry in config.production:
        rows.append(
            {
                "entry_id": entry.id,
                "scope": entry.scope,
                "site_id": entry.site_id or "",
                "province_id": entry.province_id,
                "accounting_unit": entry.accounting_unit,
                "commodity": entry.commodity,
                "ounces": entry.ounces,
                "period_start": entry.period_start,
                "period_end": entry.period_end,
                "quality": entry.quality,
                "estimate_kind": entry.estimate_kind,
                "tonnes_low": entry.tonnes_low,
                "tonnes_high": entry.tonnes_high,
                "grade_low_g_t": entry.grade_low_g_t,
                "grade_mid_g_t": entry.grade_mid_g_t,
                "grade_high_g_t": entry.grade_high_g_t,
                "grade_max_g_t": entry.grade_max_g_t,
                "source_variants": entry.source_variants,
                "citation_ids": ";".join(entry.citation_ids),
                "note": entry.note,
            }
        )
    return rows


def build_precious(force: bool = False) -> dict[str, int]:
    """Build all precious-metal tables. ``force`` is accepted for CLI symmetry."""
    del force
    config = load_precious_config()
    sites = _load("sites.parquet")
    districts = _load("districts.parquet")
    if sites.height == 0 or districts.height == 0:
        raise FileNotFoundError("run `geocymru resolve` and `geocymru infer` first")
    known_sites = set(sites["site_id"].to_list())
    known_districts = set(districts["district_id"].to_list())
    require_valid(config, known_sites=known_sites, known_districts=known_districts)

    province_data, evidence_rows = build_evidence(config)
    commodities = _load("site_commodities.parquet")
    commodity_by_site = collections.defaultdict(list)
    for row in commodities.to_dicts():
        commodity_by_site[row["site_id"]].append(row)
    for data in province_data.values():
        data["commodities"] = {
            site["site_id"]: {
                row["commodity"]
                for row in commodity_by_site.get(site["site_id"], [])
                if row.get("evidence_class") in {"stated", "observed"}
            }
            for site in data["candidates"]
        }

    panel_rows = build_scores(config, province_data, evidence_rows)

    bedrock = _load("geology_bedrock.parquet")
    faults = _load("geology_faults.parquet")
    workings = _load("site_workings.parquet")
    fairways = build_fairways(config, province_data, districts, bedrock, faults, workings)
    features = _load("site_features.parquet")
    features_by_site = collections.defaultdict(list)
    for row in features.to_dicts():
        features_by_site[row["site_id"]].append(row)
    production_sites = {entry.site_id for entry in config.production if entry.site_id}
    clusters = build_clusters(province_data, production_sites, features_by_site)
    indicators = build_indicators(config, province_data, bedrock, faults)
    estimates, validation = build_estimates(config, province_data, config.production)

    province_rows = _province_rows(config, province_data, clusters)
    site_links = _site_links(config, province_data, commodity_by_site)
    production_rows = _production_rows(config)

    counts = {
        "provinces": _write(pl.DataFrame(province_rows), "precious_provinces"),
        "fairways": _write(pl.DataFrame(fairways), "precious_fairways"),
        "clusters": _write(pl.DataFrame(clusters), "precious_clusters"),
        "indicators": _write(pl.DataFrame(indicators), "precious_indicators"),
        "evidence": _write(pl.DataFrame(evidence_rows), "precious_evidence"),
        "panel": _write(pl.DataFrame(panel_rows), "precious_panel"),
        "site_links": _write(pl.DataFrame(site_links), "precious_site_links"),
        "estimates": _write(pl.DataFrame(estimates), "precious_estimates"),
        "production": _write(pl.DataFrame(production_rows), "precious_production"),
        "validation": _write(pl.DataFrame(validation), "precious_validation"),
    }

    coverage = {
        "generated_at": __import__("datetime")
        .datetime.now(__import__("datetime").UTC)
        .replace(microsecond=0)
        .isoformat(),
        "provinces": len(province_rows),
        "accounting_units": len({row["accounting_unit"] for row in province_rows}),
        "candidate_sites": len(site_links),
        "known_sites": sum(1 for row in site_links if row["role"].startswith("known")),
        "prior_only_provinces": sum(1 for data in province_data.values() if not data["known"]),
        "anchors": len(production_rows),
        "estimates": len(estimates),
        "estimate_tiers": dict(
            collections.Counter(row["total_tier"] for row in estimates if row["scope"] == "wales")
        ),
        "notes": [
            "Prospectivity is a screening judgement, not a resource estimate.",
            "Recorded production is a floor; errors are 80% credible intervals.",
            "Prior-only provinces are reported separately and not mixed into anchored totals.",
        ],
    }
    (NORMALIZED_DIR / "precious_coverage.json").write_bytes(
        orjson.dumps(coverage, option=orjson.OPT_INDENT_2)
    )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(province_rows).write_csv(REPORTS_DIR / "precious_coverage.csv")
    pl.DataFrame(estimates).write_csv(REPORTS_DIR / "precious_estimates.csv")
    used_citations = sorted(
        {
            citation
            for row in production_rows + province_rows + evidence_rows + panel_rows
            for citation in str(row.get("citation_ids") or "").split(";")
            if citation
        }
    )
    citation_rows = [
        {
            "citation_id": citation.id,
            "title": citation.title,
            "publisher": citation.publisher,
            "url": citation.url,
            "licence": citation.licence,
            "verified": "",
        }
        for citation in config.citations
        if citation.id in used_citations
    ]
    pl.DataFrame(citation_rows).write_csv(REPORTS_DIR / "precious_source_review.csv")
    return counts
