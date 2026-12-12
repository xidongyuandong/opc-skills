#!/usr/bin/env python3
"""Bounded full-site effective-information crawler.

This runner is intentionally conservative. It was added for the Oray service
center UAT where the target corpus is a public documentation category, not an
unbounded website mirror.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


DEFAULT_USER_AGENT = "CodexFullSiteEffectiveCrawler/1.0 (+bounded public docs crawl)"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bounded public-doc crawler with Markdown and paper-wiki handoff.")
    parser.add_argument("--seed-url", required=True)
    parser.add_argument("--category-url", required=True)
    parser.add_argument("--category-title", required=True)
    parser.add_argument("--stop-category-title", default="")
    parser.add_argument("--allowed-domain", default="")
    parser.add_argument("--scope-label", default="oray-sunlogin-operation-guides")
    parser.add_argument("--output-root", required=True)
    parser.add_argument(
        "--paper-wiki-root",
        default="",
        help="Processed paper-wiki root. Defaults to <output-root>/paper-wiki.",
    )
    parser.add_argument("--max-pages", type=int, default=80)
    parser.add_argument("--delay", type=float, default=0.15)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    return parser.parse_args()


def fetch(url: str) -> str:
    response = requests.get(url, headers={"User-Agent": DEFAULT_USER_AGENT}, timeout=30)
    response.raise_for_status()
    response.encoding = response.apparent_encoding or response.encoding
    return response.text


def clean_text(text: str) -> str:
    text = text.replace("\ue683", " ").replace("\ue682", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def markdown_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("`", "\\`")


def slugify(text: str, fallback: str) -> str:
    text = re.sub(r"[^\w\u4e00-\u9fff.-]+", "-", text, flags=re.UNICODE).strip("-")
    return text[:80] or fallback


def canonical_url(base: str, href: str) -> str:
    url = urljoin(base, href)
    parsed = urlparse(url)
    return parsed._replace(fragment="", query="").geturl()


def extract_title(soup: BeautifulSoup) -> str:
    if soup.title and soup.title.string:
        return clean_text(soup.title.string).replace("-贝锐官网", "")
    h1 = soup.find("h1")
    return clean_text(h1.get_text(" ", strip=True)) if h1 else "untitled"


def discover_category_docs(category_url: str, category_title: str, stop_category_title: str, max_pages: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    html = fetch(category_url)
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[tuple[str, str]] = []
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        text = clean_text(anchor.get_text(" ", strip=True))
        if "/category/" in href or "/question/" in href:
            candidates.append((canonical_url(category_url, href), text))

    start = None
    for idx, (url, title) in enumerate(candidates):
        if "/category/" in url and category_title in title:
            start = idx
            break
    if start is None:
        raise RuntimeError(f"category title not found: {category_title}")

    included: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for url, title in candidates[start + 1 :]:
        if "/category/" in url:
            if stop_category_title and stop_category_title in title:
                exclusions.append(
                    {
                        "url_or_pattern": url,
                        "title": title,
                        "reason": "stop_category_reached",
                        "attempted_route": "category_anchor_inventory",
                        "next_safe_action": "explicitly expand scope if mobile docs are required",
                    }
                )
                break
            exclusions.append(
                {
                    "url_or_pattern": url,
                    "title": title,
                    "reason": "adjacent_category_out_of_scope",
                    "attempted_route": "category_anchor_inventory",
                    "next_safe_action": "explicitly expand scope if this category is required",
                }
            )
            continue
        if "/question/" not in url:
            continue
        if url in seen:
            exclusions.append(
                {
                    "url_or_pattern": url,
                    "title": title,
                    "reason": "duplicate_url",
                    "attempted_route": "category_anchor_inventory",
                    "next_safe_action": "none",
                }
            )
            continue
        seen.add(url)
        included.append(
            {
                "url": url,
                "title": title,
                "status": "included",
                "reason": f"within category {category_title}",
                "source": "category_anchor_inventory",
            }
        )
        if len(included) >= max_pages:
            exclusions.append(
                {
                    "url_or_pattern": f"remaining_after_{url}",
                    "title": "remaining category links",
                    "reason": "max_pages_reached",
                    "attempted_route": "category_anchor_inventory",
                    "next_safe_action": "raise --max-pages if full category is required",
                }
            )
            break
    return included, exclusions


def html_to_markdown_lines(root: Any) -> list[str]:
    lines: list[str] = []
    for node in root.find_all(["h1", "h2", "h3", "h4", "p", "li", "tr"], recursive=True):
        text = clean_text(node.get_text(" ", strip=True))
        if not text:
            continue
        if node.name == "h1":
            lines.append(f"# {text}")
        elif node.name == "h2":
            lines.append(f"## {text}")
        elif node.name == "h3":
            lines.append(f"### {text}")
        elif node.name == "h4":
            lines.append(f"#### {text}")
        elif node.name == "li":
            lines.append(f"- {text}")
        elif node.name == "tr":
            cells = [clean_text(cell.get_text(" ", strip=True)) for cell in node.find_all(["th", "td"])]
            if len(cells) >= 2:
                lines.append("| " + " | ".join(cells) + " |")
        else:
            lines.append(text)
    if not lines:
        text = clean_text(root.get_text("\n", strip=True))
        lines = [line.strip() for line in text.splitlines() if line.strip()]
    return dedupe_adjacent(lines)


def dedupe_adjacent(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        if not out or out[-1] != line:
            out.append(line)
    return out


def extract_article(url: str) -> dict[str, Any]:
    html = fetch(url)
    soup = BeautifulSoup(html, "html.parser")
    title = extract_title(soup)
    published = ""
    meta = soup.find("meta", attrs={"property": "article:published_time"})
    if meta:
        published = meta.get("content", "")
    body = soup.select_one("section.details-container") or soup.select_one(".top-content") or soup.select_one(".details-box")
    if body is None:
        raise RuntimeError("article body not found")
    for unwanted in body.select(".feedback-box,.feedback-dialog,.recommend-box,.bottom-box"):
        unwanted.decompose()
    lines = html_to_markdown_lines(body)
    filtered: list[str] = []
    stop_phrases = ["上一篇", "下一篇", "文档内容是否对您有帮助？", "如果遇到产品相关问题"]
    for line in lines:
        if any(phrase in line for phrase in stop_phrases):
            break
        filtered.append(line)
    if len("".join(filtered)) < 40:
        filtered = lines[:]
    content_hash = hashlib.sha256("\n".join(filtered).encode("utf-8")).hexdigest()[:16]
    return {"url": url, "title": title, "published_time": published, "lines": filtered, "content_hash": content_hash}


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_markdown(path: Path, article: dict[str, Any], source_id: str) -> None:
    body = "\n\n".join(article["lines"])
    text = (
        "---\n"
        f"source_id: {source_id}\n"
        f"source_url: {article['url']}\n"
        f"title: {article['title']}\n"
        f"published_time: {article.get('published_time', '')}\n"
        f"content_hash: {article['content_hash']}\n"
        "---\n\n"
        f"# {article['title']}\n\n"
        f"Source: {article['url']}\n\n"
        + body
        + "\n"
    )
    path.write_text(text, encoding="utf-8")


def build_paper_wiki(output_root: Path, wiki_root: Path, manifest_rows: list[dict[str, Any]], coverage: dict[str, Any]) -> None:
    for rel in ["raw", "ir", "synthesis", "wiki", "meta", "queries", "logs"]:
        (wiki_root / rel).mkdir(parents=True, exist_ok=True)
    coverage_link = os.path.relpath(output_root / "coverage.json", wiki_root / "wiki")
    raw_rows = [row for row in manifest_rows if row.get("status") == "scraped"]
    for row in raw_rows:
        src = output_root / row["markdown_path"]
        raw_target = wiki_root / "raw" / src.name
        shutil.copyfile(src, raw_target)
        ir_text = (
            f"# PAPER_IR: {row['title']}\n\n"
            f"- source_id: `{row['source_id']}`\n"
            f"- source_url: {row['url']}\n"
            f"- raw_path: raw/{src.name}\n"
            f"- document_type: Oray operation guide\n"
            f"- topic: 向日葵电脑端应用\n"
            f"- evidence_boundary: Official public service-center article downloaded as Markdown.\n\n"
            "## Claims\n\n"
            f"- This source explains the operation guide topic: {row['title']}.\n\n"
            "## Limitations\n\n"
            "- Generated by deterministic crawler from public HTML; image-only details may be incomplete.\n"
        )
        (wiki_root / "ir" / src.name).write_text(ir_text, encoding="utf-8")

    source_map = "\n".join(f"- {row['source_id']}: [{row['title']}](../raw/{Path(row['markdown_path']).name})" for row in raw_rows)
    (wiki_root / "synthesis" / "oray-sunlogin-computer-app-guides.md").write_text(
        "# Oray Sunlogin Computer App Operation Guides\n\n"
        "## Source Map\n\n"
        f"{source_map}\n\n"
        "## Synthesis\n\n"
        "This corpus covers public Oray/贝锐 向日葵 service-center operation guides under the computer-app category. "
        "The pages explain remote control, file transfer, CMD/SSH, permissions, client setup, device interaction, and related computer-side capabilities.\n\n"
        "## Coverage Boundary\n\n"
        f"- Included pages: {coverage['counts']['scraped_pages']}\n"
        f"- Excluded URLs or categories: {coverage['counts']['excluded_urls']}\n"
        "- Adjacent mobile-app and unrelated service-center categories are intentionally excluded unless the user expands scope.\n",
        encoding="utf-8",
    )
    (wiki_root / "wiki" / "oray-sunlogin-computer-app-guides.md").write_text(
        "# 向日葵电脑端应用操作指导知识库\n\n"
        "This page summarizes the downloaded public Oray operation-guide corpus. Use source IDs in the synthesis and IR files for traceability.\n\n"
        "## Navigation\n\n"
        "- [Topic synthesis](../synthesis/oray-sunlogin-computer-app-guides.md)\n"
        "- [Raw Markdown sources](../raw/)\n"
        f"- [Coverage report]({coverage_link})\n",
        encoding="utf-8",
    )
    (wiki_root / "meta" / "ontology.md").write_text(
        "# Ontology\n\n- Product: 向日葵\n- Section: 操作帮助 / 软件应用 / 电脑端应用\n- Source type: public operation guide\n",
        encoding="utf-8",
    )
    (wiki_root / "meta" / "terminology.md").write_text(
        "# Terminology\n\n- CMD: Windows command-line remote operation.\n- SSH: Linux/macOS command-line remote operation.\n- 被控端: remote host controlled by Sunlogin.\n",
        encoding="utf-8",
    )
    (wiki_root / "meta" / "unresolved_conflicts.md").write_text(
        "# Unresolved Conflicts\n\n- None identified by deterministic crawl. Manual review is still needed for image-only UI steps.\n",
        encoding="utf-8",
    )
    (wiki_root / "meta" / "causal_tradeoff_graph.md").write_text(
        "# Causal Tradeoff Graph\n\n- More complete category coverage increases recall but may include adjacent mobile or unrelated docs.\n- Strict category stopping improves precision but may miss cross-linked related articles.\n",
        encoding="utf-8",
    )
    (wiki_root / "queries" / "cmd-ssh-operation.md").write_text(
        "# Query: 电脑如何远程CMD/SSH如何操作\n\n"
        "Use the source article `question/17617.html` in raw and IR layers. It describes Windows CMD and Linux/macOS SSH operation paths, authentication, and prerequisites.\n",
        encoding="utf-8",
    )
    (wiki_root / "index.md").write_text(
        "# Oray Sunlogin Operation Guide Paper Wiki\n\n"
        "- [向日葵电脑端应用操作指导](wiki/oray-sunlogin-computer-app-guides.md)\n"
        "- [Topic synthesis](synthesis/oray-sunlogin-computer-app-guides.md)\n"
        "- [Terminology](meta/terminology.md)\n",
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    output_root = Path(args.output_root).expanduser().resolve()
    paper_wiki_root = Path(args.paper_wiki_root).expanduser().resolve() if args.paper_wiki_root else output_root / "paper-wiki"
    allowed_domain = args.allowed_domain or urlparse(args.category_url).netloc
    included, exclusions = discover_category_docs(args.category_url, args.category_title, args.stop_category_title, args.max_pages)
    seed = canonical_url(args.category_url, args.seed_url)
    if seed not in {row["url"] for row in included}:
        included.insert(0, {"url": seed, "title": "seed", "status": "included", "reason": "seed_url", "source": "seed"})

    manifest_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    generated_at = dt.datetime.now(dt.timezone.utc).isoformat()
    for idx, row in enumerate(included, 1):
        parsed = urlparse(row["url"])
        question_id = re.sub(r"\D+", "", parsed.path) or str(idx)
        source_id = f"oray-q-{question_id}"
        entry = {**row, "source_id": source_id}
        if parsed.netloc != allowed_domain:
            entry["status"] = "excluded"
            entry["reason"] = "outside_allowed_domain"
            exclusions.append({"url_or_pattern": row["url"], "title": row.get("title", ""), "reason": "outside_allowed_domain", "attempted_route": "domain_filter", "next_safe_action": "explicitly allow domain"})
            manifest_rows.append(entry)
            continue
        if args.apply:
            try:
                article = extract_article(row["url"])
                title_slug = slugify(article["title"], source_id)
                md_rel = Path("markdown") / f"{source_id}-{title_slug}.md"
                md_path = output_root / md_rel
                md_path.parent.mkdir(parents=True, exist_ok=True)
                write_markdown(md_path, article, source_id)
                entry.update(
                    {
                        "status": "scraped",
                        "title": article["title"],
                        "published_time": article.get("published_time", ""),
                        "markdown_path": str(md_rel),
                        "content_hash": article["content_hash"],
                    }
                )
                time.sleep(args.delay)
            except Exception as exc:  # noqa: BLE001
                entry["status"] = "failed"
                entry["error"] = str(exc)
                errors.append({"url": row["url"], "title": row.get("title", ""), "error": str(exc)})
        manifest_rows.append(entry)

    counts = {
        "discovered_urls": len(included) + len(exclusions),
        "included_urls": sum(1 for row in manifest_rows if row.get("status") in {"included", "scraped", "failed"}),
        "scraped_pages": sum(1 for row in manifest_rows if row.get("status") == "scraped"),
        "duplicate_urls": sum(1 for row in exclusions if row.get("reason") == "duplicate_url"),
        "failed_urls": len(errors),
        "excluded_urls": len(exclusions),
    }
    coverage = {
        "generated_at": generated_at,
        "mode": "apply" if args.apply else "dry-run",
        "seed_url": seed,
        "category_url": args.category_url,
        "scope_label": args.scope_label,
        "crawl_boundary": {
            "host": allowed_domain,
            "category_title": args.category_title,
            "stop_category_title": args.stop_category_title,
            "allow_external": False,
            "max_pages": args.max_pages,
        },
        "counts": counts,
        "limitations": [
            "Static public HTML extraction; image-only details are not transcribed.",
            "Scope stops at the configured next category title.",
        ],
    }

    if args.apply:
        output_root.mkdir(parents=True, exist_ok=True)
        write_jsonl(output_root / "source_manifest.jsonl", manifest_rows)
        write_json(output_root / "coverage.json", coverage)
        write_jsonl(output_root / "exclusions.jsonl", exclusions)
        write_jsonl(output_root / "download_errors.jsonl", errors)
        write_json(
            output_root / "paper_llm_wiki_import_manifest.json",
            {
                "paper_wiki_root": str(paper_wiki_root),
                "raw_source": "markdown/*.md",
                "source_manifest": "source_manifest.jsonl",
                "coverage": "coverage.json",
            },
        )
        build_paper_wiki(output_root, paper_wiki_root, manifest_rows, coverage)
        readme = (
            "# Oray Service Full-Site Crawl UAT\n\n"
            f"- Seed URL: {seed}\n"
            f"- Category URL: {args.category_url}\n"
            f"- Scope: {args.category_title} until {args.stop_category_title or 'end of category inventory'}\n"
            f"- Scraped pages: {counts['scraped_pages']}\n"
            f"- Excluded URLs/categories: {counts['excluded_urls']}\n"
            "- This corpus contains public operation-guide Markdown with source backreferences.\n"
        )
        (output_root / "README.md").write_text(readme, encoding="utf-8")

    print(
        json.dumps(
            {
                "coverage": coverage,
                "sample": manifest_rows[:5],
                "output_root": str(output_root),
                "paper_wiki_root": str(paper_wiki_root),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        raise
