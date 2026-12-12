# Research Brief

This is an internal planning and evidence artifact. Fill it before retrieval;
do not paste it into the reader-facing report. Remove placeholders as decisions
are made and keep unresolved facts explicitly marked as gaps.

## Central Question and Scope

- Central question: [One answerable question]
- Reader and prior knowledge: [Audience]
- Decision or learning outcome: [What the reader can do after reading]
- Research object: [Technology, industry, system or paper set]
- Included scope: [Objects, regions, use cases and comparison boundaries]
- Excluded scope and reasons: [Boundaries]
- Cutoff and retrieval date: [Dates; distinguish publication and retrieval]
- Profile: [general / industry-survey / technical-decision / paper-comparison]
- Mode: [quick / standard / deep / ultradeep]
- Provisional answer and strongest alternative: [Hypotheses, not findings]
- Completion criteria: [Evidence needed to answer the question]

### Scope hierarchy and query balance

Use when the requirement contains a broad positioning plus concrete scenarios
or pilots. Save the machine-readable form as
`research-scope-hierarchy-v1` and validate it before retrieval.

| Level | ID | Source reference | Meaning | Question IDs | Query IDs / disposition |
| --- | --- | --- | --- | --- | --- |
| positioning | [ID] | [Requirement locator] | [Durable research object] | [Q IDs] | [Queries] |
| capability | [ID] | [Requirement locator] | [Reusable mechanism] | [Q IDs] | [Queries] |
| application_scenario | [ID] | [Requirement locator] | [Consumer task] | [Q IDs] | [Queries] |
| pilot | [ID] | [Requirement locator] | [Initial validation slice] | [Q IDs] | [Queries] |

- Explicit scope override: [none, or source_ref + reason]
- Pilot-ablation check: [non-pilot scenario query survives / failed]
- Query-balance result: [pass / fail / not_applicable with reason]

## Plan Confirmation and Execution Authorization

- Plan version: [plan_<hash>, derived from the complete contract below]
- Confirmation: [pending / confirmed]
- Confirmed by / at / exact plan hash: [identity, timestamp, SHA-256]
- Deliverables: [Reader artifact and necessary validation sidecars]
- Allowed capabilities: [Local read/write, public web, authorized private sources, code execution, subagents]
- Disallowed capabilities: [Remote write, publication, credential change, destructive action unless explicitly included]
- Platform-enforced boundaries: [Rules that still apply after confirmation]

Human review occurs once on this complete plan. After confirmation, execute
retrieval, recovery, evidence repair, synthesis, verification and packaging
automatically within the frozen scope. Do not introduce an execution-stage
confirmation. New evidence may refine the question tree and route selection;
it may not change the confirmed object, scope, source permissions, deliverables
or quality gates.

## Quality Completion Contract

| Gate | Required result | Current evidence / gap | Automatic next action |
| --- | --- | --- | --- |
| Essential question coverage | pass | [Coverage evidence] | Search or refine the question tree within scope |
| Claim support | pass | [Claim/evidence review] | Triangulate or narrow the claim |
| Source authority and independence | pass | [Source assessment] | Retrieve a stronger or independent source |
| Conflict disclosure | pass | [Conflict ledger/report location] | Resolve or disclose the conflict |
| Citation locator accuracy | pass | [Locator verification] | Re-fetch and reverify |
| Analysis reproducibility | pass / not_applicable with reason | [Analysis receipt] | Re-run analysis and bind hashes |
| Reader quality | pass | [Attributed review] | Rewrite and renew affected checks |

Complete with `success` only when every applicable quality gate passes. If all
plan-authorized routes are exhausted while a material gap remains, package an
honest `partial` result with the failed routes and decision consequence. Search
count, source count, elapsed time and phase headings are never completion evidence.

## Question Tree and Evidence Coverage

| Question ID / parent | Sub-question | Reader decision | Evidence needed / gap | Search angles | Retained source and locator | Planned section | Contribution to central answer | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q1 / root | [Question] | [Decision] | [Missing evidence] | [Bounded queries] | [Source/span] | [Section] | [Argument connection] | gap |

Status: covered / gap / deferred / not_applicable. Covered requires evidence,
not a drafted heading. Deferred records access limits and the effect on
the answer. Not applicable requires an explicit scope reason. Update this table
after each retrieval round and before outline refinement.

## Profile Applicability

Assess M01–M13 from [industry-research.md](../reference/industry-research.md).
Industry surveys retain all rows for coverage checks. Other profiles explicitly
explain exclusions; do not invent market sizing for a narrow paper comparison.

| Dimension | Applicable? / scope reason | Question IDs | Evidence / gap | Planned report location |
| --- | --- | --- | --- | --- |
| [M01–M13, one row each] | [Reason] | [Q IDs] | [Source or gap] | [Section] |

## Quantitative Evidence

| Finding / metric definition | Value or range | Unit | Baseline | Denominator / sample | Date / version | Test conditions | Source locator | Evidence type | Comparability | Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [Finding] | [Observed value or gap] | [Unit] | [Baseline] | [Context] | [Date] | [Setup] | [Source/span] | [Measured/reported/calculated/hypothesis] | [Comparable/not_comparable with reason] | [Limits] |

Never fill missing values with invented numbers. Distinguish percentage points
from relative change and verified measurement from marketing claims. For
calculations preserve inputs and formula; for hypotheses define a measurement
that could confirm or reject them.

## Source Decisions and Review

### Source Policy

- Allowed / denied domains: [Rules]
- Allowed access classes: [public / private / restricted]
- Private-source authorization and non-exfiltration boundary: [Contract]
- Language, cutoff and authority preference: [Rules]
- Failure behavior: [Reject unauthorized sources; try another authorized route; preserve the gap]

For reruns, record original requirement/feedback paths, requested companion
artifacts, and which previous limits remain authorized. Do not silently reuse
a short-rewrite contract. Include supplied links and relevant outgoing links
in the source decision denominator; downloaded is not the same as read/used.

| Supplied source / parent link | Access route / identity | Version / snapshot hash | Disposition | Actual use / reason / unresolved consequence |
| --- | --- | --- | --- | --- |
| [Source] | [Authorized route] | [Version/hash or gap] | [used/duplicate/out-of-scope/blocked/unresolved] | [Locator and consequence] |

When the user requests old/new/exemplar comparison, freeze module IDs,
requirement mappings, applicability and rubric before evaluation. Freeze each
artifact's version/hash once available. Record reviewer identity and context
exposure; do not call reused threads isolated or blind. Each applicable module
must have an evidence-backed judgment; total score cannot compensate for a
missing, worse, not_comparable or unproven module.

| Source ID | Role / authority | Scope fit and freshness | Retained / rejected / unresolved | Reason / evidence locator |
| --- | --- | --- | --- | --- |
| [ID] | [Role] | [Fit] | [Disposition] | [Reason] |

Record duplicate/derivative sources as such; counts do not imply independence.
For scholarly work retain the frontier coverage audit and normalized paper
identity from scholarly-source-policy.md. Research lanes return findings,
sources, contradictions and gaps. The prose owner integrates one outline and
writes the summary last. Review artifacts and claim ledgers remain sidecars.

## Final Coverage Decision

- Stop reason: [all quality gates passed / authorized routes exhausted / access limit]
- Essential unresolved questions and effects: [Concrete evidence gaps]
- Structural status: [pass / fail]
- Semantic status and review provenance: [pass / fail / partial / not_evaluated]
- Delivery status: [pass / partial / fail]
- Actual artifact locations: [Report and required verification sidecars]
