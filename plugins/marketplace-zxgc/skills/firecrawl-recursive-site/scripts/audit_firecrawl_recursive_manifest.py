#!/usr/bin/env python3
"""Audit Firecrawl recursive-site JSONL manifests."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse


SECRET_MARKERS = ["authorization", "cookie", "token", "password", "secret", "api_key"]


def read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        return rows
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{lineno}: row must be object")
        rows.append(row)
    return rows


def scan_for_sensitive(row: dict) -> bool:
    text = json.dumps(row, ensure_ascii=False).lower()
    return any(marker in text for marker in SECRET_MARKERS)


def audit(root: Path) -> dict:
    manifests = root / "manifests"
    rows: list[dict] = []
    for name in [
        "discovered_urls.jsonl",
        "included_urls.jsonl",
        "excluded_urls.jsonl",
        "failed_urls.jsonl",
    ]:
        rows.extend(read_jsonl(manifests / name))

    status_counts = Counter(str(row.get("status", "unknown")) for row in rows)
    reason_counts = Counter(str(row.get("reason", "unknown")) for row in rows)
    role_counts = Counter(str(row.get("page_role", "unknown")) for row in rows)
    seed_counts = Counter(str(row.get("source_seed", "unknown")) for row in rows)
    host_counts = Counter(urlparse(str(row.get("url", ""))).netloc for row in rows)

    errors: list[str] = []
    warnings: list[str] = []
    seen_urls: set[str] = set()
    duplicate_urls: set[str] = set()
    missing_exclusion_reasons = 0
    sensitive_rows = 0

    for row in rows:
        url = str(row.get("normalized_url") or row.get("url") or "")
        if url in seen_urls:
            duplicate_urls.add(url)
        if url:
            seen_urls.add(url)
        if row.get("status") == "excluded" and not row.get("reason"):
            missing_exclusion_reasons += 1
        if scan_for_sensitive(row):
            sensitive_rows += 1

    if not rows:
        errors.append("no manifest rows found")
    if status_counts.get("included", 0) + status_counts.get("scraped", 0) == 0:
        warnings.append("no included or scraped rows found")
    if missing_exclusion_reasons:
        errors.append(f"excluded rows missing reasons: {missing_exclusion_reasons}")
    if sensitive_rows:
        errors.append(f"sensitive marker rows found: {sensitive_rows}")

    return {
        "schema": "firecrawl-recursive-site.audit.v1",
        "root": str(root),
        "verdict": "pass" if not errors else "fail",
        "row_count": len(rows),
        "status_counts": dict(status_counts),
        "reason_counts": dict(reason_counts),
        "role_counts": dict(role_counts),
        "seed_counts": dict(seed_counts),
        "host_counts": dict(host_counts),
        "duplicate_url_count": len(duplicate_urls),
        "warnings": warnings,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--output-json", type=Path)
    args = parser.parse_args()

    try:
        report = audit(args.root.expanduser())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0 if report["verdict"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
