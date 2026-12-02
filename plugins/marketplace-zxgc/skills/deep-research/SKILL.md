---
name: deep-research
description: Use when the user needs multi-source research with citation tracking, evidence persistence, and structured report generation. Triggers on "deep research", "comprehensive analysis", "research report", "compare X vs Y", "analyze trends", or "state of the art". Not for simple lookups, debugging, or questions answerable with 1-2 searches.
---

# Deep Research

## Core Purpose

Deliver citation-tracked research reports through a structured pipeline with evidence persistence, source identity management, claim-level verification, and progressive context management.

**Autonomy Principle:** Operate independently. Infer assumptions from context. Only stop for critical errors or incomprehensible queries. Surface high-materiality assumptions explicitly in the Introduction and Methodology rather than silently defaulting.

---

## Decision Tree

```
Request Analysis
+-- Simple lookup? --> STOP: Use a simple lookup route
+-- Debugging? --> STOP: Use standard tools
+-- Complex analysis needed? --> CONTINUE

Mode Selection
+-- Initial exploration --> quick (bounded initial exploration)
+-- Standard research --> standard (coverage-driven research) [DEFAULT]
+-- Critical decision --> deep (research plus adversarial review)
+-- Comprehensive review --> ultradeep (expanded evidence and adversarial review; no completion-time guarantee)
```

**Default assumptions:** Technical query = technical audience. Comparison = balanced perspective. Trend = recent 1-2 years. Scholarly/SOTA research = recency-first by default: retrieve and triage the newest credible papers and paper-linked artifacts before older background sources, then backfill foundational work only after the frontier candidate set is bounded.

## Ontology consumption at research startup

For source-grounded technical frontier, selection, implementation, tutorial or
project research, load [report-assembly.md](./reference/report-assembly.md)'s
OntologyBase route at task_start, before source collection, not only when writing.
Resolve the existing engineer-article owner under the actual Codex skill root;
Codex and Claude delegates must consume the same canonical research implementation.
Reuse its task/question/source/claim contracts and query receipts, then continue
this skill's acquisition and semantic review. Definitions are not actual evidence.

When a global Ontology update or cross-client alignment is in scope, first use
engineer-article's `scripts/audit_research_ontology.py` and its runtime handoff.
Distinguish published KB, active runtime binding and client-route checks. A failed
preflight stops dependent steps; repair the identified version or path with owner
review instead of bypassing the pin. Ordinary research without a registered global
KB uses the existing runtime route with that publication boundary stated.

Evolution marker: governance (2026-10-21).
Source evidence: current-session source-quality publication exposed a stale article
binding despite a successful global KB check.
Changed target: canonical research startup route; report assembly remains the owner
of the full handoff. Rejected broader targets: compatibility wrapper copies, new
runtime and global rules. Validation: canonical entry checker, research-chain audit
and actual article runtime queries; no client-execution or quality parity claim.

## Codex CLI Research Parity

When the user wants ChatGPT-web-level research, criticizes shallow CLI research,
or combines public evidence with private documents, load
[codex-cli-parity.md](./reference/codex-cli-parity.md) before execution.
Use the active agent as the research executor; do not mistake a scaffold or an
installed plugin for a completed research run. Verify source-specific search and
body retrieval with actual tool calls, then audit redacted capability receipts
with `scripts/research_capabilities.py audit`. Missing essential private evidence
is a visible gap, even when public search succeeds. Process new authentication
requests one at a time through the source owner and user; a provider failure may
use a tested, authorized alternative without claiming that authorization was fixed.

Enforce source boundaries after search and before adopting evidence: review the
actual and final URL, authenticated identity, target access, snapshot hash and
freshness with `scripts/research_capabilities.py guard`. A provider's domain
filter, a login-page HTTP 200, or a successful credential preflight does not
establish authorized document-body access. Never send private documents or
private search terms through public web-data providers. These checks complement
the existing question coverage, factual-support and reader-quality gates; they
do not replace semantic review. Record checkpoint progress and repair named
quality gaps until the confirmed scope is covered or authorized routes are exhausted.

For web/CLI quality comparisons, freeze the same question, source permissions,
cutoff and dimension rubric; reuse the existing three-artifact comparison gate.
An absent web report, unknown model, uncontrolled source pool, or unreviewed
dimension blocks an unconditional parity claim. Do not raise global reasoning
effort or install additional providers as a substitute for this evidence.

