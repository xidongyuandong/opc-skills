#!/usr/bin/env python3
"""Frozen negative regressions exercise production validators, not labels alone.

These synthetic cases prove rejection boundaries, not research report quality.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CASES = [json.loads(line) for line in
         (ROOT / 'evals/research_quality_cases.jsonl').read_text().splitlines() if line.strip()]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


class TestFrozenResearchQuality(unittest.TestCase):
    def test_fixed_claim_cases_execute_strict_cli(self):
        support = module('verify_claim_support')
        for case in (c for c in CASES if c['kind'] == 'claim'):
            with self.subTest(case=case['id']), tempfile.TemporaryDirectory() as folder:
                directory = Path(folder)
                rows = [{'evidence_id': 'e1', 'source_id': 's1', 'quote': case['quote']}]
                claim = {'claim_id': 'c1', 'section_id': 'analysis', 'text': case['claim'],
                         'claim_type': 'factual', 'evidence_ids': ['e1'],
                         'support_status': 'unverified'}
                if case.get('review'):
                    claim['semantic_review'] = {
                        'claim_sha256': support.claim_hash(claim['text']),
                        'evidence_sha256': support.evidence_hash(rows),
                        'verdict': 'supported', 'reviewer': 'synthetic-test-reviewer',
                        'rationale': 'Fixture assertion only.',
                        'reviewed_at': '2026-09-07T00:00:00Z'}
                    if case['review'] == 'stale_claim':
                        claim['text'] += ' This holds for all customers.'
                    else:
                        rows[0]['quote'] += ' Provisional estimate.'
                (directory / 'claims.jsonl').write_text(json.dumps(claim) + '\n')
                (directory / 'evidence.jsonl').write_text(json.dumps(rows[0]) + '\n')
                (directory / 'sources.jsonl').write_text(json.dumps({'source_id': 's1'}) + '\n')
                result = subprocess.run([sys.executable, str(ROOT / 'scripts/verify_claim_support.py'),
                                         'verify', '--dir', folder, '--strict'],
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                receipt = json.loads(result.stdout)
                self.assertEqual(receipt['factual_unresolved'], 1)
                actual = json.loads((directory / 'claims.jsonl').read_text())
                self.assertEqual(actual['support_status'], case['expected'])
                if case.get('reason'):
                    self.assertIn(case['reason'], actual['_support_notes'])

    def test_fixed_profiles_and_pending_semantic_delivery(self):
        validator_class = module('validate_report').ReportValidator
        for case in (c for c in CASES if c['kind'] == 'profile'):
            for profile, missing in case['expected_missing'].items():
                with self.subTest(case=case['id'], profile=profile), tempfile.TemporaryDirectory() as folder:
                    report = Path(folder) / 'report.md'
                    report.write_text('\n\n'.join('## ' + title + '\n\n' +
                        ('[Primary source](https://example.org/reference)' if title == 'Bibliography'
                         else 'This section records the scope and evidence boundary [1].')
                        for title in case['headings']).replace(' [1]', ''))
                    validator = validator_class(report, profile=profile)
                    with contextlib.redirect_stdout(io.StringIO()):
                        validator.validate()
                    self.assertEqual(validator.result['missing_dimensions'], missing)
                    self.assertEqual(validator.result['structural_status'], 'fail' if missing else 'pass')
                    self.assertEqual(validator.result['semantic_status'], 'not_evaluated')
                    self.assertNotEqual(validator.result['delivery_status'], 'pass')

    def test_fixed_engine_case_runs_real_cli(self):
        case = next(c for c in CASES if c['kind'] == 'engine')
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/research_engine.py'),
                                     '--query', 'synthetic regression', '--mode', case['mode'],
                                     '--output-dir', folder], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            states = list(Path(folder).glob('research_state_*.json'))
            self.assertEqual(len(states), 1)
            state = json.loads(states[0].read_text())
            self.assertEqual(state['metadata']['execution_status'], case['expected'])
            self.assertTrue(state['metadata']['phase_results'])
            self.assertTrue(all(p['status'] == case['expected']
                                for p in state['metadata']['phase_results']))
            self.assertIn('research has not been executed', result.stdout)
            self.assertIn('No report artifact generated', result.stdout)
            self.assertEqual(list(Path(folder).glob('*.md')), [])


if __name__ == '__main__':
    unittest.main()
