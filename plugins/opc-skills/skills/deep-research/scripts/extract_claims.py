#!/usr/bin/env python3
"""
Atomic Claim Extractor — decomposes report sections into typed claims.

CLI subcommands:
  extract      Parse a markdown report into atomic claims (claims.jsonl)
  add          Manually add a single claim
  list         List claims, optionally filtered by section or type
  stats        Show claim statistics (counts by type/status)

Claim identity:
  claim_id = sha256(section_id + normalized_text)[:16]

Claim types (per GPT Pro's refinement of Codex's proposal):
  - factual: hard-fails on lack of support
  - synthesis: needs traceability, softer threshold
  - recommendation: needs traceability, softer threshold
  - speculation: labeled, no support gate
"""

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Claim ID computation
# ---------------------------------------------------------------------------

_WHITESPACE_RE = re.compile(r'\s+')


def normalize_text(text: str) -> str:
    """Normalize for stable hashing."""
    return _WHITESPACE_RE.sub(' ', text.strip()).lower()


def compute_claim_id(section_id: str, text: str) -> str:
    """sha256(section_id + normalized_text)[:16] hex."""
    payload = section_id + normalize_text(text)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]


# ---------------------------------------------------------------------------
# JSONL helpers
# ---------------------------------------------------------------------------

def append_jsonl(path: str, obj: dict) -> None:
    with open(path, 'a') as f:
        f.write(json.dumps(obj, ensure_ascii=False) + '\n')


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


# ---------------------------------------------------------------------------
# Report parsing helpers
# ---------------------------------------------------------------------------

# Section header patterns
SECTION_PATTERNS = [
    (re.compile(r'^##\s+Executive\s+Summary', re.I), 'executive_summary'),
    (re.compile(r'^##\s+Introduction', re.I), 'introduction'),
    (re.compile(r'^##\s+Finding\s+(\d+)', re.I), lambda m: f'finding_{m.group(1)}'),
    (re.compile(r'^##\s+Synthesis', re.I), 'synthesis'),
    (re.compile(r'^##\s+Limitations', re.I), 'limitations'),
    (re.compile(r'^##\s+Recommendations', re.I), 'recommendations'),
    (re.compile(r'^##\s+Conclusion', re.I), 'conclusion'),
    (re.compile(r'^##\s+(.+)', re.I), lambda m: re.sub(r'\W+', '_', m.group(1).strip().lower())[:30]),
]

# Citation pattern [N] or [N, M]
CITATION_RE = re.compile(r'\[(\d+(?:,\s*\d+)*)\]')

# Sentence splitting (basic but handles abbreviations)
SENTENCE_RE = re.compile(r'(?<=[.!?])\s+(?=[A-Z])')


def classify_claim(text: str, section_id: str) -> str:
    """Heuristic claim type classification."""
    lower = text.lower()

    # Recommendation indicators
    if any(w in lower for w in ['should', 'recommend', 'suggest', 'advise', 'consider']):
        if section_id == 'recommendations':
            return 'recommendation'
        return 'recommendation'

    # Speculation indicators
    if any(w in lower for w in ['might', 'could potentially', 'it is possible', 'may eventually',
                                 'hypothetically', 'speculatively']):
        return 'speculation'

    # Synthesis indicators (often in synthesis/conclusion sections)
    if section_id in ('synthesis', 'conclusion', 'limitations'):
        if any(w in lower for w in ['overall', 'taken together', 'collectively',
                                     'the evidence suggests', 'this implies']):
            return 'synthesis'

    # Default: factual
    return 'factual'


def parse_sections(markdown: str) -> list[tuple[str, str]]:
    """Compatibility pairs, with preamble and fenced-heading awareness."""
    sections, current_id, start = [], 'preamble', 0
    for block in scan_blocks(markdown):
        if block['reason'] == 'heading':
            if markdown[start:block['start']].strip():
                sections.append((current_id, markdown[start:block['start']].strip()))
            current_id, start = block['section_id'], block['end']
    if markdown[start:].strip():
        sections.append((current_id, markdown[start:].strip()))
    return sections


