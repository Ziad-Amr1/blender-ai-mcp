from blender_mcp.architectural_planner import build_architectural_plan


def test_complete_brief_adds_modeling_and_qa_steps():
    result = build_architectural_plan({
        "project_name": "Library",
        "building_type": "Public Library",
        "site_dimensions_m": [50, 35],
        "spaces": [{"space_id": "reading", "name": "Reading Room", "area_m2": 120, "min_width_m": 10, "min_length_m": 12}],
        "design_intent": ["daylit"],
    })
    assert result["status"] == "ready_to_model"
    assert result["execution_performed"] is False
    assert any(step["tool"] == "blender_validate_architecture" for step in result["steps"])


def test_incomplete_brief_stops_before_modeling():
    result = build_architectural_plan({"project_name": "Untitled"})
    assert result["status"] == "needs_requirements"
    assert "resolve_missing_requirements" in [step["step_id"] for step in result["steps"]]
    assert "create_architectural_geometry" not in [step["step_id"] for step in result["steps"]]
