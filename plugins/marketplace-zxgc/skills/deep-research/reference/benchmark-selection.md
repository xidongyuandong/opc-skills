# Benchmark selection for knowledge organization

Use when choosing datasets to evaluate retrieval, knowledge-base organization,
structured representations, or an engineering knowledge system. This specializes
the existing research brief, evidence funnel and fixed-paper-transfer contracts;
it does not authorize benchmark execution or a new survey scope.

## Start with the decision and intervention

Record the decision the experiment should inform, the evaluated object, and the
allowed intervention before ranking candidates. Software-engineering vocabulary,
citation count, freshness and training utility are separate properties; none
alone establishes that a dataset measures knowledge organization. Keep scientific
fit, dated adoption/independence evidence and reproducibility/reuse permission as
three separate judgments; unknown permission is not implicit permission.

For every retained candidate, bind one row to primary evidence:

| Field | Required decision evidence |
| --- | --- |
| Identity | Dataset/config/split/revision, corpus revision and official source locator; unresolved revisions stay explicit |
| Native task | Actual input, output, evidence unit and target: retrieval, answer, judged response, code location or executable task |
| Scoring | Gold type, scorer/version, numerator/denominator, units, aggregation and missing-label policy |
| Organization sensitivity | Which hierarchy, relation, dependency, version or cross-document evidence could affect the answer; label this a hypothesis until tested |
| Availability | Separately record paper, corpus, queries, gold, scorer and reuse-license availability; a paper example or source pool does not establish public benchmark samples |
| Transfer | Required adaptation, new annotations, information leakage risks, controls, and what the adapted result would actually support |
| Disposition | primary candidate, complementary probe, conditional candidate, excluded or unresolved; reason and reversal condition |

If the claim concerns organization benefits, use the controlled-transfer method
from `fixed-paper-transfer.md`. A useful proposed comparison is:

- A: original content with a flat representation.
- B: processed/enriched content in a flat representation.
- C: exactly the B information content with the proposed hierarchy/relations.

A→B estimates the declared processing intervention; B→C estimates the declared
organization intervention only when other controls match. Freeze corpus/query
split, models, retrieval/context budgets, tool access and scorer. State whether
the retrieval policy is fixed or part of the intervention. If graph construction
adds facts, summaries or oracle annotations, C is not content-equivalent to B;
return a qualified system comparison or redesign the ablation. Also report build
and update cost when deciding operational value. No unrun design is an ROI result.

## Preserve evidence semantics through selection

Do not merge qrels, evidence nuggets, reference answers, multiple annotators,
judged model responses, needle functions and executable tests into one generic
gold-answer field. Preserve conflicting annotations and scorer-specific treatment.
An empty label is not automatically an unanswerable question or a zero score.
Repository README, paper and released files may describe different versions;
report the observed file count and named version instead of choosing the largest
number. Adapted datasets retain their upstream identity and adaptation boundary.

Combine complementary candidates when no single dataset covers the decision.
Use broad/classic evidence tasks as mechanism controls and engineering-specific
tasks for domain transfer only when their evidence contract permits it. Report
conditional suitability instead of asserting a universal winner.

## Ontology handoff, validation and stopping

Reuse engineer-article's existing ResearchTask → ResearchQuestion → Claim →
EvidenceAssessment → EvidenceSpan → SourceVersion chain. The rows above are a
task-local evidence profile, not new registered ontology types or an implicit
schema migration. Attach them as a versioned source and map claims deliberately;
preserve qualifies/refutes and unknown fields. Reuse the topic coverage handoff.
When reader examples are requested, pass the pinned sample/source and scorer
identities to `engineer-article`'s dataset-sample-evaluation reference.

Before recommending, have an independent reviewer replay: (1) a domain-matching
training set with no required retrieval evidence, (2) a fresh low-citation set
with complete relevant evidence, (3) a graph arm with extra facts, and (4) a
promising dataset whose gold is private. The expected result is reasoned
task suitability, qualified controls and visible availability gaps, not automatic
rejection based on age/citations or invented samples. Stop at supported selection
or explicit conditional/unresolved rows after authorized acquisition is exhausted.

Evolution marker: pattern-extraction (2026-10-27).
Source evidence: task101901, R002 corrected domain similarity into organization
benefit; R004/R005 added refreshed sources and software-engineering scope.
Changed target: canonical deep-research selection profile and entry trigger.
Why this target: general evidence controls lacked a dataset-to-intervention
decision mapping. Rejected broader targets: compatibility wrappers, AGENTS,
global ontology schema, duplicated evaluation or publication gates.
Validation: current-session independent candidate/ablation replay and canonical
entry checks; no measured research-quality or downstream benefit claim.
