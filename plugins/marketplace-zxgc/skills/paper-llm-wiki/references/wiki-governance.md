# Wiki Governance

Large LLM wikis fail when users cannot see where a page sits in the knowledge system. Governance is not cosmetic; it preserves navigation, maintenance, and trust.

## Core Rules

- The homepage is a map, but page navigation is the daily interface.
- The mapping table is the skeleton; page navigation is the flesh.
- Every important page should answer:
  - where am I in the system?
  - what is above me?
  - what is beside me?
  - what can I drill into?
- Link descriptions should state page positioning, not just summarize content.
- After adding navigation links, verify the relative paths exist.

## Governance Layers

1. Homepage hierarchy
   - global overview
   - subsystem or topic entries
   - architecture topics
   - domain insights
   - decisions and source pages

2. Mapping table
   - paper topic x business/topic page
   - strength of relationship
   - layer labels
   - source pages and evidence paths

3. Page navigation
   - upper-level overview pages
   - same-level pages
   - downstream topics
   - source or evidence pages

4. Link health
   - every relative markdown link points to an existing file;
   - every major page is reachable from the index or a mapped page;
   - orphan pages are either fixed or intentionally marked.

## Page Navigation Template

```markdown
## Page Navigation

Upper:
- [<overview>](../wiki/<overview>.md) - positions this page in the system-level tradeoff map.

Peers:
- [<peer>](<peer>.md) - sibling entry for adjacent subsystem constraints.

Downstream:
- [<topic>](../wiki/<topic>.md) - deeper topic that receives constraints from this page.
```

Adapt labels to the page type. Insight pages, decision pages, architecture pages, and source pages should not all use the same categories if their role differs.

## Positioning Notes

Good positioning note:

```text
电控主入口，承接功率模块、寄生电感、热-EMI-寿命约束。
```

Weak content summary:

```text
电控硬件知识页。
```

The note should tell readers why this page exists in the graph and where to go next.

## Audit Questions

- Can a user enter from any major page and know the layer?
- Does every major page have a path upward, sideways, and downward when applicable?
- Is there a paper-to-business/topic mapping table?
- Are source pages separated from synthesis and wiki pages?
- Are unresolved conflicts visible instead of hidden in polished prose?
- Are broken links checked after each navigation edit?
