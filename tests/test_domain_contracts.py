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
