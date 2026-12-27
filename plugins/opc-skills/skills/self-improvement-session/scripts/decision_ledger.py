"""Append-only record of retrospective decisions, so the next review can ask whether they worked.

append: store one decision. An applied decision needs a receipt that still verifies.
search: find earlier decisions for one project. A match is a lead, never proof of recurrence.
audit:  list current decisions and whether applied ones still match their files.

Corrections are new rows. Existing rows are never edited or removed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from apply_receipt import DECISION_ID, DEFAULT_ROOT, Lock, changes, verify
from evaluate_summary_quality import find_sensitive

STATES = ("applied", "rejected", "needs-user-confirmation", "blocked-with-reason", "no-action")
PENDING = ("needs-user-confirmation", "blocked-with-reason")


def ledger_path(root) -> Path:
    return Path(root).expanduser() / "sis-decisions.jsonl"


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if line.strip():
            try:
                row = json.loads(line)
                row["decision_id"], row["terminal_state"], row["project"]
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"ledger line {number} is damaged") from exc
            rows.append(row)
    return rows


def current(rows) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for row in rows:
        if row.get("supersedes"):
            latest.pop(row["supersedes"], None)
        latest[row["decision_id"]] = row
    return latest


def validate(row: dict) -> None:
    if not DECISION_ID.fullmatch(row["decision_id"]):
        raise ValueError("invalid decision id")
    if row["terminal_state"] not in STATES:
        raise ValueError("invalid terminal state")
    if not all(row[key].strip() for key in ("project", "version", "source", "change")):
        raise ValueError("project, version, source and change are required")
    if find_sensitive(json.dumps(row, ensure_ascii=False)):
        raise ValueError("sensitive content")
    if row["expires"]:
        date.fromisoformat(row["expires"])
    if row["terminal_state"] in PENDING and not row["next_action"].strip():
        raise ValueError("unfinished decisions need a next action")
    if row["terminal_state"] == "applied":
        if not row["targets"] or len(set(row["targets"])) != len(row["targets"]):
            raise ValueError("applied decisions need unique targets")
        problem = verify(row["receipt"], row["decision_id"], row["targets"])
        if problem:
            raise ValueError(problem)


def same_file(first: str, second: str) -> bool:
    """One file can have several spellings, through a linked directory or a case-insensitive disk."""
    try:
        return first == second or os.path.samefile(first, second)
    except OSError:
        return False


def check_history(row: dict, rows: list[dict]) -> None:
    known, old = current(rows), row["supersedes"]
    if old and (old not in known or known[old]["project"] != row["project"]):
        raise ValueError("superseded decision not found in this project")
    if old != row["decision_id"] and any(r["decision_id"] == row["decision_id"] for r in rows):
        raise ValueError("decision already recorded; correct it with --supersedes")
    if row["terminal_state"] == "applied" and any(
            r["decision_id"] != row["decision_id"] and old_change == change and same_file(old_name, name)
            for r in rows for old_name, old_change in r.get("changes", {}).items()
            for name, change in row["changes"].items()):
        raise ValueError("one file change cannot support two decisions")


def ends_cleanly(path: Path) -> bool:
    data = path.read_bytes()
    return not data or data.endswith(b"\n")


def append(row: dict, root=DEFAULT_ROOT) -> dict:
    validate(row)
    if row["terminal_state"] == "applied":
        done = changes(row["receipt"])
        row = {**row, "changes": {name: done[name] for name in row["targets"]}}
    path = ledger_path(root)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with Lock(path):
        check_history(row, read(path))
        # Improvement is never claimed at write time; later evidence belongs to a later review.
        saved = {**row, "effect": "unknown", "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        with open(path, "a", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as output:
            # Repair a missing final newline first, so a partial write cannot swallow this row.
            output.write(("" if ends_cleanly(path) else "\n") + json.dumps(saved, ensure_ascii=False) + "\n")
    return saved


def terms(text: str) -> set[str]:
    found = set()
    for token in re.findall(r"[a-z0-9_.-]{2,}|[\u3400-\u9fff]{2,}", text.casefold()):
        token = token.strip("._-")
        if len(token) < 2:
            continue
        found.update([token] if token[0].isascii() else (token[i:i + 2] for i in range(len(token) - 1)))
    return found


def note(row: dict, version: str) -> str:
    state = row["terminal_state"]
    if state != "applied":
        return {"rejected": "rejected before; do not repeat without new evidence",
                "no-action": "no change was justified; check whether that still holds",
                "blocked-with-reason": "still blocked; continue from next_action",
                "needs-user-confirmation": "never applied; still waiting for the user"}[state]
    if row.get("expires") and date.fromisoformat(row["expires"]) < date.today():
        return "expired; verify again"
    if row["version"] != version:
        return "recorded for another version; verify again"
    problem = verify(row["receipt"], row["decision_id"], row["targets"])
    return f"cannot rely on it: {problem}" if problem else "applied; read the current target before use"


def search(query: str, project: str, version: str, root=DEFAULT_ROOT) -> dict:
    if not all(value.strip() for value in (query, project, version)):
        raise ValueError("query, project and version are required")
    path = ledger_path(root)
    wanted, matches = terms(query), []
    rows = [r for r in current(read(path)).values() if r["project"] == project]
    for row in rows:
        shared = wanted & terms(" ".join([row["change"], row["decision_id"], *row.get("keywords", [])]))
        if shared or query == row["decision_id"]:
            matches.append({**{k: row.get(k) for k in ("decision_id", "change", "terminal_state", "targets", "version",
                                                      "source", "next_action", "recorded_at")},
                            "matched": sorted(shared), "note": note(row, version)})
    matches.sort(key=lambda item: -len(item["matched"]))
    return {"ledger_exists": path.exists(), "searched": len(rows), "matches": matches, "recurrence": "unknown"}


def audit(root=DEFAULT_ROOT) -> dict:
    items = []
    for row in current(read(ledger_path(root))).values():
        item = {key: row.get(key) for key in ("decision_id", "project", "terminal_state", "change", "next_action")}
        if row["terminal_state"] == "applied":
            problem = verify(row["receipt"], row["decision_id"], row["targets"])
            item.update(verified=problem is None, problem=problem)
        items.append(item)
    return {"decisions": items}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="local data root (default ~/.codex)")
    scope = argparse.ArgumentParser(add_help=False)
    scope.add_argument("--project", required=True)
    scope.add_argument("--version", required=True, help="version of the project the decision applies to")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("append", parents=[common, scope])
    add.add_argument("--decision-id", required=True, help="YYYYMMDD-<topic>-<decision key>")
    add.add_argument("--change", required=True, help="what the next task should do differently")
    add.add_argument("--terminal-state", required=True, choices=STATES)
    add.add_argument("--source", required=True, help="archive path or message locator")
    add.add_argument("--target", action="append", default=[], dest="targets", help="absolute path, repeatable")
    add.add_argument("--keyword", action="append", default=[], dest="keywords")
    for name in ("receipt", "next-action", "supersedes", "expires"):
        add.add_argument(f"--{name}", default="")
    find = sub.add_parser("search", parents=[common, scope])
    find.add_argument("query")
    sub.add_parser("audit", parents=[common])
    args = vars(parser.parse_args(argv))
    command, root = args.pop("command"), args.pop("root")
    try:
        result = {"append": lambda: append(args, root), "search": lambda: search(root=root, **args),
                  "audit": lambda: audit(root)}[command]()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ledger rejected: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
