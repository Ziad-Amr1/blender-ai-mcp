"""Serializable workflow checkpoints and compact tool-result evidence."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from typing import Any


@dataclass(frozen=True)
class TaskCheckpoint:
    task_id: str
    goal: str
    status: str = "planned"
    completed: tuple[str, ...] = ()
    decisions: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    next_action: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "completed": list(self.completed),
            "decisions": list(self.decisions),
            "constraints": list(self.constraints),
            "blockers": list(self.blockers),
        }


class WorkflowSession:
    """Small resumable state holder that avoids replaying full tool payloads."""

    def __init__(
        self,
        checkpoint: TaskCheckpoint,
        *,
        task_rules: tuple[str, ...] = (),
        recent_events: tuple[dict[str, Any], ...] = (),
        max_events: int = 5,
    ) -> None:
        if max_events < 0:
            raise ValueError("max_events must be >= 0")
        self.checkpoint = checkpoint
        self.task_rules = tuple(dict.fromkeys(rule.strip() for rule in task_rules if rule.strip()))
        self.recent_events = list(recent_events)[-max_events:] if max_events else []
        self.max_events = max_events

    def record_tool_result(
        self,
        *,
        tool: str,
        status: str,
        summary: str,
        provenance: str | None = None,
        warnings: tuple[str, ...] = (),
        artifact_refs: tuple[str, ...] = (),
    ) -> None:
        """Keep concise evidence rather than unbounded raw tool outputs."""
        event = {
            "type": "tool_result",
            "tool": tool[:120],
            "status": status[:80],
            "summary": summary[:600],
            "provenance": provenance[:160] if provenance else None,
            "warnings": [item[:300] for item in warnings[:10]],
            "artifact_refs": [item[:300] for item in artifact_refs[:10]],
        }
        if self.max_events:
            self.recent_events.append(event)
            self.recent_events = self.recent_events[-self.max_events:]

    def update_checkpoint(
        self,
        *,
        status: str | None = None,
        completed: tuple[str, ...] | None = None,
        decisions: tuple[str, ...] | None = None,
        constraints: tuple[str, ...] | None = None,
        blockers: tuple[str, ...] | None = None,
        next_action: str | None = None,
    ) -> TaskCheckpoint:
        changes = {
            key: value
            for key, value in {
                "status": status,
                "completed": completed,
                "decisions": decisions,
                "constraints": constraints,
                "blockers": blockers,
                "next_action": next_action,
            }.items()
            if value is not None
        }
        self.checkpoint = replace(self.checkpoint, **changes)
        return self.checkpoint

    def snapshot(self) -> dict[str, Any]:
        return {
            "checkpoint": self.checkpoint.to_dict(),
            "task_rules": list(self.task_rules),
            "recent_events": list(self.recent_events),
            "max_events": self.max_events,
        }

    def compact_context(self) -> str:
        return json.dumps(self.snapshot(), ensure_ascii=False, separators=(",", ":"))
