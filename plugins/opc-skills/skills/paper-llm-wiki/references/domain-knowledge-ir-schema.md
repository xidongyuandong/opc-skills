# DomainKnowledgeIR Schema

Use `DomainKnowledgeIR` for governed internal engineering or business documents. It is a source-aware intermediate representation, not a replacement for the source itself.

```markdown
---
title:
source_id:
raw_path: raw/<batch>/<source>.md
checksum_sha256:
batch_id:
evidence_tier: normative | observed | inferred
applicability:
valid_from: YYYY-MM-DD
valid_until: YYYY-MM-DD | 
freshness_status: current | expired | unknown
conflict_status: none | open | resolved
status: draft | reviewed
---

# <title>

## Context
## Claims
## Evidence
## Applicability
## Limitations
## Conflicts
## Operational Guidance
## Source Backreferences
```

Rules:

- Every IR source id and raw path must match `source_manifest.jsonl`.
- `applicability` states the scenario, product/version, and boundary where a claim may be used.
- Preserve conflicting claims in `Conflicts`; do not silently choose a winner.
- Mark expired material as `freshness_status: expired` and keep it only as historical evidence.
- Scenario cases in `evals/` must name `expected_source_ids` and `expected_status` so query behavior remains reproducible.
