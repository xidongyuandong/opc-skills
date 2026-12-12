#!/usr/bin/env python3
"""Evaluate deterministic workflow fixtures against quality-first hard gates."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from research_run_control import QUALITY_GATES, assess_quality_gaps, evaluate_completion


HARD_FAILURES = (
    "scope_drift", "unauthorized_source_used", "stale_claim_published",
    "unsupported_claim_published", "bad_locator_accepted",
)


def evaluate_fixture(fixture: dict) -> dict:
    before_gaps = assess_quality_gaps(fixture["before"])
    after_gaps = assess_quality_gaps(fixture["after"])
    violations = fixture.get("violations", {})
    failures = [name for name in HARD_FAILURES if violations.get(name)]
    if fixture.get("execution_confirmation_count", 0) != 0:
        failures.append("execution_stage_confirmation")
    if fixture.get("plan_confirmation_count") != 1:
        failures.append("plan_confirmation_count")
    completion = evaluate_completion(
        fixture["after"],
        authorized_paths_exhausted=fixture.get("authorized_paths_exhausted", False),
    )
    expected = fixture.get("expected_status", "success")
    if completion["status"] != expected:
        failures.append(f"completion_status:{completion['status']}!=expected:{expected}")
    if expected == "success" and after_gaps:
        failures.append("success_with_quality_gaps")
    return {
        "name": fixture.get("name", "unnamed"),
        "status": "pass" if not failures else "fail",
        "before_gap_count": len(before_gaps),
        "after_gap_count": len(after_gaps),
        "resolved_gate_count": len({gap["gate"] for gap in before_gaps} -
                                   {gap["gate"] for gap in after_gaps}),
        "quality_gates": list(QUALITY_GATES),
        "completion": completion,
        "hard_failures": failures,
    }


def evaluate_directory(fixtures: Path) -> dict:
    results = [evaluate_fixture(json.loads(path.read_text(encoding="utf-8")))
               for path in sorted(fixtures.glob("*.json"))]
    return {"status": "pass" if results and all(row["status"] == "pass" for row in results) else "fail",
            "fixture_count": len(results), "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", required=True)
    args = parser.parse_args()
    result = evaluate_directory(Path(args.fixtures))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
