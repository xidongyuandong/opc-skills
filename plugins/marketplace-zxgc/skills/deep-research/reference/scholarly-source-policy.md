# Scholarly Source Policy

Use this policy when research involves SOTA papers, paper comparisons, innovation claims, datasets, benchmarks, publication dates, code repositories, arXiv, OpenAlex, Semantic Scholar, Crossref, ACL Anthology, OpenReview, Hugging Face Papers, or paper-search MCP surfaces.

## Source Roles

| Role | Sources | Use | Boundary |
| --- | --- | --- | --- |
| `authority` | arXiv, Crossref, ACL Anthology, OpenReview | Canonical identity, publication/submission dates, venue, DOI/arXiv/ACL/OpenReview ids, review provenance | Missing records are not negative proof. |
| `graph_enrichment` | OpenAlex, Semantic Scholar, DBLP | Citation neighborhood, related works, author/venue disambiguation, citation snapshots | Citation counts and ranks are dated prioritization signals, not paper-quality proof. |
| `full_text` | arXiv, ACL Anthology, CORE, PMC, Europe PMC | OA full text/PDF access and quote extraction | Do not bypass login, paywalls, CAPTCHA, robots, or licensing boundaries. |
| `discovery_only` | Hugging Face Papers, Papers with Code, Connected Papers, Awesome lists, public paper-skill repos, Consensus API (`scripts/consensus_search.py`) | High-recall candidates, paper-to-code/data clues, workflow ideas; Consensus adds study-type and year filters across PubMed, Semantic Scholar and arXiv | A retained paper must be resolved through an authority or graph source before supporting claims. Consensus `takeaway` is provider-generated text, not evidence |
| `manual_only` / `excluded` | RefSeek, WisPaper, MCP directory aggregators without provider authority, and Consensus consumer-UI answers or any use without the official API | Analyst convenience or tool discovery | Do not use as automated claim evidence. |

## Provider Selection

1. Use the local paper KB prior first when the topic overlaps known local paper domains. Label it as prior knowledge, not current public proof.
2. For SOTA, frontier, trends, paper comparison, or any topic whose answer can change, build a recency-first discovery queue before older backfill. Start from the newest credible papers and paper-linked artifacts, then work backward by time bucket.
3. Use installed web-data routes for public discovery. On this machine, prefer Firecrawl search/scrape/map/crawl by task shape.
4. Resolve retained paper candidates through authority sources when possible.
5. Enrich resolved papers through graph providers and full-text providers.
6. Use installed scholarly MCP adapters only after availability is verified. If unavailable, use official public APIs or record `deferred`. When a direct API is rate-limited or blocked (for example Semantic Scholar 429, OpenReview 403), use the Alexandria provider route listed in [source-registry.md](./source-registry.md) and record the route in `provider_snapshots[]`; do not claim the direct source was reached.
7. Keep discovery-only sources in `discovery_sources[]`; do not upgrade them to verified evidence without authority/graph resolution.

## Recency-First Scholarly Default

Default scholarly retrieval order is newest-first unless the user explicitly asks for history, foundations, or a fixed time window:

| Bucket | Default window | Sources to probe first | Use |
| --- | --- | --- | --- |
| `frontier_90d` | latest 90 days from runtime date | Hugging Face Papers trending/month/week/date pages, arXiv recent/month queries, OpenReview recent submissions, ACL Anthology latest proceedings, official project repos linked from those pages | Candidate discovery and frontier audit |
| `current_year` | current calendar year outside latest 90 days | arXiv, ACL/OpenReview, HF Papers query pages, Semantic Scholar/OpenAlex date-filtered results when available | Main SOTA evidence |
| `recent_18m` | previous 18 months outside current year | authority and graph providers | Stabilized recent evidence and comparisons |
| `foundational_backfill` | older than 18 months | canonical papers, surveys, benchmark definitions, widely used repos | Baselines, terminology, historical contrast |

Operational rules:

