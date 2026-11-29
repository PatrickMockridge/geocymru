# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT_PATH = ROOT / "scripts" / "review" / "audit.py"
spec = importlib.util.spec_from_file_location("review_audit", AUDIT_PATH)
assert spec and spec.loader
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def _palettes() -> dict[str, dict[str, str]]:
    text = (ROOT / "web" / "src" / "lib" / "colours.ts").read_text(encoding="utf-8")
    palettes = {}
    for name, body in re.findall(
        r"export const (\w+): Record<string, string> = \{(.*?)\};", text, re.S
    ):
        palettes[name] = dict(
            re.findall(r"(\w+):\s*'(#[0-9a-fA-F]{6})'", body)
        )
    return palettes


def test_palettes_have_no_exact_duplicates():
    for name in ("TYPE_HEX", "ACCESS_HEX", "DEPTH_HEX", "HERITAGE_HEX"):
        values = _palettes()[name]
        assert len(values) == len(set(values.values())), name


def test_categorical_palettes_meet_graphics_contrast():
    background = audit.parse_hex("#f6f2e8")
    for name in ("TYPE_HEX", "ACCESS_HEX", "DEPTH_HEX", "HERITAGE_HEX"):
        for label, value in _palettes()[name].items():
            ratio = audit.contrast(audit.parse_hex(value), background)
            assert ratio >= 3.0, f"{name}.{label} {value} contrast {ratio:.2f}"
