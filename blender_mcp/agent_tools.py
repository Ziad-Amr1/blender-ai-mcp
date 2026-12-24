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
        d = [float(v) for v in dimensions]
        loc = [float(v) for v in location]
        code = f'''
import bpy
from mathutils import Vector
kind = {json.dumps(element)}
obj_name = {json.dumps(name)}
w, dep, h = {json.dumps(d)}
x, y, z = {json.dumps(loc)}
th = {float(thickness)!r}
n = {int(count)}
created = []
def cube(nm, loc, scale):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.object
    ob.name = nm
    ob.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    created.append(ob)
    return ob
if kind == "wall":
    cube(obj_name, (x+w/2, y+th/2, z+h/2), (w, th, h))
elif kind == "floor":
    cube(obj_name, (x+w/2, y+dep/2, z+th/2), (w, dep, th))
elif kind == "column":
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x+w/2, y+dep/2, z+h/2))
    ob=bpy.context.object; ob.name=obj_name; ob.dimensions=(w,dep,h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); created.append(ob)
elif kind == "furniture":
    cube(obj_name, (x+w/2,y+dep/2,z+h/2),(w,dep,h))
elif kind == "stairs":
    tread_depth = dep / n
    tread_h = h / n
    for i in range(n):
        cube(f"{{obj_name}}_Tread_{{i+1:02d}}",
             (x+w/2, y+(i+0.5)*tread_depth, z+(i+1)*tread_h/2),
             (w,tread_depth,(i+1)*tread_h))
elif kind in {"beam", "roof"}:
    size = (w, dep, th if kind == "roof" else h)
    height = th if kind == "roof" else h
    cube(obj_name, (x+w/2, y+dep/2, z+height/2), size)
elif kind == "ramp":
    verts = [
        (x, y, z), (x, y+dep, z), (x, y+dep, z+h),
        (x+w, y, z), (x+w, y+dep, z), (x+w, y+dep, z+h),
    ]
    faces = [(0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (0, 2, 1), (3, 4, 5)]
    mesh = bpy.data.meshes.new(obj_name + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(obj_name, mesh)
    bpy.context.collection.objects.link(ob)
    created.append(ob)
elif kind == "facade_fins":
    gap = w / n
    for i in range(n):
        cube(f"{{obj_name}}_Fin_{{i+1:02d}}",
             (x+(i+0.5)*gap,y+th/2,z+h/2),
             (th,th,h))
elif kind in {"window_assembly", "door_assembly"}:
    frame = min(th, w/4, h/4)
    panel_depth = max(min(th*0.1, 0.04), 0.01)
    cube(f"{{obj_name}}_Jamb_L", (x+frame/2,y+dep/2,z+h/2), (frame,dep,h))
    cube(f"{{obj_name}}_Jamb_R", (x+w-frame/2,y+dep/2,z+h/2), (frame,dep,h))
    cube(f"{{obj_name}}_Head", (x+w/2,y+dep/2,z+h-frame/2), (w-2*frame,dep,frame))
    if kind == "window_assembly":
        cube(f"{{obj_name}}_Sill", (x+w/2,y+dep/2,z+frame/2), (w-2*frame,dep,frame))
        cube(f"{{obj_name}}_Glazing", (x+w/2,y+dep/2,z+h/2), (w-2*frame,panel_depth,h-2*frame))
    else:
        cube(f"{{obj_name}}_DoorLeaf", (x+w/2,y+dep/2,z+h/2), (w-2*frame,panel_depth,h-frame))
elif kind == "railing":
    gap = w / max(n-1, 1)
    for i in range(n):
        cube(f"{{obj_name}}_Baluster_{{i+1:02d}}",
             (x+i*gap,y+dep/2,z+h/2), (th,th,h))
    cube(f"{{obj_name}}_TopRail", (x+w/2,y+dep/2,z+h+th/2), (w,th,th))
else:
    raise ValueError("Unsupported architectural element.")
semantic_role = {json.dumps(role)}
semantic_role = semantic_role or ("space_floor" if kind == "floor" else kind)
for ob in created:
    ob["ai_element_type"] = kind
    ob["ai_role"] = semantic_role
    ob["ai_level"] = {json.dumps(level)}
    if {json.dumps(space_id)}:
        ob["ai_space_id"] = {json.dumps(space_id)}
    if {json.dumps(circulation_from)} and {json.dumps(circulation_to)}:
        ob["ai_circulation_from"] = {json.dumps(circulation_from)}
        ob["ai_circulation_to"] = {json.dumps(circulation_to)}
    if {float(clear_width_m)!r} > 0:
        ob["ai_clear_width_m"] = {float(clear_width_m)!r}
result = {{"success": True, "element": kind, "created": [o.name for o in created],
          "count": len(created), "units": "meters",
          "metadata": {{"space_id": {json.dumps(space_id)} or None, "level": {json.dumps(level)}, "role": semantic_role}}}}
'''
        return execute(code)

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
        code = f'''
import bpy
obj=bpy.data.objects.get({json.dumps(object_name)})
if obj is None or obj.type != "MESH":
    raise ValueError("A mesh object with the requested name is required")
mod=obj.modifiers.new(name="AI_Procedural_Array", type="ARRAY")
mod.count={int(count)}
mod.use_relative_offset=True
mod.relative_offset_displace={json.dumps([float(v) for v in offset])}
result={{"success":True,"object":obj.name,"modifier":mod.name,"count":mod.count,
        "relative_offset":list(mod.relative_offset_displace),"applied":False}}
'''
        return execute(code)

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
        code=f'''
import bpy
from mathutils import Vector
scene=bpy.context.scene
scene.render.engine={json.dumps(engine)}
scene.render.resolution_x={int(resolution[0])}
scene.render.resolution_y={int(resolution[1])}
scene.render.resolution_percentage=100
points=[o.matrix_world.translation for o in scene.objects if o.type=="MESH" and o.visible_get()]
center=sum(points,Vector((0,0,0)))/len(points) if points else Vector((0,0,0))
radius=max((o.dimensions.length for o in scene.objects if o.type=="MESH"),default=10.0)
cam_data=bpy.data.cameras.get("AI_Architectural_Camera") or bpy.data.cameras.new("AI_Architectural_Camera")
cam=bpy.data.objects.get("AI_Architectural_Camera")
if cam is None:
    cam=bpy.data.objects.new("AI_Architectural_Camera",cam_data); scene.collection.objects.link(cam)
cam.location=center+Vector((radius*1.8,-radius*2.4,radius*1.5))
direction=center-cam.location
cam.rotation_euler=direction.to_track_quat("-Z","Y").to_euler()
cam.data.lens=50
scene.camera=cam
rig=[("AI_Key",(-1.5,-1.5,2.0),1200,5.0),("AI_Fill",(1.5,-1.0,1.2),650,5.0),("AI_Rim",(0.0,1.8,1.8),900,4.0)]
created=[]
for nm,off,power,size in rig:
    light=bpy.data.lights.get(nm) or bpy.data.lights.new(nm,"AREA")
    ob=bpy.data.objects.get(nm)
    if ob is None: ob=bpy.data.objects.new(nm,light); scene.collection.objects.link(ob)
    ob.location=center+Vector(off)*radius
    ob.rotation_euler=(center-ob.location).to_track_quat("-Z","Y").to_euler()
    light.energy=power; light.shape="DISK"; light.size=size
    created.append(nm)
result={{"success":True,"camera":cam.name,"lights":created,"render_engine":scene.render.engine,
        "resolution":[scene.render.resolution_x,scene.render.resolution_y],
        "note":"Starter rig; adjust exposure, world strength and light placement for the actual project."}}
'''
        return execute(code)

    @mcp.tool(
        name="blender_validate_scene",
        description="Validate scene geometry and presentation readiness: non-manifold mesh edges, zero-area faces, missing materials, unapplied scale and missing camera/lights.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
    )
    async def blender_validate_scene() -> Dict[str, Any]:
        return client.validate_scene()
