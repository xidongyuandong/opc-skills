"""Optional, explicit local search adapters. Never execute or import a target."""

import json
from pathlib import Path
import sys

SOURCES = {"knowledge": "knowledge_query", "history": "history_command"}


def load_config(path=None):
    """Resolve literal paths relative to the config, without searching user directories."""
    if path is None:
        return {}
    path = Path(path).absolute()
    if not path.is_file():
        raise ValueError("expected a configuration file")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or set(raw).difference(SOURCES.values()):
        raise ValueError("expected an object with knowledge_query or history_command")
    config = {}
    for key, value in raw.items():
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise ValueError("expected a non-empty path or null")
        target = path.parent / value
        if key == "knowledge_query" and target.name != "query.py":
            raise ValueError("knowledge_query must point to query.py")
        config[key] = target
    return config


def probe(config):
    """Report only file presence. Nothing here verifies a service or a CLI."""
    return {
        source: ("unconfigured" if key not in config else
                 "present" if config[key].is_file() else "missing")
        for source, key in SOURCES.items()
    }


def build_query_argv(config, source, query):
    """Return argv for a trusted adapter without executing it. No shell."""
    if source not in SOURCES:
        raise ValueError("expected knowledge or history")
    if (not isinstance(query, str) or not query.strip() or
            query.lstrip().startswith("-") or "\x00" in query):
        raise ValueError("expected a non-option query")
    target = config.get(SOURCES[source])
    if target is None or not target.is_file():
        raise ValueError("adapter not configured or missing")
    prefix = [sys.executable] if target.suffix.lower() == ".py" else []
    args = ["--query", query, "--json"] if source == "knowledge" else [query, "--format", "json", "--limit", "5"]
    return prefix + [str(target), *args]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Preview argv only. Review the target before use.")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("source", choices=SOURCES)
    parser.add_argument("query")
    args = parser.parse_args()
    try:
        print(json.dumps(build_query_argv(load_config(args.config), args.source, args.query)))
    except (OSError, ValueError):
        parser.error("Invalid configuration, path or query")
