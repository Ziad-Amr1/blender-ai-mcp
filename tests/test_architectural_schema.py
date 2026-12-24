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
