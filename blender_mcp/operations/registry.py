"""Approved structured operation registry with input validation and schema discovery."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .contracts import (
    MutationKind,
    OperationRequest,
    OperationSpec,
    OperationValidationError,
    require_non_empty_str,
    validate_finite_number,
    validate_int,
    validate_vec3,
)

VALID_PRIMITIVES = {"CUBE", "SPHERE", "UV_SPHERE", "CYLINDER", "CONE", "PLANE", "TORUS", "MONKEY", "SUZANNE"}
VALID_BOOLEAN_OPS = {"UNION", "DIFFERENCE", "INTERSECT"}
VALID_ARRAY_MODES = {"linear", "radial", "grid"}
VALID_PARAMETRIC_ELEMENTS = {
    "wall",
    "floor",
    "column",
    "beam",
    "roof",
    "ramp",
    "stairs",
    "facade_fins",
    "window_assembly",
    "door_assembly",
    "railing",
    "furniture",
    "box_enclosure",
}
VALID_EXPORT_FORMATS = {"stl", "obj", "fbx", "gltf", "glb", "ply"}
VALID_IMPORT_EXTS = {".stl", ".obj", ".fbx", ".gltf", ".glb", ".ply"}


def _validate_create_primitive(params: Dict[str, Any]) -> Dict[str, Any]:
    ptype = str(params.get("primitive_type", "CUBE")).upper().strip()
    if ptype not in VALID_PRIMITIVES:
        raise OperationValidationError(
            f"Unsupported primitive_type '{ptype}'. Allowed: {sorted(VALID_PRIMITIVES)}",
            "INVALID_ENUM",
        )
    out = dict(params)
    out["primitive_type"] = ptype
    out["location"] = validate_vec3(params.get("location", [0.0, 0.0, 0.0]), "location")
    out["size"] = validate_finite_number(params.get("size", 2.0), "size", min_val=1e-5, max_val=1e5)
    if params.get("name") is not None:
        out["name"] = require_non_empty_str(params, "name")
    return out


def _validate_transform(params: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(params)
    out["name"] = require_non_empty_str(params, "name")
    out["location"] = validate_vec3(params.get("location"), "location", allow_none=True)
    out["rotation_euler"] = validate_vec3(params.get("rotation_euler"), "rotation_euler", allow_none=True)
    out["scale"] = validate_vec3(params.get("scale"), "scale", allow_none=True)
    out["relative"] = bool(params.get("relative", False))
    return out


def _validate_delete(params: Dict[str, Any]) -> Dict[str, Any]:
    names = params.get("names")
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and n.strip() for n in names):
        raise OperationValidationError("'names' must be a non-empty list of object names.", "INVALID_LIST")
    return {"names": [n.strip() for n in names]}


def _validate_duplicate(params: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(params)
    out["name"] = require_non_empty_str(params, "name")
    if params.get("new_name") is not None:
        out["new_name"] = require_non_empty_str(params, "new_name")
    out["offset"] = validate_vec3(params.get("offset", [0.0, 0.0, 0.0]), "offset")
    out["linked"] = bool(params.get("linked", False))
    return out


def _validate_rename(params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": require_non_empty_str(params, "name"),
        "new_name": require_non_empty_str(params, "new_name"),
    }


def _validate_parent(params: Dict[str, Any]) -> Dict[str, Any]:
    out = {"child": require_non_empty_str(params, "child")}
    parent = params.get("parent")
    out["parent"] = None if parent in (None, "") else require_non_empty_str(params, "parent")
    out["keep_transform"] = bool(params.get("keep_transform", True))
    return out


def _validate_visibility(params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": require_non_empty_str(params, "name"),
        "visible": bool(params.get("visible", True)),
        "hide_render": bool(params.get("hide_render", not bool(params.get("visible", True)))),
    }


def _validate_select(params: Dict[str, Any]) -> Dict[str, Any]:
    names = params.get("names", [])
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise OperationValidationError("'names' must be a list of strings.", "INVALID_LIST")
    return {
        "names": names,
        "active_name": params.get("active_name"),
        "deselect_others": bool(params.get("deselect_others", True)),
    }


def _validate_boolean(params: Dict[str, Any]) -> Dict[str, Any]:
    op = str(params.get("operation", "DIFFERENCE")).upper().strip()
    if op not in VALID_BOOLEAN_OPS:
        raise OperationValidationError(
            f"Unsupported boolean operation '{op}'. Allowed: {sorted(VALID_BOOLEAN_OPS)}",
            "INVALID_ENUM",
        )
    solver = str(params.get("solver", "EXACT")).upper().strip()
    if solver not in {"EXACT", "FAST"}:
        raise OperationValidationError("solver must be 'EXACT' or 'FAST'.", "INVALID_ENUM")
    apply_flag = bool(params.get("apply", True))
    remove_cutter = bool(params.get("remove_cutter", False))
    if not apply_flag and remove_cutter:
        raise OperationValidationError(
            "remove_cutter=True requires apply=True; deleting the cutter breaks an unapplied Boolean modifier.",
            "INVALID_PAIR",
        )
    return {
        "target": require_non_empty_str(params, "target"),
        "cutter": require_non_empty_str(params, "cutter"),
        "operation": op,
        "solver": solver,
        "apply": apply_flag,
        "remove_cutter": remove_cutter,
    }


def _validate_array(params: Dict[str, Any]) -> Dict[str, Any]:
    mode = str(params.get("mode", "linear")).lower().strip()
    if mode not in VALID_ARRAY_MODES:
        raise OperationValidationError(
            f"Unsupported array mode '{mode}'. Allowed: {sorted(VALID_ARRAY_MODES)}",
            "INVALID_ENUM",
        )
    out = dict(params)
    out["source"] = require_non_empty_str(params, "source")
    out["mode"] = mode
    out["count"] = validate_int(params.get("count", 4), "count", min_val=1, max_val=200)
    out["offset"] = validate_vec3(params.get("offset", [2.0, 0.0, 0.0]), "offset")
    out["radius"] = validate_finite_number(params.get("radius", 3.0), "radius", min_val=0.0, max_val=1e4)
    out["rows"] = validate_int(params.get("rows", 2), "rows", min_val=1, max_val=50)
    out["cols"] = validate_int(params.get("cols", 2), "cols", min_val=1, max_val=50)
    out["row_offset"] = validate_vec3(params.get("row_offset", [0.0, 2.0, 0.0]), "row_offset")
    out["collection"] = params.get("collection")
    return out


def _validate_modifier(params: Dict[str, Any]) -> Dict[str, Any]:
    out = {
        "name": require_non_empty_str(params, "name"),
        "modifier_type": require_non_empty_str(params, "modifier_type").upper(),
        "modifier_name": params.get("modifier_name"),
        "properties": params.get("properties") or {},
        "apply": bool(params.get("apply", False)),
    }
    if not isinstance(out["properties"], dict):
        raise OperationValidationError("'properties' must be a JSON object.", "INVALID_DICT")
    return out


def _validate_parametric(params: Dict[str, Any]) -> Dict[str, Any]:
    element = str(params.get("element", "")).lower().strip()
    if element not in VALID_PARAMETRIC_ELEMENTS:
        raise OperationValidationError(
            f"Unsupported parametric element '{element}'. Allowed: {sorted(VALID_PARAMETRIC_ELEMENTS)}",
            "INVALID_ENUM",
        )
    out = dict(params)
    out["element"] = element
    out["name"] = require_non_empty_str(params, "name")
    out["dimensions"] = validate_vec3(params.get("dimensions"), "dimensions", positive_only=True)
    out["location"] = validate_vec3(params.get("location", [0.0, 0.0, 0.0]), "location")
    out["thickness"] = validate_finite_number(params.get("thickness", 0.2), "thickness", min_val=0.005, max_val=5.0)
    out["count"] = validate_int(params.get("count", 12), "count", min_val=1, max_val=200)
    out["space_id"] = str(params.get("space_id", "")).strip()
    out["level"] = str(params.get("level", "Ground")).strip() or "Ground"
    out["role"] = str(params.get("role", "")).strip()
    out["circulation_from"] = str(params.get("circulation_from", "")).strip()
    out["circulation_to"] = str(params.get("circulation_to", "")).strip()
    if bool(out["circulation_from"]) != bool(out["circulation_to"]):
        raise OperationValidationError(
            "circulation_from and circulation_to must be supplied together.",
            "INVALID_PAIR",
        )
    out["clear_width_m"] = validate_finite_number(
        params.get("clear_width_m", 0.0), "clear_width_m", min_val=0.0, max_val=100.0
    )
    return out


def _validate_create_mesh(params: Dict[str, Any]) -> Dict[str, Any]:
    name = require_non_empty_str(params, "name")
    verts = params.get("vertices")
    faces = params.get("faces", [])
    edges = params.get("edges", [])
    if not isinstance(verts, list) or len(verts) < 3:
        raise OperationValidationError("'vertices' must be a list of at least 3 [x, y, z] points.", "INVALID_MESH")
    clean_verts = [validate_vec3(v, f"vertices[{i}]") for i, v in enumerate(verts)]
    if not isinstance(faces, list) or not isinstance(edges, list):
        raise OperationValidationError("'faces' and 'edges' must be lists.", "INVALID_MESH")
    return {
        "name": name,
        "vertices": clean_verts,
        "edges": edges,
        "faces": faces,
        "location": validate_vec3(params.get("location", [0.0, 0.0, 0.0]), "location"),
        "tags": params.get("tags") if isinstance(params.get("tags"), dict) else {},
    }


def _validate_tag_semantic(params: Dict[str, Any]) -> Dict[str, Any]:
    name = require_non_empty_str(params, "name")
    tags = params.get("tags")
    if not isinstance(tags, dict) or not tags:
        raise OperationValidationError("'tags' must be a non-empty dict of key-value pairs.", "INVALID_DICT")
    return {"name": name, "tags": tags}


def _validate_classify_faces(params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": require_non_empty_str(params, "name"),
        "z_threshold": validate_finite_number(params.get("z_threshold", 0.7), "z_threshold", min_val=0.1, max_val=0.999),
    }


def _validate_material_create(params: Dict[str, Any]) -> Dict[str, Any]:
    name = require_non_empty_str(params, "name")
    color = params.get("base_color", [0.8, 0.8, 0.8, 1.0])
    if not isinstance(color, (list, tuple)) or len(color) != 4:
        raise OperationValidationError("'base_color' must be a 4-element RGBA list.", "INVALID_COLOR")
    clean_color = [validate_finite_number(c, f"base_color[{i}]", min_val=0.0, max_val=1.0) for i, c in enumerate(color)]
    return {
        "name": name,
        "base_color": clean_color,
        "metallic": validate_finite_number(params.get("metallic", 0.0), "metallic", min_val=0.0, max_val=1.0),
        "roughness": validate_finite_number(params.get("roughness", 0.5), "roughness", min_val=0.0, max_val=1.0),
        "assign_to": params.get("assign_to"),
    }


def _validate_material_assign(params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "object_name": require_non_empty_str(params, "object_name"),
        "material_name": require_non_empty_str(params, "material_name"),
    }


def _validate_camera_light(params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "camera_loc": validate_vec3(params.get("camera_loc"), "camera_loc", allow_none=True),
        "camera_target": validate_vec3(params.get("camera_target"), "camera_target", allow_none=True),
        "light_type": str(params.get("light_type", "SUN")).upper().strip(),
        "light_energy": validate_finite_number(params.get("light_energy", 5.0), "light_energy", min_val=0.0, max_val=1e6),
        "light_loc": validate_vec3(params.get("light_loc"), "light_loc", allow_none=True),
    }


def _validate_render_configure(params: Dict[str, Any]) -> Dict[str, Any]:
    res = params.get("resolution", [1280, 720])
    if not isinstance(res, (list, tuple)) or len(res) != 2:
        raise OperationValidationError("'resolution' must be [width, height].", "INVALID_RESOLUTION")
    w = validate_int(int(res[0]), "resolution[0]", min_val=32, max_val=8192)
    h = validate_int(int(res[1]), "resolution[1]", min_val=32, max_val=8192)
    return {
        "engine": str(params.get("engine", "CYCLES")).upper().strip(),
        "samples": validate_int(int(params.get("samples", 32)), "samples", min_val=1, max_val=4096),
        "resolution": [w, h],
        "seed": validate_int(int(params.get("seed", 0)), "seed", min_val=0, max_val=2**31 - 1),
        "file_format": str(params.get("file_format", "PNG")).upper().strip(),
        "use_denoising": bool(params.get("use_denoising", True)),
        "preset": str(params.get("preset", "studio")).lower().strip(),
    }


def _validate_render_execute(params: Dict[str, Any]) -> Dict[str, Any]:
    out = _validate_render_configure(params)
    out["output_path"] = require_non_empty_str(params, "output_path")
    return out


def _validate_asset_import(params: Dict[str, Any]) -> Dict[str, Any]:
    fp = require_non_empty_str(params, "filepath")
    if "\x00" in fp:
        raise OperationValidationError("filepath contains null byte.", "INVALID_PATH")
    return {"filepath": fp}


def _validate_asset_export(params: Dict[str, Any]) -> Dict[str, Any]:
    fp = require_non_empty_str(params, "filepath")
    if "\x00" in fp:
        raise OperationValidationError("filepath contains null byte.", "INVALID_PATH")
    fmt = str(params.get("format_type", "stl")).lower().strip()
    if fmt not in VALID_EXPORT_FORMATS:
        raise OperationValidationError(
            f"Unsupported format_type '{fmt}'. Allowed: {sorted(VALID_EXPORT_FORMATS)}",
            "INVALID_ENUM",
        )
    return {
        "filepath": fp,
        "format_type": fmt,
        "selected_only": bool(params.get("selected_only", False)),
    }


def _validate_geometry_qa(params: Dict[str, Any]) -> Dict[str, Any]:
    names = params.get("names")
    if names is not None and (not isinstance(names, list) or not all(isinstance(n, str) for n in names)):
        raise OperationValidationError("'names' must be a list of object names or None.", "INVALID_LIST")
    return {
        "names": names,
        "area_epsilon": validate_finite_number(params.get("area_epsilon", 1e-8), "area_epsilon", min_val=1e-12, max_val=1.0),
        "duplicate_tolerance": validate_finite_number(
            params.get("duplicate_tolerance", 1e-5), "duplicate_tolerance", min_val=1e-9, max_val=1.0
        ),
    }


def _validate_collisions(params: Dict[str, Any]) -> Dict[str, Any]:
    names = params.get("names")
    if names is not None and (not isinstance(names, list) or not all(isinstance(n, str) for n in names)):
        raise OperationValidationError("'names' must be a list of object names or None.", "INVALID_LIST")
    return {
        "names": names,
        "min_clearance_m": validate_finite_number(
            params.get("min_clearance_m", 0.0), "min_clearance_m", min_val=0.0, max_val=100.0
        ),
        "near_contact_m": validate_finite_number(
            params.get("near_contact_m", 0.01), "near_contact_m", min_val=0.0, max_val=10.0
        ),
    }


def _validate_snapshot_create(params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "label": str(params.get("label", "")).strip() or "checkpoint",
        "include_blend_backup": bool(params.get("include_blend_backup", False)),
        "object_names": params.get("object_names"),
    }


def _validate_snapshot_id(params: Dict[str, Any]) -> Dict[str, Any]:
    return {"snapshot_id": require_non_empty_str(params, "snapshot_id")}


class OperationRegistry:
    """Central registry for all approved native Blender structured operations."""

    def __init__(self) -> None:
        self._specs: Dict[str, OperationSpec] = {}

    def register(self, spec: OperationSpec) -> None:
        self._specs[spec.name] = spec

    def get_spec(self, name: str) -> Optional[OperationSpec]:
        return self._specs.get(name)

    def has_operation(self, name: str) -> bool:
        return name in self._specs

    def list_operations(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        specs = self._specs.values()
        if category:
            specs = [s for s in specs if s.category == category]
        return [s.to_schema_dict() for s in sorted(specs, key=lambda x: x.name)]

    def validate(self, operation: str, params: Optional[Dict[str, Any]] = None) -> OperationRequest:
        spec = self._specs.get(operation)
        if spec is None:
            raise OperationValidationError(f"Unknown structured operation '{operation}'.", "UNKNOWN_OPERATION")
        raw = {} if params is None else dict(params)
        if not isinstance(raw, dict):
            raise OperationValidationError("'params' must be a JSON object.", "INVALID_PARAMS")
        for req_field in spec.required_fields:
            if req_field not in raw or raw[req_field] is None:
                raise OperationValidationError(
                    f"Missing required parameter '{req_field}' for operation '{operation}'.",
                    "MISSING_PARAM",
                )
        validated = spec.validator(raw) if spec.validator else raw
        return OperationRequest(operation=operation, params=validated)


def build_default_registry() -> OperationRegistry:
    reg = OperationRegistry()

    # Object operations
    reg.register(OperationSpec(
        name="object.create_primitive",
        category="object",
        mutation_kind=MutationKind.CREATE,
        description="Create a native Blender mesh primitive with optional name, location, and size.",
        optional_fields=("primitive_type", "name", "location", "size"),
        validator=_validate_create_primitive,
    ))
    reg.register(OperationSpec(
        name="object.transform",
        category="object",
        mutation_kind=MutationKind.MODIFY,
        description="Set or offset object location, Euler rotation (radians), and scale.",
        required_fields=("name",),
        optional_fields=("location", "rotation_euler", "scale", "relative"),
        validator=_validate_transform,
    ))
    reg.register(OperationSpec(
        name="object.delete",
        category="object",
        mutation_kind=MutationKind.DELETE,
        description="Remove one or more named objects from the active Blender scene.",
        required_fields=("names",),
        validator=_validate_delete,
    ))
    reg.register(OperationSpec(
        name="object.duplicate",
        category="object",
        mutation_kind=MutationKind.CREATE,
        description="Duplicate an object with an optional world offset and new name.",
        required_fields=("name",),
        optional_fields=("new_name", "offset", "linked"),
        validator=_validate_duplicate,
    ))
    reg.register(OperationSpec(
        name="object.rename",
        category="object",
        mutation_kind=MutationKind.MODIFY,
        description="Rename an existing Blender object.",
        required_fields=("name", "new_name"),
        validator=_validate_rename,
    ))
    reg.register(OperationSpec(
        name="object.parent",
        category="object",
        mutation_kind=MutationKind.MODIFY,
        description="Set or clear an object's parent while optionally preserving world transform.",
        required_fields=("child",),
        optional_fields=("parent", "keep_transform"),
        validator=_validate_parent,
    ))
    reg.register(OperationSpec(
        name="object.set_visibility",
        category="object",
        mutation_kind=MutationKind.MODIFY,
        description="Control viewport and render visibility of an object.",
        required_fields=("name",),
        optional_fields=("visible", "hide_render"),
        validator=_validate_visibility,
    ))
    reg.register(OperationSpec(
        name="object.select",
        category="object",
        mutation_kind=MutationKind.MODIFY,
        description="Select one or more objects and optionally set the active object.",
        optional_fields=("names", "active_name", "deselect_others"),
        validator=_validate_select,
    ))

    # Geometry & parametric operations
    reg.register(OperationSpec(
        name="geometry.create_mesh",
        category="geometry",
        mutation_kind=MutationKind.CREATE,
        description="Create a custom mesh object directly from validated vertices, edges, and faces.",
        required_fields=("name", "vertices"),
        optional_fields=("edges", "faces", "location", "tags"),
        validator=_validate_create_mesh,
    ))
    reg.register(OperationSpec(
        name="geometry.boolean",
        category="geometry",
        mutation_kind=MutationKind.MODIFY,
        description="Execute a native Blender Boolean CSG operation (UNION, DIFFERENCE, INTERSECT).",
        required_fields=("target", "cutter"),
        optional_fields=("operation", "solver", "apply", "remove_cutter"),
        validator=_validate_boolean,
    ))
    reg.register(OperationSpec(
        name="geometry.array",
        category="geometry",
        mutation_kind=MutationKind.CREATE,
        description="Generate linear, radial, or grid procedural object arrays.",
        required_fields=("source",),
        optional_fields=("mode", "count", "offset", "radius", "rows", "cols", "row_offset", "collection"),
        validator=_validate_array,
    ))
    reg.register(OperationSpec(
        name="geometry.apply_modifier",
        category="geometry",
        mutation_kind=MutationKind.MODIFY,
        description="Add, configure, and optionally apply a native Blender modifier.",
        required_fields=("name", "modifier_type"),
        optional_fields=("modifier_name", "properties", "apply"),
        validator=_validate_modifier,
    ))
    reg.register(OperationSpec(
        name="geometry.parametric_component",
        category="geometry",
        mutation_kind=MutationKind.CREATE,
        description="Create a parametric 3D or architectural component with semantic metadata.",
        required_fields=("element", "name", "dimensions"),
        optional_fields=(
            "location",
            "thickness",
            "count",
            "space_id",
            "level",
            "role",
            "circulation_from",
            "circulation_to",
            "clear_width_m",
        ),
        validator=_validate_parametric,
    ))
    reg.register(OperationSpec(
        name="geometry.tag_semantic",
        category="geometry",
        mutation_kind=MutationKind.MODIFY,
        description="Attach stable custom-property semantic tags to an object.",
        required_fields=("name", "tags"),
        validator=_validate_tag_semantic,
    ))
    reg.register(OperationSpec(
        name="geometry.classify_faces",
        category="geometry",
        mutation_kind=MutationKind.READ_ONLY,
        description="Classify mesh faces into top, bottom, vertical, and sloped groups by world normal.",
        required_fields=("name",),
        optional_fields=("z_threshold",),
        validator=_validate_classify_faces,
    ))

    # Material, camera, lighting, render
    reg.register(OperationSpec(
        name="material.create",
        category="material",
        mutation_kind=MutationKind.CREATE,
        description="Create or update a Principled BSDF PBR material and optionally assign it.",
        required_fields=("name",),
        optional_fields=("base_color", "metallic", "roughness", "assign_to"),
        validator=_validate_material_create,
    ))
    reg.register(OperationSpec(
        name="material.assign",
        category="material",
        mutation_kind=MutationKind.MODIFY,
        description="Assign an existing material to an existing object.",
        required_fields=("object_name", "material_name"),
        validator=_validate_material_assign,
    ))
    reg.register(OperationSpec(
        name="camera.setup",
        category="render",
        mutation_kind=MutationKind.MODIFY,
        description="Position and aim the active scene camera and configure scene lighting.",
        optional_fields=("camera_loc", "camera_target", "light_type", "light_energy", "light_loc"),
        validator=_validate_camera_light,
    ))
    reg.register(OperationSpec(
        name="render.configure",
        category="render",
        mutation_kind=MutationKind.MODIFY,
        description="Configure deterministic Blender render settings (engine, samples, resolution, seed).",
        optional_fields=("engine", "samples", "resolution", "seed", "file_format", "use_denoising", "preset"),
        validator=_validate_render_configure,
    ))
    reg.register(OperationSpec(
        name="render.execute",
        category="render",
        mutation_kind=MutationKind.RENDER,
        description="Configure and render the active camera to an output image file and verify output.",
        required_fields=("output_path",),
        optional_fields=("engine", "samples", "resolution", "seed", "file_format", "use_denoising", "preset"),
        validator=_validate_render_execute,
    ))
    reg.register(OperationSpec(
        name="render.validate_output",
        category="render",
        mutation_kind=MutationKind.READ_ONLY,
        description="Verify an existing rendered output file exists, is non-empty, and report its metadata.",
        required_fields=("output_path",),
        validator=lambda p: {"output_path": require_non_empty_str(p, "output_path")},
    ))

    # Scene intelligence & QA
    reg.register(OperationSpec(
        name="scene.inspect",
        category="scene",
        mutation_kind=MutationKind.READ_ONLY,
        description="Inspect scene hierarchy, collections, transforms, bounds, materials, and semantic metadata with optional filters.",
        optional_fields=("name_filter", "object_type", "collection", "semantic_role", "spatial_bounds", "detail_level"),
    ))
    reg.register(OperationSpec(
        name="geometry.validate",
        category="qa",
        mutation_kind=MutationKind.READ_ONLY,
        description="Run read-only bmesh mesh integrity checks (non-manifold, open boundaries, zero-area faces, duplicates, normals, components).",
        optional_fields=("names", "area_epsilon", "duplicate_tolerance"),
        validator=_validate_geometry_qa,
    ))
    reg.register(OperationSpec(
        name="scene.check_collisions",
        category="qa",
        mutation_kind=MutationKind.READ_ONLY,
        description="Run broad-phase AABB and narrow-phase BVHTree mesh intersection and clearance checks.",
        optional_fields=("names", "min_clearance_m", "near_contact_m"),
        validator=_validate_collisions,
    ))

    # Snapshots & recovery
    reg.register(OperationSpec(
        name="snapshot.create",
        category="recovery",
        mutation_kind=MutationKind.RECOVERY,
        description="Capture a scoped scene state checkpoint (transforms, hierarchy, tags, and optional .blend backup).",
        optional_fields=("label", "include_blend_backup", "object_names"),
        validator=_validate_snapshot_create,
    ))
    reg.register(OperationSpec(
        name="snapshot.list",
        category="recovery",
        mutation_kind=MutationKind.READ_ONLY,
        description="List captured scene checkpoints and operation recovery metadata.",
    ))
    reg.register(OperationSpec(
        name="snapshot.diff",
        category="recovery",
        mutation_kind=MutationKind.READ_ONLY,
        description="Compare current scene state against a captured checkpoint.",
        required_fields=("snapshot_id",),
        validator=_validate_snapshot_id,
    ))
    reg.register(OperationSpec(
        name="snapshot.restore",
        category="recovery",
        mutation_kind=MutationKind.RECOVERY,
        description="Restore scene transforms/properties or reload a checkpoint .blend backup.",
        required_fields=("snapshot_id",),
        validator=_validate_snapshot_id,
    ))

    # Asset I/O
    reg.register(OperationSpec(
        name="asset.import",
        category="io",
        mutation_kind=MutationKind.IO,
        description="Import a 3D asset (.stl, .obj, .fbx, .gltf, .glb, .ply) natively into Blender.",
        required_fields=("filepath",),
        validator=_validate_asset_import,
    ))
    reg.register(OperationSpec(
        name="asset.export",
        category="io",
        mutation_kind=MutationKind.IO,
        description="Export scene or selected objects to .stl, .obj, .fbx, .gltf, .glb, or .ply.",
        required_fields=("filepath",),
        optional_fields=("format_type", "selected_only"),
        validator=_validate_asset_export,
    ))

    return reg


_DEFAULT_REGISTRY = build_default_registry()


def get_default_registry() -> OperationRegistry:
    return _DEFAULT_REGISTRY
