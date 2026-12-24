"""Six-layer architectural intelligence tools for Blender AI MCP.

These tools run through the maintained BlenderClient. Scene mutations still
require explicit BLENDER_ALLOW_PYTHON_EXEC=true on the trusted Blender host.
"""
import json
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
        code = r'''
import bpy
from mathutils import Vector
objects = []
for obj in bpy.context.scene.objects:
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mins = [min(v[i] for v in corners) for i in range(3)] if corners else [0,0,0]
    maxs = [max(v[i] for v in corners) for i in range(3)] if corners else [0,0,0]
    data = obj.data if obj.type == "MESH" else None
    objects.append({
        "name": obj.name, "type": obj.type,
        "parent": obj.parent.name if obj.parent else None,
        "collections": [c.name for c in obj.users_collection],
        "location_world": [round(v, 4) for v in obj.matrix_world.translation],
        "dimensions": [round(v, 4) for v in obj.dimensions],
        "bounds_world": {"min": mins, "max": maxs},
        "modifiers": [{"name": m.name, "type": m.type} for m in obj.modifiers],
        "materials": [m.name if m else None for m in (data.materials if data else [])],
        "vertices": len(data.vertices) if data else 0,
        "edges": len(data.edges) if data else 0,
        "polygons": len(data.polygons) if data else 0,
        "visible": obj.visible_get()
    })
result = {
    "scene": bpy.context.scene.name,
    "file": bpy.data.filepath or None,
    "blender_version": bpy.app.version_string,
    "collections": [c.name for c in bpy.data.collections],
    "object_count": len(objects),
    "mesh_count": sum(1 for o in objects if o["type"] == "MESH"),
    "camera_count": sum(1 for o in objects if o["type"] == "CAMERA"),
    "light_count": sum(1 for o in objects if o["type"] == "LIGHT"),
    "objects": objects
}
'''
        return execute(code)

    @mcp.tool(
        name="blender_architectural_create",
        description="Create a parametric architectural element: wall, floor, column, stair flight, facade fins, or furniture block. Dimensions and location are meters.",
        annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False),
    )
    async def blender_architectural_create(
        element: Annotated[str, Field(description="One of: wall, floor, column, stairs, facade_fins, furniture.")],
        name: Annotated[str, Field(description="Unique object name.")],
        dimensions: Annotated[List[float], Field(description="Three positive dimensions [width, depth, height] in meters.")],
        location: Annotated[List[float], Field(description="World-space origin [x, y, z] in meters.")]=[0.0, 0.0, 0.0],
        thickness: Annotated[float, Field(description="Wall/slab thickness or fin depth in meters.", gt=0.01, le=2.0)]=0.2,
        count: Annotated[int, Field(description="Number of repeated fins or stair treads.", ge=1, le=200)]=12,
    ) -> Dict[str, Any]:
        if element not in {"wall", "floor", "column", "stairs", "facade_fins", "furniture"}:
            return {"success": False, "error": "Unsupported element type."}
        if len(dimensions) != 3 or len(location) != 3 or any(float(v) <= 0 for v in dimensions):
            return {"success": False, "error": "dimensions must contain three positive values and location must contain three values."}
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
elif kind == "facade_fins":
    gap = w / n
    for i in range(n):
        cube(f"{{obj_name}}_Fin_{{i+1:02d}}",
             (x+(i+0.5)*gap,y+th/2,z+h/2),
             (th,th,h))
result = {{"success": True, "element": kind, "created": [o.name for o in created],
          "count": len(created), "units": "meters"}}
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
        code = r'''
import bpy
scene=bpy.context.scene
camera=scene.camera
visible=[o for o in scene.objects if o.visible_get()]
meshes=[o for o in visible if o.type=="MESH"]
lights=[o for o in visible if o.type=="LIGHT"]
warnings=[]
if camera is None: warnings.append("No active render camera.")
if not lights: warnings.append("No visible lights.")
unassigned=[o.name for o in meshes if not o.data.materials or all(m is None for m in o.data.materials)]
if unassigned: warnings.append("Some visible meshes have no assigned materials.")
if camera and camera.data.type=="PERSP" and camera.data.lens < 18: warnings.append("Very wide camera lens; check perspective distortion.")
result={
 "camera": camera.name if camera else None,
 "camera_type": camera.data.type if camera else None,
 "visible_meshes": len(meshes), "visible_lights": len(lights),
 "unassigned_material_objects": unassigned,
 "render_engine": scene.render.engine,
 "resolution": [scene.render.resolution_x,scene.render.resolution_y],
 "resolution_percentage": scene.render.resolution_percentage,
 "warnings": warnings,
 "scope_note": "Scene-metadata visual QA only; rendered-image semantic review requires a vision model."
}
'''
        return execute(code)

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
        code = r'''
import bpy, bmesh
issues=[]
mesh_report=[]
for obj in bpy.context.scene.objects:
    if obj.type!="MESH" or obj.data is None: continue
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    nonmanifold=sum(1 for e in bm.edges if not e.is_manifold)
    zero_area=sum(1 for f in bm.faces if f.calc_area() <= 1e-10)
    bm.free()
    missing_material=not obj.data.materials or all(m is None for m in obj.data.materials)
    unapplied_scale=any(abs(s-1.0)>1e-4 for s in obj.scale)
    row={"object":obj.name,"vertices":len(obj.data.vertices),"faces":len(obj.data.polygons),
         "non_manifold_edges":nonmanifold,"zero_area_faces":zero_area,
         "missing_material":missing_material,"unapplied_scale":unapplied_scale}
    mesh_report.append(row)
    if nonmanifold: issues.append({"object":obj.name,"severity":"warning","issue":f"{nonmanifold} non-manifold edges"})
    if zero_area: issues.append({"object":obj.name,"severity":"error","issue":f"{zero_area} zero-area faces"})
    if missing_material: issues.append({"object":obj.name,"severity":"info","issue":"No material assigned"})
if bpy.context.scene.camera is None: issues.append({"severity":"warning","issue":"No active camera"})
if not any(o.type=="LIGHT" and o.visible_get() for o in bpy.context.scene.objects):
    issues.append({"severity":"warning","issue":"No visible lights"})
result={"success":True,"mesh_count":len(mesh_report),"issue_count":len(issues),
        "issues":issues,"meshes":mesh_report,
        "note":"Read-only checks; no mesh repair or transform application was performed."}
'''
        return execute(code)

