#!/usr/bin/env python3
"""Behavior tests for confirmed-plan autonomous research control."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from evaluate_workflow_replay import evaluate_directory  # noqa: E402
from research_run_control import (  # noqa: E402
    ControlError, QUALITY_GATES, assess_quality_gaps, checkpoint,
    evaluate_completion, initialize_run, load_manifest, read_events,
    record_event, recover_or_route, replan_questions, resume,
    select_next_action,
)
from revision_graph import (  # noqa: E402
    RevisionGraphError, empty_graph, invalidate, plan_rebuild,
    rebuild_and_revalidate, register, validate_graph,
)


def plan():
    return {
        "query": "How should the research workflow behave?",
        "mode": "deep",
        "scope": {"scope_ids": ["core", "evidence"]},
        "deliverables": ["report.md"],
        "source_policy": {"allowed_access_classes": ["public"]},
        "execution_authorization": {
            "local_read": True, "local_write": True, "public_web": True,
            "private_sources": False, "code_execution": True,
            "subagents": False, "remote_write": False, "publication": False,
            "credential_change": False, "destructive_actions": False,
        },
        "quality_gates": {gate: True for gate in QUALITY_GATES},
    }


class RunControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def initialize(self):
        return initialize_run(self.root, plan(), confirmed_by="human-reviewer")

    def test_unconfirmed_plan_cannot_execute(self):
        initialize_run(self.root, plan())
        with self.assertRaisesRegex(ControlError, "plan-stage confirmation"):
            record_event(self.root, "stage_started", "Started research")

    def test_confirmed_plan_hash_is_frozen(self):
        self.initialize()
        manifest = json.loads((self.root / "run_manifest.json").read_text())
        manifest["plan_contract"]["query"] = "silently changed"
        (self.root / "run_manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ControlError, "hash"):
            load_manifest(self.root)

    def test_event_sequence_idempotency_and_public_boundary(self):
        self.initialize()
        event = record_event(self.root, "stage_started", "Started", event_id="evt_0000000000000001")
        duplicate = record_event(self.root, "stage_started", "Started", event_id=event["event_id"])
        self.assertEqual(event, duplicate)
        with self.assertRaisesRegex(ControlError, "different content"):
            record_event(self.root, "stage_started", "Changed", event_id=event["event_id"])
        with self.assertRaisesRegex(ControlError, "private reasoning"):
            record_event(self.root, "quality_checked", "Checked",
                         details={"chain_of_thought": "must not persist"})
        self.assertEqual([row["sequence"] for row in read_events(self.root)], [1])

    def test_concurrent_process_events_remain_monotonic(self):
        self.initialize()
        command = [sys.executable, str(SCRIPTS / "research_run_control.py"),
                   "event", "--dir", str(self.root), "--type", "query_completed",
                   "--summary", "Query completed"]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: subprocess.run(command, capture_output=True, text=True), range(8)))
        self.assertTrue(all(result.returncode == 0 for result in results), [result.stderr for result in results])
        self.assertEqual([row["sequence"] for row in read_events(self.root)], list(range(1, 9)))

    def test_corrupt_event_and_checkpoint_fail_closed(self):
        self.initialize()
        record_event(self.root, "stage_started", "Started")
        saved = checkpoint(self.root, {"phase": "retrieve"})
        self.assertEqual(resume(self.root)["checkpoint"], saved)
        with (self.root / "events.jsonl").open("a") as stream:
            stream.write("{truncated")
        with self.assertRaisesRegex(ControlError, "corrupt"):
            resume(self.root)

    def test_terminal_event_closes_manifest_and_idempotent_retry_repairs_it(self):
        self.initialize()
        event = record_event(
            self.root, "run_completed_success", "Completed",
            event_id="evt_0000000000000001",
        )
        manifest = load_manifest(self.root)
        self.assertEqual(manifest["execution_status"], "success")
        self.assertEqual(manifest["finished_at"], event["occurred_at"])

        manifest["execution_status"] = "running"
        manifest["finished_at"] = None
        (self.root / "run_manifest.json").write_text(json.dumps(manifest))
        duplicate = record_event(
            self.root, "run_completed_success", "Completed",
            event_id=event["event_id"],
        )
        self.assertEqual(duplicate, event)
        repaired = load_manifest(self.root)
        self.assertEqual(repaired["execution_status"], "success")
        self.assertEqual(repaired["finished_at"], event["occurred_at"])

    def test_recovery_never_requests_runtime_input(self):
        result = recover_or_route("transport failure", ["primary", "fallback"], ["primary"])
        self.assertEqual(result["route"], "fallback")
        self.assertNotIn("confirm", json.dumps(result).lower())
        exhausted = recover_or_route("permission denied", ["primary"], ["primary"])
        self.assertEqual(exhausted["status"], "partial")

    def test_quality_gaps_drive_actions_and_completion(self):
        checks = {gate: "pass" for gate in QUALITY_GATES}
        checks["claim_support"] = {"status": "fail", "detail": "unsupported claim"}
        state = {"quality_checks": checks}
        gaps = assess_quality_gaps(state)
        self.assertEqual(gaps[0]["next_action"], "triangulate")
        self.assertEqual(select_next_action(gaps, ["triangulate"])["action"], "triangulate")
        self.assertEqual(evaluate_completion(state, authorized_paths_exhausted=False)["status"], "continue")
        self.assertEqual(evaluate_completion(state, authorized_paths_exhausted=True)["status"], "partial")
        self.assertEqual(evaluate_completion(
            {"quality_checks": {gate: "pass" for gate in QUALITY_GATES}},
            authorized_paths_exhausted=False)["status"], "success")

    def test_adaptive_questions_cannot_drift_scope(self):
        version = "plan_0123456789abcdef"
        rows = replan_questions([], [{"question_id": "Q2", "scope_refs": ["core"], "text": "Why?"}],
                                allowed_scope_ids=["core"], plan_version=version)
        self.assertEqual(rows[0]["origin"], "evidence_gap_replan")
        with self.assertRaisesRegex(ControlError, "outside"):
            replan_questions(rows, [{"question_id": "Q3", "scope_refs": ["new-scope"]}],
                             allowed_scope_ids=["core"], plan_version=version)


class RevisionGraphTests(unittest.TestCase):
    HASH_A = "a" * 64
    HASH_B = "b" * 64
    HASH_C = "c" * 64

    def graph(self):
        graph = empty_graph("plan_0123456789abcdef")
        register(graph, "claim", "claim", self.HASH_A)
        register(graph, "section", "section", self.HASH_B, depends_on=["claim"])
        register(graph, "chart", "chart", self.HASH_C, depends_on=["claim"])
        register(graph, "unrelated", "section", self.HASH_C)
        return graph

    def test_invalidation_is_dependency_local(self):
        graph = self.graph()
        affected = invalidate(graph, ["claim"], reason="claim changed")
        self.assertEqual(set(affected), {"claim", "section", "chart"})
        self.assertNotIn("unrelated", plan_rebuild(graph))
        self.assertEqual(plan_rebuild(graph, ["section"]), ["claim", "section"])

    def test_orphan_and_cycle_fail(self):
        graph = self.graph()
        graph["edges"].append({"node_id": "section", "depends_on": "missing"})
        with self.assertRaisesRegex(RevisionGraphError, "orphan"):
            validate_graph(graph)
        graph = self.graph()
        graph["edges"].append({"node_id": "claim", "depends_on": "section"})
        with self.assertRaisesRegex(RevisionGraphError, "cycle"):
            validate_graph(graph)

    def test_rebuild_marks_current_only_after_validation(self):
        graph = self.graph()
        invalidate(graph, ["claim"], reason="claim changed")
        rebuilt = rebuild_and_revalidate(graph, ["section"],
                                         lambda node: (node + " rebuilt").encode(),
                                         lambda _node, content: bool(content))
        self.assertEqual(rebuilt, ["claim", "section"])
        by_id = {row["node_id"]: row for row in graph["nodes"]}
        self.assertEqual(by_id["claim"]["status"], "current")
        self.assertEqual(by_id["section"]["status"], "current")
        self.assertEqual(by_id["chart"]["status"], "rebuild_required")


class WorkflowReplayTests(unittest.TestCase):
    def test_six_quality_scenarios_pass(self):
        result = evaluate_directory(ROOT / "tests" / "fixtures" / "workflow_replay")
        self.assertEqual(result["fixture_count"], 6)
        self.assertEqual(result["status"], "pass")
        self.assertTrue(all(row["hard_failures"] == [] for row in result["results"]))

    def test_hard_failure_cannot_be_hidden_by_quality_score(self):
        fixture = json.loads((ROOT / "tests" / "fixtures" / "workflow_replay" / "clear.json").read_text())
        fixture["violations"]["scope_drift"] = True
        from evaluate_workflow_replay import evaluate_fixture
        self.assertEqual(evaluate_fixture(fixture)["status"], "fail")


class ContractTests(unittest.TestCase):
    def test_repository_task_output_precedes_documents_default(self):
        skill_text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        assembly_text = (ROOT / "reference" / "report-assembly.md").read_text(
            encoding="utf-8")

        repository_rule = "existing repository or cumulative task"
        self.assertIn(repository_rule, skill_text)
        self.assertLess(skill_text.index(repository_rule),
                        skill_text.index("~/Documents/[Topic]_Research_[YYYYMMDD]/"))
        self.assertIn("reuse the established artifact root", assembly_text)
        self.assertIn("Only a\nstandalone general topic", assembly_text)

    def test_core_workflow_has_no_resource_quota_contract(self):
        files = [ROOT / "SKILL.md", ROOT / "README.md",
                 ROOT / "templates" / "research_brief.md",
                 ROOT / "reference" / "methodology.md",
                 ROOT / "reference" / "quality-gates.md",
                 ROOT / "scripts" / "research_engine.py"]
        forbidden = ("max_rounds", "max_queries", "max_sources", "max_repair_cycles")
        for path in files:
            text = path.read_text(encoding="utf-8")
            for token in forbidden:
                self.assertNotIn(token, text, f"{token} remains in {path}")

    def test_new_schemas_are_closed_and_parseable(self):
        for name in ("run_manifest", "research_event", "analysis_receipt", "revision_graph",
                     "source", "evidence", "claim"):
            schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text())
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
            self.assertFalse(schema.get("additionalProperties", True))


if __name__ == "__main__":
    unittest.main()
