from blender_mcp.architectural_qa import validate_architecture


def test_required_spaces_and_tagged_floor_area_are_checked():
    brief = {
        "project_name": "Hub",
        "spaces": [{"space_id": "lobby", "name": "Lobby", "area_m2": 20}],
    }
    scene = {
        "objects": [{
            "name": "Lobby_Floor",
            "type": "MESH",
            "dimensions": [5, 4, 0.2],
            "world_bounds": {"min": [0, 0, 0], "max": [5, 4, 0.2]},
            "custom_properties": {"ai_space_id": "lobby", "ai_role": "space_floor"},
        }]
    }
    result = validate_architecture(brief, scene)
    assert result["success"] is True
    assert any(item["check"] == "space_presence" and item["status"] == "pass" for item in result["checks"])
    assert any(item["check"] == "space_area" and item["status"] == "pass" for item in result["checks"])


def test_missing_space_is_reported_without_claiming_compliance():
    brief = {"project_name": "Hub", "spaces": [{"space_id": "lab", "name": "Lab"}]}
    result = validate_architecture(brief, {"objects": []})
    assert result["issue_count"] == 1
    assert result["issues"][0]["severity"] == "error"
    assert "does not certify" in " ".join(result["limitations"])


def test_adjacency_is_reported_as_proxy_not_pass_fail():
    brief = {
        "project_name": "Hub",
        "spaces": [
            {"space_id": "a", "name": "A"},
            {"space_id": "b", "name": "B"},
        ],
        "adjacencies": [{"space_a": "a", "space_b": "b", "relationship": "adjacent"}],
    }
    scene = {"objects": [
        {"name": "A", "world_bounds": {"min": [0, 0, 0], "max": [1, 1, 1]}, "custom_properties": {"ai_space_id": "a"}},
        {"name": "B", "world_bounds": {"min": [2, 0, 0], "max": [3, 1, 1]}, "custom_properties": {"ai_space_id": "b"}},
    ]}
    result = validate_architecture(brief, scene)
    item = next(entry for entry in result["checks"] if entry["check"] == "adjacency")
    assert item["status"] == "measured_proxy"
    assert "does not prove" in item["message"]
