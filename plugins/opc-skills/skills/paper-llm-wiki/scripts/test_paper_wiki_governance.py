#!/usr/bin/env python3
"""Synthetic regression checks for the governed domain knowledge profile."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCAFFOLD = ROOT / "scripts" / "scaffold_paper_wiki.py"
AUDIT = ROOT / "scripts" / "audit_paper_wiki.py"
QUERY = ROOT / "scripts" / "paper_wiki.py"


def run(*args: str, ok: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([sys.executable, *args], text=True, capture_output=True)
    if (result.returncode == 0) != ok:
        raise AssertionError(f"unexpected exit={result.returncode}\nstdout={result.stdout}\nstderr={result.stderr}")
    return result


def manifest_row(source_id: str, raw_path: str, raw: Path, batch: str, kind: str = "document") -> dict[str, str]:
    row = {
        "source_id": source_id,
        "raw_path": raw_path,
        "checksum_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
        "batch_id": batch,
        "source_kind": kind,
        "artifact_phase": "snapshot-local-read" if kind == "snapshot" else "imported-local",
        "permission_boundary": "fixture-redacted",
        "freshness_status": "current",
    }
    if kind == "snapshot":
        row["captured_at"] = "2026-08-04"
    return row


def write_ir(
    root: Path,
    source_id: str,
    raw_path: str,
    title: str,
    status: str = "current",
    valid_until: str = "2027-01-01",
) -> None:
    text = f"""---
title: {title}
source_id: {source_id}
raw_path: {raw_path}
batch_id: batch-{source_id[-1]}
evidence_tier: normative
applicability: synthetic governed fixture
valid_from: 2026-01-01
valid_until: {valid_until}
freshness_status: {status}
conflict_status: open
status: reviewed
---

# {title}

## Context
Synthetic redacted source.

## Claims
Knowledge base construction requires a source manifest and scenario validation.

## Evidence
Fixture-only evidence.

## Applicability
Synthetic governed fixture.

## Limitations
Not a real business corpus.

## Conflicts
Open conflict is preserved for reviewer resolution.

## Source Backreferences
- source_id: {source_id}
- raw_path: {raw_path}
"""
    (root / "ir" / f"{source_id}.md").write_text(text, encoding="utf-8")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="paper-wiki-domain-") as tmp:
        root = Path(tmp) / "kb"
        dry_run = json.loads(run(str(SCAFFOLD), "--root", str(root), "--profile", "domain").stdout)
        assert not root.exists() and dry_run["apply"] is False
        run(str(SCAFFOLD), "--root", str(root), "--profile", "domain", "--apply")

        sources = [("spec-1", "specification"), ("experience-2", "experience"), ("snapshot-3", "snapshot")]
        rows = []
        for source_id, kind in sources:
            raw_path = f"raw/batch-{source_id[-1]}/{source_id}.md"
            raw = root / raw_path
            raw.parent.mkdir(parents=True, exist_ok=True)
            raw.write_text(f"# {kind}\n\nRedacted {kind} knowledge source.\n", encoding="utf-8")
            rows.append(manifest_row(source_id, raw_path, raw, f"batch-{source_id[-1]}", "snapshot" if kind == "snapshot" else "document"))
            if kind == "experience":
                write_ir(root, source_id, raw_path, f"{kind.title()} knowledge", status="expired", valid_until="2020-01-01")
            else:
                write_ir(root, source_id, raw_path, f"{kind.title()} knowledge")
        (root / "source_manifest.jsonl").write_text("\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n", encoding="utf-8")
        (root / "evals" / "source_trace.md").write_text("# Source Trace\n\nexpected_source_ids: spec-1, experience-2\nexpected_status: current\n", encoding="utf-8")

        run(str(QUERY), "build-index", "--root", str(root), ok=False)
        run(str(QUERY), "build-index", "--root", str(root), "--apply")
        result = json.loads(run(str(QUERY), "query", "--root", str(root), "知识库建设 来源追溯 场景验证", "--json").stdout)
        assert result["answer"]["evidence_envelope"]["profile"] == "domain"
        assert set(result["answer"]["evidence_envelope"]["source_ids"]) >= {"spec-1", "experience-2"}
        assert result["answer"]["evidence_envelope"]["freshness_summary"].get("expired") == 1
        audit = json.loads(run(str(AUDIT), "--root", str(root), "--strict", "--json").stdout)
        assert audit["status"] == "ok", audit

        bad = rows.copy()
        bad.append({"source_id": "secret", "raw_path": "raw/.ssh/id_rsa", "checksum_sha256": "x"})
        (root / "source_manifest.jsonl").write_text("\n".join(json.dumps(row) for row in bad) + "\n", encoding="utf-8")
        bad_audit = json.loads(run(str(AUDIT), "--root", str(root), "--json", "--strict", ok=False).stdout)
        assert any(issue["type"] == "manifest_path_forbidden" for issue in bad_audit["issues"])
    print(json.dumps({"status": "ok", "checks": ["apply_gate", "manifest", "domain_ir", "query", "audit", "sensitive_path"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
