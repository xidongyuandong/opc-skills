#!/usr/bin/env python3
"""Tests for verify_claim_support.py CLI."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), '..', 'scripts', 'verify_claim_support.py')


def run_vcs(*args: str, expect_fail: bool = False) -> dict | str:
    """Run verify_claim_support.py."""
    result = subprocess.run(
        [sys.executable, SCRIPT, *args],
        capture_output=True, text=True,
    )
    if result.returncode != 0 and not expect_fail:
        raise RuntimeError(f'Exit {result.returncode}: {result.stderr}\n{result.stdout}')
    if expect_fail and result.returncode == 0:
        raise AssertionError('Expected nonzero exit status')
    stdout = result.stdout.strip()
    if stdout.startswith('{'):
        return json.loads(stdout)
    return stdout


def write_jsonl(path: str, rows: list[dict]):
    with open(path, 'w') as f:
        for row in rows:
            f.write(json.dumps(row) + '\n')


class TestVerifySupported(unittest.TestCase):
    """Claims with matching evidence should be supported."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        # Sources
        write_jsonl(os.path.join(self.tmpdir, 'sources.jsonl'), [
            {'source_id': 'src_quantum_001', 'title': 'Quantum Computing 2024'},
        ])
        # Evidence with clear overlap to the claim
        write_jsonl(os.path.join(self.tmpdir, 'evidence.jsonl'), [
            {
                'evidence_id': 'ev_shor_001',
                'source_id': 'src_quantum_001',
                'quote': "Shor's algorithm can factor large integers exponentially faster than any known classical algorithm, threatening RSA-2048 encryption.",
                'evidence_type': 'direct_quote',
            },
        ])
        # Claim that matches the evidence
        write_jsonl(os.path.join(self.tmpdir, 'claims.jsonl'), [
            {
                'claim_id': 'clm_factor_001',
                'section_id': 'finding_1',
                'text': "Shor's algorithm can factor large numbers exponentially faster than classical methods, threatening RSA-2048.",
                'claim_type': 'factual',
                'cited_source_ids': ['src_quantum_001'],
                'evidence_ids': ['ev_shor_001'],
                'support_status': 'unverified',
            },
        ])

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_supported_claim(self):
        out = run_vcs('verify', '--dir', self.tmpdir)
        self.assertEqual(out['status'], 'pass')
        self.assertEqual(out['factual_unsupported'], 0)

        # Check updated claims file
        claims = []
        with open(os.path.join(self.tmpdir, 'claims.jsonl')) as f:
            for line in f:
                claims.append(json.loads(line))
        self.assertEqual(claims[0]['support_status'], 'needs_review')


class TestVerifyUnsupported(unittest.TestCase):
    """Claims without evidence should be unsupported."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        write_jsonl(os.path.join(self.tmpdir, 'sources.jsonl'), [])
        write_jsonl(os.path.join(self.tmpdir, 'evidence.jsonl'), [])
        write_jsonl(os.path.join(self.tmpdir, 'claims.jsonl'), [
            {
                'claim_id': 'clm_no_ev_001',
                'section_id': 'finding_1',
                'text': 'The population of Mars is 500 million as of 2025.',
                'claim_type': 'factual',
                'cited_source_ids': [],
                'evidence_ids': [],
                'support_status': 'unverified',
            },
        ])

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_unsupported_no_evidence(self):
        out = run_vcs('verify', '--dir', self.tmpdir)
        self.assertEqual(out['factual_unsupported'], 1)
        self.assertEqual(out['status'], 'pass')  # Non-strict by default

    def test_strict_fails(self):
        out = run_vcs('verify', '--dir', self.tmpdir, '--strict', expect_fail=True)
        self.assertEqual(out['status'], 'fail')


class TestVerifyMixed(unittest.TestCase):
    """Mixed claim types with different thresholds."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        write_jsonl(os.path.join(self.tmpdir, 'sources.jsonl'), [])
        write_jsonl(os.path.join(self.tmpdir, 'evidence.jsonl'), [])
        write_jsonl(os.path.join(self.tmpdir, 'claims.jsonl'), [
            {
                'claim_id': 'clm_spec_001',
                'section_id': 'finding_1',
                'text': 'Quantum computers might eventually solve protein folding in real time.',
                'claim_type': 'speculation',
                'cited_source_ids': [],
                'evidence_ids': [],
                'support_status': 'unverified',
            },
            {
                'claim_id': 'clm_rec_001',
                'section_id': 'recommendations',
                'text': 'Organizations should begin PQC migration planning immediately.',
                'claim_type': 'recommendation',
                'cited_source_ids': [],
                'evidence_ids': [],
                'support_status': 'unverified',
            },
        ])

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_speculation_passes(self):
        out = run_vcs('verify', '--dir', self.tmpdir)
        # Speculation doesn't need evidence
        claims = []
        with open(os.path.join(self.tmpdir, 'claims.jsonl')) as f:
            for line in f:
                claims.append(json.loads(line))
        spec = [c for c in claims if c['claim_type'] == 'speculation'][0]
        self.assertEqual(spec['support_status'], 'supported')


