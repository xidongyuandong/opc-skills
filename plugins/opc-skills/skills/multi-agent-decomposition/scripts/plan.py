"""Validate a delegation DAG or print one minimal work packet. No task execution."""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(items):
    obj = dict(items)
    require(len(items) == len(obj), "duplicate JSON key")
    return obj


def string(value):
    return isinstance(value, str) and value and value == value.strip()


def identifier(value):
    return string(value) and re.fullmatch(r"[A-Za-z0-9_-]+", value)


def write_key(path):
    parts = unicodedata.normalize("NFC", path).casefold().split("/")
    require(not any(p in ("", ".", "..") for p in parts)
            and not any(c in path for c in "\\:*?[]{}~\0\n\r"), "unsafe write path")
    return tuple(parts)


def validate(plan):
    require(isinstance(plan, dict) and set(plan) == {"task","version","run","criteria","nodes"},
            "invalid plan fields")
    require(all(identifier(plan[k]) for k in ("task","version","run")), "invalid scope")
    criteria = plan["criteria"]
    require(isinstance(criteria, dict) and criteria and all(
        identifier(k) and string(v) for k, v in criteria.items()), "invalid criteria")
    require(isinstance(plan["nodes"], list) and len(plan["nodes"]) >= 2, "need multiple nodes")
    nodes, writers, outputs, coverage = {}, {}, set(), set()
    fields = {"role","goal","output","check","stop"}
    arrays = {"inputs","needs","writes","covers"}
    required = fields | arrays | {"id"}
    for n in plan["nodes"]:
        require(isinstance(n, dict) and required <= n.keys() <= required | {"review"},
                "missing or unexpected node field")
        key = n["id"]
        require(identifier(key) and key not in nodes, "invalid or duplicate node")
        require(all(string(n[f]) for f in fields), f"{key}: empty field")
        require(n["output"] not in outputs, f"{key}: duplicate output")
        outputs.add(n["output"])
        for f in arrays:
            a = n[f]
            require(isinstance(a, list) and all(map(string, a)) and len(set(a)) == len(a),
                    f"{key}: invalid {f}")
        require(n["covers"] and set(n["covers"]) <= criteria.keys(), f"{key}: unknown coverage")
        require(n["inputs"] or n["needs"], f"{key}: no input")
        require(type(n.get("review", False)) is bool, f"{key}: invalid review")
        if n.get("review"):
            require(n["needs"] and not n["writes"], f"{key}: review must read prior work only")
        else:
            coverage.update(n["covers"])
        for path in n["writes"]:
            target = write_key(path)
            for other, owner in writers.items():
                require(target[:len(other)] != other and other[:len(target)] != target,
                        f"{key}: write overlap with {owner}")
            writers[target] = key
        nodes[key] = n
    require(coverage == criteria.keys(), "unassigned criteria")
    pending = {key:set(n["needs"]) for key,n in nodes.items()}
    used = set().union(*pending.values())
    require(used <= nodes.keys(), "unknown dependency")
    # An input that names another node's writable path needs an explicit handoff.
    for key, node in nodes.items():
        for source in node["inputs"]:
            parts = tuple(unicodedata.normalize("NFC", source).casefold().split("/"))
            for path, owner in writers.items():
                if owner == key or owner in node["needs"]:
                    continue
                require(parts[:len(path)] != path and path[:len(parts)] != parts,
                        f"{key}: input overlaps {owner} writes without direct dependency")
    waves = []
    while pending:
        ready = [key for key,deps in pending.items() if not deps]
        require(ready, "dependency cycle")
        waves.append(ready)
        for key in ready:
            del pending[key]
        for deps in pending.values():
            deps.difference_update(ready)
    sinks = nodes.keys() - used
    require(len(sinks) == 1, "branches must converge")
    final = nodes[next(iter(sinks))]
    require(set(final["covers"]) == criteria.keys(), "incomplete final coverage")
    return nodes, waves


def packet(plan, key, model):
    nodes, _ = validate(plan)
    require(key in nodes, "unknown node")
    n = nodes[key]
    data = {k:plan[k] for k in ("task","version","run")}
    data.update({k:n[k] for k in ("id","role","goal","inputs","writes","output","check","stop")})
    data.update(model=model, fork_turns="none", review=n.get("review",False),
                upstream={i:nodes[i]["output"] for i in n["needs"]},
                criteria={i:plan["criteria"][i] for i in n["covers"]},
                forbidden="No extra inputs, unlisted writes, external actions or delegation.",
                return_format="Echo scope, node and packet hash. Return output, evidence, checks, gaps and writes.")
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
    data["packet_hash"] = hashlib.sha256(raw).hexdigest()
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    check = sub.add_parser("check")
    check.add_argument("plan", type=Path)
    emit = sub.add_parser("packet")
    emit.add_argument("plan", type=Path)
    emit.add_argument("node")
    emit.add_argument("--model", default="manager-select-before-dispatch")
    args = cli.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if args.action == "check":
        result = {"waves":validate(plan)[1], "executed":False}
    else:
        result = packet(plan, args.node, args.model)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"invalid: {exc}", file=sys.stderr)
        sys.exit(1)
