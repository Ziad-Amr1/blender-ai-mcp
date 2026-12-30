"""Architectural intelligence and parametric modeling tools for Blender AI MCP.

These tools run through the maintained BlenderClient. Scene mutations still
require explicit BLENDER_ALLOW_PYTHON_EXEC=true on the trusted Blender host.
"""
import json
import math
from typing import Annotated, Any, Dict, List
from pydantic import Field
from mcp.types import ToolAnnotations


def register_agent_tools(mcp, client):
    def execute(code: str) -> Dict[str, Any]:
        return client.execute_python(code)

    @mcp.tool(
        name="blender_scene_intelligence",
        description="Inspect collections, object hierarchy, world bounds, dimensions, modifiers, materials, mesh statistics, cameras and lights.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_scene_intelligence() -> Dict[str, Any]:
        snapshot = client.inspect_scene()
        if "objects" not in snapshot:
            return {"success": False, "error": snapshot.get("error", "Scene inspection failed")}
        status = client.get_status()
        objects = snapshot["objects"]
        return {
            "success": True,
            "scene": snapshot.get("filepath"),
            "blender_version": snapshot.get("blender_version"),
            "active_object": snapshot.get("active_object"),
            "object_count": len(objects),
            "mesh_count": sum(1 for obj in objects if obj.get("type") == "MESH"),
            "camera_count": sum(1 for obj in objects if obj.get("type") == "CAMERA"),
            "light_count": sum(1 for obj in objects if obj.get("type") == "LIGHT"),
            "objects": objects,
            "bridge_thread_check": status.get("is_main_thread"),
            "read_only": True,
        }
    @mcp.tool(
        name="blender_architectural_create",
        description="Create parametric architectural geometry: wall, floor, column, beam, roof slab, ramp, stairs, facade fins, window/door frame assemblies, railing, or furniture. Dimensions and location are meters. Window/door assemblies are separate frame/glazing meshes; they do not cut openings in a host wall. Supply space_id and level metadata when the element belongs to a programmed space.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_architectural_create(
        element: Annotated[str, Field(description="One of: wall, floor, column, beam, roof, ramp, stairs, facade_fins, window_assembly, door_assembly, railing, furniture.")],
        name: Annotated[str, Field(description="Unique object name.")],
        dimensions: Annotated[List[float], Field(description="Three positive dimensions [width, depth, height] in meters.")],
        location: Annotated[List[float], Field(description="World-space origin [x, y, z] in meters.")]=[0.0, 0.0, 0.0],
        thickness: Annotated[float, Field(description="Wall/slab thickness or fin depth in meters.", gt=0.01, le=2.0)]=0.2,
        count: Annotated[int, Field(description="Number of repeated fins, stair treads, or railing balusters.", ge=1, le=200)]=12,
        space_id: Annotated[str, Field(description="Optional program space ID for architectural QA tagging.")]="",
        level: Annotated[str, Field(description="Building level/storey tag.")]="Ground",
        role: Annotated[str, Field(description="Optional semantic role; defaults to the element type or space_floor for floor elements.")]="",
        circulation_from: Annotated[str, Field(description="Optional origin space_id when this object represents a circulation route.")]="",
        circulation_to: Annotated[str, Field(description="Optional destination space_id when this object represents a circulation route.")]="",
        clear_width_m: Annotated[float, Field(description="Optional measured clear circulation width in meters; zero means not supplied.", ge=0.0, le=100.0)]=0.0,
    ) -> Dict[str, Any]:
        if element not in {"wall", "floor", "column", "beam", "roof", "ramp", "stairs", "facade_fins", "window_assembly", "door_assembly", "railing", "furniture"}:
            return {"success": False, "error": "Unsupported element type."}
        if (
            len(dimensions) != 3
            or len(location) != 3
            or any(not math.isfinite(float(v)) or float(v) <= 0 for v in dimensions)
            or any(not math.isfinite(float(v)) for v in location)
        ):
            return {"success": False, "error": "dimensions must contain three positive finite values and location must contain three finite values."}
        if bool(circulation_from) != bool(circulation_to):
            return {"success": False, "error": "circulation_from and circulation_to must be supplied together."}
        if not math.isfinite(float(clear_width_m)):
            return {"success": False, "error": "clear_width_m must be finite."}
        return client.operate(
            "geometry.parametric_component",
            {
                "element": element,
                "name": name,
                "dimensions": [float(v) for v in dimensions],
                "location": [float(v) for v in location],
                "thickness": float(thickness),
                "count": int(count),
                "space_id": space_id,
                "level": level,
                "role": role,
                "circulation_from": circulation_from,
                "circulation_to": circulation_to,
                "clear_width_m": float(clear_width_m),
            },
        )

    @mcp.tool(
        name="blender_procedural_array",
        description="Add a non-destructive Array modifier for repeated architectural elements. This is a modifier-based procedural workflow, not a Geometry Nodes graph.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_procedural_array(
        object_name: Annotated[str, Field(description="Existing mesh object name.")],
        count: Annotated[int, Field(ge=1, le=500, description="Number of repeated instances.")]=5,
        offset: Annotated[List[float], Field(description="Relative offset per copy [x,y,z].")]=[1.0,0.0,0.0],
    ) -> Dict[str, Any]:
        if len(offset) != 3:
            return {"success": False, "error": "offset must contain three values."}
        return client.operate(
            "geometry.apply_modifier",
            {
                "name": object_name,
                "modifier_type": "ARRAY",
                "modifier_name": "AI_Procedural_Array",
                "properties": {
                    "count": int(count),
                    "use_relative_offset": True,
                    "relative_offset_displace": [float(v) for v in offset],
                },
                "apply": False,
            },
        )

    @mcp.tool(
        name="blender_geometry_nodes_array",
        description="Create a real Geometry Nodes modifier that instances the object's input geometry along a generated Mesh Line. Non-destructive and editable.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_geometry_nodes_array(
        object_name: Annotated[str, Field(description="Existing mesh object to instance.")],
        count: Annotated[int, Field(ge=1, le=500, description="Number of points/instances.")]=5,
        offset: Annotated[List[float], Field(description="Mesh Line offset between instances [x,y,z].")]=[1.0,0.0,0.0],
    ) -> Dict[str, Any]:
        if len(offset) != 3:
            return {"success": False, "error": "offset must contain three values."}
        code = f'''
import bpy
obj=bpy.data.objects.get({json.dumps(object_name)})
if obj is None or obj.type != "MESH":
    raise ValueError("A mesh object with the requested name is required")
group_name=obj.name+"_GeometryNodes"
ng=bpy.data.node_groups.get(group_name)
if ng is None:
    ng=bpy.data.node_groups.new(group_name,"GeometryNodeTree")
    if hasattr(ng, "interface"):
        ng.interface.new_socket(name="Geometry",in_out="INPUT",socket_type="NodeSocketGeometry")
        ng.interface.new_socket(name="Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
    else:
        ng.inputs.new("NodeSocketGeometry", "Geometry")
        ng.outputs.new("NodeSocketGeometry", "Geometry")
    nodes=ng.nodes; links=ng.links
    group_in=nodes.new("NodeGroupInput")
    group_out=nodes.new("NodeGroupOutput")
    line=nodes.new("GeometryNodeMeshLine")
    line.mode="OFFSET"
    line.inputs["Count"].default_value={int(count)}
    line.inputs["Start Location"].default_value=(0.0,0.0,0.0)
    line.inputs["Offset"].default_value={json.dumps([float(v) for v in offset])}
    inst=nodes.new("GeometryNodeInstanceOnPoints")
    links.new(line.outputs["Mesh"],inst.inputs["Points"])
    links.new(group_in.outputs["Geometry"],inst.inputs["Instance"])
    links.new(inst.outputs["Instances"],group_out.inputs["Geometry"])
else:
    line=next((n for n in ng.nodes if n.bl_idname=="GeometryNodeMeshLine"),None)
    if line is None: raise RuntimeError("Existing node group has no Mesh Line node")
    line.inputs["Count"].default_value={int(count)}
    line.inputs["Offset"].default_value={json.dumps([float(v) for v in offset])}
mod=next((m for m in obj.modifiers if m.type=="NODES" and m.node_group==ng),None)
if mod is None: mod=obj.modifiers.new("AI_GeometryNodes_Array","NODES")
mod.node_group=ng
result={{"success":True,"object":obj.name,"modifier":mod.name,"node_group":ng.name,
        "count":{int(count)},"offset":{json.dumps([float(v) for v in offset])},"non_destructive":True}}
'''
        return execute(code)

    @mcp.tool(
        name="blender_visual_intelligence",
        description="Run a visual-readiness audit using scene data: camera framing, lighting presence, render settings, visibility and missing materials. It does not claim semantic image understanding.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_visual_intelligence() -> Dict[str, Any]:
        snapshot = client.inspect_scene()
        if "objects" not in snapshot:
            return {"success": False, "error": snapshot.get("error", "Scene inspection failed")}
        objects = [obj for obj in snapshot["objects"] if obj.get("visible", True)]
        meshes = [obj for obj in objects if obj.get("type") == "MESH"]
        lights = [obj for obj in objects if obj.get("type") == "LIGHT"]
        cameras = [obj for obj in objects if obj.get("type") == "CAMERA"]
        missing_materials = [obj["name"] for obj in meshes if not obj.get("materials")]
        warnings = []
        if not cameras:
            warnings.append("No camera object found.")
        if not lights:
            warnings.append("No visible light objects found.")
        if missing_materials:
            warnings.append("Some visible meshes have no assigned materials.")
        return {
            "success": True,
            "camera_objects": [obj["name"] for obj in cameras],
            "visible_meshes": len(meshes),
            "visible_lights": len(lights),
            "unassigned_material_objects": missing_materials,
            "warnings": warnings,
            "scope_note": "Metadata-based visual readiness check; it does not interpret rendered pixels.",
            "read_only": True,
        }
    @mcp.tool(
        name="blender_rendering_setup",
        description="Create or replace a named architectural camera and a basic three-point area-light rig aimed at the scene center; set render resolution and engine.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_rendering_setup(
        resolution: Annotated[List[int], Field(description="Output resolution [width,height] in pixels.")]=[1920,1080],
        engine: Annotated[str, Field(description="BLENDER_EEVEE_NEXT or CYCLES.")]="BLENDER_EEVEE_NEXT",
    ) -> Dict[str, Any]:
        if len(resolution)!=2 or any(int(v)<16 or int(v)>16384 for v in resolution):
            return {"success":False,"error":"resolution must be [width,height] between 16 and 16384."}
        if engine not in {"BLENDER_EEVEE_NEXT","CYCLES"}:
            return {"success":False,"error":"Unsupported render engine."}
        return client.operate(
            "render.configure",
            {"resolution": [int(resolution[0]), int(resolution[1])], "engine": engine},
        )

    @mcp.tool(
        name="blender_validate_scene",
        description="Validate scene geometry and presentation readiness: non-manifold mesh edges, zero-area faces, missing materials, unapplied scale and missing camera/lights.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_validate_scene() -> Dict[str, Any]:
        return client.validate_scene()
