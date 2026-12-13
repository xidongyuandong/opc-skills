"""Read-only packet builder. Native agents run outside this CLI, never via shell."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from evaluate_summary_quality import find_sensitive

# Evidence types map to the first question in each three-question dimension.
TRIGGERS = dict(goal=13, decision=16, constraint=19, knowledge=22, skill=25,
                test=28, cost=31, failure=34, proposal=37, recurrence=40,
                correction=13, gap=28)
ROLES = {"decision": {13, 16, 19, 31}, "failure": {28, 34}, "reuse": {22, 25, 37, 40}}
COMMON = {"goal", "correction", "gap"}
SECRET = re.compile(r'(?i)(?:password|passwd|token|cookie|authorization|密码|密钥|口令|api[_-]?key)\s*["\x27]?\s*[:=：]|://[^/\s]+@|bearer\s+\S+|-----BEGIN .*PRIVATE KEY|\b\d{1,3}(?:\.\d{1,3}){3}:\d+')
FIELDS = ("issue", "claim", "counter_question", "action", "destination", "value", "verification")
WEIGHTS = (30, 25, 20, 15, 10)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_sensitive(data):
    raw = json.dumps(data, ensure_ascii=False)
    require(not SECRET.search(raw) and not find_sensitive(raw)
            and not re.search(r'(?i)"(?:secret|credential|token|password|cookie|密钥|密码)"\s*:', raw), "sensitive input: redact before use")


def packets(data, slots):
    check_sensitive(data)
    require(0 <= slots <= 3, "slots must be 0..3")
    rows = data["evidence"]
    require(isinstance(rows, list) and rows, "missing evidence")
    ids = set()
    for r in rows:
        require(set(r) == {"id", "kind", "text"} and r["kind"] in TRIGGERS, "invalid evidence")
        require(re.fullmatch(r"[A-Za-z0-9_-]{1,48}", r["id"]) and r["id"] not in ids,
                "invalid or duplicate evidence id")
        ids.add(r["id"])
        require(isinstance(r["text"], str) and 0 < len(r["text"].strip()) <= 600,
                "split or condense evidence, retain original locator")
    kinds = {r["kind"] for r in rows}
    require("goal" in kinds, "missing goal")
    extra = {"correction": {19, 28, 34}, "failure": {22, 28},
             "recurrence": {22, 25}, "proposal": {22, 25, 40}}
    triggers = {k: {TRIGGERS[k]} | extra.get(k, set()) for k in kinds}
    dims = set.union(*triggers.values())
    deep = bool(kinds & {"correction", "recurrence"}) or len(dims) >= 6
    level = "deep" if deep else "light" if len(dims) <= 2 else "standard"
    count = min(slots, {"light": 0, "standard": 2, "deep": 3}[level])
    active = [k for k in ROLES if dims & ROLES[k]]
    groups = [[] for _ in range(max(1, min(count, len(active))))]
    for i, role in enumerate(active):
        groups[i % len(groups)].append(role)
    bank = dict(re.findall(r"^- Q(\d+)\. (.+)$", (Path(__file__).resolve().parents[1] /
                     "reference.md").read_text(encoding="utf-8"), re.M))
    out = {}
    for group in groups:
        selected = dims.intersection(set.union(*(ROLES[k] for k in group)))
        keys = sorted(selected)
        # Cover each dimension before adding challenge questions.
        questions = [n + i for i in range(3) for n in keys]
        cap = {"light": 3, "standard": 8, "deep": 15}[level]
        limit = len(keys) + (cap - len(dims)) // len(groups)
        evidence = [r for r in rows if r["kind"] in COMMON or triggers[r["kind"]] & selected]
        require(sum(len(r["text"]) for r in evidence) <= 6000, "packet too long: condense and retry")
        out["+".join(group)] = {"questions": {f"Q{n}": bank[str(n)] for n in questions[:limit]},
                                "evidence": evidence}
    return {"level": level, "route": "native_requested" if count else "inline",
            "review_required": deep, "packets": out}


def merge(plan, receipts):
    check_sensitive(receipts)
    groups = {}
    missing = []
    seen = set()
    for result in receipts:
        role = result["role"]
        require(role in plan["packets"] and role not in seen, "invalid or duplicate role")
        seen.add(role)
        available = {e["id"] for e in plan["packets"][role]["evidence"]}
        if result["status"] != "ok":
            missing.append(role)
            continue
        require(isinstance(result["findings"], list), "invalid findings")
        for item in result["findings"]:
            require(all(isinstance(item[k], str) and 0 < len(item[k].strip()) <= 400 for k in FIELDS),
                    "incomplete finding")
            refs = item["refs"]
            require(isinstance(refs, list) and refs and set(refs) <= available, "unseen evidence")
            scores = item["ratings"]
            require(isinstance(scores, list) and len(scores) == 5 and
                    all(type(n) is int and 0 <= n <= 5 for n in scores), "expected five ratings 0..5")
            key = item["issue"].strip().casefold()
            variants = groups.setdefault(key, {})
            signature = tuple(item[k].strip() for k in ("claim", "action", "destination"))
            entry = variants.setdefault(signature, {"sources": [], "refs": [], "finding": []})
            entry["sources"].append(role)
            entry["refs"] = sorted(set(entry["refs"]) | set(refs))
            entry["finding"].append({**{k: item[k] for k in FIELDS},
                                      "priority": sum(x*y for x, y in zip(WEIGHTS, scores))/5})
    missing.extend(sorted(set(plan["packets"]) - seen))
    ordered = sorted(groups, key=lambda g: max(f["priority"] for v in groups[g].values()
                                               for f in v["finding"]), reverse=True)
    return {"missing": missing, "conflicts": [g for g in ordered if len(groups[g]) > 1],
            "review_required": plan["review_required"] or any(len(v)>1 for v in groups.values()),
            "candidates": {g: list(groups[g].values()) for g in ordered},
            "status": "incomplete" if missing else "pending_adjudication"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--slots", type=int, default=0, help="available child slots, capped at 3")
    p.add_argument("--receipts", type=Path)
    args = p.parse_args()
    try:
        result = packets(json.loads(args.input.read_text(encoding="utf-8")), args.slots)
        if args.receipts:
            result = merge(result, json.loads(args.receipts.read_text(encoding="utf-8")))
    except (ValueError, OSError, TypeError, KeyError, AttributeError):
        p.error("invalid or sensitive packet, question bank or receipt. Check schema and limits")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result.get("status") == "incomplete")


if __name__ == "__main__":
    raise SystemExit(main())
