"""Atomic JSON workflow persistence for long-running architectural tasks."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from threading import RLock
from typing import Any
from uuid import uuid4


_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_ALLOWED_STATUSES = {"planned", "in_progress", "blocked", "completed"}
_MAX_WORKFLOW_BYTES = 2 * 1024 * 1024
_LOCK = RLock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_root() -> Path:
    configured = os.environ.get("BLENDER_WORKFLOW_DIR")
    return Path(configured).expanduser() if configured else Path.home() / ".blender-ai-mcp" / "workflows"


class WorkflowStore:
    """Stores bounded JSON checkpoints outside the Blender project file."""

    def __init__(self, root: str | Path | None = None, max_history: int = 100):
        if max_history < 1:
            raise ValueError("max_history must be >= 1")
        self.root = Path(root).expanduser() if root is not None else _default_root()
        self.max_history = max_history

    def create(self, brief: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
        task_id = uuid4().hex
        now = _now()
        record = {
            "schema_version": 1,
            "task_id": task_id,
            "created_at": now,
            "updated_at": now,
            "status": "planned",
            "brief": brief,
            "plan": plan,
            "completed_steps": [],
            "decisions": [],
            "constraints": [],
            "blockers": [],
            "next_action": ((plan.get("steps") or [{}])[0] or {}).get("step_id"),
            "history": [{"at": now, "event": "created", "summary": "Architectural task plan created."}],
        }
        self._write(task_id, record)
        return record

    def get(self, task_id: str) -> dict[str, Any]:
        path = self._path(task_id)
        with _LOCK:
            if not path.exists():
                raise KeyError(f"workflow {task_id!r} was not found")
            if path.stat().st_size > _MAX_WORKFLOW_BYTES:
                raise ValueError("workflow record exceeds the maximum supported size")
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(f"workflow record could not be read: {exc}") from exc
        if record.get("task_id") != task_id or record.get("schema_version") != 1:
            raise ValueError("workflow record identity or schema version is invalid")
        return record

    def update(
        self,
        task_id: str,
        *,
        status: str | None = None,
        completed_steps: list[str] | None = None,
        decisions: list[str] | None = None,
        constraints: list[str] | None = None,
        blockers: list[str] | None = None,
        next_action: str | None = None,
        summary: str | None = None,
    ) -> dict[str, Any]:
        record = self.get(task_id)
        if status is not None:
            if status not in _ALLOWED_STATUSES:
                raise ValueError(f"status must be one of: {', '.join(sorted(_ALLOWED_STATUSES))}")
            record["status"] = status
        for key, value in (
            ("completed_steps", completed_steps),
            ("decisions", decisions),
            ("constraints", constraints),
            ("blockers", blockers),
        ):
            if value is not None:
                record[key] = _clean_strings(value, key)
        if next_action is not None:
            record["next_action"] = next_action.strip() or None
        now = _now()
        record["updated_at"] = now
        record.setdefault("history", []).append({
            "at": now,
            "event": "updated",
            "summary": (summary or "Workflow checkpoint updated.")[:500],
        })
        record["history"] = record["history"][-self.max_history:]
        self._write(task_id, record)
        return record

    def _path(self, task_id: str) -> Path:
        if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
            raise ValueError("task_id contains unsupported characters or is too long")
        return self.root / f"{task_id}.json"

    def _write(self, task_id: str, record: dict[str, Any]) -> None:
        path = self._path(task_id)
        payload = json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False)
        encoded = payload.encode("utf-8")
        if len(encoded) > _MAX_WORKFLOW_BYTES:
            raise ValueError("workflow record exceeds the maximum supported size")
        with _LOCK:
            self.root.mkdir(parents=True, exist_ok=True)
            descriptor, temp_name = tempfile.mkstemp(prefix=f".{task_id}-", suffix=".tmp", dir=self.root)
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(encoded)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, path)
            finally:
                try:
                    os.unlink(temp_name)
                except FileNotFoundError:
                    pass


def _clean_strings(values: list[str], label: str) -> list[str]:
    if not isinstance(values, list):
        raise ValueError(f"{label} must be a list of strings")
    cleaned = [str(value).strip()[:500] for value in values]
    if any(not value for value in cleaned):
        raise ValueError(f"{label} cannot contain empty values")
    return list(dict.fromkeys(cleaned))
