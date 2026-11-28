# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Deduplicate source records into stable sites.

Conservative by design: a false merge is worse than a duplicate. Pairs in the
review band are written to reports/resolution_review.csv rather than merged.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from functools import lru_cache

import polars as pl
import yaml
from rapidfuzz import fuzz
from shapely.geometry import Point

from geocymru.models import Site, SiteSource
from geocymru.normalize.vocabulary import normalise_name, parse_products, slugify
from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR, REFERENCE_DIR, REPORTS_DIR, WALES_BBOX

RESOLVE_SOURCES = ["metal_mines", "minescan", "wikidata"]

TYPE_PRIORITY = [
    "mine_underground",
    "opencast",
    "quarry",
    "adit",
    "shaft",
    "workings",
    "mineralisation",
    "processing",
    "tip",
    "water_discharge",
    "unknown",
]


@dataclass
class Cluster:
    records: list[int] = field(default_factory=list)
    sources: set[str] = field(default_factory=set)
    east_min: float = math.inf
    east_max: float = -math.inf
    north_min: float = math.inf
    north_max: float = -math.inf


class UnionFind:
    def __init__(self, size: int, max_diameter: float, source_ids: list[str]):
        self.parent = list(range(size))
        self.clusters = {
            i: Cluster(records=[i], sources={source_ids[i]}) for i in range(size)
        }
        self.max_diameter = max_diameter

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(
        self, a: int, b: int, positions: dict[int, tuple[float, float]], force: bool = False
    ) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return True
        ca, cb = self.clusters[ra], self.clusters[rb]
        # One record per source per site. This blocks transitive same-source
        # merges (A-B and B-C both cross-source) as well as direct ones.
        if not force and ca.sources & cb.sources:
            return False
        members = ca.records + cb.records
        known = [positions[index] for index in members if index in positions]
        if known:
            eastings = [point[0] for point in known]
            northings = [point[1] for point in known]
            diagonal = math.hypot(
                max(eastings) - min(eastings), max(northings) - min(northings)
            )
            if diagonal > self.max_diameter:
                return False
        self.parent[rb] = ra
        ca.records.extend(cb.records)
        ca.sources |= cb.sources
        del self.clusters[rb]
        return True


def _load_config() -> dict:
    with (CONFIG_DIR / "entity_resolution.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _norm(text: str) -> str:
    return normalise_name(text)


_DISCRIMINATOR = re.compile(r"^(?:\d+|i{1,3}|iv|v|vi{1,3}|ix|x{1,3})$")


def _name_score(a: dict, b: dict) -> float:
    """Compare canonical names with a strict order-insensitive ratio.

    ``token_sort_ratio`` retains every token, unlike ``token_set_ratio``, which
    ignores extra words and would merge "Quarry XIV" with "Quarry XIII". An exact
    alias match is accepted as strong evidence, but aliases are never fuzzy
    matched: an alias is a claim about identity, not a name variant.
    """
    left, right = _norm(a["name"]), _norm(b["name"])
    best = fuzz.token_sort_ratio(left, right) / 100.0 if left and right else 0.0
    aliases_a = {_norm(x) for x in a.get("aliases") or []}
    aliases_b = {_norm(x) for x in b.get("aliases") or []}
    if right in aliases_a or left in aliases_b:
        best = max(best, 0.95)
    return best


def _discriminator(name: str) -> str | None:
    for token in reversed(_norm(name).split()):
        if _DISCRIMINATOR.match(token):
            return token
    return None


def _discriminator_conflict(a: str, b: str) -> bool:
    left, right = _discriminator(a), _discriminator(b)
    return left is not None and right is not None and left != right


def _type_score(a_type: str, b_type: str) -> float:
    if a_type == b_type and a_type != "unknown":
        return 1.0
    if "unknown" in (a_type, b_type):
        return 0.6
    mine_like = {"mine_underground", "workings", "adit", "shaft", "opencast"}
    if a_type in mine_like and b_type in mine_like:
        return 0.8
    return 0.2


def _commodity_score(a: list[str], b: list[str]) -> float:
    set_a, set_b = set(a), set(b)
    if not set_a or not set_b:
        return 0.5
    return len(set_a & set_b) / len(set_a | set_b)


def _score(a: dict, b: dict, distance: float, config: dict) -> float:
    weights = config["weights"]
    max_distance = config["distance_m"]["wikidata_relaxed"]
    proximity = max(0.0, 1.0 - distance / max_distance)
    return (
        weights["name"] * _name_score(a, b)
        + weights["proximity"] * proximity
        + weights["site_type"] * _type_score(a["site_type"], b["site_type"])
        + weights["commodity"] * _commodity_score(a["commodities"], b["commodities"])
    )


@lru_cache(maxsize=1)
def _wales_area():
    """Wales boundary with a ~500 m coastal/border buffer, or None if offline."""
    try:
        from geocymru.ingest.boundary import wales_shape

        return wales_shape().buffer(0.005)
    except Exception:
        return None


def _in_wales(lat: float | None, lon: float | None) -> bool:
    if lat is None or lon is None:
        return False
    area = _wales_area()
    if area is not None:
        return bool(area.contains(Point(lon, lat)))
    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    guard = 0.05
    return (
        min_lon - guard <= lon <= max_lon + guard
        and min_lat - guard <= lat <= max_lat + guard
    )


def _load_overrides() -> list[dict]:
    path = REFERENCE_DIR / "site_overrides.yaml"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle).get("overrides", []) or []


