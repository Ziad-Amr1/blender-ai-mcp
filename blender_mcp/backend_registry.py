"""Capability registry and deterministic backend routing.

The registry is deliberately honest: only capabilities implemented in this
repository are marked ready. RevitAI Studio and DIALux AI Studio remain external
providers until an explicit, tested MCP federation adapter is configured.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class TaskDomain(str, Enum):
    GEOMETRY = "geometry"
    SCENE_EDITING = "scene_editing"
    RENDERING = "rendering"
    VISUAL_QA = "visual_qa"
    BIM_AUTHORING = "bim_authoring"
    LIGHTING_ANALYSIS = "lighting_analysis"
    ARCHITECTURAL_PLANNING = "architectural_planning"


@dataclass(frozen=True)
class Capability:
    capability_id: str
    backend: str
    domain: TaskDomain
    title: str
    status: str
    mutability: str
    requires_approval: bool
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


def _blender_mutation_status(connected: bool, python_exec_enabled: bool) -> str:
    if not connected:
        return "not_connected"
    if not python_exec_enabled:
        return "needs_local_opt_in"
    return "ready"


def build_capabilities(
    blender_status: dict[str, Any] | None,
    sculta_status: dict[str, Any] | None,
) -> list[Capability]:
    """Build a snapshot from actual local runtime probes and known integrations."""
    blender_status = blender_status or {}
    sculta_status = sculta_status or {}
    blender_connected = blender_status.get("status") == "connected"
    python_exec_enabled = blender_status.get("python_exec_enabled") is True
    mutation_status = _blender_mutation_status(blender_connected, python_exec_enabled)
    sculta_available = sculta_status.get("available") is True

    if not sculta_available:
        sculta_handoff_status = "dependency_missing"
    elif not blender_connected:
        sculta_handoff_status = "not_connected"
    elif not python_exec_enabled:
        sculta_handoff_status = "needs_local_opt_in"
    else:
        sculta_handoff_status = "ready"

    return [
        Capability(
            capability_id="blender.scene.inspect",
            backend="Blender",
            domain=TaskDomain.VISUAL_QA,
            title="Inspect the active Blender scene",
            status="ready" if blender_connected else "not_connected",
            mutability="read_only",
            requires_approval=False,
            tools=("blender_inspect_scene", "blender_scene_intelligence"),
            prerequisites=("Blender live bridge connected",),
        ),
        Capability(
            capability_id="blender.scene.validate",
            backend="Blender",
            domain=TaskDomain.VISUAL_QA,
            title="Validate scene geometry and presentation readiness",
            status="ready" if blender_connected else "not_connected",
            mutability="read_only",
            requires_approval=False,
            tools=("blender_validate_scene", "blender_visual_intelligence"),
            prerequisites=("Blender live bridge connected",),
            limitations=(
                "Scene validation does not establish architectural code compliance or structural adequacy.",
                "Visual intelligence currently inspects scene metadata; it does not interpret rendered pixels.",
            ),
        ),
        Capability(
            capability_id="blender.scene.model",
            backend="Blender",
            domain=TaskDomain.SCENE_EDITING,
            title="Create or modify Blender scene objects",
            status=mutation_status,
            mutability="write",
            requires_approval=True,
            tools=(
                "blender_architectural_create",
                "blender_create_primitive",
                "blender_transform_object",
                "blender_apply_modifier",
            ),
            prerequisites=(
                "Blender live bridge connected",
                "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host",
            ),
            limitations=("The current MCP tool surface does not yet enforce a durable approval token for every mutation.",),
        ),
        Capability(
            capability_id="blender.scene.render",
            backend="Blender",
            domain=TaskDomain.RENDERING,
            title="Stage and render the active Blender scene",
            status=mutation_status,
            mutability="write",
            requires_approval=True,
            tools=("blender_rendering_setup", "blender_render_viewport"),
            prerequisites=(
                "Blender live bridge connected",
                "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host",
            ),
            limitations=("Rendering writes an image file and may replace an existing output path.",),
        ),
        Capability(
            capability_id="sculta.geometry_to_blender",
            backend="Sculta + Blender",
            domain=TaskDomain.GEOMETRY,
            title="Generate strict procedural geometry and hand it to Blender",
            status=sculta_handoff_status,
            mutability="write",
            requires_approval=True,
            tools=("blender_sculta_status", "blender_sculta_model_to_scene"),
            prerequisites=(
                "Sculta CLI installed and discoverable via SCULTA_BIN or PATH",
                "Blender live bridge connected",
                "BLENDER_ALLOW_PYTHON_EXEC=true on the trusted local host",
            ),
            limitations=(
                "The current handoff is a temporary GLB mesh exchange, not a lossless parametric round-trip.",
                "A successful Sculta mesh check is not architectural, BIM, or structural validation.",
            ),
            provenance="sculta-pipe-strict-glb-handoff",
        ),
        Capability(
            capability_id="revit.bim_authoring",
            backend="RevitAI Studio",
            domain=TaskDomain.BIM_AUTHORING,
            title="Inspect and author native Revit BIM elements",
            status="external_provider_not_connected",
            mutability="write",
            requires_approval=True,
            tools=(),
            prerequisites=("Connect RevitAI Studio as a separate MCP provider.",),
            limitations=(
                "This Blender MCP process does not yet open or invoke the RevitAI Studio MCP server.",
                "Revit model writes belong inside the Revit add-in ExternalEvent and transaction lifecycle.",
            ),
            provenance="external-revitai-studio-provider",
        ),
        Capability(
            capability_id="dialux.lighting_analysis",
            backend="DIALux AI Studio",
            domain=TaskDomain.LIGHTING_ANALYSIS,
            title="Prepare lighting requirements, photometric proposals, and DIALux handoff",
            status="external_provider_not_connected",
            mutability="read_only_or_proposal",
            requires_approval=False,
            tools=(),
            prerequisites=("Connect DIALux AI Studio as a separate MCP provider or use its standalone tools.",),
            limitations=(
                "Its external IES calculations are limited direct-light calculations and are not native DIALux results.",
                "Native DIALux calculation automation is not established as verified in the reviewed project evidence.",
            ),
            provenance="external-dialux-ai-studio-provider",
        ),
        Capability(
            capability_id="dialux.native_calculation",
            backend="DIALux evo",
            domain=TaskDomain.LIGHTING_ANALYSIS,
            title="Run a native DIALux evo calculation and read its result",
            status="manual_handoff",
            mutability="write",
            requires_approval=True,
            tools=(),
            prerequisites=("Use the interactive DIALux workflow and return its exported native report.",),
            limitations=(
                "A supported public automation API has not been established in the reviewed DIALux project audit.",
                "The reviewed UI Automation path is version-specific and must be verified on the target installation.",
                "Do not use private reflection or undocumented internal interfaces as an integration shortcut.",
            ),
            provenance="native-dialux-report-only-after-user-export",
        ),
        Capability(
            capability_id="rhino.grasshopper.compute",
            backend="Rhino + Grasshopper",
            domain=TaskDomain.GEOMETRY,
            title="Run node-based computational design workflows",
            status="external_provider_not_connected",
            mutability="write",
            requires_approval=True,
            tools=(),
            prerequisites=("Connect a dedicated Rhino/Grasshopper MCP provider.",),
            limitations=("No Rhino/Grasshopper adapter is registered in this server.",),
        ),
        Capability(
            capability_id="agent.architectural_planning",
            backend="Architectural Agent",
            domain=TaskDomain.ARCHITECTURAL_PLANNING,
            title="Interpret a brief and produce an evaluated architectural design plan",
            status="not_implemented",
            mutability="planning",
            requires_approval=False,
            tools=(),
            prerequisites=("Implement the architectural task schema, knowledge grounding, and agent planner.",),
            limitations=(
                "This repository currently exposes modeling tools; it is not yet the full LLM orchestration or architectural reasoning service.",
            ),
        ),
    ]


def _find_capability(capabilities: list[Capability], capability_id: str) -> Capability:
    for item in capabilities:
        if item.capability_id == capability_id:
            return item
    raise KeyError(capability_id)


def plan_backend_route(
    task_domain: str,
    objective: str,
    capabilities: list[Capability],
) -> dict[str, Any]:
    """Recommend one backend without executing a tool or implying a provider is connected."""
    try:
        domain = TaskDomain(task_domain)
    except ValueError:
        return {
            "route": "blocked",
            "task_domain": task_domain,
            "execution_performed": False,
            "reason": "Unknown task domain; choose one of the declared task domains.",
            "supported_domains": [item.value for item in TaskDomain],
        }

    if not objective.strip():
        return {
            "route": "blocked",
            "task_domain": domain.value,
            "execution_performed": False,
            "reason": "A non-empty objective is required before selecting a backend.",
        }

    preferred: dict[TaskDomain, tuple[str, ...]] = {
        TaskDomain.GEOMETRY: ("sculta.geometry_to_blender", "blender.scene.model"),
        TaskDomain.SCENE_EDITING: ("blender.scene.model",),
        TaskDomain.RENDERING: ("blender.scene.render",),
        TaskDomain.VISUAL_QA: ("blender.scene.validate", "blender.scene.inspect"),
        TaskDomain.BIM_AUTHORING: ("revit.bim_authoring",),
        TaskDomain.LIGHTING_ANALYSIS: ("dialux.lighting_analysis", "dialux.native_calculation"),
        TaskDomain.ARCHITECTURAL_PLANNING: ("agent.architectural_planning",),
    }
    by_id = {item.capability_id: item for item in capabilities}
    candidates = [by_id[key] for key in preferred[domain] if key in by_id]
    ready = next((item for item in candidates if item.status == "ready"), None)

    if ready:
        return {
            "route": "execute",
            "task_domain": domain.value,
            "objective": objective.strip(),
            "selected_backend": ready.backend,
            "capability": ready.capability_id,
            "capability_status": ready.status,
            "suggested_tools": list(ready.tools),
            "requires_approval": ready.requires_approval,
            "prerequisites": list(ready.prerequisites),
            "limitations": list(ready.limitations),
            "execution_performed": False,
            "reason": "A matching capability is available. This is a route recommendation, not an execution.",
        }

    candidate = candidates[0] if candidates else None
    if domain == TaskDomain.GEOMETRY and len(candidates) > 1:
        candidate = next((item for item in candidates if item.status == "needs_local_opt_in"), candidates[-1])

    if candidate is None:
        return {
            "route": "blocked",
            "task_domain": domain.value,
            "execution_performed": False,
            "reason": "No registered capability matches this task domain.",
        }

    status_to_route = {
        "needs_local_opt_in": "ask_user",
        "manual_handoff": "ask_user",
        "external_provider_not_connected": "blocked",
        "dependency_missing": "blocked",
        "not_connected": "ask_user",
        "not_implemented": "blocked",
    }
    route = status_to_route.get(candidate.status, "blocked")
    if candidate.status == "external_provider_not_connected" and domain in {
        TaskDomain.BIM_AUTHORING,
        TaskDomain.LIGHTING_ANALYSIS,
    }:
        route = "ask_user"

    next_step = {
        "needs_local_opt_in": "Enable BLENDER_ALLOW_PYTHON_EXEC=true only on a trusted local Blender host, then re-check capabilities.",
        "manual_handoff": "Complete the documented operation in the native application and return the exported evidence.",
        "external_provider_not_connected": "Connect the named provider as a separate MCP server before requesting execution here.",
        "dependency_missing": "Install the optional backend separately and configure its executable path.",
        "not_connected": "Start the local application bridge, then re-check capabilities.",
        "not_implemented": "This capability needs an architectural planner and knowledge layer before it can be routed.",
    }.get(candidate.status, "Review the capability requirements before proceeding.")

    return {
        "route": route,
        "task_domain": domain.value,
        "objective": objective.strip(),
        "selected_backend": candidate.backend,
        "capability": candidate.capability_id,
        "capability_status": candidate.status,
        "suggested_tools": list(candidate.tools),
        "requires_approval": candidate.requires_approval,
        "prerequisites": list(candidate.prerequisites),
        "limitations": list(candidate.limitations),
        "next_step": next_step,
        "execution_performed": False,
        "reason": (
            f"The selected capability is not directly executable from this process "
            f"(status: {candidate.status})."
        ),
    }
