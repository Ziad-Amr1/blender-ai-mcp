import pytest

from blender_mcp.domain_contracts import AnalysisEvidence, RequirementTarget


def test_normative_architectural_requirement_needs_a_reference():
    with pytest.raises(ValueError, match="reference"):
        RequirementTarget("clear_height", 3.0, "m", "normative")


def test_project_target_and_advisory_remain_distinct():
    target = RequirementTarget("corridor_width", 1.8, "m", "project-target")
    advice = RequirementTarget("corridor_width", 2.0, "m", "advisory")
    assert target.level == "project-target"
    assert advice.level == "advisory"


def test_requirement_contract_is_not_limited_to_lighting_metrics():
    item = RequirementTarget("stair_riser_height", 0.16, "m", "normative", "Project code schedule")
    assert item.metric == "stair_riser_height"


def test_evidence_keeps_engine_provenance_and_limitations():
    evidence = AnalysisEvidence(
        engine="blender-mesh-validator",
        provenance="blender-live-scene",
        result_kind="mesh-validation",
        native_result=True,
        limitations=("Geometric validity is not structural adequacy.",),
    )
    result = evidence.to_dict()
    assert result["native_result"] is True
    assert result["provenance"] == "blender-live-scene"
    assert result["limitations"] == ["Geometric validity is not structural adequacy."]


def test_external_estimate_is_not_mislabeled_as_native_result():
    evidence = AnalysisEvidence(
        engine="python-estimator",
        provenance="external-calculation",
        result_kind="preliminary-estimate",
        native_result=False,
    )
    assert evidence.to_dict()["native_result"] is False
