from blender_mcp.backend_registry import build_capabilities, plan_backend_route


def _caps(blender=None, sculta=None):
    return build_capabilities(
        blender or {"status": "disconnected"},
        sculta or {"available": False},
    )


def test_sculta_is_selected_only_when_both_handoff_sides_are_ready():
    caps = _caps(
        {"status": "connected", "python_exec_enabled": True},
        {"available": True},
    )
    result = plan_backend_route("geometry", "Generate parametric facade fins", caps)
    assert result["route"] == "execute"
    assert result["selected_backend"] == "Sculta + Blender"
    assert result["capability"] == "sculta.geometry_to_blender"
    assert result["execution_performed"] is False


def test_geometry_falls_back_to_blender_when_sculta_is_missing():
    caps = _caps(
        {"status": "connected", "python_exec_enabled": True},
        {"available": False},
    )
    result = plan_backend_route("geometry", "Create a simple wall mass", caps)
    assert result["route"] == "execute"
    assert result["selected_backend"] == "Blender"
    assert result["capability"] == "blender.scene.model"


def test_geometry_requests_local_opt_in_instead_of_claiming_ready():
    caps = _caps(
        {"status": "connected", "python_exec_enabled": False},
        {"available": True},
    )
    result = plan_backend_route("geometry", "Generate a test mesh", caps)
    assert result["route"] == "ask_user"
    assert result["capability_status"] == "needs_local_opt_in"
    assert "BLENDER_ALLOW_PYTHON_EXEC=true" in result["next_step"]


def test_visual_qa_can_run_read_only_without_python_execution():
    caps = _caps({"status": "connected", "python_exec_enabled": False})
    result = plan_backend_route("visual_qa", "Inspect scene geometry", caps)
    assert result["route"] == "execute"
    assert result["capability"] == "blender.scene.validate"
    assert result["requires_approval"] is False


def test_revit_and_dialux_are_not_falsely_reported_as_connected():
    caps = _caps({"status": "connected", "python_exec_enabled": True})
    revit = plan_backend_route("bim_authoring", "Create native Revit rooms", caps)
    lighting = plan_backend_route("lighting_analysis", "Calculate facade illuminance", caps)
    assert revit["route"] == "ask_user"
    assert revit["capability_status"] == "external_provider_not_connected"
    assert lighting["route"] == "ask_user"
    assert lighting["capability_status"] == "external_provider_not_connected"
    assert lighting["execution_performed"] is False


def test_native_dialux_calculation_is_not_reported_as_ready():
    caps = _caps({"status": "connected", "python_exec_enabled": True})
    native = next(item for item in caps if item.capability_id == "dialux.native_calculation")
    assert native.status == "manual_handoff"
    assert any("supported public automation API" in item for item in native.limitations)


def test_architectural_reasoning_is_not_claimed_as_implemented():
    caps = _caps({"status": "connected", "python_exec_enabled": True})
    result = plan_backend_route("architectural_planning", "Design a community center", caps)
    assert result["route"] == "blocked"
    assert result["capability_status"] == "not_implemented"


def test_unknown_task_domain_is_blocked():
    result = plan_backend_route("guess", "do something", _caps())
    assert result["route"] == "blocked"
    assert result["execution_performed"] is False
