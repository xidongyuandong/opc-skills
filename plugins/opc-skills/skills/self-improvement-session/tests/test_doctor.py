import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]), \
        patch.object(sys, "dont_write_bytecode", True):
    import doctor

adapters = doctor.adapters


class DoctorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "skill"
        for name in doctor.CORE:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch()
        self.config = self.root / "config.json"

    def test_optional_dependencies_absent(self):
        config = adapters.load_config(ROOT / "config.example.json")
        result = doctor.diagnose(self.root, config)
        self.assertTrue(result["ok"])
        self.assertEqual(result["mode"], "standalone")
        self.assertEqual(set(result["adapters"].values()), {"unconfigured"})
        (self.root / "reference.md").unlink()
        self.assertFalse(doctor.diagnose(self.root, config)["ok"])

    def test_argv_keeps_one_argument_without_execution(self):
        self.config.write_text(json.dumps({
            "knowledge_query": "query.py", "history_command": "history tool"
        }), encoding="utf-8")
        config = adapters.load_config(self.config)
        self.assertEqual(adapters.probe(config)["history"], "missing")
        with self.assertRaises(ValueError):
            adapters.build_query_argv(config, "history", "term")
        script = self.root / "query.py"
        script.write_text("raise AssertionError()", encoding="utf-8")
        command = self.root / "history tool"
        command.touch()
        term = "two words & more"
        self.assertEqual(adapters.build_query_argv(config, "knowledge", term),
                         [sys.executable, str(script), "--query", term, "--json"])
        self.assertEqual(adapters.build_query_argv(config, "history", term),
                         [str(command), term, "--format", "json", "--limit", "5"])
        with self.assertRaises(ValueError):
            adapters.build_query_argv(config, "knowledge", "--help")
        result = doctor.diagnose(self.root, config)
        self.assertEqual(result["mode"], "enhanced")
        self.assertEqual(result["connection"], "unverified")
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_engineering_requires_all_peers(self):
        for name in doctor.PEERS:
            self.assertEqual(doctor.diagnose(self.root, {})["mode"], "standalone")
            peer = self.root.parent / name
            peer.mkdir()
            (peer / "SKILL.md").touch()
        result = doctor.diagnose(self.root, {})
        self.assertEqual(result["mode"], "engineering")
        self.assertFalse(result["parallel_candidate"])
        self.assertTrue(doctor.diagnose(self.root, {}, 2)["parallel_candidate"])

    def test_json_cli(self):
        for raw, slots, expected in [('{}', '1', 0), ('{}', '0', 2),
                                     ('[1]', '1', 2), ('{', '1', 2),
                                     ('{"knowledge_query":123}', '1', 2)]:
            with self.subTest(raw=raw, slots=slots):
                self.config.write_text(raw, encoding="utf-8")
                out = io.StringIO()
                with patch.object(doctor, "ROOT", self.root), contextlib.redirect_stdout(out):
                    code = doctor.main(["--json", "--slots", slots, "--config", str(self.config)])
                self.assertEqual(code, expected)
                self.assertEqual(json.loads(out.getvalue())["ok"], expected == 0)


if __name__ == "__main__":
    unittest.main()
