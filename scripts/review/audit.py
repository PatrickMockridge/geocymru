#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Deterministic evidence audits for the independent review.

The script measures the repository; it does not decide findings. Reviewers use
the CSVs and the generated manifest as evidence. All output goes under
``reports/review/<run>/audits`` and is gitignored.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
import re
import subprocess
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import yaml

try:
    import pyarrow.parquet as pq
except ImportError:  # pragma: no cover - pyarrow is a project dependency
    pq = None

ROOT = Path(__file__).resolve().parents[2]
RUN = "2026-11-29"
OUT = ROOT / "reports" / "review" / RUN
AUDITS = OUT / "audits"
NORMALIZED = ROOT / "data" / "normalized"
WEB_DATA = ROOT / "web" / "public" / "data"

HEX_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
WORD_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\b")


def ensure_out() -> None:
    AUDITS.mkdir(parents=True, exist_ok=True)


def write_csv(name: str, rows: list[dict[str, Any]]) -> Path:
    ensure_out()
    path = AUDITS / name
    if not rows:
        path.write_text("", encoding="utf-8")
        return path
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_json(name: str, value: Any) -> Path:
    ensure_out()
    path = AUDITS / name
    path.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")
    return path


def run(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, check=False, timeout=60
        )
        return (result.stdout or result.stderr).strip()
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_entry(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": str(path.relative_to(ROOT)), "state": "missing"}
    size = path.stat().st_size
    if path.is_dir():
        files = sorted(item for item in path.rglob("*") if item.is_file())
        return {
            "path": str(path.relative_to(ROOT)),
            "state": "directory",
            "files": len(files),
            "bytes": sum(item.stat().st_size for item in files),
        }
    entry: dict[str, Any] = {
        "path": str(path.relative_to(ROOT)),
        "state": "file",
        "bytes": size,
        "mtime": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
    }
    if size <= 50 * 1024 * 1024:
        entry["sha256"] = sha256(path)
    else:
        entry["sha256"] = f"size-only:{size}"
    return entry


# ---------------------------------------------------------------------------
# Manifest


def manifest(args: argparse.Namespace) -> None:
    sha = args.sha or run(["git", "rev-parse", "HEAD"])
    status = run(["git", "status", "--porcelain"])
    paths = [
        "src/geocymru",
        "web/src",
        "config",
        "reference",
        "docs",
        "data/normalized",
        "web/public/data",
        "web/public/data/llms.txt",
        "config/expected_counts.yaml",
        "config/sources.yaml",
        "Makefile",
        "pyproject.toml",
        "web/package.json",
    ]
    dirty_entries = status.splitlines() if status else []
    harness_prefixes = (
        "?? scripts/review/",
        "?? web/scripts/review-",
        "?? docs-internal/",
    )
    dirty_is_harness_only = bool(dirty_entries) and all(
        entry.startswith(harness_prefixes) for entry in dirty_entries
    )
    payload = {
        "run_id": RUN,
        "review_sha": sha,
        "dirty": bool(dirty_entries),
        "dirty_is_harness_only": dirty_is_harness_only,
        "dirty_entries": dirty_entries,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tool_versions": {
            "python": run([sys_executable(), "--version"]),
            "uv": run(["uv", "--version"]),
            "node": run(["node", "--version"]),
            "npm": run(["npm", "--version"]),
            "chromium": run(["/snap/bin/chromium", "--version"]),
        },
        "inputs": [hash_entry(ROOT / path) for path in paths],
        "commands": [
            "make check",
            "make web-check",
            "uv run geocymru validate",
            "make web",
            "node web/scripts/review-capture.mjs",
        ],
        "excluded_from_reviewer_snapshots": [
            "CHANGELOG.md",
            "docs/ui-audit.md",
            "docs-internal/audits/audit-precious-v1.md",
            "docs-internal/reviews/**",
            ".claude/plans/**",
        ],
    }
    write_json("manifest.json", payload)
    print(f"manifest: {AUDITS / 'manifest.json'}")


def sys_executable() -> str:
    import sys

    return sys.executable


# ---------------------------------------------------------------------------
# Static call graph


