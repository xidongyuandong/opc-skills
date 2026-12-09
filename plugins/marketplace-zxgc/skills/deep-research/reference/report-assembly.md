# Report Assembly: Evidence Before Prose

## Output Contract

Use an explicit user output path when supplied. Otherwise requirement-file
research uses `[requirement].deepresearch.md` beside the requirement. For work
that belongs to an existing repository or cumulative task, inspect the task
ledger and sibling outputs, then reuse the established artifact root. Only a
standalone general topic uses a topic-specific research directory under the
user's Documents root. A requirement workflow may instead explicitly require
`[requirement].research.md`; honor that phase contract. Markdown is the primary
reader artifact. HTML and PDF are produced only when requested or necessary.

Validation sidecars are necessary when strict claim verification, semantic
review, provenance or continuation require them. Keep them beside the report in
a clearly named artifact directory. Do not omit required evidence merely to
claim single-file delivery. If the user forbids extra files, explain the
verification limitation and report partial status rather than inventing a pass.
Do not copy source archives, raw logs or review tables into reader-facing prose.

## OntologyBase consumption for technical research

For source-grounded frontier/selection/implementation research, tutorials and
project introductions, use engineer-article's default ontology runtime before
prose. Read its `references/ontology-runtime-handoff.md`; resolve its configured
trusted ontology, not a copied schema or the deep-research wrapper directory.
The current research owner is the Knowledge Agent. Invoke `ontology_handoff.py
query` at task_start, question_gap, source_changed, before_action, before_write
and review_changed. These are owner-invoked CLI events, not a global Codex hook.

Cold start queries return definitions/needs_instances. Create the real task and
unresolved questions, then source-version/hash, spans, claims and paired stance
assessments using the existing ontology envelope. Existing source/claim sidecars
remain explicit provenance with preserved IDs; map deliberately, never interpret
supported as verified or make a second independent truth store. Missing mappings
remain gaps. Use task/report/question seeds and preserve counterevidence.

Query/validate task-bound inputs; run check-action before each bound real action,
then invoke only the existing owner if allow. Never run on blocked or pending user
confirmation; record Activity only after an actual receipt. For the supported
technical report, admit a worthwhile evidence-backed topic, then hand the validated
instances/task/report to engineer-article's assemble -> clean writer bundle ->
explicit final ReportVersion -> check-output -> independent review chain. Changed
source/report hashes require a new query/bundle or fresh review as appropriate.
Do not expose operator schema/rubric/approval records to the writer; do not treat
plan confirmation as final text or publication approval.

## Preparation

Complete [research_brief.md](../templates/research_brief.md). Select the profile
by decision need, apply [industry-research.md](industry-research.md), and retain
the original central question. Build a unified outline only after comparing
the evidence coverage against the question tree. Each planned section must
identify its sub-question, evidence, mechanism, limitations and contribution
to the overall conclusion. Resolve terminology and incompatible assumptions
before drafting; unsupported gaps remain explicit.

A full regeneration uses the complete current source contract, not a compressed
old draft as its sole factual input. Carry forward relevant original artifacts
such as schemas and source indices when requested; a different report profile
does not silently waive them. Keep the rerun's source snapshots, drafts and
reviews separate from historical artifacts. Generate figures through the image
owner when in scope, with source-backed captions and stable inspected assets.

When sidecars are needed, use the existing source/claim implementation:

```bash
python scripts/citation_manager.py init-run --out-dir <artifact_dir> --query "<question>" --mode <mode>
python scripts/citation_manager.py register-source --json '<source JSON>' --dir <artifact_dir>
python scripts/evidence_store.py add --json '<evidence JSON>' --dir <artifact_dir>
python scripts/citation_manager.py assign-display-numbers --dir <artifact_dir>
```

These are parameterized command examples; replace angle-bracket values.
Persist exact source spans, locators and stable source IDs before synthesis.
Display citation numbers are presentation values, not source identity.

## Writing Order

1. Draft the context and research question, with object, scope and cutoff.
2. Draft the supported findings in the unified outline. Explain how each
   mechanism works, under what conditions, and what evidence or failure case
   qualifies it. Compare alternatives on aligned measurements; use
   `not_comparable` or a bounded qualitative finding for incompatible evidence.
3. Connect findings in the synthesis. Answer the central question, explain
   tradeoffs and identify what would reverse the conclusion.
4. Write limitations, decision-oriented recommendations and, where relevant,
   implementation steps, acceptance criteria and final deliverables.
