import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('comparison', Path(__file__).parents[1] / 'scripts/check_report_comparison.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ComparisonTests(unittest.TestCase):
    def run_case(self, mutation=None, after_freeze=None, report_text=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def save(name, data):
                blob = data.encode() if isinstance(data, str) else json.dumps(data).encode()
                (root/name).write_bytes(blob)
                return {'path': name, 'sha256': hashlib.sha256(blob).hexdigest()}
            text = report_text or '# Topic\n\n## Mechanism\n\nVersioned evidence explains the mechanism.\n'
            reports = {key: save(key+'.md', text) for key in 'ABC'}
            contract = {'reports': copy.deepcopy(reports), 'requirements': ['R1'], 'modules': [{'id':'M1','applicable':True,'requirements':['R1']}], 'headings':{k:module.headings(text) for k in 'ABC'}, 'heading_exclusions':{k:{'# Topic':'Document title only'} for k in 'ABC'}}
            evidence = save('evidence.md', 'Actual source snippet in a synthetic fixture.')
            row = {'id':'M1','requirements':['R1'],'old_comparison':'better','exemplar_comparison':'equivalent','locators':{k:[{'heading':'## Mechanism','quote':'Versioned evidence explains the mechanism.'}] for k in 'ABC'},'evidence_refs':[evidence]}
            row.update({k:'Synthetic test rationale, not real assessment.' for k in ('reason','change','implementation_means','attribution_boundary','remaining_gap')})
            obj = {'schema':'report-comparison.v1','reports':reports,'modules':[row],'overall':'pass','review':{'author':'writer','reviewer':'checker','reviewed_at':'2026-09-07','context_boundary':'synthetic fixture','status':'reviewed'}}
            if mutation:
                mutation(obj, contract)
            obj['contract'] = save('contract.json', contract)
            obj['review']['comparison_sha256'] = module.comparison_hash(obj)
            if after_freeze:
                after_freeze(obj, contract)
            save('comparison.json', obj)
            return module.validate(root/'comparison.json')

    def test_consistent_fixture(self):
        self.assertEqual(self.run_case()['delivery_status'], 'pass')

    def test_false_pass_rejected(self):
        mutations = [
            lambda o,c:o['modules'].clear(),
            lambda o,c:o['modules'][0].update(exemplar_comparison='worse'),
            lambda o,c:o['reports']['B'].update(sha256='0'*64),
            lambda o,c:o['modules'][0].update(reason=''),
            lambda o,c:o['modules'][0]['locators']['B'][0].update(heading='## Missing'),
            lambda o,c:o['modules'][0]['locators']['B'][0].update(quote='Invented words'),
            lambda o,c:o['review'].update(reviewer='writer'),
            lambda o,c:c['requirements'].append('R2'),
            lambda o,c:c['headings']['B'].remove('## Mechanism'),
            lambda o,c:o['modules'][0].update(evidence_refs=[]),
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                self.assertNotEqual(self.run_case(mutation)['delivery_status'], 'pass')

    def test_honest_partial_is_structurally_valid(self):
        def mutate(o,c):
            o['overall']='partial'
            o['modules'][0]['exemplar_comparison']='worse'
        result=self.run_case(mutate)
        self.assertEqual(result['structural_status'],'pass')
        self.assertEqual(result['delivery_status'],'partial')

    def test_missing_input(self):
        self.assertEqual(module.validate('/does/not/exist.json')['delivery_status'],'invalid')

    def test_empty_b_locator_cannot_claim_better(self):
        def mutate(o,c):
            o['modules'][0]['locators']['B'] = []
            o['modules'][0]['absence_reasons'] = {'B':'Missing content'}
            c['heading_exclusions']['B']['## Mechanism'] = 'Arbitrary exclusion'
        self.assertEqual(self.run_case(mutate)['delivery_status'], 'invalid')

    def test_substantive_headings_cannot_be_excluded(self):
        def mutate(o,c):
            for key in 'ABC': c['heading_exclusions'][key]['## Mechanism'] = 'Ignore all content'
        result = self.run_case(mutate)
        self.assertTrue(any('substantive heading' in e for e in result['errors']))

    def test_report_identity_and_review_are_bound(self):
        mutations = [lambda o,c:o['reports']['B'].update(path='A.md'),
                     lambda o,c:c['reports']['B'].update(sha256='0'*64)]
        for mutation in mutations:
            self.assertNotEqual(self.run_case(mutation)['delivery_status'],'pass')
        result = self.run_case(after_freeze=lambda o,c:o['modules'][0].update(reason='Replaced assessment'))
        self.assertTrue(any('stale hash' in p for p in result['pending']))
        result = self.run_case(after_freeze=lambda o,c:o['contract'].update(sha256='0'*64))
        self.assertEqual(result['delivery_status'], 'invalid')

    def test_duplicate_heading_requires_explicit_occurrence_and_full_denominator(self):
        text = '# Topic\n\n## Mechanism\n\nWrong first passage.\n## Mechanism\n\nVersioned evidence explains the mechanism.\n'
        self.assertNotEqual(self.run_case(report_text=text)['delivery_status'], 'pass')
        def mutate(o,c):
            for key in 'ABC':
                o['modules'][0]['locators'][key] = [
                    {'heading':'## Mechanism','occurrence':1,'quote':'Wrong first passage.'},
                    {'heading':'## Mechanism','occurrence':2,'quote':'Versioned evidence explains the mechanism.'}]
        self.assertEqual(self.run_case(mutate, report_text=text)['delivery_status'], 'pass')
        def shortened(o,c):
            mutate(o,c)
            c['headings']['B'].pop()
        self.assertNotEqual(self.run_case(shortened, report_text=text)['delivery_status'],'pass')

    def test_heading_text_in_code_does_not_select_code_passage(self):
        text = '# Topic\n\n## Intro\n\n```\n## Mechanism\nDecoy.\n```\n\n## Mechanism\n\nVersioned evidence explains the mechanism.\n'
        def mutate(o,c):
            for key in 'ABC':
                o['modules'][0]['locators'][key].append({'heading':'## Intro','quote':'Decoy.'})
        self.assertEqual(self.run_case(mutate, report_text=text)['delivery_status'],'pass')

    def test_invalid_closing_fence_does_not_create_heading(self):
        text = '# Topic\n~~~\n~~~ not a closing fence\n## Fake\n~~~\n## Real\nBody.\n'
        self.assertEqual(module.headings(text), ['# Topic', '## Real'])

    def test_honest_missing_locator_can_remain_partial(self):
        def mutate(o,c):
            o['overall']='partial'
            o['modules'][0]['old_comparison']='missing'
            o['modules'][0]['locators']['A']=[]
            o['modules'][0]['absence_reasons']={'A':'This module is absent.'}
            # A second module owns the remaining source heading; no hiding it.
            c['modules'].append({'id':'M2','applicable':False,'requirements':[], 'exclusion_reason':'A-only background'})
            extra=copy.deepcopy(o['modules'][0]); extra.update(id='M2',requirements=[],exclusion_review='Reviewed A-only scope')
            extra['locators']={k:[{'heading':'## Mechanism','quote':'Versioned evidence explains the mechanism.'}] for k in 'ABC'}
            o['modules'].append(extra)
        result=self.run_case(mutate)
        self.assertEqual(result['structural_status'],'pass')
        self.assertEqual(result['delivery_status'],'partial')


if __name__ == '__main__':
    unittest.main()
