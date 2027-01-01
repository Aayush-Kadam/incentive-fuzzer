"""Exact M2 artifact replay: no new search can substitute for the frozen action."""
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
import runpy
import shutil

import pytest
from incentive_fuzzer.core import load_spec, spec_hash
from incentive_fuzzer.repair import RepairCandidate, edit_parameters, hard_cutoff_to_phase_out

ROOT=Path(__file__).parents[1]

@pytest.fixture(scope='module')
def runner():return runpy.run_path(str(ROOT/'scripts/run_m6.py'))

@pytest.fixture(scope='module')
def original():return load_spec(ROOT/'examples/scholarship_cliff.yaml')

def candidate(original, spec):
    return RepairCandidate('fixture',spec_hash(original),spec_hash(spec),{},D(0),'fixture','fixture',mechanism=spec)

@pytest.mark.parametrize('start,end,gain',[(480000,580000,'0'),(480000,680000,'-0.5'),(500000,600000,'-1'),(500000,700000,'-1')])
def test_exact_frozen_phase_out(runner,original,start,end,gain):
    spec=hard_cutoff_to_phase_out(original,'benefit','reported_income','award',D(start),D(end))
    c=runner['scholarship_original_witness_check'](original,candidate(original,spec))
    assert c.status=='FIXED' and c.passed is True
    assert c.details['witness_id']=='fd92718cff80e2194764'
    assert c.details['original_gain']==D(99999) and c.details['candidate_gain']==D(gain)

@pytest.mark.parametrize('award,gain',[(50000,49999),(75000,74999),(99999,99998)])
def test_exact_frozen_survives_award(runner,original,award,gain):
    spec=edit_parameters(original,{'award':D(award)})
    c=runner['scholarship_original_witness_check'](original,candidate(original,spec))
    assert c.status=='SURVIVES' and c.passed is False and c.details['candidate_gain']==D(gain)

@pytest.mark.parametrize('threshold',[480000,490000,499999,500001])
def test_shifted_threshold_fixes_only_frozen_action(runner,original,threshold):
    spec=edit_parameters(original,{'threshold':D(threshold)})
    c=runner['scholarship_original_witness_check'](original,candidate(original,spec))
    assert c.status=='FIXED' and c.passed is True and c.details['candidate_gain']==D(-1)
    records=[{'true_income':i,'reported_income':i} for i in (threshold-1,threshold,threshold+1)]
    _,a,b,g,expected=runner['search'](spec,{'true_income':(),'reported_income':()},'reduce_work',range(21),records)
    assert g==D(99999) and runner['search_check']('fresh exhaustive search',a,expected[0],'EXHAUSTIVE_NO_VIOLATION').passed is False

@pytest.mark.parametrize('relative', ['experiments/m2/runs/findings.json','experiments/m2/runs/run_manifest.json','examples/scholarship_cliff.yaml'])
def test_frozen_missing_or_tampered_artifact_holds(runner,original,tmp_path,relative):
    for path in ('experiments/m2/runs/findings.json','experiments/m2/runs/run_manifest.json','examples/scholarship_cliff.yaml'):
        dst=tmp_path/path;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/path,dst)
    spec=hard_cutoff_to_phase_out(original,'benefit','reported_income','award',D(480000),D(580000));cand=candidate(original,spec)
    check=runner['scholarship_original_witness_check']
    assert check(original,cand,root=tmp_path).passed is True
    dst=tmp_path/relative;dst.write_bytes(dst.read_bytes()+b' ')
    assert check(original,cand,root=tmp_path).passed is None
    dst.unlink();assert check(original,cand,root=tmp_path).passed is None

def test_wrong_policy_and_candidate_hash_hold(runner,original):
    spec=hard_cutoff_to_phase_out(original,'benefit','reported_income','award',D(480000),D(580000));cand=candidate(original,spec)
    check=runner['scholarship_original_witness_check']
    for a,b in ((spec,cand),(original,replace(cand,parent_spec_hash='0'*64)),(original,replace(cand,candidate_spec_hash='0'*64))):
        c=check(a,b);assert c.status=='NOT_REPLAYED' and c.passed is None
