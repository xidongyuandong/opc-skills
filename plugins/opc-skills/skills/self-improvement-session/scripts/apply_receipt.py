"""Record what an approved behavior change really did. No approval is ever inferred or granted.

snapshot: before editing, hash and back up each target and keep the user's own approval words.
finalize: after editing, run checks, read files back and store the diff.
verify:   confirm that a receipt still matches the current files.

A receipt is an unsigned local file. It proves a file change and local check results, not
authorization, correctness, or that the problem will not recur.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from evaluate_summary_quality import find_sensitive

SCHEMA = "sis-apply-receipt/v1"
DEFAULT_ROOT = Path.home() / ".codex"
DECISION_KEYS = ("kb_sediment", "skill_agent_optimize", "agents_md_constraint", "new_workflow_skill")
DECISION_ID = re.compile(r"\d{8}-[A-Za-z0-9_.-]+?-(?:" + "|".join(DECISION_KEYS) + ")")
# The whole reply must be one of a few plain confirmations. Everything else, including replies that merely
# contain an approving word, goes back to the user. Do not turn this into a list of banned words.
CONFIRMATION = re.compile(
    r"我?(?:确认|同意|批准)(?:(?:[，, ]*按(?:此|这个|该|上述|以上)?(?:草稿|方案|计划))?(?:执行|实施|修改|应用|写入))?"
    r"|(?:可以|好的?)(?:[，, ]*(?:直接)?执行)?"
    r"|(?:yes|ok(?:ay)?|confirmed|approved|i (?:confirm|approve))"
    r"(?:[,. ]+(?:please )?(?:proceed|go ahead|apply(?: (?:it|this|the (?:draft|changes?)))?))?"
    r"|proceed|go ahead", re.I)
LOCK_SECONDS = 10


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def check_approval(quote: str, candidates=()) -> None:
    if not quote.strip() or find_sensitive(quote):
        raise ValueError("approval quote is empty or sensitive")
    # A confirmation may end with the exact decision ids it covers.
    named = DECISION_ID.findall(quote)
    plain = DECISION_ID.sub("", quote) if named else quote
    if not CONFIRMATION.fullmatch(plain.strip(" \t\r\n,，、。.!！" + (":：" if named else ""))):
        raise ValueError("approval quote is not a plain confirmation; ask the user again")
    if named and not set(candidates) <= set(named):
        raise ValueError("the user confirmed different decisions")


class Lock:
    """Portable inter-process lock using exclusive file creation."""

    def __init__(self, path: Path, seconds=None):
        self.path = path.with_name(path.name + ".lock")
        self.seconds = LOCK_SECONDS if seconds is None else seconds

    def __enter__(self):
        deadline = time.monotonic() + self.seconds
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
                return self
            except (FileExistsError, PermissionError):
                if time.monotonic() >= deadline:
                    raise ValueError(f"busy; if no other writer is running, remove {self.path}") from None
                time.sleep(0.05)

    def __exit__(self, *_):
        self.path.unlink()


def write_private(path: Path, data: bytes) -> None:
    """Exclusive creation: an existing receipt or backup is never overwritten."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as output:
        output.write(data)


def target_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("targets must be absolute paths")
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink > 1)):
        raise ValueError("targets must be regular files, not links or directories")
    return path


def snapshot(files, candidates, quote, source, root=DEFAULT_ROOT) -> Path:
    check_approval(quote, candidates)
    if not source.strip():
        raise ValueError("approval source is required")
    if not candidates or len(set(candidates)) != len(candidates) or not all(map(DECISION_ID.fullmatch, candidates)):
        raise ValueError("unique decision ids required")
    paths = [target_path(name) for name in files]
    if not paths or len({p.resolve() for p in paths}) != len(paths):
        raise ValueError("unique targets required")
    base = Path(root).expanduser().resolve() / "sis-apply-receipts"
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex
    targets = []
    for index, path in enumerate(paths):
        row = {"path": str(path), "before": digest(path), "backup": None}
        if row["before"]:
            backup = base / "backups" / name / f"{index:02d}-{path.name}"
            write_private(backup, path.read_bytes())
            if digest(backup) != row["before"]:
                raise ValueError("target changed during snapshot")
            row["backup"] = str(backup)
        targets.append(row)
    receipt = base / f"{name}.json"
    data = {"schema": SCHEMA, "status": "pending", "candidates": list(candidates), "created_at": now(),
            "approval": {"quote": quote, "source": source}, "targets": targets}
    write_private(receipt, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    return receipt


def make_diff(before: Path | None, after: Path) -> str:
    def lines(path):
        return path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True) if path else []
    return "".join(difflib.unified_diff(lines(before), lines(after), "before", "after"))


