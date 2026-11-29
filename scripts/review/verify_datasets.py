#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Verify BGS-review findings before synthesis.

Checks the JSONL schema, controlled vocabularies and evidence references. It
does not judge severity or licence correctness; it rejects findings whose
evidence cannot be resolved.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RUN = "2026-11-29-bgs"
OUT = ROOT / "reports" / "review" / RUN / "audits"
REVIEW = ROOT / "docs" / "reviews" / "2026-11-29-bgs-review"
SNAPSHOTS = Path("/tmp/geocymru-review") / RUN

SEVERITIES = {"S1", "S2", "S3", "S4"}
TRACKS = {"D", "E", "F"}
CATEGORIES = {
    "dataset_value",
    "geospatial_data",
    "licensing_attribution",
    "inference_value",
    "reproducibility",
    "pipeline_integrity",
    "data_correctness",
    "doc_config_drift",
    "information_display",
    "cartography",
    "performance",
    "agent_access",
}
LICENSE_VERDICTS = {
    "open",
    "ogl_view_only",
    "commercial",
    "restricted_unclear",
    "not_applicable",
}
DISPOSITIONS = {
    "integrate",
    "pilot",
    "licence_required",
    "display_only",
    "qa_only",
    "research",
    "reject",
    "not_applicable",
}
EFFORTS = {"S", "M", "L"}
CONFIDENCES = {"high", "medium", "low"}
STATUSES = {"proposed", "verified", "rejected", "merged"}
EVIDENCE_TYPES = {
    "file_line",
    "query",
    "screenshot",
    "dom",
    "task",
    "command",
    "measurement",
    "doc",
    "service_metadata",
    "getmap",
    "coverage",
    "licence_source",
    "scratch_page",
}
REQUIRED = {
    "id",
    "track",
    "severity",
    "category",
    "title",
    "dataset_id",
    "license_verdict",
    "disposition",
    "evidence",
    "observed",
    "expected",
    "impact",
    "recommendation",
    "effort",
    "confidence",
    "needs_human_signoff",
    "status",
}


def candidate_paths(ref: str, track: str) -> list[Path]:
    candidates = [ref]
    candidates.extend(re.split(r"\s+vs\s+|;\s*", ref))
    slug = track.lower()
    paths: list[Path] = []
    for candidate in candidates:
        candidate = candidate.strip().split("#", 1)[0]
        if not candidate:
            continue
        path = Path(candidate)
        if path.is_absolute():
            paths.append(path)
            continue
        paths.extend(
            [
                ROOT / candidate,
                SNAPSHOTS / slug / candidate,
                REVIEW / candidate,
                ROOT / "reports" / "review" / RUN / candidate,
                SNAPSHOTS / slug / "out" / f"track-{slug}" / candidate,
            ]
        )
    return paths


def resolve_file_line(ref: str, track: str) -> str | None:
    references = [part.strip() for part in re.split(r";\s*", ref) if part.strip()]
    if not references:
        return f"not a path:line reference: {ref}"
    for reference in references:
        match = re.match(r"^(.+?):(.+)$", reference)
        if not match:
            continue
        relative, line_spec = match.group(1), match.group(2)
        path = next((item for item in candidate_paths(relative, track) if item.exists()), None)
        if path is None:
            return f"file does not exist: {relative}"
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        for segment in line_spec.split(","):
            segment = segment.strip()
            if not segment:
                continue
            range_match = re.match(r"^(\d+)(?:-(\d+))?$", segment)
            if not range_match:
                return f"not a line range: {reference}"
            start = int(range_match.group(1))
            end = int(range_match.group(2)) if range_match.group(2) else start
            if start < 1 or end > len(lines):
                return f"line out of range: {relative}:{start}-{end} ({len(lines)} lines)"
    return None


