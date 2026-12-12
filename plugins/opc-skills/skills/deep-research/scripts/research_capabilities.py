#!/usr/bin/env python3
"""Read-only research capability/source preflight. Never logs credential values.

Configured tools and attributed probe receipts are distinct. This script does
not execute tools, authenticate accounts, assess semantics, or certify parity.
Requires Python 3.11+; all network probes stay with the active source owner.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import tomllib
from urllib.parse import urlsplit

CAPABILITIES = {'public_search', 'public_fetch', 'private_search', 'private_fetch',
                'local_files', 'data_analysis', 'native_deep_research'}
STATUSES = {'verified', 'configured', 'auth_failed', 'permission_denied',
            'unavailable', 'transport_failed', 'not_tested'}
PUBLIC_FETCHERS = {'firecrawl', 'exa', 'web', 'web.run'}


def recent(value, hours=24):
    try:
        if not math.isfinite(hours) or hours <= 0:
            return False
        date = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if date.tzinfo is None:
            return False
        age = (datetime.now(timezone.utc) - date).total_seconds()
        return -60 <= age <= hours * 3600
    except (ValueError, TypeError, AttributeError):
        return False


def safe_id(value):
    """Do not echo arbitrary input strings or private source text in results."""
    return value if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,100}', value) else 'invalid-id'


def inspect_config(path):
    config = tomllib.loads(Path(path).expanduser().read_text(encoding='utf-8'))
    servers = []
    for name, server in config.get('mcp_servers', {}).items():
        servers.append({'name': safe_id(name), 'enabled': server.get('enabled', True),
                        'transport': 'http' if 'url' in server else 'stdio',
                        'status': 'configured_not_tested'})
    return {'status': 'inventory_only', 'web_search_explicitly_configured':
            config.get('web_search') in {'live', 'cached', 'indexed', 'disabled'},
            'servers': servers,
            'boundary': 'Configuration inventory only; no live auth or tool test.'}


def audit(contract, hours=24):
    required = contract.get('required', [])
    observations = contract.get('observations', [])
    issues, covered, auth_queue, rejected = [], {}, set(), []
    if (not isinstance(required, list) or not required or
            any(not isinstance(x, str) or x not in CAPABILITIES for x in required) or
            len(set(required)) != len(required)):
        issues.append('invalid or empty required capability list')
        required = []
    if not isinstance(observations, list):
        issues.append('observations must be a list')
        observations = []
    for row in observations:
        if not isinstance(row, dict):
            issues.append('invalid observation')
            continue
        capability, status = row.get('capability'), row.get('status')
        provider = safe_id(row.get('provider'))
        if isinstance(status, str) and status in {'auth_failed', 'permission_denied'}:
            auth_queue.add(provider)
        valid = (isinstance(capability, str) and capability in CAPABILITIES and
                 isinstance(status, str) and status in STATUSES and status == 'verified' and provider != 'invalid-id' and
                 recent(row.get('tested_at'), hours) and
                 isinstance(row.get('evidence_ref'), str) and bool(row['evidence_ref'].strip()))
        if isinstance(capability, str) and capability.startswith('private_'):
            valid = (valid and bool(row.get('identity')) and
                     row.get('scope_verified') is True and
                     row.get('target_access_verified') is True)
        if valid:
            covered.setdefault(capability, []).append(provider)
        else:
            rejected.append({'capability': safe_id(capability), 'provider': provider,
                             'reason': 'probe unverified, stale, or missing access evidence'})
    missing = [x for x in required if x not in covered]
    return {'status': 'partial' if missing or issues else 'ready',
            'covered': covered, 'missing': missing, 'issues': issues,
            'auth_queue': sorted(auth_queue), 'rejected_observations': rejected,
            'boundary': 'Attributed capability receipts, not semantic quality or authenticated proof.'}


def allowed_url(url, domains):
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or '').lower().rstrip('.')
        if parsed.scheme not in {'http', 'https'} or not host or parsed.username or parsed.password:
            return False
        if parsed.port not in {None, 80, 443}:
            return False
        if any(part in {'login', 'signin', 'sign-in', 'oauth', 'authorize', 'auth'}
               for part in parsed.path.lower().split('/')):
            return False
        return not domains or any(host == domain or host.endswith('.' + domain) for domain in domains)
    except (ValueError, TypeError, AttributeError):
        return False


def guard_sources(contract, root, hours=24):
    root = Path(root).expanduser().resolve()
    policy = contract.get('policy', {})
    if not isinstance(policy, dict):
        return {'status': 'partial', 'errors': ['invalid source policy'], 'accepted': [], 'rejected': []}
    domains = policy.get('allowed_domains', [])
    if (not isinstance(domains, list) or any(not isinstance(d, str) or
            not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', d) for d in domains)):
        return {'status': 'partial', 'errors': ['invalid allowed_domains'], 'accepted': [], 'rejected': []}
    domains = [d.lower().rstrip('.') for d in domains]
    sources = contract.get('sources', [])
    if not isinstance(sources, list) or not sources:
        return {'status': 'partial', 'errors': ['empty or invalid sources'], 'accepted': [], 'rejected': []}
    private_providers = policy.get('private_providers', [])
    if not isinstance(private_providers, list) or not all(isinstance(x, str) for x in private_providers):
        return {'status': 'partial', 'errors': ['invalid private_providers'], 'accepted': [], 'rejected': []}
    accepted, rejected, seen = [], [], set()
    for row in sources:
        reasons = []
        if not isinstance(row, dict):
            rejected.append({'source_id': 'invalid-id', 'reasons': ['invalid source row']})
            continue
        source_id = safe_id(row.get('source_id'))
        if source_id == 'invalid-id' or source_id in seen:
            reasons.append('invalid or duplicate source_id')
        seen.add(source_id)
        access = row.get('access_class')
        if not isinstance(access, str) or access not in {'public', 'private'}:
            reasons.append('explicit access_class required')
        source_domains = domains if access == 'public' else []
        if not allowed_url(row.get('url'), source_domains) or not allowed_url(row.get('final_url', row.get('url')), source_domains):
            reasons.append('URL/redirect outside policy or authentication landing page')
        if access == 'private' and not (
                row.get('authorized') is True and bool(row.get('identity')) and
                row.get('target_access_verified') is True and
                isinstance(row.get('provider'), str) and
                row.get('provider') in private_providers and row.get('provider') not in PUBLIC_FETCHERS):
            reasons.append('private source requires authorized owner and verified target access')
        if not recent(row.get('retrieved_at'), hours):
            reasons.append('missing, stale, or future acquisition receipt')
        try:
            path_value = row.get('body_path')
            if not isinstance(path_value, str) or not path_value or Path(path_value).is_absolute():
                raise ValueError('snapshot path must be relative')
            path = (root / path_value).resolve()
            path.relative_to(root)
            body = path.read_bytes()
            if not body.strip() or hashlib.sha256(body).hexdigest() != row.get('content_sha256'):
                raise ValueError('missing/changed/empty snapshot')
        except (OSError, ValueError, RuntimeError):
            reasons.append('snapshot missing, empty, stale hash, or outside root')
        if reasons:
            rejected.append({'source_id': source_id, 'reasons': reasons})
        else:
            accepted.append(source_id)
    return {'status': 'partial' if rejected else 'ready', 'accepted': accepted,
            'rejected': rejected,
            'boundary': 'Source eligibility only. Read scope and semantic support need separate reviews.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    doctor = commands.add_parser('doctor', help='Redacted local configuration inventory, no probes')
    doctor.add_argument('--config', type=Path, default=Path.home() / '.codex/config.toml')
    for name in ('audit', 'guard'):
        command = commands.add_parser(name)
        command.add_argument('--input', type=Path, required=True)
        command.add_argument('--max-age-hours', type=float, default=24)
        if name == 'guard':
            command.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'doctor':
            result = inspect_config(args.config)
        else:
            if not math.isfinite(args.max_age_hours) or args.max_age_hours <= 0:
                raise ValueError('invalid freshness interval')
            contract = json.loads(args.input.read_text(encoding='utf-8'))
            if not isinstance(contract, dict):
                raise ValueError('input must be an object')
            result = (audit(contract, args.max_age_hours) if args.command == 'audit' else
                      guard_sources(contract, args.root, args.max_age_hours))
    except (OSError, ValueError, TypeError, KeyError):
        # Exception details can contain secrets from malformed config/input.
        result = {'status': 'partial', 'errors': ['invalid or unreadable input; inspect locally']}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['status'] in {'ready', 'inventory_only'} else 1


if __name__ == '__main__':
    raise SystemExit(main())
