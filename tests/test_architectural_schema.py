import pytest

from blender_mcp.architectural_schema import ArchitecturalBrief


def base_brief():
    return {
        "project_name": "Community Hub",
        "building_type": "Community Center",
        "site_dimensions_m": [40, 30],
        "users": ["visitors", "staff"],
        "spaces": [
            {"space_id": "lobby", "name": "Lobby", "area_m2": 80, "min_width_m": 8, "min_length_m": 10},
            {"space_id": "classroom", "name": "Classroom", "min_width_m": 6, "min_length_m": 8},
        ],
        "adjacencies": [{"space_a": "lobby", "space_b": "classroom", "relationship": "near"}],
        "circulation": [{"origin": "lobby", "destination": "classroom", "min_clear_width_m": 1.8}],
        "design_intent": ["daylit", "flexible"],
    }


def test_brief_normalizes_spaces_and_relations():
    brief = ArchitecturalBrief.from_dict(base_brief())
    assert brief.spaces[0].space_id == "lobby"
    assert brief.adjacencies[0].relationship == "near"
    assert brief.completeness()["complete"] is True


def test_duplicate_space_ids_are_rejected():
    data = base_brief()
    data["spaces"][1]["space_id"] = "lobby"
    with pytest.raises(ValueError, match="unique"):
        ArchitecturalBrief.from_dict(data)


def test_unknown_adjacency_reference_is_rejected():
    data = base_brief()
    data["adjacencies"][0]["space_b"] = "unknown"
    with pytest.raises(ValueError, match="unknown space_id"):
        ArchitecturalBrief.from_dict(data)


def test_negative_dimension_is_rejected():
    data = base_brief()
    data["site_dimensions_m"] = [40, -5]
    with pytest.raises(ValueError, match="positive"):
        ArchitecturalBrief.from_dict(data)


def test_area_alone_does_not_define_a_space_footprint():
    data = base_brief()
    data["spaces"][0].pop("min_width_m", None)
    data["spaces"][0].pop("min_length_m", None)
    brief = ArchitecturalBrief.from_dict(data)
    assert "space dimensions for: lobby" in brief.completeness()["missing_information"]


def test_incomplete_brief_reports_missing_information():
    brief = ArchitecturalBrief.from_dict({"project_name": "Test"})
    completeness = brief.completeness()
    assert completeness["complete"] is False
    assert "spaces" in completeness["missing_information"]



def test_building_levels_and_space_level_references_are_validated():
    data = base_brief()
    data["levels"] = [
        {"level_id": "L0", "name": "Ground", "elevation_m": 0, "floor_to_floor_m": 4.2},
        {"level_id": "L1", "name": "First", "elevation_m": 4.2, "floor_to_floor_m": 3.6},
    ]
    data["spaces"][0]["level"] = "L0"
    brief = ArchitecturalBrief.from_dict(data)
    assert len(brief.levels) == 2
    assert brief.spaces[0].level == "L0"
    assert brief.completeness()["level_count"] == 2


def test_unknown_space_level_is_rejected_when_levels_are_declared():
    data = base_brief()
    data["levels"] = [{"level_id": "L0", "name": "Ground", "elevation_m": 0}]
    data["spaces"][0]["level"] = "Roof"
    with pytest.raises(ValueError, match="unknown building levels"):
        ArchitecturalBrief.from_dict(data)


def test_normative_requirement_requires_reference():
    data = base_brief()
    data["requirements"] = [{"metric": "corridor_width", "value": 1.8, "unit": "m", "level": "normative"}]
    with pytest.raises(ValueError, match="reference"):
        ArchitecturalBrief.from_dict(data)


def test_requirement_levels_and_references_are_preserved():
    data = base_brief()
    data["requirements"] = [
        {"metric": "corridor_width", "value": 1.8, "unit": "m", "level": "normative", "reference": "Project code schedule"},
        {"metric": "lobby_area", "value": 80, "unit": "m2", "level": "project-target"},
    ]
    brief = ArchitecturalBrief.from_dict(data)
    assert brief.requirements[0].level == "normative"
    assert brief.requirements[0].reference == "Project code schedule"
    assert brief.requirements[1].level == "project-target"
    assert brief.completeness()["quantitative_requirement_count"] == 2
