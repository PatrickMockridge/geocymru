# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Historical date ranges with explicit precision.

Curated history dates are stricter than the source-string parser in
``normalize.vocabulary``: they must say whether a year is a point, a range, a
decade, a century or an approximation. Negative years are BCE.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from geocymru.history.models import HistoricalDate

MIN_YEAR = -4000
MAX_YEAR = 2100
PRECISIONS = {"day", "year", "decade", "century", "range", "circa", "unknown"}


def validate_date(value: HistoricalDate, label: str = "date") -> list[str]:
    errors: list[str] = []
    start, end = value.start_year, value.end_year
    if value.precision not in PRECISIONS:
        errors.append(f"{label}: invalid precision {value.precision!r}")
    if start is not None and not (MIN_YEAR <= start <= MAX_YEAR):
        errors.append(f"{label}: start_year {start} outside {MIN_YEAR}..{MAX_YEAR}")
    if end is not None and not (MIN_YEAR <= end <= MAX_YEAR):
        errors.append(f"{label}: end_year {end} outside {MIN_YEAR}..{MAX_YEAR}")
    if start is not None and end is not None and start > end:
        errors.append(f"{label}: start_year {start} is after end_year {end}")
    if value.precision == "circa" and not value.circa:
        errors.append(f"{label}: precision 'circa' requires circa: true")
    if (
        value.circa
        and value.display
        and not value.display.lower().startswith(("c.", "c ", "circa"))
    ):
        errors.append(f"{label}: circa date display should begin 'c.'")
    if value.precision == "day":
        for field, iso in (("start_iso", value.start_iso), ("end_iso", value.end_iso)):
            if iso is None:
                continue
            try:
                year = int(iso[:4])
            except (TypeError, ValueError):
                errors.append(f"{label}: {field} is not an ISO date")
                continue
            if start is not None and year != start and field == "start_iso":
                errors.append(f"{label}: {field} year does not match start_year")
            if end is not None and year != end and field == "end_iso":
                errors.append(f"{label}: {field} year does not match end_year")
    if value.display == "" and start is not None:
        errors.append(f"{label}: dated row needs a display string")
    return errors


def date_fields(value: HistoricalDate | None) -> dict[str, object]:
    if value is None:
        return {
            "date_start": None,
            "date_end": None,
            "date_precision": "unknown",
            "date_display": "",
        }
    return {
        "date_start": value.start_year,
        "date_end": value.end_year,
        "date_precision": value.precision,
        "date_display": value.display,
    }


def overlaps(value: HistoricalDate | None, start_year: int, end_year: int) -> bool:
    if value is None:
        return False
    start = value.start_year if value.start_year is not None else value.end_year
    end = value.end_year if value.end_year is not None else value.start_year
    if start is None or end is None:
        return False
    return start <= end_year and end >= start_year