## Teaching-Oriented Research

When the user is researching in order to learn a topic over multiple sessions, do not stop at a conventional report. Borrow the `teach` model and package the research so it can seed a teaching workspace:

- clarify or infer the learning mission in `Introduction`;
- distinguish high-trust primary resources from secondary explainers and community wisdom;
- mark which findings are lesson-sized concepts, which are durable reference material, and which are open gaps;
- include retrieval-practice or application prompts when the user needs retention, not only awareness;
- recommend a next lesson only after claim-support verification, and state the evidence boundary for that lesson.

If a durable teaching workspace already exists, write the research output so it can update `RESOURCES.md`, `reference/`, and future `lessons/` without turning the research report itself into a course.

---

## Local Paper KB Prior

When the research question overlaps SFT, RL, AgenticRL, verifier rewards, trajectory data, benchmark transfer, or existing local paper-wiki topics, run:

```bash
paper-llm-wiki query "<research question>" --json
```

Use the result as a local paper KB prior for query planning, known papers, contradictions, and gaps. Do not treat it as a replacement for current public evidence. In the report, label it as `local paper KB prior` and keep citations/source verification separate.

---

## Benchmark selection for knowledge systems

When selecting datasets to evaluate knowledge organization, structured knowledge,
retrieval or engineering knowledge systems, load
[benchmark-selection.md](./reference/benchmark-selection.md) before ranking. Bind
the native task, corpus/query/gold/scorer availability and allowed intervention;
keep scientific fit, adoption evidence and reproducibility separate. The profile
specializes the existing research brief and controlled-transfer method.

## Scholarly / Paper Research

For an explicitly supplied paper and "how can I use it to evaluate my system",
use [fixed-paper-transfer.md](./reference/fixed-paper-transfer.md) to bound the
source version, distinguish measurement from inference, and design controlled
transfer experiments. This fixed-source request does not itself require a
frontier survey or graph-enrichment expansion; perform those only when the
question needs them. Retain the canonical evidence and writing quality gates.

Use this mode when the query asks for SOTA, paper comparison, innovation points, datasets, benchmarks, publication dates, code repositories, arXiv, OpenAlex, Semantic Scholar, Crossref, ACL Anthology, OpenReview, Hugging Face Papers, or paper-search MCP sources.

Load [scholarly-source-policy.md](./reference/scholarly-source-policy.md) before retrieval. The policy defines source roles, evidence tiers, identity priority, outer-source crawl boundaries, and the required paper comparison contract.

Operational rules:

1. Use the local paper KB prior when the topic overlaps existing local paper domains; label it as prior knowledge only.
2. Build a recency-first candidate queue before synthesis: latest 90 days, current calendar year, previous 18 months, then older foundational/backfill sources. Use today's date from the runtime, not model memory.
3. Use installed public web-data routes for discovery. On this machine, prefer Firecrawl for web search/scrape/map/crawl by task shape; include date-scoped searches such as Hugging Face Papers month/week/date pages, arXiv year/month queries, ACL/OpenReview recent pages, and official GitHub links when the topic is SOTA or frontier.
4. Resolve retained paper candidates through authority sources first: DOI/Crossref, arXiv, ACL Anthology, or OpenReview when applicable.
5. Enrich resolved papers through graph providers such as OpenAlex, Semantic Scholar, and DBLP. Treat citation counts and ranks as dated snapshots, not quality proof.
6. Keep Hugging Face Papers, Papers with Code, Connected Papers, Awesome lists, and public paper-skill repos as `discovery_only` until the paper is resolved through authority or graph sources.
7. Register paper sources with normalized metadata before synthesis. Use `source_role`, `evidence_tier`, `paper_metadata`, `publication_date/submitted_date/updated_date`, `date_basis`, `recency_bucket`, `recency_priority`, and provider provenance when available.
8. When comparing papers, include evidence-backed rows for problem, innovation, method, datasets/benchmarks, metrics, publication date, code/data artifacts, limitations, evidence status, and recency bucket.
9. If the user asks for "latest", "frontier", "SOTA", or criticizes stale research, include a `Frontier Coverage Audit`: newest included papers, newest rejected/unresolved candidates, discovery-only sources that still need authority resolution, and the exact cutoff date.

