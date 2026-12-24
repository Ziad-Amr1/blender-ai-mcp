"""Blender-local capability registry and deterministic task planning.

The registry describes capabilities implemented in this repository and the
optional Sculta geometry handoff. It never models or launches other desktop
applications. Planning is descriptive only; the agent invokes the suggested
MCP tools as separate actions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class TaskDomain(str, Enum):
    SCENE_INSPECTION = "scene_inspection"
    GEOMETRY = "geometry"
    ARCHITECTURAL_MODELING = "architectural_modeling"
    PROCEDURAL_DESIGN = "procedural_design"
    SCENE_EDITING = "scene_editing"
    MATERIALS = "materials"
    LIGHTING_SETUP = "lighting_setup"
    RENDERING = "rendering"
    VISUAL_QA = "visual_qa"
    ARCHITECTURAL_PLANNING = "architectural_planning"
    ARCHITECTURAL_QA = "architectural_qa"


@dataclass(frozen=True)
class Capability:
    capability_id: str
    domain: TaskDomain
    executor: str
    title: str
    status: str
    mutability: str
    tools: tuple[str, ...] = ()
    prerequisites: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    provenance: str | None = None

    def to_dict(self) -> dict[str, Any]:
        item = asdict(self)
        item["domain"] = self.domain.value
        item["tools"] = list(self.tools)
        item["prerequisites"] = list(self.prerequisites)
        item["limitations"] = list(self.limitations)
        return item


def _mutation_status(connected: bool, python_exec_enabled: bool) -> str:
    if not connected:
        return "bridge_disconnected"
    if not python_exec_enabled:
        return "python_execution_disabled"
    return "ready"


def build_capabilities(
    blender_status: dict[str, Any] | None,
    sculta_status: dict[str, Any] | None = None,
) -> list[Capability]:
    """Create a capability snapshot from current local runtime status."""
    blender_status = blender_status or {}
    sculta_status = sculta_status or {}
    connected = blender_status.get("status") == "connected"
    python_exec_enabled = blender_status.get("python_exec_enabled") is True
    read_status = "ready" if connected else "bridge_disconnected"
    write_status = _mutation_status(connected, python_exec_enabled)
    sculta_available = sculta_status.get("available") is True

    if not sculta_available:
        sculta_status_value = "dependency_missing"
    elif not connected:
        sculta_status_value = "bridge_disconnected"
    elif not python_exec_enabled:
        sculta_status_value = "python_execution_disabled"
    else:
        sculta_status_value = "ready"

    return [
        Capability(
            capability_id="blender.scene.inspect",
            domain=TaskDomain.SCENE_INSPECTION,
            executor="Blender",
            title="Inspect the active scene",
            status=read_status,
            mutability="read_only",
            tools=("blender_get_connection_status", "blender_inspect_scene", "blender_query_objects", "blender_scene_intelligence"),
            prerequisites=("Blender live bridge connected",),
        ),
        Capability(
            capability_id="blender.geometry.create",
            domain=TaskDomain.GEOMETRY,
            executor="Blender",
            title="Create and edit scene geometry",
            status=write_status,
            mutability="write",
            tools=("blender_create_primitive", "blender_architectural_create", "blender_transform_object", "blender_apply_modifier"),
            prerequisites=("Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
        ),
        Capability(
            capability_id="sculta.geometry_to_blender",
            domain=TaskDomain.GEOMETRY,
            executor="Sculta → Blender",
            title="Generate strict procedural geometry and import it into Blender",
            status=sculta_status_value,
            mutability="write",
            tools=("blender_sculta_status", "blender_sculta_model_to_scene"),
            prerequisites=("Optional Sculta CLI installed", "Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
            limitations=(
                "The handoff is a temporary GLB mesh exchange, not a lossless parametric round-trip.",
                "Mesh checks do not establish architectural, structural, or code compliance.",
            ),
            provenance="sculta-pipe-strict-glb-handoff",
        ),
        Capability(
            capability_id="blender.architectural_modeling",
            domain=TaskDomain.ARCHITECTURAL_MODELING,
            executor="Blender",
            title="Create architectural block-out elements",
            status=write_status,
            mutability="write",
            tools=("blender_architectural_create",),
            prerequisites=("Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
            limitations=("The current tool creates block-out geometry, not a complete BIM model.",),
        ),
        Capability(
            capability_id="blender.procedural_design",
            domain=TaskDomain.PROCEDURAL_DESIGN,
            executor="Blender",
            title="Create procedural arrays and repeated geometry",
            status=write_status,
            mutability="write",
            tools=("blender_procedural_array", "blender_geometry_nodes_array"),
            prerequisites=("Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
        ),
        Capability(
            capability_id="blender.scene.edit",
            domain=TaskDomain.SCENE_EDITING,
            executor="Blender",
            title="Transform, select, modify, import, and organize scene objects",
            status=write_status,
            mutability="write",
            tools=("blender_select_objects", "blender_transform_object", "blender_apply_modifier", "blender_import_model", "blender_delete_objects"),
            prerequisites=("Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
        ),
        Capability(
            capability_id="blender.materials",
            domain=TaskDomain.MATERIALS,
            executor="Blender",
            title="Create and configure PBR materials",
            status=write_status,
            mutability="write",
            tools=("blender_create_material",),
            prerequisites=("Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
        ),
        Capability(
            capability_id="blender.lighting_setup",
            domain=TaskDomain.LIGHTING_SETUP,
            executor="Blender",
            title="Stage cameras and scene lights",
            status=write_status,
            mutability="write",
            tools=("blender_setup_camera_light", "blender_rendering_setup"),
            prerequisites=("Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
            limitations=("Scene light setup is not a photometric or standards-compliance calculation.",),
        ),
        Capability(
            capability_id="blender.rendering",
            domain=TaskDomain.RENDERING,
            executor="Blender",
            title="Configure and render the active scene",
            status=write_status,
            mutability="write",
            tools=("blender_rendering_setup", "blender_render_viewport"),
            prerequisites=("Blender live bridge connected", "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host"),
        ),
        Capability(
            capability_id="blender.visual_qa",
            domain=TaskDomain.VISUAL_QA,
            executor="Blender",
            title="Inspect scene readiness and validate geometry",
            status=read_status,
            mutability="read_only",
            tools=("blender_visual_intelligence", "blender_validate_scene"),
            prerequisites=("Blender live bridge connected",),
            limitations=(
                "Visual intelligence currently evaluates scene metadata; it does not interpret rendered pixels.",
                "Validation reports detected issues but does not silently repair geometry.",
            ),
        ),
        Capability(
            capability_id="blender.architectural_qa",
            domain=TaskDomain.ARCHITECTURAL_QA,
            executor="Blender",
            title="Evaluate architectural brief requirements against tagged scene evidence",
            status=read_status,
            mutability="read_only",
            tools=("blender_validate_architecture", "blender_validate_scene"),
            prerequisites=("Blender live bridge connected", "Semantic ai_* tags on authored scene objects"),
            limitations=(
                "Checks only the spaces, floor areas, and circulation widths represented by explicit metadata.",
                "Adjacency is reported as a center-distance proxy, not a functional or code-compliance decision.",
            ),
        ),
        Capability(
            capability_id="agent.architectural_planning",
            domain=TaskDomain.ARCHITECTURAL_PLANNING,
            executor="Blender AI Agent",
            title="Validate a structured brief and create a staged architectural workflow",
            status="ready",
            mutability="planning",
            tools=("blender_plan_architectural_task", "blender_compare_design_alternatives", "blender_get_workflow_checkpoint", "blender_update_workflow_checkpoint"),
            limitations=(
                "The planner validates structured requirements and creates a task sequence; it does not independently design or rank architectural alternatives.",
                "Natural-language interpretation is performed by the host AI agent before the structured brief is submitted.",
            ),
        ),
    ]


_DOMAIN_PREFERENCES: dict[TaskDomain, tuple[str, ...]] = {
    TaskDomain.SCENE_INSPECTION: ("blender.scene.inspect",),
    TaskDomain.GEOMETRY: ("sculta.geometry_to_blender", "blender.geometry.create"),
    TaskDomain.ARCHITECTURAL_MODELING: ("blender.architectural_modeling", "blender.geometry.create"),
    TaskDomain.PROCEDURAL_DESIGN: ("blender.procedural_design", "blender.geometry.create"),
    TaskDomain.SCENE_EDITING: ("blender.scene.edit",),
    TaskDomain.MATERIALS: ("blender.materials",),
    TaskDomain.LIGHTING_SETUP: ("blender.lighting_setup",),
    TaskDomain.RENDERING: ("blender.rendering",),
    TaskDomain.VISUAL_QA: ("blender.visual_qa", "blender.scene.inspect"),
    TaskDomain.ARCHITECTURAL_PLANNING: ("agent.architectural_planning",),
    TaskDomain.ARCHITECTURAL_QA: ("blender.architectural_qa",),
}


def plan_task(task_domain: str, objective: str, capabilities: list[Capability]) -> dict[str, Any]:
    """Recommend a local capability without executing a tool or creating approval gates."""
    try:
        domain = TaskDomain(task_domain)
    except ValueError:
        return {
            "route": "blocked",
            "task_domain": task_domain,
            "execution_performed": False,
            "reason": "Unknown task domain.",
            "supported_domains": [item.value for item in TaskDomain],
        }

    objective = objective.strip()
    if not objective:
        return {
            "route": "blocked",
            "task_domain": domain.value,
            "execution_performed": False,
            "reason": "A non-empty objective is required.",
        }

    by_id = {item.capability_id: item for item in capabilities}
    candidates = [by_id[key] for key in _DOMAIN_PREFERENCES[domain] if key in by_id]
    selected = next((item for item in candidates if item.status == "ready"), None)
    if selected is None and candidates:
        selected = next((item for item in candidates if item.executor == "Blender"), candidates[0])

    if selected is None:
        return {
            "route": "blocked",
            "task_domain": domain.value,
            "execution_performed": False,
            "reason": "No local capability is registered for this task.",
        }

    if selected.status == "ready":
        route = "ready"
        next_step = "Invoke the suggested Blender MCP tool for this task."
    elif selected.status in {"bridge_disconnected", "python_execution_disabled"}:
        route = "configure"
        next_step = (
            "Start the local Blender bridge."
            if selected.status == "bridge_disconnected"
            else "Enable BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local Blender host."
        )
    elif selected.status == "not_implemented":
        route = "not_implemented"
        next_step = "Implement the missing architectural planning capability before routing this task."
    else:
        route = "configure"
        next_step = "Install or configure the optional local geometry dependency, or use the Blender-native fallback."

    return {
        "route": route,
        "task_domain": domain.value,
        "objective": objective,
        "selected_executor": selected.executor,
        "capability": selected.capability_id,
        "capability_status": selected.status,
        "suggested_tools": list(selected.tools),
        "prerequisites": list(selected.prerequisites),
        "limitations": list(selected.limitations),
        "next_step": next_step,
        "execution_performed": False,
        "reason": "This is a local capability recommendation; the agent performs execution with the suggested MCP tool.",
    }
