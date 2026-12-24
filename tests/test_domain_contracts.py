import pytest

from blender_mcp.domain_contracts import AnalysisEvidence, RequirementTarget


def test_normative_requirement_needs_a_reference():
    with pytest.raises(ValueError, match="reference"):
        RequirementTarget("illuminance_avg", 300, "lux", "normative")


def test_project_target_and_advisory_remain_distinct():
    target = RequirementTarget("uniformity_u0", 0.4, "ratio", "project-target")
    advice = RequirementTarget("uniformity_u0", 0.5, "ratio", "advisory")
    assert target.level == "project-target"
    assert advice.level == "advisory"


def test_general_architectural_metrics_are_supported():
    corridor = RequirementTarget("corridor_width", 1.8, "m", "normative", "Project code schedule")
    stair = RequirementTarget("stair_riser_height", 0.16, "m", "project-target")
    assert corridor.metric == "corridor_width"
    assert stair.metric == "stair_riser_height"


def test_empty_metric_or_unit_is_rejected():
    with pytest.raises(ValueError, match="metric"):
        RequirementTarget("", 1, "m", "advisory")
    with pytest.raises(ValueError, match="unit"):
        RequirementTarget("corridor_width", 1, "", "advisory")


def test_evidence_keeps_external_provenance_and_limits():
    evidence = AnalysisEvidence(
        engine="external-ies-point-by-point-v1",
        provenance="external-photometric-calculation",
        result_kind="direct-horizontal-illuminance",
        native_result=False,
        limitations=("No interreflection or daylight.",),
    )
    result = evidence.to_dict()
    assert result["native_result"] is False
    assert result["provenance"] == "external-photometric-calculation"
    assert result["limitations"] == ["No interreflection or daylight."]
