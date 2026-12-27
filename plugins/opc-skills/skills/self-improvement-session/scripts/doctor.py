"""Read-only skill inventory. Output JSON without local paths or search content."""

import argparse
import json
from pathlib import Path
import sys

if __package__:
    from . import adapters
else:
    sys.dont_write_bytecode = True
    import adapters

ROOT = Path(__file__).resolve().parents[1]
CORE = (
    "SKILL.md", "reference.md", "scripts/doctor.py", "scripts/archive.py", "manifest.json", "scripts/adapters.py",
    "scripts/reflection_flow.py", "scripts/reflection_quality.py",
    "scripts/reflection_metrics.py", "scripts/evaluate_summary_quality.py",
    "scripts/check_closure_consistency.py", "scripts/apply_receipt.py", "scripts/decision_ledger.py",
)
PEERS = ("engineer-router", "code-exec", "multi-agent-orchestrator")


def diagnose(root, config, slots=1):
    if type(slots) is not int or slots < 1:
        raise ValueError("slots must be a positive integer")
    missing = [name for name in CORE if not (root / name).is_file()]
    peers = {name: (root.parent / name / "SKILL.md").is_file() for name in PEERS}
    sources = adapters.probe(config)
    mode = "standalone"
    if "present" in sources.values():
        mode = "enhanced"
    if all(peers.values()):
        mode = "engineering"
    return {
        "ok": not missing and sys.version_info >= (3, 9),
        "python_supported": sys.version_info >= (3, 9),
        "missing_core": missing,
        "mode": mode,
        "adapters": sources,
        "connection": "unverified",
        "peers": peers,
        "slots": slots,
        "parallel_candidate": mode == "engineering" and slots > 1 and not missing,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--slots", type=int, default=1, help="declared capacity only")
    parser.add_argument("--json", action="store_true", help="JSON is the default")
    args = parser.parse_args(argv)
    try:
        result = diagnose(ROOT, adapters.load_config(args.config), args.slots)
    except (OSError, ValueError, OverflowError, RecursionError):
        print(json.dumps({"ok": False, "error": "Check configuration, paths and slots."}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
