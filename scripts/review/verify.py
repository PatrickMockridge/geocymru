#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Verify reviewer findings before synthesis.

Checks the JSONL schema, controlled vocabularies and evidence references. It
does not judge severity; it only rejects findings whose evidence cannot be
resolved.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RUN = "2026-11-29"
OUT = ROOT / "reports" / "review" / RUN / "audits"
SNAPSHOTS = Path("/tmp/geocymru-review") / RUN
REVIEW_EVIDENCE = ROOT / "reports" / "review" / RUN

SEVERITIES = {"S1", "S2", "S3", "S4"}
CATEGORIES = {
    "pipeline_integrity",
    "data_correctness",
    "inference_value",
    "doc_config_drift",
    "information_display",
    "interaction",
    "accessibility",
    "cartography",
    "performance",
    "licensing_attribution",
    "agent_access",
}
EFFORTS = {"S", "M", "L"}
CONFIDENCES = {"high", "medium", "low"}
STATUSES = {"proposed", "verified", "rejected", "merged"}
REQUIRED = {
    "id",
    "track",
    "severity",
    "category",
    "title",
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
        candidate = candidate.strip()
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
                REVIEW_EVIDENCE / candidate,
                REVIEW_EVIDENCE / "shots" / candidate,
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
    if kind == "file_line":
        return resolve_file_line(ref, track)
    if kind in {"screenshot", "dom", "measurement"}:
        if not any(path.exists() for path in candidate_paths(ref, track)):
            return f"evidence file does not exist: {ref}"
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
    if finding.get("severity") not in SEVERITIES:
        errors.append(f"invalid severity: {finding.get('severity')}")
    if finding.get("category") not in CATEGORIES:
        errors.append(f"invalid category: {finding.get('category')}")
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
    for item in evidence:
        if not isinstance(item, dict):
            errors.append("evidence entry is not an object")
            continue
        error = resolve_evidence(item, str(finding.get("track", "")))
        if error:
            errors.append(error)
    kinds = {item.get("type") for item in evidence if isinstance(item, dict)}
    if finding.get("severity") == "S1" and not (
        kinds & {"command", "query"} or len(evidence) >= 2
    ):
        errors.append("S1 needs a command/query or two independent evidence entries")
    if finding.get("severity") in {"S3", "S4"} and not (
        kinds & {"task", "screenshot", "dom", "measurement"}
    ):
        errors.append("S3/S4 needs task, screenshot, DOM or measurement evidence")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("findings", nargs="+", type=Path)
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
                    {"path": str(path), "line": number, "status": "invalid_json", "error": str(error)}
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

    OUT.mkdir(parents=True, exist_ok=True)
    report = {
        "files": [str(path) for path in args.findings],
        "findings": total,
        "failures": failures,
        "results": results,
    }
    (OUT / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"verified {total} findings, {failures} failures -> {OUT / 'verification.json'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
