# Fixed-Paper Analysis And Evaluation Transfer

Use for one supplied paper and an engineering applicability question, not a
claim of comprehensive research. A source-specific explanation may stay in a
bounded lookup route; loading this reference does not authorize evaluations,
training, publication, or changes to the user's harness.

## Read the evidence that answers the decision

1. Freeze the requested paper identity and version. For an unversioned URL,
   resolve and state the version actually read; do not mix v1 results with v3
   definitions silently. A paper linked through an assistant summary still
   requires checking the relevant primary sections before technical claims.
2. Start with task, protocol, ground truth and metric definitions, then result
   tables, limitations and the implementation appendix needed by the question.
   Keep an explicit section reading ledger. A partial read is not full-paper
   coverage, even if the whole file was downloaded.
3. If PDF fetch fails because of size, use the authoritative versioned HTML
   when available. Check content type, title and version before extraction.
   Existing source parsers are preferred; check optional dependencies before
   use. A standard-library HTMLParser is sufficient for simple prose, but may
   lose tables, figures and formulas: inspect the relevant original structure
   or rendering rather than inferring those details from flattened text.
4. Save or reuse lawful local source evidence when needed, emit an outline and
   bounded sections instead of dumping the full body into tool output. Strip
   scripts, styles, navigation and duplicated math annotations only in derived
   views; preserve source provenance and unparsed gaps. If output truncates,
   re-read the missing section, never label the read complete.

## Transfer contract

For each proposed use, write one compact row:

| Paper object / observation | Metric and denominator | Target-system layer | What can be inferred | Missing control or boundary |
| --- | --- | --- | --- | --- |
| Tool-returned code | Gold overlap on a fixed revision | Retrieval | Evidence was available | Not proof of actual model input |
| Actual serialized input (extension) | Retained evidence under a fixed budget | Context assembly | Evidence survived selection | Summary provenance alone is insufficient |
| Final declared evidence | Stated relevant regions | Agent report | Declaration matches reference | Not proof of causal use |
| Patch and isolated tests | Successful tasks / valid task denominator | Downstream repair | Tested outcome | Model, budget and tool access confound attribution |

The example rows are methodological guidance from ContextBench analysis, not
a universal benchmark schema. Adapt objects and controls to the paper.

Separate paper-reported findings, independently observed results, calculations,
and proposed extensions. For component evaluation, freeze candidate inputs,
model and budget; isolate the downstream solver from original hidden history
and extra retrieval. For system evaluation, allow the declared multi-turn loop
under common limits. A checkpoint replay estimates a conditional component
effect; it does not reproduce the trajectories a changed strategy would cause.
Report both and do not call gold input a strict upper bound without proof.

## Handoff and stopping

Return the direct answer, protocol/metric mapping, concrete minimal experiment,
failure interpretation and explicit untested conditions. When documentation is
requested, pass the versioned evidence plus all reader-relevant QA topics to
`engineer-article` using its existing Research Topic Coverage Contract. Stop
retrieval when the requested questions have sufficient support or named gaps
cannot be resolved through authorized routes. Do not inflate a fixed-paper
answer into an unrelated survey to meet a source count.

Evolution marker: pattern-extraction, 2026-09-17 ContextBench session.
Evidence: PDF-size fallback, missing optional parser dependency, full-body
output truncation, then successful bounded section reads and R/A/D transfer.
Target: canonical research owner, not its compatibility wrapper.
Rejected: new research skill, global AGENTS rule, dependency installation.
Validation: entrypoint/skill checks and bounded source/transfer replay; no
benchmark improvement or token saving is claimed without a matched experiment.
