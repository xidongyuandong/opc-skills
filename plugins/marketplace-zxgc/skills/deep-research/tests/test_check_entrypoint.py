import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('entrypoint', Path(__file__).parents[1] / 'scripts/check_entrypoint.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class EntryTests(unittest.TestCase):
    def test_missing_is_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(MODULE.check(Path(tmp) / 'SKILL.md', tmp)['status'], 'fail')

    def test_canonical_and_wrapper(self):
        root = Path(__file__).parents[1]
        self.assertEqual(MODULE.check(root / 'SKILL.md', root.parent)['status'], 'pass')
        with tempfile.TemporaryDirectory() as tmp:
            entry = Path(tmp) / 'SKILL.md'
            marker = '<!-- deep-research-route: {"version":1,"root_env":"AGENTS_SKILLS_ROOT","default_root":".agents/skills","skill":"deep-research"} -->'
            entry.write_text(marker, encoding='utf-8')
            self.assertEqual(MODULE.check(entry, root.parent)['status'], 'pass')
            entry.write_text(marker.replace('.agents/skills', '.claude/skills'), encoding='utf-8')
            self.assertEqual(MODULE.check(entry, root.parent)['status'], 'fail')
            entry.write_text('Compatibility Entry AGENTS_SKILLS_ROOT', encoding='utf-8')
            self.assertEqual(MODULE.check(entry, root.parent)['status'], 'fail')
            entry.write_text('legacy standalone', encoding='utf-8')
            self.assertEqual(MODULE.check(entry, root.parent)['status'], 'fail')

    def test_routing_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'deep-research'
            root.mkdir()
            entry = root / 'SKILL.md'
            entry.write_text('Compatibility Entry AGENTS_SKILLS_ROOT', encoding='utf-8')
            result = MODULE.check(entry, tmp)
            self.assertTrue(any('routing loop' in e for e in result['errors']))

    def test_filesystem_symlink_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry = Path(tmp) / 'loop'
            entry.symlink_to(entry)
            result = MODULE.check(entry, tmp)
            self.assertEqual(result['status'], 'fail')
            self.assertIn('path resolution failed', result['errors'][0])


if __name__ == '__main__':
    unittest.main()
