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



def test_complete_plan_includes_alternative_development_and_comparison():
    result = build_architectural_plan({
        "project_name": "Cultural Center",
        "building_type": "Community Facility",
        "site_dimensions_m": [70, 45],
        "spaces": [{"space_id": "hall", "name": "Multi-purpose Hall", "min_width_m": 12, "min_length_m": 18}],
        "design_intent": ["flexible", "daylit"],
    })
    step_ids = [step["step_id"] for step in result["steps"]]
    assert "develop_design_alternatives" in step_ids
    compare_step = next(step for step in result["steps"] if step["step_id"] == "compare_design_alternatives")
    assert compare_step["tool"] == "blender_compare_design_alternatives"
