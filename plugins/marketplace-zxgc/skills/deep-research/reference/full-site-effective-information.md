# Full-Site Effective Information Crawl

This reference extends `deep-research` for the case where the user provides one in-site URL and asks to crawl the website's effective information. The goal is a bounded evidence pack that can support a research report, not a full raw mirror.

## Boundary Contract

- Scope starts from one seed URL.
- Default inclusion is same host and same logical site section.
- Subdomains, external links, PDFs, query-heavy URLs, paginated lists, and non-English variants must be explicit decisions.
- Every excluded or failed URL should appear in an exclusion ledger with a reason.
- The output must distinguish discovered URL count, included page count, successfully extracted page count, duplicate count, failed count, and blocked count.
- Private pages, authenticated content, cookies, tokens, hidden credentials, and unrelated tracking data must not be persisted.

## 方案 1: sitemap or map first

Use this when the site has a clean sitemap or when Firecrawl `map` can enumerate URLs cheaply.

Procedure:

1. Run URL discovery from the seed with sitemap included.
2. Normalize URLs by host, path, query parameters, fragments, and trailing slashes.
3. Classify URLs by page type: index, article, docs, API reference, FAQ, changelog, pricing, legal, media, or unknown.
4. Scrape representative pages from each included type.
5. Build the source registry and evidence ledger from the selected pages.

Best for: documentation sites, blogs, changelog archives, and static product pages.

Failure signal: many important pages are missing from the map, or the map returns navigation and asset URLs instead of content URLs.

## 方案 2: bounded Firecrawl crawl

Use this when the user explicitly wants comprehensive coverage and the target site is small enough to bound.

Required parameters:

- `maxDiscoveryDepth`
- `limit`
- `allowExternalLinks=false`
- `deduplicateSimilarURLs=true`
- `ignoreQueryParameters=true` unless query strings identify distinct content
- `sitemap=include` unless the sitemap is known to be stale

Output requirements:

- crawl job id and final status
- crawl limits used
- count by status and page type
- included URLs and failed URLs
- limitations caused by depth, limit, robots, rendering, or failures

Failure signal: the crawl response is too large, mostly duplicated, or too shallow to support the research question.

## 方案 3: map plus search-filter plus batch scrape

Use this when a site is large but the research question has a known topic, product, API, or document family.

Procedure:

1. Use map discovery with search terms derived from the research question.
2. Keep a candidate URL table with match reason and expected page role.
3. Scrape only high-value pages.
4. Extract claim/evidence rows and classify unsupported gaps.
5. Record skipped URL groups so the reader knows coverage is topical rather than whole-domain.

Best for: large docs sites, vendor sites, standards pages, or topic-scoped research.

Failure signal: the search-filter misses obvious pages found by the sitemap or site navigation.

## 方案 4: dynamic page scrape with wait and map fallback

Use this when a page is JavaScript-rendered or initial scrape returns only navigation.

Procedure:

1. Try a targeted scrape with `waitFor`.
2. If content is still empty or irrelevant, map the site with a search term to find canonical content URLs.
3. Scrape the canonical pages directly.
4. If the missing evidence requires clicks, expansion, filtering or pagination, use the bounded [Interact evidence route](interact-evidence.md) when its current MCP tools are exposed. For a known interaction requirement, enter that branch directly rather than repeating ineffective wait/map requests. Keep the crawl owner's host/path/page/depth limits and ledger; Interact does not establish whole-site coverage.
5. Verify original page text and cleanup receipts before adoption. If authorized recovery still fails, record the dynamic-content failure and its decision impact; do not invent facts.

Best for: SPA docs, app directories, search result pages, and pages with delayed rendering.

Failure signal: the only extractable content is navigation, tracking, or placeholders.

## 方案 5: local mirror or exported HTML parse

Use this when the user has already exported a site, mirrored documentation, or saved local HTML/PDF files.

Procedure:

1. Treat the local folder or file list as the source inventory.
2. Parse local HTML/PDF files with the available parser route.
3. Preserve original local path, original URL if known, title, and modification time.
4. Extract effective information into the same evidence schema as remote pages.
5. Report that freshness depends on the export timestamp.

Best for: internal docs exported by the user, offline snapshots, and compliance-sensitive content that should not be re-fetched.

Failure signal: source URLs or timestamps are missing and the user needs current public facts.

## 方案 6: blocked-ledger partial crawl

Use this when the site cannot be fully crawled because of robots, auth, CAPTCHA, paywall, rate limit, unsupported media, or huge size.

Procedure:

1. Extract the public, accessible subset.
2. Create an explicit blocked ledger with URL or URL pattern, blocking reason, attempted method, and next safe action.
3. Mark unsupported claims as `not_proven`.
4. Recommend either user-provided exports, permissioned access, or a narrower crawl boundary.

Best for: mixed public/private sites, heavily protected websites, and ambiguous enterprise portals.

Failure signal: the report presents partial coverage as full coverage.

## Output Schema

Use these fields for the effective-information package:

