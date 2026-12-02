# Survey entity and reading audits

Use these checks only for quantitative landscape surveys or explicit
supplied-source reading obligations. Run from the skill root with Python 3.10+;
no dependencies, network calls or input edits. Outputs are JSON on stdout:
exit 0 = local audit pass; 2 = partial; 1 = invalid/conflicting input.

## Entity identity and classification

```bash
python3 scripts/audit_research_inputs.py entities --input entities.jsonl --policy policy.json
python3 scripts/audit_research_inputs.py entities --input entities.jsonl --policy policy.json --expected matrix.json
```

Each JSONL row needs `exploration_id`, `url`, `paper_key`, `company`,
`product_family`, and nonempty `directions`. The three identity fields permit
null: do not invent a product from a company's prototype or engineering blog.
Use canonical paper IDs from the citation manager, not separate counts for
arXiv revisions, DOI mirrors or blogs discussing the same paper. Exploration
identity means one defined study/event, not one URL. Review duplicate events
before assigning IDs; this checker cannot discover semantic duplicates.

Policy example (direction IDs are task-defined, not global labels):

```json
{
  "aliases": {
    "company": {"Example Inc.": "Example"},
    "product_family": {"Tool Preview": "Tool"},
    "paper_key": {}
  },
  "panel": ["Example"],
  "directions": {
    "unit-testing": {
      "boundary": "Explicit unit-test generation or maintenance, not tests in general",
      "required_evidence": ["unit_test_scope"]
    },
    "prd-to-merge": {
      "boundary": "Requirement through verified acceptance and actual merge",
      "required_evidence": ["requirement_input", "implementation", "acceptance", "merge"]
    }
  }
}
```

`classification_evidence` maps required evidence names to source locators and
short assessments. Any non-null product also needs `product_identity`.
Tests/regression tests alone do not satisfy `unit_test_scope`; a long-running
harness does not identify a shipping product; implementation alone does not
prove PRD-to-merged-MR. A receipt cannot override missing required evidence.

After actually reviewing a row against sources, attach `semantic_review`:
`record_sha256` from `record_hash(row)`, `policy_sha256` from `digest(policy)`,
`reviewer`, timezone-aware `reviewed_at`, `rationale`, and
`verdict: approved|rejected|needs_review`. Helpers are in the checker module.
Changing the row or policy invalidates the receipt. These are attributed
review assertions, not signed identities or automatic entailment checks.
Do not auto-populate approved receipts. Legacy rows can be counted, but remain
`partial` until classification evidence and review exist.

Output `matrix` contains totals and per-direction unique entities, IDs and
panel-company counts. Save only this object as `--expected` to detect drift.
Product-family identity is `(normalized company, normalized family)` to avoid
merging same-named tools from different companies. Companies are counted
independently from product families; null product does
not remove the company. Multi-label direction counts must not be summed.
Define mature/commercial/open-source/preview status separately if the report
needs availability claims: `product_families` is not purchasable-product count.
For ambiguous family boundaries, run alternative explicit alias policies and
report sensitivity; do not silently choose the larger number. Policy changes
require renewed classification review, even when arithmetic remains valid.

## Source reading and authorized recovery

```bash
python3 scripts/audit_research_inputs.py sources --input reading.jsonl --scope source-scope.json
python3 scripts/audit_research_inputs.py sources --input reading.jsonl --scope source-scope.json --as-of 2026-09-14T00:00:00Z --max-age-days 7
```

Freeze source-scope.json independently of the acquired ledger. Each source ID
maps to `{url, sections: [section IDs], authorized_routes: [route names],
require_images: true|false}`. Exact universe matching prevents dropping blocked
sources from the denominator. Sections represent a reviewed whole-body outline,
not whichever fragments happened to load. If the outline is unknown, do not
claim full-body reading; retain a partial gap until it is established.

Each reading JSONL row has `source_id`, exact frozen `url`, `status`, and a
chronological nonempty `attempts` array. Attempts contain `route`, `outcome`,
and redacted `evidence` (receipt/tool reference plus observation). Outcomes:
`body|partial|dns|transport|stale_handle|login|permission|captcha|paywall|unavailable`.
No cookies, authorization URLs or tokens. Route names are configurable; do
not copy one machine's app/tab IDs into reusable instructions.

For `status: body_read`, include `reading_receipt` with:

- `path`: UTF-8 body snapshot relative to the reading ledger directory; no
  traversal or symlinks outside it. Store only where authorized/copyright-safe.
