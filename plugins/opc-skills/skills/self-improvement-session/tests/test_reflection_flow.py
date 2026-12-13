"""Ten replayable routing cases plus negative checks. No model results are simulated."""
import json
from pathlib import Path
import re
import sys
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "scripts"))
from reflection_flow import packets, merge

CASES = [
    ("空表导出仍保留表头", "goal", 13),
    ("重算全部快照还是按版本更新", "decision", 16),
    ("误把可选缓存当作安装前提", "constraint", 19),
    ("复用已有仓库的重试状态说明", "knowledge", 22),
    ("已有查询技能没有被路由", "skill", 25),
    ("仅验证写入，未验证读取内容", "test", 28),
    ("相同提交索引重复生成三次", "cost", 31),
    ("同名记录被错误合并", "failure", 34),
    ("候选经验需要后续任务对照", "proposal", 37),
    ("不同项目再次漏掉空值分支", "recurrence", 40),
]


def source(*kinds):
    return {"evidence": [dict(id=k, kind=k, text="原始观察对应" + k) for k in ("goal", *kinds)]}


def receipt(role, claim):
    return dict(role=role, status="ok", findings=[dict(
        issue="空表处理", claim=claim, counter_question="读回表头了吗", action="校验读回",
        destination="测试", value="减少漏测", verification="空表对照",
        refs=["goal"], ratings=[4, 5, 2, 3, 4])])


class Flow(unittest.TestCase):
    def test_bank(self):
        text = (BASE / "reference.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"^- Q(\d+)\. ", text, re.M), list(map(str, range(13, 43))))
        self.assertEqual(text.split("#### Socratic Counter-Question Bank")[1].split("##### 增强题库")[0].count("  - "), 12)

    def test_cases(self):
        for text, kind, n in CASES:
            with self.subTest(kind=kind):
                data = source() if kind == "goal" else source(kind)
                data["evidence"][-1]["text"] = text
                out = packets(data, 3)
                self.assertTrue(any(f"Q{n}" in p["questions"] for p in out["packets"].values()))
                if kind == "goal":
                    self.assertEqual(out["route"], "inline")

    def test_isolation(self):
        data = source("test", "knowledge", "correction", "gap", "cost")
        self.assertEqual(len(packets(data, 0)["packets"]), 1)
        plan = packets(data, 3)
        self.assertEqual(len(plan["packets"]), 3)
        for role, p in plan["packets"].items():
            kinds = {r["kind"] for r in p["evidence"]}
            self.assertTrue({"goal", "gap", "correction"} <= kinds)
            self.assertEqual("knowledge" in kinds, role == "reuse")
        rows = [receipt(k, "缺少测试") for k in plan["packets"]]
        out = merge(plan, rows)
        self.assertEqual(len(out["candidates"]["空表处理"]), 1)
        rows[-1] = receipt("reuse", "测试输入过期")
        self.assertEqual(merge(plan, rows)["conflicts"], ["空表处理"])
        self.assertEqual(merge(plan, rows[:1])["status"], "incomplete")
        rows[-1]["status"] = "timeout"
        self.assertEqual(merge(plan, rows)["missing"], ["reuse"])
        rows[0]["findings"][0]["refs"] = ["knowledge"]
        with self.assertRaises(ValueError):
            merge(plan, rows)

    def test_cross_role_evidence(self):
        for kind in ("failure", "proposal", "recurrence"):
            plan = packets(source(kind), 3)
            reuse = next(p for k, p in plan["packets"].items() if "reuse" in k)
            self.assertIn("Q22", reuse["questions"])
            self.assertIn(kind, {e["kind"] for e in reuse["evidence"]})

    def test_block(self):
        for text in ("password=sample", "密钥：示例", "x"*601):
            data = source()
            data["evidence"][0]["text"] = text
            with self.assertRaises(ValueError):
                packets(data, 3)
        with self.assertRaises(ValueError):
            packets(source("goal"), 0)
