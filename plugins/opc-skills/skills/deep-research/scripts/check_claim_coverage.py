#!/usr/bin/env python3
"""Check exact report candidate coverage. This is not factual entailment.

Offsets are Unicode codepoints into UTF-8-decoded report text. An exclusion
review is an attributed assertion, not an authenticated reviewer signature.
"""
import argparse
import json
from pathlib import Path
from extract_claims import scan_blocks, text_hash, compute_claim_id, read_jsonl


def disposition_hash(block):
    return text_hash(json.dumps({k: v for k, v in block.items() if k != 'review'},
                                ensure_ascii=False, sort_keys=True, separators=(',', ':')))


def coverage_hash(coverage):
    clean = {k: v for k, v in coverage.items() if k != 'semantic_review'}
    return text_hash(json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


def reviewed(block, coverage):
    review = block.get('review')
    if not isinstance(review, dict):
        return False
    return bool(coverage.get('author') and review.get('reviewer') != coverage['author']
                and all(isinstance(review.get(k), str) and review[k].strip()
                        for k in ('reviewer', 'rationale', 'reviewed_at'))
                and review.get('status') == 'approved'
                and review.get('report_sha256') == coverage['report_sha256']
                and review.get('disposition_sha256') == disposition_hash(block))


def check(report, claims, coverage):
    errors, pending = [], []
    digest = text_hash(report)
    if not isinstance(coverage, dict):
        return {'status': 'fail', 'errors': ['coverage must be an object'], 'machine_complete': False, 'semantic_complete': False}
    if coverage.get('schema_version') != 'claim-coverage-v1':
        errors.append('invalid coverage schema_version')
    if coverage.get('offset_unit') != 'unicode-codepoint':
        errors.append('invalid offset unit')
    if coverage.get('report_sha256') != digest:
        errors.append('stale report hash')
    expected = scan_blocks(report)
    if not any(b['kind'] == 'candidate' for b in expected):
        errors.append('no report candidates')
    entries = coverage.get('blocks')
    if not isinstance(entries, list) or not all(isinstance(b, dict) for b in entries):
        entries = []
        errors.append('invalid blocks')
    index = {}
    for block in entries:
        bid = block.get('block_id')
        if bid in index:
            errors.append('duplicate coverage block')
        index[bid] = block
    if set(index) != {b['block_id'] for b in expected}:
        errors.append('missing or extra report blocks')
    claim_index = {}
    for claim in claims:
        cid = claim.get('claim_id')
        if not cid or cid in claim_index:
            errors.append('missing or duplicate claim identity')
        claim_index[cid] = claim
    for candidate in expected:
        block = index.get(candidate['block_id'])
        if block is None:
            continue
        bid = candidate['block_id']
        for key in ('start', 'end', 'source_sha256', 'section_id', 'kind', 'table_header'):
            if block.get(key) != candidate.get(key):
                errors.append(f'{bid}: invalid location/hash/context ({key})')
        disposition = block.get('disposition')
        ids = block.get('claim_ids')
        if not isinstance(ids, list) or not all(isinstance(cid, str) for cid in ids):
            errors.append(f'{bid}: invalid claim_ids')
            continue
        if candidate['kind'] == 'structural':
            if disposition != 'structural' or ids or block.get('reason') != candidate['reason']:
                errors.append(f'{bid}: invalid structural disposition')
            continue
        if disposition == 'claim-linked':
            target_id = compute_claim_id(candidate['section_id'], candidate['text'])
            if ids != [target_id] or target_id not in claim_index:
                errors.append(f'{bid}: missing or mismatched claim reference')
                continue
            claim = claim_index[target_id]
            if claim.get('text') != candidate['text'] or claim.get('section_id') != candidate['section_id']:
                errors.append(f'{bid}: claim text/section mismatch')
            if claim.get('claim_type', 'factual') != 'factual' and not reviewed(block, coverage):
                pending.append(f'{bid}: non-factual classification requires independent review')
        elif disposition in ('non-factual', 'excluded'):
            if ids or not isinstance(block.get('reason'), str) or not block['reason'].strip():
                errors.append(f'{bid}: exclusion requires reason and no claim links')
            if not reviewed(block, coverage):
                pending.append(f'{bid}: exclusion review missing, self-authored or stale')
        else:
            pending.append(f'{bid}: unresolved disposition')
    machine_complete = not errors and not pending
    review = coverage.get('semantic_review', {})
    semantic_complete = bool(machine_complete and isinstance(review, dict)
        and coverage.get('author') and review.get('reviewer') != coverage['author']
        and all(isinstance(review.get(k), str) and review[k].strip() for k in ('reviewer', 'rationale', 'reviewed_at'))
        and review.get('status') == 'approved'
        and review.get('report_sha256') == digest
        and review.get('coverage_sha256') == coverage_hash(coverage)
        and review.get('claims_sha256') == text_hash(json.dumps(claims, ensure_ascii=False, sort_keys=True, separators=(',', ':'))))
    return {'status': 'fail' if errors else ('needs_review' if pending else 'pass'),
            'machine_complete': machine_complete, 'semantic_complete': semantic_complete,
            'report_sha256': digest, 'candidate_count': sum(b['kind'] == 'candidate' for b in expected),
            'block_count': len(expected), 'errors': errors, 'pending': pending,
            'boundary': 'Candidate coverage, not factual support; semantic completeness needs independent hash-bound review.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--claims', required=True, type=Path)
    parser.add_argument('--coverage', required=True, type=Path)
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--require-semantic-review', action='store_true')
    args = parser.parse_args()
    try:
        # read_bytes preserves source offsets and hashes even with CRLF input.
        report = args.report.read_bytes().decode('utf-8')
        if not args.claims.is_file():
            raise ValueError('missing claims ledger')
        result = check(report, read_jsonl(str(args.claims)), json.loads(args.coverage.read_text()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        result = {'status': 'fail', 'machine_complete': False, 'semantic_complete': False, 'errors': [str(exc)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int((args.strict and not result['machine_complete'])
               or (args.require_semantic_review and not result['semantic_complete'])
               or result['status'] == 'fail')


if __name__ == '__main__':
    raise SystemExit(main())
