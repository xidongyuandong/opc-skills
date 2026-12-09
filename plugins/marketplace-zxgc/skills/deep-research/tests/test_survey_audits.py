import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_research_inputs import audit_entities, audit_sources, digest, record_hash


class EntitiesTest(unittest.TestCase):
    def setUp(self):
        self.policy = {"directions": {"unit": {"boundary": "unit tests", "required_evidence": ["unit_scope"]},
                                      "merge": {"boundary": "actual merged change", "required_evidence": ["merge"]}},
                       "aliases": {"company": {"Acme Inc": "Acme"},
                                   "product_family": {"Preview": "Tool"}}, "panel": ["Acme"]}
        self.row = {"exploration_id": "E1", "url": "https://example.org/study",
                    "paper_key": "doi:example", "company": "Acme Inc", "product_family": "Preview",
                    "directions": ["unit"], "classification_evidence": {
                        "unit_scope": "section 2: reviewed unit test mechanism",
                        "product_identity": "official product page"}}

    def review(self, row):
        row["semantic_review"] = {"record_sha256": record_hash(row), "policy_sha256": digest(self.policy),
                                  "reviewer": "synthetic-test", "reviewed_at": "2026-09-14T00:00:00Z",
                                  "rationale": "fixture only", "verdict": "approved"}
        return row

    def test_aliases_unique_and_multilabel(self):
        other = copy.deepcopy(self.row)
        other.update(exploration_id="E2", company="Acme", product_family="Tool", directions=["unit", "merge"])
        other["classification_evidence"]["merge"] = "merge receipt"
        result = audit_entities([self.review(self.row), self.review(other)], self.policy)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["matrix"]["total"], dict(explorations=2, papers=1, companies=1,
                                                       product_families=1, panel_companies=1))
        self.assertEqual(result["matrix"]["directions"]["merge"]["explorations"], 1)

    def test_tests_not_unit_tests(self):
        self.row["classification_evidence"].pop("unit_scope")
        self.row["classification_evidence"]["tests"] = "writing tests"
        self.assertEqual(audit_entities([self.review(self.row)], self.policy)["status"], "partial")

    def test_harness_not_product(self):
        self.row["classification_evidence"].pop("product_identity")
        self.assertEqual(audit_entities([self.review(self.row)], self.policy)["status"], "partial")
        self.row["product_family"] = None
        result = audit_entities([self.review(self.row)], self.policy)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["matrix"]["total"]["companies"], 1)
        self.assertEqual(result["matrix"]["total"]["product_families"], 0)

    def test_implementation_not_merge(self):
        self.row["directions"] = ["merge"]
        self.row["classification_evidence"]["implementation"] = "code produced"
        self.assertEqual(audit_entities([self.review(self.row)], self.policy)["status"], "partial")

    def test_duplicate_id_rejected(self):
        with self.assertRaises(ValueError):
            audit_entities([self.row, self.row], self.policy)

    def test_unknown_direction_rejected(self):
        self.row["directions"] = ["unknown"]
        with self.assertRaises(ValueError):
            audit_entities([self.row], self.policy)

    def test_alias_cycle(self):
        self.policy["aliases"]["company"]["Acme"] = "Acme Inc"
        with self.assertRaises(ValueError):
            audit_entities([self.row], self.policy)

    def test_stale_row_and_policy(self):
        self.review(self.row)
        self.row["url"] += "/changed"
        self.assertEqual(audit_entities([self.row], self.policy)["status"], "fail")
        self.review(self.row)
        self.policy["panel"] = []
        self.assertEqual(audit_entities([self.row], self.policy)["status"], "fail")

    def test_expected_drift(self):
        self.assertEqual(audit_entities([self.review(self.row)], self.policy, {})["arithmetic_status"], "fail")

    def test_legacy_count_not_semantic_pass(self):
        self.assertEqual(audit_entities([self.row], self.policy)["status"], "partial")

    def test_same_name_different_companies(self):
        other = copy.deepcopy(self.row)
        other.update(exploration_id="E2", company="Other")
        result = audit_entities([self.row, other], self.policy)
        self.assertEqual(result["matrix"]["total"]["product_families"], 2)

    def test_empty_and_malformed_fail_closed(self):
        for rows in ([], [None], [dict(self.row, directions="unit")]):
            with self.assertRaises(ValueError):
                audit_entities(rows, self.policy)


class SourcesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        payload = "Introduction\nMechanism body\nArticle conclusion."
        (self.root / "body.txt").write_text(payload)
        self.scope = {"S1": {"url": "https://example.org/article", "sections": ["intro", "mechanism"],
                              "authorized_routes": ["connector", "browser"], "require_images": False}}
        self.row = {"source_id": "S1", "url": "https://example.org/article", "status": "body_read",
                    "attempts": [{"route": "connector", "outcome": "body", "evidence": "fixture receipt"}],
                    "reading_receipt": {"path": "body.txt", "sha256": hashlib.sha256(payload.encode()).hexdigest(),
                        "scope_sha256": digest(self.scope["S1"]), "reader": "synthetic-test",
                        "observed_at": "2026-09-13T00:00:00Z", "version": "snapshot-1", "page_kind": "article_body",
                        "section_anchors": {"intro": "Introduction", "mechanism": "Mechanism body"},
                        "end_anchor": "Article conclusion.", "image_status": "none", "image_boundary": "No images in fixture"},
                    "missing_evidence": "missing body", "decision_impact": "do not use unsupported conclusions"}

    def audit(self, **kwargs):
        return audit_sources([self.row], self.scope, self.root, "2026-09-14T00:00:00Z", **kwargs)

    def test_full_body_receipt(self):
        self.assertEqual(self.audit()["status"], "pass")

    def test_login_200_not_body(self):
        self.row["attempts"][-1]["outcome"] = "login"
        self.assertEqual(self.audit()["attested_sources"], 0)

    def test_stale_handle_rediscover(self):
        self.row["status"] = "blocked"
        self.row["attempts"][-1]["outcome"] = "stale_handle"
        self.assertEqual(self.audit()["gaps"][0]["next_action"], "rediscover_authorized_surface")

    def test_dns_next_route(self):
        self.row["status"] = "blocked"
        self.row["attempts"][-1]["outcome"] = "dns"
        self.assertEqual(self.audit()["gaps"][0]["remaining_routes"], ["browser"])

    def test_captcha_exhausted_no_bypass(self):
        self.row["status"] = "blocked"
        self.row["attempts"] += [{"route": "browser", "outcome": "captcha", "evidence": "challenge displayed"}]
        self.assertEqual(self.audit()["gaps"][0]["next_action"], "package_gap")

    def test_omitted_source(self):
        self.scope["S2"] = copy.deepcopy(self.scope["S1"])
        self.assertEqual(self.audit()["status"], "fail")

    def test_wrong_url(self):
        self.row["url"] += "/wrong"
        self.assertEqual(self.audit()["status"], "fail")

    def test_hash_changed(self):
        (self.root / "body.txt").write_text("changed")
        self.assertEqual(self.audit()["status"], "partial")

    def test_anchor_and_scope_changed(self):
        self.row["reading_receipt"]["end_anchor"] = "not present"
        self.assertEqual(self.audit()["status"], "partial")
        self.scope["S1"]["sections"].append("unread")
        self.assertEqual(self.audit()["status"], "partial")

    def test_summary_not_body(self):
        self.row["reading_receipt"]["page_kind"] = "summary"
        self.assertEqual(self.audit()["status"], "partial")

    def test_required_images(self):
        self.scope["S1"]["require_images"] = True
        self.row["reading_receipt"]["scope_sha256"] = digest(self.scope["S1"])
        self.assertEqual(self.audit()["status"], "partial")

    def test_stale_timestamp(self):
        self.assertEqual(self.audit(max_age_days=0.5)["status"], "partial")

    def test_traversal_rejected(self):
        self.row["reading_receipt"]["path"] = "../outside.txt"
        self.assertIn("outside", self.audit()["gaps"][0]["issues"][0])

    def test_gap_impact_required(self):
        self.row["status"] = "blocked"
        self.row.pop("decision_impact")
        self.assertEqual(self.audit()["status"], "fail")

    def test_unauthorized_route(self):
        self.row["attempts"][0]["route"] = "public-scraper-not-authorized"
        self.assertEqual(self.audit()["status"], "fail")

    def test_cli_read_only_and_exit(self):
        ledger = self.root / "reading.jsonl"
        scope = self.root / "scope.json"
        ledger.write_text(json.dumps(self.row))
        scope.write_text(json.dumps(self.scope))
        before = ledger.read_bytes()
        script = Path(__file__).resolve().parents[1] / "scripts/audit_research_inputs.py"
        command = [sys.executable, str(script), "sources", "--input", str(ledger), "--scope", str(scope),
                   "--as-of", "2026-09-14T00:00:00Z"]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(ledger.read_bytes(), before)
        result = subprocess.run(command + ["--max-age-days", "0"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        ledger.write_text("not JSON")
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "fail")


if __name__ == "__main__":
    unittest.main()