Supporting scripts:

- `python scripts/citation_manager.py register-source --json '[paper source JSON]' --dir [folder]`
- `python scripts/compare_papers.py --dir [folder] --format markdown`

---

## Dynamic public-page evidence with Interact

Use [interact-evidence.md](./reference/interact-evidence.md) when a named
evidence gap requires clicks, expansion, filtering or pagination. Keep ordinary
scrape for already readable bodies. Check the current scrape/interact/stop MCP
schemas, validate a bounded plan with `scripts/interact_evidence.py plan`, and
always stop the session in `finally`. Use code to capture exact page text,
URL, selector and page state; prompt `output` is not original source evidence.

Before adoption, run `scripts/interact_evidence.py verify` on the actual
hash-bound receipts and snapshot. Reuse the existing source guard, source IDs,
`provider_snapshots`, citation/evidence/claim pipeline and independent review.
`eligible_for_review` establishes acquisition consistency only, not factual
support, full-body reading or measured information-quality gain. Keep private
sources with their authorized owner; this route does not expand access or
install a tool interceptor or hard billing cap.

## Full-Site Effective Information Crawl

Use this mode when the user gives one in-site URL and asks to crawl or extract a website's effective information for research. Treat it as a research evidence operation, not as a raw website mirror.

If `firecrawl-recursive-site` is available, use it as the crawl owner for the discovery/extraction phase before research synthesis. This skill owns the research report, citation registration, claim verification, and synthesis; `firecrawl-recursive-site` owns bounded `map -> filter -> scrape/crawl`, crawl plans, included/excluded/failed ledgers, and coverage audit. Do not duplicate its crawl contract in prose or claim full-site coverage without its crawl plan and coverage counts.

Default route:

1. Define the crawl boundary: same page, same path, same domain, subdomains, PDFs, language, page limit, depth limit, and exclusion rules.
2. Prefer `firecrawl-recursive-site` when a seed URL, topic, and content direction are available. Otherwise prefer installed web-data tools in this order when available: Firecrawl `map` to discover URLs, targeted `scrape` for selected pages, and bounded `crawl` only when the expected page count and depth are explicit.
3. Produce a coverage ledger with discovered, included, excluded, failed, duplicate, and out-of-scope URLs.
4. Extract only effective research information: page role, claims, evidence spans, citation/source IDs, summary, contradictions, stale or missing facts, and limitations.
5. Register sources through the existing citation/evidence workflow when the output becomes a research report.
6. When the user asks for a Markdown corpus or `paper-llm-wiki` handoff, persist source-linked Markdown plus `source_manifest.jsonl`, `coverage.json`, `exclusions.jsonl`, and a paper-wiki import manifest before claiming closure.

Do not bypass robots, login, paywalls, CAPTCHA, or permission boundaries. Do not persist full raw HTML, cookies, tokens, private pages, or unrelated tracking data by default. If a crawl is partial, report the blocked ledger instead of inflating coverage claims.

For Oray/贝锐 service-center operation-guide UAT, use `scripts/full_site_effective_crawl.py` with a seed URL, explicit category boundary, dry-run/apply mode, and a project output root. The script is an example runner for bounded public documentation crawls; keep Firecrawl or another installed web-data MCP as the preferred route when the task requires dynamic rendering or fresh public-web extraction beyond the static HTML runner.

For the detailed options, output schema, and UAT checklist, read [full-site-effective-information.md](./reference/full-site-effective-information.md).

---

## Confirmed Research Contract (v4)

For existing-system improvement decisions that combine code, historical results
and future evaluation designs, use
[historical-effect-evidence.md](./reference/historical-effect-evidence.md).
Validate benefit-claim boundaries with `scripts/validate_effect_evidence.py`;
keep historical reports, reproduced results and proposed targets distinct.

Before retrieval, select `general`, `industry-survey`, `technical-decision`, or
`paper-comparison`. Use [research_brief.md](./templates/research_brief.md) to freeze
the reader's central question, decision, scope/date cutoff, question tree, essential
coverage, exclusions, source policy, deliverables, execution authorization and
quality gates. Reuse supplied material before delta-retrieval.
For industry scope read [industry-research.md](./reference/industry-research.md).

