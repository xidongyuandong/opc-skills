# Industry Research: Coverage and Comparable Evidence

## M01–M13 Coverage Contract

These dimensions implement the human research checklist. They organize evidence
coverage rather than prescribing thirteen chapters. Begin with the central
question and reader decision; assign each applicable dimension to a question,
evidence source and report location. A heading alone is not coverage.

| ID | Dimension | Evidence or explanation required |
| --- | --- | --- |
| M01 | Research object, scope and timeliness | Object, included/excluded boundaries, cutoff and assumptions |
| M02 | Summary and navigation | Final answer and useful table of contents; summary written last |
| M03 | Industry landscape and open problems | Current state, pain points, opportunity, competitive saturation and technical difficulties with evidence limits |
| M04 | Technical routes and evolution | Relationships among routes, mechanisms, evolution and the dimensions changed by each transition |
| M05 | Institutional deployment and best practices | Concrete organizations/cases, operating conditions, results and transfer boundaries |
| M06 | Products and design | Product behavior, architecture/design choices, distinguishing features and use cases |
| M07 | Frontier capability, economics and enterprise feasibility | Compare the three axes with transparent evidence and assumptions; no invented objective total score |
| M08 | How technical and economic value arises | Causal mechanisms and cost formulas; separate public observations from local measurements still needed |
| M09 | Engineering implementation and delivery | Steps, dependencies, architecture, system/data/process artifacts, owners and measurable acceptance |
| M10 | Enterprise difficulties and risks | Data, integration, governance, operations, failure modes, trigger conditions and feasible mitigations |
| M11 | Coherent argument | One central answer with sub-questions that deepen and support it; no pasted chapter collection |
| M12 | Quantified comparison | Sourced values/trends/effects with aligned metric definition, units, baseline, sample, date and conditions |
| M13 | Academic progress | Current research, authority-resolved papers, innovation/method/data/metric/date comparisons and remaining limits |

M03 does not authorize invented market shares or ungrounded red/blue-ocean
labels. M07 does not authorize made-up ROI. M12 means use available reliable
measurements, and state missing data honestly. M08 explains value mechanisms;
M09 defines implementation and acceptance; M10 explains enterprise risks.

## Profile Adaptation

- `industry-survey`: assess every row; cover applicable dimensions or explicitly
  record a gap. Organize the report around the reader's industry question, not
  a vendor/framework taxonomy.
- `technical-decision`: emphasize M01, M04 and M07–M12 plus summary/navigation.
  M03/M05/M06/M13 apply where they affect the choice; record a scope reason for
  excluded rows. Do not force a market survey into an internal build decision.
- `paper-comparison`: emphasize M01/M02/M04/M11–M13. Preserve scholarly identity,
  innovation, mechanism, dataset, metric and date comparisons. Assess enterprise
  value and combination recommendations if the question asks for them; do not
  manufacture deployment or market evidence for purely academic questions.
- `general`: choose rows by question and justify exclusions; retain a clear
  answer, evidence, synthesis, limits and recommendations appropriate to scope.

Keep the applicability ledger in the research brief. Omission of an essential
in-scope dimension is a gap and may force partial status. Not applicable is a
scope decision, not a way to hide failed retrieval.

## From Panorama to Decision

For architecture compare topology, control flow, state ownership, interfaces,
failure modes and constraints. Map application scenarios to task shape,
recommended architecture, roles, artifacts and acceptance metrics. Then
explain platform operations, implementation/governance and evaluation/risk.
The report should connect these comparisons to a conditional recommendation.

A mechanism explanation identifies inputs, state/change, causal steps, outputs
and the conditions under which the proposed advantage disappears. Institutional
case studies need evidence of actual practice and results; distinguish public
design claims from independently verified operation. Compare products by user
behavior and design tradeoffs, not advertising feature lists.

## Quantitative Record and Comparison

For each numerical finding record:

`metric_definition`, `value_or_range`, `unit`, `baseline`, `denominator_sample`,
`date_version`, `test_conditions`, `source_locator`, `evidence_type`,
`comparability`, `limitations`.

Use the existing claim/evidence objects and optional quantitative context; do
not create a second source identity system. The brief can render these fields
as a table. A report comparison must align them before ranking alternatives.

Examples of invalid comparisons: latency from different hardware or workloads;
accuracy on unrelated datasets; relative improvement versus percentage-point
change; enterprise cost without load/staffing assumptions; market shares with
different denominators or dates. Mark such rows `not_comparable`, explain the
reason, and keep them as bounded observations if useful. A transformation must
show its formula, assumptions and source inputs.

No reliable value means an explicit gap, defensible sourced range, or clearly
labeled hypothesis with a measurement plan. Never add decimal scores to make a
qualitative judgment look measured. Opportunity and value claims must state
what evidence would falsify them.

## Acceptance

Review central-answer support, mechanism depth, comparable measurement, scope
coverage, counterevidence and actionable implications. Use report/source
locations as evidence. Structural heading checks cannot establish any of these
semantic findings. Keep run logs, scorecards and claim IDs outside the reader
body; the body still includes citations, limitations and relevant conditions.

Research completes only with a real report and applicable evidence/semantic
gates. Continue plan-authorized repairs while a named quality gap has a viable
route. If all authorized routes fail, deliver partial status with the gap and
its decision consequence; do not request execution-stage confirmation.
