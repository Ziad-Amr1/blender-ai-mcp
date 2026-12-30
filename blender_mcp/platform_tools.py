"""Native platform MCP tools for structured operations, geometry, QA, collision, recovery, and diagnostics.

All tools in this module work natively with BLENDER_ALLOW_PYTHON_EXEC=false
via the hardened POST /operate bridge endpoint.
"""

from __future__ import annotations

from typing import Annotated, Any, Dict, List, Optional
from mcp.types import ToolAnnotations
from pydantic import Field

from .cli import run_doctor
from .operations.registry import get_default_registry


def register_platform_tools(mcp, client) -> None:
    @mcp.tool(
        name="blender_list_operations",
        description=(
            "List all approved native structured Blender operations supported by the bridge "
            "without enabling arbitrary Python execution (BLENDER_ALLOW_PYTHON_EXEC=false)."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_list_operations(
        category: Annotated[
            Optional[str],
            Field(description="Optional category filter: object, geometry, material, render, scene, qa, recovery, io."),
        ] = None,
    ) -> Dict[str, Any]:
        ops = get_default_registry().list_operations(category=category)
        return {"success": True, "count": len(ops), "operations": ops}

    @mcp.tool(
        name="blender_execute_operation",
        description=(
            "Execute any approved native structured Blender operation by name via POST /operate. "
            "Works safely with BLENDER_ALLOW_PYTHON_EXEC=false and returns structured timing, "
            "warnings, error codes, and main-thread verification."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_execute_operation(
        operation: Annotated[str, Field(description="Registered structured operation identifier (e.g. 'object.duplicate', 'object.parent', 'geometry.create_mesh').")],
        params: Annotated[Dict[str, Any], Field(description="JSON object of validated operation parameters.")] = {},
    ) -> Dict[str, Any]:
        return client.operate(operation, params)

    @mcp.tool(
        name="blender_boolean_operation",
        description=(
            "Execute a native Blender Boolean CSG operation (UNION, DIFFERENCE, INTERSECT) "
            "between two MESH objects with non-manifold pre-checks and optional modifier application. "
            "Works with BLENDER_ALLOW_PYTHON_EXEC=false."
        ),
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False),
    )
    async def blender_boolean_operation(
        target: Annotated[str, Field(description="Name of the target MESH object to modify.")],
        cutter: Annotated[str, Field(description="Name of the cutter/operand MESH object.")],
        operation: Annotated[str, Field(description="Boolean mode: 'UNION', 'DIFFERENCE', or 'INTERSECT'.")] = "DIFFERENCE",
        solver: Annotated[str, Field(description="Blender Boolean solver: 'EXACT' or 'FAST'.")] = "EXACT",
        apply: Annotated[bool, Field(description="Whether to apply the Boolean modifier immediately.")] = True,
        remove_cutter: Annotated[bool, Field(description="Whether to delete the cutter object after applying.")] = False,
    ) -> Dict[str, Any]:
        return client.operate(
            "geometry.boolean",
            {
                "target": target,
                "cutter": cutter,
                "operation": operation,
                "solver": solver,
                "apply": apply,
                "remove_cutter": remove_cutter,
            },
        )

    @mcp.tool(
        name="blender_tag_semantic",
        description="Attach stable semantic metadata custom properties to a Blender object (e.g., role, component, level, space_id).",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_tag_semantic(
        name: Annotated[str, Field(description="Target Blender object name.")],
        tags: Annotated[Dict[str, Any], Field(description="Key-value dictionary of string/number/boolean custom properties.")],
    ) -> Dict[str, Any]:
        return client.operate("geometry.tag_semantic", {"name": name, "tags": tags})

    @mcp.tool(
        name="blender_classify_faces",
        description="Classify a MESH object's faces into semantic orientation groups (top, bottom, vertical, sloped) by world-space normal.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_classify_faces(
        name: Annotated[str, Field(description="Target MESH object name.")],
        z_threshold: Annotated[float, Field(description="Normal Z threshold separating horizontal vs sloped faces (0.1 to 0.999).")] = 0.7,
    ) -> Dict[str, Any]:
        return client.operate("geometry.classify_faces", {"name": name, "z_threshold": z_threshold})

    @mcp.tool(
        name="blender_filtered_scene_inspect",
        description=(
            "Inspect the active Blender scene with structured filters (name, object type, collection, "
            "semantic role, spatial bounding box) and configurable detail level ('summary' or 'full')."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_filtered_scene_inspect(
        name_filter: Annotated[str, Field(description="Case-insensitive substring match against object names.")] = "",
        object_type: Annotated[str, Field(description="Blender object type filter (e.g. 'MESH', 'CAMERA', 'LIGHT').")] = "",
        collection: Annotated[str, Field(description="Exact collection name filter.")] = "",
        semantic_role: Annotated[str, Field(description="Filter by 'blender_ai_role' custom property.")] = "",
        spatial_bounds: Annotated[
            Optional[Dict[str, List[float]]],
            Field(description="Optional world AABB filter {'min': [x,y,z], 'max': [x,y,z]}."),
        ] = None,
        detail_level: Annotated[str, Field(description="Response verbosity: 'summary' or 'full'.")] = "full",
    ) -> Dict[str, Any]:
        return client.operate(
            "scene.inspect",
            {
                "name_filter": name_filter,
                "object_type": object_type,
                "collection": collection,
                "semantic_role": semantic_role,
                "spatial_bounds": spatial_bounds,
                "detail_level": detail_level,
            },
        )

    @mcp.tool(
        name="blender_validate_geometry",
        description=(
            "Run read-only bmesh geometry integrity checks: non-manifold edges, open boundaries, "
            "zero-area faces, degenerate edges, coincident vertices, connected components, and negative scale."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_validate_geometry(
        names: Annotated[Optional[List[str]], Field(description="Optional list of MESH object names to check; defaults to all meshes.")] = None,
        area_epsilon: Annotated[float, Field(description="Minimum valid polygon area threshold in m^2.")] = 1e-8,
        duplicate_tolerance: Annotated[float, Field(description="Coincident vertex distance tolerance in meters.")] = 1e-5,
    ) -> Dict[str, Any]:
        return client.operate(
            "geometry.validate",
            {"names": names, "area_epsilon": area_epsilon, "duplicate_tolerance": duplicate_tolerance},
        )

    @mcp.tool(
        name="blender_check_collisions",
        description=(
            "Run read-only broad-phase AABB and narrow-phase BVHTree mesh collision and clearance checks. "
            "Clearly distinguishes confirmed_intersection, bbox_overlap_only, clearance_violation, near_contact, and not_evaluable."
        ),
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_check_collisions(
        names: Annotated[Optional[List[str]], Field(description="Optional list of MESH object names to check; defaults to all meshes.")] = None,
        min_clearance_m: Annotated[float, Field(description="Minimum required clearance distance in meters (0 disables clearance check).")] = 0.0,
        near_contact_m: Annotated[float, Field(description="Near-contact reporting threshold in meters.")] = 0.01,
    ) -> Dict[str, Any]:
        return client.operate(
            "scene.check_collisions",
            {"names": names, "min_clearance_m": min_clearance_m, "near_contact_m": near_contact_m},
        )

    @mcp.tool(
        name="blender_snapshot_create",
        description="Capture a named scene state checkpoint (transforms, visibility, custom properties, and optional temporary .blend backup for full rollback).",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_snapshot_create(
        label: Annotated[str, Field(description="Human-readable label for this checkpoint.")] = "checkpoint",
        include_blend_backup: Annotated[bool, Field(description="If True, saves a temporary .blend copy enabling full geometry rollback.")] = False,
        object_names: Annotated[Optional[List[str]], Field(description="Optional subset of object names to track in scoped mode.")] = None,
    ) -> Dict[str, Any]:
        return client.operate(
            "snapshot.create",
            {"label": label, "include_blend_backup": include_blend_backup, "object_names": object_names},
        )

    @mcp.tool(
        name="blender_snapshot_list",
        description="List captured scene checkpoints and recent structured operation execution history.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_snapshot_list() -> Dict[str, Any]:
        return client.operate("snapshot.list", {})

    @mcp.tool(
        name="blender_snapshot_diff",
        description="Compare current Blender scene objects and transforms against a previously captured snapshot.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_snapshot_diff(
        snapshot_id: Annotated[str, Field(description="Snapshot ID returned by blender_snapshot_create.")],
    ) -> Dict[str, Any]:
        return client.operate("snapshot.diff", {"snapshot_id": snapshot_id})

    @mcp.tool(
        name="blender_snapshot_restore",
        description="Restore scene transforms/properties (or reload temporary .blend backup) to a previously captured checkpoint.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False),
    )
    async def blender_snapshot_restore(
        snapshot_id: Annotated[str, Field(description="Snapshot ID returned by blender_snapshot_create.")],
    ) -> Dict[str, Any]:
        return client.operate("snapshot.restore", {"snapshot_id": snapshot_id})

    @mcp.tool(
        name="blender_doctor",
        description="Run cross-platform diagnostics checking OS, Python, Blender discovery, bridge connectivity, auth policy, and storage permissions.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_doctor() -> Dict[str, Any]:
        return run_doctor(bridge_url=client.bridge_url, auth_token=client.auth_token)
