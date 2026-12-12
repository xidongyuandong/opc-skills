#!/usr/bin/env python3
"""Consensus paper search (official REST API) for deep-research source collection.

Read-only. Never prints or logs the API key. Key lookup order: env CONSENSUS_API_KEY,
then the line `CONSENSUS-APIKEY = "..."` in ~/.config/deep-research/consensus.env (or --env-file).
Output is JSON with paper identity fields; `takeaway` is Consensus-generated text and
must not be cited as evidence (resolve each paper via DOI/arXiv first).
Stdlib only; works on Python 3.9+.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ENDPOINT = 'https://api.consensus.app/v1/search'
KEY_LINE = re.compile(r'^\s*(?:export\s+)?CONSENSUS-APIKEY\s*=\s*"?([^"\s]*)"?\s*$')


def load_key(env_file):
    key = os.environ.get('CONSENSUS_API_KEY', '').strip()
    if key:
        return key
    try:
        for line in Path(env_file).expanduser().read_text(encoding='utf-8').splitlines():
            match = KEY_LINE.match(line)
            if match and match.group(1):
                return match.group(1)
    except OSError:
        pass
    return ''


def search(query, key, page_size, page, study_types, year_min, year_max):
    params = [('query', query), ('page_size', str(page_size))]
    if page:
        params.append(('page', str(page)))
    params += [('study_types', s) for s in study_types]
    if year_min:
        params.append(('year_min', str(year_min)))
    if year_max:
        params.append(('year_max', str(year_max)))
    request = urllib.request.Request(ENDPOINT + '?' + urllib.parse.urlencode(params),
                                     headers={'x-api-key': key, 'Accept': 'application/json',
                                              'User-Agent': 'deep-research-skill/1.0 (consensus_search.py)'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def normalize(paper):
    doi = paper.get('doi')
    return {
        'provider': 'consensus', 'source_role': 'discovery_only',
        'title': paper.get('title'), 'doi': doi, 'url': paper.get('url'),
        'authors': paper.get('authors'), 'venue': paper.get('journal_name'),
        'publication_date': paper.get('publish_date'), 'year': paper.get('publish_year'),
        'is_preprint': paper.get('is_preprint'), 'study_type': paper.get('study_type'),
        'citation_count_snapshot': paper.get('citation_count'),
        'full_text_available': paper.get('full_text_available'),
        'provider_takeaway_unverified': paper.get('takeaway'),
        'consensus_paper_id': paper.get('paper_id'),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('query')
    parser.add_argument('--page-size', type=int, default=10)
    parser.add_argument('--page', type=int, default=None,
                        help='pagination is rejected (feature_not_allowed) on the current plan; leave unset')
    parser.add_argument('--study-type', action='append', default=[], dest='study_types')
    parser.add_argument('--year-min', type=int)
    parser.add_argument('--year-max', type=int)
    parser.add_argument('--env-file', default='~/.config/deep-research/consensus.env')
    args = parser.parse_args()
    key = load_key(args.env_file)
    if not key:
        print(json.dumps({'status': 'unavailable', 'reason': 'no CONSENSUS key found'}))
        return 2
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
    try:
        data = search(args.query, key, args.page_size, args.page, args.study_types,
                      args.year_min, args.year_max)
    except urllib.error.HTTPError as exc:
        try:
            provider_code = json.loads(exc.read().decode('utf-8', 'replace')).get('code')
        except (ValueError, AttributeError):
            provider_code = None
        status = ('rate_limited' if exc.code == 429 or provider_code == 'rate_limited'
                  else 'auth_failed' if exc.code in (401, 403) else 'transport_failed')
        print(json.dumps({'status': status, 'http': exc.code, 'provider_code': provider_code,
                          'retrieved_at': retrieved_at,
                          'note': '403 may be an auth failure or a gateway block; confirm with a single retry before concluding the key is invalid'}))
        return 1
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(json.dumps({'status': 'transport_failed', 'reason': type(exc).__name__,
                          'retrieved_at': retrieved_at}))
        return 1
    print(json.dumps({'status': 'verified', 'retrieved_at': retrieved_at, 'query': args.query,
                      'is_end': data.get('is_end'),
                      'results': [normalize(p) for p in data.get('results', [])]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
