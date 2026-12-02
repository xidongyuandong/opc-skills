# Deep Research Methodology: 8-Phase Pipeline

## Overview

This document contains the detailed methodology for conducting deep research. The 8 phases represent a comprehensive approach to gathering, verifying, and synthesizing information from multiple sources.

The governing sequence is central question → question tree → evidence coverage →
unified outline → mechanisms and comparable measurements → unified writing →
summary written last. Phases are an evidence loop, not proof that research has
finished. Use [research_brief.md](../templates/research_brief.md) to record the
reader, decision, object, scope, cutoff, profile, source policy, execution
authorization and quality gates before work. Human review confirms this complete
plan once; execution then proceeds autonomously within the frozen contract.
The agent executes research; `research_engine.py` only displays instructions and
saves scaffold state (`instructions_displayed`). It does not generate a report.

---

## Phase 1: SCOPE - Research Framing

**Objective:** Define research boundaries and success criteria

**Activities:**
1. Decompose the question into core components
2. Identify stakeholder perspectives
3. Define scope boundaries (what's in/out)
4. Establish success criteria
5. List key assumptions to validate

### Industry Technology Best-Practice Coverage Gate

When the request asks for industry or comprehensive technical best practices,
do not let the available vendor/framework taxonomy become the report outline.
Before retrieval, apply M01–M13 in [industry-research.md](industry-research.md)
and build a reader-decision coverage matrix. These architecture-focused groups
supplement that matrix:

1. architecture and topology patterns;
2. application scenarios, task shapes, and non-use boundaries;
3. production platform planes and operational constraints;
4. implementation, collaboration, and governance practices;
5. evaluation metrics, cost, risk, failure modes, and counterevidence.

For each dimension record `reader_decision`, `search_angles`, `retained_evidence`,
`planned_section`, `question_id`, `contribution_to_central_answer`, and
`status=covered|gap|deferred|not_applicable`. A dimension may
be `not_applicable` only with a reason tied to the user's scope; silence is not
an acceptable disposition. Search queries and the draft outline must be traced
back to this matrix. For architecture rows, compare topology, control flow,
state ownership, fit, constraints, and failure modes. For scenario rows, compare
task structure, recommended architecture, roles, artifacts, acceptance metrics,
and non-use boundaries.

**Ultrathink Application:** Use extended reasoning to explore multiple framings of the question before committing to scope.

**Output:** Structured scope document with research boundaries

For a requested rerun, start from the original task, its relevant feedback and
linked source inventory, not only a previous generated report. Classify each
supplied source and relevant outgoing link as used, duplicate, out-of-scope,
blocked or unresolved. Record access identity, retrieval date, version and
snapshot hash when available. A source that is downloaded but not interpreted
is not semantic coverage. Recover omitted research questions before drafting;
do not preserve stale short-rewrite limits without current authorization.
Keep private acquisition with the authenticated source owner and public
retrieval with the public evidence lane.

Select `general`, `industry-survey`, `technical-decision` or `paper-comparison`
by reader need. Industry surveys assess every M01–M13 row; other profiles record
why a row is not applicable rather than adding irrelevant chapters. A directory
of tools or vendors is not an answer to the central question.

---

## Phase 2: PLAN - Strategy Formulation

**Objective:** Create an intelligent research roadmap

**Activities:**
1. Identify primary and secondary sources
2. Map knowledge dependencies (what must be understood first)
3. Create search query strategy with variants
4. Plan triangulation approach
5. Identify dependencies and authorized fallback routes
6. Define quality gates
7. For scholarly/SOTA work, create a recency-first search plan before broader backfill: `frontier_90d -> current_year -> recent_18m -> foundational_backfill`.

Freeze `plan_version`, source permissions, allowed capabilities, deliverables and
the seven quality gates in the brief. Every query must target a named evidence
gap. After plan confirmation, do not ask for execution-stage input: automatically
choose another authorized route, refine the question tree within scope, repair
the evidence/report, and renew invalidated checks. Finish only when applicable
quality gates pass. If every authorized route is exhausted with a critical gap,
emit `partial` with the missing evidence and its consequence. Do not silently
expand scope or acquire new permissions.

**Graph-of-Thoughts:** Branch into multiple potential research paths, then converge on optimal strategy.

**Output:** Research plan with prioritized investigation paths

---

## Phase 3: RETRIEVE - Parallel Information Gathering

**Objective:** Systematically collect information from multiple sources using parallel execution for maximum speed

Batch independent searches when the runtime supports it. Keep dependent follow-ups
sequential; delegate evidence lanes only when authorized by the confirmed plan.

### Query Decomposition Strategy

Before launching searches, map relevant independent angles to the question tree:

1. **Frontier developments (date-filtered)** - Newest credible papers and paper-linked artifacts first: latest 90 days, current year, then previous 18 months (use current date from Step 0)
2. **Academic authority resolution** - arXiv/ACL/OpenReview/DOI/Crossref identity, dates, versions, venues, PDFs
3. **Core topic (semantic search)** - Meaning-based exploration of main concept after frontier candidates are bounded
4. **Technical details (keyword search)** - Specific terms, APIs, implementations
5. **Alternative perspectives (comparison)** - Competing approaches, criticisms
6. **Statistical/data sources** - Quantitative evidence, metrics, benchmarks
7. **Industry analysis** - Commercial applications, market trends
8. **Critical analysis/limitations** - Known problems, failure modes, edge cases

### Parallel Execution Protocol

**Step 0: Get the current date**

Before ANY searches, retrieve today's date using Bash: `date +%Y-%m-%d`
Use the returned year for all date-filtered queries and recency checks. Do NOT assume a year from training data.

**Step 1: Build the recency-first retrieval queue for scholarly/SOTA tasks**

When the query asks for SOTA, latest papers, frontier methods, trends, benchmarks, publication dates, code repositories, arXiv, OpenReview, ACL Anthology, or Hugging Face Papers:

1. Search the newest buckets first:
   - `frontier_90d`: latest 90 days from Step 0
   - `current_year`: current calendar year outside the latest 90 days
   - `recent_18m`: previous 18 months outside current year
   - `foundational_backfill`: older canonical sources only after current buckets are bounded
2. Include discovery surfaces designed for recency: Hugging Face Papers trending/month/week/date pages, date-scoped arXiv queries, ACL/OpenReview recent pages, and official GitHub links surfaced by those entries.
3. Register retained papers with `publication_date` or `submitted_date`, `updated_date` when available, `date_basis`, `recency_bucket`, `recency_priority`, and `retrieved_at`.
4. Treat a new paper as higher triage priority, not higher truth. Keep it as `discovery_only` or `partial` until authority metadata and source evidence are verified.
5. If a frontier bucket cannot be searched, record the exact reason in the methodology and `Frontier Coverage Audit`.

**Step 2: Launch retrieval through installed routes**

**CRITICAL: Use the route that is actually available in the current runtime.**

**Primary public-web route: installed web-data tools**
- On this machine, prefer Firecrawl for open web search, source-page scrape, URL map, and bounded crawl by task shape.
- Use search for open-ended discovery, scrape for known pages, map/filter/scrape or bounded crawl for known-site coverage.
- For a named public-page gap requiring stateful clicks, expansion, filtering or pagination, load [interact-evidence.md](interact-evidence.md). Validate the plan before interaction, extract original page text, always stop in `finally`, then verify the acquisition receipt before the existing evidence/claim pipeline. Keep direct scrape for readable bodies; Interact's prompt answer is not source evidence.
- Submit Firecrawl search feedback after using search results when the tool returns a search id.
- If the installed web-data route is unavailable or outside the source boundary, record the exact fallback reason.

**Scholarly route: authority first, graph second, full text third**
- Load `scholarly-source-policy.md` for paper research.
- Resolve retained papers through authority sources when possible: DOI/Crossref, arXiv, ACL Anthology, OpenReview.
- Enrich resolved papers through graph providers such as OpenAlex, Semantic Scholar, and DBLP.
- Use full-text providers such as arXiv, ACL Anthology, CORE, PMC, or Europe PMC only within open-access and permission boundaries.
- Treat Hugging Face Papers, Papers with Code, Connected Papers, Awesome lists, and public paper-skill repos as discovery-only until a paper is resolved through authority or graph sources.
- For SOTA/frontier research, do not let citation count or older survey popularity override the newest-bucket search order; use older sources for backfill, definitions, and baselines.

**Optional provider adapters**
- Use installed scholarly MCP adapters only after availability is verified in the current session.
- If an adapter is unavailable, use official public API/docs when suitable or record `deferred`.
- Do not install MCP servers, add credentials, or mutate config during research unless the user explicitly confirms that action.

**Step 3: Optional parallel deep dives**

Use parallel agents only when the runtime explicitly supports them and the lane is read-only, bounded, and independent. Otherwise, perform targeted local reads, installed MCP calls, or source-specific API queries in the main run.

Useful read-only deep-dive lanes:
- Academic paper metadata and full-text extraction
- Documentation deep dives for official provider APIs
- Repository analysis for public MCP/skill workflow ideas
- Specialized domain research with structured evidence output

**Structured output format:** Require every deep-dive lane to return structured evidence, not free text:
```json
{"question_id": "Q1", "finding": "specific claim text", "evidence_quote": "exact quote from source", "source_url": "https://...", "source_title": "...", "locator": "section/page", "contradictions": [], "gaps": [], "scope_limits": "conditions of applicability"}
```
Lanes return evidence and gaps, not independently styled final chapters. One
writer integrates them against the central question and common terminology.

**Evidence persistence (v3.0):** After each retrieval batch, persist evidence immediately:
```bash
# Register the source first (returns stable source_id)
python scripts/citation_manager.py register-source --json '{"raw_url": "...", "title": "...", "source_role": "authority", "paper_metadata": {"canonical_paper_key": "arxiv:2305.14251"}}' --dir [folder]

# Then persist each evidence span from that source
python scripts/evidence_store.py add --json '{"source_id": "...", "quote": "exact text", "evidence_type": "direct_quote", "locator": "page 5"}' --dir [folder]
```
Evidence must not live only in model context — it must be persisted to `evidence.jsonl` before synthesis begins. This ensures continuation agents and claim-support verification can access the full evidence trail.

**Example execution (Firecrawl plus scholarly authority resolution):**
```
- Firecrawl search: "quantum error correction 2026 arxiv benchmark dataset code"
- Firecrawl search: "site:arxiv.org quantum error correction 2026"
- Resolve retained arXiv ids through arXiv pages/API.
- Enrich resolved papers through OpenAlex or Semantic Scholar when available.
- Register each retained paper with source_role, evidence_tier, paper_metadata, and provider snapshots.
```

**Example paper comparison export:**
```
python scripts/compare_papers.py --dir [folder] --format markdown
```

**Step 4: Collect and organize results**

As results arrive:
1. Extract key passages with source metadata (title, URL, date, credibility)
2. Track information gaps that emerge
3. Follow promising tangents with additional targeted searches
4. Maintain source diversity (mix academic, industry, news, technical docs)
5. Review essential coverage and quality-gate gaps (see Coverage-Based Completion Decision)
6. For paper research, sort candidate and comparison rows newest-first by `publication_date`, then `submitted_date`, then `updated_date`; undated papers go last unless they are foundational backfill.

### Quality-Based Completion Decision

After each evidence pass, update the brief's question/evidence ledger and quality checks.
Proceed to synthesis when evidence supports each essential answer at the
declared depth and important competing explanations have been checked. Source
count and credibility scores are diagnostics, not semantic acceptance gates.
When a named gap remains, automatically select the next plan-authorized search,
triangulation, analysis, rewrite or verification action. If every applicable
route fails, package a scoped `partial` result and explain which conclusion cannot
be supported. Mode changes planned depth, never the meaning of `supported`.

**Scholarly/SOTA extra gate:**
- Proceed only after the newest applicable recency buckets have been searched or explicitly marked unavailable/out-of-scope.
- A report that uses older surveys or classic papers before probing latest 90-day/current-year discovery surfaces must label itself `historical_or_foundational`, not `latest` or `SOTA`.
- Keep unresolved frontier candidates in the gap ledger instead of silently excluding them.

Do not leave background searches running after a stop decision. Integrate
already-returned evidence before deciding whether it changes the conclusion.

### Quality Standards

**Source diversity requirements:**
- Select source types appropriate to each question; record missing perspectives
- Temporal diversity (mix of recent 12-18 months + foundational older sources)
- Perspective diversity (proponents + critics + neutral analysis)
- Geographic diversity (not just US sources)

**Credibility tracking:**
- Score each source 0-100 using source_evaluator.py
- Flag low-credibility sources (<40) for additional verification
- Prioritize high-credibility sources (>80) for core claims

**Techniques:**
- Use installed web-data routes first; on this machine prefer Firecrawl for public web evidence.
- Use official scholarly sources and verified MCP adapters for paper metadata and citation graph enrichment.
- Use direct source-page extraction for deep dives into specific sources.
- Use semantic search providers only when configured and recorded in the run manifest.
- Use Grep/Read for local documentation
- Execute code for computational analysis (when needed)
- Use parallel retrieval lanes only when supported, read-only, bounded, and safe.

**Output:** Organized information repository with source tracking, credibility scores, and coverage map

---

## Phase 4: TRIANGULATE - Cross-Reference Verification

**Objective:** Validate information across multiple independent sources

**Activities:**
1. Identify claims requiring verification
2. Cross-reference facts against relevant independent sources and primary evidence
3. Flag contradictions or uncertainties
4. Assess source credibility
5. Note consensus vs. debate areas
6. Document verification status per claim

**Quality Standards:**
- Independence, methods and applicability matter more than source count
- Flag single-source findings and their limits; primary measurements may support
  narrowly scoped facts without three derivative citations
- Note recency of information
- Identify potential biases

**Output:** Verified fact base with confidence levels

For numerical findings record metric definition, value/range, unit, baseline,
denominator/sample, date/version, test conditions, source locator, evidence type,
comparability and limitations. Align these fields before ranking alternatives.
Different datasets, hardware, task mixes or baselines mean `not_comparable`
unless a defensible transformation is shown. Distinguish percentage points from
relative change; do not infer market share from selected vendor examples or
invent ROI for completeness. Use a gap, qualified range or explicitly measurable
hypothesis when data are absent.

Persist claims and evidence before running `verify_claim_support.py verify
--dir <artifact_dir> --strict`. `needs_review`, `partial` and `unsupported`
factual claims all fail strict delivery. Lexical matching is a screening tool;
even exact textual matches need attributed, hash-bound semantic review. See
[quality-gates.md](quality-gates.md) for provenance and delivery rules.

---

## Phase 4.5: OUTLINE REFINEMENT - Dynamic Evolution (WebWeaver 2025)

**Objective:** Adapt research direction based on evidence discovered

**Problem Solved:** Prevents "locked-in" research when evidence points to different conclusions or uncovers more important angles than initially planned.

**When to Execute:**
- **Standard/Deep/UltraDeep modes only** (Quick mode skips this)
- After Phase 4 (TRIANGULATE) completes
- Before Phase 5 (SYNTHESIZE)

**Activities:**

1. **Review Initial Scope vs. Actual Findings**
   - Compare Phase 1 scope with Phase 3-4 discoveries
   - Identify unexpected patterns or contradictions
   - Note underexplored angles that emerged as critical
   - Flag overexplored areas that proved less important

2. **Evaluate Outline Adaptation Need**

   **Signals for adaptation (ANY triggers refinement):**
   - Major findings contradict initial assumptions
   - Evidence reveals more important angle than originally scoped
   - Critical subtopic emerged that wasn't in original plan
   - Original research question was too broad/narrow based on evidence
   - Sources consistently discuss aspects not in initial outline

   **Signals to keep current outline:**
   - Evidence aligns with initial scope
   - All key angles adequately covered
   - No major gaps or surprises

3. **Refine Outline (if needed)**

   **Update structure to reflect evidence:**
   - Add sections for unexpected but important findings
   - Demote/remove sections with insufficient evidence
   - Reorder sections based on evidence strength and importance
   - Adjust scope boundaries based on what's actually discoverable

   **Example adaptation:**
   ```
   Original outline:
   1. Introduction
   2. Technical Architecture
   3. Performance Benchmarks
   4. Conclusion

   Refined after Phase 4 (evidence revealed security as critical):
   1. Introduction
   2. Technical Architecture
   3. **Security Vulnerabilities (NEW - major finding)**
   4. Performance Benchmarks (demoted - less critical than expected)
   5. **Real-World Failure Modes (NEW - pattern emerged)**
   6. Synthesis & Recommendations
   ```

4. **Targeted Gap Filling (if major gaps found)**

   If outline refinement reveals critical knowledge gaps:
   - Launch targeted queries for the named gap
   - Retrieve only what the gap requires (do not restart unrelated work)
   - Preserve the confirmed scope and source policy
   - Update triangulation for new evidence only

5. **Document Adaptation Rationale**

   Record in the internal research brief (not the reader argument):
   - What changed in outline
   - Why it changed (evidence-driven reasons)
   - What additional research was conducted (if any)

**Quality Standards:**
- Adaptation must be evidence-driven (cite specific sources that prompted change)
- Explain material outline changes against the original central question
- Retain original research question core (don't drift into different topic entirely)
- New sections must have supporting evidence already gathered

**Output:** Refined outline that accurately reflects evidence landscape, ready for synthesis

**Anti-Pattern Warning:**
- ❌ DON'T adapt outline based on speculation or "what would be interesting"
- ❌ DON'T add sections without supporting evidence already in hand
- ❌ DON'T completely abandon original research question
- ✅ DO adapt when evidence clearly indicates better structure
- ✅ DO document rationale for changes
- ✅ DO stay within original topic scope

---

## Phase 5: SYNTHESIZE - Deep Analysis

**Objective:** Connect insights and generate novel understanding

**Activities:**
1. Identify patterns across sources
2. Map relationships between concepts
3. Generate insights beyond source material
4. Create conceptual frameworks
5. Build argument structures
6. Develop evidence hierarchies

For each section state the sub-question, supported finding, mechanism, comparison,
boundary and contribution to the overall answer. Explain causal steps and failure
conditions rather than listing capabilities. Reconcile shared terms, assumptions
and contradictory numbers before writing; preserve unresolved alternatives.

**Ultrathink Integration:** Use extended reasoning to explore non-obvious connections and second-order implications.

**Output:** Synthesized understanding with insight generation

---

## Phase 6: CRITIQUE - Quality Assurance

**Objective:** Rigorously evaluate research quality

**Activities:**
1. Review for logical consistency
2. Check citation completeness
3. Identify gaps or weaknesses
4. Assess balance and objectivity
5. Verify claims against sources
6. Test alternative interpretations

**Red Team Questions:**
- What's missing?
- What could be wrong?
- What alternative explanations exist?
- What biases might be present?
- What counterfactuals should be considered?

**Persona-Based Critique (Deep/UltraDeep only):**
Simulate 2-3 specific critic personas relevant to the topic:
- "Skeptical Practitioner" — Would someone doing this daily trust these findings?
- "Adversarial Reviewer" — What would a peer reviewer reject?
- "Implementation Engineer" — Can these recommendations actually be executed?

**Critical Gap Loop-Back:**
If critique identifies a critical knowledge gap, return to Phase 3 with targeted
delta-queries, triangulation or analysis. Continue while a plan-authorized action
can address a named failure, renewing invalidated checks after every relevant
change. If all authorized routes are exhausted, record `partial` or `fail` and
the concrete gap without requesting execution-stage confirmation.

**Output:** Critique report with improvement recommendations

---

## Phase 7: REFINE - Iterative Improvement

**Objective:** Address gaps and strengthen weak areas

**Activities:**
1. Conduct additional research for gaps
2. Strengthen weak arguments
3. Add missing perspectives
4. Resolve contradictions
5. Enhance clarity
6. Verify revised content

**Output:** Strengthened research with addressed deficiencies

---

## Phase 8: PACKAGE - Report Generation

**Objective:** Deliver professional, actionable research

**Activities:**
1. Structure report with clear hierarchy
2. Develop detailed sections from the unified outline
3. Write the executive summary last, then place it first in the report
4. Create visualizations (tables, diagrams)
5. Compile full bibliography
6. Record methods in a sidecar; include a reader appendix only when relevant

**Output:** Reader-facing report with verified citations and explicit evidence
boundaries; completion requires both structural and semantic acceptance. Keep
claim IDs, scoring, run ledgers and validator logs in validation sidecars, not in
the reader's argument. Use the assembly and quality-gate references for packaging.

---

## Advanced Features

### Graph-of-Thoughts Reasoning

Rather than linear thinking, branch into multiple reasoning paths:
- Explore alternative framings in parallel
- Pursue tangential leads that might be relevant
- Merge insights from different branches
- Backtrack and revise as new information emerges

### Parallel Agent Deployment

Use parallel retrieval lanes only when the runtime supports safe, read-only delegation for:
- Parallel source retrieval
- Independent verification paths
- Competing hypothesis evaluation
- Specialized domain analysis

Known-site recursive collection belongs to `firecrawl-recursive-site`: require
its host/path/depth/page limits and included/excluded/failed ledger before any
full-site coverage claim. Research owns synthesis, not crawl-completeness claims.
For learning-oriented work retain the SKILL.md teaching handoff (learning goal,
concept map, trusted resources and learning sequence); the teaching owner manages
the durable course workspace. For a reader-facing technical document hand the
verified source pack and outline to `engineer-article` as prose owner.

### Adaptive Depth Control

Automatically adjust research depth based on:
- Information complexity
- Source availability
- Time constraints
- Confidence levels

### Citation Intelligence

Smart citation management:
- Track provenance of every claim
- Link to original sources
- Assess source credibility
- Handle conflicting sources
- Generate proper bibliographies
