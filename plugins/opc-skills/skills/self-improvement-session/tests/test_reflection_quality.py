import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import reflection_quality as quality


def valid():
    return {
        "evidence": [
            {"id": "lookup", "text": "search-vault 导出空表 未命中，空数组实测只返回表头"},
            {"id": "test", "text": "test_empty_export 失败，空列表取首行抛出 IndexError"},
            {"id": "request", "text": "用户第 3 条要求没有数据时仍保留列名"},
            {"id": "skills", "text": "skill 列表检索 export、schema，仅覆盖格式转换"},
            {"id": "one", "text": "任务 A 用 schema 和 export 转换订单"},
            {"id": "two", "text": "任务 B 用 schema 和 export 转换库存"},
        ],
        "answers": [
            dict(question_key="valuable_new_knowledge", first_answer="空表不生成文件",
                 counter_question="空结果仍需要哪些列？", evidence=["lookup", "request"],
                 novelty_or_root_cause_check="novelty=verified",
                 revised_answer="空数组导出时按预设列名写表头", value_point="下游能直接读取空表结构",
                 destination="knowledge-base", terminal_state="needs-user-confirmation"),
            dict(question_key="error_then_fixed", first_answer="空列表取首行报错",
                 counter_question="为何原来的测试没触发越界？", evidence=["test"],
                 novelty_or_root_cause_check="root-cause:验证不足",
                 revised_answer="原用例只有非空输入，导出前先跑空数组用例",
                 value_point="提交前能发现空表越界", destination="6.3", terminal_state="no-action"),
            dict(question_key="human_correction_and_fix", first_answer="用户要求保留列名",
                 counter_question="哪些情况下不能从数据推断列名？", evidence=["request"],
                 novelty_or_root_cause_check="现有导出规范未覆盖空表",
                 revised_answer="在需求确认时明确无数据的表头规则",
                 value_point="下次用户无需补充空表约定", destination="6.2",
                 terminal_state="needs-user-confirmation"),
            dict(question_key="missing_skill_workflow", first_answer="先取 schema 再用 export",
                 counter_question="现有转换技能能否保证空表列名？", evidence=["skills", "one", "two"],
                 novelty_or_root_cause_check="已有技能仅处理非空数据",
                 revised_answer="批量导出时先用 schema 定列，再调用 export 并回读首行",
                 value_point="订单和库存导出可共用列名验证", destination="new_workflow_skill",
                 terminal_state="needs-user-confirmation"),
        ],
    }


class ReflectionTests(unittest.TestCase):
    def test_valid_and_cli(self):
        self.assertEqual(quality.validate(valid()), [])
        for raw, code in ((json.dumps(valid()), 0), ("{", 1)):
            with patch("sys.stdin", io.StringIO(raw)), patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(quality.main(["-"]), code)
                self.assertEqual(json.loads(out.getvalue())["ok"], not code)

    def test_absent_or_explained(self):
        data = valid()
        row = data["answers"].pop()
        self.assertTrue(quality.validate(data))
        data["answers"].append(dict(question_key=row["question_key"], na_reason="本次未组合多个技能"))
        self.assertEqual(quality.validate(data), [])
        data["answers"].append(row)
        self.assertTrue(quality.validate(data))

    def test_invalid_rows(self):
        for i, field, value in [
            (0, "evidence", ["test"]), (0, "evidence", ["absent"]), (0, "evidence", [[]]),
            (0, quality.CHECK, "novelty=unverified"), (1, quality.CHECK, "root-cause:操作错误"),
            (1, quality.CHECK, "symptom-only"), (1, "counter_question", "  "),
            (2, "value_point", "下次注意。"), (2, "revised_answer", "用户要求保留列名"),
            (2, "na_reason", "不适用"), (3, "terminal_state", "applied"),
            (3, "evidence", ["one", "two"]), (3, "evidence", ["skills", "one"]),
        ]:
            with self.subTest(i=i, field=field, value=value):
                data = valid()
                data["answers"][i][field] = value
                self.assertTrue(quality.validate(data))

    def test_evidence_integrity(self):
        for extra in [None, {"id": "test", "text": "冲突记录"}, {"id": "new", "text": "待补充"}]:
            data = valid()
            data["evidence"].append(extra)
            self.assertTrue(quality.validate(data))

    def test_unverified_case_and_blocked_symptom(self):
        data = valid()
        data["answers"][0].update(novelty_or_root_cause_check="novelty=unverified",
                                  evidence=["request"], destination="case", terminal_state="no-action")
        data["answers"][1].update(novelty_or_root_cause_check="symptom-only",
                                  revised_answer="缺少异常堆栈，需取回日志再定位",
                                  terminal_state="blocked-with-reason")
        self.assertEqual(quality.validate(data), [])


if __name__ == "__main__":
    unittest.main()
