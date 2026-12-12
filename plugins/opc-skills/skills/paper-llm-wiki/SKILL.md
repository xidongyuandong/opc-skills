---
name: paper-llm-wiki
description: Compile papers and technical documents into a maintainable LLM wiki or engineering world model using paper IR, topic synthesis, ontology controls, contradiction preservation, causal/tradeoff graphs, query feedback, lint checks, and wiki navigation governance.
---

# Paper LLM Wiki

Use this skill when the user wants to turn papers, technical documents, internal business docs, or mixed corpora into a durable LLM wiki, engineering worldview, or domain world model.

## Core Principle

Do not go directly from papers to prose wiki pages. Use knowledge compilation:

```text
raw papers -> PAPER_IR -> topic synthesis -> wiki pages -> meta controls -> query feedback
```

The goal is not to make the model remember papers. The goal is to build a stable, traceable knowledge system that preserves evidence, contradictions, tradeoffs, terminology, and navigation.

## Default Structure

Default user-level root:

```text
~/.codex/kg/paper-kg/
```

When the user does not provide an explicit `--root`, use this user-level root for durable paper/wiki knowledge. Use a project-local root only when the user names a project-specific KB or when repository-local reproducibility is required.

```text
raw/                 immutable source markdown or source pointers
ir/                  one PAPER_IR per source document
synthesis/           topic-level cross-paper synthesis
wiki/                human-readable wiki pages
meta/
  ontology.md
  terminology.md
  unresolved_conflicts.md
  causal_tradeoff_graph.md
queries/             high-value answers written back into the wiki
logs/                compile, audit, and lint records
index.md             reader-facing entrypoint
log.md               change log and coverage notes
```

Use `scripts/scaffold_paper_wiki.py` to create this layout.

## Domain Knowledge Compilation Profile

Use `--profile domain` when compiling controlled engineering or business documents rather than papers. The durable path is:

```text
SourceManifest -> raw -> DomainKnowledgeIR -> synthesis/wiki
-> applicability/conflict/freshness controls -> scenario regression -> audit
```

The profile keeps the paper layout but adds `meta/profile.json`, `meta/source_policy.json`, `source_manifest.jsonl`, and `evals/`. Each manifest row must name a stable `source_id`, a `raw/` path, checksum, batch, source kind, permission boundary, and freshness metadata. Each domain IR must carry the source id, applicability, validity window, evidence tier, conflict status, and source backreference.

Use batch ingestion: start with three to five redacted sources, compile and audit them, then expand only after source coverage and scenario cases pass. Snapshots must be labeled `snapshot-local-read`; never present them as live source access. Sensitive paths, credentials, tokens, and secret-bearing files are forbidden as manifest sources.

Ownership boundary:

- `paper-llm-wiki` owns durable compilation, manifests, IR, index, scenario regression, and audit.
- `kg-engineer` owns source discovery and freshness/location routing, not corpus truth.
- `multi-agent-rag` is authorized staging only; its cache is not a source of truth.
- Obsidian is a presentation/view layer only.
- `agent-memory-mcp` and memory store decisions or agent experience only.

All persistent actions require `--apply`:

```bash
python3 "$CODEX_HOME/skills/paper-llm-wiki/scripts/scaffold_paper_wiki.py" --root /path/to/kb --profile domain
python3 "$CODEX_HOME/skills/paper-llm-wiki/scripts/scaffold_paper_wiki.py" --root /path/to/kb --profile domain --apply
python3 "$CODEX_HOME/skills/paper-llm-wiki/scripts/paper_wiki.py" build-index --root /path/to/kb --apply
python3 "$CODEX_HOME/skills/paper-llm-wiki/scripts/audit_paper_wiki.py" --root /path/to/kb --strict --json
```

## Teaching Workspace Bridge

When the wiki is being used to teach a user rather than only answer corpus questions, borrow the `teach` separation between resources, lessons, references, and learning records:

- `raw/` and `ir/` are the trusted resource base; do not expose them as the lesson itself.
- `synthesis/` and `meta/ontology.md` identify the concept graph and likely lesson order.
- `wiki/` pages are durable explanations, but a lesson should still be one tightly scoped learning win tied to the user's mission.
- `meta/terminology.md` should feed glossary-style reference documents.
- `queries/` can store lesson-driving questions, retrieval-practice prompts, and high-value answers that reveal gaps.
- Mission shifts, surprising insight, or changed understanding should be captured as learning-record candidates outside the paper wiki unless the user explicitly wants the wiki to own learning history.

