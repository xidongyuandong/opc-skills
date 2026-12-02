# Deep Research

Source-grounded research for Codex and compatible agent runtimes. The agent
conducts retrieval and synthesis; scripts manage evidence and validate bounded
properties. `research_engine.py` is a state scaffold, not a research runtime.

## Entry and Usage

This directory is the canonical implementation. The compatibility entry resolves
it through `AGENTS_SKILLS_ROOT` or the current user's `.agents/skills` root.
Read canonical `SKILL.md` and its required references; a missing canonical
entry is an explicit error, not permission to run a stale copied workflow.

Example demand entry:
```text
$engineer-router Research current knowledge-engineering options for our deployment constraints.
```

Select `general`, `industry-survey`, `technical-decision` or
`paper-comparison` according to the reader's question. Research modes
`quick|standard|deep|ultradeep` choose research depth, not a guaranteed duration
or quality level. Basic scripts use Python 3.10+ and
standard-library dependencies; retrieval depends on the current runtime's
available tools.

## Workflow

Central question → question tree → evidence coverage → unified outline →
mechanisms and comparable data → unified writing → summary last → validation.

Start with [research_brief.md](templates/research_brief.md). It records object,
scope, cutoff, decision, source policy, execution authorization, required
dimensions and quality gates. Confirm that complete plan once. Execution then
recovers, changes authorized routes, fills evidence gaps, writes and verifies
without another human gate. Source and time counts never establish completion.
Return `success` only when applicable quality gates pass; if every authorized
route fails, return `partial` with named gaps and attempted routes.

Read [industry-research.md](reference/industry-research.md) for M01–M13 coverage
and quantitative context. A profile can mark a dimension not applicable with
a scope-based reason; thirteen dimensions do not require thirteen chapters.
Research lanes return findings, source spans, contradictions and gaps, while
one prose owner maintains the report's argument.

## Preserved Specialized Routes

Prefer installed web-data tools, including Firecrawl when available. Record an
unavailable route or fallback reason. Bounded site collection belongs to
`firecrawl-recursive-site`, including host/path/page/depth limits and crawl
coverage ledgers.

For missing public-page evidence requiring clicks, filters or pagination, use
[Interact evidence](reference/interact-evidence.md). Check the plan, extract
exact page text and state, always stop the session, then verify its hash-bound
receipt before source/evidence adoption. The helper requires Python 3.11+ and
does not certify claim support or measured research-quality improvement.

Scholarly retrieval remains newest-first: latest 90 days → current year →
previous 18 months → foundational backfill. Resolve paper identity through
authority sources, then enrich graph metadata and retrieve permitted full
text. Preserve dates, source roles, methods, innovations, datasets, metrics
and business-combination comparisons; discovery pages are not authority.
See [scholarly-source-policy.md](reference/scholarly-source-policy.md).
Learning-oriented research retains the teaching handoff in `SKILL.md`.
Reader-facing technical prose belongs to `engineer-article`.

## Outputs and Validation

Use the user's explicit path. Otherwise requirement-file research defaults to
`[requirement].deepresearch.md` beside the input, subject to its active phase
contract; general research uses a topic-specific Documents directory.
Markdown is the reader deliverable. Source/evidence/claim sidecars and review
artifacts are necessary for strict verification or continuation. HTML/PDF are
produced when requested or necessary; audit records stay outside reader prose.

From the skill root:

```bash
python scripts/validate_report.py --report <report.md> --profile <profile>
python scripts/verify_citations.py --report <report.md>
python scripts/extract_claims.py extract --report <report.md> --dir <artifact_dir> --author <writer_id>
python scripts/check_claim_coverage.py --report <report.md> --claims <artifact_dir>/claims.jsonl --coverage <artifact_dir>/coverage.json --strict --require-semantic-review
python scripts/verify_claim_support.py verify --dir <artifact_dir> --strict
python scripts/validate_report.py --report <report.md> --profile <profile> --review <review.json> --require-semantic-review
```

English/Chinese headings, Markdown inline URLs and legacy numbered citations
are supported by the structural checker. Without a review it reports
`semantic_status=not_evaluated` and `delivery_status=partial`; the legacy
structural-only exit remains available. Final delivery requires
`--require-semantic-review` and all applicable evidence checks.
Review JSON fields are `report_sha256`, `profile`, `reviewer`,
`evidence` and `status`; hashes bind the current report bytes.
This is an attributed external assessment, not automatic proof of quality.
For task-specific headings, pass `--section-map <map.json>` to bind profile
dimensions to exact current headings. Pure inline references may map
`bibliography` to `@inline`; unresolved numbered citations still fail.
This location map is not a semantic assessment. Schema: quality-gates.md.
Claim-level reviews use a separate claim/evidence hash contract. See
[quality-gates.md](reference/quality-gates.md) for exact provenance and limits.

For private/offline sources, pass `--receipts <receipts.json> --offline` to the
citation checker. Missing or stale authorized snapshots fail; URL resolution
never proves semantic support. The coverage checker includes Chinese short
sentences, lists and tables, and rejects unreviewed exclusions. It separates
machine completeness from an actual independent semantic review.

A requested complete rerun restores the original requirements and supplied-link
denominator, not just the previous draft. Only when the user requests three-way
comparison, use `check_report_comparison.py --comparison <comparison.json>
--strict` after a real module-level review. Its deterministic result validates
bindings and judgment consistency, not reviewer correctness. See quality gates
for the frozen comparison contract and the limits of no-worse claims.

`research_engine.py --query "<question>" --output-dir <state_dir>` displays
instructions and saves `instructions_displayed` state. It generates no report
and does not declare research complete.

## Relevant Assets

- [Methodology](reference/methodology.md): evidence loop and specialist routes.
- [Assembly](reference/report-assembly.md): unified writing and summary-last order.
- [Quality gates](reference/quality-gates.md): separate structural and semantic gates.
- [Report template](templates/report_template.md): adaptable reader-facing structure.
- `scripts/compare_papers.py`: scholarly comparison export.
- `tests/test_report_quality.py`: profile and scaffold regressions.
- `tests/test_verify_claim_support.py`: evidence-support regressions.

Run local regressions with `python -m unittest discover -s tests`.
Tests prove bounded script behavior, not improved real-report quality.
Real-case acceptance needs a current source pack and independently attributed
report assessment under the same frozen scope and quality contract.

## License

MIT - modify as needed for your workflow.
