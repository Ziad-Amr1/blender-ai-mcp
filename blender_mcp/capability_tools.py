"""Read-only MCP tools for Blender-local capability discovery and task planning."""
from typing import Annotated, Any, Dict, Literal

from mcp.types import ToolAnnotations
from pydantic import Field

from .capability_registry import build_capabilities, plan_task
from .sculta_client import ScultaClient


TaskDomainName = Literal[
    "scene_inspection",
    "geometry",
    "architectural_modeling",
    "procedural_design",
    "scene_editing",
    "materials",
    "lighting_setup",
    "rendering",
    "visual_qa",
    "architectural_planning",
    "architectural_qa",
]


def register_capability_tools(mcp, blender_client) -> None:
    """Register a local capability snapshot and a deterministic task planner."""
    sculta = ScultaClient()

    def snapshot() -> tuple[dict[str, Any], dict[str, Any], list]:
        blender_status = blender_client.get_status()
        sculta_status = sculta.get_status()
        return blender_status, sculta_status, build_capabilities(blender_status, sculta_status)

    @mcp.tool(
        name="blender_capability_status",
        description=(
            "Report implemented Blender-local capabilities, Blender bridge readiness, and the optional "
            "Sculta geometry CLI status. This tool does not launch or connect other desktop applications."
        ),
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    async def blender_capability_status() -> Dict[str, Any]:
        blender_status, sculta_status, capabilities = snapshot()
        return {
            "runtime": {"blender": blender_status, "sculta": sculta_status},
            "capabilities": [item.to_dict() for item in capabilities],
            "read_only": True,
        }

    @mcp.tool(
        name="blender_plan_task",
        description=(
            "Recommend an implemented local capability for a declared Blender task domain. "
            "The planner does not launch another application or execute tools; "
            "the agent invokes the returned suggested_tools as the next task step."
        ),
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    async def blender_plan_task(
        task_domain: Annotated[TaskDomainName, Field(description="Declared Blender task domain.")],
        objective: Annotated[
            str,
            Field(description="Short description of the requested outcome.", min_length=1, max_length=1000),
        ],
    ) -> Dict[str, Any]:
        _blender_status, _sculta_status, capabilities = snapshot()
        return plan_task(task_domain, objective, capabilities)
