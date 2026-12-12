# PAPER_IR Schema

PAPER_IR is the stable intermediate representation between raw papers and wiki pages. It should be dense, source-aware, and composable.

## Required Fields

```markdown
---
title:
authors:
year:
source_folder:
raw_path:
topic_group:
status: draft | reviewed
---

# <paper title>

## Core Problem

## Method

## Assumptions

## Contributions

## Equations And Metrics

## Experiments Or Data

## Results

## Limitations

## Scaling Behaviors

## Failure Modes

## Tradeoffs

## Supervision Signals

## Data Quality Implications

## Engineering Hooks

## Contradictions

## Terminology

## Causal Links

## Source Backreferences
```

## Shared Source Envelope

Paper and domain profiles share a source envelope. Keep these fields in the raw source frontmatter or `source_manifest.jsonl` and copy the relevant identifiers into IR:

```text
source_id, raw_path, checksum_sha256, batch_id, source_kind,
artifact_phase, permission_boundary, acquired_at, freshness_status
```

- `raw_path` must be root-relative and under `raw/`.
- `artifact_phase=snapshot-local-read` means a local snapshot, never live access.
- Do not include credentials, tokens, sensitive local paths, or secret-bearing artifacts.

## Extraction Rules

- Prefer engineering facts, constraints, equations, metrics, and conditions over prose summary.
- Preserve assumptions and scope. A result without its assumptions should not be promoted into synthesis.
- Preserve contradictions instead of averaging them away.
- Mark evidence strength when possible: direct experiment, simulation, review claim, benchmark, expert judgment, or inference.
- For engineering corpora, extract supervision signals such as process supervision, outcome reward, verifier feedback, execution feedback, trajectory labels, step masks, and loss weights.
- For engineering corpora, extract data quality implications such as filtering, deduplication, leakage control, trajectory split, failure masking, hard eval construction, and task-key grouping.
- For engineering corpora, extract engineering hooks such as dataset construction, trainer loss, eval harness, verifier, reward model, sampling policy, and trajectory processing.
- Keep source backreferences stable enough that future agents can verify the claim.
- If a section is absent from the paper, write `Not found` or `Not stated`; do not invent it.

## Topic Synthesis Inputs

When combining PAPER_IR files, carry forward:

- canonical concepts
- aliases and terminology conflicts
- method families
- benchmark trends
- scaling laws
- failure modes
- unresolved contradictions
- causal and tradeoff links
- source map from synthesis claim to IR files

## Completion Criteria

A PAPER_IR is usable when:

- it names the raw source path or stable source pointer;
- it has a problem, method, assumptions, limitations, and results section;
- it records tradeoffs or explicitly says none were found;
- it records contradictions or explicitly says none were found;
- it includes source backreferences.
