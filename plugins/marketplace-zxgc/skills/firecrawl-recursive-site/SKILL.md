---
name: firecrawl-recursive-site
description: Build and execute bounded Firecrawl recursive site crawls from a topic, content direction, and at least one seed URL. Use when the user wants to discover, filter, crawl, scrape, audit, and optionally persist all topic-relevant pages from a website without mirroring unrelated content.
---

# Firecrawl Recursive Site

## Overview

Create controlled Firecrawl site-crawl workflows that start from one or more
seed URLs and recursively collect all pages relevant to a topic and content
direction. Treat the output as a source-backed corpus with URL discovery,
filtering, extraction, ledgers, and coverage audit, not as an unbounded raw
website mirror.

## Inputs

Require these inputs before crawling:

- `topic`: the user-facing crawl theme, such as "Sunlogin remote-control operation guides".
- `content_direction`: the content direction used to filter unrelated pages,
  such as "desktop application help, remote CMD/SSH, installation, troubleshooting".
- `seed_urls`: at least one URL inside the target site. Treat each seed as a
  candidate base station for discovery.

Infer or ask only for high-risk missing decisions:

- output root when persistent files are required;
- maximum page count and depth when the target looks large;
- whether subdomains, PDFs, query strings, or non-default languages are allowed;
- whether to write a knowledge base under `$CODEX_HOME/kg/<name>`.

## Route

Prefer installed Firecrawl MCP tools when available:

1. Use `firecrawl_map` first for URL discovery.
2. Use topic/direction filters to classify included and excluded URLs.
3. Use `firecrawl_crawl` only when the crawl boundary is explicit and bounded.
4. Use `firecrawl_check_crawl_status` to poll crawl jobs until terminal status.
5. Use targeted scrape or batch scrape when URL discovery is large and only a
   filtered subset should be extracted.

Do not use generic web search as the primary route for known-site recursive
crawling. Use search only to find a missing canonical site or official docs
about Firecrawl behavior.

## Workflow

1. Define the crawl boundary.
   - Normalize each seed URL.
   - Determine default host, path prefix, and same-site scope.
   - Decide `includeSubdomains`, `ignoreQueryParameters`, `sitemap`,
     `maxDiscoveryDepth`, and `limit`.
   - Write exclusions for login, auth, checkout, account, search, tag,
     calendar, media-only, tracking, unrelated product, and external URLs.

2. Generate a crawl plan.
   - Run `scripts/build_firecrawl_recursive_plan.py` with topic, direction,
     seed URL(s), output root, depth, limit, and optional path patterns.
   - Use the generated `firecrawl_map_args`, `firecrawl_crawl_args`, and audit
     checklist as the execution contract.

3. Discover URLs.
   - Call `firecrawl_map` for each seed or base URL.
   - Save discovered URLs to `manifests/discovered_urls.jsonl` when persisting
     output.
   - If the map result is too broad, rerun map with `search` terms from
     `topic` and `content_direction`.

4. Filter URLs before content extraction.
   - Include pages that match the topic, direction, same host, allowed path, or
     required content type.
   - Exclude unrelated navigation, legal, pricing, auth, account, search,
     query-noise, duplicate, external, unsupported media, or off-topic pages.
   - Record every exclusion with a reason; do not silently drop large groups.

5. Extract content.
   - For small bounded sites, call `firecrawl_crawl` with markdown and links
     formats, `onlyMainContent=true`, and page/depth limits.
   - For large sites, scrape only the filtered URL set in batches or smaller
     path-scoped crawls.
   - Preserve source URL, title, markdown, extraction status, and limitations.

6. Audit coverage.
   - Run `scripts/audit_firecrawl_recursive_manifest.py` on the manifest.
   - Report discovered, included, scraped, excluded, duplicate, failed,
     blocked, and off-topic counts.
   - Mark partial crawls as partial; never claim full coverage when page limits,
     robots, auth, paywall, CAPTCHA, rendering failures, or rate limits block
     extraction.

7. Persist or hand off.
   - Store crawl ledgers and markdown under the chosen output root.
   - If the user wants a knowledge base, hand the source-linked Markdown and
     manifest to `paper-llm-wiki` or the relevant KG owner.

## Safety Boundaries

- Do not bypass robots, login, paywalls, CAPTCHA, rate limits, or permission
  boundaries.
- Do not persist cookies, tokens, authorization headers, raw auth files,
  private pages, hidden credentials, or unrelated tracking payloads.
- Do not crawl external domains unless the user explicitly authorizes them.
- Do not set unbounded `limit`, unbounded depth, wildcard `/*`, or broad
  subdomain crawling without a written risk note.
- Prefer `map -> filter -> scrape/crawl` over one-shot whole-domain crawl when
  the target can exceed token, page, or credit budgets.

## Output Artifacts

When writing files, use this layout:

```text
<output_root>/
  crawl_plan.json
  crawl_plan.md
  manifests/
    discovered_urls.jsonl
    included_urls.jsonl
    excluded_urls.jsonl
    failed_urls.jsonl
    crawl_jobs.jsonl
  markdown/
    <source-id>.md
  audit/
    coverage.json
    duplicates.json
    off_topic_sample.jsonl
```

## Validation

Before claiming success, provide:

- the Firecrawl tool calls used, including crawl job IDs when crawl was used;
- the crawl plan path or rendered plan;
- coverage counts from `audit_firecrawl_recursive_manifest.py`;
- representative included and excluded URLs;
- limitations and blocked ledger;
- freshness date and access boundary.

## References

Read `references/firecrawl-recursive-workflow.md` for parameter templates,
filtering rules, manifest schema, and examples.

Use `scripts/build_firecrawl_recursive_plan.py` to create a crawl plan and
`scripts/audit_firecrawl_recursive_manifest.py` to validate persisted ledgers.
