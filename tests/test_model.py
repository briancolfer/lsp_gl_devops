import pytest

from lsp_gl.category import FactorObservation
from lsp_gl.model import AggregateCriterion, EvaluationModel, LeafCriterion, weighted
from lsp_gl.operators import GradedOperator


def test_model_evaluates_a_hierarchical_preference_tree():
    reliability = AggregateCriterion(
        name="reliability",
        operator=GradedOperator.hard_conjunction(),
        children=(
            weighted(LeafCriterion("deployment_stability"), 2.0),
            weighted(LeafCriterion("database_change_safety"), 1.0),
        ),
    )
    model = EvaluationModel(reliability)

    result = model.evaluate(
        {
            "deployment_stability": FactorObservation(
                category=7, raw_metrics={"failed_deployments": 0}
            ),
            "database_change_safety": FactorObservation(
                category=4, raw_metrics={"reversible": True}
            ),
        }
    )

    assert result.name == "reliability"
    assert result.score == pytest.approx(0.5 ** (1.0 / 3.0))
    assert result.find("deployment_stability").score == pytest.approx(1.0)
    assert result.find("database_change_safety").raw_metrics == {"reversible": True}


def test_model_reports_a_missing_factor_by_name():
    model = EvaluationModel(LeafCriterion("required_factor"))

    with pytest.raises(KeyError, match="required_factor"):
        model.evaluate({})


def test_model_rejects_duplicate_criterion_names():
    root = AggregateCriterion(
        name="root",
        operator=GradedOperator.neutral(),
        children=(
            weighted(LeafCriterion("duplicate")),
            weighted(LeafCriterion("duplicate")),
        ),
    )

    with pytest.raises(ValueError, match="duplicate"):
        EvaluationModel(root)

