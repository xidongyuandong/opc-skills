#!/usr/bin/env python3
"""Read-only survey audits. Receipts are assertions, never semantic proof."""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strings(value, label, nonempty=False):
    require(isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value),
            label + ": expected string list")
    require(len(value) == len(set(value)), label + ": duplicates")
    require(not nonempty or bool(value), label + ": empty")
    return value


def text(value):
    return isinstance(value, str) and bool(value.strip())


def timestamp(value):
    require(text(value), "timestamp missing")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(result.tzinfo is not None, "timestamp needs timezone")
    return result


def record_hash(row):
    return digest({k: v for k, v in row.items() if k != "semantic_review"})


def normalize(value, aliases):
    if value is None:
        return None
    require(text(value), "entity must be a nonempty string or null")
    value = value.strip()
    seen = set()
    while value in aliases:
        require(value not in seen, "alias cycle")
        seen.add(value)
        value = aliases[value]
        require(text(value), "invalid alias target")
    return value


def audit_entities(rows, policy, expected=None):
    require(isinstance(rows, list) and rows, "empty entities")
    require(isinstance(policy, dict), "policy must be an object")
    directions = policy.get("directions")
    require(isinstance(directions, dict) and directions, "directions required")
    for key, definition in directions.items():
        require(text(key) and isinstance(definition, dict) and text(definition.get("boundary")),
                "direction boundary required")
        strings(definition.get("required_evidence", []), "required_evidence")
    aliases = policy.get("aliases", {})
    require(isinstance(aliases, dict), "aliases must be an object")
    for field in ("company", "product_family", "paper_key"):
        mapping = aliases.get(field, {})
        require(isinstance(mapping, dict), "alias map must be object")
        for key in mapping:
            normalize(key, mapping)
    panel = strings(policy.get("panel", []), "panel")
    panel = {normalize(x, aliases.get("company", {})) for x in panel}
    ids, normalized, pending, errors = set(), [], [], []
    for row in rows:
        require(isinstance(row, dict), "entity row must be object")
        eid = row.get("exploration_id")
        require(text(eid) and eid not in ids, "missing/duplicate exploration_id")
        ids.add(eid)
        require(text(row.get("url")), eid + ": source URL required")
        tags = strings(row.get("directions"), eid + ": directions", True)
        require(set(tags) <= set(directions), eid + ": unknown direction")
        item = dict(row)
        for field in ("company", "product_family", "paper_key"):
            require(field in row, eid + ": missing " + field)
            item[field] = normalize(row[field], aliases.get(field, {}))
        normalized.append(item)
        evidence = row.get("classification_evidence", {})
        require(isinstance(evidence, dict), eid + ": classification_evidence must be object")
        needed = {flag for tag in tags for flag in directions[tag].get("required_evidence", [])}
        if item["product_family"]:
            needed.add("product_identity")
        missing = sorted(flag for flag in needed if not text(evidence.get(flag)))
        if missing:
            pending.append({"id": eid, "missing_evidence": missing})
        review = row.get("semantic_review")
        if not review:
            pending.append({"id": eid, "reason": "classification not reviewed"})
        else:
            require(isinstance(review, dict), eid + ": invalid review")
            valid = (review.get("record_sha256") == record_hash(row)
                     and review.get("policy_sha256") == digest(policy)
                     and text(review.get("reviewer")) and text(review.get("rationale")))
            try:
                timestamp(review.get("reviewed_at"))
            except (ValueError, TypeError):
                valid = False
            if not valid:
                errors.append(eid + ": stale or incomplete review")
            elif review.get("verdict") == "rejected":
                errors.append(eid + ": classification rejected")
            elif review.get("verdict") != "approved":
                pending.append({"id": eid, "reason": "classification unresolved"})

    def counts(items):
        return {"explorations": len(items),
                "papers": len({r["paper_key"] for r in items if r["paper_key"]}),
                "product_families": len({(r["company"], r["product_family"]) for r in items if r["product_family"]}),
                "companies": len({r["company"] for r in items if r["company"]}),
                "panel_companies": len({r["company"] for r in items if r["company"]} & panel)}
    matrix = {"total": counts(normalized), "directions": {}}
    for tag in sorted(directions):
        selected = [r for r in normalized if tag in r["directions"]]
        matrix["directions"][tag] = {**counts(selected),
                                      "exploration_ids": sorted(r["exploration_id"] for r in selected)}
    if expected is not None and expected != matrix:
        errors.append("expected matrix differs from recomputed matrix")
    return {"status": "fail" if errors else "partial" if pending else "pass",
            "arithmetic_status": "fail" if expected is not None and expected != matrix else "pass",
            "classification_status": "fail" if errors else "partial" if pending else "reviewed",
            "input_sha256": digest(rows), "policy_sha256": digest(policy),
            "matrix": matrix, "errors": errors, "pending": pending,
            "boundary": "Unique sampled entities, not market census or purchasable products. "
                        "Multi-label counts are not additive. Reviews are attributed assertions, not semantic proof."}


def read_evidence(receipt, root):
    require(isinstance(receipt, dict), "receipt must be an object")
    require(text(receipt.get("path")), "receipt path missing")
    path = (root / receipt["path"]).resolve()
    require(path.is_relative_to(root.resolve()), "receipt outside ledger directory")
    payload = path.read_bytes()
    require(hashlib.sha256(payload).hexdigest() == receipt.get("sha256"), "receipt hash mismatch")
    return payload.decode("utf-8")


