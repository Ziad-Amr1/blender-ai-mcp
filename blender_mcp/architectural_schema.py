"""Normalized architectural brief schema and validation helpers.

The schema is intentionally application-neutral data owned by Blender AI MCP.
It records design intent and measurable requirements without pretending that
missing architectural information can be inferred from geometry.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math
from typing import Any


@dataclass(frozen=True)
class SpaceRequirement:
    space_id: str
    name: str
    area_m2: float | None = None
    min_width_m: float | None = None
    min_length_m: float | None = None
    level: str = "Ground"
    users: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SpaceRequirement":
        return cls(
            space_id=str(data.get("space_id", "")).strip(),
            name=str(data.get("name", "")).strip(),
            area_m2=_optional_positive(data.get("area_m2"), "area_m2"),
            min_width_m=_optional_positive(data.get("min_width_m"), "min_width_m"),
            min_length_m=_optional_positive(data.get("min_length_m"), "min_length_m"),
            level=str(data.get("level", "Ground")).strip() or "Ground",
            users=tuple(_string_list(data.get("users", []), "space users")),
        )


@dataclass(frozen=True)
class AdjacencyRequirement:
    space_a: str
    space_b: str
    relationship: str = "adjacent"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AdjacencyRequirement":
        relationship = str(data.get("relationship", "adjacent")).strip().lower()
        if relationship not in {"adjacent", "near", "separated"}:
            raise ValueError("adjacency relationship must be adjacent, near, or separated")
        return cls(str(data.get("space_a", "")).strip(), str(data.get("space_b", "")).strip(), relationship)


@dataclass(frozen=True)
class CirculationRequirement:
    origin: str
    destination: str
    min_clear_width_m: float | None = None
    accessible: bool = False
    route_type: str = "pedestrian"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CirculationRequirement":
        route_type = str(data.get("route_type", "pedestrian")).strip().lower()
        if route_type not in {"pedestrian", "accessible", "service", "vehicular", "emergency"}:
            raise ValueError("unsupported circulation route_type")
        return cls(
            origin=str(data.get("origin", "")).strip(),
            destination=str(data.get("destination", "")).strip(),
            min_clear_width_m=_optional_positive(data.get("min_clear_width_m"), "min_clear_width_m"),
            accessible=bool(data.get("accessible", False)),
            route_type=route_type,
        )


@dataclass(frozen=True)
class ArchitecturalBrief:
    project_name: str
    building_type: str = ""
    units: str = "m"
    site_area_m2: float | None = None
    site_dimensions_m: tuple[float, float] | None = None
    orientation: str = ""
    users: tuple[str, ...] = ()
    spaces: tuple[SpaceRequirement, ...] = ()
    adjacencies: tuple[AdjacencyRequirement, ...] = ()
    circulation: tuple[CirculationRequirement, ...] = ()
    constraints: dict[str, Any] = field(default_factory=dict)
    design_intent: tuple[str, ...] = ()
    existing_scene: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ArchitecturalBrief":
        if not isinstance(data, dict):
            raise ValueError("architectural brief must be a JSON object")
        units = str(data.get("units", "m")).strip().lower()
        if units not in {"m", "mm", "cm", "ft", "in"}:
            raise ValueError("units must be one of: m, mm, cm, ft, in")
        site_dimensions = data.get("site_dimensions_m")
        dimensions_tuple = None
        if site_dimensions is not None:
            if not isinstance(site_dimensions, (list, tuple)) or len(site_dimensions) != 2:
                raise ValueError("site_dimensions_m must contain [width, depth]")
            dimensions_tuple = (
                _positive(site_dimensions[0], "site width"),
                _positive(site_dimensions[1], "site depth"),
            )
        spaces_raw = data.get("spaces", [])
        if not isinstance(spaces_raw, list):
            raise ValueError("spaces must be a list")
        spaces = tuple(SpaceRequirement.from_dict(item) for item in spaces_raw)
        ids = [space.space_id for space in spaces]
        if any(not item for item in ids) or len(ids) != len(set(ids)):
            raise ValueError("every space needs a unique non-empty space_id")
        names = [space.name for space in spaces]
        if any(not item for item in names):
            raise ValueError("every space needs a non-empty name")
        known = set(ids)
        adjacencies = tuple(AdjacencyRequirement.from_dict(item) for item in data.get("adjacencies", []))
        circulation = tuple(CirculationRequirement.from_dict(item) for item in data.get("circulation", []))
        for relation in adjacencies:
            if not relation.space_a or not relation.space_b or relation.space_a == relation.space_b:
                raise ValueError("adjacency must reference two different spaces")
            if relation.space_a not in known or relation.space_b not in known:
                raise ValueError("adjacency references an unknown space_id")
        for route in circulation:
            if route.origin not in known or route.destination not in known:
                raise ValueError("circulation references an unknown space_id")
        constraints = data.get("constraints", {})
        if not isinstance(constraints, dict):
            raise ValueError("constraints must be a JSON object")
        return cls(
            project_name=str(data.get("project_name", "")).strip(),
            building_type=str(data.get("building_type", "")).strip(),
            units=units,
            site_area_m2=_optional_positive(data.get("site_area_m2"), "site_area_m2"),
            site_dimensions_m=dimensions_tuple,
            orientation=str(data.get("orientation", "")).strip(),
            users=tuple(_string_list(data.get("users", []), "users")),
            spaces=spaces,
            adjacencies=adjacencies,
            circulation=circulation,
            constraints=constraints,
            design_intent=tuple(_string_list(data.get("design_intent", []), "design_intent")),
            existing_scene=bool(data.get("existing_scene", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def completeness(self) -> dict[str, Any]:
        missing = []
        if not self.project_name:
            missing.append("project_name")
        if not self.building_type:
            missing.append("building_type")
        if self.site_dimensions_m is None:
            missing.append("site_dimensions_m (site_area_m2 alone is insufficient for layout geometry)")
        if not self.spaces:
            missing.append("spaces")
        missing_space_dimensions = [
            item.space_id for item in self.spaces
            if item.min_width_m is None or item.min_length_m is None
        ]
        if missing_space_dimensions:
            missing.append("space dimensions for: " + ", ".join(missing_space_dimensions))
        if not self.design_intent:
            missing.append("design_intent")
        return {
            "complete": not missing,
            "missing_information": missing,
            "space_count": len(self.spaces),
            "adjacency_count": len(self.adjacencies),
            "circulation_requirement_count": len(self.circulation),
        }


def _positive(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a positive number") from None
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{label} must be a positive finite number")
    return number


def _optional_positive(value: Any, label: str) -> float | None:
    return None if value is None else _positive(value, label)


def _string_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{label} must be a list of strings")
    result = [str(item).strip() for item in value]
    if any(not item for item in result):
        raise ValueError(f"{label} cannot contain empty values")
    return result