def python_modules(root: Path) -> dict[str, Path]:
    modules: dict[str, Path] = {}
    base = ROOT / "src"
    for path in root.rglob("*.py"):
        relative = path.relative_to(base).with_suffix("")
        parts = list(relative.parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        modules[".".join(parts)] = path
    return modules


def resolve_relative(module: str, level: int, imported: str | None) -> str:
    parts = module.split(".")
    if len(parts) < level:
        return imported or ""
    prefix = parts[: len(parts) - level]
    if imported:
        prefix.extend(imported.split("."))
    return ".".join(prefix)


def module_edges(path: Path, module: str) -> set[str]:
    edges: set[str] = set()
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return edges
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("geocymru."):
                    edges.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = resolve_relative(module, node.level, node.module)
                if base:
                    edges.add(base)
                    for alias in node.names:
                        edges.add(f"{base}.{alias.name}")
            elif node.module and node.module.startswith("geocymru."):
                edges.add(node.module)
                for alias in node.names:
                    edges.add(f"{node.module}.{alias.name}")
    return edges


def called_names(path: Path) -> set[str]:
    names: set[str] = set()
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return names
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                names.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                names.add(node.func.attr)
    return names


def static(_: argparse.Namespace) -> None:
    modules = python_modules(ROOT / "src" / "geocymru")
    edges = {name: module_edges(path, name) for name, path in modules.items()}

    roots = {"geocymru.cli"}
    for name in list(modules):
        if name.startswith("geocymru.cli."):
            roots.add(name)
    seen: set[str] = set()
    queue = deque(roots)
    while queue:
        current = queue.popleft()
        if current in seen:
            continue
        seen.add(current)
        for edge in edges.get(current, set()):
            if edge in modules and edge not in seen:
                queue.append(edge)
    reachable = {name for name in seen if name in modules}

    orphan_rows = []
    for name in sorted(modules):
        if name in reachable or modules[name].name == "__init__.py":
            continue
        test_refs = 0
        for test in (ROOT / "tests").glob("test_*.py"):
            text = test.read_text(encoding="utf-8", errors="ignore")
            if name.split(".")[-1] in text or name in text:
                test_refs += 1
        orphan_rows.append(
            {
                "module": name,
                "path": str(modules[name].relative_to(ROOT)),
                "production_reachable": False,
                "test_references": test_refs,
                "status": "test_only" if test_refs else "orphaned",
            }
        )
    write_csv("orphan_modules.csv", orphan_rows)

    definitions: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for name, path in modules.items():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                definitions[node.name].append((name, str(path.relative_to(ROOT))))

    production_calls: set[str] = set()
    for name in reachable:
        production_calls |= called_names(modules[name])

    function_rows = []
    for function, places in sorted(definitions.items()):
        if function.startswith("__"):
            continue
        for module, path in places:
            if module not in reachable:
                continue
            function_rows.append(
                {
                    "function": function,
                    "defined_in": module,
                    "path": path,
                    "production_call_sites": 1 if function in production_calls else 0,
                    "status": "called" if function in production_calls else "no_call_found",
                }
            )
    write_csv("orphan_functions.csv", function_rows)
    print(f"static: {len(orphan_rows)} orphan modules, {len(function_rows)} functions")


# ---------------------------------------------------------------------------
# Warehouse tables and field utilisation


def optional_tables() -> list[str]:
    path = ROOT / "src" / "geocymru" / "warehouse" / "build.py"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "optional" for target in node.targets
        ):
            if isinstance(node.value, (ast.List, ast.Tuple)):
                return [
                    element.value
                    for element in node.value.elts
                    if isinstance(element, ast.Constant) and isinstance(element.value, str)
                ]
    return []