class TestVerifyPartial(unittest.TestCase):
    """Evidence with partial overlap should result in partial status."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        write_jsonl(os.path.join(self.tmpdir, 'sources.jsonl'), [
            {'source_id': 'src_nist_001', 'title': 'NIST PQC Standards'},
        ])
        write_jsonl(os.path.join(self.tmpdir, 'evidence.jsonl'), [
            {
                'evidence_id': 'ev_nist_001',
                'source_id': 'src_nist_001',
                'quote': 'NIST announced the standardization of CRYSTALS-Kyber for key encapsulation.',
                'evidence_type': 'direct_quote',
            },
        ])
        # Claim mentions NIST but adds unverified detail about timeline
        write_jsonl(os.path.join(self.tmpdir, 'claims.jsonl'), [
            {
                'claim_id': 'clm_nist_time',
                'section_id': 'finding_2',
                'text': 'NIST standardized four lattice-based algorithms in 2024, covering both encryption and signatures.',
                'claim_type': 'factual',
                'cited_source_ids': ['src_nist_001'],
                'evidence_ids': ['ev_nist_001'],
                'support_status': 'unverified',
            },
        ])

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_partial_support(self):
        out = run_vcs('verify', '--dir', self.tmpdir)
        claims = []
        with open(os.path.join(self.tmpdir, 'claims.jsonl')) as f:
            for line in f:
                claims.append(json.loads(line))
        # Should be partial or needs_review (not fully supported due to number/detail mismatch)
        self.assertIn(claims[0]['support_status'], ('partial', 'needs_review', 'unsupported'))


class TestSupportScore(unittest.TestCase):
    """Unit tests for compute_support_score."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
        from verify_claim_support import compute_support_score
        cls.score = staticmethod(compute_support_score)

    def test_identical_text(self):
        status, score, _ = self.score(
            'RSA-2048 uses 2048-bit keys for encryption.',
            ['RSA-2048 uses 2048-bit keys for encryption.'],
        )
        self.assertEqual(status, 'needs_review')
        self.assertGreater(score, 0.8)

    def test_no_evidence(self):
        status, score, _ = self.score('Any claim text.', [])
        self.assertEqual(status, 'unsupported')
        self.assertEqual(score, 0.0)

    def test_unrelated_evidence(self):
        status, score, _ = self.score(
            'The moon landing occurred in 1969.',
            ['Bananas are a good source of potassium and fiber.'],
        )
        self.assertIn(status, ('needs_review', 'unsupported'))
        self.assertLess(score, 0.35)

    def test_conflict_screen(self):
        cases = [
            ('Revenue increased 20% in 2024.', 'Revenue decreased 20% in 2024.', 'direction'),
            ('收入提高20%。', '收入降低20%。', 'direction'),
            ('Latency is 20 ms.', 'Latency is 20 s.', 'unit'),
            ('Revenue rose in 2024.', 'Revenue rose in 2023.', 'year'),
            ('Launch is 2024-01-01.', 'Launch is 2024-02-01.', 'time'),
            ('The model supports tools.', 'The model does not support tools.', 'negation'),
        ]
        for claim, quote, reason in cases:
            with self.subTest(reason=reason):
                status, _, notes = self.score(claim, [quote])
                self.assertEqual(status, 'unsupported')
                self.assertIn(reason, notes)


