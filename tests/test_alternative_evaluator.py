import pytest

from blender_mcp.alternative_evaluator import compare_design_alternatives


def test_alternatives_are_ranked_against_explicit_weighted_criteria():
    result = compare_design_alternatives({
        "criteria": [
            {"metric": "usable_area_m2", "direction": "maximize", "weight": 2},
            {"metric": "circulation_length_m", "direction": "minimize", "weight": 1},
            {"metric": "site_coverage", "direction": "target", "target": 0.35, "tolerance": 0.1},
        ],
        "alternatives": [
            {"alternative_id": "A", "name": "Courtyard", "metrics": {"usable_area_m2": 850, "circulation_length_m": 120, "site_coverage": 0.36}},
            {"alternative_id": "B", "name": "Linear", "metrics": {"usable_area_m2": 760, "circulation_length_m": 95, "site_coverage": 0.44}},
        ],
    })
    assert result["status"] == "compared"
    assert result["ranked_alternatives"][0]["alternative_id"] == "A"
    assert len(result["ranked_alternatives"][0]["criteria"]) == 3
    assert result["limitations"]


def test_missing_metrics_are_not_silently_scored():
    result = compare_design_alternatives({
        "criteria": [{"metric": "gross_area_m2", "direction": "maximize"}],
        "alternatives": [
            {"alternative_id": "A", "name": "One", "metrics": {"gross_area_m2": 500}},
            {"alternative_id": "B", "name": "Two", "metrics": {}},
        ],
    })
    assert result["status"] == "insufficient_data"
    assert result["ranked_alternatives"] == []


def test_target_criterion_requires_tolerance_and_target():
    with pytest.raises(ValueError, match="target and tolerance"):
        compare_design_alternatives({
            "criteria": [{"metric": "height_m", "direction": "target", "target": 20}],
            "alternatives": [
                {"alternative_id": "A", "name": "A", "metrics": {"height_m": 18}},
                {"alternative_id": "B", "name": "B", "metrics": {"height_m": 19}},
            ],
        })


def test_invalid_duplicate_alternative_ids_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        compare_design_alternatives({
            "criteria": [{"metric": "area_m2", "direction": "maximize"}],
            "alternatives": [
                {"alternative_id": "A", "name": "A", "metrics": {"area_m2": 10}},
                {"alternative_id": "A", "name": "Another A", "metrics": {"area_m2": 20}},
            ],
        })