def audit_sources(rows, scope, root, as_of=None, max_age_days=None):
    require(isinstance(rows, list) and rows, "empty source ledger")
    require(isinstance(scope, dict) and scope, "nonempty source scope required")
    require(max_age_days is None or max_age_days >= 0, "max age must be nonnegative")
    now = timestamp(as_of) if as_of else datetime.now(timezone.utc)
    ids = [r.get("source_id") for r in rows if isinstance(r, dict)]
    require(len(ids) == len(rows) and all(text(x) for x in ids) and len(set(ids)) == len(ids),
            "missing/duplicate source_id")
    errors, gaps, results = [], [], []
    if set(ids) != set(scope):
        errors.append("source universe mismatch (missing or extra source IDs)")
    for row in rows:
        sid = row["source_id"]
        if sid not in scope:
            continue
        frozen = scope[sid]
        require(isinstance(frozen, dict) and text(frozen.get("url")), "scope URL required")
        sections = strings(frozen.get("sections"), "scope sections", True)
        routes = strings(frozen.get("authorized_routes"), "authorized routes")
        require(type(frozen.get("require_images")) is bool, "require_images must be boolean")
        issues = []
        if row.get("url") != frozen["url"]:
            errors.append(sid + ": source URL differs from frozen scope")
        attempts = row.get("attempts")
        require(isinstance(attempts, list) and attempts, sid + ": attempts required")
        attempted = set()
        allowed_outcomes = {"body", "partial", "dns", "transport", "stale_handle",
                            "login", "permission", "captcha", "paywall", "unavailable"}
        for attempt in attempts:
            require(isinstance(attempt, dict), "attempt must be object")
            require(attempt.get("outcome") in allowed_outcomes and text(attempt.get("evidence")),
                    sid + ": outcome and redacted evidence required")
            if attempt.get("route") not in routes:
                errors.append(sid + ": attempt outside authorized routes")
            attempted.add(attempt.get("route"))
        if row.get("status") != "body_read":
            issues.append("body not read")
        else:
            if attempts[-1]["outcome"] != "body":
                issues.append("last attempt did not return body")
            receipt = row.get("reading_receipt", {})
            try:
                content = read_evidence(receipt, root)
                require(text(receipt.get("reader")), "reader missing")
                require(receipt.get("scope_sha256") == digest(frozen), "reading scope changed")
                when = timestamp(receipt.get("observed_at"))
                require(when <= now, "future reading timestamp")
                if max_age_days is not None:
                    require((now - when).total_seconds() <= max_age_days * 86400, "stale reading receipt")
                anchors = receipt.get("section_anchors")
                require(isinstance(anchors, dict) and set(anchors) == set(sections), "section coverage mismatch")
                require(all(text(v) and v in content for v in anchors.values()), "section anchor not in content")
                require(text(receipt.get("end_anchor")) and receipt["end_anchor"] in content,
                        "body end anchor missing")
                require(receipt.get("page_kind") == "article_body", "login/summary is not article body")
                require(receipt.get("image_status") in {"read", "not_read", "none"}, "image status missing")
                require(text(receipt.get("image_boundary")), "image evidence/boundary missing")
                if frozen["require_images"]:
                    require(receipt.get("image_status") == "read", "required image content unread")
                require(text(receipt.get("version")), "version or dated snapshot identity missing")
            except (ValueError, OSError, TypeError) as exc:
                issues.append(str(exc))
        remaining = [route for route in routes if route not in attempted]
        if issues:
            if not text(row.get("missing_evidence")) or not text(row.get("decision_impact")):
                errors.append(sid + ": gap needs missing_evidence and decision_impact")
            last = attempts[-1]["outcome"]
            action = ("rediscover_authorized_surface" if last == "stale_handle" else
                      "try_next_authorized_route" if remaining else "package_gap")
            gaps.append({"source_id": sid, "issues": issues, "next_action": action,
                         "remaining_routes": remaining, "decision_impact": row.get("decision_impact")})
        results.append({"source_id": sid, "reading_status": "partial" if issues else "attested"})
    return {"status": "fail" if errors else "partial" if gaps else "pass",
            "scope_sha256": digest(scope), "input_sha256": digest(rows),
            "as_of": now.isoformat(), "expected_sources": len(scope),
            "attested_sources": sum(r["reading_status"] == "attested" for r in results),
            "errors": errors, "gaps": gaps, "sources": results,
            "boundary": "Local hash/anchor and attributed reading audit only; no live fetch, "
                        "reader authentication, semantic proof, CAPTCHA or permission bypass."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    entity = sub.add_parser("entities")
    entity.add_argument("--input", type=Path, required=True, help="JSONL")
    entity.add_argument("--policy", type=Path, required=True)
    entity.add_argument("--expected", type=Path, help="Previously frozen matrix JSON")
    source = sub.add_parser("sources")
    source.add_argument("--input", type=Path, required=True, help="JSONL")
    source.add_argument("--scope", type=Path, required=True)
    source.add_argument("--as-of", help="ISO8601 timezone-aware audit time")
    source.add_argument("--max-age-days", type=float)
    args = parser.parse_args()
    try:
        rows = [json.loads(line) for line in args.input.read_text().splitlines() if line.strip()]
        if args.mode == "entities":
            result = audit_entities(rows, json.loads(args.policy.read_text()),
                                    json.loads(args.expected.read_text()) if args.expected else None)
        else:
            result = audit_sources(rows, json.loads(args.scope.read_text()), args.input.parent,
                                   args.as_of, args.max_age_days)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        result = {"status": "fail", "errors": [str(exc)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return {"pass": 0, "partial": 2, "fail": 1}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
