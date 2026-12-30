"""A replayed finding must be an actual profitable deviation with accurate facts."""
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from incentive_fuzzer import load_spec
from incentive_fuzzer.core import ActionInstance, evaluate
from incentive_fuzzer.search import SearchDomain, SearchEngine, SearchProblem, replay_finding


@pytest.fixture
def specimen():
    spec = load_spec(Path(__file__).parents[1] / "examples" / "scholarship_cliff.yaml")
    domain = SearchDomain(
        {"true_income": (Decimal(500000), Decimal(500001)),
         "reported_income": (Decimal(500000), Decimal(500001))},
        {"reduce_work": {"amount": (Decimal(0), Decimal(1), Decimal(2))}},
        {"true_income": Decimal(1), "reported_income": Decimal(1)},
        ({"true_income": Decimal(500000), "reported_income": Decimal(500000)},),
    )
    finding = SearchEngine(SearchProblem(spec, domain, allowed_actions=("reduce_work",))).run("exhaustive").findings[0]
    assert replay_finding(spec, finding)
    return spec, finding


@pytest.mark.parametrize("field", ["action_cost", "baseline_designer_outcomes", "result_designer_outcomes",
                                   "violation_magnitude", "severity_gain", "severity_action_cost",
                                   "severity_designer_loss", "trace"])
def test_tampered_replayed_finding_facts_rejected(specimen, field):
    spec, finding = specimen
    if field == "action_cost":
        altered = replace(finding, action_cost=finding.action_cost + 1)
    elif field in {"baseline_designer_outcomes", "result_designer_outcomes"}:
        out = dict(getattr(finding, field)); out["fiscal_cost"] += 1
        altered = replace(finding, **{field: out})
    elif field == "violation_magnitude":
        altered = replace(finding, violation_magnitude=finding.violation_magnitude + 1)
    elif field == "severity_gain":
        altered = replace(finding, severity_components=replace(finding.severity_components,
                                                               private_gain=finding.utility_delta + 1))
    elif field == "severity_action_cost":
        altered = replace(finding, severity_components=replace(finding.severity_components,
                                                               action_cost=finding.action_cost + 1))
    elif field == "severity_designer_loss":
        altered = replace(finding, severity_components=replace(finding.severity_components,
                                                               designer_loss=Decimal(-999999)))
    else:
        altered = replace(finding, trace=())
    assert not replay_finding(spec, altered)


def test_exactly_replayed_but_non_profitable_action_is_not_a_violation(specimen):
    spec, finding = specimen
    baseline = evaluate(spec, finding.baseline_state)
    action = ActionInstance("reduce_work", {"amount": Decimal(0)})
    result = evaluate(spec, finding.baseline_state, action)
    assert result.utility == baseline.utility
    altered = replace(finding, action=action, baseline_utility=baseline.utility,
                      result_utility=result.utility, utility_delta=Decimal(0),
                      result_state=result.resulting_state.values,
                      baseline_designer_outcomes=baseline.outcome.designer_outcomes,
                      result_designer_outcomes=result.outcome.designer_outcomes,
                      action_cost=result.action_cost, violation_magnitude=Decimal(0),
                      severity_components=replace(finding.severity_components, private_gain=Decimal(0),
                          violation_magnitude=Decimal(0), action_cost=result.action_cost,
                          designer_loss=Decimal(0)), trace=result.trace)
    assert not replay_finding(spec, altered)
