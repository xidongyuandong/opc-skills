"""Isolated CLI checks for the local factual archive."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "archive.py"


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / "local"
        self.source = self.home / "input.md"
        self.source.write_text("# Example\n测试", encoding="utf-8")

    def cli(self, *args, default=False, fail=False):
        command = [sys.executable, "-B", str(SCRIPT), *map(str, args)]
        if not default:
            command.extend(["--root", str(self.root)])
        result = subprocess.run(
            command, capture_output=True, timeout=15,
            env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home)),
        )
        if fail:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"private-example", result.stdout + result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_preview_and_empty_search_create_nothing(self):
        plan = self.cli("preview", "session", self.source)
        self.assertFalse(plan["written"])
        self.assertEqual(Path(plan["path"]).parent, self.root / "session-summaries")
        self.assertEqual(self.cli("search", "example")["matches"], [])
        self.assertFalse(self.root.exists())

    def test_default_root(self):
        saved = self.cli("write", "case", self.source, default=True)
        path = Path(saved["path"])
        self.assertEqual(path.parent, self.home / ".codex" / "case-summaries")
        self.assertTrue(path.name.startswith("sis-"))
        self.assertEqual(path.read_bytes(), self.source.read_bytes())

    def test_parallel_writes(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            records = list(pool.map(lambda _: self.cli("write", "session", self.source), range(4)))
        paths = {record["path"] for record in records}
        self.assertEqual(len(paths), 4)
        self.assertEqual(set(self.cli("search", "测试")["matches"]), paths)

    def test_search_scope(self):
        paths = [self.cli("write", kind, self.source)["path"] for kind in ("session", "case")]
        folder = Path(paths[0]).parent
        for name in ("other.md", "sis-unrelated.md"):
            (folder / name).write_text("Example", encoding="utf-8")
        outside = self.root / "unrelated"
        outside.mkdir()
        (outside / Path(paths[0]).name).write_text("Example", encoding="utf-8")
        self.assertEqual(set(self.cli("search", "EXAMPLE")["matches"]), set(paths))
        self.assertEqual(self.cli("search", "example", "--kind", "case")["matches"], paths[1:])
        Path(paths[1]).write_text("password=private-example", encoding="utf-8")
        self.assertEqual(self.cli("search", "example")["matches"], paths[:1])

    def test_invalid_inputs(self):
        self.cli("write", "../case", self.source, fail=True)
        self.cli("search", " ", fail=True)
        self.cli("write", "case", self.home, fail=True)
        for data in (b" ", b"\xff", b"text\x00", b"password=private-example", b"a" * 1048577):
            self.source.write_bytes(data)
            self.cli("write", "case", self.source, fail=True)
            self.cli("preview", "case", self.source, fail=True)
        self.assertFalse(self.root.exists())

    def test_symlinks_rejected(self):
        self.root.mkdir()
        linked = self.home / "linked.md"
        try:
            linked.symlink_to(self.source)
            (self.root / "case-summaries").symlink_to(self.home, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation unavailable")
        self.cli("write", "session", linked, fail=True)
        self.cli("write", "case", self.source, fail=True)
        self.cli("search", "example", fail=True)
        self.assertFalse(list(self.home.glob("sis-*.md")))


if __name__ == "__main__":
    unittest.main()
