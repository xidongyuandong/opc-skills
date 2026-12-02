"""Offline contract regressions, not a research-quality benchmark."""
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from interact_evidence import check_plan, digest, verify


class InteractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.url = 'https://quotes.example.org/page/2'
        self.plan = {
            'schema_version': 'interact-evidence-v1', 'task_id': 'T1', 'question_id': 'Q1',
            'reason': 'pagination_gap', 'evidence_gap': 'Second page quote missing',
            'access_class': 'public', 'source_url': self.url, 'execution_mode': 'code',
            'allowed_domains': ['quotes.example.org'],
            'available_tools': ['firecrawl_scrape', 'firecrawl_interact', 'firecrawl_interact_stop'],
            'stop_when': 'One exact second-page quote extracted', 'pricing_ref': 'billing-20261113',
            'limits': {'max_calls': 3, 'max_session_seconds': 90, 'call_timeout_seconds': 30,
                       'code_credits_per_minute': 2, 'prompt_credits_per_minute': 7,
                       'max_estimated_credits': 3}}
        self.body = 'First line.\nExact source quote.\nLast line.'
        (self.root / 'body.txt').write_text(self.body, encoding='utf-8')
        self.raw = {'tool': 'firecrawl_interact', 'scrape_id': 'scrape-1', 'response': {
            'success': True, 'exitCode': 0, 'killed': False, 'result': json.dumps({
                'url': self.url, 'text': self.body, 'selector': '.quote', 'state': 'page=2'})}}
        self.stop = {'tool': 'firecrawl_interact_stop', 'scrape_id': 'scrape-1',
                     'response': {'success': True}}
        now = datetime.now(timezone.utc)
        self.receipt = {
            'plan_sha256': digest(self.plan), 'scrape_id': 'scrape-1',
            'started_at': (now - timedelta(seconds=20)).isoformat(),
            'stopped_at': now.isoformat(),
            'source': {'source_id': 'S1', 'url': self.url, 'final_url': self.url,
                       'provider': 'firecrawl', 'route': 'interact', 'access_class': 'public',
                       'retrieved_at': (now - timedelta(seconds=2)).isoformat(),
                       'body_path': 'body.txt',
                       'content_sha256': hashlib.sha256(self.body.encode()).hexdigest()},
            'steps': [{'mode': 'code', 'timeout_seconds': 30, 'before_url': self.url,
                       'after_url': self.url, 'visited_urls': [self.url], 'receipt_path': 'step.json'}],
            'stop': {'receipt_path': 'stop.json'},
            'extraction': {'kind': 'page_text', 'read_scope': 'partial', 'step': 1,
                           'field': 'result', 'spans': [{'start_line': 2, 'end_line': 2,
                                                      'quote': 'Exact source quote.'}]}}
        self.save_raw()

    def save_raw(self):
        for name, raw, target in [('step.json', self.raw, self.receipt['steps'][0]),
                                  ('stop.json', self.stop, self.receipt['stop'])]:
            data = json.dumps(raw).encode()
            (self.root / name).write_bytes(data)
            target['receipt_sha256'] = hashlib.sha256(data).hexdigest()

    def check(self):
        return verify(self.plan, self.receipt, self.root)

    def assert_partial(self):
        self.assertEqual(self.check()['status'], 'partial')

    def test_plan_and_attributed_acquisition_pass_without_quality_claim(self):
        self.assertEqual(check_plan(self.plan)['status'], 'ready_for_owner')
        result = self.check()
        self.assertEqual(result['status'], 'eligible_for_review')
        self.assertIn('not semantic support', result['boundary'])

    def test_static_or_private_or_unexposed_route_is_blocked(self):
        for key, value in [('reason', 'default'), ('access_class', 'private'),
                           ('available_tools', ['firecrawl_interact'])]:
            plan = copy.deepcopy(self.plan)
            plan[key] = value
            self.assertEqual(check_plan(plan)['status'], 'blocked')

    def test_malformed_and_nonfinite_plans_fail_closed(self):
        for plan in ([], None, {'schema_version': []}):
            self.assertEqual(check_plan(plan)['status'], 'blocked')
        for key, value in [('max_calls', True), ('max_calls', 0),
                           ('max_session_seconds', float('nan')),
                           ('max_estimated_credits', float('inf')),
                           ('call_timeout_seconds', 301), ('code_credits_per_minute', -1),
                           ('max_estimated_credits', 1)]:
            plan = copy.deepcopy(self.plan)
            plan['limits'][key] = value
            self.assertEqual(check_plan(plan)['status'], 'blocked')

    def test_plan_binding_and_wrong_session_are_rejected(self):
        self.receipt['plan_sha256'] = 'stale'
        self.assert_partial()
        self.receipt['plan_sha256'] = digest(self.plan)
        self.raw['scrape_id'] = 'other-session'
        self.save_raw()
        self.assert_partial()

    def test_midway_domain_escape_is_not_hidden_by_final_url(self):
        self.receipt['steps'][0]['visited_urls'] = ['https://evil.test/page', self.url]
        self.assert_partial()

    def test_prompt_step_cannot_use_code_only_budget(self):
        prompt_step = copy.deepcopy(self.receipt['steps'][0])
        prompt_step['mode'] = 'prompt'
        self.receipt['steps'].insert(0, prompt_step)
        self.receipt['extraction']['step'] = 2
        self.assert_partial()
        self.plan['execution_mode'] = 'prompt'
        self.assertEqual(check_plan(self.plan)['status'], 'blocked')
        self.plan['limits']['max_estimated_credits'] = 10.5
        self.receipt['plan_sha256'] = digest(self.plan)
        self.assertEqual(self.check()['status'], 'eligible_for_review')

    def test_authentication_landing_and_missing_trace_are_rejected(self):
        self.receipt['steps'][0]['visited_urls'] = ['https://quotes.example.org/login', self.url]
        self.assert_partial()
        self.receipt['steps'][0]['visited_urls'] = []
        self.assert_partial()

    def test_summary_and_prompt_extraction_are_not_page_text(self):
        for key, value in [('kind', 'ai_summary'), ('field', 'output'), ('read_scope', 'full')]:
            self.receipt['extraction'][key] = value
            self.assert_partial()
            self.receipt['extraction'][key] = {'kind': 'page_text', 'field': 'result',
                                              'read_scope': 'partial'}[key]
        self.receipt['steps'][0]['mode'] = 'prompt'
        self.assert_partial()

    def test_source_state_and_exact_locator_are_required(self):
        for key, value in [('text', 'AI paraphrase'), ('selector', ''), ('state', '')]:
            payload = json.loads(self.raw['response']['result'])
            original = payload[key]
            payload[key] = value
            self.raw['response']['result'] = json.dumps(payload)
            self.save_raw()
            self.assert_partial()
            payload[key] = original
            self.raw['response']['result'] = json.dumps(payload)
        self.receipt['extraction']['spans'][0]['start_line'] = 1
        self.receipt['extraction']['spans'][0]['end_line'] = 1
        self.save_raw()
        self.assert_partial()

    def test_stale_changed_or_outside_snapshots_fail(self):
        self.receipt['source']['retrieved_at'] = '2020-01-01T00:00:00Z'
        self.assert_partial()
        (self.root / 'body.txt').write_text('Changed')
        self.assert_partial()
        self.receipt['source']['body_path'] = '../outside.txt'
        self.assert_partial()

    def test_step_failure_timeout_or_receipt_drift_fail(self):
        for key, value in [('success', False), ('exitCode', 1), ('killed', True)]:
            old = self.raw['response'][key]
            self.raw['response'][key] = value
            self.save_raw()
            self.assert_partial()
            self.raw['response'][key] = old
        self.save_raw()
        (self.root / 'step.json').write_text('{}')
        self.assert_partial()

    def test_stop_failure_and_wrong_stop_session_leave_cleanup_open(self):
        self.stop['response']['success'] = False
        self.save_raw()
        self.assert_partial()
        self.stop['response']['success'] = True
        self.stop['scrape_id'] = 'wrong-session'
        self.save_raw()
        self.assert_partial()
        del self.receipt['stop']
        self.assert_partial()

    def test_call_count_duration_and_timeout_budgets_fail(self):
        self.receipt['steps'] *= 4
        self.assert_partial()
        self.receipt['steps'] = self.receipt['steps'][:1]
        self.receipt['steps'][0]['timeout_seconds'] = 31
        self.assert_partial()
        self.receipt['steps'][0]['timeout_seconds'] = 30
        now = datetime.now(timezone.utc)
        self.receipt['started_at'] = (now - timedelta(seconds=100)).isoformat()
        self.assert_partial()

    def test_source_provider_alias_cannot_hide_private_access(self):
        self.receipt['source'].update(provider='firecrawl_interact', access_class='private')
        self.assert_partial()

    def test_raw_fields_are_not_echoed_in_failures(self):
        self.receipt['steps'][0]['visited_urls'] = ['https://evil.test/?token=sentinel']
        result = json.dumps(self.check())
        self.assertNotIn('sentinel', result)
        self.assertNotIn(self.body, result)

    def test_cli_positive_and_negative_exit_status(self):
        plan_path, receipt_path = self.root / 'plan.json', self.root / 'receipt.json'
        plan_path.write_text(json.dumps(self.plan))
        receipt_path.write_text(json.dumps(self.receipt))
        script = Path(__file__).parents[1] / 'scripts/interact_evidence.py'
        args = [sys.executable, str(script), 'verify', '--plan', str(plan_path),
                '--receipt', str(receipt_path), '--root', str(self.root)]
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.receipt['extraction']['field'] = 'output'
        receipt_path.write_text(json.dumps(self.receipt))
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 1)


if __name__ == '__main__':
    unittest.main()