def extract_sentences(text: str) -> list[str]:
    """Compatibility API; include short Chinese/list/table candidates."""
    return [block['text'] for block in scan_blocks(text) if block['kind'] == 'candidate']


def text_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def clean_candidate(text):
    text = re.sub(r'^\s*(?:[-*+]\s+|\d+[.)]\s+|>\s*)', '', text)
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    return re.sub(r'\*([^*]+)\*', r'\1', text).strip()


def scan_blocks(markdown):
    """Partition every nonblank source line/span. Offsets are Unicode codepoints.

    Candidate detection deliberately over-includes; it never declares prose
    non-factual. Table rows retain all cells plus their header as context.
    Headings/table headers remain candidates: Markdown structure does not
    establish that their content is non-factual. Code/frontmatter content
    requires an explicit reviewed exclusion.
    """
    lines = markdown.splitlines(keepends=True)
    blocks, offset, section, fence, frontmatter = [], 0, 'preamble', None, False
    headers = None
    for index, raw in enumerate(lines):
        line = raw.rstrip('\r\n')
        stripped = line.strip()
        kind, reason = 'candidate', ''
        heading = re.match(r'^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$', line)
        delimiter = re.match(r'^\s{0,3}(`{3,}|~{3,})', line)
        if index == 0 and stripped == '---':
            frontmatter = True
            kind, reason = 'structural', 'frontmatter-delimiter'
        elif frontmatter:
            kind, reason = ('structural', 'frontmatter-delimiter') if stripped == '---' else ('excluded', 'frontmatter-content')
            if stripped == '---':
                frontmatter = False
        elif fence:
            kind, reason = 'excluded', 'code-content'
            closing = re.fullmatch(r' {0,3}(`{3,}|~{3,})[ \t]*', line)
            if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= len(fence):
                kind, reason, fence = 'structural', 'code-delimiter', None
        elif delimiter:
            fence = delimiter.group(1)
            kind, reason = 'structural', 'code-delimiter'
        elif heading:
            title = heading.group(2)
            section = re.sub(r'\W+', '_', title.lower()).strip('_')[:30] or 'section'
            for pattern, value in SECTION_PATTERNS:
                match = pattern.match('## ' + title)
                if match:
                    section = value(match) if callable(value) else value
                    break
            kind, reason, headers = 'candidate', 'heading', None
        elif re.fullmatch(r'\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*', line):
            kind, reason = 'structural', 'table-separator'
        elif '|' in line and index + 1 < len(lines) and re.fullmatch(r'\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*', lines[index + 1].strip()):
            headers = line.strip()
            kind, reason = 'candidate', 'table-header'
        elif re.fullmatch(r'\s*[-*_]{3,}\s*', line):
            kind, reason = 'structural', 'separator'
        if not stripped:
            offset += len(raw)
            continue
        # Keep table rows as a contextual candidate; split prose sentence spans.
        spans = [(0, len(line))]
        if kind == 'candidate' and reason != 'heading' and '|' not in line:
            boundaries = [0] + [m.end() for m in re.finditer(
                r'[。！？](?:[”’」』])?(?:\[\d+(?:,\s*\d+)*\])*\s*|(?<=[.!?])\s+(?=[A-Z])', line)] + [len(line)]
            spans = list(zip(boundaries, boundaries[1:]))
        for start, end in spans:
            source = line[start:end]
            if not source.strip():
                continue
            start += len(source) - len(source.lstrip())
            end -= len(source) - len(source.rstrip())
            source = line[start:end]
            block = {'block_id': text_hash(f'{offset+start}:{offset+end}:{source}')[:16],
                     'start': offset + start, 'end': offset + end,
                     'source_sha256': text_hash(source), 'section_id': section,
                     'kind': kind, 'text': clean_candidate(source), 'reason': reason}
            if kind == 'candidate' and '|' in source and headers:
                block['table_header'] = headers
            blocks.append(block)
        offset += len(raw)
    return blocks


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_extract(args: argparse.Namespace) -> None:
    """Extract atomic claims from a markdown report."""
    report_path = args.report
    if not os.path.exists(report_path):
        print(json.dumps({'error': f'Report not found: {report_path}'}), file=sys.stderr)
        sys.exit(1)

    with open(report_path, 'rb') as f:
        markdown = f.read().decode('utf-8')

    coverage_path = getattr(args, 'coverage', None) or os.path.join(args.dir, 'coverage.json')
    if os.path.exists(coverage_path):
        with open(coverage_path) as f:
            previous = json.load(f)
        if previous.get('report_sha256') != text_hash(markdown):
            raise ValueError('existing coverage is stale; choose a new --coverage path')

    claims_path = os.path.join(args.dir, 'claims.jsonl')
    existing = read_jsonl(claims_path)
    by_id = {}
    for row in existing:
        cid = row['claim_id']
        if cid in by_id and row != by_id[cid]:
            raise ValueError('conflicting existing claim id: ' + cid)
        by_id[cid] = row
    existing_ids = set(by_id)
    report_hash = text_hash(markdown)
    blocks = scan_blocks(markdown)
    added = 0
    skipped = 0
    dispositions = []
    for block in blocks:
        record = {k: v for k, v in block.items() if k != 'text'}
        record['disposition'] = 'structural' if block['kind'] == 'structural' else 'pending'
        record['claim_ids'] = []
        dispositions.append(record)
        if block['kind'] == 'candidate':
            section_id, sentence = block['section_id'], block['text']
            claim_id = compute_claim_id(section_id, sentence)
            record['disposition'] = 'claim-linked'
            record['claim_ids'] = [claim_id]
            if claim_id in existing_ids:
                skipped += 1
                continue

            # Extract citation numbers from sentence
            citation_nums = []
            for m in CITATION_RE.finditer(sentence):
                nums = [int(n.strip()) for n in m.group(1).split(',')]
                citation_nums.extend(nums)

            claim = {
                'claim_id': claim_id,
                'section_id': section_id,
                'text': sentence,
                'claim_type': classify_claim(sentence, section_id),
                'cited_source_ids': [],  # Populated by linking step
                'evidence_ids': [],  # Populated by verify_claim_support
                'support_status': 'unverified',
                'extracted_at': datetime.now(timezone.utc).isoformat(),
                '_citation_numbers': citation_nums,  # Temporary, for linking
                '_citation_urls': re.findall(r'\[[^\]]+\]\((https?://[^\s)]+)\)', sentence),
            }
            append_jsonl(claims_path, claim)
            existing_ids.add(claim_id)
            added += 1

    coverage = {'schema_version': 'claim-coverage-v1', 'report_sha256': report_hash,
                'offset_unit': 'unicode-codepoint', 'author': getattr(args, 'author', None),
                'blocks': dispositions,
                'boundary': 'Candidate coverage only; no semantic review is generated.'}
    if os.path.exists(coverage_path):
        with open(coverage_path) as f:
            previous = json.load(f)
        if previous.get('report_sha256') != report_hash:
            raise ValueError('existing coverage is stale; choose a new --coverage path')
        # Never overwrite a reviewed coverage disposition on an idempotent run.
    else:
        with open(coverage_path, 'w') as f:
            json.dump(coverage, f, ensure_ascii=False, indent=2)

    print(json.dumps({
        'status': 'ok',
        'claims_added': added,
        'claims_skipped': skipped,
        'total_claims': len(existing_ids),
        'coverage_path': coverage_path,
        'report_sha256': report_hash,
    }))


