#!/usr/bin/env python3
"""Validate attributed three-report comparisons, not semantic truth.

The separately frozen contract supplies the denominator. No network or writes.
CLI --strict requires a consistent, reviewed non-inferiority verdict.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from collections import Counter


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_bound(base, item):
    if not isinstance(item, dict) or not nonempty(item.get('path')) or not re.fullmatch(r'[0-9a-f]{64}', item.get('sha256', '')):
        raise ValueError('invalid bound path/hash')
    path = (base / item['path']).resolve()
    data = path.read_bytes()
    if sha(data) != item['sha256']:
        raise ValueError('stale hash: ' + str(path))
    return data


def heading_spans(text):
    result, fence, offset, counts = [], None, 0, Counter()
    for raw in text.splitlines(keepends=True):
        line = raw.rstrip('\r\n')
        match = re.match(r'^\s*(`{3,}|~{3,})', line)
        if match:
            marker = match[1]
            if fence is None:
                fence = marker
            elif (marker[0] == fence[0] and len(marker) >= len(fence)
                  and re.fullmatch(r' {0,3}(`{3,}|~{3,})[ \t]*', line)):
                fence = None
        elif not fence and re.match(r'^#{1,6}\s+\S', line):
            heading = line.strip()
            counts[heading] += 1
            result.append({'heading': heading, 'occurrence': counts[heading],
                           'start': offset, 'body_start': offset + len(raw),
                           'level': len(heading) - len(heading.lstrip('#'))})
        offset += len(raw)
    for index, span in enumerate(result):
        span['own_end'] = result[index + 1]['start'] if index + 1 < len(result) else len(text)
        span['end'] = next((s['start'] for s in result[index + 1:] if s['level'] <= span['level']), len(text))
    return result


def headings(text):
    return [span['heading'] for span in heading_spans(text)]


def comparison_hash(obj):
    return sha(json.dumps({k: v for k, v in obj.items() if k != 'review'},
                          sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate(path):
    errors, pending = [], []
    try:
        path = Path(path).resolve()
        obj = json.loads(path.read_text(encoding='utf-8'))
        if obj.get('schema') != 'report-comparison.v1':
            raise ValueError('unsupported schema')
        contract = json.loads(load_bound(path.parent, obj['contract']))
        reports = {k: load_bound(path.parent, obj['reports'][k]).decode('utf-8') for k in ('A', 'B', 'C')}
        for key in reports:
            frozen_report = contract.get('reports', {}).get(key, {})
            actual_report = obj['reports'][key]
            if (frozen_report.get('sha256') != actual_report.get('sha256') or
                    not nonempty(frozen_report.get('path')) or
                    (path.parent / frozen_report['path']).resolve() != (path.parent / actual_report['path']).resolve()):
                errors.append(key + ': report identity differs from frozen contract')
        modules = contract['modules']
        if not modules or not all(isinstance(m, dict) for m in modules):
            raise ValueError('empty/invalid frozen module denominator')
        expected = {m['id']: m for m in modules}
        if len(expected) != len(modules):
            raise ValueError('duplicate frozen module id')
        requirements = contract['requirements']
        if not requirements or len(set(requirements)) != len(requirements):
            raise ValueError('invalid requirement denominator')
        rows = obj['modules']
        actual = {m['id']: m for m in rows}
        if len(actual) != len(rows) or set(actual) != set(expected):
            raise ValueError('missing/extra/duplicate comparison modules')
        review = obj.get('review', {})
        if review.get('comparison_sha256') != comparison_hash(obj):
            pending.append('comparison review missing or stale hash')
        if not all(nonempty(review.get(k)) for k in ('reviewer', 'reviewed_at', 'context_boundary')):
            pending.append('missing attributed comparison review')
        if review.get('status') != 'reviewed':
            pending.append('comparison not reviewed')
        if review.get('author') == review.get('reviewer') or not nonempty(review.get('author')):
            pending.append('non-author review absent')
        spans = {k: heading_spans(v) for k, v in reports.items()}
        universe = {k: {(s['heading'], s['occurrence']) for s in v} for k, v in spans.items()}
        covered = {k: set() for k in reports}
        requirement_coverage = set()
        judgments = {'better', 'equivalent', 'worse', 'missing', 'not_comparable', 'unproven'}
        for mid, row in actual.items():
            frozen = expected[mid]
            if row.get('requirements') != frozen.get('requirements'):
                errors.append(mid + ': changed requirement mapping')
            requirement_coverage.update(frozen.get('requirements', []))
            if type(frozen.get('applicable')) is not bool:
                errors.append(mid + ': applicability must be frozen boolean')
            for key in ('reason', 'change', 'implementation_means', 'attribution_boundary', 'remaining_gap'):
                if not nonempty(row.get(key)):
                    errors.append(mid + ': empty ' + key)
            for kind in ('old_comparison', 'exemplar_comparison'):
                if row.get(kind) not in judgments:
                    errors.append(mid + ': invalid ' + kind)
            if frozen.get('applicable'):
                if row.get('exemplar_comparison') not in ('better', 'equivalent'):
                    pending.append(mid + ': exemplar non-inferiority unproven')
                if row.get('old_comparison') in ('worse', 'missing', 'unproven', 'not_comparable'):
                    pending.append(mid + ': old report non-regression unproven')
            elif not nonempty(frozen.get('exclusion_reason')) or not nonempty(row.get('exclusion_review')):
                errors.append(mid + ': unreviewed applicability exclusion')
            for key in ('A', 'B', 'C'):
                locators = row.get('locators', {}).get(key)
                if not isinstance(locators, list):
                    errors.append(mid + ': missing ' + key + ' locators')
                    continue
                if not locators and not nonempty(row.get('absence_reasons', {}).get(key)):
                    errors.append(mid + ': empty locator without absence reason: ' + key)
                if frozen.get('applicable') and not locators:
                    pending.append(mid + ': applicable module missing ' + key + ' locator')
                    related = ('old_comparison',) if key == 'A' else (('exemplar_comparison',) if key == 'C' else ('old_comparison', 'exemplar_comparison'))
                    if any(row.get(name) not in ('missing', 'unproven', 'not_comparable') for name in related):
                        errors.append(mid + ': missing ' + key + ' locator contradicts judgment')
                for locator in locators:
                    if not isinstance(locator, dict):
                        errors.append(mid + ': invalid heading: ' + key)
                        continue
                    candidates = [s for s in spans[key] if s['heading'] == locator.get('heading')]
                    occurrence = locator.get('occurrence', 1 if len(candidates) == 1 else None)
                    selected = next((s for s in candidates if s['occurrence'] == occurrence), None)
                    if selected is None or type(occurrence) is not int:
                        errors.append(mid + ': missing/ambiguous heading occurrence: ' + key)
                        continue
                    covered[key].add((selected['heading'], occurrence))
                    quote = locator.get('quote')
                    # Match evidence within the selected heading's subtree, not anywhere.
                    section = reports[key][selected['body_start']:selected['end']]
                    if not nonempty(quote) or quote not in section:
                        errors.append(mid + ': quote not in selected section: ' + key)
            refs = row.get('evidence_refs', [])
            if not refs:
                pending.append(mid + ': missing evidence references')
            for ref in refs:
                load_bound(path.parent, ref)
        if requirement_coverage != set(requirements):
            errors.append('requirement universe not covered exactly')
        for key in reports:
            # Contract must list every heading, including explicit disposition of
            # non-substantive navigation headings. It cannot silently shrink scope.
            if Counter(contract['headings'][key]) != Counter(headings(reports[key])):
                errors.append(key + ': frozen heading universe mismatch')
            exclusions = contract.get('heading_exclusions', {}).get(key, {})
            if any(not nonempty(v) for v in exclusions.values()) or not set(exclusions) <= set(headings(reports[key])):
                errors.append(key + ': invalid heading exclusions')
            excluded = set()
            for heading in exclusions:
                candidates = [s for s in spans[key] if s['heading'] == heading]
                if len(candidates) != 1:
                    errors.append(key + ': ambiguous excluded heading')
                    continue
                span = candidates[0]
                own_body = reports[key][span['body_start']:span['own_end']]
                if own_body.strip():
                    errors.append(key + ': substantive heading cannot be navigation exclusion')
                    continue
                excluded.add((heading, span['occurrence']))
            if covered[key] | excluded != universe[key]:
                errors.append(key + ': unaccounted headings')
        if obj.get('overall') not in ('pass', 'partial', 'fail'):
            errors.append('invalid overall status')
        if obj.get('overall') == 'pass' and (errors or pending):
            errors.append('overall pass contradicts module evidence')
        status = 'pass' if not errors and not pending and obj.get('overall') == 'pass' else 'partial'
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        errors.append(str(exc))
        status = 'invalid'
    return {'structural_status': 'fail' if errors else 'pass', 'delivery_status': status if not errors else 'invalid', 'errors': errors, 'pending': pending, 'guarantee': 'attributed comparison consistency, not independent semantic proof'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--comparison', required=True)
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    result = validate(args.comparison)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result['errors']) or (args.strict and result['delivery_status'] != 'pass'))


if __name__ == '__main__':
    raise SystemExit(main())
