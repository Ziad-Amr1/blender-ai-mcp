"""
Tests for Blender MCP Tools and Annotations
===========================================
Verifies all 43 Blender MCP tools and their ToolAnnotations metadata.
"""

import asyncio
from unittest.mock import patch
import pytest

from blender_mcp.mcp_server import mcp, blender_get_connection_status


def test_all_blender_tools_registered_with_annotations():
    tools = asyncio.run(mcp.list_tools())
    assert len(tools) == 43

    tool_dict = {t.name: t for t in tools}
    expected_tools = [
        "blender_get_connection_status",
        "blender_inspect_scene",
        "blender_execute_python",
        "blender_query_objects",
        "blender_select_objects",
        "blender_create_primitive",
        "blender_transform_object",
        "blender_apply_modifier",
        "blender_setup_camera_light",
        "blender_create_material",
        "blender_delete_objects",
        "blender_render_viewport",
        "blender_import_model",
        "blender_export_model",
        "blender_scene_intelligence",
        "blender_architectural_create",
        "blender_procedural_array",
        "blender_geometry_nodes_array",
        "blender_visual_intelligence",
        "blender_rendering_setup",
        "blender_validate_scene",
        "blender_sculta_status",
        "blender_sculta_model_to_scene",
        "blender_capability_status",
        "blender_plan_task",
        "blender_plan_architectural_task",
        "blender_validate_architecture",
        "blender_get_workflow_checkpoint",
        "blender_update_workflow_checkpoint",
        "blender_compare_design_alternatives",
        "blender_list_operations",
        "blender_execute_operation",
        "blender_boolean_operation",
        "blender_tag_semantic",
        "blender_classify_faces",
        "blender_filtered_scene_inspect",
        "blender_validate_geometry",
        "blender_check_collisions",
        "blender_snapshot_create",
        "blender_snapshot_list",
        "blender_snapshot_diff",
        "blender_snapshot_restore",
        "blender_doctor",
    ]

    for name in expected_tools:
        assert name in tool_dict, f"Missing tool: {name}"
        tool = tool_dict[name]
        assert tool.annotations is not None, f"Tool {name} missing ToolAnnotations"

    # Verify classification
    assert tool_dict["blender_get_connection_status"].annotations.readOnlyHint is True
    assert tool_dict["blender_inspect_scene"].annotations.readOnlyHint is True
    assert tool_dict["blender_query_objects"].annotations.readOnlyHint is True
    assert tool_dict["blender_execute_python"].annotations.destructiveHint is True
    assert tool_dict["blender_execute_python"].annotations.openWorldHint is True
    assert tool_dict["blender_delete_objects"].annotations.destructiveHint is True
    assert tool_dict["blender_render_viewport"].annotations.destructiveHint is True
    assert tool_dict["blender_export_model"].annotations.destructiveHint is True
    assert tool_dict["blender_scene_intelligence"].annotations.readOnlyHint is True
    assert tool_dict["blender_visual_intelligence"].annotations.readOnlyHint is True
    assert tool_dict["blender_validate_scene"].annotations.readOnlyHint is True
    assert tool_dict["blender_architectural_create"].annotations.destructiveHint is False
    assert tool_dict["blender_sculta_status"].annotations.readOnlyHint is True
    assert tool_dict["blender_sculta_model_to_scene"].annotations.readOnlyHint is False
    assert tool_dict["blender_capability_status"].annotations.readOnlyHint is True
    assert tool_dict["blender_plan_task"].annotations.readOnlyHint is True


def test_tool_get_connection_status_disconnected():
    res = asyncio.run(blender_get_connection_status())
    assert "status" in res
