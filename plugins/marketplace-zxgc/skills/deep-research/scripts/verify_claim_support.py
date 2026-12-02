#!/usr/bin/env python3
"""
Claim-Support Verification — checks whether evidence supports claims.

CLI subcommands:
  verify       Check all claims against evidence, update support_status
  report       Generate a support verification summary

Version 1 is deterministic and cheap: entity, number, date, and
lexical-overlap checks over stored evidence. No LLM calls.

Strict mode rejects every unresolved factual claim. Lexical overlap is only
a retrieval signal, never semantic entailment. Supported requires a hash-bound
semantic review; deterministic conflict checks cannot be overridden by review.
Synthesis/recommendation need traceability but softer thresholds.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# JSONL helpers
# ---------------------------------------------------------------------------

def read_jsonl(path: str) -> list[dict]:
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: str, rows: list[dict]) -> None:
    with open(path, 'w') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')


# ---------------------------------------------------------------------------
# Support verification logic
# ---------------------------------------------------------------------------

# CJK prose may touch a number directly. ASCII identifiers and decimal tails
# must not become separate numbers (e.g. version1.209 must not yield 209).
NUMBER_RE = re.compile(
    r'(?<![A-Za-z0-9_.])(?:(?P<version>\d+(?:\.\d+){2,})|'
    r'(?P<value>[+\-−]?(?:\d+(?:\.\d+)?|\.\d+)))'
    r'(?P<unit>[ \t]*(?:%|[xX](?![A-Za-z_]|-[A-Za-z])))?(?!\d|\.\d)'
)

# Extract year-like numbers
YEAR_RE = re.compile(r'\b(?:19|20)\d{2}\b')

# Extract capitalized entities (naive NER)
ENTITY_RE = re.compile(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b')

# Common stop entities to ignore
STOP_ENTITIES = frozenset([
    'The', 'This', 'That', 'These', 'However', 'Furthermore',
    'Moreover', 'Additionally', 'Therefore', 'Nevertheless',
])


def extract_tokens(text: str) -> set[str]:
    """Extract significant lowercase tokens (>3 chars)."""
    words = re.findall(r'\b[a-z]{4,}\b', text.lower())
    return set(words)


def extract_numbers(text: str) -> set[str]:
    """Canonicalize decimal spelling without float/context rounding or unit loss.

    This is numeric tokenization, not entity/metric alignment or entailment.
    Percentage and multiplier suffixes remain distinct from absolute values.
    """
    values = set()
    for match in NUMBER_RE.finditer(text):
        suffix = (match.group('unit') or '').strip().lower()
        if match.group('version'):
            # Multi-dot versions are opaque identities, not decimal fractions.
            values.add(match.group('version') + suffix)
            continue
        raw = match.group('value').replace('−', '-')
        integer, _, fraction = raw.lstrip('+-').partition('.')
        integer = integer.lstrip('0') or '0'
        fraction = fraction.rstrip('0')
        number = integer + ('.' + fraction if fraction else '')
        if raw.startswith('-') and number != '0':
            number = '-' + number
        values.add(number + suffix)
    return values


def extract_years(text: str) -> set[str]:
    """Extract year mentions."""
    return set(YEAR_RE.findall(text))


def extract_entities(text: str) -> set[str]:
    """Extract capitalized entity mentions."""
    ents = set(ENTITY_RE.findall(text))
    return ents - STOP_ENTITIES


def compute_support_score(claim_text: str, evidence_quotes: list[str]) -> tuple[str, float, str]:
    """
    Compute support status for a claim given its linked evidence quotes.

    Returns (status, score, notes).
    Score range: 0.0 to 1.0 is lexical similarity only, not entailment.
    """
    if not evidence_quotes:
        return ('unsupported', 0.0, 'no evidence linked')

    claim_tokens = extract_tokens(claim_text)
    claim_numbers = extract_numbers(claim_text)
    claim_years = extract_years(claim_text)
    claim_entities = extract_entities(claim_text)

    best_score = 0.0
    best_notes = []

    for quote in evidence_quotes:
        ev_tokens = extract_tokens(quote)
        ev_numbers = extract_numbers(quote)
        ev_years = extract_years(quote)
        ev_entities = extract_entities(quote)

        # Token overlap (Jaccard-like)
        if claim_tokens:
            token_overlap = len(claim_tokens & ev_tokens) / len(claim_tokens)
        else:
            token_overlap = 0.0

        # Number match
        if claim_numbers:
            number_match = len(claim_numbers & ev_numbers) / len(claim_numbers)
        else:
            number_match = 1.0  # No numbers to check

        # Year match
        if claim_years:
            year_match = len(claim_years & ev_years) / len(claim_years)
        else:
            year_match = 1.0

        # Entity match
        if claim_entities:
            entity_match = len(claim_entities & ev_entities) / len(claim_entities)
        else:
            entity_match = 1.0

        # Weighted composite
        score = (
            0.4 * token_overlap +
            0.25 * number_match +
            0.15 * year_match +
            0.2 * entity_match
        )

        if score > best_score:
            best_score = score
            best_notes = []
            if token_overlap < 0.3:
                best_notes.append('low lexical overlap')
            if claim_numbers and number_match < 0.5:
                best_notes.append('number mismatch')
            if claim_years and year_match < 1.0:
                best_notes.append('year mismatch')
            if claim_entities and entity_match < 0.3:
                best_notes.append('entity mismatch')

    conflicts = sorted({reason for quote in evidence_quotes
                        for reason in conflict_reasons(claim_text, quote)})
    if conflicts:
        return ('unsupported', round(best_score, 3), '; '.join(conflicts))
    notes = '; '.join(best_notes + ['lexical similarity only; semantic review required'])
    return ('needs_review', round(best_score, 3), notes)


def conflict_reasons(claim: str, quote: str) -> list[str]:
    """Conservative screening, not a complete contradiction detector."""
    reasons = []
    up = r'\b(?:increase\w*|improv\w*|rose|rise\w*|higher)\b|提高|增加|上升'
    down = r'\b(?:decrease\w*|declin\w*|fell|fall\w*|lower\w*|reduc\w*)\b|降低|减少|下降'
    negation = r'\b(?:not|never|no|cannot|without)\b|n[’\']t\b|没有|未能|并非|不支持'
    c, q = claim.lower(), quote.lower()
    if ((re.search(up, c) and re.search(down, q)) or
            (re.search(down, c) and re.search(up, q))):
        reasons.append('direction conflict')
    if bool(re.search(negation, c)) != bool(re.search(negation, q)):
        reasons.append('negation conflict')
    cy, qy = extract_years(claim), extract_years(quote)
    if cy and qy and not cy.issubset(qy):
        reasons.append('year conflict')
    cn, qn = extract_numbers(claim), extract_numbers(quote)
    if cn and qn and not cn.issubset(qn):
        reasons.append('number conflict')
    unit_pattern = r'\d+(?:\.\d+)?\s*(%|percent\b|ms\b|s\b|seconds?\b|milliseconds?\b|GB\b|MB\b|kg\b|million\b|billion\b|万元|亿元|毫秒|秒|个百分点)'
    aliases = {'percent': '%', 'second': 's', 'seconds': 's', '秒': 's',
               'millisecond': 'ms', 'milliseconds': 'ms', '毫秒': 'ms'}
    units = lambda text: {aliases.get(u, u) for u in re.findall(unit_pattern, text)}
    cu, qu = units(claim), units(quote)
    if cu and qu and cu != qu:
        reasons.append('unit conflict')
    date_pattern = r'\b\d{4}-\d{2}(?:-\d{2})?\b|\bQ[1-4]\b'
    cd, qd = set(re.findall(date_pattern, claim)), set(re.findall(date_pattern, quote))
    if cd and qd and not cd.issubset(qd):
        reasons.append('time conflict')
    return reasons


def claim_hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def evidence_hash(rows: list[dict]) -> str:
    """Bind all content and provenance of the effective evidence set."""
    serialized = sorted({json.dumps(row, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')) for row in rows})
    return claim_hash('\n'.join(serialized))


def apply_semantic_review(claim: dict, rows: list[dict], status: str) -> tuple[str, str]:
    review = claim.get('semantic_review')
    if not isinstance(review, dict):
        return status, 'no semantic review'
    if (review.get('claim_sha256') != claim_hash(claim['text']) or
            review.get('evidence_sha256') != evidence_hash(rows)):
        return 'needs_review', 'stale semantic review: claim/evidence hash mismatch'
    if not all(isinstance(review.get(k), str) and review[k].strip()
               for k in ('reviewer', 'rationale', 'reviewed_at')):
        return 'needs_review', 'semantic review missing provenance or rationale'
    verdict = review.get('verdict')
    if verdict not in ('supported', 'partial', 'unsupported', 'needs_review'):
        return 'needs_review', 'invalid semantic review verdict'
    if status == 'unsupported' or not rows:
        return 'unsupported', 'semantic review cannot override evidence conflict/missing evidence'
    return verdict, 'hash-bound semantic review: ' + review['rationale']


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_verify(args: argparse.Namespace) -> None:
    """Verify all claims against evidence, update claims.jsonl."""
    claims_path = os.path.join(args.dir, 'claims.jsonl')
    evidence_path = os.path.join(args.dir, 'evidence.jsonl')
    sources_path = os.path.join(args.dir, 'sources.jsonl')
    receipts_path = os.path.join(args.dir, 'analysis_receipts.jsonl')

    claims = read_jsonl(claims_path)
    evidence = read_jsonl(evidence_path)
    sources = read_jsonl(sources_path)
    receipts = read_jsonl(receipts_path)

    # Invalid/absent input is not a successful verification of zero claims.
    if not claims:
        print(json.dumps({'status': 'fail', 'verified': 0,
                          'errors': ['claims.jsonl is missing or empty']}))
        sys.exit(1)

    # Preserve conflicting input verbatim rather than picking a convenient row.
    for label, rows, key in [('claim', claims, 'claim_id'),
                             ('evidence', evidence, 'evidence_id'),
                             ('source', sources, 'source_id')]:
        identities = {}
        for row in rows:
            identity = row.get(key)
            if not identity or (identity in identities and identities[identity] != row):
                print(json.dumps({'status': 'fail', 'verified': 0,
                                  'errors': [f'missing or conflicting {label} id: {identity}']}))
                sys.exit(1)
            identities[identity] = row
    source_ids = {source['source_id'] for source in sources}
    source_by_id = {source['source_id']: source for source in sources}
    receipt_by_id = {receipt.get('receipt_id'): receipt for receipt in receipts
                     if receipt.get('receipt_id')}

    # Build evidence index by source_id
    ev_by_source: dict[str, list[str]] = {}
    ev_by_id: dict[str, dict] = {}
    for ev in evidence:
        sid = ev.get('source_id', '')
        eid = ev.get('evidence_id', '')
        ev_by_source.setdefault(sid, []).append(ev.get('quote', ''))
        ev_by_id[eid] = ev

    # Deduplicate claims
    seen = set()
    unique_claims = []
    for c in claims:
        cid = c.get('claim_id')
        if cid not in seen:
            seen.add(cid)
            unique_claims.append(c)

    verified = 0
    updated_claims = []

    for claim in unique_claims:
        claim_type = claim.get('claim_type', 'factual')

        # Gather evidence for this claim
        cited_ids = claim.get('cited_source_ids', [])
        evidence_ids = claim.get('evidence_ids', [])

        # Collect evidence quotes from linked evidence_ids
        linked_rows = []
        for eid in evidence_ids:
            if eid in ev_by_id:
                linked_rows.append(ev_by_id[eid])

        # Also gather from cited sources
        if not evidence_ids:
            linked_rows.extend(ev for ev in evidence if ev.get('source_id') in cited_ids)
        quotes = [ev.get('quote', '') for ev in linked_rows if ev.get('quote', '').strip()]
        claim.pop('_support_score', None)
        claim.pop('_support_notes', None)

        if not quotes and not cited_ids and not evidence_ids:
            # No links at all
            if claim_type == 'speculation':
                claim['support_status'] = 'supported'  # Speculation doesn't need evidence
            else:
                claim['support_status'] = 'unsupported'
        elif not quotes:
            # Has cited sources but no evidence captured yet
            claim['support_status'] = 'needs_review'
        else:
            status, score, notes = compute_support_score(claim['text'], quotes)
            claim['support_status'] = status
            claim['_support_score'] = score
            claim['_support_notes'] = notes

        if quotes:
            status, review_note = apply_semantic_review(claim, linked_rows, claim['support_status'])
            claim['support_status'] = status
            claim['_support_notes'] = claim.get('_support_notes', '') + '; ' + review_note
        if any(eid not in ev_by_id for eid in evidence_ids):
            claim['support_status'] = 'needs_review'
            claim['_support_notes'] = 'missing linked evidence id'
        identity_issues = []
        if any(sid not in source_ids for sid in cited_ids):
            identity_issues.append('cited source missing from registry')
        if any(ev.get('source_id') not in source_ids for ev in linked_rows):
            identity_issues.append('evidence source missing from registry')
        if cited_ids and any(ev.get('source_id') not in cited_ids for ev in linked_rows):
            identity_issues.append('evidence source does not match cited source identity')
        if identity_issues:
            claim['support_status'] = 'needs_review'
            claim['_support_notes'] = '; '.join(filter(None, [claim.get('_support_notes'), *identity_issues]))

        provenance_issues = []
        hard_conflicts = []
        claim_plan = claim.get('plan_version')
        if claim.get('validity_status') == 'invalid':
            hard_conflicts.append('claim is invalid for the current plan')
        elif claim.get('validity_status') == 'recheck':
            provenance_issues.append('claim requires recheck')
        if claim.get('conflict_ids'):
            hard_conflicts.append('claim has unresolved evidence conflicts')
        for ev in linked_rows:
            if ev.get('validity_status') == 'invalid':
                hard_conflicts.append('linked evidence is invalid')
            elif ev.get('validity_status') == 'recheck':
                provenance_issues.append('linked evidence requires recheck')
            if ev.get('conflict_ids'):
                hard_conflicts.append('linked evidence has unresolved conflicts')
            if (claim_plan and ev.get('plan_version') and
                    claim_plan != ev.get('plan_version')):
                provenance_issues.append('claim and evidence plan_version differ')
            if (claim_plan or ev.get('plan_version')) and not ev.get('locator'):
                provenance_issues.append('current-plan evidence is missing a source locator')
            source = source_by_id.get(ev.get('source_id'))
            if not source:
                continue
            if (source.get('access_class') in {'private', 'restricted'} and
                    source.get('permission_status') != 'authorized'):
                hard_conflicts.append('source permission is not authorized')
            if source.get('fetch_status') in {'not_attempted', 'blocked', 'failed', 'stale'}:
                provenance_issues.append('source fetch status is not current and available')
            if (claim_plan and source.get('plan_version') and
                    claim_plan != source.get('plan_version')):
                provenance_issues.append('claim and source plan_version differ')

        receipt_id = claim.get('analysis_receipt_id')
        if receipt_id:
            receipt = receipt_by_id.get(receipt_id)
            if not receipt:
                provenance_issues.append('analysis receipt is missing')
            elif receipt.get('status') != 'current':
                provenance_issues.append('analysis receipt is not current')
            elif claim_plan and receipt.get('plan_version') != claim_plan:
                provenance_issues.append('analysis receipt belongs to another plan_version')
        for ev in linked_rows:
            evidence_receipt = ev.get('analysis_receipt_id')
            if evidence_receipt and evidence_receipt not in receipt_by_id:
                provenance_issues.append('evidence analysis receipt is missing')

        if provenance_issues:
            claim['support_status'] = 'needs_review'
            claim['_support_notes'] = '; '.join(filter(None, [
                claim.get('_support_notes'), *sorted(set(provenance_issues))]))
        if hard_conflicts:
            claim['support_status'] = 'unsupported'
            claim['_support_notes'] = '; '.join(filter(None, [
                claim.get('_support_notes'), *sorted(set(hard_conflicts))]))

        verified += 1
        updated_claims.append(claim)

    # Rewrite claims.jsonl with updated statuses
    write_jsonl(claims_path, updated_claims)

    # Compute summary
    status_counts = Counter(c.get('support_status') for c in updated_claims)
    factual_unsupported = sum(
        1 for c in updated_claims
        if c.get('claim_type', 'factual') == 'factual' and c.get('support_status') == 'unsupported'
    )
    total_factual = sum(1 for c in updated_claims if c.get('claim_type', 'factual') == 'factual')
    factual_unresolved = sum(1 for c in updated_claims
                             if c.get('claim_type', 'factual') == 'factual'
                             and c.get('support_status') != 'supported')

    # Strict mode: fail if any factual claim is unsupported
    passed = True
    if args.strict and factual_unresolved > 0:
        passed = False

    print(json.dumps({
        'status': 'pass' if passed else 'fail',
        'verified': verified,
        'support_status_counts': dict(status_counts),
        'factual_unsupported': factual_unsupported,
        'factual_unresolved': factual_unresolved,
        'total_factual': total_factual,
        'unsupported_rate': round(factual_unsupported / max(total_factual, 1), 3),
    }, indent=2))

    if not passed:
        sys.exit(1)


def cmd_report(args: argparse.Namespace) -> None:
    """Generate human-readable support verification report."""
    claims_path = os.path.join(args.dir, 'claims.jsonl')
    claims = read_jsonl(claims_path)

    # Deduplicate
    seen = set()
    unique = []
    for c in claims:
        cid = c.get('claim_id')
        if cid not in seen:
            seen.add(cid)
            unique.append(c)

    lines = ['# Claim Support Verification Report', '']

    # Summary
    status_counts = Counter(c.get('support_status') for c in unique)
    type_counts = Counter(c.get('claim_type') for c in unique)
    lines.append(f'**Total claims:** {len(unique)}')
    lines.append(f'**By type:** {dict(type_counts)}')
    lines.append(f'**By status:** {dict(status_counts)}')
    lines.append('')

    # Unsupported factual claims (the failures)
    unsupported_factual = [
        c for c in unique
        if c.get('claim_type', 'factual') == 'factual' and c.get('support_status') != 'supported'
    ]
    if unsupported_factual:
        lines.append('## Unsupported/Review-needed Factual Claims')
        lines.append('')
        for c in unsupported_factual:
            lines.append(f'- [{c["support_status"]}] `{c["section_id"]}`: {c["text"][:100]}...')
            if c.get('_support_notes'):
                lines.append(f'  Notes: {c["_support_notes"]}')
        lines.append('')

    # All clear
    if not unsupported_factual:
        lines.append('## All factual claims have adequate support.')
        lines.append('')

    print('\n'.join(lines))


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        prog='verify_claim_support',
        description='Claim-support verification for deep-research v3.0',
    )
    sub = parser.add_subparsers(dest='command', required=True)

    # verify
    p_ver = sub.add_parser('verify', help='Verify claims against evidence')
    p_ver.add_argument('--dir', required=True, help='Run directory')
    p_ver.add_argument('--strict', action='store_true', help='Exit 1 if any factual claim is unresolved')

    # report
    p_rep = sub.add_parser('report', help='Generate verification report')
    p_rep.add_argument('--dir', required=True, help='Run directory')

    args = parser.parse_args()
    dispatch = {
        'verify': cmd_verify,
        'report': cmd_report,
    }
    dispatch[args.command](args)


if __name__ == '__main__':
    main()