When the source requirement contains both a broad positioning and concrete
application scenarios, datasets, benchmarks, or pilots, apply a **Research
Scope Hierarchy And Query Balance Gate** before retrieval. Separate
`positioning`, reusable `capabilities`, `application_scenarios`, and `pilots`
with source refs. Bind every question and query to one of those levels and run
`scripts/validate_scope_hierarchy.py`. The query plan must cover the positioning,
capabilities, and applicable scenarios; when pilots exist, at least one queried
non-pilot scenario must survive pilot ablation. Concrete pilot vocabulary must
not silently redefine the research object. An explicit user/source override
may narrow the object, but record it in the confirmed brief rather than
inferring it from the most measurable benchmark.

Human review occurs once on the complete plan. Bind that confirmation to
`plan_version` and the plan SHA-256. After confirmation, use all capabilities
authorized by the plan and allowed by the runtime to retrieve, recover, triangulate,
analyze, write, verify and package without another confirmation gate. Evidence may
refine the question tree and route selection within the frozen scope; it may not
change the confirmed object, source permissions, deliverables or quality gates.
Platform-enforced safety boundaries still apply.

Coverage and evidence determine readiness, not elapsed time, search/source count,
or chapter length. If all authorized routes are exhausted with essential gaps,
deliver `partial` with the decision consequence of each gap instead of asking for
execution-stage input. Delegate independent evidence questions when agents are
available and authorized; each assignment carries scope, source/locator, mechanism,
comparable metrics, counterevidence and unresolved gaps. One synthesis
owner defines the shared terminology, thesis, section dependencies and final
outline. Do not concatenate independently written chapters.

Explain each material route through input → representation/state → operation →
output → failure conditions → applicability. Numeric comparisons must identify
metric, unit, denominator/sample, dataset/workload, baseline, date/version,
environment and source locator; missing context means not comparable, not zero.
Separate observed data, source-reported results, derived calculations and proposed
targets. Market share or ROI gaps remain gaps; do not invent precision.

Write the body and cross-section synthesis before the executive summary.
Recommendations must follow from evidence and name prerequisites, cost drivers,
risks, evaluation measures and reversal conditions. Keep audit/producer logs out
of the reader narrative. Use article writing/evaluation owners when available;
structural lint cannot certify semantic quality.

### Full rerun and supplied-source contract

When asked to regenerate a report from its original requirements, reconstruct
the complete requirement and feedback scope before retrieval. A short rewrite
of the old report is not a rerun. Do not inherit an earlier word cap, ban on new
sources, or reduced source pack unless the current user preserves it. Freeze a
supplied-source ledger (including relevant linked resources), marking each item
used, duplicate, out-of-scope, blocked or unresolved with a reason and locator.
Authenticate private sources through their owner; do not send them to public
retrieval or infer support from a successful login page.

For explicit old/new/exemplar comparisons only, freeze the module universe,
applicability and rubric before scoring, then bind all three finished artifacts
by version and SHA-256. Explain each module's change, actual implementation
means, evidence and residual gap. Any applicable module that is worse, missing,
not comparable or unproven blocks an unconditional no-worse claim, even when
aggregate scores pass. Artifact comparisons do not establish causal skill
improvement or statistical generalization. See the comparison contract in
[quality-gates.md](./reference/quality-gates.md).

When the task is to validate whether this skill itself improves research
quality, classify the evidence before making an effectiveness claim:

- deterministic fixtures and scenario replay establish control-plane behavior;
- a frozen same-topic holdout comparison can establish directional improvement
  for that artifact only;
- causal or cross-domain claims require multiple predeclared topics, an
  independently scored or blinded protocol, and reproducible variance/error
  reporting.

Freeze the question, baseline procedure, report shape, rubric and baseline hash
before the v4 quality-gap loop. Report every applicable gate separately and
block an unconditional improvement claim on any regression or unproven gate.
Record writer/reviewer exposure and source-pool differences. Keep citation
locator correctness separate from fetch availability: a current verified
locator may coexist with a provider-specific anti-bot or transport failure.

When a reader evaluates a delivered report, preserve the feedback's exact
scope and artifact identity. Reader value, factual support, requirement
coverage and publication state are separate judgments, not one average score.
For a praised report's next revision, use the reader-value baseline in
[report-assembly.md](./reference/report-assembly.md) and the scoped-feedback
gate in [quality-gates.md](./reference/quality-gates.md).