```json
{
  "seed_url": "https://example.com/docs",
  "crawl_boundary": {
    "host": "example.com",
    "path_prefix": "/docs",
    "allow_subdomains": false,
    "allow_external": false,
    "page_limit": 50,
    "depth_limit": 3
  },
  "coverage": {
    "discovered_urls": 0,
    "included_urls": 0,
    "scraped_pages": 0,
    "duplicate_urls": 0,
    "failed_urls": 0,
    "excluded_urls": 0
  },
  "pages": [
    {
      "url": "https://example.com/docs/page",
      "title": "Page title",
      "page_role": "docs",
      "status": "scraped",
      "source_id": "stable-source-id",
      "summary": "Effective page summary",
      "claims": ["Claim supported by this page"],
      "evidence": [
        {
          "claim": "Claim text",
          "locator": "heading or paragraph",
          "support_status": "supported"
        }
      ],
      "limitations": []
    }
  ],
  "exclusions": [
    {
      "url_or_pattern": "https://example.com/private/*",
      "reason": "auth_required",
      "attempted_route": "map",
      "next_safe_action": "ask user for exported public-safe content"
    }
  ],
  "research_limitations": []
}
```

## UAT Checklist

Before claiming this mode works for a task, verify:

- The seed URL and crawl boundary are visible.
- At least five candidate方案 are considered or a smaller set is justified by the site shape.
- URL discovery and page extraction are counted separately.
- Included, excluded, failed, and duplicate URLs are distinguishable.
- Claims link back to source URLs or source IDs.
- Full raw HTML and secret-bearing content are not persisted by default.
- A partial crawl has a blocked ledger and does not claim full coverage.
- The final research report states freshness, access, and coverage limitations.

## Oray Operation-Guide UAT

Use this UAT when the requirement asks to start from a 贝锐/Oray service-center article such as `https://service.oray.com/question/17617.html` and download the effective operation-guide corpus as Markdown before building a `paper-llm-wiki` knowledge base.

Default bounded scope:

- Host: `service.oray.com`.
- Product: `向日葵`.
- Section: `操作帮助 / 软件应用 / 电脑端应用`.
- URL type: public `question/*.html` articles discovered from the category page around `category/339_1.html`.
- Exclusions: adjacent categories such as mobile app pages, global service-center pages, login/console/payment links, unrelated products, assets, and duplicated URLs.

Recommended runner:

```bash
python3 $SKILLS_HOME/deep-research/scripts/full_site_effective_crawl.py \
  --seed-url https://service.oray.com/question/17617.html \
  --category-url https://service.oray.com/category/339_1.html \
  --category-title 电脑端应用 \
  --stop-category-title 移动端应用 \
  --output-root ./output/oray-sunlogin-operation-guides/raw-corpus \
  --paper-wiki-root ./output/oray-sunlogin-operation-guides/paper-wiki \
  --dry-run

python3 $SKILLS_HOME/deep-research/scripts/full_site_effective_crawl.py \
  --seed-url https://service.oray.com/question/17617.html \
  --category-url https://service.oray.com/category/339_1.html \
  --category-title 电脑端应用 \
  --stop-category-title 移动端应用 \
  --output-root ./output/oray-sunlogin-operation-guides/raw-corpus \
  --paper-wiki-root ./output/oray-sunlogin-operation-guides/paper-wiki \
  --apply
```

Required artifacts:

- `./output/oray-sunlogin-operation-guides/raw-corpus/source_manifest.jsonl`: every discovered URL with inclusion status and reason.
- `./output/oray-sunlogin-operation-guides/raw-corpus/coverage.json`: seed, category URL, scope label, counts, generated-at timestamp, and limitations.
- `./output/oray-sunlogin-operation-guides/raw-corpus/exclusions.jsonl`: out-of-scope or blocked URL/category patterns.
- `./output/oray-sunlogin-operation-guides/raw-corpus/download_errors.jsonl`: failed page downloads or extraction failures.
- `./output/oray-sunlogin-operation-guides/raw-corpus/markdown/*.md`: source-linked Markdown files, one per included article.
- `./output/oray-sunlogin-operation-guides/raw-corpus/paper_llm_wiki_import_manifest.json`: mapping from corpus files to the paper-wiki root.
- `./output/oray-sunlogin-operation-guides/paper-wiki/`: scaffolded knowledge base with `raw/`, `ir/`, `synthesis/`, `wiki/`, `meta/`, `queries/`, `logs/`, `index.md`, and query index/audit artifacts.

Acceptance checks:

- The seed article appears in `source_manifest.jsonl` and has a corresponding Markdown file.
- `coverage.json` distinguishes discovered, included, scraped, excluded, duplicate, and failed counts.
- The included URL set is bounded by the named category and stop category, not the whole Oray service center.
- Generated Markdown includes a source URL and title frontmatter.
- `paper-llm-wiki/scripts/paper_wiki.py build-index --root <paper-wiki-root> --json` succeeds.
- `paper-llm-wiki/scripts/paper_wiki.py query --root <paper-wiki-root> "电脑如何远程CMD/SSH如何操作" --json` returns corpus-backed hits.
- `paper-llm-wiki/scripts/audit_paper_wiki.py --root <paper-wiki-root> --json` is written to `paper-wiki/logs/audit.json`; `needs_review` is acceptable only if recorded with the exact issue, such as scaffold placeholder metadata.
