# Firecrawl Recursive Workflow

## Firecrawl Tool Pattern

Use the current installed Firecrawl MCP route:

- `firecrawl_map`: discover URLs. Best first step for a known site.
- `firecrawl_crawl`: bounded recursive extraction. Use after scope, page limit,
  depth, and path filters are explicit.
- `firecrawl_check_crawl_status`: poll crawl jobs.
- `firecrawl_search`: open web discovery only when the canonical site or
  Firecrawl documentation must be found.

## Base Parameter Templates

### Map

```json
{
  "url": "https://example.com/docs",
  "sitemap": "include",
  "includeSubdomains": false,
  "ignoreQueryParameters": true,
  "limit": 5000
}
```

Add `search` when the site is large and the topic is narrow.

### Crawl

```json
{
  "url": "https://example.com/docs",
  "maxDiscoveryDepth": 4,
  "limit": 300,
  "allowExternalLinks": false,
  "allowSubdomains": false,
  "deduplicateSimilarURLs": true,
  "ignoreQueryParameters": true,
  "sitemap": "include",
  "includePaths": ["/docs/.*"],
  "excludePaths": [
    "/login.*",
    "/account.*",
    "/cart.*",
    "/search.*",
    ".*utm_.*"
  ],
  "scrapeOptions": {
    "formats": ["markdown", "links"],
    "onlyMainContent": true,
    "removeBase64Images": true
  }
}
```

## Topic Filtering

Build include terms from:

- topic words;
- content direction words;
- product names and aliases;
- path hints from the seed URL;
- visible section names from the site map;
- user-provided must-have and must-exclude terms.

Keep a URL when at least one of these is true:

- it is the seed URL;
- host and path match the crawl boundary and the URL/title/path contains a
  topic or direction term;
- map search returned it for the topic;
- it is needed as an index page for an included section.

Exclude a URL when it is:

- external and external crawling is not confirmed;
- auth/login/account/checkout/payment/search/tag/calendar/noise;
- unrelated product/section/language;
- asset-only media;
- duplicate after normalized URL;
- blocked by robots, paywall, CAPTCHA, or permission boundary.

## Manifest Schema

Use JSONL rows:

```json
{
  "url": "https://example.com/docs/install",
  "normalized_url": "https://example.com/docs/install",
  "source_seed": "https://example.com/docs",
  "title": "Install",
  "status": "included|scraped|excluded|failed|blocked|duplicate",
  "reason": "topic_match|seed|off_topic|auth_required|external|duplicate",
  "topic_score": 3,
  "content_direction": "installation and troubleshooting",
  "page_role": "docs|article|index|faq|api|changelog|unknown",
  "firecrawl_job_id": "optional",
  "output_path": "markdown/install.md",
  "error": null
}
```

## Coverage Audit

Minimum counts:

- discovered URLs;
- included URLs;
- scraped pages;
- excluded URLs;
- failed URLs;
- blocked URLs;
- duplicates;
- off-topic URLs;
- pages by role;
- pages by seed URL.

Success requires:

- seed URL is represented;
- at least one URL is included or a blocked reason explains why not;
- included/excluded/failed are distinguishable;
- every excluded URL has a reason;
- no external URL is included without confirmation;
- no raw secrets or auth material are stored.

## Example

User input:

```text
topic: Sunlogin remote control operation guides
content_direction: desktop application, remote CMD/SSH, installation, troubleshooting
seed_urls:
  - https://service.oray.com/question/17617.html
```

Generated strategy:

- map the seed with sitemap included;
- use category/path and topic terms to keep operation-guide articles;
- exclude login, console, unrelated products, and mobile-only sections if not
  in direction;
- crawl or scrape bounded included URLs;
- persist Markdown and ledgers under a KG-ready output root.
