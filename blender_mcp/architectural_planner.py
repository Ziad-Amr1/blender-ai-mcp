"""Deterministic architectural task planning over the normalized brief schema."""
from __future__ import annotations

from typing import Any

from .architectural_schema import ArchitecturalBrief


def build_architectural_plan(brief_data: dict[str, Any]) -> dict[str, Any]:
    """Build a staged plan. This function never executes Blender operations."""
    brief = ArchitecturalBrief.from_dict(brief_data)
    completeness = brief.completeness()
    steps = [
        {
            "step_id": "inspect_scene",
            "stage": "discovery",
            "objective": "Inspect the current Blender scene and identify existing objects that must be preserved or edited.",
            "tool": "blender_scene_intelligence",
            "execution": "agent_tool_call",
        },
        {
            "step_id": "confirm_brief",
            "stage": "requirements",
            "objective": "Review the normalized project, site, building levels, users, spaces, adjacency, circulation, measurable requirements, and design intent data.",
            "tool": None,
            "execution": "agent_reasoning",
        },
    ]
    if completeness["missing_information"]:
        steps.append({
            "step_id": "resolve_missing_requirements",
            "stage": "requirements",
            "objective": "Resolve missing information before generating geometry; do not invent dimensions or code requirements.",
            "tool": None,
            "execution": "agent_reasoning",
            "missing_information": completeness["missing_information"],
        })
    else:
        steps.extend([
            {
                "step_id": "develop_design_alternatives",
                "stage": "design_exploration",
                "objective": "Develop at least two distinct, brief-compliant design alternatives. State assumptions and calculate the same explicit metrics for every alternative; do not invent measurements.",
                "tool": None,
                "execution": "agent_reasoning",
                "expected_alternatives": 2,
            },
            {
                "step_id": "compare_design_alternatives",
                "stage": "design_evaluation",
                "objective": "Rank alternatives using explicit metrics, criterion directions, target tolerances, weights, and measured or clearly identified estimated values.",
                "tool": "blender_compare_design_alternatives",
                "execution": "agent_tool_call",
                "required_evidence": ["criteria", "metric values", "weights", "missing-data report"],
            },
            {
                "step_id": "select_design_direction",
                "stage": "design_decision",
                "objective": "Select a direction using the numeric comparison plus qualitative architectural reasoning; document trade-offs and uncertainty.",
                "tool": None,
                "execution": "agent_reasoning",
            },
            {
                "step_id": "create_architectural_geometry",
                "stage": "modeling",
                "objective": "Decompose the brief into named, parameterized Blender elements and create them with the architectural modeling tools.",
                "tool": "blender_architectural_create",
                "additional_tools": ["blender_procedural_array", "blender_geometry_nodes_array"],
                "execution": "agent_tool_calls",
                "space_ids": [space.space_id for space in brief.spaces],
            },
            {
                "step_id": "evaluate_architecture",
                "stage": "architectural_qa",
                "objective": "Compare tagged scene elements with required spaces, dimensions, adjacency, circulation, and project constraints.",
                "tool": "blender_validate_architecture",
                "execution": "agent_tool_call",
            },
        ])
    steps.extend([
        {
            "step_id": "validate_geometry",
            "stage": "geometry_qa",
            "objective": "Check mesh topology, zero-area faces, materials, scale, camera, and lighting.",
            "tool": "blender_validate_scene",
            "execution": "agent_tool_call",
        },
        {
            "step_id": "visual_readiness",
            "stage": "visual_qa",
            "objective": "Check camera, lights, visible geometry, materials, and rendering setup; inspect the returned preview image when the host exposes it.",
            "tool": "blender_visual_intelligence",
            "execution": "agent_tool_call",
            "limitations": ["Current visual QA is scene-metadata based; it does not independently interpret rendered pixels."],
        },
        {
            "step_id": "render_preview",
            "stage": "presentation",
            "objective": "Create a preview render after geometry and QA are complete.",
            "tool": "blender_render_viewport",
            "execution": "agent_tool_call",
        },
    ])
    return {
        "project_name": brief.project_name,
        "building_type": brief.building_type,
        "brief": brief.to_dict(),
        "completeness": completeness,
        "status": "ready_to_model" if completeness["complete"] else "needs_requirements",
        "steps": steps,
        "execution_performed": False,
        "notes": [
            "The plan is deterministic and does not execute tools.",
            "The host AI agent is responsible for interpreting the user's natural-language request and filling this structured brief.",
            "Do not claim structural, code, or regulatory compliance from mesh validation.",
        ],
    }
