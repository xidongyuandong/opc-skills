"""Every refusal kept from the original workflow has a case that must fail."""
import json
import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import apply_receipt as ar
import decision_ledger as dl

ID = "20260102-export-skill_agent_optimize"
OTHER = "20260102-export-kb_sediment"
YES = "确认，按草稿修改"
PASS = f'"{sys.executable}" -c "raise SystemExit(0)"'
FAIL = f'"{sys.executable}" -c "raise SystemExit(3)"'


class Decisions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.target = self.root / "skill.md"
        self.target.write_text("old\n", encoding="utf-8")

    def snap(self, quote=YES, files=None, ids=(ID,), source="message 4"):
        return ar.snapshot(files or [str(self.target)], list(ids), quote, source, self.root)

    def applied(self, ids=(ID,)):
        receipt = self.snap(ids=ids)
        self.target.write_text("new\n", encoding="utf-8")
        self.assertEqual(ar.finalize(receipt, [PASS])["status"], "applied")
        return receipt

    def row(self, **changes):
        return {"decision_id": ID, "change": "导出前先检查空表 empty export", "terminal_state": "applied",
                "source": "case.md", "targets": [str(self.target)], "keywords": [], "receipt": "",
                "next_action": "", "supersedes": "", "expires": "", "project": "demo", "version": "1", **changes}

    def refuse(self, **changes):
        before = dl.read(dl.ledger_path(self.root))
        with self.assertRaises(ValueError):
            dl.append(self.row(**changes), self.root)
        self.assertEqual(dl.read(dl.ledger_path(self.root)), before)

    def test_only_clear_confirmation_counts(self):
        for quote in ("确认", YES, "我同意", "可以，执行", "好的。", "Yes, apply it", "approved", "OK, go ahead!",
                      "确认执行 " + ID, "确认：" + ID, "yes: " + ID):
            with self.subTest(quote=quote):
                ar.check_approval(quote, [ID])
        with self.assertRaises(ValueError):
            ar.check_approval("确认执行 " + ID, [ID, OTHER])
        for quote in ("", " ", "不同意", "未确认", "可以吗", "确认？", "denied", "not approved", "I disapprove",
                      "Should we apply it?", "ok, but wait", "yes if tests pass", "看到了", "approval: denied",
                      "yes password=example", "don’t apply", "停止执行", "禁止执行", "无需执行", "反对执行", "撤销批准",
                      "我反对，停止执行", "I haven't approved", "this isn't ok", "能否执行", "可否执行",
                      "should we apply", "Please confirm", "请确认", "如果测试通过就执行", "只要测试过了就可以",
                      "等我看完再执行", "apply only after I review", "when CI is green, apply", "好难判断",
                      "确认 " + OTHER, "确认：" + OTHER, "确认："):
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                self.snap(quote=quote)
        self.assertFalse((self.root / "sis-apply-receipts").exists())

    def test_receipt_lifecycle(self):
        receipt = self.applied()
        data = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertIn("+new", data["targets"][0]["diff"])
        self.assertEqual(Path(data["targets"][0]["backup"]).read_text(encoding="utf-8"), "old\n")
        self.assertIsNone(ar.verify(receipt, ID, [str(self.target)]))
        self.assertIsNotNone(ar.verify(receipt, OTHER))
        self.assertIsNotNone(ar.verify(receipt, ID, [str(self.root / "other")]))
        self.assertIsNotNone(ar.verify(receipt, ID, []))
        with self.assertRaises(ValueError):
            ar.finalize(receipt, [PASS])
        self.target.write_text("changed again\n", encoding="utf-8")
        self.assertIn("changed", ar.verify(receipt, ID))

    def test_new_file_and_missing_backup(self):
        created = self.root / "new.md"
        receipt = self.snap(files=[str(created), str(self.target)])
        created.write_text("x", encoding="utf-8")
        self.target.write_text("new\n", encoding="utf-8")
        self.assertEqual(ar.finalize(receipt, [PASS])["status"], "applied")
        Path(json.loads(receipt.read_text(encoding="utf-8"))["targets"][1]["backup"]).unlink()
        self.assertIn("backup", ar.verify(receipt, ID))

    def test_not_applied(self):
        receipt = self.snap()
        with self.assertRaises(ValueError):
            ar.finalize(receipt, [])
        self.assertEqual(ar.finalize(receipt, [PASS])["status"], "not-applied")  # unchanged
        receipt = self.snap()
        self.target.write_text("new\n", encoding="utf-8")
        self.assertEqual(ar.finalize(receipt, [PASS, FAIL])["status"], "not-applied")
        self.assertIsNotNone(ar.verify(receipt, ID))
        receipt = self.snap()
        self.target.unlink()
        self.assertEqual(ar.finalize(receipt, [PASS])["status"], "not-applied")
        receipt = self.snap()
        self.target.write_text("x", encoding="utf-8")
        self.assertEqual(ar.finalize(receipt, ["no-such-command-here"])["status"], "not-applied")

    def test_edited_receipts_are_refused(self):
        receipt = self.applied()
        good = json.loads(receipt.read_text(encoding="utf-8"))
        target = good["targets"][0]
        for label, edit in {
            "status": {"status": "not-applied"}, "problems": {"problems": ["x"]}, "schema": {"schema": "other"},
            "unfinished": {"finalized_at": ""}, "approval": {"approval": {"quote": "停止执行", "source": "m"}},
            "no checks": {"checks": []}, "failed": {"checks": [{"command": "x", "exit_code": 1}]},
            "crashed": {"checks": [{"command": "x", "exit_code": None}]},
            "boolean": {"checks": [{"command": "x", "exit_code": False}]},
            "no change": {"targets": [{**target, "before": target["after"], "backup": str(self.target)}]},
        }.items():
            with self.subTest(label=label):
                receipt.write_text(json.dumps({**good, **edit}), encoding="utf-8")
                self.assertIsNotNone(ar.verify(receipt, ID))
        receipt.write_text(json.dumps(good), encoding="utf-8")
        self.assertIsNone(ar.verify(receipt, ID))
        with patch.object(ar.Path, "is_absolute", return_value=False):
            self.assertIn("absolute", ar.verify(receipt, ID))

    def test_nothing_is_overwritten(self):
        with self.assertRaises(FileExistsError):
            ar.write_private(self.target, b"lost")
        self.assertEqual(self.target.read_text(encoding="utf-8"), "old\n")
        receipt = self.snap()
        self.target.write_text("new\n", encoding="utf-8")
        with ar.Lock(receipt), self.assertRaises(ValueError):
            ar.finalize(receipt, [PASS])
        self.assertEqual(json.loads(receipt.read_text(encoding="utf-8"))["status"], "pending")
        Path(json.loads(receipt.read_text(encoding="utf-8"))["targets"][0]["backup"]).write_text("x", encoding="utf-8")
        self.assertEqual(ar.finalize(receipt, [PASS])["status"], "not-applied")
        self.assertEqual(list(receipt.parent.glob("*.lock")) + list(receipt.parent.glob("*.tmp")), [])

    def test_quoted_commands_on_both_platforms(self):
        self.assertEqual(ar.command_args(FAIL, True), FAIL)
        self.assertEqual(ar.command_args('tool "a b"', False), ["tool", "a b"])
        self.assertEqual(ar.run_check(FAIL, 30)["exit_code"], 3)
        with self.assertRaises(ValueError):
            ar.command_args(" ", False)

    def test_bad_snapshot_inputs(self):
        for kwargs in ({"files": ["relative.md"]},
                       {"files": [str(self.root / "a" / ".." / "skill.md")]}, {"files": [str(self.root)]}, {"ids": ("bad",)}, {"ids": ()},
                       {"ids": (ID, ID)}, {"files": [str(self.target)] * 2}, {"source": " "}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.snap(**kwargs)
        hard = self.root / "hard.md"
        try:
            os.link(self.target, hard)
        except (OSError, NotImplementedError):
            pass
        else:
            with self.assertRaises(ValueError):
                self.snap(files=[str(hard)])
            hard.unlink()
        link = self.root / "link.md"
        try:
            link.symlink_to(self.target)
        except (OSError, NotImplementedError):
            return
        with self.assertRaises(ValueError):
            self.snap(files=[str(link)])

    def test_ledger_refusals(self):
        receipt = str(self.applied(ids=(ID, OTHER)))
        for changes in ({}, {"receipt": receipt, "targets": []},
                        {"receipt": receipt, "targets": [str(self.target)] * 2}, {"receipt": receipt, "decision_id": "x"},
                        {"receipt": receipt, "terminal_state": "done"}, {"receipt": receipt, "project": " "},
                        {"receipt": receipt, "expires": "soon"}, {"receipt": receipt, "change": "token=example"},
                        {"receipt": receipt, "supersedes": OTHER}, {"terminal_state": "needs-user-confirmation"}):
            with self.subTest(changes=changes):
                self.refuse(**changes)
        saved = dl.append(self.row(receipt=receipt), self.root)
        self.assertEqual(saved["effect"], "unknown")
        self.refuse(receipt=receipt)
        self.refuse(receipt=receipt, decision_id=OTHER)
        copy = self.root / "copy.json"
        copy.write_bytes(Path(receipt).read_bytes())
        self.refuse(receipt=str(copy), decision_id=OTHER)
        self.refuse(receipt=receipt, supersedes=ID, project="another")
        dl.append(self.row(terminal_state="rejected", supersedes=ID), self.root)
        self.assertEqual(len(dl.read(dl.ledger_path(self.root))), 2)
        self.assertEqual(dl.audit(self.root)["decisions"][0]["terminal_state"], "rejected")

    def test_one_change_under_two_spellings(self):
        (self.root / "real").mkdir()
        try:
            (self.root / "link").symlink_to(self.root / "real", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available")
        names = [str(self.root / folder / "s.md") for folder in ("real", "link")]
        Path(names[0]).write_text("old\n", encoding="utf-8")
        receipts = [self.snap(files=[name], ids=(key,)) for name, key in zip(names, (ID, OTHER))]
        Path(names[0]).write_text("new\n", encoding="utf-8")
        for receipt in receipts:
            ar.finalize(receipt, [PASS])
        dl.append(self.row(receipt=str(receipts[0]), targets=names[:1]), self.root)
        self.refuse(receipt=str(receipts[1]), targets=names[1:], decision_id=OTHER)

    def test_search_scope_and_staleness(self):
        empty = dl.search("空表", "demo", "1", self.root)
        self.assertEqual((empty["ledger_exists"], empty["matches"]), (False, []))
        dl.append(self.row(receipt=str(self.applied())), self.root)
        hit = dl.search("空表导出又出错", "demo", "1", self.root)
        self.assertEqual(hit["recurrence"], "unknown")
        self.assertTrue(hit["matches"][0]["note"].startswith("applied"))
        self.assertIn("another version", dl.search("empty", "demo", "2", self.root)["matches"][0]["note"])
        self.assertEqual(dl.search("空表", "another", "1", self.root)["matches"], [])
        self.assertEqual(dl.search("unrelated", "demo", "1", self.root)["matches"], [])
        self.target.write_text("drift", encoding="utf-8")
        self.assertIn("cannot rely", dl.search("空表", "demo", "1", self.root)["matches"][0]["note"])
        self.assertFalse(dl.audit(self.root)["decisions"][0]["verified"])

    def test_text_that_used_to_break_the_ledger(self):
        path = dl.ledger_path(self.root)
        dl.append(self.row(terminal_state="no-action", change="line\u2028break, test before export."), self.root)
        path.write_bytes(path.read_bytes().rstrip(b"\n"))
        dl.append(self.row(decision_id=OTHER, terminal_state="no-action"), self.root)
        self.assertEqual(len(dl.audit(self.root)["decisions"]), 2)
        self.assertEqual(len(dl.search("export", "demo", "1", self.root)["matches"]), 2)
        self.assertEqual(dl.search("before export", "demo", "1", self.root)["matches"][0]["matched"],
                         ["before", "export"])

    def test_damaged_ledger_is_reported(self):
        dl.ledger_path(self.root).write_text("{broken\n", encoding="utf-8")
        for call in (lambda: dl.search("x y", "demo", "1", self.root), lambda: dl.audit(self.root)):
            with self.assertRaises(ValueError):
                call()

    def test_parallel_appends_and_busy_lock(self):
        rows = [self.row(decision_id=f"20260102-t{i}-kb_sediment", terminal_state="no-action") for i in range(12)]
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(lambda r: dl.append(r, self.root), rows))
        self.assertEqual(len(dl.read(dl.ledger_path(self.root))), 12)
        lock = dl.ledger_path(self.root).with_name("sis-decisions.jsonl.lock")
        self.assertEqual({r["decision_id"] for r in dl.read(dl.ledger_path(self.root))},
                         {r["decision_id"] for r in rows})
        self.assertFalse(lock.exists())
        lock.touch()
        with patch.object(ar, "LOCK_SECONDS", 0):
            self.refuse(decision_id=OTHER, terminal_state="no-action")


if __name__ == "__main__":
    unittest.main()