### Cross-window research topic handoff

When research feeds a reader-facing document and the source material spans a
multi-turn investigation, runtime diagnosis, inherited feedback, or a claim of
comprehensive/session-wide coverage, produce a **Research Topic Coverage
Contract** for the writing owner. Freeze a topic denominator rather than using
source count or report headings as a proxy. Each row records a stable topic id,
title, source refs, reader relevance, and reason. Include findings discovered
after the initial report, especially corrections, contradictions, operational
failures, and recovery branches. For session-wide work, bind the raw rollout
SHA, direct-human-input count, and compact count.

The research owner supplies the topic universe and evidence refs. The writing
owner assigns final `reader_disposition`, `coverage_status`, and article
anchors, then validates the contract with the `engineer-article` validator.
Research completion does not imply reader-document coverage. If the source
denominator changes after drafting, invalidate the handoff and rebuild it
before a comprehensive publication claim.

## Workflow Overview

### Entity counts and supplied-source reading audits

When a survey counts explorations, papers, product families or companies, or a
task requires reading a supplied source list, load
[survey-audits.md](./reference/survey-audits.md). Use its read-only
`scripts/audit_research_inputs.py` checks before reporting those counts or
full-body coverage. Keep classification review separate from arithmetic, and
reading coverage separate from availability and factual support. This mode is
not required for ordinary research without those claims.

For paper/blog landscapes, metric surveys, or any request framed as `Top N`,
`最常用`, `最权威`, `全量`, `穷举`, or source expansion, also apply the
**Research Evidence Funnel Contract** in
[research-evidence-funnel.md](./reference/research-evidence-funnel.md). Keep
these stages distinct and auditable: discovery result, canonical candidate,
eligibility review, body availability, actual reading scope, metric/protocol
adoption, and independent study-family review. A URL count, search-hit count,
download/hash receipt, or readable body is not evidence that a source adopted
the target metric or protocol.

Freeze the denominator and deduplication unit before reporting a number.
Report article/source count, canonical candidate count, independent study-family
count, and metric-family claim count separately. Query and pagination coverage
must be `complete`, `partial`, or `unknown`; never sum overlapping query totals.
Global adoption or authority claims require a defined census universe. When no
census exists, report a bounded project recommendation and the unresolved
candidate count instead.

Record the evaluated object, exact metric/protocol variant, and execution mode
for every adoption claim. Do not merge the same metric name across retrieval,
generation, answer, trajectory, or task-level objects. A single final answer
does not prove a single retrieval, model call, or tool-call budget. Scoped
section reading must remain `partial`; it is not full-body or full-metric
inventory coverage.

When a public WeChat source fails through a generic reader, route recovery to
`read-wechat-articles` and consume its research handoff. Keep originality,
first-public date, body completeness, image coverage, retry state, and remaining
gaps explicit. Successful extraction restores readable evidence only; it does
not automatically establish source eligibility, independence, or metric
adoption.

For a supplied repository shortlist or inherited feedback, also use the
independent selection-coverage contract in that reference. Reading a seed does
not prove it appears in the comparison; a sufficient candidate count cannot
replace required-seed and feedback coverage.

| Phase | Name | Quick | Std | Deep | Ultra |
|-------|------|-------|-----|------|-------|
| 1 | SCOPE | Y | Y | Y | Y |
| 2 | PLAN | - | Y | Y | Y |
| 3 | RETRIEVE | Y | Y | Y | Y |
| 4 | TRIANGULATE | - | Y | Y | Y |
| 4.5 | OUTLINE REFINEMENT | - | Y | Y | Y |
| 5 | SYNTHESIZE | - | Y | Y | Y |
| 6 | CRITIQUE | - | - | Y | Y |
| 7 | REFINE | - | - | Y | Y |
| 8 | PACKAGE | Y | Y | Y | Y |

**Note:** Phases 3-5 operate as an evidence loop per section (retrieve → evidence store → refine outline → draft → verify claims → delta-retrieve if needed), not as strict sequential gates.

---

## Execution

**On invocation, load relevant reference files:**

