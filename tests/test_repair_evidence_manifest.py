"""Synthetic native evidence-gate regression tests; no original-witness claim."""
from decimal import Decimal as D
from pathlib import Path
import runpy
import pytest

from incentive_fuzzer.repair import (
    RepairCandidate, RegressionCheck, RepairStatus, GateStatus, classify_evaluation,
)

ROOT=Path(__file__).parents[1]
@pytest.fixture(scope="module")
def runner():
    return runpy.run_path(str(ROOT/"scripts"/"run_m6.py"))

def candidate():
    return RepairCandidate("candidate","parent","child",{},D(0),"test","fixture")

@pytest.mark.parametrize("variant,expected",[
    ("complete",RepairStatus.TARGET_FIXED),
    ("no_manifest",RepairStatus.INSUFFICIENT_EVIDENCE),
    ("missing",RepairStatus.INSUFFICIENT_EVIDENCE),
    ("duplicate",RepairStatus.INSUFFICIENT_EVIDENCE),
    ("not_applicable_unexplained",RepairStatus.INSUFFICIENT_EVIDENCE),
    ("unknown_status",RepairStatus.INSUFFICIENT_EVIDENCE),
    ("nan",RepairStatus.INSUFFICIENT_EVIDENCE),
    ("explicit_failure",RepairStatus.REGRESSION_FAILURE),
    ("residual",RepairStatus.PARTIALLY_FIXED),
])
def test_explicit_manifest_status(variant,expected):
    checks=(RegressionCheck("M2","target","PASS",True),)
    req={("M2","target"):("PASS",)}
    metrics={"max_residual_gain":D(0),"original_max_gain":D(10)}
    kwargs={"required_checks":req,"required_constraints":()}
    if variant=="no_manifest":kwargs={}
    if variant=="missing":checks=()
    if variant=="duplicate":checks=checks+checks
    if variant=="not_applicable_unexplained":checks=checks+(RegressionCheck("M5","untested","NOT_APPLICABLE",None),)
    if variant=="unknown_status":checks=(RegressionCheck("M2","target","UNSUPPORTED",True),)
    if variant=="nan":metrics["max_residual_gain"]=D("NaN")
    if variant=="explicit_failure":checks=(RegressionCheck("M2","target","FAIL",False),)
    if variant=="residual":metrics["max_residual_gain"]=D(1)
    out=classify_evaluation(candidate(),metrics,(),checks,**kwargs)
    assert out.repair_status is expected
    assert out.gate_status is (GateStatus.REPAIR_PASS if expected is RepairStatus.TARGET_FIXED else GateStatus.REPAIR_FAIL)

def test_native_bounded_scholarship_evidence_still_holds(runner):
    r=runner
    original=r["load_spec"](ROOT/"examples"/"scholarship_cliff.yaml")
    spec=r["hard_cutoff_to_phase_out"](original,"benefit","reported_income","award",D(480000),D(580000))
    probe=list(range(499995,500011))
    records=[{"true_income":i,"reported_income":i} for i in probe]
    _,a,b,g,expected=r["search"](spec,{"true_income":(),"reported_income":()},"reduce_work",range(21),records,{"reduce_work":"productive_effort"})
    assert expected==(336,60) and g==0
    c1=r["search_check"]("fresh exhaustive search",a,expected[0],"EXHAUSTIVE_NO_VIOLATION")
    c2=r["search_check"]("combined search",b,expected[1],"NO_VIOLATION_FOUND_WITHIN_BUDGET")
    formal=r["formal"](spec,{"true_income":probe,"reported_income":probe},"reduce_work",range(21))
    c3=r["formal_check"](formal)
    pop,pop_expected=r["scholarship_population"](spec)
    c4=r["population_check"](pop,pop_expected)
    assert c1.passed is c2.passed is c3.passed is c4.passed is True
    assert c1.details["evaluations"]==672 and c2.details["evaluations"]==120
    assert c4.details["expected_evaluations"]==c4.details["actual_evaluations"]==11264
    witness=r["scholarship_original_witness_check"]()
    assert witness.status=="NOT_REPLAYED" and witness.passed is None
    out=classify_evaluation(candidate(),{"max_residual_gain":g,"original_max_gain":D(1)},(),(c1,c2,c3,c4,witness,r["nonapplicable"]("M5","equilibrium regression","single-agent model")),required_checks=r["SCHOLARSHIP_CHECKS"],required_constraints=())
    assert out.repair_status is RepairStatus.INSUFFICIENT_EVIDENCE
    assert out.gate_status is GateStatus.REPAIR_FAIL
