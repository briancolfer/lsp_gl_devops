import pytest

from lsp_gl.category import FactorObservation, LinearCategoryScale


def test_seven_category_scale_maps_linearly_to_unit_interval():
    scale = LinearCategoryScale()

    assert scale.to_preference(1) == pytest.approx(0.0)
    assert scale.to_preference(4) == pytest.approx(0.5)
    assert scale.to_preference(7) == pytest.approx(1.0)


@pytest.mark.parametrize("category", [0, 8, 1.5, True])
def test_seven_category_scale_rejects_invalid_categories(category):
    with pytest.raises(ValueError):
        LinearCategoryScale().to_preference(category)


def test_observation_retains_raw_metrics_as_evidence():
    raw_metrics = {"error_rate": 0.125, "source": "production"}
    observation = FactorObservation(category=5, raw_metrics=raw_metrics)

    assert observation.category == 5
    assert observation.raw_metrics == raw_metrics

