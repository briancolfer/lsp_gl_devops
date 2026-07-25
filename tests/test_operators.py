import pytest

from lsp_gl.operators import GradedOperator, negate, weighted_power_mean


def test_basic_graded_operators_cover_conjunction_to_disjunction():
    values = [0.2, 0.8]
    weights = [1.0, 1.0]

    scores = [
        GradedOperator.pure_conjunction().score(values, weights),
        GradedOperator.hard_conjunction().score(values, weights),
        GradedOperator.soft_conjunction(0.5).score(values, weights),
        GradedOperator.neutral().score(values, weights),
        GradedOperator.soft_disjunction(2.0).score(values, weights),
        GradedOperator.hard_disjunction().score(values, weights),
        GradedOperator.pure_disjunction().score(values, weights),
    ]

    assert scores == sorted(scores)
    assert scores[0] == pytest.approx(0.2)
    assert scores[1] == pytest.approx(0.4)
    assert scores[3] == pytest.approx(0.5)
    assert scores[5] == pytest.approx(0.6)
    assert scores[6] == pytest.approx(0.8)


def test_hard_operators_support_their_annihilators():
    assert GradedOperator.hard_conjunction().score([0.0, 0.9]) == 0.0
    assert GradedOperator.hard_disjunction().score([1.0, 0.1]) == 1.0


def test_soft_operators_do_not_support_annihilators():
    assert GradedOperator.soft_conjunction(0.5).score([0.0, 0.9]) > 0.0
    assert GradedOperator.soft_disjunction(2.0).score([1.0, 0.1]) < 1.0


def test_weights_are_normalized_before_aggregation():
    score = GradedOperator.neutral().score([0.2, 0.8], [2.0, 1.0])

    assert score == pytest.approx(0.4)


def test_power_mean_supports_the_geometric_mean_limit():
    assert weighted_power_mean([0.25, 1.0], [1.0, 1.0], exponent=0.0) == pytest.approx(
        0.5
    )


def test_negation_is_the_standard_graded_complement():
    assert negate(0.25) == pytest.approx(0.75)


@pytest.mark.parametrize(
    ("values", "weights"),
    [
        ([], []),
        ([0.5], [1.0, 1.0]),
        ([-0.1, 0.5], [1.0, 1.0]),
        ([0.5, 1.1], [1.0, 1.0]),
        ([0.5, 0.6], [0.0, 1.0]),
        ([0.5, 0.6], [-1.0, 2.0]),
    ],
)
def test_aggregation_rejects_invalid_inputs(values, weights):
    with pytest.raises(ValueError):
        GradedOperator.neutral().score(values, weights)


@pytest.mark.parametrize(
    "factory",
    [
        lambda: GradedOperator.soft_conjunction(0.0),
        lambda: GradedOperator.soft_conjunction(1.0),
        lambda: GradedOperator.soft_disjunction(1.0),
        lambda: GradedOperator.hard_conjunction(0.1),
        lambda: GradedOperator.hard_disjunction(0.1),
    ],
)
def test_operator_factories_reject_exponents_outside_their_logic_class(factory):
    with pytest.raises(ValueError):
        factory()

