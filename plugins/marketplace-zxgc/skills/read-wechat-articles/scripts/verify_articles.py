#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["lxml==6.0.2"]
# ///
"""Independent lxml oracle: normalized text sequence, metadata and image/link order."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit
from lxml import html


def normalize(value):
    return re.sub(r'\s+', '', value)


def url(value, base):
    result = urljoin(base, value or '')
    return result if urlsplit(result).scheme in {'http', 'https'} else ''


def verify(row):
    result = {'id': row['id'], 'source_kind': row.get('source_kind'), 'checks': {}, 'pass': False}
    if row.get('status') != 'text_extracted':
        result['error'] = row.get('error', 'not extracted')
        return result
    raw = Path(row['html']).read_bytes()
    document = html.fromstring(raw, parser=html.HTMLParser(encoding='utf-8'))
    a = json.loads(Path(row['article_json']).read_text())
    containers = document.xpath('//*[@id="js_content"]') if row['source_kind'] == 'wechat' else document.xpath('//main') or document.xpath('//article')
    if len(containers) != 1:
        result['error'] = 'oracle container count != 1'
        return result
    c = containers[0]
    for n in c.xpath('.//script|.//style|.//noscript|.//template'):
        n.drop_tree()
    expected = c.text_content()
    result['checks']['html_hash'] = hashlib.sha256(raw).hexdigest() == row['sha256']
    result['checks']['text_sequence_with_repeats'] = normalize(expected) == normalize(a['text'])
    def flatten(tree):
        return tree if isinstance(tree, str) else ''.join(flatten(v) for v in tree['children'])
    result['checks']['structure_text_sequence'] = normalize(expected) == normalize(flatten(a['structure']))
    result['checks']['images'] = [url(n.get('data-src') or n.get('src'), row['source_url']) for n in c.xpath('.//img')] == [i['url'] for i in a['images']]
    result['checks']['links'] = [url(n.get('href'), row['source_url']) for n in c.xpath('.//a')] == [i['url'] for i in a['links']]
    result['checks']['nonempty_title'] = bool(a['title'].strip())
    result['checks']['metadata'] = all(a[k].strip() for k in ['author', 'published']) if row['source_kind'] == 'wechat' else True
    result['checks']['source_provenance'] = a['source_url'] == row['source_url'] and bool(a.get('fetched_at'))
    result.update(oracle_chars=len(normalize(expected)), extracted_chars=len(normalize(a['text'])), image_count=len(a['images']), title=a['title'])
    result['pass'] = all(result['checks'].values())
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--manifest', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--expected-wechat', type=int, default=16)
    ap.add_argument('--expected-web', type=int, default=1)
    args = ap.parse_args()
    m = json.loads(args.manifest.read_text())
    rows = [verify(r) for r in m['rows']]
    wechat = [r for r in rows if r.get('source_kind') == 'wechat']
    web = [r for r in rows if r.get('source_kind') == 'ordinary_web']
    counts_ok = len(wechat) == args.expected_wechat and len(web) == args.expected_web and len(rows) == m['total'] == m['processed'] and len({r['id'] for r in rows}) == len(rows)
    result = {'schema': 'wechat-oracle-v1', 'pass': counts_ok and all(r['pass'] for r in rows), 'denominator_valid': counts_ok,
              'wechat': len(wechat), 'ordinary_web': len(web), 'rows': rows,
              'boundary': 'Text and reference extraction only; image pixel content and article claims are not verified.'}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'rows'}, ensure_ascii=False))
    for r in rows:
        if not r['pass']:
            print(json.dumps(r, ensure_ascii=False))
    return 0 if result['pass'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