class TestNumericTokens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
        from verify_claim_support import extract_numbers, conflict_reasons
        cls.numbers = staticmethod(extract_numbers)
        cls.conflicts = staticmethod(conflict_reasons)

    def test_cjk_adjacent_decimal_is_complete(self):
        self.assertEqual(self.numbers('精确率为0.102，F1为0.2090。'), {'0.102', '0.209'})

    def test_equivalent_decimal_spellings(self):
        self.assertEqual(self.numbers('0.2090 .209 000.20900 +0.209'), {'0.209'})

    def test_decimal_normalization_is_lossless(self):
        value = '0.123456789012345678901234567890123456789'
        self.assertEqual(self.numbers(value + '00'), {value})

    def test_signs_and_zero(self):
        self.assertEqual(self.numbers('-0.20 +0.20 -0.000'), {'-0.2', '0.2', '0'})
        self.assertIn('number conflict', self.conflicts('值为-0.20。', '值为0.20。'))

    def test_unicode_minus_preserves_true_conflict(self):
        self.assertEqual(self.numbers('值为−0.20。'), {'-0.2'})
        self.assertIn('number conflict', self.conflicts('值为−0.20。', '值为0.20。'))

    def test_multidot_versions_remain_opaque(self):
        self.assertEqual(self.numbers('version 1.2.3 and 1.02.3'), {'1.2.3', '1.02.3'})
        self.assertIn('number conflict', self.conflicts('version 1.2.3', 'version 1.2.4'))

    def test_x_words_are_not_multiplier_units(self):
        self.assertEqual(self.numbers('2 X-rays and 2 x-axis labels'), {'2'})

    def test_suffix_units_are_preserved(self):
        self.assertEqual(self.numbers('20.0% 20.00 % 2.0X 2x'), {'20%', '2x'})
        for claim, quote in [('值为20%。', '值为20。'), ('值为2x。', '值为2。'),
                             ('值为0.209。', '值为0.309。')]:
            with self.subTest(claim=claim):
                self.assertIn('number conflict', self.conflicts(claim, quote))

    def test_identifiers_and_decimal_tails(self):
        self.assertEqual(self.numbers('item_123 ABC123 version1.209'), set())
        self.assertEqual(self.numbers('值为0.209.'), {'0.209'})


