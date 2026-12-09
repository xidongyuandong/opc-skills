# Source Registry (AI / papers / coding / cards / UGC)

Probe snapshot: 2026-12-01, one request per source from a single machine. Status = network reachability only, not content quality. Re-probe before relying on a row; a probe result is not evidence for any claim. Credentials are never stored here.

Routes, in order of preference: `direct` (public API or MCP on this machine) -> `alexandria` (Firecrawl-run provider via `alexandria_library_read`, used when direct fails or is rate-limited) -> `opencli` (only adapters marked `[public]`) -> `firecrawl` scrape/interact. Adapters marked `[cookie]` need a logged-in Chrome; do not attach to the user's own Chrome, so treat them as unavailable unless the user hands off a dedicated profile.

## Papers and AI

| Source | Role | Route | Snapshot | Note |
| --- | --- | --- | --- | --- |
| arXiv API | authority | direct; `opencli arxiv paper/recent/search` | 200 | `opencli arxiv search` ranks loosely; prefer `recent` by category or the API with field queries |
| Crossref / DOI | authority | direct | 200 | identity and DOI |
| OpenReview | authority (reviews) | alexandria `openreview-net/papers/search_submissions`, `search_replies` | direct 403 | review replies are strong evidence for ML papers |
| Semantic Scholar | graph_enrichment | alexandria `semanticscholar-org/papers/*` | direct 429 | no key on this machine; set `S2_API_KEY` to restore direct use |
| OpenAlex | graph_enrichment | direct with `api_key` | 429 no key | free key required; set `OPENALEX_API_KEY` |
| DBLP | graph_enrichment | direct | 202 | queued; retry once after a short wait |
| Firecrawl research index | full_text / discovery | `firecrawl_research_search_papers`, `read_paper`, `related_papers` | ok | PubMed, bioRxiv, medRxiv, arXiv; passage-level reading |
| Consensus API | discovery_only | `python3 scripts/consensus_search.py "<query>" [--study-type rct] [--year-min N]` | 200 (2026-12-01, key from `CONSENSUS_API_KEY` or `~/.config/deep-research/consensus.env`) | 400M+ works; study-type and year filters; returns DOI, venue, citation snapshot. `provider_takeaway_unverified` is not evidence; resolve by DOI/arXiv. Quota follows the plan tied to the key; the `page` (pagination) parameter returns 403 `feature_not_allowed` on the current plan, so one call yields at most `page_size` results (default 10, tested up to 20); `year_min`, `study_types`, `page_size` work. A 403 here can be a plan limit, not a bad key: read `provider_code` before concluding auth failed. MCP endpoint `https://mcp.consensus.app/mcp` is configured in Claude Code at user scope as `consensus` (tools: `search`, `create_thread`, `get_thread`, `add_to_thread`, `find_threads`; `get_full_text` is not offered on this plan). Auth uses `headersHelper` -> `scripts/consensus_mcp_headers.py`, so the key is read at connect time and is not stored in `~/.claude.json`. MCP and REST share one monthly call pool (docs: one call per 100 papers returned, minimum one; Free plan 30 calls/month, Pro 500), so check the plan before bulk use; the new MCP tools appear in sessions started after 2026-12-01 |
| Europe PMC, CORE | full_text | direct | 200 | OA only; respect licenses |
| Unpaywall | full_text locator | direct | 422 | needs a real contact email parameter |
| Hugging Face Papers / Hub | discovery_only | direct; alexandria `huggingface-co` | 200 | resolve to arXiv before citing |
| alphaxiv comments | discovery_only (UGC) | firecrawl | 200 | community signal, not evidence |
| Papers with Code | discovery_only | direct | 200 | legacy; clue only |
| Vendor blogs and model catalogs | primary (vendor claim) | alexandria `ai-models/*` (`anthropic-com`, `x-ai`, `ollama-com`, `openrouter-ai`, `nature-com`) | listed | vendor statements are claims, not independent measurement |

## Coding

| Source | Role | Route | Snapshot | Note |
| --- | --- | --- | --- | --- |
| GitHub repos / issues / PRs | primary artifact | `gh`, `firecrawl_developer_search` | 200 | `gh` is logged in; code search needs authenticated `gh api` |
| Hacker News | community | direct Algolia API; `opencli hackernews` | 200 | good for adoption debates |
| Stack Overflow / Stack Exchange | community | direct API; alexandria `stackexchange-com` | 200 | check answer date against library version |
| Lobsters | community | direct | 200 | |
| dev.to | community | alexandria `dev-to` | listed | high noise |
| Library docs | primary | Context7 MCP | ok | prefer over web search for API behavior |

## Bank cards and U cards

Evidence hierarchy for this domain is in [ugc-card-evidence-policy.md](./ugc-card-evidence-policy.md). Load it before any card, fee, risk-control, or cross-border payment research.

| Source | Role | Route | Snapshot | Note |
| --- | --- | --- | --- | --- |
| Issuer / bank official notices, fee schedules, card terms | primary | firecrawl scrape | n/a | only source that can fix a fee or rule |
| Card network public rules (Visa, Mastercard) | primary | firecrawl scrape | n/a | |
| PBoC and financial regulator notices | primary | firecrawl scrape | n/a | legality and compliance boundary |
| Flyertea (飞客茶馆) | ugc | firecrawl scrape | 200 | main CN card forum |
| 什么值得买 | ugc | firecrawl scrape | 200 | promotion-heavy; discount claims need the issuer page |
| 大额信用卡论坛 | ugc | firecrawl, proxy needed | direct 000 | unreachable without proxy |
| Doctor of Credit | ugc (editorial) | direct WordPress REST | 200 | US cards; transferable method, not CN rules |
| Reddit r/CreditCards, r/churning | ugc | alexandria `scrapecreators/reddit` or `anyapi/reddit` | direct 000 | |
| FlyerTalk | ugc | firecrawl | direct 403 | |
| U card issuer sites and docs | primary (vendor claim) | firecrawl scrape | n/a | fees, KYC, limits are vendor claims |
| Telegram / crypto communities | lead only | none | n/a | rebate-driven; never evidence |
| On-chain data | verification | alexandria `defillama-com`, `mempool-space` | listed | verifies a settlement path exists, not that a card works |

## UGC platforms

| Source | Route | Snapshot | Note |
| --- | --- | --- | --- |
| Xiaohongshu | `agent-reach` + mcporter | home 200 | mcporter is not installed here and login state is unverified; unavailable until configured |
| Zhihu | firecrawl | 403 | retry with Firecrawl `interact`, or mark blocked |
| V2EX, linux.do, 1point3acres | firecrawl | 000 | network path; `opencli linux-do` is `[cookie]` |
| X / Twitter, Reddit | alexandria `scrapecreators`, `anyapi`, `x-com` | listed | paid per call; set `max` budget before bulk pulls |
| Bilibili / YouTube subtitles | `yt-dlp` (installed, 2026.11.23), `opencli bilibili subtitle` is `[cookie]` | ok | transcript = source-reported speech, not verified fact |
| WeChat articles | `read-wechat-articles` skill | n/a | |


## Known gaps to close with credentials or network changes

1. `OPENALEX_API_KEY`, `S2_API_KEY`: free keys, user must register.
2. A working proxy path for Reddit, V2EX, linux.do, 大额信用卡论坛, 1point3acres.
3. Run `scripts/research_capabilities.py` with `python3.11` (default `python3` is 3.10 and lacks `tomllib`).
4. jina webfetch returns 402 (balance); use Firecrawl scrape instead unless recharged.
5. `mcporter` and a Xiaohongshu login for the hsx channel.