def cmd_add(args: argparse.Namespace) -> None:
    """Manually add a single claim."""
    data = json.loads(args.json)
    section_id = data.get('section_id', 'unknown')
    text = data.get('text', '')
    if not text:
        print(json.dumps({'error': 'text is required'}), file=sys.stderr)
        sys.exit(1)

    claim_id = compute_claim_id(section_id, text)
    claims_path = os.path.join(args.dir, 'claims.jsonl')

    existing = read_jsonl(claims_path)
    for row in existing:
        if row.get('claim_id') == claim_id:
            print(json.dumps({'status': 'duplicate', 'claim_id': claim_id}))
            return

    valid_types = {'factual', 'synthesis', 'recommendation', 'speculation'}
    claim_type = data.get('claim_type', 'factual')
    if claim_type not in valid_types:
        claim_type = 'factual'

    claim = {
        'claim_id': claim_id,
        'section_id': section_id,
        'text': text,
        'claim_type': claim_type,
        'cited_source_ids': data.get('cited_source_ids', []),
        'evidence_ids': data.get('evidence_ids', []),
        'support_status': 'unverified',
        'extracted_at': datetime.now(timezone.utc).isoformat(),
    }
    append_jsonl(claims_path, claim)
    print(json.dumps({'status': 'added', 'claim_id': claim_id}))


