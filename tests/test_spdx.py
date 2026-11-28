# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCOPES: dict[str, tuple[str, ...]] = {
    "src": (".py",),
    "tests": (".py",),
    "web/src": (".ts", ".tsx", ".css"),
    "web/scripts": (".mjs",),
    "scripts": (".sh",),
}

HEADER: dict[str, tuple[str, ...]] = {
    ".py": (
        "# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge",
        "# SPDX-License-Identifier: AGPL-3.0-or-later",
    ),
    ".ts": (
        "// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge",
        "// SPDX-License-Identifier: AGPL-3.0-or-later",
    ),
    ".tsx": (
        "// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge",
        "// SPDX-License-Identifier: AGPL-3.0-or-later",
    ),
    ".mjs": (
        "// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge",
        "// SPDX-License-Identifier: AGPL-3.0-or-later",
    ),
    ".sh": (
        "# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge",
        "# SPDX-License-Identifier: AGPL-3.0-or-later",
    ),
    ".css": (
        "/* SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge",
        " * SPDX-License-Identifier: AGPL-3.0-or-later */",
    ),
}

SENTINELS = (
    "web/src/map/scene.ts",
    "web/scripts/ui-gate.mjs",
    "scripts/deploy_pages.sh",
    "Makefile",
)


def test_every_source_file_has_the_spdx_header() -> None:
    missing: list[str] = []
    checked = 0
    for scope, suffixes in SCOPES.items():
        for path in (ROOT / scope).rglob("*"):
            if not path.is_file() or path.suffix not in suffixes:
                continue
            checked += 1
            lines = path.read_text(encoding="utf-8").splitlines()[:4]
            expected = HEADER[path.suffix]
            if not all(line in lines for line in expected):
                missing.append(str(path.relative_to(ROOT)))

    makefile = (ROOT / "Makefile").read_text(encoding="utf-8").splitlines()[:4]
    checked += 1
    if "# SPDX-License-Identifier: AGPL-3.0-or-later" not in makefile:
        missing.append("Makefile")

    assert checked >= 150, f"SPDX walk found only {checked} files"
    assert not missing, "missing SPDX headers:\n" + "\n".join(sorted(missing))


def test_spdx_sentinels_exist() -> None:
    for name in SENTINELS:
        assert (ROOT / name).is_file(), f"SPDX sentinel missing: {name}"
