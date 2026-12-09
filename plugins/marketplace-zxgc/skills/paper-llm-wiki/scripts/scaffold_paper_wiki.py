#!/usr/bin/env python3
"""Create a paper or governed domain knowledge wiki scaffold."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


BASE_DIRS = ["raw", "ir", "synthesis", "wiki", "meta", "queries", "logs"]
DEFAULT_ROOT = Path.home() / ".codex" / "kg" / "paper-kg"

META_FILES = {
    "meta/ontology.md": "# Ontology\n\nCanonical concepts, hierarchy, and relationships.\n",
    "meta/terminology.md": "# Terminology\n\nAliases, naming rules, and terminology drift notes.\n",
    "meta/unresolved_conflicts.md": "# Unresolved Conflicts\n\nConflicting claims, conditions, and evidence strength.\n",
    "meta/causal_tradeoff_graph.md": "# Causal And Tradeoff Graph\n\nCausal links, system tradeoffs, and constraint propagation.\n",
    "index.md": "# Paper LLM Wiki\n\n## Navigation\n\n- [Wiki](wiki/)\n- [Synthesis](synthesis/)\n- [Meta](meta/)\n- [Queries](queries/)\n",
    "log.md": "# Compile Log\n\nRecord corpus changes, compile batches, audit results, and known gaps.\n",
}

DOMAIN_META = {
    "meta/profile.json": {"profile": "domain", "schema_version": "domain-knowledge-v1"},
    "meta/source_policy.json": {
        "allow_raw_prefixes": ["raw/"],
        "forbid_path_markers": [".ssh", "credentials", "secrets", "tokens", "auth.json"],
        "snapshot_policy": "Snapshots must be labeled snapshot-local-read and include captured_at.",
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a Paper LLM Wiki scaffold.")
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help=f"Wiki root directory (default: {DEFAULT_ROOT})")
    parser.add_argument("--profile", choices=["paper", "domain"], default="paper")
    parser.add_argument("--force", action="store_true", help="Overwrite scaffold text files if they already exist")
    parser.add_argument("--apply", action="store_true", help="Create or update files. Without this flag, only print the plan.")
    return parser.parse_args()


def planned_files(profile: str) -> list[str]:
    files = sorted(META_FILES)
    if profile == "domain":
        files.extend(sorted(DOMAIN_META))
        files.extend(["source_manifest.jsonl", "evals/README.md"])
    return files


def write_file(path: Path, text: str, force: bool) -> bool:
    if path.exists() and not force:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def main() -> None:
    args = parse_args()
    root = Path(args.root).expanduser().resolve()
    dirs = [*BASE_DIRS, *( ["evals"] if args.profile == "domain" else [])]
    plan = {"root": str(root), "profile": args.profile, "dirs": dirs, "files": planned_files(args.profile), "apply": args.apply}
    if not args.apply:
        print(json.dumps(plan, ensure_ascii=False, sort_keys=True))
        return

    root.mkdir(parents=True, exist_ok=True)
    for rel in dirs:
        (root / rel).mkdir(parents=True, exist_ok=True)
    written, skipped = [], []
    for rel, text in META_FILES.items():
        (written if write_file(root / rel, text, args.force) else skipped).append(rel)
    if args.profile == "domain":
        for rel, data in DOMAIN_META.items():
            text = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
            (written if write_file(root / rel, text, args.force) else skipped).append(rel)
        (written if write_file(root / "source_manifest.jsonl", "", args.force) else skipped).append("source_manifest.jsonl")
        (written if write_file(root / "evals/README.md", "# Scenario Regression\n\nStore redacted scenario cases with expected source IDs and statuses.\n", args.force) else skipped).append("evals/README.md")
    print(json.dumps({**plan, "written": written, "skipped": skipped}, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
