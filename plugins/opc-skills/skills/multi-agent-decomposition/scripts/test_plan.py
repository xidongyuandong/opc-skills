"""Exercise the shipped plan and failure cases without starting agents."""
import json
import unittest
from pathlib import Path

from plan import packet, unique, validate


class PlanTest(unittest.TestCase):
    def setUp(self):
        doc = (Path(__file__).resolve().parents[1] / "references/plan.md").read_text(encoding="utf-8")
        self.plan = json.loads(doc.split("```json\n", 1)[1].split("```", 1)[0], object_pairs_hook=unique)
        self.a, self.b, self.merge, self.qc = self.plan["nodes"]

    def test_parallel_and_serial(self):
        self.assertEqual(validate(self.plan)[1], [["orders","refunds"],["merge"],["qc"]])
        self.b["needs"] = ["orders"]
        self.assertEqual(len(validate(self.plan)[1]), 4)

    def test_minimal_context(self):
        first = packet(self.plan, "orders", "host")
        self.b["inputs"].append("HIDDEN")
        self.plan["criteria"]["B"] = "HIDDEN"
        self.assertEqual(first, packet(self.plan, "orders", "host"))
        self.assertEqual(first["fork_turns"], "none")
        self.assertEqual(first["upstream"], {})
        self.assertNotIn("HIDDEN", str(packet(self.plan,"orders","host")))
        self.plan["run"] = "new"
        self.assertNotEqual(first["packet_hash"], packet(self.plan,"orders","host")["packet_hash"])

    def test_missing_and_cyclic(self):
        for ref in ("missing", "qc", "orders"):
            self.a["needs"] = [ref]
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                validate(self.plan)

    def test_writes(self):
        for path in ("out", "OUT/REPORT.md", "out/report.md/item", "../a", "/tmp/a", "a/*"):
            self.b["writes"] = [path]
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate(self.plan)

    def test_read_write_conflict(self):
        self.a["writes"] = ["cache"]
        self.b["inputs"].append("cache/partial.csv")
        with self.assertRaisesRegex(ValueError, "input overlaps"):
            validate(self.plan)
        self.b["needs"] = ["orders"]
        validate(self.plan)

    def test_reviewer_read_only(self):
        self.qc["writes"] = ["review.txt"]
        with self.assertRaises(ValueError):
            validate(self.plan)

    def test_coverage(self):
        self.b["covers"] = self.merge["covers"] = ["A"]
        with self.assertRaisesRegex(ValueError, "unassigned"):
            validate(self.plan)

    def test_omitted_branch(self):
        self.qc["needs"] = ["orders","refunds"]
        with self.assertRaisesRegex(ValueError, "converge"):
            validate(self.plan)

    def test_incomplete_final(self):
        self.qc["covers"] = ["A"]
        with self.assertRaisesRegex(ValueError, "final"):
            validate(self.plan)

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            json.loads('{"A":1,"A":2}', object_pairs_hook=unique)

    def test_duplicate_owner(self):
        self.b["id"] = self.a["id"]
        with self.assertRaises(ValueError):
            validate(self.plan)


if __name__ == "__main__":
    unittest.main()
