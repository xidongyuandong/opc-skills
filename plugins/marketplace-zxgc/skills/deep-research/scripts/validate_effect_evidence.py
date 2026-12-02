#!/usr/bin/env python3
"""Check evidence tiers in historical/system benefit claims; not statistical validity."""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path


def validate(contract):
    errors=[]
    rows=contract.get('claims',[])
    if contract.get('schema')!='effect-evidence-v1' or not isinstance(rows,list) or not rows:
        return ['requires effect-evidence-v1 and nonempty claims']
    seen=set()
    for n,row in enumerate(rows,1):
        if not isinstance(row,dict):errors.append(f'claim {n}: not an object');continue
        label=row.get('id',str(n))
        if label in seen:errors.append(f'{label}: duplicate id')
        seen.add(label)
        for field in ('id','source_locator','source_version','workload','metric','unit','denominator','scope','conclusion'):
            if row.get(field) in (None,'',[],{}):errors.append(f'{label}: missing {field}')
        tier=row.get('evidence_tier')
        if tier not in ('observed','source_reported','derived','proposed'):errors.append(f'{label}: invalid evidence tier')
        if row.get('raw_evidence') not in ('available','missing','not_applicable'):errors.append(f'{label}: raw evidence status required')
        if row.get('reproduced') is True and (tier!='observed' or row.get('raw_evidence')!='available' or not row.get('execution_receipt')):
            errors.append(f'{label}: reproduction requires observed raw evidence and execution receipt')
        if tier=='derived' and not row.get('calculation'):errors.append(f'{label}: derived value requires calculation')
        if tier=='proposed' and row.get('measured_benefit') is not False:errors.append(f'{label}: proposed target is not measured benefit')
        for field in ('confounders','counterevidence'):
            if not isinstance(row.get(field),list):errors.append(f'{label}: explicit {field} list required')
        if row.get('causal_attribution') is True:
            required=('same_task_pool','same_model','same_budget','factor_isolated')
            controls=row.get('controls',{})
            if not isinstance(controls,dict) or not all(controls.get(k) is True for k in required) or row.get('confounders'):
                errors.append(f'{label}: causal attribution lacks isolated controls')
        if row.get('scope')=='successful_subset' and (not row.get('full_denominator_result') or row.get('generalized_to_all_tasks') is not False):
            errors.append(f'{label}: successful subset cannot replace full denominator')
        if row.get('independent_unit')=='repeat':errors.append(f'{label}: repeated runs are not independent tasks')
        if row.get('claims_actual_model_context') is True and row.get('measurement_surface')!='serialized_model_input':
            errors.append(f'{label}: tool output does not prove actual model input')
    return errors


def self_test():
    row=dict(id='H1',source_locator='report:table1',source_version='commit-example',workload='two QA tasks',metric='input change',unit='percent',denominator=2,scope='full_pool',conclusion='historical hypothesis only',evidence_tier='source_reported',raw_evidence='missing',reproduced=False,confounders=['prompt and directory changed'],counterevidence=['one task did not query KG'],causal_attribution=False,independent_unit='task')
    base={'schema':'effect-evidence-v1','claims':[row]}
    checks={'bounded_history_passes':not validate(base)}
    for name,patch in {'raw_missing_reproduction':{'reproduced':True},'confounded_causality':{'causal_attribution':True},'subset_generalization':{'scope':'successful_subset'},'pseudoreplication':{'independent_unit':'repeat'},'tool_output_as_context':{'claims_actual_model_context':True,'measurement_surface':'tool_output'},'proposal_as_gain':{'evidence_tier':'proposed','measured_benefit':True}}.items():
        candidate=copy.deepcopy(base);candidate['claims'][0].update(patch);checks[name]=bool(validate(candidate))
    return {'ok':all(checks.values()),'checks':checks}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('contract',nargs='?',type=Path);p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test:result=self_test()
    elif a.contract:
        try:
            errors=validate(json.loads(a.contract.read_text()));result={'ok':not errors,'errors':errors}
        except (ValueError,TypeError,AttributeError,OSError):result={'ok':False,'errors':['invalid effect evidence contract']}
    else:p.error('contract required')
    print(json.dumps(result,ensure_ascii=False));return 0 if result['ok'] else 1


if __name__=='__main__':raise SystemExit(main())
