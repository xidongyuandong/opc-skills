#!/usr/bin/env python3
"""Tests for scholarly source roles, schemas, and paper comparison export."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), '..')
SCRIPTS = os.path.join(ROOT, 'scripts')
COMPARE_SCRIPT = os.path.join(SCRIPTS, 'compare_papers.py')


class TestSourceRoles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        from source_evaluator import SourceEvaluator
        cls.evaluator = SourceEvaluator()

    def test_official_domains_have_scholarly_roles(self):
        self.assertEqual(self.evaluator.classify_source_role('https://arxiv.org/abs/2401.00001'), 'authority')
        self.assertEqual(self.evaluator.classify_source_role('https://openalex.org/W123'), 'graph_enrichment')
        self.assertEqual(self.evaluator.classify_source_role('https://core.ac.uk/document/123'), 'full_text')

    def test_huggingface_and_github_are_discovery_only(self):
        self.assertEqual(self.evaluator.classify_source_role('https://huggingface.co/papers/2401.00001'), 'discovery_only')
        self.assertEqual(self.evaluator.classify_source_role('https://github.com/user/awesome-papers'), 'discovery_only')
        tier = self.evaluator.classify_evidence_tier('discovery_only', 'verified')
        self.assertEqual(tier, 'discovery_only')


class TestSchemas(unittest.TestCase):
    def test_paper_schema_has_required_contract_fields(self):
        with open(os.path.join(ROOT, 'schemas', 'paper.schema.json')) as f:
            schema = json.load(f)
        self.assertIn('canonical_paper_key', schema['required'])
        for field in ('innovation_claims', 'datasets', 'benchmarks', 'publication_date', 'code_repositories'):
            self.assertIn(field, schema['properties'])
        for field in ('date_basis', 'recency_bucket', 'recency_priority'):
            self.assertIn(field, schema['properties'])

    def test_source_schema_accepts_paper_metadata_field(self):
        with open(os.path.join(ROOT, 'schemas', 'source.schema.json')) as f:
            schema = json.load(f)
        self.assertIn('paper_metadata', schema['properties'])
        self.assertIn('source_role', schema['properties'])
        self.assertIn('evidence_tier', schema['properties'])


class TestComparePapers(unittest.TestCase):
    def test_compare_papers_marks_missing_fields_partial(self):
        with tempfile.TemporaryDirectory() as d:
            source = {
                'source_id': 'abcdef0123456789',
                'canonical_locator': 'arxiv:2401.00001',
                'raw_url': 'https://arxiv.org/abs/2401.00001',
                'title': 'Sparse Paper',
                'source_type': 'academic',
                'source_role': 'authority',
                'metadata_status': 'unverified',
                'registered_at': '2026-07-21T00:00:00+00:00',
                'paper_metadata': {
                    'canonical_paper_key': 'arxiv:2401.00001',
                    'publication_date': '2026-01-01'
                }
            }
            with open(os.path.join(d, 'sources.jsonl'), 'w') as f:
                f.write(json.dumps(source) + '\n')
            result = subprocess.run(
                [sys.executable, COMPARE_SCRIPT, '--dir', d, '--format', 'json'],
                capture_output=True,
                text=True,
                check=True,
            )
            rows = json.loads(result.stdout)
            self.assertEqual(rows[0]['paper_key'], 'arxiv:2401.00001')
            self.assertEqual(rows[0]['evidence_status'], 'partial')

    def test_compare_papers_keeps_discovery_only_status(self):
        with tempfile.TemporaryDirectory() as d:
            source = {
                'source_id': 'abcdef0123456789',
                'canonical_locator': 'https://huggingface.co/papers/2401.00001',
                'raw_url': 'https://huggingface.co/papers/2401.00001',
                'title': 'HF Discovery',
                'source_type': 'academic',
                'source_role': 'discovery_only',
                'metadata_status': 'unverified',
                'registered_at': '2026-07-21T00:00:00+00:00',
                'paper_metadata': {
                    'canonical_paper_key': 'https://huggingface.co/papers/2401.00001',
                    'innovation_claims': ['not verified']
                }
            }
            with open(os.path.join(d, 'sources.jsonl'), 'w') as f:
                f.write(json.dumps(source) + '\n')
            result = subprocess.run(
                [sys.executable, COMPARE_SCRIPT, '--dir', d, '--format', 'json'],
                capture_output=True,
                text=True,
                check=True,
            )
            rows = json.loads(result.stdout)
            self.assertEqual(rows[0]['evidence_status'], 'discovery_only')

    def test_compare_papers_sorts_newest_first(self):
        with tempfile.TemporaryDirectory() as d:
            sources = [
                {
                    'source_id': 'old0000000000000',
                    'canonical_locator': 'arxiv:2024.00001',
                    'raw_url': 'https://arxiv.org/abs/2024.00001',
                    'title': 'Older Foundation',
                    'source_type': 'academic',
                    'source_role': 'authority',
                    'metadata_status': 'verified',
                    'registered_at': '2026-07-21T00:00:00+00:00',
                    'paper_metadata': {
                        'canonical_paper_key': 'arxiv:2024.00001',
                        'publication_date': '2024-01-01',
                        'recency_bucket': 'foundational_backfill',
                        'recency_priority': 3,
                    },
                },
                {
                    'source_id': 'new0000000000000',
                    'canonical_locator': 'arxiv:2607.00001',
                    'raw_url': 'https://arxiv.org/abs/2607.00001',
                    'title': 'Newest Frontier',
                    'source_type': 'academic',
                    'source_role': 'authority',
                    'metadata_status': 'verified',
                    'registered_at': '2026-07-21T00:00:00+00:00',
                    'paper_metadata': {
                        'canonical_paper_key': 'arxiv:2607.00001',
                        'submitted_date': '2026-07-01',
                        'date_basis': 'submitted_date',
                        'recency_bucket': 'frontier_90d',
                        'recency_priority': 0,
                    },
                },
            ]
            with open(os.path.join(d, 'sources.jsonl'), 'w') as f:
                for source in sources:
                    f.write(json.dumps(source) + '\n')
            result = subprocess.run(
                [sys.executable, COMPARE_SCRIPT, '--dir', d, '--format', 'json'],
                capture_output=True,
                text=True,
                check=True,
            )
            rows = json.loads(result.stdout)
            self.assertEqual(rows[0]['paper_key'], 'arxiv:2607.00001')
            self.assertEqual(rows[0]['recency_bucket'], 'frontier_90d')


if __name__ == '__main__':
    unittest.main()
