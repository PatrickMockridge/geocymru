# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Controlled vocabularies and raw-value parsing.

Raw values are always retained alongside the mapped value so a reader can see
what the source actually said.
"""

from __future__ import annotations

import re
import unicodedata

# --- commodities -------------------------------------------------------------

COMMODITY_WORDS: dict[str, str] = {
    # symbols
    "pb": "PB", "zn": "ZN", "ag": "AG", "cu": "CU", "au": "AU", "fe": "FE",
    "mn": "MN", "sn": "SN", "w": "W", "ni": "NI", "co": "CO", "as": "AS",
    "ba": "BA", "s": "SULPHUR", "hg": "HG", "sb": "SB", "tl": "TL", "in": "IN",
    # words
    "lead": "PB", "zinc": "ZN", "silver": "AG", "copper": "CU", "gold": "AU",
    "iron": "FE", "manganese": "MN", "tin": "SN", "tungsten": "W",
    "nickel": "NI", "cobalt": "CO", "arsenic": "AS", "barytes": "BA",
    "baryte": "BA", "barite": "BA", "sulphur": "SULPHUR", "pyrites": "SULPHUR",
    "coal": "COAL", "anthracite": "COAL", "slate": "SLATE", "limestone": "STONE",
    "sandstone": "STONE", "granite": "STONE", "igneous": "STONE",
    "aggregate": "STONE", "sand": "SAND_GRAVEL", "gravel": "SAND_GRAVEL",
    "shale": "OIL_SHALE", "oil shale": "OIL_SHALE", "clay": "CLAY",
    "ochre": "OCHRE", "silica": "SILICA", "quartz": "SILICA",
    # source-specific abbreviations seen in Metal Mines `ore`
    "mangane": "MN", "calc": "CALCITE", "lmst": "STONE",
}

# Wikidata P1056/P186 product labels mapped to commodity codes.
_PRODUCT_WORDS: dict[str, str] = {
    "gold ore": "AU", "gold": "AU",
    "copper ore": "CU", "copper": "CU",
    "lead ore": "PB", "lead": "PB",
    "zinc ore": "ZN", "zinc": "ZN",
    "silver ore": "AG", "silver": "AG",
    "coal": "COAL", "anthracite": "COAL",
    "slate": "SLATE",
    "limestone": "STONE", "sandstone": "STONE", "granite": "STONE",
    "iron ore": "FE", "iron": "FE",
    "manganese ore": "MN", "manganese ores": "MN", "manganese": "MN",
    "baryte": "BA", "barytes": "BA", "barite": "BA",
    "clay": "CLAY",
    "sand": "SAND_GRAVEL", "gravel": "SAND_GRAVEL", "sand and gravel": "SAND_GRAVEL",
    "silica": "SILICA", "ochre": "OCHRE",
}


def commodity_key(codes: list[str]) -> str:
    """Delimited commodity token used by the map filter.

    The delimiters stop ``|CO|`` matching ``|COAL|``. An empty record becomes
    ``|NONE|`` so it is selectable as a positive value.
    """
    values = sorted({code for code in codes if code and code != "NONE"})
    return "|" + "|".join(values) + "|" if values else "|NONE|"


def parse_products(products: list[str]) -> list[str]:
    """Map Wikidata product/material labels to commodity codes."""
    found: list[str] = []
    for product in products:
        key = product.casefold().strip()
        mapped = _PRODUCT_WORDS.get(key)
        if mapped is None:
            for word, code in _PRODUCT_WORDS.items():
                if word in key:
                    mapped = code
                    break
        if mapped and mapped not in found:
            found.append(mapped)
    return found

_SYMBOL_RE = re.compile(r"\b([A-Z][a-z]?)\b")
_TOKEN_SPLIT = re.compile(r"[,;/&\s]+")


def parse_commodities(raw: str) -> list[str]:
    """Map a free-text commodity string to vocabulary values, preserving order."""
    if not raw:
        return []
    found: list[str] = []
    tokens = [t.strip() for t in _TOKEN_SPLIT.split(raw) if t.strip()]
    for token in tokens:
        key = token.casefold().strip(" .()")
        mapped = COMMODITY_WORDS.get(key)
        if mapped is None:
            for sym in _SYMBOL_RE.findall(token):
                mapped = COMMODITY_WORDS.get(sym.casefold())
                if mapped:
                    break
        if mapped and mapped not in found:
            found.append(mapped)
    return found


# --- site types --------------------------------------------------------------

SITE_TYPES = {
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
}

_MINECAN_TYPES = {
    "named workings": "workings",
    "unnamed workings": "workings",
    "supplementary minelist": "unknown",
    "unworked  outcropping mineralisation": "mineralisation",
    "unworked outcropping mineralisation": "mineralisation",
}


def parse_minescan_type(raw: str) -> str:
    return _MINECAN_TYPES.get(" ".join(raw.casefold().split()), "unknown")


def parse_wikidata_type(label: str) -> str:
    label = label.casefold()
    if "quarry" in label:
        return "quarry"
    if "opencast" in label or "open cast" in label:
        return "opencast"
    if "mine" in label or "colliery" in label or "pit" in label:
        return "mine_underground"
    return "unknown"


# --- periods -----------------------------------------------------------------

_PERIODS = [
    ("pre_1700", 0, 1699),
    ("1700_1799", 1700, 1799),
    ("1800_1849", 1800, 1849),
    ("1850_1899", 1850, 1899),
    ("1900_1949", 1900, 1949),
    ("1950_1999", 1950, 1999),
    ("2000_plus", 2000, 9999),
]

_YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")


def parse_years(raw: str) -> tuple[int | None, int | None]:
    """Extract the earliest and latest plausible year from a free-text date."""
    if not raw:
        return None, None
    years = [int(y) for y in _YEAR_RE.findall(raw)]
    if not years:
        return None, None
    return min(years), max(years)


def period_bucket(year: int | None) -> str | None:
    if year is None:
        return None
    for name, start, end in _PERIODS:
        if start <= year <= end:
            return name
    return None


# --- names -------------------------------------------------------------------

_SUFFIXES = {
    "mine", "mines", "quarry", "quarries", "colliery", "collieries", "pit",
    "pits", "adit", "adits", "level", "levels", "workings", "works", "slate",
    "gold", "copper", "lead", "zinc", "iron",
}


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalise_name(name: str) -> str:
    text = strip_accents(name).casefold()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    words = [w for w in text.split() if w]
    while words and words[0] in {"the"}:
        words.pop(0)
    # Only strip generic words at the end: "Abbey Consols Mine" -> "abbey consols"
    # but "Gold Hill" keeps "gold".
    while len(words) > 1 and words[-1] in _SUFFIXES:
        words.pop()
    return " ".join(words)


def slugify(name: str, max_len: int = 48) -> str:
    """Readable slug that keeps the full name, for site IDs and URLs."""
    text = strip_accents(name).casefold()
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return slug[:max_len] or "site"
