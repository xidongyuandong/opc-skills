#!/usr/bin/env python3
"""Export deterministic paper comparison rows from deep-research artifacts."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from typing import Any


COMPARISON_FIELDS = (
    "problem",
    "innovation",
    "method",
    "datasets_benchmarks",
    "metrics",
    "publication_date",
    "code_data_artifacts",
    "limitations",
)


def read_jsonl(path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not os.path.exists(path):
        return rows
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def first_list_value(data: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = data.get(key)
        if isinstance(value, list) and value:
            return "; ".join(str(item) for item in value)
        if value:
            return str(value)
    return ""


def evidence_status(row: dict[str, Any]) -> str:
    metadata = row.get("paper_metadata") or {}
    source_role = row.get("source_role") or metadata.get("source_role") or "unknown"
    missing = [field for field in COMPARISON_FIELDS if not row.get(field)]
    if metadata.get("conflict_records"):
        return "conflicting"
    if source_role == "discovery_only":
        return "discovery_only"
    if len(missing) == len(COMPARISON_FIELDS):
        return "metadata_only"
    if missing:
        return "partial"
    return "verified"


def paper_date(metadata: dict[str, Any], source: dict[str, Any]) -> str:
    return (
        metadata.get("publication_date")
        or metadata.get("submitted_date")
        or metadata.get("updated_date")
        or source.get("year")
        or ""
    )


def parse_sort_date(value: str) -> datetime:
    if not value:
        return datetime.min
    for candidate in (value, f"{value}-01-01" if len(value) == 4 and value.isdigit() else value):
        try:
            return datetime.fromisoformat(candidate.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            continue
    return datetime.min


def build_row(source: dict[str, Any]) -> dict[str, Any]:
    metadata = source.get("paper_metadata") or {}
    paper_key = metadata.get("canonical_paper_key") or source.get("canonical_locator")
    row = {
        "paper_key": paper_key,
        "title": source.get("title") or metadata.get("title") or "",
        "problem": first_list_value(metadata, "problem", "problems"),
        "innovation": first_list_value(metadata, "innovation_claims", "innovation"),
        "method": first_list_value(metadata, "methods", "method"),
        "datasets_benchmarks": first_list_value(metadata, "datasets", "benchmarks"),
        "metrics": first_list_value(metadata, "evaluation_metrics", "metrics"),
        "publication_date": paper_date(metadata, source),
        "date_basis": metadata.get("date_basis") or "",
        "recency_bucket": metadata.get("recency_bucket") or "",
        "recency_priority": metadata.get("recency_priority", ""),
        "code_data_artifacts": first_list_value(metadata, "code_repositories", "model_or_artifact_links"),
        "limitations": first_list_value(metadata, "limitations"),
    }
    row["evidence_status"] = evidence_status(row | {"paper_metadata": metadata, "source_role": source.get("source_role")})
    return row


def render_markdown(rows: list[dict[str, Any]]) -> str:
    headers = (
        "paper_key",
        "title",
        "problem",
        "innovation",
        "method",
        "datasets_benchmarks",
        "metrics",
        "publication_date",
        "date_basis",
        "recency_bucket",
        "recency_priority",
        "code_data_artifacts",
        "limitations",
        "evidence_status",
    )
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        values = [str(row.get(header, "")).replace("\n", " ").replace("|", "\\|") for header in headers]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export paper comparison rows.")
    parser.add_argument("--dir", required=True, help="Run directory containing sources.jsonl")
    parser.add_argument("--format", choices=["json", "markdown"], default="markdown")
    args = parser.parse_args()

    sources = read_jsonl(os.path.join(args.dir, "sources.jsonl"))
    rows = [
        build_row(source)
        for source in sources
        if source.get("paper_metadata") or source.get("source_type") == "academic"
    ]
    rows.sort(
        key=lambda row: (
            parse_sort_date(str(row.get("publication_date", ""))),
            -int(row.get("recency_priority")) if str(row.get("recency_priority", "")).isdigit() else -9,
        ),
        reverse=True,
    )

    if args.format == "json":
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        print(render_markdown(rows))


if __name__ == "__main__":
    main()