def corpus_text() -> str:
    parts: list[str] = []
    for folder in ("src", "web/src", "config", "reference", "docs", "scripts"):
        for path in (ROOT / folder).rglob("*"):
            if not path.is_file() or path.suffix not in {".py", ".ts", ".tsx", ".yaml", ".yml", ".md", ".json"}:
                continue
            try:
                parts.append(path.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                continue
    return "\n".join(parts)


def fields(_: argparse.Namespace) -> None:
    optional = optional_tables()
    write_csv(
        "warehouse_optional.csv",
        [{"table": table, "in_optional_list": True} for table in optional],
    )

    text = corpus_text()
    rows: list[dict[str, Any]] = []
    if pq is not None and NORMALIZED.exists():
        for path in sorted(NORMALIZED.glob("*.parquet")):
            try:
                schema = pq.read_schema(path)
            except Exception:
                continue
            table = path.stem
            for column in schema.names:
                count = len(re.findall(rf"\b{re.escape(column)}\b", text))
                rows.append(
                    {
                        "table": table,
                        "column": column,
                        "references_in_code_docs": count,
                        "status": "computed_unused" if count == 0 else "referenced",
                    }
                )
    write_csv("field_utilisation.csv", rows)

    sources_path = ROOT / "config" / "sources.yaml"
    sources = yaml.safe_load(sources_path.read_text(encoding="utf-8")).get("sources", {})
    source_rows = []
    for source_id, spec in sources.items():
        references = len(re.findall(rf"\b{re.escape(source_id)}\b", text))
        table_hits = (
            sorted(path.stem for path in NORMALIZED.glob("*.parquet") if source_id in path.stem)
            if NORMALIZED.exists()
            else []
        )
        lane = str(spec.get("lane", ""))
        status = "ingested" if table_hits else "declared_not_ingested"
        if lane in {"citation", "no_publication"}:
            status = "citation_or_restricted"
        source_rows.append(
            {
                "source_id": source_id,
                "lane": lane,
                "ingest_allowed": spec.get("ingest_allowed"),
                "publication_allowed": spec.get("publication_allowed"),
                "code_references": references,
                "normalized_tables": ";".join(table_hits),
                "status": status,
            }
        )
    write_csv("source_surface_matrix.csv", source_rows)
    print(f"fields: {len(rows)} columns, {len(source_rows)} sources")


# ---------------------------------------------------------------------------
# Documentation and numeric claims


def parquet_rows(name: str) -> int | None:
    path = NORMALIZED / name
    if not path.exists() or pq is None:
        return None
    try:
        return pq.read_metadata(path).num_rows
    except Exception:
        return None


def ts_count(path: Path, start: str, end: str = "]") -> int:
    text = path.read_text(encoding="utf-8")
    match = re.search(re.escape(start) + r"(.*?)" + re.escape(end), text, re.S)
    if not match:
        return 0
    return len(re.findall(r"'[^']+'", match.group(1)))


def published_sites() -> int | None:
    path = NORMALIZED / "sites.parquet"
    if not path.exists():
        return None
    try:
        frame = pq.read_table(path, columns=["is_published"]).to_pydict()
        return sum(1 for value in frame.get("is_published", []) if value)
    except Exception:
        return None


def claim_rows() -> list[dict[str, Any]]:
    computed = {
        "sites": parquet_rows("sites.parquet"),
        "sites_published": published_sites(),
        "nmrw": parquet_rows("src_nmrw.parquet"),
        "mine_clusters": parquet_rows("mine_clusters.parquet"),
        "site_structure": parquet_rows("site_structure.parquet"),
        "site_associations": parquet_rows("site_associations.parquet"),
        "site_commodities": parquet_rows("site_commodities.parquet"),
        "precious_grid": parquet_rows("precious_grid.parquet"),
        "precious_tracts": parquet_rows("precious_tracts.parquet"),
        "precious_estimates": parquet_rows("precious_estimates.parquet"),
        "history_nodes": parquet_rows("history_nodes.parquet"),
        "history_edges": parquet_rows("history_edges.parquet"),
    }
    config_layers = len(
        yaml.safe_load((ROOT / "config" / "layers.yaml").read_text(encoding="utf-8")).get(
            "layers", []
        )
    )
    registry = (ROOT / "web" / "src" / "interaction" / "registry.ts").read_text(encoding="utf-8")
    map_layers = len(re.findall(r"^  '[^']+',?$", registry.split("] as const")[0], re.M))
    universe = (ROOT / "web" / "src" / "lib" / "filters.ts").read_text(encoding="utf-8")
    layer_universe = len(re.findall(r"'[^']+'", universe.split("LAYER_UNIVERSE")[1].split("]")[0]))
    computed.update(
        {
            "config_layers": config_layers,
            "map_layers": map_layers,
            "layer_universe": layer_universe,
        }
    )

    checks: list[tuple[str, str, str]] = [
        ("README sites", "README.md", r"([\d,]+)\s+published mine, quarry"),
        ("methodology sites", "docs/methodology.md", r"BGS\s+host\s+covers\s+([\d,]+)\s+of\s+([\d,]+)"),
        ("README NMRW", "README.md", r"([\d,]+)\s+NMRW"),
        ("sources NMRW", "config/sources.yaml", r"([\d,]+)\s+mining and quarrying records"),
        ("expected NMRW", "config/expected_counts.yaml", r"nmrw:\s*\n\s*records:\s*([\d,]+)"),
        ("structure clusters sensitivity", "docs/methodology.md", r"there are\s+([\d,]+)\s+clusters"),
        ("structure clusters current", "docs/methodology.md", r"Current output:\s*([\d,]+)\s+clusters"),
        ("structure rows", "docs/methodology.md", r"([\d,]+)\s+sites with a structure row"),
        ("structure associations", "docs/methodology.md", r"([\d,]+)\s+associations"),
        ("precious grid", "docs/precious-metals.md", r"(?<![\d.,])([\d,]+)\s+cells"),
        ("config layers", "docs/rendering-standard.md", r"currently\s+([\d,]+)\s+ids"),
        ("map layers", "docs/rendering-standard.md", r"closed\s+([\d,]+)-id union"),
        ("map layers stale", "docs/rendering-standard.md", r"bridge .*? the\s+([\d,]+)\s+MapLibre ids"),
    ]
    rows = []
    for label, relative, pattern in checks:
        path = ROOT / relative
        if not path.exists():
            continue
        for match in re.finditer(pattern, path.read_text(encoding="utf-8"), re.I | re.S):
            for group_index, group in enumerate(match.groups()):
                if group and group.replace(",", "").isdigit():
                    claimed = int(group.replace(",", ""))
                    key = _guess_key(label)
                    actual = computed.get(key)
                    if actual is None and label == "methodology sites":
                        actual = computed["sites"]
                    if label == "README sites":
                        actual = computed["sites_published"]
                    if actual is None and label == "README NMRW":
                        actual = computed["nmrw"]
                    if actual is None and label == "sources NMRW":
                        actual = computed["nmrw"]
                    if actual is None and label == "expected NMRW":
                        actual = computed["nmrw"]
                    if label == "methodology sites" and group_index == 0:
                        # The first group is the covered subset (2,771), not the
                        # total; compare only the second group.
                        continue
                    status = (
                        "match"
                        if actual == claimed
                        else "different_denominator"
                        if label in {"README sites", "methodology sites", "sources NMRW"}
                        else "stale_or_ambiguous"
                    )
                    line = path.read_text(encoding="utf-8")[: match.start()].count("\n") + 1
                    rows.append(
                        {
                            "claim": label,
                            "source": f"{relative}:{line}",
                            "claimed": claimed,
                            "computed": actual,
                            "status": status,
                        }
                    )
    return rows


def _guess_key(label: str) -> str:
    return {
        "structure clusters sensitivity": "mine_clusters",
        "structure clusters current": "mine_clusters",
        "structure rows": "site_structure",
        "structure associations": "site_associations",
        "precious grid": "precious_grid",
        "config layers": "config_layers",
        "map layers": "map_layers",
        "map layers stale": "map_layers",
    }.get(label, "")


def docs(_: argparse.Namespace) -> None:
    rows = claim_rows()
    write_csv("count_reconciliation.csv", rows)
    print(f"docs: {len(rows)} claims")


# ---------------------------------------------------------------------------
# Layer matrix


def ts_array(text: str, name: str) -> list[str]:
    match = re.search(rf"export const {name}\s*=\s*\[(.*?)\]\s*as const", text, re.S)
    if not match:
        return []
    return re.findall(r"'([^']+)'", match.group(1))


def layer_rows() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    config = yaml.safe_load((ROOT / "config" / "layers.yaml").read_text(encoding="utf-8"))
    layers = config.get("layers", [])
    plan = (ROOT / "web" / "src" / "map" / "layerPlan.ts").read_text(encoding="utf-8")
    registry = (ROOT / "web" / "src" / "interaction" / "registry.ts").read_text(encoding="utf-8")
    config_ids = ts_array(plan, "CONFIG_LAYER_IDS")
    map_ids = ts_array(registry, "MAP_LAYER_IDS")
    families: dict[str, list[str]] = {}
    family_block = re.search(r"export const CONFIG_LAYER_FAMILY[^=]*=\s*\{(.*?)\};", plan, re.S)
    if family_block:
        for key, value in re.findall(r"(\w+):\s*\[([^\]]*)\]", family_block.group(1)):
            families[key] = re.findall(r"'([^']+)'", value)
    initial_zoom = 7
    url_text = (ROOT / "web" / "src" / "interaction" / "url.ts").read_text(encoding="utf-8")
    zoom_match = re.search(r"zoom:\s*([\d.]+)", url_text)
    if zoom_match:
        initial_zoom = float(zoom_match.group(1))
    rows = []
    for layer in layers:
        layer_id = layer.get("id", "")
        minimum = layer.get("min_zoom", 0)
        maximum = layer.get("max_zoom", 24)
        default = bool(layer.get("default"))
        rows.append(
            {
                "config_id": layer_id,
                "title": layer.get("title", ""),
                "kind": layer.get("kind", ""),
                "default": default,
                "min_zoom": minimum,
                "max_zoom": maximum,
                "visible_at_initial_zoom": default
                and float(minimum) <= initial_zoom <= float(maximum),
                "toggle_in_sidebar": layer_id != "alluvial_gold",
                "unique_model_layer": layer_id in {"alluvial_gold", "mine_structure"},
                "colour_by": layer.get("colour_by", ""),
                "family": ";".join(families.get(layer_id, [])),
                "family_members_present": all(
                    member in map_ids for member in families.get(layer_id, [])
                ),
            }
        )
    totals = {
        "initial_zoom": initial_zoom,
        "config_layers_yaml": len(layers),
        "config_layer_ids_ts": len(config_ids),
        "map_layer_ids": len(map_ids),
        "family_keys": len(families),
        "family_union": len({member for members in families.values() for member in members}),
        "map_ids_not_in_family": sorted(
            set(map_ids) - {member for members in families.values() for member in members}
        ),
    }
    return rows, totals


def layers(_: argparse.Namespace) -> None:
    rows, totals = layer_rows()
    write_csv("layer_matrix.csv", rows)
    write_json("layer_totals.json", totals)
    print(f"layers: {len(rows)} config layers, {totals['map_layer_ids']} map layers")


# ---------------------------------------------------------------------------
# Colour metrics


def parse_hex(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(character * 2 for character in value)
    return tuple(int(value[index : index + 2], 16) for index in (0, 2, 4))  # type: ignore[return-value]


def to_hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(channel))):02x}" for channel in rgb)