- `sha256`: actual snapshot bytes; `scope_sha256`: `digest(scope[source_id])`.
- `reader`, timezone-aware `observed_at`, `version` or dated snapshot ID.
- `page_kind: article_body`; `section_anchors`: every frozen section ID mapped
  to a short literal anchor in the snapshot; `end_anchor`: actual body ending.
- `image_status: read|not_read|none`; `image_boundary`: image evidence or exact
  exclusion and consequence. Captions do not establish image-content reading.

Hash and anchors check receipt consistency, not whether a human/model actually
read it, whether the frozen outline is complete, or whether claims are true.
Missing images prevent full-content claims even if body-text scope can pass.
Without a retainable body snapshot, preserve a partial audit rather than
manufacturing a receipt; another authorized evidence owner may establish the
reading through its own proof contract. Default timestamps describe historical
observations, not current remote state. Use `--max-age-days` when freshness is
required; even a recent receipt is not a live re-fetch.

For any gap, include `missing_evidence` and `decision_impact` on the source row.
The checker proposes rediscovery for a stale UI handle, an untried authorized
route if available, otherwise packaging the gap. It does not execute recovery
or grant access. Before retrying:

1. Classify DNS/transport versus stale browser/window handles versus access
   boundaries versus summary-only content. HTTP 200 or an open tab is not body.
2. Use the installed source owner first. Feishu stays with authenticated
   Feishu/Lark tools; never send private sources to public scrapers.
3. For an unusable UI handle, rediscover current authorized app/tab state with
   the available computer-use interface. For a public article where direct
   extraction failed, an authorized browser may supply actual readable body.
4. CAPTCHA/login/paywall/permission screens are not technical failures to
   bypass. Only independently authorized surfaces may be tried; otherwise
   record the missing authorization and conclusion boundary.
5. Retry a failed surface only on a concrete state change, with a bounded
   attempt budget set by the task. Repeated unchanged stale handles are not
   progress. Once safe paths are exhausted, keep the source partial.

Do not confuse `attested_sources` with factually verified sources. Continue
the existing citation, claim-support and whole-report checks separately.

## Required repositories and inherited feedback

Before selecting candidates, freeze a reviewed scope from original requirements
and their explicitly inherited feedback. Do not derive this scope from the
acquired candidate list. Resolve aliases and duplicate seeds to stable IDs,
keeping their original locators. A source read receipt does not prove that its
repository or feedback was included in the answer.

Run this offline check with paths resolved relative to the scope file:

```bash
python3 scripts/audit_selection_coverage.py --scope selection-scope.json --ledger selection-ledger.json
python3 scripts/audit_selection_coverage.py --self-test
```

Scope schema: `sources` maps IDs to `path`, `sha256`, unique `start_anchor` and
`end_anchor` delimiting the intended task/feedback section. `repositories` and
`requirements` each hold nonempty rows with `id`, `source_id`, `source_anchor`;
`minimum_repositories` is an independent integer threshold. Use separate source
sections for inherited feedback; a similarly titled neighboring task cannot
supply the proof. Review scope completeness separately: hashes cannot detect a
requirement omitted from the scope itself.

Ledger schema: `article` has `path` and `sha256`. `repositories` and
`requirements` rows have `id`, literal `article_anchor`, `status` and either
`evidence_ref` for `addressed` or `reason` for `blocked|excluded|unknown`.
Additional discovered repositories are allowed; missing mandatory IDs fail even
when the total exceeds the threshold. Unresolved rows return partial (exit 2),
not complete coverage. Invalid/stale inputs return fail (exit 1).

This proves structural traceability, not semantic adequacy, actual source
reading, ranking validity or production readiness. Keep independent content
review, recomputable scores, hard eligibility gates and publication readback
as separate checks. The self-test is a minimal credential-free fixture and
executable schema example, not evidence of improved research quality.

Evolution marker: correction, 2026-09-15, task090702. A fixed candidate-count
check passed despite an omitted supplied repository; earlier reading and
capability checks did not independently cover comparison membership or all
inherited feedback. Added this narrow checker rather than global AGENTS rules,
a new skill or changes to authentication/publication. Validation: same-count
seed substitution, missing feedback, wrong task section, stale source/article,
duplicate rows and unresolved feedback fixtures.

## Regression provenance

These boundaries were extracted from the 091001/091003 survey workflow:
authorized browser recovery after stale UI handles, tests-versus-unit-tests,
company-versus-product identity, partial implementation-versus-merged change,
and alternative product-family counts. Tests use synthetic, credential-free
examples. They demonstrate guard behavior, not live source recovery or measured
improvement across historical sessions.