- Do not synthesize a SOTA/frontier answer until the frontier and current-year buckets have either been searched or explicitly marked unavailable, irrelevant, or permission-blocked.
- More recent papers get triage priority, not automatic authority. A very recent paper can be `discovery_only`, `partial`, or `experimental_candidate` until authority metadata, method details, and artifacts are verified.
- Older foundational papers may still support definitions, baselines, and historical comparisons, but they must not crowd out newer candidate discovery when the user asks for latest or SOTA.
- Record `retrieved_at`, `date_basis`, `recency_bucket`, and `recency_priority` for retained paper candidates when possible.
- When using Hugging Face Papers, treat it as `discovery_only`; resolve the paper through arXiv/ACL/OpenReview/DOI or graph providers before making technical claims.
- For latest/frontier reports, include a `Frontier Coverage Audit` section with newest included papers, rejected candidates, unresolved discovery-only items, date cutoff, and known source gaps.

## Identity Priority

Resolve paper identity in this order:

`DOI -> base arXiv id -> ACL Anthology id -> OpenReview forum id -> DBLP key -> OpenAlex work id -> Semantic Scholar paper id -> normalized URL`

Keep arXiv version, submitted date, updated date, citation snapshots, and provider retrieval timestamps as separate metadata fields. Do not create separate source identities for `2401.00001v1` and `2401.00001v2` unless the user explicitly asks for version-level comparison.

## Required Paper Metadata

Retained papers should capture these fields when available:

- Identity: `canonical_paper_key`, `doi`, `arxiv_id`, `arxiv_version`, `acl_id`, `openreview_forum_id`, `dblp_key`, `openalex_work_id`, `semantic_scholar_paper_id`.
- Bibliography: `title`, `authors`, `venue`, `publication_date`, `submitted_date`, `updated_date`, `year`, `publisher`, `license`.
- Research value: `innovation_claims[]`, `methods[]`, `datasets[]`, `benchmarks[]`, `evaluation_metrics[]`, `code_repositories[]`, `model_or_artifact_links[]`.
- Provenance: `canonical_metadata_source`, `discovery_sources[]`, `retrieval_query`, `retrieved_at`, `date_basis`, `recency_bucket`, `recency_priority`, `provider_snapshots[]`, `conflict_records[]`.
- Evidence state: `full_text_url`, `pdf_url`, `metadata_status`, `review_status`, `source_role`, `evidence_tier`, `limitations[]`.

Missing fields must remain missing or `partial`; do not infer datasets, dates, code repositories, or innovation claims from titles alone.

## Outer-Source Boundary

For public paper-skill and paper-search MCP seed links, recursive inspection is bounded:

| Seed group | Limit | Include | Exclude |
| --- | --- | --- | --- |
| Paper MCP repos | depth `<=5`, per seed `<=40` pages/files | README, docs, schemas, tool definitions, provider docs links | issues, discussions, binary assets, credential examples, install side effects |
| Official provider docs | depth `<=3`, per host `<=25` pages | API overview, schema/reference, rate limits, license/terms, metadata examples | account pages, pricing-only pages, SDK changelog noise |
| Paper/skill repos | depth `<=3`, per seed `<=20` pages/files | `SKILL.md`, README, workflow docs, tests/scripts | unrelated examples, generated outputs, forks |
| Discovery surfaces | depth `<=2`, per host `<=15` pages | topic pages, paper detail pages, official docs | login-only content, popularity-only pages |

Record `seed`, `url`, `depth`, `role`, `include_reason`, `exclude_reason`, and `disposition` in the research or task ledger when claiming outer-source coverage.

## Paper Comparison Contract

When a report compares papers, produce rows with:

`paper_key`, `problem`, `innovation`, `method`, `datasets_benchmarks`, `metrics`, `publication_date`, `recency_bucket`, `code_data_artifacts`, `limitations`, `evidence_status`.

`evidence_status` is one of:

- `verified`: all comparison fields are supported by source/evidence records.
- `partial`: some fields are missing.
- `conflicting`: providers disagree on material metadata.
- `metadata_only`: only bibliographic metadata is available.
- `discovery_only`: the paper has not yet been resolved beyond a discovery source.

## Conflict Handling

If providers disagree on title, date, venue, DOI, code repository, or dataset:

1. Prefer the authority source for canonical metadata.
2. Keep graph-provider values in `provider_snapshots[]`.
3. Add a `conflict_records[]` entry with fields, provider values, retrieval timestamps, and selected value.
4. Mark comparison rows `conflicting` until the conflict is resolved or explicitly bounded.
