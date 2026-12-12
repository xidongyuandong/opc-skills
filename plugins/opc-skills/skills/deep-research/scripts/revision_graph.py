#!/usr/bin/env python3
"""Dependency-aware invalidation and rebuild planning for research artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable


class RevisionGraphError(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def empty_graph(plan_version: str) -> dict[str, Any]:
    return {"schema_version": "revision-graph.v1", "plan_version": plan_version,
            "nodes": [], "edges": [], "updated_at": now()}


def _nodes(graph: dict[str, Any]) -> dict[str, dict[str, Any]]:
    rows = graph.get("nodes", [])
    mapped = {row.get("node_id"): row for row in rows}
    if None in mapped or len(mapped) != len(rows):
        raise RevisionGraphError("node ids must be present and unique")
    return mapped


def validate_graph(graph: dict[str, Any]) -> None:
    nodes = _nodes(graph)
    for edge in graph.get("edges", []):
        if edge.get("node_id") not in nodes or edge.get("depends_on") not in nodes:
            raise RevisionGraphError("revision graph contains an orphan edge")
    visiting: set[str] = set()
    visited: set[str] = set()
    dependencies = {node_id: [] for node_id in nodes}
    for edge in graph.get("edges", []):
        dependencies[edge["node_id"]].append(edge["depends_on"])

    def visit(node_id: str) -> None:
        if node_id in visiting:
            raise RevisionGraphError("revision graph contains a cycle")
        if node_id in visited:
            return
        visiting.add(node_id)
        for dependency in dependencies[node_id]:
            visit(dependency)
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in nodes:
        visit(node_id)


def register(graph: dict[str, Any], node_id: str, node_type: str,
             content_hash: str, *, depends_on: Iterable[str] = ()) -> dict[str, Any]:
    """Register or update a node and its complete dependency set."""
    if len(content_hash) != 64:
        raise RevisionGraphError("content_hash must be SHA-256")
    nodes = _nodes(graph)
    dependencies = list(dict.fromkeys(depends_on))
    if any(dependency not in nodes for dependency in dependencies):
        raise RevisionGraphError("cannot register a node with an unknown dependency")
    if node_id in nodes:
        row = nodes[node_id]
        changed = row["content_hash"] != content_hash
        row.update({"node_type": node_type, "content_hash": content_hash,
                    "version": row["version"] + (1 if changed else 0),
                    "status": "current", "invalidation_reason": None})
    else:
        graph.setdefault("nodes", []).append({
            "node_id": node_id, "node_type": node_type, "version": 1,
            "content_hash": content_hash, "status": "current",
            "invalidation_reason": None,
        })
    graph["edges"] = [edge for edge in graph.get("edges", []) if edge["node_id"] != node_id]
    graph["edges"].extend({"node_id": node_id, "depends_on": dependency}
                          for dependency in dependencies)
    graph["updated_at"] = now()
    validate_graph(graph)
    return graph


def invalidate(graph: dict[str, Any], changed_ids: Iterable[str], *,
               reason: str) -> list[str]:
    """Invalidate changed nodes and every transitive dependent."""
    nodes = _nodes(graph)
    queue = list(dict.fromkeys(changed_ids))
    changed = set(queue)
    if any(node_id not in nodes for node_id in queue):
        raise RevisionGraphError("cannot invalidate an unknown node")
    dependents: dict[str, list[str]] = {node_id: [] for node_id in nodes}
    for edge in graph.get("edges", []):
        dependents[edge["depends_on"]].append(edge["node_id"])
    affected: list[str] = []
    while queue:
        node_id = queue.pop(0)
        if node_id in affected:
            continue
        affected.append(node_id)
        queue.extend(dependents[node_id])
    for node_id in affected:
        nodes[node_id]["status"] = "invalid" if node_id in changed else "rebuild_required"
        nodes[node_id]["invalidation_reason"] = reason
    graph["updated_at"] = now()
    return affected


def plan_rebuild(graph: dict[str, Any], targets: Iterable[str] | None = None) -> list[str]:
    """Return invalid nodes in dependency-first order without rebuilding unrelated nodes."""
    validate_graph(graph)
    nodes = _nodes(graph)
    candidates = {node_id for node_id, row in nodes.items()
                  if row.get("status") in {"invalid", "rebuild_required"}}
    if targets is not None:
        requested = set(targets)
        if not requested.issubset(nodes):
            raise RevisionGraphError("rebuild target is unknown")
        dependencies = {node_id: [] for node_id in nodes}
        for edge in graph.get("edges", []):
            dependencies[edge["node_id"]].append(edge["depends_on"])
        required: set[str] = set()

        def include(node_id: str) -> None:
            if node_id in required:
                return
            required.add(node_id)
            for dependency in dependencies[node_id]:
                include(dependency)

        for target in requested:
            include(target)
        candidates &= required
    dependencies = {node_id: [] for node_id in nodes}
    for edge in graph.get("edges", []):
        dependencies[edge["node_id"]].append(edge["depends_on"])
    ordered: list[str] = []

    def visit(node_id: str) -> None:
        for dependency in dependencies[node_id]:
            if dependency in candidates:
                visit(dependency)
        if node_id not in ordered:
            ordered.append(node_id)

    for node_id in sorted(candidates):
        visit(node_id)
    return ordered


def rebuild_and_revalidate(
    graph: dict[str, Any], targets: Iterable[str],
    rebuild: Callable[[str], bytes], validate: Callable[[str, bytes], bool],
) -> list[str]:
    """Rebuild dependency-first and mark current only after validation passes."""
    nodes = _nodes(graph)
    rebuilt: list[str] = []
    for node_id in plan_rebuild(graph, targets):
        content = rebuild(node_id)
        if not validate(node_id, content):
            raise RevisionGraphError(f"validation failed for rebuilt node {node_id}")
        nodes[node_id]["content_hash"] = hashlib.sha256(content).hexdigest()
        nodes[node_id]["version"] += 1
        nodes[node_id]["status"] = "current"
        nodes[node_id]["invalidation_reason"] = None
        rebuilt.append(node_id)
    graph["updated_at"] = now()
    return rebuilt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph")
    parser.add_argument("--invalidate", nargs="*")
    parser.add_argument("--reason", default="dependency changed")
    parser.add_argument("--plan-rebuild", action="store_true")
    args = parser.parse_args()
    path = Path(args.graph)
    graph = json.loads(path.read_text(encoding="utf-8"))
    if args.invalidate:
        result: Any = invalidate(graph, args.invalidate, reason=args.reason)
        path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif args.plan_rebuild:
        result = plan_rebuild(graph)
    else:
        validate_graph(graph)
        result = {"status": "valid"}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
