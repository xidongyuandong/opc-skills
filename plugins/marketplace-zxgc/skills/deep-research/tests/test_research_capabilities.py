"""Exercise capability and source boundaries; no network or credentials."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from research_capabilities import audit, guard_sources, inspect_config


class CapabilityTests(unittest.TestCase):
    def observation(self, capability, provider='firecrawl', status='verified'):
        return {'capability': capability, 'provider': provider, 'status': status,
                'tested_at': datetime.now(timezone.utc).isoformat(),
                'evidence_ref': 'probe-1'}

    def test_alternative_provider_can_cover_failed_auth(self):
        rows = [self.observation('public_search', 'exa', 'auth_failed'),
                self.observation('public_search')]
        result = audit({'required': ['public_search'], 'observations': rows})
        self.assertEqual(result['status'], 'ready')
        self.assertEqual(result['auth_queue'], ['exa'])

    def test_configured_is_not_verified(self):
        row = self.observation('public_search', status='configured')
        self.assertEqual(audit({'required': ['public_search'], 'observations': [row]})['status'], 'partial')

    def test_malformed_status_and_nonfinite_freshness_fail_closed(self):
        row = self.observation('public_search', status=[])
        contract = {'required': ['public_search'], 'observations': [row]}
        self.assertEqual(audit(contract)['status'], 'partial')
        row['status'] = 'verified'
        for hours in (float('inf'), float('nan'), -1):
            self.assertEqual(audit(contract, hours)['status'], 'partial')

    def test_missing_requirement_and_stale_probe_fail_closed(self):
        self.assertEqual(audit({'required': [], 'observations': []})['status'], 'partial')
        row = self.observation('public_fetch')
        row['tested_at'] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        self.assertEqual(audit({'required': ['public_fetch'], 'observations': [row]})['status'], 'partial')
        row['tested_at'] = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        self.assertEqual(audit({'required': ['public_fetch'], 'observations': [row]})['status'], 'partial')

    def test_private_requires_identity_scope_and_target_access(self):
        row = self.observation('private_fetch', 'lark')
        obj = {'required': ['private_fetch'], 'observations': [row]}
        self.assertEqual(audit(obj)['status'], 'partial')
        row.update(identity='user', scope_verified=True, target_access_verified=True)
        self.assertEqual(audit(obj)['status'], 'ready')

    def test_doctor_redacts_environment_and_is_not_live_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / 'config.toml'
            config.write_text('[mcp_servers.exa]\ncommand="server"\n'
                              '[mcp_servers.exa.env]\nEXA_API_KEY="sentinel-private-key"\n')
            result = inspect_config(config)
            self.assertNotIn('sentinel-private-key', json.dumps(result))
            self.assertEqual(result['servers'][0]['status'], 'configured_not_tested')


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.body = self.root / 'source.txt'
        self.body.write_text('Documented evidence body.')
        self.source = {'source_id': 'S1', 'url': 'https://docs.example.org/guide',
                       'access_class': 'public', 'body_path': 'source.txt',
                       'content_sha256': hashlib.sha256(self.body.read_bytes()).hexdigest(),
                       'retrieved_at': datetime.now(timezone.utc).isoformat()}

    def guard(self, **policy):
        return guard_sources({'sources': [self.source],
                              'policy': {'allowed_domains': ['example.org'], **policy}}, self.root)

    def test_search_domain_leak_and_redirect_are_rejected(self):
        self.source['url'] = 'https://example.org.evil.test/guide'
        self.assertEqual(self.guard()['status'], 'partial')
        self.source['url'] = 'https://docs.example.org/guide'
        self.source['final_url'] = 'https://evil.test/guide'
        self.assertEqual(self.guard()['status'], 'partial')

    def test_snapshot_hash_and_root_are_bound(self):
        self.assertEqual(self.guard()['status'], 'ready')
        self.body.write_text('Changed after acquisition')
        self.assertEqual(self.guard()['status'], 'partial')
        self.source['body_path'] = '../outside.txt'
        self.assertEqual(self.guard()['status'], 'partial')

    def test_private_sources_need_owner_permission_not_public_fetch(self):
        self.source.update(access_class='private', provider='firecrawl', authorized=True,
                           identity='user', target_access_verified=True)
        self.assertEqual(self.guard(private_providers=['lark'])['status'], 'partial')
        self.source['provider'] = 'lark'
        self.assertEqual(self.guard(private_providers=['lark'])['status'], 'ready')
        self.source['authorized'] = False
        self.assertEqual(self.guard(private_providers=['lark'])['status'], 'partial')

    def test_login_page_unknown_access_and_empty_source_set_are_not_evidence(self):
        self.source['final_url'] = 'https://docs.example.org/login'
        self.assertEqual(self.guard()['status'], 'partial')
        self.source.pop('final_url')
        self.source['access_class'] = 'unknown'
        self.assertEqual(self.guard()['status'], 'partial')
        self.assertEqual(guard_sources({'sources': [], 'policy': {}}, self.root)['status'], 'partial')

    def test_no_raw_private_content_or_url_in_result(self):
        self.source.update(access_class='private', provider='lark', authorized=False,
                           url='https://docs.example.org/private?access_token=sentinel')
        result = json.dumps(self.guard(private_providers=['lark']))
        self.assertNotIn('sentinel', result)
        self.assertNotIn('Documented evidence body', result)

    def test_malformed_access_and_provider_fail_closed(self):
        self.source['access_class'] = []
        self.assertEqual(self.guard()['status'], 'partial')
        self.source.update(access_class='private', provider={}, authorized=True,
                           identity='user', target_access_verified=True)
        self.assertEqual(self.guard(private_providers=['lark'])['status'], 'partial')


if __name__ == '__main__':
    unittest.main()
