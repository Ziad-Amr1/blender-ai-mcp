"""Evidence-based architectural checks over Blender scene-inspection data."""
from __future__ import annotations

from typing import Any

from .architectural_schema import ArchitecturalBrief


def validate_architecture(brief_data: dict[str, Any], scene_snapshot: dict[str, Any]) -> dict[str, Any]:
    """Evaluate only checks supported by tagged scene metadata; report others as not evaluable."""
    brief = ArchitecturalBrief.from_dict(brief_data)
    objects = scene_snapshot.get("objects")
    if not isinstance(objects, list):
        return {"success": False, "error": "Scene snapshot does not contain an objects list."}

    issues: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    tagged_by_space: dict[str, list[dict[str, Any]]] = {}
    for obj in objects:
        props = obj.get("custom_properties") or {}
        space_id = props.get("ai_space_id")
        if space_id:
            tagged_by_space.setdefault(str(space_id), []).append(obj)

    for space in brief.spaces:
        matches = tagged_by_space.get(space.space_id, [])
        if not matches:
            checks.append({
                "check": "space_presence",
                "space_id": space.space_id,
                "status": "fail",
                "message": f"No scene object is tagged with ai_space_id={space.space_id!r}.",
            })
            issues.append({"severity": "error", "space_id": space.space_id, "issue": "Required space has no tagged scene geometry."})
            continue
        checks.append({
            "check": "space_presence",
            "space_id": space.space_id,
            "status": "pass",
            "matched_objects": [obj.get("name") for obj in matches],
        })
        floor_objects = [
            obj for obj in matches
            if (obj.get("custom_properties") or {}).get("ai_role") == "space_floor"
        ]
        if space.area_m2 is not None and floor_objects:
            measured_area = sum(
                _footprint_area(obj)
                for obj in floor_objects
                if _footprint_area(obj) is not None
            )
            if measured_area <= 0:
                checks.append({"check": "space_area", "space_id": space.space_id, "status": "not_evaluable"})
            else:
                ratio = measured_area / space.area_m2
                passed = 0.9 <= ratio <= 1.1
                checks.append({
                    "check": "space_area",
                    "space_id": space.space_id,
                    "status": "pass" if passed else "fail",
                    "required_area_m2": space.area_m2,
                    "measured_tagged_floor_area_m2": round(measured_area, 4),
                    "tolerance_ratio": 0.1,
                })
                if not passed:
                    issues.append({
                        "severity": "warning",
                        "space_id": space.space_id,
                        "issue": "Tagged floor area differs from the brief by more than 10%.",
                    })
        elif space.area_m2 is not None:
            checks.append({
                "check": "space_area",
                "space_id": space.space_id,
                "status": "not_evaluable",
                "message": "No object tagged with ai_role=space_floor is available.",
            })

    for route in brief.circulation:
        tagged_routes = [
            obj for obj in objects
            if (obj.get("custom_properties") or {}).get("ai_circulation_from") == route.origin
            and (obj.get("custom_properties") or {}).get("ai_circulation_to") == route.destination
        ]
        if not tagged_routes:
            checks.append({
                "check": "circulation_width",
                "route": [route.origin, route.destination],
                "status": "not_evaluable",
                "message": "No circulation object is tagged with the required origin and destination.",
            })
            continue
        widths = [
            float((obj.get("custom_properties") or {}).get("ai_clear_width_m"))
            for obj in tagged_routes
            if (obj.get("custom_properties") or {}).get("ai_clear_width_m") is not None
        ]
        if route.min_clear_width_m is None or not widths:
            checks.append({"check": "circulation_width", "route": [route.origin, route.destination], "status": "not_evaluable"})
            continue
        measured = min(widths)
        passed = measured >= route.min_clear_width_m
        checks.append({
            "check": "circulation_width",
            "route": [route.origin, route.destination],
            "status": "pass" if passed else "fail",
            "required_width_m": route.min_clear_width_m,
            "tagged_clear_width_m": measured,
        })
        if not passed:
            issues.append({"severity": "error", "issue": f"Circulation route {route.origin} → {route.destination} is narrower than its brief target."})

    for relation in brief.adjacencies:
        a = _space_center(tagged_by_space.get(relation.space_a, []))
        b = _space_center(tagged_by_space.get(relation.space_b, []))
        if a is None or b is None:
            checks.append({
                "check": "adjacency",
                "spaces": [relation.space_a, relation.space_b],
                "relationship": relation.relationship,
                "status": "not_evaluable",
                "message": "Both spaces need tagged objects with world bounds.",
            })
            continue
        distance = sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5
        # Center distance is a coarse proxy only; report it rather than claiming topological adjacency.
        checks.append({
            "check": "adjacency",
            "spaces": [relation.space_a, relation.space_b],
            "relationship": relation.relationship,
            "status": "measured_proxy",
            "center_distance_m": round(distance, 4),
            "message": "Center distance is informational; it does not prove shared boundaries or functional adjacency.",
        })

    return {
        "success": True,
        "project_name": brief.project_name,
        "check_count": len(checks),
        "issue_count": len(issues),
        "checks": checks,
        "issues": issues,
        "not_evaluable_count": sum(1 for item in checks if item.get("status") == "not_evaluable"),
        "provenance": "Blender scene metadata and explicitly tagged object properties",
        "limitations": [
            "Spaces must be tagged with ai_space_id; floor area checks also require ai_role=space_floor.",
            "Circulation widths are checked only when explicitly tagged as ai_clear_width_m.",
            "Adjacency reports center-distance proxies; it does not prove shared boundaries or functional suitability.",
            "This report does not certify structural safety, accessibility/code compliance, or regulatory approval.",
        ],
        "read_only": True,
    }


def _footprint_area(obj: dict[str, Any]) -> float | None:
    bounds = obj.get("world_bounds")
    if isinstance(bounds, dict):
        minimum, maximum = bounds.get("min"), bounds.get("max")
        if isinstance(minimum, (list, tuple)) and isinstance(maximum, (list, tuple)) and len(minimum) >= 2 and len(maximum) >= 2:
            try:
                return abs((float(maximum[0]) - float(minimum[0])) * (float(maximum[1]) - float(minimum[1])))
            except (TypeError, ValueError):
                return None
    dimensions = obj.get("dimensions")
    if not isinstance(dimensions, (list, tuple)) or len(dimensions) < 2:
        return None
    try:
        return abs(float(dimensions[0]) * float(dimensions[1]))
    except (TypeError, ValueError):
        return None


def _space_center(objects: list[dict[str, Any]]) -> tuple[float, float, float] | None:
    centers = []
    for obj in objects:
        bounds = obj.get("world_bounds")
        if not isinstance(bounds, dict):
            continue
        minimum, maximum = bounds.get("min"), bounds.get("max")
        if not isinstance(minimum, (list, tuple)) or not isinstance(maximum, (list, tuple)):
            continue
        if len(minimum) != 3 or len(maximum) != 3:
            continue
        centers.append(tuple((float(minimum[i]) + float(maximum[i])) / 2 for i in range(3)))
    if not centers:
        return None
    return tuple(sum(center[i] for center in centers) / len(centers) for i in range(3))
