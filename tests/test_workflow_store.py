import json

import pytest

from blender_mcp.workflow_store import WorkflowStore


def test_workflow_is_created_persisted_and_updated(tmp_path):
    store = WorkflowStore(tmp_path)
    record = store.create(
        {"project_name": "Studio"},
        {"steps": [{"step_id": "inspect_scene"}]},
    )
    task_id = record["task_id"]
    loaded = store.get(task_id)
    assert loaded["brief"]["project_name"] == "Studio"
    assert loaded["next_action"] == "inspect_scene"

    updated = store.update(
        task_id,
        status="in_progress",
        completed_steps=["inspect_scene"],
        decisions=["Preserve existing geometry"],
        next_action="model_spaces",
        summary="Scene inspection completed.",
    )
    reloaded = store.get(task_id)
    assert reloaded["status"] == "in_progress"
    assert reloaded["completed_steps"] == ["inspect_scene"]
    assert reloaded["decisions"] == ["Preserve existing geometry"]
    assert updated["history"][-1]["summary"] == "Scene inspection completed."


def test_workflow_rejects_path_traversal_and_invalid_status(tmp_path):
    store = WorkflowStore(tmp_path)
    with pytest.raises(ValueError, match="task_id"):
        store.get("../outside")
    record = store.create({}, {"steps": []})
    with pytest.raises(ValueError, match="status"):
        store.update(record["task_id"], status="approved")


def test_empty_plan_steps_are_supported(tmp_path):
    store = WorkflowStore(tmp_path)
    record = store.create({}, {"steps": []})
    assert record["next_action"] is None


def test_history_is_bounded(tmp_path):
    store = WorkflowStore(tmp_path, max_history=3)
    record = store.create({}, {"steps": []})
    for index in range(5):
        store.update(record["task_id"], summary=f"event-{index}")
    loaded = store.get(record["task_id"])
    assert len(loaded["history"]) == 3
    assert loaded["history"][-1]["summary"] == "event-4"