1. **Phase 1-7:** Load [methodology.md](./reference/methodology.md) for detailed phase instructions
2. **Phase 8 (Report):** Load [report-assembly.md](./reference/report-assembly.md) for progressive generation
3. **HTML/PDF output:** Load [html-generation.md](./reference/html-generation.md) only when rendered outputs are requested or necessary
4. **Quality checks:** Load [quality-gates.md](./reference/quality-gates.md)
5. **Long reports (>18K words):** Load [continuation.md](./reference/continuation.md)
6. **Scholarly/paper research:** Load [scholarly-source-policy.md](./reference/scholarly-source-policy.md) when the query needs paper metadata, paper comparison, datasets, publication dates, source-role policy, or paper-search MCP analysis
7. **Source routing (AI, papers, coding, cards, UGC):** Load [source-registry.md](./reference/source-registry.md) at source collection to choose routes and fallbacks (direct, Alexandria, public opencli, Firecrawl); re-probe a source before relying on its snapshot status
8. **Forum/social/video content or bank/credit/virtual/U-card topics:** Load [ugc-card-evidence-policy.md](./reference/ugc-card-evidence-policy.md) for the G1-G5 evidence grades, referral exclusion, and card-claim report elements

**Templates:**
- Report structure: [report_template.md](./templates/report_template.md)
- HTML styling: [mckinsey_report_template.html](./templates/mckinsey_report_template.html)

**Scripts:**
- `python scripts/research_run_control.py init|event|checkpoint|resume|assess ...`
- `python scripts/validate_scope_hierarchy.py --contract [scope-hierarchy.json]`
- `python scripts/revision_graph.py <revision_graph.json> --plan-rebuild`
- `python scripts/validate_report.py --report [path]`
- `python scripts/validate_report.py --report [path] --profile [profile] --section-map [map.json]`
- `python scripts/verify_citations.py --report [path]`
- `python scripts/md_to_html.py [markdown_path]`

---

## Output Contract

**Reader-facing coverage, adapted to profile and language:**
- Central question, scope, audience and concise answer (summary written last).
- A question-driven analysis with mechanisms, comparable evidence and synthesis.
- Counterevidence, limitations, and actionable conclusions appropriate to the task.
- Traceable sources; inline Markdown links or numbered citations are both valid.
- Industry surveys cover the applicable landscape dimensions; decision reports
  need alternatives and decision criteria, not a forced thirteen-chapter survey.
- A table of contents when the report is long enough to need navigation.

**Output location precedence:**
1. If the user specifies an output path, write the report there.
2. If the research is based on a requirement file named `[requirement].md`, write the primary Markdown report next to that file as `[requirement].deepresearch.md`.
3. If the research belongs to an existing repository or cumulative task with an established artifact root, inspect the relevant task ledger and sibling outputs first, then reuse that convention (for example, `<repo-root>/output/skills/<task-or-version>/`).
4. Otherwise, write to `~/Documents/[Topic]_Research_[YYYYMMDD]/`.

**Default output files:**
- Requirement-file research: write only the primary Markdown report `[requirement].deepresearch.md` by default.
- General-topic research: Markdown is the primary source of truth.
- When the **Cross-window research topic handoff** applies, also write
  `research-topic-coverage.json` as a required validation sidecar. It is not an
  optional convenience artifact: the research owner must freeze stable topic
  ids, source refs, reader relevance and reasons before the writer starts.
  The writer then completes reader dispositions, coverage status and final
  article anchors and runs the `engineer-article` validator. A Markdown-only
  research report is `partial` for this handoff even when its citations pass.
- Do not create companion JSONL, manifest, HTML, PDF, or artifact directories unless the user explicitly requests them or they are necessary for validation/continuation.

**Optional support artifacts (only when necessary):**
- `sources.jsonl` — stable source registry with canonical IDs
- `evidence.jsonl` — append-only evidence store with quotes and locators
- `claims.jsonl` — atomic claim ledger with support status
- `run_manifest.json` — query, mode, assumptions, provider config
- HTML/PDF renderings

