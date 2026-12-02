#!/usr/bin/env python3
"""Build a bounded Firecrawl recursive-site crawl plan."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


DEFAULT_EXCLUDE_PATHS = [
    r".*/login.*",
    r".*/signin.*",
    r".*/account.*",
    r".*/cart.*",
    r".*/checkout.*",
    r".*/payment.*",
    r".*/search.*",
    r".*/tag/.*",
    r".*/tags/.*",
    r".*/calendar.*",
    r".*utm_.*",
    r".*#.*",
]


def split_terms(value: str) -> list[str]:
    parts = re.split(r"[\s,，、/|;；:：()（）\[\]{}<>《》\"']+", value)
    return [part.strip().lower() for part in parts if len(part.strip()) >= 2]


def host_from_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"invalid URL: {url}")
    return parsed.netloc.lower()


def default_path_prefix(url: str) -> str:
    path = urlparse(url).path or "/"
    if path == "/":
        return "/"
    if path.endswith("/"):
        return path
    prefix = path.rsplit("/", 1)[0]
    return prefix + "/" if prefix else "/"


def build_plan(args: argparse.Namespace) -> dict:
    seed_urls = args.seed_url
    if not seed_urls:
        raise ValueError("at least one --seed-url is required")

    hosts = sorted({host_from_url(url) for url in seed_urls})
    path_prefixes = sorted({default_path_prefix(url) for url in seed_urls})
    topic_terms = sorted(set(split_terms(args.topic) + split_terms(args.content_direction)))

    include_paths = list(args.include_path or [])
    if not include_paths:
        include_paths = [
            re.escape(prefix) + r".*" for prefix in path_prefixes if prefix and prefix != "/"
        ]
    exclude_paths = DEFAULT_EXCLUDE_PATHS + list(args.exclude_path or [])

    map_args = [
        {
            "url": seed_url,
            "sitemap": args.sitemap,
            "includeSubdomains": args.include_subdomains,
            "ignoreQueryParameters": args.ignore_query_parameters,
            "limit": args.map_limit,
        }
        for seed_url in seed_urls
    ]

    crawl_args = {
        "url": seed_urls[0],
        "maxDiscoveryDepth": args.max_discovery_depth,
        "limit": args.limit,
        "allowExternalLinks": False,
        "allowSubdomains": args.include_subdomains,
        "deduplicateSimilarURLs": True,
        "ignoreQueryParameters": args.ignore_query_parameters,
        "sitemap": args.sitemap,
        "includePaths": include_paths,
        "excludePaths": exclude_paths,
        "scrapeOptions": {
            "formats": ["markdown", "links"],
            "onlyMainContent": True,
            "removeBase64Images": True,
        },
    }

    output_root = Path(args.output_root).expanduser() if args.output_root else None
    return {
        "schema": "firecrawl-recursive-site.plan.v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "topic": args.topic,
        "content_direction": args.content_direction,
        "seed_urls": seed_urls,
        "boundary": {
            "hosts": hosts,
            "path_prefixes": path_prefixes,
            "include_subdomains": args.include_subdomains,
            "allow_external": False,
            "ignore_query_parameters": args.ignore_query_parameters,
            "max_discovery_depth": args.max_discovery_depth,
            "limit": args.limit,
            "map_limit": args.map_limit,
        },
        "filter_terms": topic_terms,
        "firecrawl_map_args": map_args,
        "firecrawl_crawl_args": crawl_args,
        "recommended_workflow": [
            "Run firecrawl_map for each entry in firecrawl_map_args.",
            "Normalize and filter discovered URLs using filter_terms, includePaths, and excludePaths.",
            "Persist discovered/included/excluded ledgers if output_root is set.",
            "Use firecrawl_crawl for small bounded sites, or path-scoped/batch scraping for large URL sets.",
            "Poll with firecrawl_check_crawl_status until completed or failed.",
            "Run audit_firecrawl_recursive_manifest.py before claiming coverage.",
        ],
        "output_layout": {
            "root": str(output_root) if output_root else None,
            "crawl_plan_json": "crawl_plan.json",
            "crawl_plan_md": "crawl_plan.md",
            "manifests": "manifests/",
            "markdown": "markdown/",
            "audit": "audit/",
        },
        "safety": {
            "do_not_bypass": ["robots", "login", "paywall", "captcha", "rate_limit"],
            "do_not_persist": ["cookies", "tokens", "authorization_headers", "private_pages"],
            "partial_crawl_rule": "Report blocked ledger instead of claiming full coverage.",
        },
    }


def render_markdown(plan: dict) -> str:
    crawl_args = json.dumps(plan["firecrawl_crawl_args"], ensure_ascii=False, indent=2)
    map_args = json.dumps(plan["firecrawl_map_args"], ensure_ascii=False, indent=2)
    lines = [
        f"# Firecrawl Recursive Site Plan - {plan['topic']}",
        "",
        f"- Topic: {plan['topic']}",
        f"- Content direction: {plan['content_direction']}",
        f"- Seed URLs: {', '.join(plan['seed_urls'])}",
        f"- Hosts: {', '.join(plan['boundary']['hosts'])}",
        f"- Path prefixes: {', '.join(plan['boundary']['path_prefixes'])}",
        f"- Limit: {plan['boundary']['limit']}",
        f"- Max discovery depth: {plan['boundary']['max_discovery_depth']}",
        "",
        "## Filter Terms",
        "",
        ", ".join(plan["filter_terms"]) or "n-a",
        "",
        "## firecrawl_map Arguments",
        "",
        "```json",
        map_args,
        "```",
        "",
        "## firecrawl_crawl Arguments",
        "",
        "```json",
        crawl_args,
        "```",
        "",
        "## Workflow",
        "",
    ]
    lines.extend(f"{idx}. {item}" for idx, item in enumerate(plan["recommended_workflow"], start=1))
    lines.extend(
        [
            "",
            "## Safety",
            "",
            "- Do not bypass robots, auth, CAPTCHA, paywalls, or rate limits.",
            "- Do not persist credentials, cookies, tokens, auth headers, or private pages.",
            "- Mark partial crawls as partial with a blocked ledger.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True)
    parser.add_argument("--content-direction", required=True)
    parser.add_argument("--seed-url", action="append", required=True)
    parser.add_argument("--output-root")
    parser.add_argument("--max-discovery-depth", type=int, default=4)
    parser.add_argument("--limit", type=int, default=300)
    parser.add_argument("--map-limit", type=int, default=5000)
    parser.add_argument("--include-subdomains", action="store_true")
    parser.add_argument("--keep-query-parameters", action="store_true")
    parser.add_argument("--include-path", action="append")
    parser.add_argument("--exclude-path", action="append")
    parser.add_argument("--sitemap", choices=["include", "skip", "only"], default="include")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    args.ignore_query_parameters = not args.keep_query_parameters

    try:
        plan = build_plan(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.write:
        if not args.output_root:
            print("error: --write requires --output-root", file=sys.stderr)
            return 2
        root = Path(args.output_root).expanduser()
        (root / "manifests").mkdir(parents=True, exist_ok=True)
        (root / "markdown").mkdir(parents=True, exist_ok=True)
        (root / "audit").mkdir(parents=True, exist_ok=True)
        (root / "crawl_plan.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (root / "crawl_plan.md").write_text(render_markdown(plan), encoding="utf-8")
        print(json.dumps({"status": "written", "root": str(root)}, ensure_ascii=False))
    else:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
