"""Native main-thread Blender executor for all approved structured operations.

Every function in this module MUST be invoked strictly on Blender's main thread
(dispatched via TASK_QUEUE -> bpy.app.timers). It uses native bpy, bmesh,
mathutils, and mathutils.bvhtree APIs directly with ZERO exec()/eval() calls,
enabling full modeling, scene intelligence, geometry QA, collision checking,
snapshots/recovery, rendering, and asset I/O with BLENDER_ALLOW_PYTHON_EXEC=false.
"""

from __future__ import annotations

import hashlib
import math
import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .operations.contracts import OperationResult, OperationValidationError
from .operations.registry import get_default_registry

# In-memory snapshot store owned by the running Blender session
_SNAPSHOTS: Dict[str, Dict[str, Any]] = {}
_OP_HISTORY: List[Dict[str, Any]] = []
_MAX_HISTORY = 200


def _world_bbox(obj: Any) -> Tuple[List[float], List[float]]:
    from mathutils import Vector

    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    bmin = [round(min(c[i] for c in corners), 5) for i in range(3)]
    bmax = [round(max(c[i] for c in corners), 5) for i in range(3)]
    return bmin, bmax


def _custom_props(obj: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k in obj.keys():
        if k == "_RNA_UI":
            continue
        v = obj[k]
        if isinstance(v, (str, int, float, bool)):
            out[str(k)] = v
        elif hasattr(v, "to_list"):
            out[str(k)] = v.to_list()
    return out


def _object_summary(obj: Any, detail_level: str = "full") -> Dict[str, Any]:
    entry: Dict[str, Any] = {
        "name": obj.name,
        "type": obj.type,
        "location": [round(float(v), 5) for v in obj.location],
        "rotation_euler": [round(float(v), 5) for v in obj.rotation_euler],
        "scale": [round(float(v), 5) for v in obj.scale],
        "dimensions": [round(float(v), 5) for v in obj.dimensions],
        "visible": not obj.hide_viewport,
        "hide_render": bool(obj.hide_render),
        "collections": [c.name for c in obj.users_collection],
        "parent": obj.parent.name if obj.parent else None,
        "custom_properties": _custom_props(obj),
    }
    if obj.bound_box:
        bmin, bmax = _world_bbox(obj)
        entry["world_bbox_min"] = bmin
        entry["world_bbox_max"] = bmax
    if detail_level == "full":
        entry["modifiers"] = [f"{m.name} ({m.type})" for m in obj.modifiers]
        entry["materials"] = [m.name for m in getattr(obj.data, "materials", []) if m is not None] if obj.data else []
        entry["children"] = [c.name for c in obj.children]
        entry["linked_users"] = obj.data.users if obj.data else 0
        if obj.type == "MESH" and obj.data:
            entry["vertex_count"] = len(obj.data.vertices)
            entry["edge_count"] = len(obj.data.edges)
            entry["polygon_count"] = len(obj.data.polygons)
        else:
            entry["vertex_count"] = 0
            entry["polygon_count"] = 0
    return entry


def _aabb_overlap(a_min: List[float], a_max: List[float], b_min: List[float], b_max: List[float], pad: float = 0.0) -> bool:
    return all(a_min[i] - pad <= b_max[i] and b_min[i] - pad <= a_max[i] for i in range(3))


def _ensure_object_mode(bpy: Any) -> None:
    try:
        if bpy.context.active_object and bpy.context.active_object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
    except Exception:
        pass


def _select_only(bpy: Any, objs: List[Any], active: Optional[Any] = None) -> None:
    _ensure_object_mode(bpy)
    for o in bpy.data.objects:
        try:
            o.select_set(False)
        except Exception:
            pass
    for o in objs:
        try:
            o.select_set(True)
        except Exception:
            pass
    if active is not None:
        bpy.context.view_layer.objects.active = active
    elif objs:
        bpy.context.view_layer.objects.active = objs[0]


def _make_box_mesh(bpy: Any, bmesh: Any, name: str, center: Tuple[float, float, float], dims: Tuple[float, float, float]) -> Any:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=dims, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    bpy.context.scene.collection.objects.link(obj)
    return obj


# --- Individual Native Handlers ---


def _op_create_primitive(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    _ensure_object_mode(bpy)
    ptype = params["primitive_type"]
    loc = tuple(params["location"])
    size = float(params["size"])
    custom_name = params.get("name")

    if ptype == "CUBE":
        bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
    elif ptype in ("SPHERE", "UV_SPHERE"):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=size / 2.0, location=loc)
    elif ptype == "CYLINDER":
        bpy.ops.mesh.primitive_cylinder_add(radius=size / 2.0, depth=size, location=loc)
    elif ptype == "CONE":
        bpy.ops.mesh.primitive_cone_add(radius1=size / 2.0, depth=size, location=loc)
    elif ptype == "PLANE":
        bpy.ops.mesh.primitive_plane_add(size=size, location=loc)
    elif ptype == "TORUS":
        bpy.ops.mesh.primitive_torus_add(location=loc, major_radius=size / 2.0, minor_radius=size / 6.0)
    elif ptype in ("MONKEY", "SUZANNE"):
        bpy.ops.mesh.primitive_monkey_add(size=size, location=loc)

    obj = bpy.context.active_object
    if custom_name and obj is not None:
        obj.name = custom_name
    bpy.context.view_layer.update()
    return {"object": _object_summary(obj, "full"), "name": obj.name}


def _op_transform(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    obj = bpy.data.objects.get(params["name"])
    if obj is None:
        raise KeyError(f"Object '{params['name']}' not found")
    rel = params["relative"]
    if params["location"] is not None:
        loc = params["location"]
        if rel:
            obj.location = (obj.location[0] + loc[0], obj.location[1] + loc[1], obj.location[2] + loc[2])
        else:
            obj.location = tuple(loc)
    if params["rotation_euler"] is not None:
        rot = params["rotation_euler"]
        if rel:
            obj.rotation_euler = (obj.rotation_euler[0] + rot[0], obj.rotation_euler[1] + rot[1], obj.rotation_euler[2] + rot[2])
        else:
            obj.rotation_euler = tuple(rot)
    if params["scale"] is not None:
        sc = params["scale"]
        if rel:
            obj.scale = (obj.scale[0] * sc[0], obj.scale[1] * sc[1], obj.scale[2] * sc[2])
        else:
            obj.scale = tuple(sc)
    bpy.context.view_layer.update()
    return {"object": _object_summary(obj, "full")}


def _op_delete(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    deleted: List[str] = []
    not_found: List[str] = []
    for nm in params["names"]:
        obj = bpy.data.objects.get(nm)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
            deleted.append(nm)
        else:
            not_found.append(nm)
    if not_found:
        warnings.append(f"Objects not found: {not_found}")
    bpy.context.view_layer.update()
    return {"deleted": deleted, "not_found": not_found}


def _op_duplicate(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    src = bpy.data.objects.get(params["name"])
    if src is None:
        raise KeyError(f"Object '{params['name']}' not found")
    dup = src.copy()
    if src.data is not None and not params["linked"]:
        dup.data = src.data.copy()
    if params.get("new_name"):
        dup.name = params["new_name"]
    off = params["offset"]
    dup.location = (src.location[0] + off[0], src.location[1] + off[1], src.location[2] + off[2])
    target_cols = list(src.users_collection) or [bpy.context.scene.collection]
    for col in target_cols:
        col.objects.link(dup)
    bpy.context.view_layer.update()
    return {"object": _object_summary(dup, "full"), "source": src.name}


def _op_rename(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    obj = bpy.data.objects.get(params["name"])
    if obj is None:
        raise KeyError(f"Object '{params['name']}' not found")
    old = obj.name
    obj.name = params["new_name"]
    return {"old_name": old, "new_name": obj.name}


def _op_parent(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    child = bpy.data.objects.get(params["child"])
    if child is None:
        raise KeyError(f"Child object '{params['child']}' not found")
    parent_name = params.get("parent")
    keep = params["keep_transform"]
    world_mat = child.matrix_world.copy()
    if parent_name is None:
        child.parent = None
        if keep:
            child.matrix_world = world_mat
    else:
        parent = bpy.data.objects.get(parent_name)
        if parent is None:
            raise KeyError(f"Parent object '{parent_name}' not found")
        if parent == child:
            raise ValueError("An object cannot be parented to itself.")
        child.parent = parent
        if keep:
            child.matrix_parent_inverse = parent.matrix_world.inverted()
    bpy.context.view_layer.update()
    return {"child": child.name, "parent": child.parent.name if child.parent else None}


def _op_set_visibility(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    obj = bpy.data.objects.get(params["name"])
    if obj is None:
        raise KeyError(f"Object '{params['name']}' not found")
    obj.hide_viewport = not params["visible"]
    obj.hide_render = params["hide_render"]
    return {"name": obj.name, "visible": not obj.hide_viewport, "hide_render": obj.hide_render}


def _op_select(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    _ensure_object_mode(bpy)
    if params["deselect_others"]:
        for o in bpy.data.objects:
            try:
                o.select_set(False)
            except Exception:
                pass
    selected: List[str] = []
    for nm in params["names"]:
        obj = bpy.data.objects.get(nm)
        if obj is not None:
            obj.select_set(True)
            selected.append(obj.name)
        else:
            warnings.append(f"Object '{nm}' not found")
    active = params.get("active_name")
    if active:
        aobj = bpy.data.objects.get(active)
        if aobj is not None:
            bpy.context.view_layer.objects.active = aobj
    elif selected:
        bpy.context.view_layer.objects.active = bpy.data.objects.get(selected[0])
    cur_active = bpy.context.active_object.name if bpy.context.active_object else None
    return {"selected": selected, "active": cur_active}


def _op_create_mesh(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    mesh = bpy.data.meshes.new(params["name"])
    mesh.from_pydata(params["vertices"], params["edges"], params["faces"])
    mesh.update()
    obj = bpy.data.objects.new(params["name"], mesh)
    obj.location = tuple(params["location"])
    bpy.context.scene.collection.objects.link(obj)
    for k, v in params["tags"].items():
        if isinstance(v, (str, int, float, bool)):
            obj[str(k)] = v
    bpy.context.view_layer.update()
    return {"object": _object_summary(obj, "full")}


def _op_boolean(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    target = bpy.data.objects.get(params["target"])
    cutter = bpy.data.objects.get(params["cutter"])
    if target is None:
        raise KeyError(f"Target object '{params['target']}' not found")
    if cutter is None:
        raise KeyError(f"Cutter object '{params['cutter']}' not found")
    if target == cutter:
        raise ValueError("Target and cutter must be distinct objects.")
    if target.type != "MESH" or cutter.type != "MESH":
        raise ValueError("Boolean operations require MESH objects.")

    # Pre-check manifoldness for informative warnings
    for label, ob in (("target", target), ("cutter", cutter)):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        nm_edges = sum(1 for e in bm.edges if not e.is_manifold)
        bm.free()
        if nm_edges > 0:
            warnings.append(f"Boolean {label} '{ob.name}' has {nm_edges} non-manifold edges; results may be imperfect.")

    if params["apply"] is False and params["remove_cutter"] is True:
        raise ValueError("Cannot remove_cutter when apply=False; the unapplied Boolean modifier depends on the cutter.")

    mod_name = f"Bool_{params['operation']}_{cutter.name}"
    mod = target.modifiers.new(name=mod_name, type="BOOLEAN")
    mod.operation = params["operation"]
    mod.object = cutter
    if hasattr(mod, "solver"):
        mod.solver = params["solver"]

    applied = False
    if params["apply"]:
        _select_only(bpy, [target], active=target)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        applied = True

    if params["remove_cutter"]:
        bpy.data.objects.remove(cutter, do_unlink=True)

    bpy.context.view_layer.update()
    res_verts = len(target.data.vertices)
    res_polys = len(target.data.polygons)
    if res_verts == 0 or res_polys == 0:
        warnings.append(f"Boolean operation on '{target.name}' resulted in empty geometry ({res_verts} verts, {res_polys} polys).")
    return {
        "target": target.name,
        "cutter": params["cutter"],
        "operation": params["operation"],
        "applied": applied,
        "cutter_removed": params["remove_cutter"],
        "resulting_polygons": res_polys,
        "resulting_vertices": res_verts,
    }


def _op_array(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    src = bpy.data.objects.get(params["source"])
    if src is None:
        raise KeyError(f"Source object '{params['source']}' not found")
    mode = params["mode"]
    col_name = params.get("collection")
    if col_name:
        target_col = bpy.data.collections.get(col_name)
        if target_col is None:
            target_col = bpy.data.collections.new(col_name)
            bpy.context.scene.collection.children.link(target_col)
    else:
        target_col = (list(src.users_collection) or [bpy.context.scene.collection])[0]

    created: List[str] = []
    if mode == "linear":
        dx, dy, dz = params["offset"]
        for i in range(1, params["count"]):
            dup = src.copy()
            dup.data = src.data.copy() if src.data else None
            dup.name = f"{src.name}_lin_{i:02d}"
            dup.location = (src.location[0] + dx * i, src.location[1] + dy * i, src.location[2] + dz * i)
            target_col.objects.link(dup)
            created.append(dup.name)
    elif mode == "radial":
        count = params["count"]
        radius = params["radius"]
        cx, cy, cz = src.location
        for i in range(1, count):
            ang = 2.0 * math.pi * i / count
            dup = src.copy()
            dup.data = src.data.copy() if src.data else None
            dup.name = f"{src.name}_rad_{i:02d}"
            dup.location = (cx + radius * math.cos(ang), cy + radius * math.sin(ang), cz)
            dup.rotation_euler = (src.rotation_euler[0], src.rotation_euler[1], src.rotation_euler[2] + ang)
            target_col.objects.link(dup)
            created.append(dup.name)
    elif mode == "grid":
        dx, dy, dz = params["offset"]
        rx, ry, rz = params["row_offset"]
        for r in range(params["rows"]):
            for c in range(params["cols"]):
                if r == 0 and c == 0:
                    continue
                dup = src.copy()
                dup.data = src.data.copy() if src.data else None
                dup.name = f"{src.name}_r{r:02d}_c{c:02d}"
                dup.location = (
                    src.location[0] + dx * c + rx * r,
                    src.location[1] + dy * c + ry * r,
                    src.location[2] + dz * c + rz * r,
                )
                target_col.objects.link(dup)
                created.append(dup.name)

    bpy.context.view_layer.update()
    return {"source": src.name, "mode": mode, "created": created, "created_count": len(created)}


def _op_apply_modifier(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    obj = bpy.data.objects.get(params["name"])
    if obj is None:
        raise KeyError(f"Object '{params['name']}' not found")
    m_type = params["modifier_type"]
    m_name = params.get("modifier_name") or m_type.capitalize()
    mod = obj.modifiers.new(name=m_name, type=m_type)
    skipped_props: List[str] = []
    for k, v in params["properties"].items():
        if hasattr(mod, k):
            setattr(mod, k, v)
        else:
            skipped_props.append(k)
    if skipped_props:
        warnings.append(f"Modifier '{m_type}' has no attributes: {skipped_props}")
    applied = False
    if params["apply"]:
        _select_only(bpy, [obj], active=obj)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        applied = True
    bpy.context.view_layer.update()
    return {"object": obj.name, "modifier": m_name, "type": m_type, "applied": applied}


def _op_parametric_component(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    kind = params["element"]
    name = params["name"]
    w, dep, h = params["dimensions"]
    x, y, z = params["location"]
    th = params["thickness"]
    count = params["count"]
    created: List[Any] = []

    if kind == "wall":
        created.append(_make_box_mesh(bpy, bmesh, name, (x + w / 2, y + th / 2, z + h / 2), (w, th, h)))
    elif kind == "floor":
        created.append(_make_box_mesh(bpy, bmesh, name, (x + w / 2, y + dep / 2, z + th / 2), (w, dep, th)))
    elif kind == "roof":
        created.append(_make_box_mesh(bpy, bmesh, name, (x + w / 2, y + dep / 2, z + h + th / 2), (w, dep, th)))
    elif kind in ("column", "beam", "furniture", "box_enclosure"):
        created.append(_make_box_mesh(bpy, bmesh, name, (x + w / 2, y + dep / 2, z + h / 2), (w, dep, h)))
    elif kind == "stairs":
        riser = h / count
        tread = dep / count
        for i in range(count):
            step_h = riser * (i + 1)
            created.append(
                _make_box_mesh(
                    bpy,
                    bmesh,
                    f"{name}_step_{i + 1:02d}",
                    (x + w / 2, y + tread * (i + 0.5), z + step_h / 2),
                    (w, tread, step_h),
                )
            )
    elif kind == "facade_fins":
        step = w / max(count - 1, 1) if count > 1 else 0.0
        for i in range(count):
            created.append(
                _make_box_mesh(
                    bpy,
                    bmesh,
                    f"{name}_fin_{i + 1:02d}",
                    (x + step * i, y + dep / 2, z + h / 2),
                    (th, dep, h),
                )
            )
    elif kind in ("window_assembly", "door_assembly"):
        ft = min(th, w / 4.0, h / 4.0)
        created.append(_make_box_mesh(bpy, bmesh, f"{name}_left_jamb", (x + ft / 2, y + dep / 2, z + h / 2), (ft, dep, h)))
        created.append(_make_box_mesh(bpy, bmesh, f"{name}_right_jamb", (x + w - ft / 2, y + dep / 2, z + h / 2), (ft, dep, h)))
        created.append(_make_box_mesh(bpy, bmesh, f"{name}_head", (x + w / 2, y + dep / 2, z + h - ft / 2), (w, dep, ft)))
        if kind == "window_assembly":
            created.append(_make_box_mesh(bpy, bmesh, f"{name}_sill", (x + w / 2, y + dep / 2, z + ft / 2), (w, dep, ft)))
            created.append(
                _make_box_mesh(
                    bpy,
                    bmesh,
                    f"{name}_glazing",
                    (x + w / 2, y + dep / 2, z + h / 2),
                    (max(w - 2 * ft, 0.02), max(dep * 0.2, 0.02), max(h - 2 * ft, 0.02)),
                )
            )
        else:
            created.append(
                _make_box_mesh(
                    bpy,
                    bmesh,
                    f"{name}_leaf",
                    (x + w / 2, y + dep / 2, z + (h - ft) / 2),
                    (max(w - 2 * ft, 0.02), max(dep * 0.4, 0.03), max(h - ft, 0.02)),
                )
            )
    elif kind == "railing":
        created.append(_make_box_mesh(bpy, bmesh, f"{name}_top_rail", (x + w / 2, y + th / 2, z + h), (w, th, th)))
        step = w / max(count - 1, 1) if count > 1 else 0.0
        for i in range(count):
            created.append(
                _make_box_mesh(
                    bpy,
                    bmesh,
                    f"{name}_post_{i + 1:02d}",
                    (x + step * i, y + th / 2, z + h / 2),
                    (th * 0.5, th * 0.5, h),
                )
            )
    elif kind == "ramp":
        mesh = bpy.data.meshes.new(name)
        verts = [
            (0.0, 0.0, 0.0),
            (w, 0.0, 0.0),
            (w, dep, 0.0),
            (0.0, dep, 0.0),
            (0.0, dep, h),
            (w, dep, h),
        ]
        faces = [
            (0, 3, 2, 1),
            (0, 1, 5, 4),
            (3, 4, 5, 2),
            (0, 4, 3),
            (1, 2, 5),
        ]
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)
        created.append(ob)

    effective_role = params["role"] or ("space_floor" if kind == "floor" and params["space_id"] else kind)
    for ob in created:
        # Write both canonical ai_* (used by architectural_qa.py) and blender_ai_* tags
        ob["ai_element_type"] = kind
        ob["ai_role"] = effective_role
        ob["ai_level"] = params["level"]
        ob["blender_ai_component"] = name
        ob["blender_ai_element"] = kind
        ob["blender_ai_role"] = effective_role
        ob["blender_ai_level"] = params["level"]
        if params["space_id"]:
            ob["ai_space_id"] = params["space_id"]
            ob["blender_ai_space_id"] = params["space_id"]
        if params["circulation_from"]:
            ob["ai_circulation_from"] = params["circulation_from"]
            ob["ai_circulation_to"] = params["circulation_to"]
            ob["blender_ai_circulation_from"] = params["circulation_from"]
            ob["blender_ai_circulation_to"] = params["circulation_to"]
        if params["clear_width_m"] > 0:
            ob["ai_clear_width_m"] = params["clear_width_m"]
            ob["blender_ai_clear_width_m"] = params["clear_width_m"]

    bpy.context.view_layer.update()
    return {
        "component": name,
        "element": kind,
        "role": effective_role,
        "created_objects": [o.name for o in created],
        "count": len(created),
    }


def _op_tag_semantic(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    obj = bpy.data.objects.get(params["name"])
    if obj is None:
        raise KeyError(f"Object '{params['name']}' not found")
    applied: Dict[str, Any] = {}
    for k, v in params["tags"].items():
        if isinstance(v, (str, int, float, bool)):
            obj[str(k)] = v
            applied[str(k)] = v
        else:
            warnings.append(f"Skipped unsupported custom-property type for key '{k}'")
    return {"object": obj.name, "tags": applied}


def _op_classify_faces(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    obj = bpy.data.objects.get(params["name"])
    if obj is None:
        raise KeyError(f"Object '{params['name']}' not found")
    if obj.type != "MESH" or obj.data is None:
        raise ValueError(f"Object '{obj.name}' is not a MESH.")
    z_thr = params["z_threshold"]
    normal_mat = obj.matrix_world.to_3x3().inverted_safe().transposed()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    groups: Dict[str, List[int]] = {"top": [], "bottom": [], "vertical": [], "sloped": []}
    areas: Dict[str, float] = {"top": 0.0, "bottom": 0.0, "vertical": 0.0, "sloped": 0.0}
    for f in bm.faces:
        wn = (normal_mat @ f.normal).normalized()
        nz = float(wn.z)
        area = float(f.calc_area())
        if nz >= z_thr:
            cat = "top"
        elif nz <= -z_thr:
            cat = "bottom"
        elif abs(nz) <= (1.0 - z_thr):
            cat = "vertical"
        else:
            cat = "sloped"
        groups[cat].append(f.index)
        areas[cat] += area
    bm.free()
    return {
        "object": obj.name,
        "counts": {k: len(v) for k, v in groups.items()},
        "areas_m2": {k: round(v, 5) for k, v in areas.items()},
        "face_indices": groups,
    }


def _op_material_create(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    mat = bpy.data.materials.get(params["name"]) or bpy.data.materials.new(name=params["name"])
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = tuple(params["base_color"])
        bsdf.inputs["Metallic"].default_value = params["metallic"]
        bsdf.inputs["Roughness"].default_value = params["roughness"]
    assigned_to = None
    if params.get("assign_to"):
        obj = bpy.data.objects.get(params["assign_to"])
        if obj is None:
            warnings.append(f"assign_to object '{params['assign_to']}' not found")
        elif obj.data is not None and hasattr(obj.data, "materials"):
            if len(obj.data.materials) == 0:
                obj.data.materials.append(mat)
            else:
                obj.data.materials[0] = mat
            assigned_to = obj.name
    return {"material": mat.name, "assigned_to": assigned_to}


def _op_material_assign(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    obj = bpy.data.objects.get(params["object_name"])
    mat = bpy.data.materials.get(params["material_name"])
    if obj is None:
        raise KeyError(f"Object '{params['object_name']}' not found")
    if mat is None:
        raise KeyError(f"Material '{params['material_name']}' not found")
    if obj.data is None or not hasattr(obj.data, "materials"):
        raise ValueError(f"Object '{obj.name}' does not support material slots.")
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat
    return {"object": obj.name, "material": mat.name}


def _op_camera_setup(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    from mathutils import Vector

    scene = bpy.context.scene
    cam = scene.camera
    if cam is None:
        cam_data = bpy.data.cameras.new(name="Camera")
        cam = bpy.data.objects.new("Camera", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam

    if params["camera_loc"] is not None:
        cam.location = tuple(params["camera_loc"])
    if params["camera_target"] is not None:
        direction = Vector(params["camera_target"]) - cam.location
        if direction.length > 1e-6:
            cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    ltype = params["light_type"]
    light = next((o for o in bpy.data.objects if o.type == "LIGHT"), None)
    if light is None:
        ldata = bpy.data.lights.new(name="MainLight", type=ltype)
        light = bpy.data.objects.new("MainLight", ldata)
        scene.collection.objects.link(light)
    else:
        light.data.type = ltype
    light.data.energy = params["light_energy"]
    if params["light_loc"] is not None:
        light.location = tuple(params["light_loc"])
    bpy.context.view_layer.update()
    return {
        "camera": cam.name,
        "camera_location": [round(float(v), 4) for v in cam.location],
        "light": light.name,
        "light_type": light.data.type,
        "light_energy": float(light.data.energy),
    }


def _apply_render_settings(bpy: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    scene = bpy.context.scene
    engine = params["engine"]
    # Handle Blender 4.2/5.x EEVEE naming smoothly
    try:
        scene.render.engine = engine
    except TypeError:
        if engine == "BLENDER_EEVEE_NEXT":
            scene.render.engine = "BLENDER_EEVEE"
            warnings.append("Fell back from BLENDER_EEVEE_NEXT to BLENDER_EEVEE.")
        elif engine == "BLENDER_EEVEE":
            scene.render.engine = "BLENDER_EEVEE_NEXT"
            warnings.append("Fell back from BLENDER_EEVEE to BLENDER_EEVEE_NEXT.")
        else:
            raise

    scene.render.resolution_x = params["resolution"][0]
    scene.render.resolution_y = params["resolution"][1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = params["file_format"]

    if scene.render.engine == "CYCLES":
        scene.cycles.samples = params["samples"]
        scene.cycles.seed = params["seed"]
        if hasattr(scene.cycles, "use_denoising"):
            scene.cycles.use_denoising = params["use_denoising"]
    elif hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = params["samples"]

    return {
        "engine": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "samples": params["samples"],
        "seed": params["seed"],
        "file_format": scene.render.image_settings.file_format,
        "preset": params["preset"],
    }


def _op_render_configure(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    return _apply_render_settings(bpy, params, warnings)


def _op_render_execute(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    cfg = _apply_render_settings(bpy, params, warnings)
    scene = bpy.context.scene
    if scene.camera is None:
        cam_data = bpy.data.cameras.new(name="Camera")
        cam = bpy.data.objects.new("Camera", cam_data)
        cam.location = (6.0, -6.0, 5.0)
        scene.collection.objects.link(cam)
        scene.camera = cam
        warnings.append("Created default camera because scene had no active camera.")
    out_path = Path(params["output_path"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    exists = out_path.is_file()
    size_bytes = out_path.stat().st_size if exists else 0
    sha256 = hashlib.sha256(out_path.read_bytes()).hexdigest() if exists and size_bytes > 0 else None
    return {
        "output_path": str(out_path),
        "exists": exists,
        "size_bytes": size_bytes,
        "sha256": sha256,
        "config": cfg,
    }


def _op_render_validate_output(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    p = Path(params["output_path"])
    exists = p.is_file()
    size_bytes = p.stat().st_size if exists else 0
    sha256 = hashlib.sha256(p.read_bytes()).hexdigest() if exists and size_bytes > 0 else None
    valid = exists and size_bytes > 0
    if not valid:
        warnings.append(f"Rendered output '{p}' is missing or empty.")
    return {
        "output_path": str(p),
        "exists": exists,
        "size_bytes": size_bytes,
        "sha256": sha256,
        "valid": valid,
    }


def _op_scene_inspect(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    name_filter = str(params.get("name_filter", "") or "").lower()
    obj_type = str(params.get("object_type", "") or "").upper()
    col_filter = str(params.get("collection", "") or "")
    role_filter = str(params.get("semantic_role", "") or "").lower()
    spatial_bounds = params.get("spatial_bounds")
    detail_level = str(params.get("detail_level", "full")).lower()

    matched: List[Dict[str, Any]] = []
    for o in bpy.data.objects:
        if name_filter and name_filter not in o.name.lower():
            continue
        if obj_type and o.type.upper() != obj_type:
            continue
        if col_filter and col_filter not in [c.name for c in o.users_collection]:
            continue
        props = _custom_props(o)
        obj_role = str(props.get("blender_ai_role") or props.get("ai_role") or "").lower()
        if role_filter and obj_role != role_filter:
            continue
        summary = _object_summary(o, detail_level)
        if isinstance(spatial_bounds, dict) and "min" in spatial_bounds and "max" in spatial_bounds:
            if "world_bbox_min" in summary:
                if not _aabb_overlap(
                    summary["world_bbox_min"],
                    summary["world_bbox_max"],
                    spatial_bounds["min"],
                    spatial_bounds["max"],
                ):
                    continue
        matched.append(summary)

    collections = [{"name": c.name, "object_count": len(c.objects)} for c in bpy.data.collections]
    return {
        "blender_version": bpy.app.version_string,
        "filepath": bpy.data.filepath or "<unsaved>",
        "active_object": bpy.context.active_object.name if bpy.context.active_object else None,
        "total_scene_objects": len(bpy.data.objects),
        "matched_count": len(matched),
        "collections": collections,
        "objects": matched,
    }


def _op_geometry_validate(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    names = params.get("names")
    area_eps = params["area_epsilon"]
    dup_tol = params["duplicate_tolerance"]
    targets = [bpy.data.objects.get(n) for n in names] if names else [o for o in bpy.data.objects if o.type == "MESH"]
    targets = [o for o in targets if o is not None and o.type == "MESH" and o.data is not None]

    findings: List[Dict[str, Any]] = []
    object_reports: List[Dict[str, Any]] = []
    fid = 1

    for obj in targets:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
        open_boundary = sum(1 for e in bm.edges if e.is_boundary)
        zero_area = sum(1 for f in bm.faces if f.calc_area() <= area_eps)
        degenerate_edges = sum(1 for e in bm.edges if e.calc_length() <= dup_tol)

        # Connected components via BFS on verts
        visited = set()
        components = 0
        for v in bm.verts:
            if v.index in visited:
                continue
            components += 1
            stack = [v]
            visited.add(v.index)
            while stack:
                cur = stack.pop()
                for e in cur.link_edges:
                    nxt = e.other_vert(cur)
                    if nxt.index not in visited:
                        visited.add(nxt.index)
                        stack.append(nxt)

        # Duplicate / coincident vertices via spatial grid quantization
        buckets: Dict[Tuple[int, int, int], int] = {}
        dup_verts = 0
        inv_tol = 1.0 / dup_tol
        for v in bm.verts:
            key = (int(round(v.co.x * inv_tol)), int(round(v.co.y * inv_tol)), int(round(v.co.z * inv_tol)))
            if key in buckets:
                dup_verts += 1
            else:
                buckets[key] = 1

        # Negative scale check (inverted normals indicator)
        neg_scale = any(s < 0 for s in obj.scale)

        rep = {
            "object": obj.name,
            "vertices": len(bm.verts),
            "edges": len(bm.edges),
            "faces": len(bm.faces),
            "non_manifold_edges": non_manifold,
            "open_boundary_edges": open_boundary,
            "zero_area_faces": zero_area,
            "degenerate_edges": degenerate_edges,
            "coincident_vertices": dup_verts,
            "connected_components": components,
            "negative_scale": neg_scale,
            "is_watertight": non_manifold == 0 and open_boundary == 0 and len(bm.faces) > 0,
        }
        bm.free()
        object_reports.append(rep)

        if non_manifold > 0:
            findings.append({
                "finding_id": f"GEO-{fid:03d}",
                "severity": "error",
                "affected_objects": [obj.name],
                "category": "non_manifold_edges",
                "measurement": non_manifold,
                "expected": 0,
                "recommended_correction": "Inspect non-manifold edges, close open shells, or remove internal faces.",
                "safe_auto_fix": False,
            })
            fid += 1
        if zero_area > 0:
            findings.append({
                "finding_id": f"GEO-{fid:03d}",
                "severity": "warning",
                "affected_objects": [obj.name],
                "category": "zero_area_faces",
                "measurement": zero_area,
                "expected": 0,
                "recommended_correction": "Run merge-by-distance / dissolve degenerate geometry.",
                "safe_auto_fix": True,
            })
            fid += 1
        if dup_verts > 0:
            findings.append({
                "finding_id": f"GEO-{fid:03d}",
                "severity": "warning",
                "affected_objects": [obj.name],
                "category": "coincident_vertices",
                "measurement": dup_verts,
                "expected": 0,
                "recommended_correction": "Weld coincident vertices within tolerance.",
                "safe_auto_fix": True,
            })
            fid += 1
        if neg_scale:
            findings.append({
                "finding_id": f"GEO-{fid:03d}",
                "severity": "warning",
                "affected_objects": [obj.name],
                "category": "negative_scale",
                "measurement": [round(float(s), 4) for s in obj.scale],
                "expected": "positive scale",
                "recommended_correction": "Apply scale and recalculate face normals outside.",
                "safe_auto_fix": True,
            })
            fid += 1

    return {
        "checked_objects": len(object_reports),
        "finding_count": len(findings),
        "passed": all(f["severity"] != "error" for f in findings),
        "read_only": True,
        "object_reports": object_reports,
        "findings": findings,
    }


def _op_check_collisions(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    from mathutils.bvhtree import BVHTree

    names = params.get("names")
    min_clearance = params["min_clearance_m"]
    near_contact = params["near_contact_m"]
    objs = [bpy.data.objects.get(n) for n in names] if names else [o for o in bpy.data.objects if o.type == "MESH"]
    objs = [o for o in objs if o is not None and o.type == "MESH" and o.data is not None]

    # Precompute world AABBs and BVHTrees
    bboxes: Dict[str, Tuple[List[float], List[float]]] = {}
    trees: Dict[str, Any] = {}
    depsgraph = bpy.context.evaluated_depsgraph_get()

    for ob in objs:
        bboxes[ob.name] = _world_bbox(ob)
        bm = bmesh.new()
        bm.from_object(ob, depsgraph)
        bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
        bm.faces.ensure_lookup_table()
        if len(bm.faces) > 0:
            trees[ob.name] = BVHTree.FromBMesh(bm)
        else:
            trees[ob.name] = None
        bm.free()

    pairs_checked = 0
    findings: List[Dict[str, Any]] = []
    fid = 1
    pad = max(min_clearance, near_contact)

    for i in range(len(objs)):
        for j in range(i + 1, len(objs)):
            a, b = objs[i], objs[j]
            pairs_checked += 1
            a_min, a_max = bboxes[a.name]
            b_min, b_max = bboxes[b.name]
            if not _aabb_overlap(a_min, a_max, b_min, b_max, pad=pad):
                continue

            ta, tb = trees.get(a.name), trees.get(b.name)
            if ta is None or tb is None:
                findings.append({
                    "finding_id": f"COL-{fid:03d}",
                    "severity": "info",
                    "classification": "not_evaluable",
                    "affected_objects": [a.name, b.name],
                    "evidence": "One or both meshes have no faces for BVHTree narrow-phase check.",
                })
                fid += 1
                continue

            overlaps = ta.overlap(tb)
            if overlaps:
                findings.append({
                    "finding_id": f"COL-{fid:03d}",
                    "severity": "error",
                    "classification": "confirmed_intersection",
                    "affected_objects": [a.name, b.name],
                    "measurement": {"intersecting_polygon_pairs": len(overlaps)},
                    "evidence": "Narrow-phase BVHTree triangle overlap confirmed.",
                    "safe_auto_fix": False,
                })
                fid += 1
            elif _aabb_overlap(a_min, a_max, b_min, b_max, pad=0.0):
                findings.append({
                    "finding_id": f"COL-{fid:03d}",
                    "severity": "info",
                    "classification": "bbox_overlap_only",
                    "affected_objects": [a.name, b.name],
                    "evidence": "World AABBs overlap, but narrow-phase BVHTree found zero mesh intersections.",
                    "safe_auto_fix": False,
                })
                fid += 1
            else:
                # Approximate minimum distance between AABB exteriors
                gap = math.sqrt(
                    sum(max(0.0, max(a_min[k] - b_max[k], b_min[k] - a_max[k])) ** 2 for k in range(3))
                )
                if min_clearance > 0 and gap < min_clearance:
                    findings.append({
                        "finding_id": f"COL-{fid:03d}",
                        "severity": "warning",
                        "classification": "clearance_violation",
                        "affected_objects": [a.name, b.name],
                        "measurement": {"approx_aabb_gap_m": round(gap, 5)},
                        "expected": {"min_clearance_m": min_clearance},
                        "evidence": "Broad-phase AABB gap is below min_clearance_m.",
                        "safe_auto_fix": False,
                    })
                    fid += 1
                elif gap <= near_contact:
                    findings.append({
                        "finding_id": f"COL-{fid:03d}",
                        "severity": "info",
                        "classification": "near_contact",
                        "affected_objects": [a.name, b.name],
                        "measurement": {"approx_aabb_gap_m": round(gap, 5)},
                        "evidence": "Objects are within near_contact_m threshold.",
                        "safe_auto_fix": False,
                    })
                    fid += 1

    return {
        "checked_objects": len(objs),
        "pairs_checked": pairs_checked,
        "finding_count": len(findings),
        "has_confirmed_intersections": any(f["classification"] == "confirmed_intersection" for f in findings),
        "read_only": True,
        "findings": findings,
    }


def _op_snapshot_create(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    snap_id = f"snap_{uuid.uuid4().hex[:10]}"
    scoped = params.get("object_names")
    objs = [bpy.data.objects.get(n) for n in scoped] if scoped else list(bpy.data.objects)
    objs = [o for o in objs if o is not None]

    state: Dict[str, Dict[str, Any]] = {}
    for o in objs:
        state[o.name] = {
            "type": o.type,
            "location": [float(v) for v in o.location],
            "rotation_euler": [float(v) for v in o.rotation_euler],
            "scale": [float(v) for v in o.scale],
            "hide_viewport": bool(o.hide_viewport),
            "hide_render": bool(o.hide_render),
            "parent": o.parent.name if o.parent else None,
            "custom_properties": _custom_props(o),
        }

    blend_path: Optional[str] = None
    if params["include_blend_backup"]:
        snap_dir = Path(tempfile.gettempdir()) / "blender_ai_mcp_snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        bp = snap_dir / f"{snap_id}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(bp), copy=True)
        blend_path = str(bp)

    entry = {
        "snapshot_id": snap_id,
        "label": params["label"],
        "created_at": time.time(),
        "object_count": len(state),
        "objects": state,
        "blend_backup_path": blend_path,
    }
    _SNAPSHOTS[snap_id] = entry
    return {
        "snapshot_id": snap_id,
        "label": params["label"],
        "object_count": len(state),
        "has_blend_backup": blend_path is not None,
    }


def _op_snapshot_list(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    items = [
        {
            "snapshot_id": s["snapshot_id"],
            "label": s["label"],
            "created_at": s["created_at"],
            "object_count": s["object_count"],
            "has_blend_backup": s["blend_backup_path"] is not None,
        }
        for s in sorted(_SNAPSHOTS.values(), key=lambda x: x["created_at"])
    ]
    return {"snapshots": items, "count": len(items), "recent_operations": _OP_HISTORY[-20:]}


def _op_snapshot_diff(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    snap = _SNAPSHOTS.get(params["snapshot_id"])
    if snap is None:
        raise KeyError(f"Snapshot '{params['snapshot_id']}' not found")
    cur_names = {o.name for o in bpy.data.objects}
    snap_names = set(snap["objects"].keys())
    added = sorted(cur_names - snap_names)
    removed = sorted(snap_names - cur_names)
    modified: List[str] = []
    for nm in sorted(cur_names & snap_names):
        o = bpy.data.objects[nm]
        prev = snap["objects"][nm]
        cur_loc = [round(float(v), 5) for v in o.location]
        prev_loc = [round(float(v), 5) for v in prev["location"]]
        cur_rot = [round(float(v), 5) for v in o.rotation_euler]
        prev_rot = [round(float(v), 5) for v in prev["rotation_euler"]]
        cur_sc = [round(float(v), 5) for v in o.scale]
        prev_sc = [round(float(v), 5) for v in prev["scale"]]
        if cur_loc != prev_loc or cur_rot != prev_rot or cur_sc != prev_sc or bool(o.hide_viewport) != prev["hide_viewport"]:
            modified.append(nm)
    return {
        "snapshot_id": snap["snapshot_id"],
        "added_objects": added,
        "removed_objects": removed,
        "modified_objects": modified,
    }


def _op_snapshot_restore(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    snap = _SNAPSHOTS.get(params["snapshot_id"])
    if snap is None:
        raise KeyError(f"Snapshot '{params['snapshot_id']}' not found")

    if snap["blend_backup_path"] and os.path.isfile(snap["blend_backup_path"]):
        bpy.ops.wm.open_mainfile(filepath=snap["blend_backup_path"])
        return {
            "snapshot_id": snap["snapshot_id"],
            "mode": "blend_backup_reload",
            "restored_objects": len(bpy.data.objects),
        }

    # Scoped state restoration: restore transforms/visibility/properties for existing objects
    # and remove objects added after the snapshot.
    snap_objects = snap["objects"]
    restored: List[str] = []
    missing: List[str] = []
    removed_added: List[str] = []

    for o in list(bpy.data.objects):
        obj_name = o.name
        if obj_name not in snap_objects:
            bpy.data.objects.remove(o, do_unlink=True)
            removed_added.append(obj_name)

    for nm, st in snap_objects.items():
        o = bpy.data.objects.get(nm)
        if o is None:
            missing.append(nm)
            continue
        o.location = tuple(st["location"])
        o.rotation_euler = tuple(st["rotation_euler"])
        o.scale = tuple(st["scale"])
        o.hide_viewport = st["hide_viewport"]
        o.hide_render = st["hide_render"]
        parent_name = st.get("parent")
        if parent_name is None:
            o.parent = None
        else:
            p_obj = bpy.data.objects.get(parent_name)
            if p_obj is not None:
                o.parent = p_obj
        for k, v in st["custom_properties"].items():
            o[k] = v
        restored.append(nm)

    if missing:
        warnings.append(
            f"Scoped snapshot cannot recreate deleted objects without include_blend_backup=True: {missing}"
        )
    bpy.context.view_layer.update()
    return {
        "snapshot_id": snap["snapshot_id"],
        "mode": "scoped_state_restore",
        "restored_objects": restored,
        "removed_added_objects": removed_added,
        "missing_deleted_objects": missing,
    }


def _op_asset_import(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    fp = params["filepath"]
    if not os.path.isfile(fp):
        raise FileNotFoundError(f"Import file not found: {fp}")
    ext = os.path.splitext(fp)[1].lower()
    before = {o.name for o in bpy.data.objects}
    if ext == ".stl":
        if hasattr(bpy.ops.wm, "stl_import"):
            bpy.ops.wm.stl_import(filepath=fp)
        else:
            bpy.ops.import_mesh.stl(filepath=fp)
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=fp)
        else:
            bpy.ops.import_scene.obj(filepath=fp)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=fp)
    elif ext in (".gltf", ".glb"):
        bpy.ops.import_scene.gltf(filepath=fp)
    elif ext == ".ply":
        if hasattr(bpy.ops.wm, "ply_import"):
            bpy.ops.wm.ply_import(filepath=fp)
        else:
            bpy.ops.import_mesh.ply(filepath=fp)
    else:
        raise ValueError(f"Unsupported import extension '{ext}'")

    after = {o.name for o in bpy.data.objects}
    imported = sorted(after - before)
    bpy.context.view_layer.update()
    return {"filepath": fp, "imported_objects": imported, "count": len(imported)}


def _op_asset_export(bpy: Any, bmesh: Any, params: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    fp = params["filepath"]
    fmt = params["format_type"]
    sel = params["selected_only"]
    Path(fp).parent.mkdir(parents=True, exist_ok=True)
    if fmt == "stl":
        if hasattr(bpy.ops.wm, "stl_export"):
            bpy.ops.wm.stl_export(filepath=fp, export_selected_objects=sel)
        else:
            bpy.ops.export_mesh.stl(filepath=fp, use_selection=sel)
    elif fmt == "obj":
        if hasattr(bpy.ops.wm, "obj_export"):
            bpy.ops.wm.obj_export(filepath=fp, export_selected_objects=sel)
        else:
            bpy.ops.export_scene.obj(filepath=fp, use_selection=sel)
    elif fmt == "fbx":
        bpy.ops.export_scene.fbx(filepath=fp, use_selection=sel)
    elif fmt in ("gltf", "glb"):
        bpy.ops.export_scene.gltf(filepath=fp, use_selection=sel)
    elif fmt == "ply":
        if hasattr(bpy.ops.wm, "ply_export"):
            bpy.ops.wm.ply_export(filepath=fp, export_selected_objects=sel)
        else:
            bpy.ops.export_mesh.ply(filepath=fp, use_selection=sel)
    else:
        raise ValueError(f"Unsupported export format '{fmt}'")

    p = Path(fp)
    exists = p.is_file()
    size_bytes = p.stat().st_size if exists else 0
    return {"filepath": fp, "format": fmt, "exists": exists, "size_bytes": size_bytes}


_HANDLERS = {
    "object.create_primitive": _op_create_primitive,
    "object.transform": _op_transform,
    "object.delete": _op_delete,
    "object.duplicate": _op_duplicate,
    "object.rename": _op_rename,
    "object.parent": _op_parent,
    "object.set_visibility": _op_set_visibility,
    "object.select": _op_select,
    "geometry.create_mesh": _op_create_mesh,
    "geometry.boolean": _op_boolean,
    "geometry.array": _op_array,
    "geometry.apply_modifier": _op_apply_modifier,
    "geometry.parametric_component": _op_parametric_component,
    "geometry.tag_semantic": _op_tag_semantic,
    "geometry.classify_faces": _op_classify_faces,
    "material.create": _op_material_create,
    "material.assign": _op_material_assign,
    "camera.setup": _op_camera_setup,
    "render.configure": _op_render_configure,
    "render.execute": _op_render_execute,
    "render.validate_output": _op_render_validate_output,
    "scene.inspect": _op_scene_inspect,
    "geometry.validate": _op_geometry_validate,
    "scene.check_collisions": _op_check_collisions,
    "snapshot.create": _op_snapshot_create,
    "snapshot.list": _op_snapshot_list,
    "snapshot.diff": _op_snapshot_diff,
    "snapshot.restore": _op_snapshot_restore,
    "asset.import": _op_asset_import,
    "asset.export": _op_asset_export,
}


def execute_structured_operation(
    bpy: Any,
    bmesh: Any,
    operation: str,
    params: Optional[Dict[str, Any]] = None,
    op_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate and execute a registered structured operation on Blender's main thread."""
    t0 = time.perf_counter()
    registry = get_default_registry()
    assigned_id = op_id or uuid.uuid4().hex[:12]
    warnings: List[str] = []

    try:
        req = registry.validate(operation, params)
        spec = registry.get_spec(operation)
        handler = _HANDLERS.get(operation)
        if handler is None or spec is None:
            raise OperationValidationError(f"No native handler for operation '{operation}'.", "NO_HANDLER")
        data = handler(bpy, bmesh, req.params, warnings)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        res = OperationResult(
            op_id=assigned_id,
            operation=operation,
            success=True,
            mutation_kind=spec.mutation_kind.value,
            data=data,
            warnings=warnings,
            duration_ms=elapsed_ms,
        )
    except OperationValidationError as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        res = OperationResult(
            op_id=assigned_id,
            operation=operation,
            success=False,
            error=str(exc),
            error_code=exc.error_code,
            warnings=warnings,
            duration_ms=elapsed_ms,
        )
    except KeyError as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        res = OperationResult(
            op_id=assigned_id,
            operation=operation,
            success=False,
            error=str(exc).strip("'"),
            error_code="NOT_FOUND",
            warnings=warnings,
            duration_ms=elapsed_ms,
        )
    except FileNotFoundError as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        res = OperationResult(
            op_id=assigned_id,
            operation=operation,
            success=False,
            error=str(exc),
            error_code="FILE_NOT_FOUND",
            warnings=warnings,
            duration_ms=elapsed_ms,
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        res = OperationResult(
            op_id=assigned_id,
            operation=operation,
            success=False,
            error=f"{type(exc).__name__}: {exc}",
            error_code="EXECUTION_ERROR",
            warnings=warnings,
            duration_ms=elapsed_ms,
        )

    out = res.to_dict()
    _OP_HISTORY.append({
        "op_id": assigned_id,
        "operation": operation,
        "success": res.success,
        "mutation_kind": res.mutation_kind,
        "duration_ms": round(res.duration_ms, 3),
        "error_code": res.error_code,
    })
    if len(_OP_HISTORY) > _MAX_HISTORY:
        del _OP_HISTORY[:-_MAX_HISTORY]
    return out
