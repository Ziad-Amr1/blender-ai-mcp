"""Read-only MCP tools for backend capability discovery and route planning."""
from typing import Annotated, Any, Dict, Literal

from mcp.types import ToolAnnotations
from pydantic import Field

from .backend_registry import build_capabilities, plan_backend_route
from .sculta_client import ScultaClient


def register_backend_tools(mcp, blender_client) -> None:
    """Register dynamic capability discovery without enabling hidden execution paths."""
    sculta = ScultaClient()

    def snapshot() -> tuple[dict[str, Any], dict[str, Any], list]:
        blender_status = blender_client.get_status()
        sculta_status = sculta.get_status()
        capabilities = build_capabilities(blender_status, sculta_status)
        return blender_status, sculta_status, capabilities

    @mcp.tool(
        name="blender_backend_status",
        description=(
            "List the real runtime status of Blender and Sculta plus the integration status of "
            "the separate RevitAI Studio, DIALux AI Studio, and Rhino/Grasshopper backends. "
            "Does not connect, launch, install, or mutate anything."
        ),
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    async def blender_backend_status() -> Dict[str, Any]:
        blender_status, sculta_status, capabilities = snapshot()
        return {
            "runtime": {
                "blender": blender_status,
                "sculta": sculta_status,
            },
            "capabilities": [item.to_dict() for item in capabilities],
            "external_provider_connections": {
                "revit_ai_studio": "not_connected_to_this_mcp_server",
                "dialux_ai_studio": "not_connected_to_this_mcp_server",
                "rhino_grasshopper": "not_connected_to_this_mcp_server",
            },
            "read_only": True,
        }

    @mcp.tool(
        name="blender_plan_backend_route",
        description=(
            "Recommend which registered backend should handle a task domain: geometry, scene editing, "
            "rendering, visual QA, BIM authoring, lighting analysis, or architectural planning. "
            "This tool only plans; execution is always a separate step."
        ),
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    async def blender_plan_backend_route(
        task_domain: Annotated[
            Literal[
                "geometry",
                "scene_editing",
                "rendering",
                "visual_qa",
                "bim_authoring",
                "lighting_analysis",
                "architectural_planning",
            ],
            Field(description="Declared task domain; this is not free-form natural-language classification."),
        ],
        objective: Annotated[
            str,
            Field(description="Short description of the requested outcome.", min_length=1, max_length=1000),
        ],
    ) -> Dict[str, Any]:
        blender_status, sculta_status, capabilities = snapshot()
        return plan_backend_route(task_domain, objective, capabilities)
