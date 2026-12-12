#!/usr/bin/env python3
"""Confirmed-plan control plane for autonomous deep-research runs.

This module does not perform retrieval or write a report. It freezes the one
human-confirmed plan, records public execution events, checkpoints recoverable
state, and chooses the next authorized action from real quality-gate results.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


QUALITY_GATES = (
    "essential_question_coverage",
    "claim_support",
    "source_authority_and_independence",
    "conflict_disclosure",
    "citation_locator_accuracy",
    "analysis_reproducibility",
    "reader_quality",
)

EVENT_TYPES = {
    "stage_started", "stage_completed", "query_started", "query_completed",
    "source_accepted", "source_rejected", "gap_found", "gap_resolved",
    "quality_checked", "recovery_started", "recovery_completed",
    "claim_invalidated", "artifact_invalidated", "artifact_rebuilt",
    "report_revised", "run_completed_partial", "run_completed_success",
}


class ControlError(RuntimeError):
    """Raised when a confirmed run contract is missing or corrupt."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def sha256(value: Any) -> str:
    data = value if isinstance(value, bytes) else canonical_bytes(value)
    return hashlib.sha256(data).hexdigest()


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as stream:
            value = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise ControlError(f"cannot read valid JSON from {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ControlError(f"expected JSON object in {path}")
    return value


def _plan_contract(plan: dict[str, Any]) -> dict[str, Any]:
    required = ("query", "scope", "deliverables", "source_policy",
                "execution_authorization", "quality_gates")
    missing = [key for key in required if key not in plan]
    if missing:
        raise ControlError("plan missing required fields: " + ", ".join(missing))
    gates = plan["quality_gates"]
    if not isinstance(gates, dict) or any(key not in gates for key in QUALITY_GATES):
        raise ControlError("plan must explicitly decide every quality gate")
    return {key: plan[key] for key in required}


def initialize_run(run_dir: str | Path, plan: dict[str, Any], *,
                   confirmed_by: str | None = None) -> dict[str, Any]:
    """Create a v4 manifest. Execution remains locked without confirmed_by."""
    root = Path(run_dir).expanduser().resolve()
    contract = _plan_contract(plan)
    contract_hash = sha256(contract)
    plan_version = "plan_" + contract_hash[:16]
    confirmed = bool(confirmed_by and confirmed_by.strip())
    artifact_paths = {
        "sources": "sources.jsonl", "evidence": "evidence.jsonl",
        "claims": "claims.jsonl", "report": "report.md",
        "events": "events.jsonl", "checkpoint": "checkpoint.json",
        "analysis_receipts": "analysis_receipts.jsonl",
        "revision_graph": "revision_graph.json",
    }
    manifest = {
        "version": "4.0.0", "query": contract["query"],
        "mode": plan.get("mode", "standard"), "started_at": now(),
        "finished_at": None, "plan_version": plan_version,
        "confirmation": {
            "status": "confirmed" if confirmed else "pending",
            "confirmed_at": now() if confirmed else None,
            "confirmed_hash": contract_hash if confirmed else None,
            "confirmed_by": confirmed_by if confirmed else None,
        },
        "plan_contract": contract,
        "source_policy": contract["source_policy"],
        "execution_authorization": contract["execution_authorization"],
        "quality_gates": contract["quality_gates"],
        "execution_status": "running" if confirmed else "pending_confirmation",
        "assumptions": plan.get("assumptions", []),
        "provider_config": plan.get("provider_config", {
            "primary": "installed-web-data", "web": ["firecrawl"],
            "scholarly": [], "providers": []}),
        "report_dir": str(root), "artifact_paths": artifact_paths,
        "current_checkpoint": None, "continuation": None,
    }
    root.mkdir(parents=True, exist_ok=True)
    _atomic_json(root / "run_manifest.json", manifest)
    (root / "events.jsonl").touch(exist_ok=True)
    return manifest


def load_manifest(run_dir: str | Path, *, require_confirmed: bool = True) -> dict[str, Any]:
    manifest = _read_json(Path(run_dir).expanduser().resolve() / "run_manifest.json")
    if require_confirmed:
        confirmation = manifest.get("confirmation", {})
        contract = manifest.get("plan_contract")
        if confirmation.get("status") != "confirmed" or not isinstance(contract, dict):
            raise ControlError("research execution requires the plan-stage confirmation")
        expected = sha256(contract)
        if confirmation.get("confirmed_hash") != expected:
            raise ControlError("confirmed plan hash does not match the frozen plan contract")
        if manifest.get("plan_version") != "plan_" + expected[:16]:
            raise ControlError("plan_version does not match the frozen plan contract")
    return manifest


def read_events(run_dir: str | Path) -> list[dict[str, Any]]:
    path = Path(run_dir).expanduser().resolve() / "events.jsonl"
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ControlError(f"corrupt events.jsonl line {number}: {exc}") from exc
            expected_sequence = len(rows) + 1
            if row.get("sequence") != expected_sequence:
                raise ControlError(
                    f"non-monotonic event sequence at line {number}: "
                    f"expected {expected_sequence}, got {row.get('sequence')}")
            rows.append(row)
    return rows


def _contains_private_reasoning(value: Any) -> bool:
    forbidden = {"chain_of_thought", "private_reasoning", "hidden_reasoning"}
    if isinstance(value, dict):
        return any(str(key).lower() in forbidden or _contains_private_reasoning(item)
                   for key, item in value.items())
    if isinstance(value, list):
        return any(_contains_private_reasoning(item) for item in value)
    return False


def _sync_terminal_event_manifest(root: Path, manifest: dict[str, Any],
                                  event: dict[str, Any]) -> None:
    """Make the manifest agree with an append-only terminal event."""
    status = {
        "run_completed_success": "success",
        "run_completed_partial": "partial",
    }.get(event["event_type"])
    if status is None:
        return
    manifest["execution_status"] = status
    manifest["finished_at"] = event["occurred_at"]
    _atomic_json(root / "run_manifest.json", manifest)


def record_event(run_dir: str | Path, event_type: str, public_summary: str, *,
                 entity_refs: Iterable[str] = (), details: dict[str, Any] | None = None,
                 event_id: str | None = None) -> dict[str, Any]:
    """Append one public, typed event with monotonic sequence and idempotency."""
    if event_type not in EVENT_TYPES:
        raise ControlError(f"unsupported event type: {event_type}")
    if not public_summary.strip():
        raise ControlError("public_summary is required")
    details = details or {}
    if _contains_private_reasoning(details):
        raise ControlError("private reasoning fields are forbidden in public events")
    root = Path(run_dir).expanduser().resolve()
    manifest = load_manifest(root)
    path, lock_path = root / "events.jsonl", root / ".events.lock"
    with lock_path.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        rows = read_events(root)
        logical = {
            "run_id": "run_" + sha256(str(root))[:16],
            "plan_version": manifest["plan_version"], "event_type": event_type,
            "entity_refs": list(entity_refs), "public_summary": public_summary,
            "details": details,
        }
        event_id = event_id or "evt_" + uuid.uuid4().hex[:16]
        if not event_id.startswith("evt_") or len(event_id) != 20:
            raise ControlError("event_id must match evt_<16 characters>")
        existing = next((row for row in rows if row.get("event_id") == event_id), None)
        if existing:
            comparable = {key: existing.get(key) for key in logical}
            if comparable != logical:
                raise ControlError("event_id already exists with different content")
            _sync_terminal_event_manifest(root, manifest, existing)
            return existing
        payload_hash = sha256(logical)
        event = {**logical, "event_id": event_id, "sequence": len(rows) + 1,
                 "occurred_at": now(), "payload_hash": payload_hash}
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        _sync_terminal_event_manifest(root, manifest, event)
        return event


def checkpoint(run_dir: str | Path, state: dict[str, Any], *,
               artifact_hashes: dict[str, str] | None = None) -> dict[str, Any]:
    """Atomically bind recoverable state to the frozen plan and event sequence."""
    root = Path(run_dir).expanduser().resolve()
    manifest = load_manifest(root)
    events = read_events(root)
    payload = {
        "plan_version": manifest["plan_version"],
        "last_sequence": len(events), "state": state,
        "artifact_hashes": artifact_hashes or {}, "created_at": now(),
    }
    path = root / "checkpoint.json"
    _atomic_json(path, payload)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest["current_checkpoint"] = {
        "path": path.name, "sha256": digest,
        "sequence": len(events), "created_at": payload["created_at"],
    }
    _atomic_json(root / "run_manifest.json", manifest)
    return payload


def resume(run_dir: str | Path) -> dict[str, Any]:
    """Validate the frozen plan, event ledger and checkpoint before resuming."""
    root = Path(run_dir).expanduser().resolve()
    manifest = load_manifest(root)
    events = read_events(root)
    reference = manifest.get("current_checkpoint")
    if not reference:
        return {"manifest": manifest, "events": events, "checkpoint": None}
    path = root / reference["path"]
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != reference["sha256"]:
        raise ControlError("checkpoint file is missing or does not match its manifest hash")
    saved = _read_json(path)
    if saved.get("plan_version") != manifest["plan_version"]:
        raise ControlError("checkpoint belongs to a different plan_version")
    if saved.get("last_sequence", 0) > len(events):
        raise ControlError("checkpoint refers to events that are not present")
    return {"manifest": manifest, "events": events, "checkpoint": saved}


def recover_or_route(error_kind: str, authorized_routes: list[str],
                     attempted_routes: list[str]) -> dict[str, Any]:
    """Choose another approved route; never request execution-stage input."""
    remaining = [route for route in authorized_routes if route not in attempted_routes]
    if remaining:
        return {"status": "continue", "action": "switch_route",
                "route": remaining[0], "reason": error_kind}
    return {"status": "partial", "action": "package_gaps", "route": None,
            "reason": f"all authorized routes exhausted after {error_kind}"}


def assess_quality_gaps(state: dict[str, Any]) -> list[dict[str, str]]:
    """Turn validator and reviewer results into named, actionable quality gaps."""
    checks = state.get("quality_checks", {})
    actions = {
        "essential_question_coverage": "search",
        "claim_support": "triangulate",
        "source_authority_and_independence": "search",
        "conflict_disclosure": "rewrite",
        "citation_locator_accuracy": "reverify",
        "analysis_reproducibility": "reanalyze",
        "reader_quality": "rewrite",
    }
    gaps = []
    for gate in QUALITY_GATES:
        result = checks.get(gate)
        status = result.get("status") if isinstance(result, dict) else result
        if status != "pass":
            detail = result.get("detail", "missing quality evidence") if isinstance(result, dict) else "missing quality evidence"
            gaps.append({"gate": gate, "status": status or "not_evaluated",
                         "detail": str(detail), "next_action": actions[gate]})
    return gaps


def select_next_action(gaps: list[dict[str, str]], authorized_actions: Iterable[str]) -> dict[str, Any]:
    allowed = set(authorized_actions)
    for gap in gaps:
        if gap["next_action"] in allowed:
            return {"status": "continue", "action": gap["next_action"], "gap": gap}
    return {"status": "partial", "action": "package_gaps", "gaps": gaps}


def replan_questions(existing: list[dict[str, Any]], proposed: list[dict[str, Any]],
                     *, allowed_scope_ids: Iterable[str], plan_version: str) -> list[dict[str, Any]]:
    """Extend the question tree within the frozen plan; reject scope drift."""
    allowed = set(allowed_scope_ids)
    result = [dict(row) for row in existing]
    known = {row.get("question_id") for row in result}
    for row in proposed:
        refs = set(row.get("scope_refs", []))
        if not refs or not refs.issubset(allowed):
            raise ControlError("adaptive question is outside the confirmed scope")
        if not row.get("question_id") or row["question_id"] in known:
            raise ControlError("adaptive question_id is missing or duplicated")
        result.append({**row, "plan_version": plan_version,
                       "origin": "evidence_gap_replan"})
        known.add(row["question_id"])
    return result


def evaluate_completion(state: dict[str, Any], *, authorized_paths_exhausted: bool) -> dict[str, Any]:
    gaps = assess_quality_gaps(state)
    if not gaps:
        return {"status": "success", "gaps": []}
    if authorized_paths_exhausted:
        return {"status": "partial", "gaps": gaps,
                "reason": "authorized paths exhausted with quality gaps"}
    return {"status": "continue", "gaps": gaps}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--dir", required=True)
    init.add_argument("--plan", required=True, help="JSON plan file")
    init.add_argument("--confirmed-by")
    event = sub.add_parser("event")
    event.add_argument("--dir", required=True)
    event.add_argument("--type", required=True)
    event.add_argument("--summary", required=True)
    event.add_argument("--details", default="{}")
    saved = sub.add_parser("checkpoint")
    saved.add_argument("--dir", required=True)
    saved.add_argument("--state", required=True, help="JSON object")
    resumed = sub.add_parser("resume")
    resumed.add_argument("--dir", required=True)
    assess = sub.add_parser("assess")
    assess.add_argument("--state", required=True, help="JSON file")
    assess.add_argument("--paths-exhausted", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "init":
            result = initialize_run(args.dir, _read_json(Path(args.plan)), confirmed_by=args.confirmed_by)
        elif args.command == "event":
            result = record_event(args.dir, args.type, args.summary, details=json.loads(args.details))
        elif args.command == "checkpoint":
            result = checkpoint(args.dir, json.loads(args.state))
        elif args.command == "resume":
            result = resume(args.dir)
        else:
            result = evaluate_completion(_read_json(Path(args.state)),
                                         authorized_paths_exhausted=args.paths_exhausted)
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    except (ControlError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False), file=os.sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
