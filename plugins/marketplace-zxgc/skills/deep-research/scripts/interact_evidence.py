#!/usr/bin/env python3
"""Read-only Interact plan/receipt checks. No browser calls or evidence writes.

Checks attributed receipts, not authenticated execution or semantic support.
Requires Python 3.11+, like research_capabilities. Use the installed MCP owner
for acquisition and the existing citation/evidence/claim owners for adoption.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re

from research_capabilities import allowed_url, guard_sources, safe_id

TOOLS = {'firecrawl_scrape', 'firecrawl_interact', 'firecrawl_interact_stop'}
REASONS = {'multi_step_required', 'dynamic_body_missing', 'pagination_gap'}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False).encode('utf-8')).hexdigest()


def number(value, minimum, maximum):
    return (type(value) in (int, float) and math.isfinite(value)
            and minimum <= value <= maximum)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def check_plan(plan):
    errors = []
    if not isinstance(plan, dict):
        return {'status': 'blocked', 'errors': ['plan must be an object']}
    if plan.get('schema_version') != 'interact-evidence-v1':
        errors.append('unsupported plan version')
    if any(safe_id(plan.get(key)) == 'invalid-id' for key in ('task_id', 'question_id')):
        errors.append('task/question binding required')
    if plan.get('reason') not in tuple(REASONS) or not nonempty(plan.get('evidence_gap')):
        errors.append('named interaction evidence gap required')
    if plan.get('access_class') != 'public':
        errors.append('this route accepts public sources only; use private source owner')
    if plan.get('execution_mode') not in ('code', 'prompt'):
        errors.append('execution_mode must lock code-only or prompt-capable billing')
    domains = plan.get('allowed_domains')
    if (not isinstance(domains, list) or not domains or
            any(not isinstance(d, str) or not re.fullmatch(
                r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', d) for d in domains)):
        errors.append('explicit allowed domains required')
        domains = []
    elif not allowed_url(plan.get('source_url'), domains):
        errors.append('source URL outside boundary or authentication landing page')
    tools = plan.get('available_tools')
    if not isinstance(tools, list) or not all(tool in tools for tool in TOOLS):
        errors.append('scrape, interact and stop must all be exposed in this runtime')
    if not nonempty(plan.get('stop_when')):
        errors.append('explicit extraction stop condition required')
    limits = plan.get('limits', {})
    if not isinstance(limits, dict):
        limits = {}
    calls, seconds, timeout = (limits.get(k) for k in
                               ('max_calls', 'max_session_seconds', 'call_timeout_seconds'))
    if type(calls) is not int or not 1 <= calls <= 10:
        errors.append('max_calls must be an integer in 1..10')
    if not number(seconds, 1, 300):
        errors.append('max_session_seconds must be finite in 1..300')
    if not number(timeout, 1, 300) or (number(seconds, 1, 300) and timeout > seconds):
        errors.append('call timeout must fit session budget and MCP 1..300 seconds')
    code_rate, prompt_rate, budget = (limits.get(k) for k in
        ('code_credits_per_minute', 'prompt_credits_per_minute', 'max_estimated_credits'))
    rate = prompt_rate if plan.get('execution_mode') == 'prompt' else code_rate
    if (not number(code_rate, 0.001, 10000) or not number(prompt_rate, 0.001, 10000)
            or not number(budget, 0.001, 10000) or prompt_rate < code_rate):
        errors.append('finite positive estimated credit rate and budget required')
    elif number(seconds, 1, 300) and max(60, seconds) / 60 * rate > budget:
        errors.append('session time allowance exceeds estimated credit budget')
    if not nonempty(plan.get('pricing_ref')):
        errors.append('current pricing evidence reference required')
    try:
        plan_hash = digest(plan)
    except (TypeError, ValueError):
        errors.append('plan is not finite JSON')
        plan_hash = None
    return {'status': 'blocked' if errors else 'ready_for_owner', 'errors': errors,
            'plan_sha256': plan_hash,
            'boundary': 'Preflight only; no execution, permission grant or hard billing cap.'}


def load_bound(root, path_value, expected_hash):
    if not nonempty(path_value) or Path(path_value).is_absolute():
        raise ValueError('relative artifact required')
    path = (root / path_value).resolve()
    path.relative_to(root)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError('artifact changed')
    return data


def timestamp(value):
    date = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if date.tzinfo is None:
        raise ValueError('timezone required')
    return date


def verify(plan, receipt, root, hours=24):
    preflight = check_plan(plan)
    errors = list(preflight['errors'])
    if errors or not isinstance(receipt, dict):
        return {'status': 'partial', 'errors': errors or ['receipt must be an object']}
    root = Path(root).expanduser().resolve()
    domains, limits = plan['allowed_domains'], plan['limits']
    if receipt.get('plan_sha256') != preflight['plan_sha256']:
        errors.append('receipt is not bound to current plan')
    scrape_id = receipt.get('scrape_id')
    if safe_id(scrape_id) == 'invalid-id':
        errors.append('scrape ID required')
    source = receipt.get('source', {})
    if not isinstance(source, dict):
        source = {}
    if (source.get('provider') != 'firecrawl' or source.get('route') != 'interact'
            or source.get('access_class') != 'public' or source.get('url') != plan['source_url']):
        errors.append('source must retain public firecrawl identity and planned URL')
    guarded = guard_sources({'policy': {'allowed_domains': domains}, 'sources': [source]}, root, hours)
    if guarded['status'] != 'ready':
        errors.append('existing source guard rejected snapshot, URL, identity or freshness')
    try:
        started, stopped = timestamp(receipt['started_at']), timestamp(receipt['stopped_at'])
        elapsed = (stopped - started).total_seconds()
        if not number(elapsed, 0, limits['max_session_seconds']):
            raise ValueError('duration outside budget')
        if not started <= timestamp(source['retrieved_at']) <= stopped:
            raise ValueError('acquisition outside session')
        rate = limits['prompt_credits_per_minute'] if plan['execution_mode'] == 'prompt' else limits['code_credits_per_minute']
        estimated = max(60, elapsed) / 60 * rate
        if estimated > limits['max_estimated_credits']:
            raise ValueError('estimated credits exceeded')
    except (KeyError, ValueError, TypeError, AttributeError):
        errors.append('session timestamps or estimated budget invalid')
    steps = receipt.get('steps', [])
    if not isinstance(steps, list) or not 1 <= len(steps) <= limits['max_calls']:
        errors.append('missing steps or interaction call budget exceeded')
        steps = []
    raw_steps, previous_url = [], plan['source_url']
    for step in steps:
        try:
            if not isinstance(step, dict):
                raise ValueError('invalid step')
            if (step['mode'] not in ('code', 'prompt') or
                    (plan['execution_mode'] == 'code' and step['mode'] == 'prompt') or
                    not number(step['timeout_seconds'], 1, limits['call_timeout_seconds'])):
                raise ValueError('invalid execution mode or timeout')
            if (step['before_url'] != previous_url or
                    not all(allowed_url(step[key], domains) for key in ('before_url', 'after_url'))):
                raise ValueError('navigation outside boundary or broken state chain')
            visits = step['visited_urls']
            if (not isinstance(visits, list) or not visits or
                    not all(allowed_url(url, domains) for url in visits)
                    or step['after_url'] not in visits):
                raise ValueError('navigation trace incomplete or outside boundary')
            raw = json.loads(load_bound(root, step['receipt_path'], step['receipt_sha256']))
            response = raw['response']
            if (raw['tool'] != 'firecrawl_interact' or raw['scrape_id'] != scrape_id or
                    response.get('success') is not True or type(response.get('exitCode')) is not int or
                    response['exitCode'] != 0 or response.get('killed') is not False):
                raise ValueError('execution failed, timed out or wrong session')
            raw_steps.append(response)
            previous_url = step['after_url']
        except (KeyError, ValueError, TypeError, OSError, AttributeError, RuntimeError):
            errors.append('invalid, changed, failed or out-of-bound interaction step')
    if previous_url != source.get('final_url'):
        errors.append('final source URL does not match last interaction')
    try:
        stop = receipt['stop']
        raw_stop = json.loads(load_bound(root, stop['receipt_path'], stop['receipt_sha256']))
        if (raw_stop['tool'] != 'firecrawl_interact_stop' or raw_stop['scrape_id'] != scrape_id
                or raw_stop['response'].get('success') is not True):
            raise ValueError('stop not confirmed')
    except (KeyError, ValueError, TypeError, OSError, AttributeError, RuntimeError):
        errors.append('missing, changed or unsuccessful stop receipt; cleanup remains open')
    try:
        extraction = receipt['extraction']
        if (extraction['kind'] != 'page_text' or extraction['read_scope'] != 'partial'
                or extraction['field'] not in ('result', 'stdout')
                or type(extraction['step']) is not int or extraction['step'] != len(steps)
                or steps[extraction['step'] - 1]['mode'] != 'code'):
            raise ValueError('page-text extraction required; AI output is not a source')
        payload = raw_steps[extraction['step'] - 1][extraction['field']]
        payload = json.loads(payload) if isinstance(payload, str) else payload
        body = load_bound(root, source['body_path'], source['content_sha256']).decode('utf-8')
        if (payload['text'] != body or payload['url'] != source['final_url']
                or not nonempty(payload['selector']) or not nonempty(payload['state'])):
            raise ValueError('snapshot differs from attributed page text/state')
        spans = extraction['spans']
        if not isinstance(spans, list) or not spans:
            raise ValueError('exact evidence spans required')
        lines = body.splitlines()
        for span in spans:
            first, last = span['start_line'], span['end_line']
            if (type(first) is not int or type(last) is not int or
                    not 1 <= first <= last <= len(lines) or not nonempty(span['quote']) or
                    span['quote'] not in '\n'.join(lines[first - 1:last])):
                raise ValueError('quote missing from specified source lines')
    except (KeyError, ValueError, TypeError, OSError, AttributeError, IndexError, RuntimeError):
        errors.append('page text, state, scope or exact source locator not verified')
    return {'status': 'partial' if errors else 'eligible_for_review', 'errors': errors,
            'source_id': safe_id(source.get('source_id')), 'plan_sha256': preflight['plan_sha256'],
            'boundary': 'Attributed acquisition consistency only; not semantic support, '
                        'full-page reading, authenticated tool proof or measured quality gain.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'verify'):
        sub = commands.add_parser(name)
        sub.add_argument('--plan', type=Path, required=True)
        if name == 'verify':
            sub.add_argument('--receipt', type=Path, required=True)
            sub.add_argument('--root', type=Path, required=True)
            sub.add_argument('--max-age-hours', type=float, default=24)
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding='utf-8'))
        result = (check_plan(plan) if args.command == 'plan' else
                  verify(plan, json.loads(args.receipt.read_text(encoding='utf-8')),
                         args.root, args.max_age_hours))
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        result = {'status': 'partial', 'errors': ['invalid or unreadable input; inspect locally']}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['status'] in ('ready_for_owner', 'eligible_for_review') else 1


if __name__ == '__main__':
    raise SystemExit(main())
