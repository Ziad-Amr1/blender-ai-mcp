import json

from blender_mcp.workflow_state import TaskCheckpoint, WorkflowSession


def test_checkpoint_preserves_decisions_and_recent_events_are_bounded():
    session = WorkflowSession(
        TaskCheckpoint(
            task_id="task-01",
            goal="Generate and verify an architectural facade",
            decisions=("Use a repeated fin module",),
            constraints=("Keep the original scene objects",),
        ),
        task_rules=(" Preserve dimensions ", "Preserve dimensions"),
        max_events=2,
    )
    for index in range(4):
        session.record_tool_result(
            tool="geometry_tool",
            status="ok",
            summary=f"completed-{index}",
            provenance="blender-live-scene",
        )
    compact = json.loads(session.compact_context())
    assert compact["checkpoint"]["constraints"] == ["Keep the original scene objects"]
    assert compact["task_rules"] == ["Preserve dimensions"]
    assert [event["summary"] for event in compact["recent_events"]] == ["completed-2", "completed-3"]


def test_checkpoint_updates_only_supplied_fields():
    session = WorkflowSession(TaskCheckpoint(task_id="a", goal="b", blockers=("waiting for dimensions",)))
    checkpoint = session.update_checkpoint(status="in_progress", next_action="Inspect the active scene")
    assert checkpoint.status == "in_progress"
    assert checkpoint.blockers == ("waiting for dimensions",)
    assert checkpoint.next_action == "Inspect the active scene"


def test_checkpoint_can_store_completed_steps_and_warnings():
    session = WorkflowSession(TaskCheckpoint(task_id="b", goal="Create a test facade"))
    session.update_checkpoint(completed=("Inspect scene", "Create wall"), status="completed")
    session.record_tool_result(
        tool="blender_validate_scene",
        status="warning",
        summary="One object has unapplied scale",
        warnings=("Object Wall_A scale is not applied.",),
    )
    compact = json.loads(session.compact_context())
    assert compact["checkpoint"]["completed"] == ["Inspect scene", "Create wall"]
    assert compact["recent_events"][0]["warnings"] == ["Object Wall_A scale is not applied."]
