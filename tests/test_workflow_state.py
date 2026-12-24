import json

import pytest

from blender_mcp.workflow_state import TaskCheckpoint, WorkflowSession, canonical_action_hash


def test_checkpoint_preserves_decisions_and_recent_events_are_bounded():
    session = WorkflowSession(
        TaskCheckpoint(
            task_id="task-01",
            goal="Generate and verify an architectural facade",
            decisions=("Use Sculta for procedural geometry",),
            constraints=("Do not modify the original scene",),
        ),
        system_rules=(" Keep approval boundaries ", "Keep approval boundaries"),
        max_events=2,
    )
    for index in range(4):
        session.record_tool_result(
            tool="geometry_tool",
            status="ok",
            summary=f"completed-{index}",
            provenance="sculta-pipe",
        )
    compact = json.loads(session.compact_context())
    assert compact["checkpoint"]["constraints"] == ["Do not modify the original scene"]
    assert compact["system_rules"] == ["Keep approval boundaries"]
    assert [event["summary"] for event in compact["recent_events"]] == ["completed-2", "completed-3"]


def test_checkpoint_updates_only_supplied_fields():
    session = WorkflowSession(TaskCheckpoint(task_id="a", goal="b", blockers=("waiting",)))
    checkpoint = session.update_checkpoint(status="blocked", next_action="Connect provider")
    assert checkpoint.status == "blocked"
    assert checkpoint.blockers == ("waiting",)
    assert checkpoint.next_action == "Connect provider"


def test_action_hash_is_stable_across_key_order():
    first = [{"name": "wall", "parameters": {"height": 3, "width": 5}}]
    second = [{"parameters": {"width": 5, "height": 3}, "name": "wall"}]
    assert canonical_action_hash(first) == canonical_action_hash(second)


def test_action_hash_rejects_non_json_nonfinite_values():
    with pytest.raises(ValueError):
        canonical_action_hash([{"value": float("nan")}])
