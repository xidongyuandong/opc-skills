"""Coverage negative regressions; review fixtures are synthetic assertions only."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from extract_claims import scan_blocks, text_hash, compute_claim_id
from check_claim_coverage import check, disposition_hash


def fixture(report):
    blocks, claims = [], []
    for candidate in scan_blocks(report):
        block = {k: v for k, v in candidate.items() if k != 'text'}
        block.update(disposition='structural' if candidate['kind'] == 'structural' else 'pending', claim_ids=[])
        if candidate['kind'] == 'candidate':
            cid = compute_claim_id(candidate['section_id'], candidate['text'])
            block.update(disposition='claim-linked', claim_ids=[cid])
            claims.append({'claim_id': cid, 'text': candidate['text'], 'section_id': candidate['section_id'], 'claim_type': 'factual'})
        blocks.append(block)
    return claims, {'schema_version': 'claim-coverage-v1', 'offset_unit': 'unicode-codepoint',
                    'report_sha256': text_hash(report), 'author': 'fixture-author', 'blocks': blocks}


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.report = '首段是事实。\n## 结果\n- 延迟20ms。\n| 方法 | 准确率 |\n|---|---|\n| A | 90% |\n'
        self.claims, self.coverage = fixture(self.report)

    def result(self):
        return check(self.report, self.claims, self.coverage)

    def test_complete_candidates_not_semantic_complete(self):
        result = self.result()
        self.assertTrue(result['machine_complete'])
        self.assertFalse(result['semantic_complete'])
        self.assertEqual(result['candidate_count'], 5)

    def test_heading_and_table_header_cannot_be_structural_bypass(self):
        for reason in ('heading', 'table-header'):
            with self.subTest(reason=reason):
                claims, coverage = fixture(self.report)
                block = next(b for b in coverage['blocks'] if b['reason'] == reason)
                block.update(kind='structural', disposition='structural', claim_ids=[])
                self.assertFalse(check(self.report, claims, coverage)['machine_complete'])

    def test_missing_claim_block_or_bad_span_fails(self):
        for corruption in ('claim', 'block', 'span', 'hash', 'overlap', 'text', 'duplicate'):
            with self.subTest(corruption=corruption):
                claims, coverage = fixture(self.report)
                if corruption == 'claim': claims.pop()
                if corruption == 'block': coverage['blocks'].pop()
                if corruption == 'span': coverage['blocks'][0]['end'] += 1
                if corruption == 'hash': coverage['report_sha256'] = '0' * 64
                if corruption == 'overlap': coverage['blocks'][-1]['start'] = 0
                if corruption == 'text': claims[0]['text'] = '替换的事实。'
                if corruption == 'duplicate': claims.append(copy.deepcopy(claims[0]))
                self.assertFalse(check(self.report, claims, coverage)['machine_complete'])

    def test_one_character_change_fails(self):
        self.assertFalse(check(self.report.replace('20', '21'), self.claims, self.coverage)['machine_complete'])

    def test_nonfactual_labels_cannot_evade_review(self):
        for claim in self.claims: claim['claim_type'] = 'recommendation'
        self.assertEqual(self.result()['status'], 'needs_review')
        self.assertFalse(self.result()['machine_complete'])

    def test_reviewed_exclusion_bound_to_report_and_disposition(self):
        block = self.coverage['blocks'][0]
        block.update(disposition='non-factual', claim_ids=[], reason='Synthetic review case only.')
        self.assertFalse(self.result()['machine_complete'])
        block['review'] = {'status': 'approved', 'reviewer': 'fixture-reviewer',
                           'rationale': 'Synthetic assertion, not a real semantic review.',
                           'reviewed_at': '2026-09-07T00:00:00Z',
                           'report_sha256': self.coverage['report_sha256'],
                           'disposition_sha256': disposition_hash(block)}
        self.assertTrue(self.result()['machine_complete'])
        self.assertFalse(self.result()['semantic_complete'])
        block['reason'] += ' Changed.'
        self.assertFalse(self.result()['machine_complete'])

    def test_self_review_rejected(self):
        block = self.coverage['blocks'][0]
        block.update(disposition='excluded', claim_ids=[], reason='Fixture')
        block['review'] = {'status': 'approved', 'reviewer': 'fixture-author',
                           'rationale': 'Fixture', 'reviewed_at': 'now',
                           'report_sha256': self.coverage['report_sha256'],
                           'disposition_sha256': disposition_hash(block)}
        self.assertFalse(self.result()['machine_complete'])

    def test_code_content_requires_disposition_review(self):
        report = '事实。\n```py\nx = 2\n```\n'
        claims, coverage = fixture(report)
        result = check(report, claims, coverage)
        self.assertEqual(result['status'], 'needs_review')

    def test_invalid_closing_fence_cannot_hide_assertion(self):
        report = '事实。\n~~~\n~~~ Accuracy increased 99%\n## still code\n~~~\n'
        claims, coverage = fixture(report)
        blocks = scan_blocks(report)
        content = [b for b in blocks if b['reason'] == 'code-content']
        self.assertEqual([b['text'] for b in content],
                         ['~~~ Accuracy increased 99%', '## still code'])
        result = check(report, claims, coverage)
        self.assertEqual(result['status'], 'needs_review')
        self.assertFalse(result['machine_complete'])

    def test_cli_extract_and_strict_check_crlf(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            report = directory / 'report.md'
            report.write_bytes(self.report.replace('\n', '\r\n').encode('utf-8'))
            result = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'extract_claims.py'), 'extract',
                                     '--report', str(report), '--dir', folder, '--author', 'writer'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            command = [sys.executable, '-B', str(SCRIPTS / 'check_claim_coverage.py'), '--report', str(report),
                       '--claims', str(directory / 'claims.jsonl'), '--coverage', str(directory / 'coverage.json'), '--strict']
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertFalse(json.loads(result.stdout)['semantic_complete'])
            result = subprocess.run(command + ['--require-semantic-review'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)


if __name__ == '__main__':
    unittest.main()
