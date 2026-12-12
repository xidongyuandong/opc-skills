# Codex CLI research execution and web-quality comparison

This is an execution contract for the active research agent, not a wrapper that
calls the private ChatGPT research service. It augments the canonical confirmed
plan, evidence store, run control and quality gates; it adds no second planner.

## What is public about the web product

The official [ChatGPT research guide](https://help.openai.com/en/articles/10500283-deep-research-in-chatgpt)
documents outcome clarification, source selection, a reviewable plan, interruptible
progress, read access to eligible connected apps, and source-linked reports.
Public web and uploaded files are default sources. Connected sources depend on
account, workspace, role, app capability, provider permissions and, when needed,
individual authorization. It explicitly excludes app write actions from research.
The public guide does not identify the complete current internal scheduler,
exact model IDs, retrieval stack or model prompts. API tools are publicly
documented capabilities, not proof of the web backend implementation.

The [API research guide](https://developers.openai.com/api/docs/guides/deep-research)
documents search, file retrieval, MCP and code analysis. Its retired model
examples and `require_approval=never` rule belong to that legacy workflow.
Check current model/tool compatibility before using an API implementation.
Do not transfer its approval setting to CLI MCPs or private data indiscriminately.

## Execute through the current runtime

1. Freeze the canonical research brief and its question tree. Human confirmation
   remains the existing one-plan gate. Keep public queries separate from private
   queries. Declare the exact private systems required; do not treat "cloud drive"
   as automatically meaning Google Drive, SharePoint or a user's Lark Drive.
2. Inspect callable tools and record a real bounded search and a body fetch for
   each required source class. `doctor` only inventories local MCP configuration.
   Configuration and login success are not live tool/document access evidence.
3. Prefer the native research tool if actually exposed, compatible and authorized.
   A ChatGPT settings URL, connector name or catalog membership does not expose
   a CLI invocation API. Do not invent an endpoint, copy browser cookies or use
   unverified private APIs. If unavailable, execute the local evidence loop.
4. Use Firecrawl for public discovery/body extraction when working; check returned
   domains yourself. Use a verified alternative for a failed public provider.
   Use Context7 for library docs and confirm important current facts in fetched
   official pages; indexed snippets may retain obsolete examples. Follow browser,
   PDF/OCR and crawl owners for those source surfaces when necessary.
5. For private systems, use the authenticated owner: e.g. Feishu preflight →
   lark-shared → lark-doc. Verify identity, required scope and one actual target
   body. Authenticate users for personal search/Drive when required. Bot readiness
   does not prove personal document search or target access. No external writes.
6. Process authorization gaps individually: identify the service and minimum read
   scope; let the user complete consent/credential entry; rerun the failed read
   in a refreshed client and record its result. Do not request keys in chat.
   Do not broaden permission to write/send/admin to improve research.
7. After each retrieval round, persist source identity, dated body evidence and
   exact locators. Run the source eligibility guard before adopting evidence.
   Update question coverage and contradictions, then choose the next named gap:
   focused query, missing body recovery, stronger source, independent evidence,
   reproducible calculation, or synthesis repair. Counts and runtime are budgets,
   not quality criteria. Report budgets exhausted as partial with consequences.
8. Compose one integrated report from the evidence, explain mechanisms and
   limitations, and write the summary last. Run existing citation, whole-report
   claim coverage, support and reader-quality checks. Preserve actual reviewer
   attribution; do not manufacture independent review identities or pass receipts.
   Record public activity events/checkpoints, not private chain-of-thought.

## Read-only capability checks

Requires Python 3.11+; use an existing compatible interpreter. No installation,
credential changes, network calls, or configuration mutations occur here.
Resolve `RESEARCH_SKILL_ROOT` to the canonical directory used by the compatibility
entry (usually `$HOME/.agents/skills/deep-research`).

```bash
python3.11 "$RESEARCH_SKILL_ROOT/scripts/research_capabilities.py" doctor
python3.11 "$RESEARCH_SKILL_ROOT/scripts/research_capabilities.py" audit --input "$RUN_DIR/capabilities.json"
python3.11 "$RESEARCH_SKILL_ROOT/scripts/research_capabilities.py" guard --input "$RUN_DIR/source-eligibility.json" --root "$RUN_DIR"
```

`capabilities.json` records `required` and `observations`. Supported requirements:
`public_search`, `public_fetch`, `private_search`, `private_fetch`, `local_files`,
`data_analysis`, `native_deep_research`. Each observation identifies `capability`,
`provider`, `status`, timezone-aware `tested_at`, and `evidence_ref` to the actual
probe record. `status` is `verified`, `configured`, `auth_failed`,
`permission_denied`, `unavailable`, `transport_failed`, or `not_tested`.
Private observations additionally need `identity`, `scope_verified: true` and
`target_access_verified: true`. A verified alternative can satisfy a capability
while the failed provider remains in `auth_queue`. Freshness defaults to 24 hours;
use `--max-age-hours` deliberately if a different receipt age is acceptable.

`source-eligibility.json` contains `policy` and `sources`. Policy fields are
`allowed_domains` for public sources (empty means unrestricted public sources)
and `private_providers` for explicitly approved authenticated owners. Each source
needs `source_id`, `url`, `final_url` if redirected, `access_class: public|private`,
`retrieved_at`, relative `body_path`, and the snapshot's `content_sha256`.
Private sources also need `provider`, `authorized: true`, `identity` and
`target_access_verified: true`. Keep snapshots/receipts within the run root and
persist only task-authorized relevant excerpts when full-body export is unnecessary.
The guard rejects domain lookalikes, off-policy redirects, authentication paths,
unknown access classes, empty bodies, stale hashes, and outside-root paths.
It is not a network firewall, generic login-content detector, factual-support
verifier, or authenticated proof of the attributed permission assertions.

These commands return exit 1 on required gaps or invalid inputs, without printing
body text, credentials or source URLs. Capability `ready` means the attributed
probe set covers the requested capabilities. Guard `ready` means source
eligibility checks pass. Neither means the research or semantic review is complete.

## Demonstrating parity rather than assuming it

Reuse `reference/quality-gates.md` and `scripts/check_report_comparison.py`.
Bind A = old CLI report, B = revised CLI report, C = user-approved web report by
SHA-256. A settings URL is not C. Freeze the question, date cutoff, task scope,
allowed private sources, baseline procedure and reader purpose before scoring.
Record model identity as unknown if it is unobserved; never infer the active
model from the configured default. Record source-pool and writer/reviewer exposure.

Use dimensions: question coverage, current/authoritative sources, actual body
reading and accurate locators, private-source coverage, mechanism depth,
counterevidence and uncertainty, reproducible numeric analysis when applicable,
decision usefulness, and factual support. Every applicable dimension needs an
attributed assessment with report/source locators. Mark `better`, `equivalent`,
`worse`, `missing`, `not_comparable` or `unproven`; source count and length are
diagnostics. An unresolved dimension blocks an unconditional no-worse claim.
Use multiple predeclared topics and blinded/independent review for general
quality equivalence; a one-topic example only supports that artifact's result.

## Recovery and portability

If a runtime has no browser surface, provide the source owner's ordinary login
or device-flow handoff; do not automate through browser cookies or private HTTP.
After MCP credential changes, reconnect/restart the relevant CLI client before
testing so the inherited environment is refreshed. Preserve working providers.
Use per-run `web_search="live"` only when current-source retrieval requires it;
do not assume a missing config value means search is disabled. Keep model,
reasoning effort, permission profile and tool budgets recorded for comparison.
Do not silently weaken sandbox/approval controls or change the global model.
