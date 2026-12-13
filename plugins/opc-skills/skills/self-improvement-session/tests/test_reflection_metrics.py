"""合成数据只检验统计逻辑。"""
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from reflection_metrics import GROUPS, evaluate


def fixture(study="engineering"):
    return dict(study=study, kind="fixture", rows=[
        dict(case=case, version="v1", input="digest", model="m", acceptance="criteria",
             group=group, metrics={"elapsed_seconds": 10 + index})
        for case in ("a", "b") for index, group in enumerate(GROUPS[study])
    ])


class MetricsTest(unittest.TestCase):
    def test_engineering(self):
        data = fixture()
        for row in data["rows"]:
            row["metrics"].update(first_pass=row["group"] == "both", corrections=2 if row["case"] == "a" else 0,
                                  invalid_calls=2, repeat_error=[1, 5], skill_reuse=[1, 3],
                                  kb_adoption=[1, 1] if row["case"] == "a" else [0, 9],
                                  acceptance_error=[0, 2])
        report = evaluate(data)
        self.assertEqual(report["benefit"], "unknown")
        metrics = report["metrics"]
        self.assertEqual(len(metrics), 9)
        self.assertEqual(metrics["correction_rate"]["groups"]["both"]["value"], 0.5)
        self.assertEqual(metrics["corrections"]["groups"]["both"]["value"], 1)
        self.assertTrue(all(m["paired_cases"] == 2 for m in metrics.values()))
        self.assertEqual(metrics["first_pass"]["groups"]["both"]["delta"], 1)
        self.assertEqual(metrics["kb_adoption"]["groups"]["kb"]["value"], 0.1)
        self.assertEqual(metrics["elapsed_seconds"]["groups"]["both"]["delta"], 3)

    def test_architecture(self):
        data = fixture("architecture")
        for row in data["rows"]:
            row["metrics"].update(main_context_tokens=4, total_tokens=7,
                                  duplicate_suggestions=[1, 2], unsupported=[0, 2],
                                  root_cause_recall=[2, 3], correction_recall=[1, 1])
        metrics = evaluate(data)["metrics"]
        self.assertEqual(len(metrics), 7)
        self.assertTrue(all(m["paired_cases"] == 2 for m in metrics.values()))
        self.assertEqual(metrics["root_cause_recall"]["groups"]["parallel"]["denominator"], 6)
        data["rows"][0]["metrics"]["root_cause_recall"] = [2, 4]
        with self.assertRaises(ValueError):
            evaluate(data)

    def test_strict_matching(self):
        for key in ("case", "input", "model", "version", "acceptance"):
            data = fixture()
            data["rows"][1][key] = "different"
            report = evaluate(data)
            self.assertEqual(report["paired_cases"], 1)
            self.assertEqual(report["excluded_rows"], [1, 2, 3, 4])
        data = fixture()
        data["rows"] = data["rows"][:3]
        self.assertEqual(evaluate(data)["metrics"]["elapsed_seconds"]["status"], "unknown")

    def test_shared_subset(self):
        data = fixture()
        data["rows"][0]["metrics"] = {"kb_adoption": [0, 0]}
        metrics = evaluate(data)["metrics"]
        self.assertEqual(metrics["elapsed_seconds"]["paired_cases"], 1)
        self.assertEqual(metrics["elapsed_seconds"]["missing_rows"], [1])
        self.assertEqual(metrics["kb_adoption"]["zero_denominator_rows"], [1])
        self.assertIsNone(metrics["kb_adoption"]["groups"]["kb"]["delta"])

    def test_reject_invalid(self):
        for name, value in (("elapsed_seconds", float("inf")), ("elapsed_seconds", float("nan")),
                            ("first_pass", 1), ("invalid_calls", False), ("corrections", -1),
                            ("repeat_error", [3, 2]), ("repeat_error", [False, 1])):
            data = fixture()
            data["rows"][0]["metrics"][name] = value
            with self.assertRaises(ValueError):
                evaluate(data)
        data = fixture()
        data["rows"].append(data["rows"][0])
        with self.assertRaises(ValueError):
            evaluate(data)

    def test_cli(self):
        for payload, code in ((json.dumps(fixture()), 0), ('{"rows":[],"rows":[]}', 2)):
            result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "reflection_metrics.py"), "-"],
                                    input=payload, text=True, capture_output=True)
            self.assertEqual(result.returncode, code, result.stderr)
            if code == 0:
                self.assertEqual(json.loads(result.stdout)["paired_cases"], 2)
            else:
                self.assertIn("重复键", result.stderr)


if __name__ == "__main__":
    unittest.main()
