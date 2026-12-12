#!/usr/bin/env python3
"""Validate research questions and queries against a declared scope hierarchy."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SCHEMA = "research-scope-hierarchy-v1"
LEVELS = {"positioning", "capability", "application_scenario", "pilot"}


def ids(rows: Any, label: str, errors: list[str], *, allow_empty: bool = False) -> set[str]:
    if not isinstance(rows, list) or (not rows and not allow_empty):
        errors.append(f"{label} must be a {'non-empty ' if not allow_empty else ''}list")
        return set()
    result: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip():
            errors.append(f"{label}[{index}] requires id")
            continue
        if row["id"] in result:
            errors.append(f"duplicate {label} id: {row['id']}")
        result.add(row["id"])
        refs = row.get("source_refs")
        if not isinstance(refs, list) or not refs:
            errors.append(f"{label}[{index}] requires source_refs")
    return result


def validate(contract: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    if contract.get("schema_version") != SCHEMA:
        errors.append("schema_version mismatch")
    positioning = contract.get("positioning")
    position_ids = ids([positioning] if isinstance(positioning, dict) else positioning, "positioning", errors)
    capability_ids = ids(contract.get("capabilities"), "capabilities", errors)
    scenario_ids = ids(contract.get("application_scenarios"), "application_scenarios", errors)
    pilot_rows = contract.get("pilots", [])
    pilot_ids = ids(pilot_rows, "pilots", errors, allow_empty=True)
    known_by_level = {
        "positioning": position_ids,
        "capability": capability_ids,
        "application_scenario": scenario_ids,
        "pilot": pilot_ids,
    }
    for index, pilot in enumerate(pilot_rows if isinstance(pilot_rows, list) else []):
        if isinstance(pilot, dict) and pilot.get("scenario_id") not in scenario_ids:
            errors.append(f"pilots[{index}].scenario_id does not resolve")

    questions = contract.get("question_tree")
    if not isinstance(questions, list) or not questions:
        errors.append("question_tree must be a non-empty list")
        questions = []
    question_ids: set[str] = set()
    covered = {level: set() for level in LEVELS}
    for index, row in enumerate(questions):
        if not isinstance(row, dict):
            errors.append(f"question_tree[{index}] must be an object")
            continue
        question_id = row.get("question_id")
        level = row.get("scope_level")
        refs = row.get("scope_refs")
        if not isinstance(question_id, str) or not question_id or question_id in question_ids:
            errors.append(f"question_tree[{index}] needs a unique question_id")
            continue
        question_ids.add(question_id)
        if level not in LEVELS:
            errors.append(f"question_tree[{index}] invalid scope_level")
            continue
        if not isinstance(refs, list) or not refs or not set(refs).issubset(known_by_level[level]):
            errors.append(f"question_tree[{index}] scope_refs do not resolve at {level}")
            continue
        covered[level].update(refs)

    for level in ("positioning", "capability", "application_scenario"):
        missing = known_by_level[level] - covered[level]
        if missing:
            errors.append(f"uncovered {level} ids: {sorted(missing)}")

    queries = contract.get("queries")
    if not isinstance(queries, list) or not queries:
        errors.append("queries must be a non-empty list")
        queries = []
    queried_questions: set[str] = set()
    for index, row in enumerate(queries):
        if not isinstance(row, dict) or not isinstance(row.get("query"), str) or not row["query"].strip():
            errors.append(f"queries[{index}] requires query")
            continue
        refs = row.get("question_ids")
        if not isinstance(refs, list) or not refs or not set(refs).issubset(question_ids):
            errors.append(f"queries[{index}].question_ids do not resolve")
            continue
        queried_questions.update(refs)
    missing_queries = question_ids - queried_questions
    if missing_queries:
        errors.append(f"questions without retrieval query: {sorted(missing_queries)}")

    non_pilot_scenarios = scenario_ids - {
        row.get("scenario_id") for row in pilot_rows if isinstance(row, dict)
    }
    scenario_questions = {
        row.get("question_id") for row in questions
        if isinstance(row, dict)
        and row.get("scope_level") == "application_scenario"
        and set(row.get("scope_refs", [])) & non_pilot_scenarios
    }
    non_pilot_query_survives = not pilot_ids or bool(scenario_questions & queried_questions)
    if not non_pilot_query_survives:
        errors.append("pilot-ablation failed: no queried non-pilot scenario survives")

    return {
        "schema": SCHEMA,
        "verdict": "pass" if not errors else "fail",
        "errors": errors,
        "coverage": {key: sorted(value) for key, value in covered.items()},
        "pilot_ablation": {"non_pilot_scenario_query_survives": non_pilot_query_survives},
    }


def self_test() -> dict[str, Any]:
    base = {
        "schema_version": SCHEMA,
        "positioning": {"id": "software-engineering", "source_refs": ["req:76"]},
        "capabilities": [{"id": "knowledge-service", "source_refs": ["req:76"]}],
        "application_scenarios": [
            {"id": "design", "source_refs": ["req:76"]},
            {"id": "repair", "source_refs": ["req:12"]},
        ],
        "pilots": [{"id": "repair-pilot", "scenario_id": "repair", "source_refs": ["req:58"]}],
        "question_tree": [
            {"question_id": "Q1", "scope_level": "positioning", "scope_refs": ["software-engineering"]},
            {"question_id": "Q2", "scope_level": "capability", "scope_refs": ["knowledge-service"]},
            {"question_id": "Q3", "scope_level": "application_scenario", "scope_refs": ["design"]},
            {"question_id": "Q4", "scope_level": "application_scenario", "scope_refs": ["repair"]},
            {"question_id": "Q5", "scope_level": "pilot", "scope_refs": ["repair-pilot"]},
        ],
        "queries": [
            {"query": "software engineering knowledge engineering", "question_ids": ["Q1", "Q2"]},
            {"query": "design knowledge workflow", "question_ids": ["Q3"]},
            {"query": "defect repair knowledge", "question_ids": ["Q4", "Q5"]},
        ],
    }
    pilot_only = json.loads(json.dumps(base))
    pilot_only["application_scenarios"] = [base["application_scenarios"][1]]
    pilot_only["question_tree"] = [row for row in base["question_tree"] if row["question_id"] not in {"Q3"}]
    pilot_only["queries"] = [row for row in base["queries"] if "Q3" not in row["question_ids"]]
    checks = {
        "balanced_plan_passes": validate(base)["verdict"] == "pass",
        "pilot_only_plan_fails": validate(pilot_only)["verdict"] == "fail",
    }
    return {"verdict": "pass" if all(checks.values()) else "fail", "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        result = self_test()
    else:
        if not args.contract:
            parser.error("--contract is required unless --self-test is used")
        result = validate(json.loads(args.contract.read_text(encoding="utf-8")))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["verdict"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