5. Complete references and record methods in a sidecar, or a concise reader-facing
   methods section only when it helps the reader assess the conclusion. Numbered citations and
   descriptive Markdown links are both valid. Every cited source must resolve
   to a full reference; do not replace entries with ranges or placeholders.
6. Write the summary last from the actual findings, then place it first.
   Summarize the answer, strongest evidence, decision and important boundary.
   Do not summarize tool calls, candidate counts or checker progress.
7. Add a table of contents when report length makes it useful. Run a single
   editorial pass for repeated claims, vocabulary, transitions and conflicting
   numbers, then perform the quality gates.

Use progressive file edits sized to the actual runtime and section complexity.
There is no minimum word count, paragraph quota or source-count definition of
quality. Persist after meaningful sections to support continuation, but never
call the report complete because every heading was written. Research lanes
return structured evidence and contradictions; one writer integrates the final
argument. For technical-document delivery, that prose owner is
`engineer-article`.

## Profile Layout

### Reader-value baseline for technical research

When the reader needs to understand a technical choice, organize the argument
around their questions and decisions, not the order in which sources were
retrieved. Group methods that change the same part of the system together;
explain their relationship before introducing a new method family. Reuse the
requirement's terminology across the overview, mechanism analysis and rollout.

For an important innovation, let the reader reconstruct the difference:
what the previous method did, where it failed, what representation or operation
changed, and why that change helps under stated conditions. Use one concrete
input and outcome when abstract terminology hides the causal step. For example,
"govern repair experience" is not an explanation: distinguish matching a
symptom from reading a root cause and transferable strategy, then explain why
the same null-check patch can be wrong when cleanup obligations differ. This
is a writing example, not evidence for a particular paper's implementation.
Verify the original method before attributing the mechanism to a source.

Write a coherent paragraph before reducing it to a comparison-table cell.
The table is a navigation aid, not a substitute for the explanation. Keep
source-reported innovations, local extensions and illustrative examples
explicitly separate. Do not force every paragraph into an identical template.

If the user praises a report, retain a scoped baseline receipt in the task's
review sidecar: document path/URL, known hash/revision, feedback source/date,
praised dimensions, representative section anchors, and unresolved dimensions.
A vague "better than before" does not identify which old version was compared.
For subsequent edits, recheck the praised sections and same-mechanism siblings
for loss of clarity; add evidence without reintroducing producer logs or
fragmented jargon. Do not label a whole new version human-approved from an old
receipt. The prose owner remains `engineer-article`; this contract specifies
what research evidence and reader-value constraints its handoff must carry.

The template shows `general`. Adapt headings to reader needs while retaining
the applicable dimensions:

- `industry-survey`: industry landscape, technical mechanisms, route/product
  comparison, economics, enterprise deployment and academic progress.
- `technical-decision`: decision and constraints, comparable options,
  implementation, risk, recommendation and acceptance.
- `paper-comparison`: latest-first discovery and resolved paper identities,
  mechanism, contributions, datasets, metrics, dates, limitations and business
  combination recommendations when relevant.
- `general`: question, main analysis, synthesis, limits and recommendations.

Chinese headings and English headings are both supported. Consult the
validator's profile aliases or supply a hash-bound section map for reader-specific
headings; heading conformance
does not establish semantic coverage. Keep M01–M13 applicability decisions in
the brief and audit records, not as thirteen compulsory chapters.

## Verification and Failure

When independent external report QC and writer feedback are requested, hand
the candidate to `doc-agent-teams`: real QC -> lead dispositions -> actual
dispatch to the original writer -> revision -> fresh QC, default <=3 QC rounds.
Finalize only the immutable reviewed hash. Do not treat mailbox records,
provider protocol fixtures or lifecycle scores as document-content approval.

After freezing the draft, extract its claims and coverage together. Resolve
every candidate and independently review exclusions before declaring full-text
coverage. Then verify citation availability, factual support, reader quality
and, only when requested, the old/new/exemplar module comparison separately.
Editing report bytes invalidates coverage and report-level review hashes;
editing claims or evidence also invalidates their semantic receipts. A source
receipt proves a bound acquisition assertion, not that the claim is entailed.

Follow [quality-gates.md](quality-gates.md). Recompute claim/evidence review
hashes after relevant edits and the report hash after any report-byte change.
Review the summary against the final body. Repair only the named failures,
automatically using plan-authorized evidence, analysis, writing and validation
routes. Renew affected checks after every relevant edit.
If factual support, essential coverage or report quality remains unresolved,
deliver a clearly labeled partial artifact and the concrete missing evidence.