def resolve() -> tuple[pl.DataFrame, pl.DataFrame]:
    config = _load_config()
    frames = [
        pl.read_parquet(NORMALIZED_DIR / f"src_{source}.parquet") for source in RESOLVE_SOURCES
    ]
    frame = pl.concat(frames, how="vertical_relaxed")
    records = frame.to_dicts()

    positions: dict[int, tuple[float, float]] = {}
    cells: dict[tuple[int, int], list[int]] = {}
    for index, record in enumerate(records):
        east, north = record.get("easting"), record.get("northing")
        if east is None or north is None:
            continue
        positions[index] = (float(east), float(north))
        cell = (int(east // 1000), int(north // 1000))
        cells.setdefault(cell, []).append(index)

    uf = UnionFind(
        len(records),
        config["distance_m"]["max_cluster_diameter"],
        [record["source_id"] for record in records],
    )
    review_rows: list[dict] = []
    auto_merge = config["thresholds"]["auto_merge"]
    review_threshold = config["thresholds"]["review"]

    for (cell_x, cell_y), indices in cells.items():
        neighbours: list[int] = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                neighbours.extend(cells.get((cell_x + dx, cell_y + dy), []))
        for i in indices:
            for j in neighbours:
                if j <= i:
                    continue
                # Never merge two records from the same source: each source row
                # is its own claim, and adjacent entries are usually distinct
                # workings. Cross-source corroboration is the signal we trust.
                if records[i]["source_id"] == records[j]["source_id"]:
                    continue
                east_a, north_a = positions[i]
                east_b, north_b = positions[j]
                distance = math.hypot(east_a - east_b, north_a - north_b)
                if distance > config["distance_m"]["wikidata_relaxed"]:
                    continue
                name_score = _name_score(records[i], records[j])
                if _discriminator_conflict(records[i]["name"], records[j]["name"]):
                    review_rows.append(
                        {
                            "a": records[i]["source_record_id"],
                            "b": records[j]["source_record_id"],
                            "name_a": records[i]["name"],
                            "name_b": records[j]["name"],
                            "distance_m": round(distance, 1),
                            "score": 0.0,
                            "reason": "numeric discriminator conflict",
                        }
                    )
                    continue
                score = _score(records[i], records[j], distance, config)
                if score >= auto_merge and name_score >= 0.82:
                    uf.union(i, j, positions)
                elif score >= review_threshold:
                    review_rows.append(
                        {
                            "a": records[i]["source_record_id"],
                            "b": records[j]["source_record_id"],
                            "name_a": records[i]["name"],
                            "name_b": records[j]["name"],
                            "distance_m": round(distance, 1),
                            "score": round(score, 3),
                            "reason": "below auto-merge threshold",
                        }
                    )

    # Human overrides win.
    id_to_index = {r["source_record_id"]: i for i, r in enumerate(records)}
    suppressed: set[int] = set()
    renames: dict[int, str] = {}
    for override in _load_overrides():
        action = override.get("action")
        ids = override.get("records", [])
        indices = [id_to_index[x] for x in ids if x in id_to_index]
        if action == "merge" and indices:
            first = indices[0]
            for other in indices[1:]:
                uf.union(first, other, positions, force=True)
        elif action == "rename" and indices and override.get("name"):
            renames[indices[0]] = override["name"]
        elif action == "suppress":
            suppressed.update(indices)

    groups: dict[int, list[int]] = {}
    for index in range(len(records)):
        groups.setdefault(uf.find(index), []).append(index)

    priority = config["canonical_priority"]
    sites: list[Site] = []
    links: list[SiteSource] = []
    commodity_rows: list[dict] = []
    for members in groups.values():
        if any(index in suppressed for index in members):
            continue
        canonical_index = min(
            members,
            key=lambda i: priority.index(records[i]["source_id"])
            if records[i]["source_id"] in priority
            else len(priority),
        )
        canonical = records[canonical_index]
        name = str(renames.get(canonical_index) or canonical.get("name") or "Unnamed site")
        east = canonical.get("easting")
        north = canonical.get("northing")
        east_cell = int(east // 1000) if east is not None else 0
        north_cell = int(north // 1000) if north is not None else 0
        cell_key = f"{east_cell}|{north_cell}"
        digest = hashlib.sha256(
            f"{_norm(name)}|{cell_key}|{canonical['source_record_id']}".encode()
        ).hexdigest()[:6]
        site_id = f"wls:{slugify(name)}-{digest}"

        commodities: list[str] = []
        aliases: list[str] = []
        for index in members:
            record = records[index]
            stated = list(record.get("commodities") or [])
            from_products = parse_products(list(record.get("products") or []))
            for commodity in stated:
                if commodity not in commodities:
                    commodities.append(commodity)
                commodity_rows.append(
                    {
                        "site_id": site_id,
                        "commodity": commodity,
                        "role": "primary" if len(stated) == 1 else "associated",
                        "evidence_class": "stated",
                        "source_id": record["source_id"],
                        "source_record_id": record["source_record_id"],
                        "raw_value": record.get("commodities_raw") or "",
                        "basis": f"source:{record['source_id']}:commodities_raw",
                        "confidence": 0.9,
                        "model_ref": "",
                        "is_inferred": False,
                    }
                )
            for commodity in from_products:
                if commodity not in commodities:
                    commodities.append(commodity)
                commodity_rows.append(
                    {
                        "site_id": site_id,
                        "commodity": commodity,
                        "role": "primary" if len(from_products) == 1 else "associated",
                        "evidence_class": "stated",
                        "source_id": record["source_id"],
                        "source_record_id": record["source_record_id"],
                        "raw_value": record.get("products_raw") or "",
                        "basis": f"source:{record['source_id']}:P1056",
                        "confidence": 0.85,
                        "model_ref": "",
                        "is_inferred": False,
                    }
                )
            for alias in record.get("aliases") or []:
                text = str(alias)
                if text and text.casefold() != name.casefold() and text not in aliases:
                    aliases.append(text)
        first_years = [records[i]["first_year"] for i in members if records[i].get("first_year")]
        last_years = [records[i]["last_year"] for i in members if records[i].get("last_year")]

        member_types = [records[i]["site_type"] for i in members if records[i]["site_type"]]
        best_type = (
            min(
                member_types,
                key=lambda value: TYPE_PRIORITY.index(value)
                if value in TYPE_PRIORITY
                else len(TYPE_PRIORITY),
            )
            if member_types
            else "unknown"
        )
        best_status = next(
            (records[i]["status"] for i in members if records[i]["status"] != "unknown"), "unknown"
        )
        sites.append(
            Site(
                site_id=site_id,
                canonical_name=name,
                name_norm=_norm(name),
                aliases=aliases,
                site_type=best_type,
                status=best_status,
                commodities=commodities,
                lat=canonical.get("lat"),
                lon=canonical.get("lon"),
                easting=east,
                northing=north,
                geom_wkt=canonical.get("geom_wkt") or "",
                first_year=min(first_years) if first_years else None,
                last_year=max(last_years) if last_years else None,
                region=canonical.get("region") or "",
                county=canonical.get("county") or "",
                geology_raw=canonical.get("geology_raw") or "",
                geology_code=canonical.get("geology_code") or "",
                confidence=0.9 if len(members) > 1 else 0.6,
                n_sources=len({records[i]["source_id"] for i in members}),
                licence_lane="open",
                in_wales=_in_wales(canonical.get("lat"), canonical.get("lon")),
                is_published=_in_wales(canonical.get("lat"), canonical.get("lon")),
            )
        )
        for index in members:
            record = records[index]
            links.append(
                SiteSource(
                    site_id=site_id,
                    source_id=record["source_id"],
                    source_record_id=record["source_record_id"],
                    match_method="canonical" if index == canonical_index else "auto",
                    match_score=1.0 if index == canonical_index else 0.0,
                    is_primary=index == canonical_index,
                    licence_lane=record["licence_lane"],
                )
            )

    sites_frame = pl.DataFrame(
        [s.model_dump() for s in sites],
        schema_overrides={"commodities": pl.List(pl.String), "aliases": pl.List(pl.String)},
        infer_schema_length=None,
    )
    links_frame = pl.DataFrame([link.model_dump() for link in links])
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(review_rows).write_csv(REPORTS_DIR / "resolution_review.csv")
    sites_frame.write_parquet(NORMALIZED_DIR / "sites.parquet")
    links_frame.write_parquet(NORMALIZED_DIR / "site_sources.parquet")
    pl.DataFrame(commodity_rows).write_parquet(
        NORMALIZED_DIR / "site_commodities_stated.parquet"
    )
    out_of_bounds = sites_frame.filter(~pl.col("is_published")).select(
        "site_id", "canonical_name", "lat", "lon", "region"
    )
    out_of_bounds.write_csv(REPORTS_DIR / "out_of_bounds.csv")
    return sites_frame, links_frame