def cmd_list(args: argparse.Namespace) -> None:
    """List claims with optional filters."""
    claims_path = os.path.join(args.dir, 'claims.jsonl')
    rows = read_jsonl(claims_path)

    if args.section:
        rows = [r for r in rows if r.get('section_id') == args.section]
    if args.type:
        rows = [r for r in rows if r.get('claim_type') == args.type]
    if args.status:
        rows = [r for r in rows if r.get('support_status') == args.status]

    # Deduplicate
    seen = set()
    unique = []
    for r in rows:
        cid = r.get('claim_id')
        if cid not in seen:
            seen.add(cid)
            unique.append(r)

    print(json.dumps({'count': len(unique), 'claims': unique}, indent=2, ensure_ascii=False))


def cmd_stats(args: argparse.Namespace) -> None:
    """Show claim statistics."""
    claims_path = os.path.join(args.dir, 'claims.jsonl')
    rows = read_jsonl(claims_path)

    # Deduplicate
    seen = set()
    unique = []
    for r in rows:
        cid = r.get('claim_id')
        if cid not in seen:
            seen.add(cid)
            unique.append(r)

    by_type = {}
    by_status = {}
    by_section = {}
    for r in unique:
        t = r.get('claim_type', 'unknown')
        s = r.get('support_status', 'unknown')
        sec = r.get('section_id', 'unknown')
        by_type[t] = by_type.get(t, 0) + 1
        by_status[s] = by_status.get(s, 0) + 1
        by_section[sec] = by_section.get(sec, 0) + 1

    print(json.dumps({
        'total': len(unique),
        'by_type': by_type,
        'by_status': by_status,
        'by_section': by_section,
    }, indent=2))


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        prog='extract_claims',
        description='Atomic claim extraction and ledger for deep-research v3.0',
    )
    sub = parser.add_subparsers(dest='command', required=True)

    # extract
    p_ext = sub.add_parser('extract', help='Extract claims from markdown report')
    p_ext.add_argument('--report', required=True, help='Path to report.md')
    p_ext.add_argument('--dir', required=True, help='Run directory containing claims.jsonl')
    p_ext.add_argument('--coverage', help='Coverage sidecar path; defaults to DIR/coverage.json')
    p_ext.add_argument('--author', help='Report author identity for independent exclusion review')

    # add
    p_add = sub.add_parser('add', help='Manually add a single claim')
    p_add.add_argument('--json', required=True, help='JSON with section_id, text, claim_type')
    p_add.add_argument('--dir', required=True, help='Run directory')

    # list
    p_list = sub.add_parser('list', help='List claims')
    p_list.add_argument('--dir', required=True, help='Run directory')
    p_list.add_argument('--section', default=None, help='Filter by section_id')
    p_list.add_argument('--type', default=None, help='Filter by claim_type')
    p_list.add_argument('--status', default=None, help='Filter by support_status')

    # stats
    p_stats = sub.add_parser('stats', help='Claim statistics')
    p_stats.add_argument('--dir', required=True, help='Run directory')

    args = parser.parse_args()
    dispatch = {
        'extract': cmd_extract,
        'add': cmd_add,
        'list': cmd_list,
        'stats': cmd_stats,
    }
    dispatch[args.command](args)


if __name__ == '__main__':
    main()
