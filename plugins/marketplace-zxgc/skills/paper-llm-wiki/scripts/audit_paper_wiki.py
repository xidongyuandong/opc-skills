#!/usr/bin/env python3
"""Audit paper wikis and governed domain knowledge profiles."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any


REQUIRED_DIRS = ["raw", "ir", "synthesis", "wiki", "meta", "queries", "logs"]
REQUIRED_META = ["meta/ontology.md", "meta/terminology.md", "meta/unresolved_conflicts.md"]
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
SENSITIVE_MARKERS = (".ssh", "credentials", "secrets", "tokens", "auth.json", ".env")
DEFAULT_ROOT = Path.home() / ".codex" / "kg" / "paper-kg"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit a Paper LLM Wiki scaffold or compiled wiki.")
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help=f"Wiki root directory (default: {DEFAULT_ROOT})")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    parser.add_argument("--strict", action="store_true", help="Return nonzero when governance issues are found")
    return parser.parse_args()


def markdown_files(root: Path, rel: str) -> list[Path]:
    base = root / rel
    return sorted(base.rglob("*.md")) if base.exists() else []


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}
    return {line.split(":", 1)[0].strip(): line.split(":", 1)[1].strip() for line in text[4:end].splitlines() if ":" in line}


def raw_refs_in_ir(root: Path) -> set[str]:
    refs: set[str] = set()
    for path in markdown_files(root, "ir"):
        meta = parse_frontmatter(read_text(path))
        if meta.get("raw_path"):
            refs.add(meta["raw_path"].strip("`"))
    return refs


def broken_links(root: Path) -> list[dict[str, str]]:
    broken = []
    for path in root.rglob("*.md"):
        for target in LINK_RE.findall(read_text(path)):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = target.split("#", 1)[0]
            if clean and not (path.parent / clean).resolve().exists():
                broken.append({"file": str(path.relative_to(root)), "target": target})
    return broken


def load_domain_manifest(root: Path, issues: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    manifest_path = root / "source_manifest.jsonl"
    if not manifest_path.is_file():
        issues.append({"severity": "high", "type": "missing_source_manifest", "path": "source_manifest.jsonl"})
        return {}
    rows: dict[str, dict[str, Any]] = {}
    for line_no, line in enumerate(read_text(manifest_path).splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            issues.append({"severity": "high", "type": "invalid_manifest_json", "line": line_no})
            continue
        source_id, raw_path = row.get("source_id", ""), row.get("raw_path", "")
        if not source_id or not raw_path or not row.get("checksum_sha256"):
            issues.append({"severity": "high", "type": "incomplete_manifest_row", "line": line_no})
            continue
        if any(marker in raw_path.lower() for marker in SENSITIVE_MARKERS) or not raw_path.startswith("raw/"):
            issues.append({"severity": "high", "type": "manifest_path_forbidden", "source_id": source_id, "raw_path": raw_path})
            continue
        raw = root / raw_path
        if not raw.is_file():
            issues.append({"severity": "high", "type": "manifest_raw_missing", "source_id": source_id, "raw_path": raw_path})
            continue
        actual = hashlib.sha256(raw.read_bytes()).hexdigest()
        if actual != row["checksum_sha256"]:
            issues.append({"severity": "high", "type": "checksum_mismatch", "source_id": source_id})
        if row.get("source_kind") == "snapshot" and row.get("artifact_phase") != "snapshot-local-read":
            issues.append({"severity": "high", "type": "snapshot_phase_invalid", "source_id": source_id})
        if row.get("source_kind") == "snapshot" and not row.get("captured_at"):
            issues.append({"severity": "medium", "type": "snapshot_missing_captured_at", "source_id": source_id})
        rows[source_id] = row
    return rows


def audit_domain(root: Path, issues: list[dict[str, Any]]) -> dict[str, int]:
    manifest = load_domain_manifest(root, issues)
    covered, scenarios = set(), 0
    for path in markdown_files(root, "ir"):
        text, meta = read_text(path), parse_frontmatter(read_text(path))
        source_id = meta.get("source_id", "")
        required = ["source_id", "raw_path", "evidence_tier", "applicability", "conflict_status", "valid_from"]
        missing = [name for name in required if not meta.get(name)]
        if missing:
            issues.append({"severity": "high", "type": "domain_ir_missing_fields", "path": str(path.relative_to(root)), "fields": missing})
        if source_id not in manifest:
            issues.append({"severity": "high", "type": "domain_ir_unknown_source", "path": str(path.relative_to(root)), "source_id": source_id})
        else:
            covered.add(source_id)
            if meta.get("raw_path") != manifest[source_id].get("raw_path"):
                issues.append({"severity": "high", "type": "domain_ir_raw_path_mismatch", "path": str(path.relative_to(root))})
        valid_until = meta.get("valid_until", "")
        if valid_until and valid_until < date.today().isoformat() and meta.get("freshness_status") != "expired":
            issues.append({"severity": "medium", "type": "expired_ir_not_labeled", "path": str(path.relative_to(root))})
    for path in markdown_files(root, "evals"):
        if path.name == "README.md":
            continue
        scenarios += 1
        text = read_text(path)
        if "expected_source_ids:" not in text or "expected_status:" not in text:
            issues.append({"severity": "medium", "type": "scenario_missing_contract", "path": str(path.relative_to(root))})
    for source_id in manifest:
        if source_id not in covered:
            issues.append({"severity": "medium", "type": "manifest_source_uncompiled", "source_id": source_id})
    return {"manifest_sources": len(manifest), "domain_ir_covered_sources": len(covered), "scenario_cases": scenarios}


def audit(root: Path) -> dict[str, Any]:
    raw, ir = markdown_files(root, "raw"), markdown_files(root, "ir")
    synthesis, wiki = markdown_files(root, "synthesis"), markdown_files(root, "wiki")
    missing_dirs = [rel for rel in REQUIRED_DIRS if not (root / rel).is_dir()]
    missing_meta = [rel for rel in REQUIRED_META if not (root / rel).is_file()]
    refs, links, issues = raw_refs_in_ir(root), broken_links(root), []
    for rel in missing_dirs:
        issues.append({"severity": "high", "type": "missing_dir", "path": rel})
    for rel in missing_meta:
        issues.append({"severity": "medium", "type": "missing_meta", "path": rel})
    if raw and len(refs) < len(raw):
        issues.append({"severity": "medium", "type": "raw_ir_coverage_gap", "raw_markdown": len(raw), "raw_refs_in_ir": len(refs)})
    issues.extend({"severity": "medium", "type": "broken_link", **item} for item in links)
    profile = "domain" if (root / "meta/profile.json").is_file() else "paper"
    domain_counts = audit_domain(root, issues) if profile == "domain" else {}
    return {"root": str(root), "profile": profile, "counts": {"raw_markdown": len(raw), "ir_markdown": len(ir), "synthesis_markdown": len(synthesis), "wiki_markdown": len(wiki), "raw_refs_in_ir": len(refs), "broken_links": len(links), **domain_counts}, "missing_dirs": missing_dirs, "missing_meta": missing_meta, "issues": issues, "status": "ok" if not issues else "needs_review"}


def main() -> None:
    args = parse_args()
    result = audit(Path(args.root).expanduser().resolve())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"status={result['status']}")
        for key, value in result["counts"].items(): print(f"{key}={value}")
        for issue in result["issues"]: print("issue=" + json.dumps(issue, ensure_ascii=False, sort_keys=True))
    if args.strict and result["issues"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
