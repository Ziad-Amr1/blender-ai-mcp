"""Serializable workflow checkpoints and compact execution evidence.

This module borrows the checkpointing and concise event model used by the
separate DIALux agent project. It is in-memory/serializable only; durable storage
and approval-token lifecycle are intentionally not claimed here.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from typing import Any

VALID_WORKFLOW_STATUSES = (
    "planned",
    "ready",
    "running",
    "completed",
    "failed",
    "blocked",
    "cancelled",
)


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
    user_action_required: str | None = None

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
        system_rules: tuple[str, ...] = (),
        recent_events: tuple[dict[str, Any], ...] = (),
        max_events: int = 5,
    ) -> None:
        if max_events < 0:
            raise ValueError("max_events must be >= 0")
        self.checkpoint = checkpoint
        self.system_rules = tuple(dict.fromkeys(rule.strip() for rule in system_rules if rule.strip()))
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
        """Persist only a concise summary, provenance, warnings and artifact references."""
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
        user_action_required: str | None = None,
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
                "user_action_required": user_action_required,
            }.items()
            if value is not None
        }
        self.checkpoint = replace(self.checkpoint, **changes)
        return self.checkpoint

    def snapshot(self) -> dict[str, Any]:
        return {
            "checkpoint": self.checkpoint.to_dict(),
            "system_rules": list(self.system_rules),
            "recent_events": list(self.recent_events),
            "max_events": self.max_events,
        }

    def compact_context(self) -> str:
        return json.dumps(self.snapshot(), ensure_ascii=False, separators=(",", ":"))


def canonical_action_hash(actions: list[dict[str, Any]]) -> str:
    """Stable SHA-256 over action data; this is a hash primitive, not an approval token."""
    canonical = json.dumps(
        actions,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
