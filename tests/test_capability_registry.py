from blender_mcp.capability_registry import build_capabilities, plan_task


def _caps(blender=None, sculta=None):
    return build_capabilities(
        blender or {"status": "disconnected"},
        sculta or {"available": False},
    )


def test_geometry_prefers_sculta_only_when_local_handoff_is_ready():
    caps = _caps(
        {"status": "connected", "python_exec_enabled": True},
        {"available": True},
    )
    result = plan_task("geometry", "Generate parametric facade fins", caps)
    assert result["route"] == "ready"
    assert result["selected_executor"] == "Sculta → Blender"
    assert result["capability"] == "sculta.geometry_to_blender"
    assert result["execution_performed"] is False


def test_geometry_uses_blender_when_optional_sculta_is_missing():
    caps = _caps(
        {"status": "connected", "python_exec_enabled": True},
        {"available": False},
    )
    result = plan_task("geometry", "Create a simple wall mass", caps)
    assert result["route"] == "ready"
    assert result["selected_executor"] == "Blender"
    assert result["capability"] == "blender.geometry.create"


def test_mutating_task_reports_runtime_configuration_without_approval_flow():
    caps = _caps(
        {"status": "connected", "python_exec_enabled": False},
        {"available": False},
    )
    result = plan_task("geometry", "Create a test mesh", caps)
    assert result["route"] == "configure"
    assert result["capability_status"] == "python_execution_disabled"
    assert "BLENDER_ALLOW_PYTHON_EXEC=true" in result["next_step"]
    assert "requires_approval" not in result


def test_read_only_qa_is_available_without_python_execution():
    caps = _caps({"status": "connected", "python_exec_enabled": False})
    result = plan_task("visual_qa", "Inspect scene geometry", caps)
    assert result["route"] == "ready"
    assert result["capability"] == "blender.visual_qa"


def test_architectural_planning_routes_to_structured_brief_tool():
    caps = _caps({"status": "connected", "python_exec_enabled": True})
    result = plan_task("architectural_planning", "Plan a community center", caps)
    assert result["route"] == "ready"
    assert "blender_plan_architectural_task" in result["suggested_tools"]


def test_architectural_qa_is_registered_as_a_local_capability():
    caps = _caps({"status": "connected", "python_exec_enabled": True})
    result = plan_task("architectural_qa", "Validate tagged spaces", caps)
    assert result["route"] == "ready"
    assert "blender_validate_architecture" in result["suggested_tools"]


def test_unknown_domain_is_blocked_without_execution():
    result = plan_task("unknown", "Do something", _caps())
    assert result["route"] == "blocked"
    assert result["execution_performed"] is False


def test_empty_objective_is_blocked():
    result = plan_task("geometry", "  ", _caps())
    assert result["route"] == "blocked"