**Teaching handoff (when learning is the user's goal):**
- Learning Mission
- Trusted Resource Shortlist
- Lesson-Sized Concepts
- Reference Artifact Candidates
- Retrieval Practice Prompts
- Evidence Boundaries And Open Gaps

When this handoff applies, include these labels as explicit Markdown section headings or bold labels. Do not merge `Trusted Resource Shortlist` into a generic resources row; the grader and downstream teaching workspace need a distinct list of trusted sources, source categories, or source-selection criteria.

**Quality standards:**
- Cite material factual claims at the point of use. Source independence and
  direct support matter more than a minimum count.
- Keep sources/evidence/claims sidecars when needed for strict validation or
  continuation; they are required for a claim of machine-checked evidence closure.
- Run citation validation and claim verification; inspect actual evidence.
  Lexical similarity only nominates candidates and never establishes entailment.
- Extract and check whole-report coverage before support verification. Chinese
  short sentences, lists, table rows, preambles and code are not silently exempt.
  `check_claim_coverage.py --strict --require-semantic-review` requires an
  attributed whole-report review; machine span coverage alone is insufficient.
- `verify_claim_support.py --strict` rejects factual `needs_review`, `partial`,
  `unverified` and `unsupported`. A `supported` result requires an attributable
  `semantic_review` bound to current claim/evidence hashes. Numeric/direction
  conflicts cannot be overridden by a review receipt. This is an audit assertion,
  not authenticated reviewer identity or an automatic semantic proof.
- `validate_report.py --report PATH --profile PROFILE` performs structural lint.
  Reader-specific headings can use a hash-bound `--section-map` instead of
  renaming useful headings to generic labels; see quality-gates for its schema.
  Final semantic gating additionally uses `--review REVIEW.json
  --require-semantic-review`; the review binds `report_sha256`, `profile`,
  `reviewer`, `evidence` and `status` to the actual report.
- No placeholders, invented evidence, unsupported central conclusions or
  incomparable numeric rankings. Continue targeted evidence and writing repairs
  while a plan-authorized path can address a named quality gap; renew every
  invalidated check. When all authorized paths are exhausted, report remaining
  issues honestly as `partial`.
- `research_engine.py` is an instruction scaffold, not a search/writing executor.
  `instructions_displayed` is not research complete. Missing report or semantic
  review is `partial`, never a verified delivery.

Evolution marker: task091401 cross-window topic handoff correction (2026-09-17).
Source evidence: planned Sub2API research and later retry feedback reached the
reader document, but a later image-generation 503 diagnosis was omitted until
the user challenged full-session coverage. Changed target: the canonical
research skill's cross-window handoff and output contract. Corrected guidance:
research-to-document work freezes a topic denominator, includes post-report
operational findings, and transfers it to `engineer-article` for anchor
validation. Rejected broader target: source-count and citation validators,
because they cannot prove that every reader-relevant topic entered the article.

Evolution marker: correction (2026-09-17 Google OKF research/article handoff).
Source evidence: the OKF research contained the necessary topic universe and
source roles, but no machine-readable topic handoff was retained before article
drafting; it had to be reconstructed retrospectively after the user challenged
the reflection.
Changed target: this output contract and the canonical entrypoint checker.
Why this target: `deep-research` owns freezing the research topic denominator
before `engineer-article` assigns reader dispositions and anchors.
Rejected broader targets: a new research skill, global `AGENTS.md`, and source
count rules because the defect is a missing owner handoff artifact, not missing
research capability or insufficient URL volume.
Validation: canonical entrypoint checker requires the handoff markers;
`engineer-article/validate_research_topic_coverage.py` remains the final
publication-time denominator and anchor validator.

Evolution marker: task091005 research evidence funnel correction (2026-09-17).
Source evidence: a knowledge-base evaluation survey expanded from 35 supplied
paper/blog links to a much larger candidate pool, but source counts, readable
bodies, independent study families, metric-family evidence, and current-project
metric choices answered different questions. Monthly discovery slices were
partially covered and overlapping queries could not support a global Top-N
claim. Changed target: this research owner, its survey-audit reference, and the
entrypoint checker. Corrected guidance: freeze denominator and dedup unit,
preserve every evidence-funnel stage, distinguish scoped reading from full-body
reading, bind adoption to object/variant/execution mode, and hand failed WeChat
reads to their source owner. Rejected broader targets: global AGENTS rules, a
new research skill, and code-execution policy; the gap belongs to evidence
synthesis before document generation. Validation: entrypoint checker, survey
audit tests, and quick skill validation.
