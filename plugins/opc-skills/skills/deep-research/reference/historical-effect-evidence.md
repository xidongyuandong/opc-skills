# Historical results to an engineering decision

Use when comparing an existing implementation with a proposed improvement and
the evidence mixes source code, historical reports, methodology papers and
future experiments. Reuse the supplied sources; this mode does not imply a new
frontier survey or authorize model runs.

Build four linked rows before writing a recommendation:

1. **Current mechanism:** exact repository identity and revision, entry/function,
   supported input/output, failure boundary. A matching repository name alone
   does not identify the working copy. A source locator is not an executed test.
2. **Historical effect:** workload, baseline, metric/unit, full denominator,
   subset rule, repetitions, source version and raw-evidence availability.
   Preserve negative results and cases where the purported intervention was
   not actually used. Missing raw runs means source-reported, not reproduced.
3. **Proposed change:** map a diagnosed failure to the smallest mechanism,
   consumer and falsifiable outcome. Trace rejected/conflicting/withdrawn
   knowledge through both the preferred retrieval path and ordinary fallback;
   validating the accepted fact projection alone can hide invalidation state.
4. **Future test:** first compare the complete product B/C; separately isolate
   graph, directory or prompt factors. Keep each oracle type separate, cluster
   repeated runs by independent task, preserve failures and costs in the full
   denominator, and distinguish tool-returned evidence from serialized model
   input. Verify the existing CLI before showing commands; proposed flags belong
   in an explicitly unimplemented interface, never an executable example.

For benefit claims use `effect-evidence-v1` with `claims` rows containing:
`id`, `source_locator`, `source_version`, `workload`, `metric`, `unit`,
`denominator`, `scope`, `conclusion`, `evidence_tier` (observed/source_reported/
derived/proposed), `raw_evidence` (available/missing/not_applicable),
`reproduced`, `confounders`, `counterevidence`. Add `calculation` for derivations,
`execution_receipt` for reproductions, and `measured_benefit: false` for proposals.
`scope: successful_subset` requires `full_denominator_result` and
`generalized_to_all_tasks: false`. Causal claims require explicit `controls`:
same_task_pool, same_model, same_budget, factor_isolated; these declarations still
require human/semantic review of the source evidence.

Run `python3 scripts/validate_effect_evidence.py <effect-evidence.json>` and pass
the bounded claims plus the existing topic coverage contract to engineer-article.
The checker rejects inconsistent assertions, not fabricated supporting facts.
Stop when each requested decision has support or an explicit consequential gap;
do not inflate source count to simulate confidence.

Evolution marker: pattern-extraction, 2026-09-17, task091502.
Source evidence: two-task historical token reduction coexisted with an unused-KG
task and increased uncached input; another qualified subset increased cost.
Independent document review caught conflict state hidden by accepted-only facts.
Changed target: canonical deep-research reference and effect-evidence checker.
Rejected broader targets: compatibility wrapper, new skill, global AGENTS,
automatic experiments; existing article evidence requirements remain authoritative.
Validation: positive historical replay and negative reproduction, causal,
subset, repetition, context-surface and proposed-gain fixtures.
