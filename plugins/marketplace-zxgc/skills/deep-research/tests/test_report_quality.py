"""Structural checks and scaffold state must not claim semantic completion."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from validate_report import ReportValidator
from research_engine import ResearchEngine, ResearchMode


class ReportQualityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.report = self.root / 'report.md'

    def document(self, profile='general', chinese=False, numbered=False):
        sections = []
        for key in ReportValidator.PROFILES[profile]:
            aliases = ReportValidator.ALIASES[key]
            title = next((a for a in aliases if any(ord(c) > 127 for c in a)), aliases[0]) if chinese else aliases[0]
            body = '研究证据与边界仍需语义审查。' if chinese else 'Evidence and limitations require semantic assessment.'
            body += ' [1]' if numbered else ' [Primary source](https://example.org/source)'
            if key == 'bibliography':
                body = '[1] Primary source https://example.org/source' if numbered else '- [Primary source](https://example.org/source)'
            sections.append('## ' + title + '\n' + body)
        self.report.write_text('\n\n'.join(sections), encoding='utf-8')

    def validate(self, **kwargs):
        validator = ReportValidator(self.report, **kwargs)
        with contextlib.redirect_stdout(io.StringIO()):
            passed = validator.validate()
        return passed, validator

    def test_empty_report_fails(self):
        self.report.write_text('')
        passed, validator = self.validate()
        self.assertFalse(passed)
        self.assertEqual(validator.result['structural_status'], 'fail')

    def test_profiles_chinese_and_english_inline(self):
        for profile in ReportValidator.PROFILES:
            for chinese in (False, True):
                with self.subTest(profile=profile, chinese=chinese):
                    self.document(profile, chinese)
                    passed, validator = self.validate(profile=profile)
                    self.assertTrue(passed, validator.errors)
                    self.assertEqual(validator.result['semantic_status'], 'not_evaluated')
                    self.assertEqual(validator.result['delivery_status'], 'partial')

    def test_legacy_numbered_report(self):
        self.document(numbered=True)
        passed, validator = self.validate()
        self.assertTrue(passed, validator.errors)

    def test_reader_report_without_internal_audit_sections(self):
        titles = ['决策摘要', '总体方案', '公开研究机制比较', '接入顺序、责任与路线图', '待决策、边界与来源']
        self.report.write_text('\n\n'.join('## ' + title + '\n具体的决策与证据。[来源](https://example.org/source)' for title in titles))
        passed, validator = self.validate(profile='technical-decision')
        self.assertTrue(passed, validator.errors)
        self.assertFalse(validator.warnings)
        self.assertEqual(validator.result['semantic_status'], 'not_evaluated')

    def test_each_required_dimension_needs_body(self):
        for key in ReportValidator.PROFILES['general']:
            with self.subTest(key=key):
                self.document()
                validator = ReportValidator(self.report)
                body = validator._section(key)
                title = ReportValidator.ALIASES[key][0]
                self.report.write_text(self.report.read_text().replace('## ' + title + '\n' + body,
                    '## ' + title + '\n<!-- empty -->\n### Empty subsection\n---'))
                passed, validator = self.validate()
                self.assertFalse(passed)
                self.assertIn(key, validator.result['missing_dimensions'])

    def test_blank_review_provenance_rejected(self):
        self.document()
        for reviewer, evidence in [(' ', ['actual assessment']), ('reviewer', ' '), ('reviewer', [' ']), ('reviewer', [])]:
            with self.subTest(reviewer=reviewer, evidence=evidence):
                review = self.root / 'review.json'
                review.write_text(json.dumps({'report_sha256': hashlib.sha256(self.report.read_bytes()).hexdigest(),
                    'profile': 'general', 'reviewer': reviewer, 'evidence': evidence, 'status': 'pass'}))
                passed, validator = self.validate(review_path=review)
                self.assertFalse(passed)
                self.assertEqual(validator.result['semantic_status'], 'invalid_review')

    def test_heading_only_document_fails(self):
        self.report.write_text('\n'.join('## ' + ReportValidator.ALIASES[k][0] for k in ReportValidator.PROFILES['general']))
        self.assertFalse(self.validate()[0])

    def test_mentions_do_not_count_as_headings(self):
        self.document()
        self.report.write_text(self.report.read_text().replace('## Introduction', 'Introduction'))
        self.assertFalse(self.validate()[0])

    def test_missing_profile_dimension_fails(self):
        self.document('industry-survey')
        self.report.write_text(self.report.read_text().replace('## Industry Landscape', 'Landscape mentioned in prose'))
        passed, validator = self.validate(profile='industry-survey')
        self.assertFalse(passed)
        self.assertIn('landscape', validator.result['missing_dimensions'])

    def test_review_requires_current_hash(self):
        self.document()
        review = self.root / 'review.json'
        payload = {'report_sha256': hashlib.sha256(self.report.read_bytes()).hexdigest(), 'profile': 'general',
                   'reviewer': 'external-review-fixture', 'evidence': ['fixture only: no real-world quality claim'], 'status': 'pass'}
        review.write_text(json.dumps(payload))
        passed, validator = self.validate(review_path=review)
        self.assertTrue(passed)
        self.assertEqual(validator.result['delivery_status'], 'pass')
        self.report.write_text(self.report.read_text() + '\nChanged text')
        passed, validator = self.validate(review_path=review)
        self.assertFalse(passed)
        self.assertEqual(validator.result['semantic_status'], 'invalid_review')

    def test_semantic_required_cli_rejects_format_only(self):
        self.document()
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'validate_report.py'
        result = subprocess.run([sys.executable, str(script), '--report', str(self.report), '--require-semantic-review'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('not_evaluated', result.stdout)

    def test_scaffold_no_phantom_report_or_completion(self):
        engine = ResearchEngine(ResearchMode.QUICK, self.root)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            report = engine.run_pipeline('test research')
        self.assertIsNone(report)
        self.assertNotIn('PIPELINE COMPLETE', output.getvalue())
        self.assertNotIn('Research complete!', output.getvalue())
        self.assertFalse(list(self.root.glob('*.md')))
        state = json.loads(next(self.root.glob('research_state_*.json')).read_text())
        self.assertEqual(state['metadata']['execution_status'], 'instructions_displayed')
        self.assertTrue(all(p['status'] == 'instructions_displayed' for p in state['metadata']['phase_results']))


if __name__ == '__main__':
    unittest.main()
