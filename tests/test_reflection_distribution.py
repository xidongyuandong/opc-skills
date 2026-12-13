"""Release guard: the downloadable archive must match its reviewed source files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = "self-improvement-session"
SKILL = ROOT / "plugins" / "opc-skills" / "skills" / NAME


class Distribution(unittest.TestCase):
    def test_release(self):
        version = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))["version"]
        archive = ROOT / "downloads" / f"{NAME}-{version}.zip"
        with ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
            names = z.namelist()
            self.assertEqual(len(names), len(set(names)))
            for entry in names:
                self.assertTrue(entry.startswith(NAME + "/"))
                relative = entry[len(NAME) + 1:]
                self.assertNotIn("..", Path(relative).parts)
                source = ROOT / relative if relative == "LICENSE" else SKILL / relative
                self.assertTrue(source.resolve().is_relative_to(ROOT))
                self.assertEqual(z.read(entry), source.read_bytes(), relative)
            z.extractall(tmp)
            cwd = Path(tmp) / NAME
            result = subprocess.run([sys.executable, "-B", "-S", "scripts/doctor.py"],
                                    cwd=cwd, capture_output=True, check=True, timeout=30)
            self.assertEqual(json.loads(result.stdout)["mode"], "standalone")
            subprocess.run([sys.executable, "-B", "-S", "-m", "unittest", "discover", "-s", "tests"],
                           cwd=cwd, check=True, timeout=90)