def command_args(command: str, windows: bool):
    """Windows parses quotes itself, so it must receive the original string. No shell on either platform."""
    if not command.strip():
        raise ValueError("empty verification command")
    return command if windows else shlex.split(command)


def run_check(command: str, timeout: int) -> dict:
    args = command_args(command, os.name == "nt")
    try:
        code = subprocess.run(args, capture_output=True, timeout=timeout).returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": command, "exit_code": None, "error": type(exc).__name__}
    return {"command": command, "exit_code": code}


def finalize(receipt, commands, timeout=600) -> dict:
    receipt = Path(receipt).expanduser().resolve()
    with Lock(receipt, 0):  # one finalization only; a second one must not replace a failure
        return _finalize(receipt, commands, timeout)


def _finalize(receipt: Path, commands, timeout: int) -> dict:
    data = json.loads(receipt.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA or data.get("status") != "pending":
        raise ValueError("expected an unused receipt")
    if not commands:
        raise ValueError("at least one verification command is required")
    checks = [run_check(command, timeout) for command in commands]
    problems = [f"check failed: {c['command']}" for c in checks if c["exit_code"] != 0]
    targets = []
    # Read back after the checks, because a check may itself modify a target.
    for row in data["targets"]:
        path = target_path(row["path"])
        after = digest(path)
        if after is None:
            problems.append(f"missing after change: {path}")
        elif after == row["before"]:
            problems.append(f"unchanged: {path}")
        backup = Path(row["backup"]) if row["backup"] else None
        if backup and digest(backup) != row["before"]:
            problems.append(f"backup missing or changed: {path}")
            backup = None
        targets.append({**row, "after": after, "diff": make_diff(backup, path) if after else ""})
    result = {**data, "targets": targets, "checks": checks, "problems": problems,
              "finalized_at": now(), "status": "not-applied" if problems else "applied"}
    staged = receipt.with_name(receipt.name + f".{uuid4().hex}.tmp")
    write_private(staged, json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8"))
    os.replace(staged, receipt)
    return result


def verify(receipt, decision_id, targets=None) -> str | None:
    """Return the reason a receipt cannot support this decision, or None. Never runs its commands."""
    try:
        path = Path(receipt).expanduser()
        if not path.is_absolute():
            return "receipt path must be absolute"
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["schema"] != SCHEMA or data["status"] != "applied" or data["problems"] or not data["finalized_at"]:
            return "receipt is not a successful application"
        check_approval(data["approval"]["quote"], data["candidates"])
        if decision_id not in data["candidates"]:
            return "receipt does not cover this decision"
        if not data["checks"] or any(type(c["exit_code"]) is not int or c["exit_code"] for c in data["checks"]):
            return "no successful verification command"
        rows = {row["path"]: row for row in data["targets"]}
        wanted = list(rows) if targets is None else list(targets)
        if not wanted or not set(wanted) <= set(rows):
            return "targets differ from the receipt"
        for name in wanted:
            row = rows[name]
            if not row["after"] or row["after"] == row["before"]:
                return "receipt shows no change"
            if row["before"] and digest(Path(row["backup"])) != row["before"]:
                return "backup missing or changed"
            if digest(target_path(name)) != row["after"]:
                return "target changed since the receipt"
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "receipt unreadable or malformed"
    return None


def changes(receipt) -> dict[str, list]:
    """Identify a change by content, so another path to the same receipt is still the same change."""
    data = json.loads(Path(receipt).read_text(encoding="utf-8"))
    return {row["path"]: [row["before"], row["after"]] for row in data["targets"]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    snap = sub.add_parser("snapshot", help="hash and back up targets before an approved edit")
    snap.add_argument("files", nargs="+")
    snap.add_argument("--candidate", action="append", required=True, help="decision id, repeatable")
    snap.add_argument("--approval-quote", required=True, help="the user's exact confirming words")
    snap.add_argument("--approval-source", required=True, help="where those words appear")
    snap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    fin = sub.add_parser("finalize", help="run checks and record the resulting change")
    fin.add_argument("receipt")
    fin.add_argument("--test", action="append", default=[], help="command run without a shell; must exit 0")
    fin.add_argument("--timeout", type=int, default=600, help="seconds per command")
    check = sub.add_parser("verify", help="check a receipt against current files")
    check.add_argument("receipt")
    check.add_argument("--candidate", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            print(snapshot(args.files, args.candidate, args.approval_quote, args.approval_source, args.root))
            return 0
        if args.command == "finalize":
            result = finalize(args.receipt, args.test, args.timeout)
            print(json.dumps({"status": result["status"], "problems": result["problems"]}, ensure_ascii=False))
            return 0 if result["status"] == "applied" else 1
        problem = verify(Path(args.receipt).expanduser().absolute(), args.candidate)
        print(json.dumps({"valid": problem is None, "problem": problem}))
        return 0 if problem is None else 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"receipt rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
