#!/usr/bin/env python3
"""Read-only contract check for the WeChat source-recovery owner."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_FILES = (
    "SKILL.md",
    "scripts/read_wechat.py",
    "scripts/extract_wechat.py",
    "scripts/verify_articles.py",
    "scripts/test_extract_wechat.py",
    "scripts/test_verify_articles.py",
)

REQUIRED_PHRASES = (
    "Research Source Recovery Handoff",
    "read_status",
    "originality evidence",
    "first-public date",
    "body status",
    "completeness is `complete`, `partial`, or `unknown`",
    "per-image read state",
    "research_disposition",
    "candidate_only",
    "text_extracted",
    "body_available",
    "metric/protocol adoption",
)


def check(root: Path) -> dict:
    errors = [f"missing file: {rel}" for rel in REQUIRED_FILES if not (root / rel).is_file()]
    skill = root / "SKILL.md"
    body = skill.read_text(encoding="utf-8") if skill.is_file() else ""
    errors.extend(f"missing phrase: {phrase}" for phrase in REQUIRED_PHRASES if phrase not in body)
    return {
        "verdict": "fail" if errors else "pass",
        "root": str(root),
        "errors": errors,
        "boundary": "contract shape only; no live fetch, originality, semantic reading, or adoption proof",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    result = check(args.root.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["verdict"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
