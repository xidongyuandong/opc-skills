import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Portable(unittest.TestCase):
    def test_examples(self):
        def run(script, *args, ok=True):
            result = subprocess.run([sys.executable, "-B", "-S", str(ROOT / "scripts" / script), *args],
                                    capture_output=True, timeout=15)
            self.assertEqual(result.returncode == 0, ok, result.stderr)
            return json.loads(result.stdout)

        samples = ROOT / "templates"
        data = run("reflection_flow.py", samples / "evidence.json", "--slots", "3")
        self.assertTrue(data["review_required"])
        self.assertEqual(len(data["packets"]), 3)
        args = ["evaluate_summary_quality.py", samples / "example.md", "--reflection-json"]
        result = run(*args, samples / "answers.json")
        self.assertEqual(result["results"][0]["grade"], "pass")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "answers.json"
            raw = json.loads((samples / "answers.json").read_text(encoding="utf-8"))
            raw["answers"][0]["revised_answer"] = "An unrelated corrected answer"
            p.write_text(json.dumps(raw), encoding="utf-8")
            self.assertTrue(run(*args, p, ok=False)["results"][0]["reflection_errors"])

    def test_legacy(self):
        import test_scripts
        for name in dir(test_scripts):
            if name.startswith("test_"):
                with self.subTest(name=name):
                    getattr(test_scripts, name)()
