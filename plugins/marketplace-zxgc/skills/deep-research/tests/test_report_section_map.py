import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('mapped_report', Path(__file__).parents[1] / 'scripts/validate_report.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SectionMapTests(unittest.TestCase):
    def check_map(self, bad=None):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / 'report.md'
            report.write_text('## A reader decision\n\nA concrete explanation [Official source](https://example.org/spec).\n', encoding='utf-8')
            sections = {key: 'A reader decision' for key in MODULE.ReportValidator.PROFILES['technical-decision']}
            sections['bibliography'] = '@inline'
            mapping = {'profile': 'technical-decision', 'report_sha256': hashlib.sha256(report.read_bytes()).hexdigest(), 'sections': sections}
            if bad == 'stale':
                mapping['report_sha256'] = '0' * 64
            elif bad == 'missing_heading':
                sections['implementation'] = 'Does not exist'
            elif bad == 'wrong_profile':
                mapping['profile'] = 'general'
            elif bad == 'unresolved_citation':
                report.write_text(report.read_text() + 'Numbered assertion [7].\n', encoding='utf-8')
                mapping['report_sha256'] = hashlib.sha256(report.read_bytes()).hexdigest()
            elif bad == 'empty':
                report.write_text('## A reader decision\n', encoding='utf-8')
                mapping['report_sha256'] = hashlib.sha256(report.read_bytes()).hexdigest()
            path = Path(tmp) / 'map.json'
            path.write_text(json.dumps(mapping), encoding='utf-8')
            validator = MODULE.ReportValidator(report, 'technical-decision', section_map_path=path)
            with contextlib.redirect_stdout(io.StringIO()):
                ok = validator.validate()
            return ok, validator.result

    def test_explicit_locations_do_not_prove_semantics(self):
        ok, result = self.check_map()
        self.assertTrue(ok)
        self.assertEqual(result['delivery_status'], 'partial')

    def test_invalid_maps_and_unresolved_citations_fail(self):
        for case in ('stale', 'missing_heading', 'wrong_profile', 'unresolved_citation', 'empty'):
            with self.subTest(case=case):
                self.assertFalse(self.check_map(case)[0])


if __name__ == '__main__':
    unittest.main()
