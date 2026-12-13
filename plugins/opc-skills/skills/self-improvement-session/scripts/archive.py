#!/usr/bin/env python3
"""Preview, store or search explicitly supplied local factual summaries."""

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from evaluate_summary_quality import find_sensitive


KINDS = ("session", "case")
MAX_BYTES = 1024 * 1024
ARCHIVE_NAME = re.compile(r"sis-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{32}\.md")


def read_summary(path):
    if path.suffix.lower() != ".md" or path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular Markdown file")
    with path.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Summary exceeds 1 MiB")
    text = data.decode("utf-8-sig")
    if not text.strip() or any(ord(c) < 32 and c not in "\n\t\r" for c in text):
        raise ValueError("Empty or binary input")
    if find_sensitive(text):
        raise ValueError("Sensitive input")
    return text


def directory(root, kind):
    base = root.expanduser()
    if base.is_symlink() or (base.exists() and not base.is_dir()):
        raise ValueError("Invalid root")
    folder = base.resolve() / f"{kind}-summaries"
    if folder.is_symlink() or folder.resolve() != folder or (folder.exists() and not folder.is_dir()):
        raise ValueError("Invalid archive directory")
    return folder


def archive(root, kind, source, write):
    text = read_summary(source.expanduser())
    folder = directory(root, kind)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = folder / f"sis-{stamp}-{uuid4().hex}.md"
    if write:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Exclusive creation also protects against collisions across processes.
        with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as output:
            output.write(text.encode("utf-8"))
    return {"path": str(path), "written": write}


def search(root, kind, keyword):
    needle = keyword.strip().casefold()
    if not needle or find_sensitive(keyword):
        raise ValueError("Invalid keyword")
    matches = []
    for category in (kind,) if kind else KINDS:
        folder = directory(root, category)
        if not folder.exists():
            continue
        for path in sorted(folder.iterdir()):
            if not ARCHIVE_NAME.fullmatch(path.name):
                continue
            try:
                text = read_summary(path)
            except ValueError:
                continue
            if needle in text.casefold():
                matches.append(str(path))
    return {"matches": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=Path.home() / ".codex",
                        help="local archive root (default ~/.codex)")
    for verb, detail in (("preview", "validate input and propose a path without writing"),
                         ("write", "save a new factual archive without overwriting")):
        sub = commands.add_parser(verb, parents=[common], help=detail, description=detail)
        sub.add_argument("kind", choices=KINDS)
        sub.add_argument("source", type=Path, help="sanitized UTF-8 .md file up to 1 MiB")
    sub = commands.add_parser("search", parents=[common], help="list matching archive paths")
    sub.add_argument("keyword", help="literal case-insensitive substring")
    sub.add_argument("--kind", choices=KINDS, help="limit search to one category")
    args = parser.parse_args()
    try:
        if args.command == "search":
            result = search(args.root, args.kind, args.keyword)
        else:
            result = archive(args.root, args.kind, args.source, args.command == "write")
    except (OSError, ValueError, RuntimeError):
        parser.exit(1, "Archive operation failed. Check paths, permissions and sanitized UTF-8 input.\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