def srgb_to_linear(channel: float) -> float:
    value = channel / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def linear_to_srgb(channel: float) -> float:
    value = max(0.0, min(1.0, channel))
    return 12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


def luminance(rgb: tuple[int, int, int]) -> float:
    red, green, blue = (srgb_to_linear(channel) for channel in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: tuple[int, int, int], second: tuple[int, int, int]) -> float:
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def rgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    red, green, blue = (srgb_to_linear(channel) for channel in rgb)
    x = (0.4124564 * red + 0.3575761 * green + 0.1804375 * blue) / 0.95047
    y = (0.2126729 * red + 0.7151522 * green + 0.0721750 * blue) / 1.00000
    z = (0.0193339 * red + 0.1191920 * green + 0.9503041 * blue) / 1.08883

    def f(value: float) -> float:
        return value ** (1 / 3) if value > 0.008856 else 7.787 * value + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def ciede2000(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> float:
    l1, a1, b1 = first
    l2, a2, b2 = second
    c1 = math.hypot(a1, b1)
    c2 = math.hypot(a2, b2)
    c_bar = (c1 + c2) / 2
    g = 0.5 * (1 - math.sqrt(c_bar**7 / (c_bar**7 + 25**7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    delta_l = l2 - l1
    delta_c = c2p - c1p
    if c1p * c2p == 0:
        delta_h = 0.0
    elif abs(h2p - h1p) <= 180:
        delta_h = h2p - h1p
    elif h2p - h1p > 180:
        delta_h = h2p - h1p - 360
    else:
        delta_h = h2p - h1p + 360
    delta_h_prime = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(delta_h / 2))
    l_bar = (l1 + l2) / 2
    c_bar_prime = (c1p + c2p) / 2
    if c1p * c2p == 0:
        h_bar = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        h_bar = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        h_bar = (h1p + h2p + 360) / 2
    else:
        h_bar = (h1p + h2p - 360) / 2
    t = (
        1
        - 0.17 * math.cos(math.radians(h_bar - 30))
        + 0.24 * math.cos(math.radians(2 * h_bar))
        + 0.32 * math.cos(math.radians(3 * h_bar + 6))
        - 0.20 * math.cos(math.radians(4 * h_bar - 63))
    )
    delta_theta = 30 * math.exp(-(((h_bar - 275) / 25) ** 2))
    r_c = 2 * math.sqrt(c_bar_prime**7 / (c_bar_prime**7 + 25**7))
    s_l = 1 + (0.015 * (l_bar - 50) ** 2) / math.sqrt(20 + (l_bar - 50) ** 2)
    s_c = 1 + 0.045 * c_bar_prime
    s_h = 1 + 0.015 * c_bar_prime * t
    r_t = -math.sin(math.radians(2 * delta_theta)) * r_c
    return math.sqrt(
        (delta_l / s_l) ** 2
        + (delta_c / s_c) ** 2
        + (delta_h_prime / s_h) ** 2
        + r_t * (delta_c / s_c) * (delta_h_prime / s_h)
    )


CVD_MATRICES = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}


def simulate(rgb: tuple[int, int, int], name: str) -> tuple[int, int, int]:
    matrix = CVD_MATRICES[name]
    linear = [srgb_to_linear(channel) for channel in rgb]
    return tuple(
        round(linear_to_srgb(sum(matrix[row][column] * linear[column] for column in range(3))) * 255)
        for row in range(3)
    )  # type: ignore[return-value]


def parse_ts_palettes() -> dict[str, dict[str, str]]:
    text = (ROOT / "web" / "src" / "lib" / "colours.ts").read_text(encoding="utf-8")
    palettes: dict[str, dict[str, str]] = {}
    for name, body in re.findall(
        r"export const (\w+): Record<string, string> = \{(.*?)\};", text, re.S
    ):
        palettes[name] = dict(re.findall(r"(\w+):\s*'(#[0-9a-fA-F]{3,6})'", body))
    data_text = (ROOT / "web" / "src" / "lib" / "data.ts").read_text(encoding="utf-8")
    palettes["SITE_TYPES"] = dict(
        (label, colour)
        for label, colour in re.findall(r"id: '([^']+)', label: '[^']+', colour: '(#[0-9a-fA-F]{3,6})'", data_text)
    )
    return palettes


def colour_hexes() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    files = [
        ROOT / "web" / "src" / "lib" / "colours.ts",
        ROOT / "web" / "src" / "lib" / "data.ts",
        ROOT / "web" / "src" / "map" / "map.ts",
        ROOT / "web" / "src" / "interaction" / "registry.ts",
        ROOT / "web" / "src" / "styles.css",
    ]
    for path in files:
        if not path.exists():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in HEX_RE.finditer(line):
                rows.append(
                    {
                        "path": str(path.relative_to(ROOT)),
                        "line": number,
                        "hex": match.group(0).lower(),
                        "context": line.strip()[:120],
                    }
                )
    return rows


def colour(_: argparse.Namespace) -> None:
    palettes = parse_ts_palettes()
    backgrounds = {
        "paper": "#f6f2e8",
        "card": "#fffdf8",
        "line": "#dcd3c2",
        "ink": "#241e16",
    }
    contrast_rows = []
    cvd_rows = []
    duplicate_rows = []
    for palette, values in palettes.items():
        seen: dict[str, list[str]] = defaultdict(list)
        for label, value in values.items():
            seen[value.lower()].append(label)
            for background, background_value in backgrounds.items():
                ratio = contrast(parse_hex(value), parse_hex(background_value))
                contrast_rows.append(
                    {
                        "palette": palette,
                        "label": label,
                        "hex": value,
                        "background": background,
                        "background_hex": background_value,
                        "contrast": round(ratio, 2),
                        "passes_text_aa": ratio >= 4.5,
                        "passes_graphics_aa": ratio >= 3.0,
                    }
                )
        for value, labels in seen.items():
            if len(labels) > 1:
                duplicate_rows.append(
                    {
                        "palette": palette,
                        "hex": value,
                        "labels": ";".join(labels),
                        "kind": "exact_duplicate",
                    }
                )
        labels = list(values)
        for first_index, first_label in enumerate(labels):
            for second_label in labels[first_index + 1 :]:
                first = parse_hex(values[first_label])
                second = parse_hex(values[second_label])
                delta = ciede2000(rgb_to_lab(first), rgb_to_lab(second))
                if delta < 15:
                    duplicate_rows.append(
                        {
                            "palette": palette,
                            "hex": f"{values[first_label]}/{values[second_label]}",
                            "labels": f"{first_label};{second_label}",
                            "kind": "near_duplicate",
                            "delta_e_2000": round(delta, 2),
                        }
                    )
                for condition, matrix_name in CVD_MATRICES.items():
                    simulated_delta = ciede2000(
                        rgb_to_lab(simulate(first, condition)),
                        rgb_to_lab(simulate(second, condition)),
                    )
                    cvd_rows.append(
                        {
                            "palette": palette,
                            "condition": condition,
                            "first": first_label,
                            "first_hex": values[first_label],
                            "second": second_label,
                            "second_hex": values[second_label],
                            "delta_e_2000": round(simulated_delta, 2),
                            "passes_delta_10": simulated_delta >= 10,
                        }
                    )
    write_csv("colour_contrast.csv", contrast_rows)
    write_csv("colour_cvd.csv", cvd_rows)
    write_csv("colour_duplicates.csv", duplicate_rows)
    write_csv("hex_sources.csv", colour_hexes())
    print(f"colour: {len(contrast_rows)} contrasts, {len(cvd_rows)} CVD pairs")


# ---------------------------------------------------------------------------
# Control and data contracts


def contracts(_: argparse.Namespace) -> None:
    text = (ROOT / "web" / "src" / "interaction" / "contracts.ts").read_text(encoding="utf-8")
    contracts_rows = [
        {
            "id": identifier,
            "label": label,
            "action_type": action,
            "result": result,
        }
        for identifier, label, action, result in re.findall(
            r"\{ id: '([^']+)', label: '([^']*)', actionType: '([^']+)', result: '([^']+)' \}",
            text,
        )
    ]
    usage: dict[str, int] = defaultdict(int)
    for path in (ROOT / "web" / "src").rglob("*"):
        if path.suffix not in {".ts", ".tsx"}:
            continue
        for match in re.finditer(r'data-control="([^"]+)"', path.read_text(encoding="utf-8")):
            usage[match.group(1)] += 1
    usage_rows = []
    for row in contracts_rows:
        count = usage.get(row["id"], 0)
        if count:
            status = "used"
        elif row["id"].startswith("map."):
            status = "map_action_registry"
        else:
            status = "declared_not_found_in_components"
        usage_rows.append(
            {
                "id": row["id"],
                "declared": True,
                "data_control_occurrences": count,
                "status": status,
            }
        )
    for identifier, count in sorted(usage.items()):
        if not any(row["id"] == identifier for row in contracts_rows):
            usage_rows.append(
                {
                    "id": identifier,
                    "declared": False,
                    "data_control_occurrences": count,
                    "status": "used_without_contract",
                }
            )
    write_csv("control_contracts.csv", contracts_rows)
    write_csv("control_usage.csv", usage_rows)

    synthesis_refs = []
    for path in (ROOT / "web" / "src").rglob("*"):
        if path.suffix not in {".ts", ".tsx"}:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "synthesis" in line and "state.synthesis" in line:
                synthesis_refs.append(
                    {
                        "path": str(path.relative_to(ROOT)),
                        "line": number,
                        "context": line.strip()[:160],
                    }
                )
    write_csv("synthesis_consumers.csv", synthesis_refs)

    inference_text = (ROOT / "web" / "src" / "lib" / "inference.ts").read_text(encoding="utf-8")
    interface = re.search(r"export interface Inference \{(.*?)\n\}", inference_text, re.S)
    fields = []
    if interface:
        for name in re.findall(r"^\s{2}(\w+)\??:", interface.group(1), re.M):
            fields.append(name)
    sample = WEB_DATA / "site_inference.json"
    sample_keys: set[str] = set()
    if sample.exists():
        payload = json.loads(sample.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            for value in payload.values():
                if isinstance(value, dict):
                    sample_keys.update(value)
                    break
        elif isinstance(payload, list) and payload and isinstance(payload[0], dict):
            sample_keys.update(payload[0])
    write_csv(
        "contract_fields.csv",
        [
            {
                "field": field,
                "in_interface": True,
                "in_sample_json": field in sample_keys,
                "status": "present" if field in sample_keys else "interface_only",
            }
            for field in fields
        ],
    )
    print(f"contracts: {len(contracts_rows)} controls, {len(fields)} inference fields")


# ---------------------------------------------------------------------------
# Flagship validation coverage


FLAGSHIP = [
    ("sites", "sites"),
    ("site_commodities", "site_commodities"),
    ("mine_clusters", "mine_clusters"),
    ("site_structure", "site_structure"),
    ("site_associations", "site_associations"),
    ("precious_grid", "precious_grid"),
    ("precious_tracts", "precious_tracts"),
    ("precious_estimates", "precious_estimates"),
    ("precious_gold_targets", "precious_gold_targets"),
    ("precious_silver_targets", "precious_silver_targets"),
    ("history_nodes", "history_nodes"),
    ("history_edges", "history_edges"),
]


def _first_where(items: list[dict[str, Any]], predicate: Callable[[dict[str, Any]], bool]) -> dict[str, Any] | None:
    return next((item for item in items if predicate(item)), None)


REFERENCE_PATHS = [
    "reports/structure_sensitivity.csv",
    "reports/inference_conflicts.csv",
    "reports/history_coverage.csv",
    "reports/commodity_coverage.csv",
    "reports/precious_coverage.csv",
    "reports/precious_estimates.csv",
    "reports/precious_tracts.csv",
    "reports/precious_units.csv",
    "config/expected_counts.yaml",
    "config/layers.yaml",
    "config/sources.yaml",
    "config/precious/criteria.yaml",
    "config/precious/specialist_lenses.yaml",
    "config/precious/assumptions.yaml",
    "config/precious/provinces.yaml",
    "reference/landforms.yaml",
    "docs/methodology.md",
    "docs/precious-metals.md",
    "docs/state-model.md",
    "docs/rendering-standard.md",
    "docs/ui-interaction.md",
    "web/public/data/llms.txt",
    "web/public/data/datapackage.json",
    "web/public/data/layers.json",
    "web/public/data/manifest.json",
    "web/public/data/precious/index.json",
    "web/public/data/precious/validation.json",
    "web/public/data/precious/alluvial.json",
    "web/public/data/precious/assumptions.json",
    "web/public/data/history/index.json",
]


def pack(_: argparse.Namespace) -> None:
    pack_dir = OUT / "pack"
    pack_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for relative in REFERENCE_PATHS:
        path = ROOT / relative
        entry = hash_entry(path)
        entry["reference"] = relative
        entries.append(entry)
    manifest_path = AUDITS / "manifest.json"
    if manifest_path.exists():
        (pack_dir / "manifest.json").write_text(
            manifest_path.read_text(encoding="utf-8"), encoding="utf-8"
        )
    answer_key_path = OUT / "tasks" / "answer-key.yaml"
    if answer_key_path.exists():
        (pack_dir / "tasks").mkdir(exist_ok=True)
        (pack_dir / "tasks" / "answer-key.yaml").write_text(
            answer_key_path.read_text(encoding="utf-8"), encoding="utf-8"
        )
    (pack_dir / "reference-index.json").write_text(
        json.dumps(entries, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(f"pack: {pack_dir}")


def answer_key(_: argparse.Namespace) -> None:
    clusters = json.loads((WEB_DATA / "mine_clusters.json").read_text(encoding="utf-8"))
    trend = _first_where(clusters, lambda item: item.get("trend_mid_lon") is not None)
    alluvial = json.loads((WEB_DATA / "precious" / "alluvial.json").read_text(encoding="utf-8"))
    high = _first_where(alluvial.get("reaches", []), lambda item: item.get("class") == "high")
    precious = json.loads((WEB_DATA / "precious" / "index.json").read_text(encoding="utf-8"))
    estimates = [
        row
        for row in csv.DictReader(
            (ROOT / "reports" / "precious_estimates.csv").read_text(encoding="utf-8").splitlines()
        )
        if row.get("scope") == "unit" and row.get("commodity") == "AG"
    ]
    silver_unit = estimates[0] if estimates else None
    inference = json.loads((WEB_DATA / "site_inference.json").read_text(encoding="utf-8"))
    both = [
        site_id
        for site_id, value in inference.items()
        if value.get("commodities_stated") and value.get("commodities_inferred")
    ]
    inferred_only = _first_where(
        list(inference.items()),
        lambda item: bool(item[1].get("commodities_inferred"))
        and not item[1].get("commodities_stated"),
    )
    stated_only = _first_where(
        list(inference.items()),
        lambda item: bool(item[1].get("commodities_stated"))
        and not item[1].get("commodities_inferred"),
    )
    probe = _first_where(
        list(inference.items()), lambda item: item[1].get("host_source") == "probe"
    )
    search = json.loads((WEB_DATA / "search-index.json").read_text(encoding="utf-8"))
    districts = json.loads((WEB_DATA / "district_profiles.json").read_text(encoding="utf-8"))
    by_district = {row["district_id"]: row for row in districts}

    payload: dict[str, Any] = {
        "run_id": RUN,
        "review_sha": run(["git", "rev-parse", "HEAD"]),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tasks": {
            "T1": {
                "cluster": trend,
                "normative": "The line is an alignment of recorded workings against mapped 1:625k faults; not a mapped vein or resource.",
            },
            "T2": {
                "counts": alluvial.get("counts"),
                "calibration_status": alluvial.get("calibration_status"),
                "documented_localities": len(alluvial.get("localities", [])),
                "example_high_reach": high,
                "normative": "A high class is a relative screening score, not a probability, resource or panning guide; the layer is uncalibrated with fewer than five documented localities.",
            },
            "T3": {
                "silver_unit": silver_unit,
                "index_row": next(
                    (row for row in precious.get("units", []) if row["id"] == silver_unit["unit_id"]),
                    None,
                )
                if silver_unit
                else None,
                "normative": "P10-P90 is an 80% interval for modelled historical output, not reserves or resources; recorded output is a floor.",
            },
            "T4": {
                "sites_with_stated_and_inferred": both,
                "inferred_only_example": inferred_only,
                "stated_only_example": stated_only,
                "normative": "Stated and observed commodities are source facts; inferred commodities are labelled and never promoted to sites.commodities. In the current build no site has both, so check whether that is intended.",
            },
            "T5": {
                "site_id": probe[0] if probe else None,
                "facts": probe[1] if probe else None,
                "normative": "A quarry-probe host is a same-unit outcrop proxy at 1:625k, not site-scale geology.",
            },
            "T6": {
                "gold_sites": sum(1 for row in search if "AU" in row.get("c", [])),
                "gold_sites_2plus_sources": sum(
                    1 for row in search if "AU" in row.get("c", []) and row.get("s", 0) >= 2
                ),
                "normative": "Commodity and source-floor filters exist; district, period, source and confidence filters do not.",
            },
            "T7": {
                "central_wales": by_district.get("central_wales"),
                "halkyn_minera": by_district.get("halkyn_minera"),
                "normative": "District confidence is a profile strength, not a site-level probability.",
            },
            "T8": {
                "controls": ["sidebar.synthesis-gold", "sidebar.synthesis-silver"],
                "normative": "The control label must match the rendered effect; a URL-only change is a trust defect.",
            },
            "T9": {
                "precious_clusters_placeholder": True,
                "normative": "Warehouse queries return evidence; placeholder tools and missing files are contract defects.",
            },
            "T10": {
                "one_source_site": next((row for row in search if row.get("s") == 1), None),
                "normative": "A site with no returned sources says 'No source records', not perpetual loading.",
            },
        },
    }
    ensure_out()
    tasks_dir = OUT / "tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(payload, sort_keys=False)
    (tasks_dir / "answer-key.yaml").write_text(text, encoding="utf-8")
    authored = ROOT / "docs" / "reviews" / (RUN + "-independent-review") / "tasks"
    authored.mkdir(parents=True, exist_ok=True)
    (authored / "answer-key.yaml").write_text(text, encoding="utf-8")
    print(f"answer-key: {tasks_dir / 'answer-key.yaml'}")


def validate_coverage(_: argparse.Namespace) -> None:
    expected = yaml.safe_load(
        (ROOT / "config" / "expected_counts.yaml").read_text(encoding="utf-8")
    ).get("counts", {})
    checks_text = (ROOT / "src" / "geocymru" / "validate" / "checks.py").read_text(
        encoding="utf-8"
    )
    publish_text = (ROOT / "src" / "geocymru" / "publish" / "publish.py").read_text(
        encoding="utf-8"
    )
    mcp_text = (ROOT / "src" / "geocymru" / "mcp" / "server.py").read_text(encoding="utf-8")
    web_text = "\n".join(
        path.read_text(encoding="utf-8", errors="ignore")
        for path in (ROOT / "web" / "src").rglob("*")
        if path.suffix in {".ts", ".tsx"}
    )
    rows = []
    for table, token in FLAGSHIP:
        rows.append(
            {
                "output": table,
                "expected_counts_entry": table in expected,
                "validate_reference": token in checks_text,
                "publish_reference": token in publish_text,
                "mcp_reference": token in mcp_text,
                "ui_reference": token in web_text,
                "status": "covered"
                if table in expected and token in checks_text
                else "ungated",
            }
        )
    write_csv("validator_coverage.csv", rows)
    print(f"validate-coverage: {len(rows)} outputs")


# ---------------------------------------------------------------------------
# CLI


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=[
        "manifest",
        "static",
        "fields",
        "docs",
        "layers",
        "colour",
        "contracts",
        "validate-coverage",
        "answer-key",
        "pack",
    ])
    parser.add_argument("--sha", default="", help="review commit SHA for the manifest")
    args = parser.parse_args()
    commands: dict[str, Callable[[argparse.Namespace], None]] = {
        "manifest": manifest,
        "static": static,
        "fields": fields,
        "docs": docs,
        "layers": layers,
        "colour": colour,
        "contracts": contracts,
        "validate-coverage": validate_coverage,
        "answer-key": answer_key,
        "pack": pack,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()
