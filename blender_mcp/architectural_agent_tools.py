"""MCP tools for architectural task planning, evidence checks, and workflow state."""
import json
from typing import Annotated, Any, Dict, List, Literal

from mcp.types import ToolAnnotations
from pydantic import Field

from .architectural_planner import build_architectural_plan
from .architectural_qa import validate_architecture
from .architectural_schema import ArchitecturalBrief
from .alternative_evaluator import compare_design_alternatives
from .workflow_store import WorkflowStore


def register_architectural_agent_tools(mcp, blender_client) -> None:
    store = WorkflowStore()

    @mcp.tool(
        name="blender_plan_architectural_task",
        description=(
            "Validate a normalized architectural brief, create a staged Blender task plan, and persist its workflow checkpoint. "
            "The agent should first translate the user's natural-language request into the documented JSON schema. "
            "This tool plans only; it does not create or modify scene objects."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_plan_architectural_task(
        brief_json: Annotated[
            str,
            Field(description=(
                "JSON object with project_name, building_type, units, site_area_m2 or site_dimensions_m, users, "
                "spaces[{space_id,name,area_m2,min_width_m,min_length_m,level,users}], "
                "adjacencies[{space_a,space_b,relationship}], circulation[{origin,destination,min_clear_width_m,accessible,route_type}], "
                "constraints, design_intent, orientation, and existing_scene."
            ), min_length=2, max_length=100000),
        ],
    ) -> Dict[str, Any]:
        try:
            payload = json.loads(brief_json)
            brief = ArchitecturalBrief.from_dict(payload)
            plan = build_architectural_plan(payload)
            workflow = store.create(brief.to_dict(), plan)
            return {
                "success": True,
                "task_id": workflow["task_id"],
                "status": workflow["status"],
                "plan": plan,
                "workflow_checkpoint": {
                    "status": workflow["status"],
                    "next_action": workflow["next_action"],
                    "persisted": True,
                },
                "workflow_storage": "BLENDER_WORKFLOW_DIR or ~/.blender-ai-mcp/workflows",
            }
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            return {"success": False, "error": f"Architectural brief validation failed: {exc}"}


    @mcp.tool(
        name="blender_compare_design_alternatives",
        description=(
            "Compare two or more proposed architectural alternatives using explicitly supplied numeric metrics, "
            "weights, maximize/minimize directions, or target/tolerance criteria. Missing metrics are not guessed. "
            "This tool ranks supplied measurements only; it does not judge aesthetics, code compliance, structure, or context."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_compare_design_alternatives(
        comparison_json: Annotated[
            str,
            Field(description=(
                "JSON object with criteria[{metric,direction,weight,target,tolerance}] and alternatives"
                "[{alternative_id,name,metrics,notes}]. Direction is maximize, minimize, or target. "
                "Target criteria require target and tolerance."
            ), min_length=2, max_length=100000),
        ],
    ) -> Dict[str, Any]:
        try:
            return compare_design_alternatives(json.loads(comparison_json))
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            return {"success": False, "error": f"Alternative comparison failed: {exc}"}

    @mcp.tool(
        name="blender_validate_architecture",
        description=(
            "Run read-only architectural checks against the current Blender scene. "
            "Checks required tagged spaces, tagged floor areas, tagged circulation widths, and reports adjacency center-distance proxies. "
            "Requires ai_space_id metadata on space objects and ai_role=space_floor for floor-area checks."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_validate_architecture(
        brief_json: Annotated[
            str,
            Field(description="The same normalized architectural brief JSON used by blender_plan_architectural_task.", min_length=2, max_length=100000),
        ],
    ) -> Dict[str, Any]:
        try:
            payload = json.loads(brief_json)
            ArchitecturalBrief.from_dict(payload)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            return {"success": False, "error": f"Architectural brief validation failed: {exc}"}
        scene = blender_client.inspect_scene()
        if "objects" not in scene:
            return {"success": False, "error": scene.get("error", "Unable to inspect the active Blender scene.")}
        return validate_architecture(payload, scene)

    @mcp.tool(
        name="blender_get_workflow_checkpoint",
        description="Retrieve a persisted architectural task brief, staged plan, progress, decisions, constraints, blockers, and recent history.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_get_workflow_checkpoint(
        task_id: Annotated[str, Field(description="Task ID returned by blender_plan_architectural_task.", min_length=1, max_length=64)],
    ) -> Dict[str, Any]:
        try:
            return {"success": True, "workflow": store.get(task_id)}
        except (KeyError, ValueError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool(
        name="blender_update_workflow_checkpoint",
        description="Persist progress for an architectural task. This is workflow tracking only and does not request or enforce additional user approval.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_update_workflow_checkpoint(
        task_id: Annotated[str, Field(description="Task ID returned by blender_plan_architectural_task.", min_length=1, max_length=64)],
        status: Annotated[Literal["planned", "in_progress", "blocked", "completed"] | None, Field(description="Optional workflow status.")] = None,
        completed_steps: Annotated[List[str] | None, Field(description="Completed plan step IDs.")] = None,
        decisions: Annotated[List[str] | None, Field(description="Decisions made while completing the task.")] = None,
        constraints: Annotated[List[str] | None, Field(description="Constraints that should remain in context.")] = None,
        blockers: Annotated[List[str] | None, Field(description="Current blockers or unresolved issues.")] = None,
        next_action: Annotated[str | None, Field(description="Next action or null-equivalent empty string.")] = None,
        summary: Annotated[str | None, Field(description="Short checkpoint history note.")] = None,
    ) -> Dict[str, Any]:
        try:
            record = store.update(
                task_id,
                status=status,
                completed_steps=completed_steps,
                decisions=decisions,
                constraints=constraints,
                blockers=blockers,
                next_action=next_action,
                summary=summary,
            )
            return {
                "success": True,
                "task_id": task_id,
                "status": record["status"],
                "completed_steps": record["completed_steps"],
                "blockers": record["blockers"],
                "next_action": record["next_action"],
            }
        except (KeyError, ValueError) as exc:
            return {"success": False, "error": str(exc)}
