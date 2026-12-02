#!/usr/bin/env python3
"""Offline independent selection/feedback coverage; not semantic verification."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import tempfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(scope, ledger, base):
    errors, gaps = [], []
    bodies = {}
    for key, source in scope["sources"].items():
        path = (base / source["path"]).resolve()
        body = path.read_text(encoding="utf-8")
        if sha(path) != source["sha256"]:
            errors.append(f"source_hash:{key}")
        start, end = source["start_anchor"], source["end_anchor"]
        if not start or not end or body.count(start) != 1 or body.count(end) != 1:
            errors.append(f"source_boundary:{key}")
            continue
        lo, hi = body.index(start), body.index(end)
        if lo >= hi:
            errors.append(f"source_order:{key}")
            continue
        bodies[key] = body[lo:hi]
    article = (base / ledger["article"]["path"]).resolve()
    text = article.read_text(encoding="utf-8")
    if sha(article) != ledger["article"]["sha256"]:
        errors.append("article_hash")
    for kind in ("repositories", "requirements"):
        required = scope[kind]
        if not required or len({r["id"] for r in required}) != len(required):
            errors.append(f"invalid_scope:{kind}")
        rows = ledger[kind]
        actual = {r["id"]: r for r in rows}
        if len(actual) != len(rows):
            errors.append(f"duplicate_rows:{kind}")
        for expected in required:
            key = expected["id"]
            anchor = expected["source_anchor"]
            if not anchor or anchor not in bodies.get(expected["source_id"], ""):
                errors.append(f"source_locator:{kind}:{key}")
            row = actual.get(key)
            if row is None:
                errors.append(f"missing:{kind}:{key}")
                continue
        for key, row in actual.items():
            if not row.get("article_anchor") or row["article_anchor"] not in text:
                errors.append(f"article_locator:{kind}:{key}")
            if row["status"] == "addressed":
                if not row.get("evidence_ref"):
                    errors.append(f"missing_evidence_ref:{kind}:{key}")
            elif row["status"] in ("blocked", "excluded", "unknown"):
                if not row.get("reason"):
                    errors.append(f"missing_reason:{kind}:{key}")
                gaps.append(f"{kind}:{key}:{row['status']}")
            else:
                errors.append(f"invalid_status:{kind}:{key}")
    if len({r["id"] for r in ledger["repositories"] if r["status"] == "addressed"}) < scope["minimum_repositories"]:
        errors.append("minimum_repositories")
    return {"status": "fail" if errors else "partial" if gaps else "pass",
            "errors": errors, "gaps": gaps,
            "boundary": "Structural provenance and coverage only; independent scope review and semantic review remain required."}


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "source.md").write_text("TASK A\nSeed A\nSeed B\nFeedback F\nEND A\nTASK B\nOther\nEND B", encoding="utf-8")
        (base / "article.md").write_text("Compare A\nCompare B\nAnswer F\n", encoding="utf-8")
        scope = {"sources": {"s": {"path": "source.md", "sha256": sha(base / "source.md"), "start_anchor": "TASK A", "end_anchor": "END A"}}, "minimum_repositories": 2,
                 "repositories": [{"id": x, "source_id": "s", "source_anchor": "Seed " + x} for x in ("A", "B")],
                 "requirements": [{"id": "F", "source_id": "s", "source_anchor": "Feedback F"}]}
        ledger = {"article": {"path": "article.md", "sha256": sha(base / "article.md")},
                  "repositories": [{"id": x, "status": "addressed", "article_anchor": "Compare " + x, "evidence_ref": "fixed-source"} for x in ("A", "B")],
                  "requirements": [{"id": "F", "status": "addressed", "article_anchor": "Answer F", "evidence_ref": "fixed-source"}]}
        checks = {"valid": audit(scope, ledger, base)["status"] == "pass"}
        for name in ("missing_seed_same_count", "missing_feedback", "wrong_task", "stale_source", "stale_article", "unresolved", "duplicate"):
            s, l = copy.deepcopy(scope), copy.deepcopy(ledger)
            if name == "missing_seed_same_count": l["repositories"][1]["id"] = "C"
            if name == "missing_feedback": l["requirements"] = []
            if name == "wrong_task": s["sources"]["s"].update(start_anchor="TASK B", end_anchor="END B")
            if name == "stale_source": s["sources"]["s"]["sha256"] = "0" * 64
            if name == "stale_article": l["article"]["sha256"] = "0" * 64
            if name == "unresolved": l["requirements"][0].update(status="unknown", reason="not disclosed")
            if name == "duplicate": l["repositories"].append(copy.deepcopy(l["repositories"][0]))
            checks[name] = audit(s, l, base)["status"] == ("partial" if name == "unresolved" else "fail")
        return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", type=Path)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        checks = self_test()
        print(json.dumps(checks))
        return 0 if all(checks.values()) else 1
    if not args.scope or not args.ledger:
        parser.error("--scope and --ledger required")
    try:
        result = audit(json.loads(args.scope.read_text()), json.loads(args.ledger.read_text()), args.scope.resolve().parent)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        result = {"status": "fail", "errors": ["invalid input or unreadable artifact"]}
    print(json.dumps(result, ensure_ascii=False))
    return {"pass": 0, "partial": 2, "fail": 1}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
