# Research Evidence Funnel Contract

Use this contract for paper/blog landscapes, metric or protocol adoption
surveys, source-list expansion, and claims such as `Top N`, `最常用`, `最权威`,
`全量`, or `穷举`. It prevents one convenient count from standing in for a
different research question.

## Required stages

Preserve one row per canonical candidate through these stages:

| Stage | Required evidence | What it does not prove |
| --- | --- | --- |
| `discovered` | query, page/cursor, rank and retrieval time | unique identity or relevance |
| `canonical_candidate` | stable paper/source id and duplicate links | eligibility, readability or adoption |
| `eligibility_reviewed` | theme fit, source role, first-public date and exclusion reason | body read or metric use |
| `body_available` | source URL, retrieval receipt and body hash when retained | semantic reading or originality |
| `scope_read` | reviewed sections, end boundary and image status | full-body or full-metric inventory |
| `adoption_reviewed` | evaluated object, exact variant, execution mode, locator and verdict | independent study-family count |
| `family_reviewed` | independent study-family id and duplicate/derivative relation | global authority or prevalence |

Every row keeps unresolved status and decision impact. Dropping blocked,
duplicate, out-of-scope, or unread candidates from the denominator changes the
question and requires a new contract version.

## Denominator and coverage receipt

Before synthesis, record:

- candidate universe and cutoff date;
- deduplication unit: URL, canonical work, original article, study family, or
  metric-family claim;
- query list, pagination/cursor bounds, and per-query coverage status of
  `complete`, `partial`, or `unknown`;
- included, excluded, duplicate, blocked, unresolved, and unreviewed counts;
- source/article count, canonical-work count, independent study-family count,
  and metric-family claim count as separate fields.

Do not sum overlapping query totals. Do not call a bounded candidate set
`全量` or `穷举` while pages, cursors, identities, dates, bodies, or review rows
remain unresolved. `最常用`, `最权威`, and global `Top N` require a defined
census universe and a reproducible ranking rule. Without that evidence, state
the bounded project recommendation and what additional census would change it.

## Reading and adoption receipt

A successful download, page hash, parsed Markdown, or `text_extracted` state is
an availability receipt. It is not a semantic reading receipt. Record the
actual section span and image coverage. Reading selected sections is
`scope_read`; it cannot be relabeled as full-body reading or a full-metric
inventory.

An adoption row must name:

- the evaluated object, such as retrieved item, generated answer, citation,
  trajectory, conversation, or end task;
- the exact metric/protocol variant and aggregation rule;
- execution mode, such as static dataset, single-turn, multi-turn, online,
  human review, model judge, or tool-using agent;
- source locator and whether the source actually executes/reports the metric,
  merely mentions it, or is silent.

Do not merge the same metric name across different objects or modes. One final
answer is not proof of one retrieval, model call, tool call, or fixed budget.
The current project's configured metrics are a local design choice until a
separate public-adoption review supports a broader claim.

## Source-owner recovery

When generic retrieval fails for `mp.weixin.qq.com`, route the URL to
`read-wechat-articles`. Consume its handoff fields for read status, publisher,
originality evidence, first-public date, body completeness/hash, image coverage,
failure/retry state, and unresolved gaps. A recovered body re-enters the funnel
at `body_available`; eligibility, originality, adoption and family independence
still need their own review.

## Minimum synthesis boundary

The report must tell the reader which number answers which question. Source
volume supports workload/coverage reporting. Independent study families support
evidence diversity. Adoption rows support claims about what was actually used.
None of these counts alone proves popularity, authority, completeness, or the
best metric for the current project.
