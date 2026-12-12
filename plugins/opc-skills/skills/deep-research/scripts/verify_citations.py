#!/usr/bin/env python3
"""Citation syntax, availability and metadata checks, NOT claim verification.

Public requests pin a validated public IP and recheck every redirect. Private
document hosts require an authorized, report-bound, content-hash-checked receipt.
Legacy --report/--strict and CitationVerifier entry methods remain supported.
"""
import argparse
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import quote, urljoin, urlsplit, urlunsplit


class CitationVerifier:
    URL = r'https?://(?:[^\s<>()]|\([^\s()]*\))+'
    INLINE = re.compile(r'(?<!!)\[([^\]\n]+)\]\(\s*(<?https?://(?:[^\s<>()]|\([^\s()]*\))+>?)\s*(?:["\'][^\n]*?["\'])?\)')
    PRIVATE_SUFFIXES = ('.feishu.cn', '.larksuite.com', '.larkoffice.com', '.local', '.internal', '.localhost')
    BIB = re.compile(r'^#{1,6}\s+.*(?:Bibliography|References|Sources|参考文献|参考资料|来源).*$', re.I | re.M)

    def __init__(self, report_path: Path, strict_mode: bool = False,
                 receipts_path: Path = None, offline: bool = False, timeout: float = 10):
        self.report_path = Path(report_path)
        self.strict_mode = strict_mode
        self.content = self._read_report()
        self.receipts_path = Path(receipts_path) if receipts_path else None
        self.offline = offline
        self.timeout = timeout
        self.errors = []
        self.suspicious = []
        self.verified = []
        self.results = []
        self.summary = {}
        self.receipts = {}

    def _read_report(self):
        return self.report_path.read_text(encoding='utf-8')

    @staticmethod
    def _without_code(text):
        # Preserve offsets/line numbers while masking fences and inline code.
        def mask(value):
            return ''.join(c if c in '\r\n' else ' ' for c in value)
        masked, fence = [], None
        for raw in text.splitlines(keepends=True):
            line = raw.rstrip('\r\n')
            opening = re.match(r' {0,3}(`{3,}|~{3,})(.*)$', line)
            if fence:
                closing = re.fullmatch(r' {0,3}(`{3,}|~{3,})[ \t]*', line)
                masked.append(mask(raw))
                if closing and closing[1][0] == fence[0] and len(closing[1]) >= len(fence):
                    fence = None
            elif opening and not (opening[1][0] == '`' and '`' in opening[2]):
                fence = opening[1]
                masked.append(mask(raw))
            else:
                masked.append(raw)
        # An unclosed fence continues to EOF; trailing text is not a closer.
        return re.sub(r'`[^`\n]*`', lambda match: mask(match.group()), ''.join(masked))

    @staticmethod
    def _key(label):
        return ' '.join(label.split()).casefold()

    def extract_bibliography(self) -> List[Dict]:
        """Extract all actual citation uses plus bibliography entries, with locators."""
        text = self._without_code(self.content)
        entries = []
        definitions = {}
        occupied = []
        numbered = {}
        definitions_re = re.compile(r'^\s*\[([^\]\n]+)\]:\s*(<?https?://[^\s>]+>?)\s*(?:["\'][^\n]*["\'])?\s*$', re.M)
        for match in definitions_re.finditer(text):
            label, url = match.group(1), match.group(2).strip('<>')
            key = self._key(label)
            if key in definitions and definitions[key][0] != url:
                self.errors.append('Conflicting reference definition: ' + label)
            definitions[key] = (url, match.start())
            occupied.append(match.span())

        bib_regions = []
        headings = list(re.finditer(r'^(#{1,6})[ \t]+([^\n]+)$', text, re.M))
        for i, heading in enumerate(headings):
            if self.BIB.match(heading.group()):
                end = next((h.start() for h in headings[i+1:] if len(h.group(1)) <= len(heading.group(1))), len(text))
                bib_regions.append((heading.end(), end))
        for start, end in bib_regions:
            region = text[start:end]
            for match in re.finditer(r'^\s*(?:[-*]\s+)?\[(\d+)\](?![:(])\s+([^\n]+(?:\n(?!\s*(?:[-*]\s+)?\[\d+\]|\s*#)[^\n]+)*)', region, re.M):
                label, raw = match.group(1), match.group(2)
                url_match = re.search(self.URL, raw)
                url = url_match.group().rstrip('.,;，。；') if url_match else None
                if label in numbered and numbered[label][0] != url:
                    self.errors.append('Conflicting numbered entry: ' + label)
                numbered[label] = (url, start + match.start(), raw)
                occupied.append((start+match.start(), start+match.end()))
                entries.append(self._entry(label, raw, url, start+match.start(), 'numbered_bibliography'))

        def is_occupied(position):
            return any(a <= position < b for a,b in occupied)

        for match in self.INLINE.finditer(text):
            entries.append(self._entry(match.group(1), match.group(), match.group(2).strip('<>'), match.start(), 'inline'))
            occupied.append(match.span())
        for match in re.finditer(r'(?<!!)\[([^\]\n]+)\]\[([^\]\n]*)\]', text):
            if is_occupied(match.start()):
                continue
            label = match.group(2) or match.group(1)
            key = self._key(label)
            if key not in definitions:
                self.errors.append('Missing reference definition: ' + label)
            else:
                entries.append(self._entry(match.group(1), match.group(), definitions[key][0], match.start(), 'reference'))
            occupied.append(match.span())
        for match in re.finditer(r'(?<!!)\[([^\]\n]+)\](?![(:\[])', text):
            if is_occupied(match.start()):
                continue
            label = match.group(1)
            if label.isdigit():
                if label in numbered:
                    url, _, raw = numbered[label]
                    entries.append(self._entry(label, raw, url, match.start(), 'numbered_use'))
                elif self._key(label) in definitions:
                    entries.append(self._entry(label, match.group(), definitions[self._key(label)][0], match.start(), 'shortcut'))
                else:
                    self.errors.append('Missing numbered citation: ' + label)
            elif self._key(label) in definitions:
                entries.append(self._entry(label, match.group(), definitions[self._key(label)][0], match.start(), 'shortcut'))
        # Bare URLs in bibliography are accepted; prose plain URLs are explicit citations too.
        for match in re.finditer(self.URL, text):
            if not is_occupied(match.start()):
                entries.append(self._entry(match.group(), match.group(), match.group().rstrip('.,;，。；'), match.start(), 'url'))
        if not entries:
            self.errors.append('No citations found')
        return entries

    def _entry(self, label, raw, url, offset, syntax):
        if url:
            try:
                parts = urlsplit(url)
                if parts.username or parts.password:
                    self.errors.append('Credential-bearing citation URL rejected')
                    raw = '[redacted credential-bearing URL]'
                    label = '[redacted]' if '://' in label else label
                    url = None
            except ValueError:
                self.errors.append('Malformed citation URL')
                url = None
        title = re.search(r'["“]([^"”]+)["”]', raw)
        year = re.search(r'[（(](\d{4})[)）]', raw)
        doi = urlsplit(url).path.lstrip('/') if url and urlsplit(url).hostname in ('doi.org', 'dx.doi.org') else None
        return {'num': label, 'raw': raw, 'title': title.group(1) if title else None,
                'year': year.group(1) if year else None, 'doi': doi, 'url': url,
                'source_id': 'url_' + hashlib.sha256((url or raw).encode()).hexdigest()[:16],
                'locator': {'offset': offset, 'line': self.content.count('\n', 0, offset)+1},
                'syntax': syntax}

    @classmethod
    def _private_host(cls, host):
        return host in ('localhost', 'feishu.cn', 'larksuite.com', 'larkoffice.com') or host.endswith(cls.PRIVATE_SUFFIXES)

    @classmethod
    def _public_target(cls, url):
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
            raise ValueError('Only credential-free public HTTP(S) URLs are allowed')
        host = parts.hostname.rstrip('.').lower()
        if cls._private_host(host) or '.' not in host:
            raise ValueError('Private/authenticated host requires authorized receipt')
        port = parts.port or (443 if parts.scheme == 'https' else 80)
        if port not in (80,443):
            raise ValueError('Nonstandard port blocked')
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(row[4][0] for row in addresses))
        if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
            raise ValueError('Non-public address blocked')
        return parts, port, ips[0]

    def _request_public(self, url, method='HEAD', headers=None):
        """Connect to pinned public IP; TLS verification still uses original host."""
        for _ in range(4):
            parts, port, ip = self._public_target(url)
            cls = http.client.HTTPSConnection if parts.scheme == 'https' else http.client.HTTPConnection
            conn = cls(parts.hostname, port=port, timeout=self.timeout)
            conn._create_connection = lambda address, timeout, source_address=None: socket.create_connection((ip, port), timeout, source_address)
            try:
                target = urlunsplit(('', '', parts.path or '/', parts.query, ''))
                conn.request(method, target, headers={'User-Agent':'ResearchCitationVerifier/3', **(headers or {})})
                response = conn.getresponse()
                status = response.status
                if status in (301,302,303,307,308):
                    location = response.getheader('Location')
                    if not location:
                        raise ValueError('Redirect missing Location')
                    url = urljoin(url, location)
                    continue
                data = response.read(2_000_001) if method != 'HEAD' else b''
                if len(data) > 2_000_000:
                    raise ValueError('Response exceeds metadata limit')
                return status, data
            finally:
                conn.close()
        raise ValueError('Redirect limit exceeded')

    def verify_url(self, url: str) -> Tuple[bool, str]:
        if self.offline:
            return False, 'offline: no network verification'
        try:
            status, _ = self._request_public(url)
            return (200 <= status < 300), f'HTTP {status}; availability only'
        except (ValueError, OSError, http.client.HTTPException) as exc:
            return False, type(exc).__name__ + ': network unavailable or target blocked'

    def verify_doi(self, doi: str) -> Tuple[bool, Dict]:
        if self.offline or not doi:
            return False, {'error':'offline or missing DOI'}
        try:
            status, raw = self._request_public('https://doi.org/'+quote(doi, safe='/'), 'GET',
                {'Accept':'application/vnd.citationstyles.csl+json'})
            if status != 200:
                return False, {'error':f'HTTP {status}'}
            data = json.loads(raw)
            if not isinstance(data, dict):
                return False, {'error':'Invalid DOI metadata object'}
            title = data.get('title')
            if not isinstance(title, str) or not title.strip():
                return False, {'error':'No valid DOI title metadata'}
            return True, {'title':title,'year':data.get('issued',{}).get('date-parts',[[None]])[0][0],
                          'authors':data.get('author',[]),'venue':data.get('container-title','')}
        except (ValueError, OSError, http.client.HTTPException, KeyError, TypeError, IndexError):
            return False, {'error':'DOI metadata unavailable or invalid'}

    def _load_receipts(self):
        self.receipts = {}
        if not self.receipts_path:
            return
        try:
            data = json.loads(self.receipts_path.read_text(encoding='utf-8'))
            if data.get('report_sha256') != hashlib.sha256(self.report_path.read_bytes()).hexdigest():
                raise ValueError('Receipt report hash mismatch')
            rows = data.get('sources')
            if not isinstance(rows, list):
                raise ValueError('Receipt sources must be a list')
            for row in rows:
                required = ('url','source_id','identity','provider','retrieved_at','version','content_sha256','content_path')
                if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k].strip() for k in required) or row.get('authorized') is not True:
                    raise ValueError('Incomplete authorized source receipt')
                parts = urlsplit(row['url'])
                if parts.scheme not in ('http','https') or not parts.hostname or parts.username or parts.password:
                    raise ValueError('Invalid receipt URL')
                datetime.fromisoformat(row['retrieved_at'].replace('Z','+00:00'))
                if not re.fullmatch(r'[a-f0-9]{64}',row['content_sha256']):
                    raise ValueError('Invalid receipt content hash')
                content = (self.receipts_path.parent / row['content_path']).resolve()
                # Receipt snapshots must be adjacent/below the receipt directory.
                content.relative_to(self.receipts_path.parent.resolve())
                if not content.is_file() or hashlib.sha256(content.read_bytes()).hexdigest() != row['content_sha256']:
                    raise ValueError('Receipt snapshot hash mismatch')
                if row['url'] in self.receipts:
                    raise ValueError('Duplicate receipt URL')
                self.receipts[row['url']] = row
        except (OSError, ValueError, TypeError, AttributeError):
            self.receipts = {}
            self.errors.append('Invalid authorized source receipt; report, provenance or local snapshot mismatch')

    def detect_hallucination_patterns(self, entry):
        # Title style is not evidence of fabrication; only explicit placeholders.
        return ['Placeholder in citation'] if re.search(r'\b(?:TODO|TBD|FIXME)\b', entry.get('raw','')) else []

    def check_title_similarity(self, title1, title2):
        words = lambda s: set(re.findall(r'\w+',s.casefold()))
        a,b=words(title1),words(title2)
        return len(a&b)/len(a|b) if a|b else 0.0

    def verify_entry(self, entry):
        result = {**entry, 'status':'unverified','issues':self.detect_hallucination_patterns(entry),
                  'metadata':{},'verification_methods':[], 'availability_status':'not_evaluated',
                  'metadata_status':'not_evaluated','semantic_status':'not_evaluated'}
        receipt = self.receipts.get(entry.get('url'))
        if receipt:
            result.update(status='receipt_verified', availability_status='authorized_snapshot',
                          receipt_provenance={k:receipt[k] for k in ('source_id','version','retrieved_at','content_sha256','provider')})
            result['verification_methods'].append('authorized_snapshot_receipt')
        else:
            # Never use a DOI to bypass the private-source authorization boundary.
            host = (urlsplit(entry.get('url') or '').hostname or '').rstrip('.').lower()
            if self._private_host(host):
                result['issues'].append('Private source needs authorized snapshot receipt; no anonymous request sent')
                result['availability_status']='requires_authorization'
            elif entry.get('doi'):
                ok, meta = self.verify_doi(entry['doi'])
                result['metadata'] = meta
                if ok:
                    result.update(status='verified',availability_status='accessible',metadata_status='matched')
                    result['verification_methods'].append('DOI')
                    if entry.get('title') and self.check_title_similarity(entry['title'],meta['title']) < .5:
                        result['issues'].append('Title mismatch')
                    if entry.get('year') and meta.get('year') and int(entry['year']) != int(meta['year']):
                        result['issues'].append('Year mismatch')
                else:
                    result['issues'].append('DOI metadata unavailable')
            elif entry.get('url'):
                ok, message = self.verify_url(entry['url'])
                result['availability_status']='accessible' if ok else 'unverified'
                result['verification_methods'].append('URL')
                if ok:
                    result['status']='url_verified'
                else:
                    result['issues'].append(message)
            else:
                result['issues'].append('No DOI or URL')
        if result['issues'] and result['status'] in ('verified','receipt_verified','url_verified'):
            result['status']='suspicious'
            if result['metadata_status']=='matched':
                result['metadata_status']='mismatch'
        return result

    def verify_all(self):
        self.errors.clear()
        entries = self.extract_bibliography()
        self._load_receipts()
        # One network/receipt check per identity+metadata; retain every use locator.
        cache = {}
        self.results = []
        for entry in entries:
            key = (entry['url'],entry['title'],entry['year'])
            if key not in cache:
                cache[key] = self.verify_entry(entry)
            result = {**cache[key], 'num':entry['num'], 'raw':entry['raw'],
                      'locator':entry['locator'], 'syntax':entry['syntax']}
            self.results.append(result)
        accepted = ('verified','url_verified','receipt_verified')
        unresolved = [r for r in self.results if r['status'] not in accepted]
        self.verified = [r for r in self.results if r['status'] in accepted]
        self.suspicious = [r for r in self.results if r['status']=='suspicious']
        passed = bool(entries) and not self.errors and (not self.strict_mode or not unresolved)
        self.summary = {'status':'pass' if passed else 'fail','parse_status':'fail' if self.errors else 'pass',
                        'availability_status':'partial' if unresolved else 'checked',
                        'semantic_status':'not_evaluated','strict':self.strict_mode,
                        'citation_uses':len(entries),'unresolved_uses':len(unresolved),
                        'errors':self.errors,'results':self.results}
        print(json.dumps(self.summary,ensure_ascii=False,indent=2))
        print('Availability/metadata/authorized snapshots do not establish claim support.')
        return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report','-r',required=True,type=Path)
    parser.add_argument('--strict',action='store_true')
    parser.add_argument('--receipts',type=Path,help='Report-bound authorized source receipts with adjacent hashed snapshots')
    parser.add_argument('--offline',action='store_true',help='Only use source receipts; unresolved sources cannot pass strict')
    parser.add_argument('--timeout',type=float,default=10)
    args=parser.parse_args()
    if not 0 < args.timeout <= 60:
        parser.error('timeout must be in (0,60]')
    try:
        verifier=CitationVerifier(args.report,args.strict,args.receipts,args.offline,args.timeout)
        passed=verifier.verify_all()
    except OSError:
        print('Cannot read report',file=sys.stderr)
        return 1
    return 0 if passed else 1


if __name__=='__main__':
    sys.exit(main())
