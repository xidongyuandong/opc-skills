#!/usr/bin/env python3
"""V4 provenance, permission, locator and analysis-receipt gates."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from verify_claim_support import claim_hash, evidence_hash  # noqa: E402


PLAN = "plan_0123456789abcdef"


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = {
            "source_id": "1111111111111111", "plan_version": PLAN,
            "access_class": "private", "permission_status": "authorized",
            "fetch_status": "available",
        }
        self.evidence = {
            "evidence_id": "2222222222222222", "source_id": self.source["source_id"],
            "quote": "Revenue increased 20% in 2024.", "locator": "page 4",
            "evidence_type": "direct_quote", "plan_version": PLAN,
            "validity_status": "current", "conflict_ids": [],
            "analysis_receipt_id": "ar_3333333333333333",
        }
        self.receipt = {
            "receipt_id": "ar_3333333333333333", "plan_version": PLAN,
            "analysis_type": "calculation", "input_hashes": {"input": "a" * 64},
            "procedure": "Recompute the reported percentage.", "environment": {},
            "output_hashes": {"result": "b" * 64}, "status": "current",
            "created_at": "2026-09-11T00:00:00Z",
        }
        self.claim = {
            "claim_id": "4444444444444444", "section_id": "finding",
            "text": self.evidence["quote"], "claim_type": "factual",
            "cited_source_ids": [self.source["source_id"]],
            "evidence_ids": [self.evidence["evidence_id"]],
            "support_status": "unverified", "plan_version": PLAN,
            "validity_status": "current", "conflict_ids": [],
            "analysis_receipt_id": self.receipt["receipt_id"],
        }

    def write(self):
        self.claim["semantic_review"] = {
            "claim_sha256": claim_hash(self.claim["text"]),
            "evidence_sha256": evidence_hash([self.evidence]),
            "verdict": "supported", "reviewer": "fixture-reviewer",
            "rationale": "Exact fixture evidence and current receipt were reviewed.",
            "reviewed_at": "2026-09-11T00:00:00Z",
        }
        for name, rows in (("sources", [self.source]), ("evidence", [self.evidence]),
                           ("claims", [self.claim]), ("analysis_receipts", [self.receipt])):
            with (self.root / f"{name}.jsonl").open("w", encoding="utf-8") as stream:
                for row in rows:
                    stream.write(json.dumps(row) + "\n")

    def verify(self, expect_pass):
        self.write()
        result = subprocess.run([
            sys.executable, str(ROOT / "scripts" / "verify_claim_support.py"),
            "verify", "--dir", str(self.root), "--strict",
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, expect_pass, result.stdout + result.stderr)
        with (self.root / "claims.jsonl").open() as stream:
            return json.loads(stream.readline())

    def test_authorized_current_provenance_passes(self):
        self.assertEqual(self.verify(True)["support_status"], "supported")

    def test_unauthorized_private_source_fails(self):
        self.source["permission_status"] = "unauthorized"
        claim = self.verify(False)
        self.assertEqual(claim["support_status"], "unsupported")
        self.assertIn("permission", claim["_support_notes"])

    def test_unresolved_conflict_fails(self):
        self.claim["conflict_ids"] = ["conflict-1"]
        self.assertEqual(self.verify(False)["support_status"], "unsupported")

    def test_missing_locator_requires_review(self):
        self.evidence["locator"] = None
        claim = self.verify(False)
        self.assertEqual(claim["support_status"], "needs_review")
        self.assertIn("locator", claim["_support_notes"])

    def test_stale_receipt_requires_review(self):
        self.receipt["status"] = "invalid"
        claim = self.verify(False)
        self.assertEqual(claim["support_status"], "needs_review")
        self.assertIn("receipt", claim["_support_notes"])


if __name__ == "__main__":
    unittest.main()