For teaching-oriented wiki work, include a short `Teaching Handoff` in the final answer:

1. `Mission Fit`: what learning goal this corpus supports.
2. `Next Lesson`: the next smallest concept or skill the user should learn.
3. `Reference Artifact`: the glossary, checklist, taxonomy, or flowchart worth preserving.
4. `Evidence Boundary`: which claims are paper-backed, single-source, inferred, or unresolved.
5. `Practice Prompt`: one retrieval or application question that tests storage strength, not keyword recall.

## Query Operations

`paper-llm-wiki` exposes three query-oriented operations, modeled after `kg-code` but using paper/wiki ontology instead of code ontology:

- `export-ontology`: print the static schema for paper corpus, PaperIR, synthesis, evidence, claims, benchmarks, methods, contradictions, and query intents.
- `build-index`: build `query_index.jsonl` from `ir/`, `synthesis/`, `wiki/`, and `meta/`.
- `query`: classify a natural-language query into a query intent, choose preferred layers, return candidate evidence paths, and report fallback audit.
- `write-query-feedback`: run a query and save a durable answer under `queries/` so future queries can retrieve synthesized engineering answers before raw IR hits.

Use the helper directly when the user asks to query, verify, compare, or trace knowledge inside an existing paper wiki:

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/paper_wiki.py" export-ontology
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/paper_wiki.py" build-index --apply
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/paper_wiki.py" query "which papers use verifier rewards?" --limit 10
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/paper_wiki.py" query "which papers use verifier rewards?" --json
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/paper_wiki.py" write-query-feedback "SFT 数据质量还有哪些工程问题，paper 依据是什么？" --apply --json
```

Trigger guard: when the user asks how to query the user-level paper KB, first validate the default skill-backed path with `paper-llm-wiki query "<question>" --json` or `paper_wiki.py query "<question>" --json`. When the user provides an explicit `paper-wiki` path, use `paper_wiki.py query --root <paper-wiki> "<question>" --json`. Use direct `rg`, `jq`, or manual file browsing only as a secondary explanation or fallback, and say that the structured query command is the primary route.

Evolution marker: correction
Source evidence: 2026-06-08 self-improvement found that a local `paper-wiki` query explanation started with `rg`/`jq` even though `paper-llm-wiki` and the AgenticRL query wrapper already existed.
Changed target: this skill's query trigger guard.
Why this target: the miss was workflow-specific to paper wiki querying, not a global AGENTS.md rule.
Rejected broader targets: user-level AGENTS.md and memory because existing memory already records the AgenticRL paper wiki workflow and the skill owns the operational behavior.
Validation: `paper-llm-wiki query "AgenticRL 的 sft 环节有哪些最新工作？" --json` returns structured answer fields.

The query output includes:

- `ontology_version`
- `query_intent`
- `query_plan`
- `hits`
- `fallback_audit`

The supported query intents are:

- `paper_lookup`: find a paper by title, year, author, or link-like clue.
- `topic_synthesis`: summarize or navigate a topic.
- `method_compare`: compare methods such as GRPO, PPO, self-play, verifier reward, execution feedback, or trajectory filtering.
- `benchmark_mapping`: map papers to SWE-bench, TerminalBench, TestCase, APR, or other benchmarks.
- `evidence_trace`: trace an answer back to IR, raw source pointer, or synthesis evidence.
- `contradiction_gap`: find conflicts, gaps, limitations, and unresolved tradeoffs.
- `ontology_term`: inspect concept boundaries, aliases, and terminology drift.
- `engineering_problem_analysis`: map an engineering question to `problem -> paper mechanism -> code/data target -> validation metric`. This is intended for questions like "还有哪些问题", "如何优化训练链路", "怎么落地到代码", or "loss_weight/step_mask/mergekey 应该怎么处理".

Prefer `query_index.jsonl` first. If a query falls back to file scan, use `fallback_audit.optimization_targets` to decide whether to rebuild the index, enrich PaperIR fields, ingest abstracts/full paper text, or improve topic/method/benchmark extraction.

## Engineering Query Pattern

For engineering questions, prefer `engineering_problem_analysis` answers over raw paper hit lists. A useful answer should include:

1. `Direct Diagnosis`: current engineering problem.
2. `Paper Mechanism Map`: paper-backed mechanism such as process supervision, verifier feedback, trajectory quality, reward stability, or benchmark transfer.
3. `Action Mapping`: target data/code module and intended change.
4. `Validation Plan`: concrete metric or test proving the issue is fixed.

If an engineering query produces a useful answer, run `write-query-feedback`, then `build-index`, so future queries retrieve the durable synthesized answer under `queries/`.

## Skill Consumption Handoff

When the user asks which skills can use the paper KB, or asks how paper-wiki knowledge can improve local skills, read `references/skill-consumption-map.md` and answer with:

1. `Skill`
2. `Trigger`
3. `Default query`
4. `How to use the result`
5. `Evidence boundary`
6. `Verification gate`

Keep `paper-llm-wiki` as the owner of the KB root, ontology, query feedback, and audit rules. Consumer skills should add only lightweight hooks: when to query, what result fields to use, and how to label evidence. Do not make every skill query the paper KB by default.

## Context-Stack Fusion Gate

Use this gate when the user asks to improve paper knowledge-base construction quality, query quality, or answer usefulness from a source bundle. The goal is to avoid a flat "summarize papers, then query them" path.

Before adding or changing a durable query answer, build a small context-stack model:

1. `Source Stack`: classify primary corpus, prior context, adjacent references, problem-set queries, and counterexamples.
2. `Core Concept Graph`: name the concepts and dependencies that should appear in ontology, synthesis, or query sections.
3. `Teachability Gap`: identify what is still too weak to explain, such as missing full text, weak paper/source provenance, vague terms, or unclear evaluation metrics.
4. `Adversarial Logic Check`: write the question that would expose a shallow answer, such as "does the query ask for a count, a taxonomy, a conflict, or an action path?"
5. `Practice Verification`: convert the expected answer shape into eval assertions before closing the task.

Map the context-stack output into paper-wiki artifacts:

| Context-stack output | Paper-wiki target | Validation |
| --- | --- | --- |
| Source Stack | `raw/`, `ir/`, source backreferences | audit source refs and broken links |
| Core Concept Graph | `meta/ontology.md`, topic synthesis, query intent names | query returns the intended concept sections |
| Teachability Gap | `limitations`, `Remaining Gaps`, terminology notes | answer states evidence boundaries |
| Adversarial Logic Check | `queries/*.md`, `unresolved_conflicts.md`, eval assertions | `expect_answer_sections` and `expect_answer_contains` catch shallow answers |
| Next Retrieval Prompts | `query_index.jsonl`, `write-query-feedback`, future eval cases | new high-value queries are reproducible |

For high-value user queries, do not treat "the query hit a durable page" as enough. The answer must match the query's operation:

- if the query asks "what problems and methods", require taxonomy, methods, engineering translation, evidence, and caveats;
- if the query asks "how many types / classify / conflict", require type count, taxonomy by data type, method routing and conflicts, evidence, and caveats;
- if the query asks "does SFT accuracy imply RL quality", require proxy-gap metrics, failure modes, and downstream validation;
- if the query asks "latest work", separate strong SFT/RL evidence from weak or secondary candidates.

Evolution marker: pattern-extraction
Source evidence: 2026-06-15 context-stack self-improvement after AgenticRL paper-wiki Q17/Q18 improvements showed that query hits can still be shallow unless the expected answer structure is made explicit and evaluated.
Changed target: this skill's query feedback and compilation workflow.
Why this target: the reusable workflow is paper-wiki-specific and belongs in the owning paper knowledge compilation skill.
Rejected broader targets: user-level AGENTS.md because this is not a global rule; memory because the operational behavior is better enforced through skill workflow and eval assertions.
Validation: run `paper_wiki.py query --json`, `build-index`, `evaluate_agentirl_kb_queries.py`, and `audit_paper_wiki.py` after adding a high-value query answer.

## Construction Quality Feedback Gate

When rebuilding a project-local paper wiki from source artifacts, treat existing durable query pages as testable outputs, not disposable generated prose. A rebuild must preserve recurring high-value answer blocks and then prove they still route correctly.

For AgenticRL-style SFT/RL knowledge bases, check at least:

1. `queries/agentic_sft_query_responses.md` still contains dedicated second-level blocks for latest work, metrics, proxy-gap, optimization strategy, paper-SFT data problems, and paper-SFT data taxonomy/conflict logic.
2. High-value queries return `raw_hits_only=false`, a non-empty `source_query_page`, expected section titles, supporting papers, and evidence paths.
3. `evaluate_agentirl_kb_queries.py` passes the full suite after rebuild; do not lower assertions just because the generator overwrote a durable block.
4. `audit_paper_wiki.py --json` is written to `logs/audit.json` before final audit status is claimed, so `index.md` log links remain valid.

If rebuild output drops a durable answer block, patch the generator or query-feedback owner first, then regenerate. Do not hand-edit only the generated markdown unless the generator is intentionally out of scope.

Evolution marker: correction
Source evidence: 2026-06-16 AgenticRL KB rebuild regenerated `agentic_sft_query_responses.md` without the Q17/Q18 SFT data blocks, causing query eval to fail even though intent classification still worked.
Changed target: this skill's construction workflow.
Why this target: paper-wiki owns durable query feedback, rebuild quality, and audit behavior.
Rejected broader targets: user-level AGENTS.md because the rule is specific to paper wiki compilation outputs; consumer skills should only reference the gate.
Validation: rebuild, `build-index`, targeted `query --json`, full `evaluate_agentirl_kb_queries.py`, and persisted `logs/audit.json`.

## Workflow

1. Clarify scope: domain, corpus type, source count, target reader, output root, whether an older wiki already exists, and whether business docs should be fused with papers.
2. Keep raw sources immutable. If PDFs were converted to markdown elsewhere, store the markdown or stable source pointers under `raw/`.
   - When the corpus starts from public website seed URLs or docs-site URLs, use `firecrawl-recursive-site` as the acquisition owner before import. Store only its source-linked Markdown, crawl plan, included/excluded/failed ledgers, and coverage audit under the wiki raw/import area; do not run an unbounded crawl inside `paper-llm-wiki` or claim corpus completeness without Firecrawl coverage evidence.
3. Compile 3-5 sources first. Validate the PAPER_IR schema, topic grouping, terminology, source backreferences, and cost before scaling.
4. Compile every source into PAPER_IR. Use the schema in `references/paper-ir-schema.md`; include assumptions, limitations, tradeoffs, contradictions, causal links, and source backreferences.
5. Group IR files into topic synthesis pages. Topic synthesis is where cross-paper patterns, conflicts, benchmark trends, scaling laws, and engineering constraints appear.
6. Generate wiki pages from synthesis, not directly from raw papers. Wiki pages should be readable, source-aware, and stable enough for reuse.
7. Maintain meta controls:
   - `ontology.md`: canonical concepts, hierarchy, and relationships.
   - `terminology.md`: aliases, naming rules, and drift prevention.
   - `unresolved_conflicts.md`: conflicting claims, conditions, and evidence strength.
   - `causal_tradeoff_graph.md`: causal links, system tradeoffs, and constraint propagation.
8. Feed back high-value queries. If a query produces durable cross-topic reasoning, save it under `queries/` and update related synthesis/meta files.
9. Govern navigation. Use `references/wiki-governance.md` to add homepage hierarchy, paper-business mapping, per-page navigation, positioning notes, and relative-link checks.
10. Audit before claiming success. Use `scripts/audit_paper_wiki.py` plus manual review for coverage, source maps, broken links, orphan pages, contradiction preservation, and traceability.

## Scaling Rule

Scale in stages:

```text
5 sources -> 50 sources -> full corpus
```

At each stage, check:

- raw-to-IR coverage
- synthesis source maps
- terminology drift
- unresolved contradictions
- wiki page frontmatter and index coverage
- broken wikilinks and orphan pages
- whether answers cite IR/synthesis evidence rather than raw model memory

## What Not To Do

- Do not make a pile of paper summaries and call it a world model.
- Do not let the LLM smooth away contradictions.
- Do not merge aliases silently when terminology differs across papers.
- Do not crawl websites directly from this skill; delegate known-site recursive crawl to `firecrawl-recursive-site` and import the audited corpus.
- Do not write raw logs, raw prompts, raw model outputs, secrets, tokens, cookies, or long command dumps into the wiki.
- Do not claim full compilation from generated file count alone; require coverage and source-map checks.

## References

- For PAPER_IR fields and templates, read `references/paper-ir-schema.md`.
- For wiki hierarchy, mapping tables, page navigation, and link governance, read `references/wiki-governance.md`.
- For skill consumers and evidence boundaries, read `references/skill-consumption-map.md`.

## Useful Commands

```bash
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/scaffold_paper_wiki.py"
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/audit_paper_wiki.py" --json
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/paper_wiki.py" build-index
python3 "${CODEX_HOME:-$HOME/.codex}/skills/paper-llm-wiki/scripts/paper_wiki.py" query "your query" --json
```