class TestSemanticReview(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.run_dir = self.temp.name
        write_jsonl(os.path.join(self.run_dir, 'sources.jsonl'), [{'source_id': 's1'}])
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
        from verify_claim_support import claim_hash, evidence_hash
        self.claim_hash, self.evidence_hash = claim_hash, evidence_hash
        self.rows = [{'evidence_id': 'e1', 'source_id': 's1',
                      'quote': 'Revenue increased 20% in 2024.'}]
        self.claim = {'claim_id': 'c1', 'section_id': 'results',
                      'text': self.rows[0]['quote'], 'claim_type': 'factual',
                      'evidence_ids': ['e1'], 'support_status': 'unverified'}

    def review(self, verdict='supported'):
        self.claim['semantic_review'] = {
            'claim_sha256': self.claim_hash(self.claim['text']),
            'evidence_sha256': self.evidence_hash(self.rows),
            'verdict': verdict, 'reviewer': 'test-reviewer',
            'rationale': 'Fixture assertion, not production research evidence.',
            'reviewed_at': '2026-09-07T00:00:00Z'}

    def verify(self, fail=False):
        write_jsonl(os.path.join(self.run_dir, 'evidence.jsonl'), self.rows)
        write_jsonl(os.path.join(self.run_dir, 'claims.jsonl'), [self.claim])
        out = run_vcs('verify', '--dir', self.run_dir, '--strict', expect_fail=fail)
        self.assertEqual(out['status'], 'fail' if fail else 'pass')
        with open(os.path.join(self.run_dir, 'claims.jsonl')) as f:
            return json.loads(f.readline())

    def test_strict_rejects_overlap_only(self):
        self.assertEqual(self.verify(True)['support_status'], 'needs_review')

    def test_current_review_passes(self):
        self.review()
        self.assertEqual(self.verify()['support_status'], 'supported')

    def test_decimal_equivalence_still_requires_review(self):
        self.claim['text'] = 'File F1为0.209。'
        self.rows[0]['quote'] = 'File F1 is 0.2090.'
        self.assertEqual(self.verify(True)['support_status'], 'needs_review')
        self.review()
        self.assertEqual(self.verify()['support_status'], 'supported')

    def test_decimal_and_unit_conflicts_cannot_be_reviewed_away(self):
        for claim, quote in [('值为0.209。', '值为0.309。'),
                             ('值为20%。', '值为20。'),
                             ('Latency is 20.0 ms.', 'Latency is 20 s.')]:
            with self.subTest(claim=claim):
                self.claim['text'] = claim
                self.rows[0]['quote'] = quote
                self.review()
                self.assertEqual(self.verify(True)['support_status'], 'unsupported')

    def test_changed_claim_rejects_review(self):
        self.review()
        self.claim['text'] += ' Profit also improved.'
        self.assertIn('stale', self.verify(True)['_support_notes'])

    def test_changed_evidence_rejects_review(self):
        self.review()
        self.rows[0]['quote'] += ' Preliminary estimates.'
        self.assertIn('stale', self.verify(True)['_support_notes'])

    def test_changed_provenance_rejects_review(self):
        self.review()
        self.rows[0]['source_id'] = 'different-source'
        self.assertIn('stale', self.verify(True)['_support_notes'])

    def test_missing_review_rationale_fails(self):
        self.review()
        self.claim['semantic_review']['rationale'] = ' '
        self.verify(True)

    def test_cited_source_cannot_mask_explicit_conflicting_evidence(self):
        self.claim['cited_source_ids'] = ['s1']
        self.rows[0]['quote'] = 'Revenue decreased 20% in 2024.'
        self.rows.append({'evidence_id': 'e2', 'source_id': 's1', 'quote': self.claim['text']})
        self.assertEqual(self.verify(True)['support_status'], 'unsupported')

    def test_conflict_cannot_be_overridden(self):
        self.rows[0]['quote'] = 'Revenue decreased 20% in 2024.'
        self.review()
        self.assertEqual(self.verify(True)['support_status'], 'unsupported')

    def test_all_unresolved_review_verdicts_fail(self):
        for verdict in ('partial', 'needs_review', 'unsupported', 'unverified'):
            with self.subTest(verdict=verdict):
                self.review(verdict)
                self.verify(True)

    def test_missing_evidence_link_fails(self):
        self.review()
        self.claim['evidence_ids'].append('missing')
        self.assertEqual(self.verify(True)['support_status'], 'needs_review')

    def test_missing_cited_source_fails(self):
        self.review()
        self.claim['cited_source_ids'] = ['missing']
        self.assertIn('cited source missing', self.verify(True)['_support_notes'])

    def test_mismatched_cited_source_fails(self):
        write_jsonl(os.path.join(self.run_dir, 'sources.jsonl'),
                    [{'source_id': 's1'}, {'source_id': 's2'}])
        self.review()
        self.claim['cited_source_ids'] = ['s2']
        self.assertIn('does not match', self.verify(True)['_support_notes'])

    def test_missing_evidence_source_registry_fails(self):
        self.review()
        write_jsonl(os.path.join(self.run_dir, 'sources.jsonl'), [])
        self.assertIn('evidence source missing', self.verify(True)['_support_notes'])

    def test_matching_cited_and_registered_source_passes(self):
        self.review()
        self.claim['cited_source_ids'] = ['s1']
        self.assertEqual(self.verify()['support_status'], 'supported')

    def test_conflicting_duplicate_claims_preserved_and_rejected(self):
        self.review()
        path = os.path.join(self.run_dir, 'claims.jsonl')
        rows = [self.claim, {**self.claim, 'text': 'Different statement.'}]
        write_jsonl(path, rows)
        with open(path) as f:
            before = f.read()
        result = run_vcs('verify', '--dir', self.run_dir, '--strict', expect_fail=True)
        self.assertEqual(result['verified'], 0)
        self.assertIn('conflicting claim id', result['errors'][0])
        with open(path) as f:
            self.assertEqual(f.read(), before)

    def test_identical_duplicates_deduplicate(self):
        self.review()
        write_jsonl(os.path.join(self.run_dir, 'evidence.jsonl'), self.rows)
        write_jsonl(os.path.join(self.run_dir, 'claims.jsonl'), [self.claim, self.claim])
        result = run_vcs('verify', '--dir', self.run_dir, '--strict')
        self.assertEqual(result['verified'], 1)

    def test_empty_and_missing_claims_fail_without_creating_files(self):
        missing = os.path.join(self.run_dir, 'nonexistent')
        result = run_vcs('verify', '--dir', missing, '--strict', expect_fail=True)
        self.assertEqual(result['status'], 'fail')
        self.assertFalse(os.path.exists(missing))
        result = run_vcs('verify', '--dir', self.run_dir, '--strict', expect_fail=True)
        self.assertFalse(os.path.exists(os.path.join(self.run_dir, 'claims.jsonl')))
        path = os.path.join(self.run_dir, 'claims.jsonl')
        write_jsonl(path, [])
        result = run_vcs('verify', '--dir', self.run_dir, '--strict', expect_fail=True)
        self.assertEqual(result['verified'], 0)
        self.assertEqual(os.path.getsize(path), 0)


if __name__ == '__main__':
    unittest.main()