def resolve_evidence(evidence: dict[str, Any], track: str) -> str | None:
    kind = evidence.get("type")
    ref = str(evidence.get("ref") or "")
    is_url = ref.startswith(("http://", "https://"))
    if kind == "file_line":
        return resolve_file_line(ref, track)
    if kind == "measurement":
        return (
            None
            if (ref or evidence.get("result") or evidence.get("value"))
            else "measurement evidence is empty"
        )
    if kind in {"screenshot", "dom", "scratch_page"}:
        if not ref:
            return f"{kind} evidence needs a ref"
        if is_url:
            return None
        if not any(path.exists() for path in candidate_paths(ref, track)):
            return f"evidence file does not exist: {ref}"
        return None
    if kind in {"getmap", "coverage"}:
        if not ref:
            return f"{kind} evidence needs a ref"
        if is_url:
            return None
        if not any(path.exists() for path in candidate_paths(ref, track)):
            return f"evidence file does not exist: {ref}"
        return None
    if kind in {"service_metadata", "licence_source"}:
        if not (ref or evidence.get("url") or evidence.get("quote")):
            return f"{kind} evidence needs a ref, url or quote"
        if is_url:
            if kind == "licence_source" and not evidence.get("quote"):
                return "licence_source evidence needs a verbatim quote"
            return None
        if (
            ref
            and not any(path.exists() for path in candidate_paths(ref, track))
            and not evidence.get("url")
        ):
            return f"evidence file does not exist: {ref}"
        if kind == "licence_source" and not evidence.get("quote"):
            return "licence_source evidence needs a verbatim quote"
        return None
    if kind == "command":
        return None if evidence.get("command") else "command evidence has no command"
    if kind == "query":
        return (
            None
            if evidence.get("query") or evidence.get("ref") or evidence.get("result")
            else "query evidence is empty"
        )
    if kind == "task":
        return None if evidence.get("task") or evidence.get("ref") else "task evidence is empty"
    if kind == "doc":
        return None if evidence.get("ref") else "doc evidence has no reference"
    return f"unknown evidence type: {kind}"


def verify_finding(finding: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    missing = REQUIRED - finding.keys()
    if missing:
        errors.append(f"missing fields: {', '.join(sorted(missing))}")
    if not re.fullmatch(r"REV-[DEFM]-[0-9]{3}", str(finding.get("id", ""))):
        errors.append(f"invalid id: {finding.get('id')}")
    if finding.get("track") not in TRACKS:
        errors.append(f"invalid track: {finding.get('track')}")
    if finding.get("severity") not in SEVERITIES:
        errors.append(f"invalid severity: {finding.get('severity')}")
    if finding.get("category") not in CATEGORIES:
        errors.append(f"invalid category: {finding.get('category')}")
    if finding.get("license_verdict") not in LICENSE_VERDICTS:
        errors.append(f"invalid license_verdict: {finding.get('license_verdict')}")
    if finding.get("disposition") not in DISPOSITIONS:
        errors.append(f"invalid disposition: {finding.get('disposition')}")
    if finding.get("effort") not in EFFORTS:
        errors.append(f"invalid effort: {finding.get('effort')}")
    if finding.get("confidence") not in CONFIDENCES:
        errors.append(f"invalid confidence: {finding.get('confidence')}")
    if finding.get("status") not in STATUSES:
        errors.append(f"invalid status: {finding.get('status')}")
    evidence = finding.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        errors.append("evidence must be a non-empty list")
        return errors
    kinds = set()
    for item in evidence:
        if not isinstance(item, dict):
            errors.append("evidence entry is not an object")
            continue
        kinds.add(item.get("type"))
        error = resolve_evidence(item, str(finding.get("track", "")))
        if error:
            errors.append(error)
    if finding.get("severity") == "S1" and not (
        kinds & {"command", "query", "service_metadata", "coverage", "licence_source"}
        or len(evidence) >= 2
    ):
        errors.append(
            "S1 needs a command/query/service/coverage or two independent "
            "evidence entries"
        )
    if finding.get("severity") in {"S3", "S4"} and not (
        kinds
        & {
            "task",
            "screenshot",
            "dom",
            "measurement",
            "service_metadata",
            "getmap",
            "coverage",
            "file_line",
            "doc",
        }
    ):
        errors.append(
            "S3/S4 needs task, screenshot, DOM, measurement or service "
            "evidence"
        )
    if finding.get("category") == "licensing_attribution":
        sources = [
            item
            for item in evidence
            if isinstance(item, dict) and item.get("type") == "licence_source"
        ]
        if len(sources) < 2:
            errors.append("licensing finding needs two licence_source evidence entries")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("findings", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=OUT / "verification.json")
    args = parser.parse_args()

    results: list[dict[str, Any]] = []
    failures = 0
    total = 0
    for path in args.findings:
        if not path.exists():
            results.append({"path": str(path), "status": "missing"})
            failures += 1
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            total += 1
            try:
                finding = json.loads(line)
            except json.JSONDecodeError as error:
                results.append(
                    {
                        "path": str(path),
                        "line": number,
                        "status": "invalid_json",
                        "error": str(error),
                    }
                )
                failures += 1
                continue
            errors = verify_finding(finding)
            if errors:
                failures += 1
            results.append(
                {
                    "path": str(path),
                    "line": number,
                    "id": finding.get("id"),
                    "severity": finding.get("severity"),
                    "status": "ok" if not errors else "invalid",
                    "errors": errors,
                }
            )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "files": [str(path) for path in args.findings],
        "findings": total,
        "failures": failures,
        "results": results,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"verified {total} findings, {failures} failures -> {args.out}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
