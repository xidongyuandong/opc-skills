#!/usr/bin/env python3
"""Fetch bounded article batches; preserve receipts for failed inputs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from extract_wechat import extract

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/138.0 Safari/537.36'


def classify(url):
    parsed = urlsplit(url)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('invalid_url: expected http(s) URL without credentials')
    if parsed.hostname == 'mp.weixin.qq.com':
        if parsed.path != '/s' and not parsed.path.startswith('/s/'):
            raise ValueError('unsupported_wechat_path')
        return 'wechat'
    return 'ordinary_web'


def write_json(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def fetch(url, output, timeout=30, max_retries=1, allow_web=False):
    ident = hashlib.sha256(url.encode()).hexdigest()[:16]
    folder = output / ident
    folder.mkdir(parents=True, exist_ok=True)
    receipt = {'id': ident, 'source_url': url, 'fetched_at': datetime.now(timezone.utc).isoformat(), 'status': 'failed'}
    try:
        kind = classify(url)
        receipt['source_kind'] = kind
        if kind == 'ordinary_web' and not allow_web:
            raise ValueError('ordinary_web_requires_allow_web')
        with tempfile.TemporaryDirectory(prefix='wechat-fetch-') as temporary:
            html = Path(temporary) / 'response.html'
            for attempt in range(max_retries + 1):
                result = subprocess.run(['curl', '--silent', '--show-error', '--location', '--compressed',
                    '--proto', '=http,https', '--proto-redir', '=http,https', '--max-redirs', '5',
                    '--max-time', str(timeout), '--max-filesize', '20000000', '--user-agent', UA,
                    '--output', str(html), '--write-out', '%{http_code}\n%{url_effective}\n%{content_type}', url],
                    capture_output=True, text=True, timeout=timeout + 5)
                fields = result.stdout.split('\n')
                http = fields[0] if fields else '000'
                receipt.update(attempts=attempt + 1, curl_exit=result.returncode, http_status=http)
                if not result.returncode and http == '200':
                    break
                if attempt < max_retries:
                    time.sleep(min(2 ** attempt, 5))
            if result.returncode:
                raise ValueError(f'network_error: curl exit {result.returncode}')
            if http != '200':
                raise ValueError(f'http_error: {http}')
            final_url = fields[1]
            receipt.update(final_url=final_url, content_type=fields[2] if len(fields) > 2 else '')
            if kind == 'wechat' and urlsplit(final_url).hostname != 'mp.weixin.qq.com':
                raise ValueError('redirect_outside_wechat')
            if 'html' not in receipt['content_type'].lower():
                raise ValueError('unexpected_content_type')
            data = html.read_bytes()
            receipt['sha256'] = hashlib.sha256(data).hexdigest()
            receipt['bytes'] = len(data)
            saved = folder / 'source.html'
            saved.write_bytes(data)
            receipt['html'] = str(saved.resolve())
            article = extract(saved, url, kind)
            article['fetched_at'] = receipt['fetched_at']
            write_json(folder / 'article.json', article)
            provenance = '\n'.join(f'{k}: {article[k]}' for k in ('source_url', 'author', 'published', 'fetched_at', 'image_read_status'))
            media = '\n\n## Image references (not visually read)\n' + '\n'.join(f"- {i['url']}" for i in article['images']) if article['images'] else ''
            links = '\n\n## Source links\n' + '\n'.join(f"- {i['url']}" for i in article['links']) if article['links'] else ''
            (folder / 'article.md').write_text('# ' + article['title'] + '\n\n' + provenance + '\n\n' + article['markdown'] + media + links + '\n', encoding='utf-8')
            receipt['article_sha256'] = hashlib.sha256((folder / 'article.json').read_bytes()).hexdigest()
            receipt.update(status='text_extracted', title=article['title'], text_chars=len(article['text']),
                           image_count=len(article['images']), image_read_status=article['image_read_status'],
                           article_json=str((folder / 'article.json').resolve()), html=str(saved.resolve()))
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        receipt['error'] = str(exc)
    write_json(folder / 'receipt.json', receipt)
    return receipt


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--url', action='append')
    group.add_argument('--urls-file', type=Path)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--timeout', type=int, default=30)
    ap.add_argument('--max-retries', type=int, default=1)
    ap.add_argument('--allow-web', action='store_true', help='Extract non-WeChat main/article containers separately')
    ap.add_argument('--retry-failed', action='store_true', help='Reuse successful receipts with matching HTML hashes; retry other URLs')
    args = ap.parse_args()
    if not args.output.is_absolute():
        ap.error('--output must be absolute (independent of current working directory)')
    if not 1 <= args.timeout <= 120 or not 0 <= args.max_retries <= 3:
        ap.error('timeout must be 1..120 and max-retries 0..3')
    urls = args.url or [u.strip() for u in args.urls_file.read_text().splitlines() if u.strip() and not u.lstrip().startswith('#')]
    if not urls:
        ap.error('empty URL list')
    args.output.mkdir(parents=True, exist_ok=True)
    previous = {}
    manifest_path = args.output / 'manifest.json'
    if args.retry_failed and manifest_path.exists():
        previous = {r['source_url']: r for r in json.loads(manifest_path.read_text())['rows']}
    rows = []
    for url in urls:
        row = previous.get(url)
        try:
            reusable = (row and row.get('status') == 'text_extracted'
                        and Path(row['article_json']).is_file()
                        and hashlib.sha256(Path(row['article_json']).read_bytes()).hexdigest() == row['article_sha256']
                        and hashlib.sha256(Path(row['html']).read_bytes()).hexdigest() == row['sha256'])
        except (KeyError, OSError):
            reusable = False
        if not reusable:
            row = fetch(url, args.output, args.timeout, args.max_retries, args.allow_web)
        rows.append(row)
        write_json(args.output / 'manifest.json', {'schema': 'wechat-batch-v1', 'total': len(urls), 'processed': len(rows), 'rows': rows})
        print(json.dumps({k: row.get(k) for k in ('id', 'status', 'title', 'error')}, ensure_ascii=False), flush=True)
    return 0 if all(r['status'] == 'text_extracted' for r in rows) else 2


if __name__ == '__main__':
    sys.exit(main())
