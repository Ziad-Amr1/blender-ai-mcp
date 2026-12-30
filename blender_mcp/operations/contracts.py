"""Typed operation contracts and result envelopes for structured Blender operations."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence


class MutationKind(str, Enum):
    """Classification of how an operation affects Blender scene or filesystem state."""

    READ_ONLY = "read_only"
    CREATE = "create"
    MODIFY = "modify"
    DELETE = "delete"
    RENDER = "render"
    IO = "io"
    RECOVERY = "recovery"


class OperationValidationError(ValueError):
    """Raised when an operation name or its parameters fail contract validation."""

    def __init__(self, message: str, error_code: str = "INVALID_PARAMS") -> None:
        super().__init__(message)
        self.error_code = error_code


@dataclass(frozen=True)
class OperationSpec:
    """Declarative specification for an approved structured Blender operation."""

    name: str
    category: str
    mutation_kind: MutationKind
    description: str
    version: str = "1.0.0"
    required_fields: Sequence[str] = field(default_factory=tuple)
    optional_fields: Sequence[str] = field(default_factory=tuple)
    validator: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None

    def to_schema_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "category": self.category,
            "mutation_kind": self.mutation_kind.value,
            "description": self.description,
            "required_fields": list(self.required_fields),
            "optional_fields": list(self.optional_fields),
        }


@dataclass(frozen=True)
class OperationRequest:
    """Validated structured operation invocation request."""

    operation: str
    params: Dict[str, Any] = field(default_factory=dict)
    op_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timeout: float = 60.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "op_id": self.op_id,
            "operation": self.operation,
            "params": self.params,
            "timeout": self.timeout,
        }


@dataclass
class OperationResult:
    """Normalized structured result returned by every native operation."""

    op_id: str
    operation: str
    success: bool
    mutation_kind: str = MutationKind.READ_ONLY.value
    data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    error_code: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    duration_ms: float = 0.0
    is_main_thread: Optional[bool] = None
    executed_on_thread: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "op_id": self.op_id,
            "operation": self.operation,
            "success": self.success,
            "mutation_kind": self.mutation_kind,
            "data": self.data,
            "warnings": self.warnings,
            "duration_ms": round(self.duration_ms, 3),
        }
        if self.error is not None:
            payload["error"] = self.error
        if self.error_code is not None:
            payload["error_code"] = self.error_code
        if self.is_main_thread is not None:
            payload["is_main_thread"] = self.is_main_thread
        if self.executed_on_thread is not None:
            payload["executed_on_thread"] = self.executed_on_thread
        return payload


# --- Shared validation helpers ---


def require_non_empty_str(params: Dict[str, Any], key: str) -> str:
    val = params.get(key)
    if not isinstance(val, str) or not val.strip():
        raise OperationValidationError(f"'{key}' must be a non-empty string.", "INVALID_STRING")
    return val.strip()


def validate_vec3(
    val: Any,
    key: str,
    *,
    positive_only: bool = False,
    allow_none: bool = False,
) -> Optional[List[float]]:
    if val is None:
        if allow_none:
            return None
        raise OperationValidationError(f"'{key}' must be a 3-element numeric vector.", "INVALID_VECTOR")
    if not isinstance(val, (list, tuple)) or len(val) != 3:
        raise OperationValidationError(f"'{key}' must have exactly 3 numeric elements.", "INVALID_VECTOR")
    out: List[float] = []
    for item in val:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise OperationValidationError(f"'{key}' elements must be numeric.", "INVALID_VECTOR")
        fval = float(item)
        if not math.isfinite(fval):
            raise OperationValidationError(f"'{key}' elements must be finite.", "INVALID_VECTOR")
        if positive_only and fval <= 0.0:
            raise OperationValidationError(f"'{key}' elements must be > 0.", "INVALID_RANGE")
        out.append(fval)
    return out


def validate_finite_number(
    val: Any,
    key: str,
    *,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise OperationValidationError(f"'{key}' must be numeric.", "INVALID_NUMBER")
    fval = float(val)
    if not math.isfinite(fval):
        raise OperationValidationError(f"'{key}' must be finite.", "INVALID_NUMBER")
    if min_val is not None and fval < min_val:
        raise OperationValidationError(f"'{key}' must be >= {min_val}.", "INVALID_RANGE")
    if max_val is not None and fval > max_val:
        raise OperationValidationError(f"'{key}' must be <= {max_val}.", "INVALID_RANGE")
    return fval


def validate_int(
    val: Any,
    key: str,
    *,
    min_val: Optional[int] = None,
    max_val: Optional[int] = None,
) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise OperationValidationError(f"'{key}' must be an integer.", "INVALID_INT")
    if min_val is not None and val < min_val:
        raise OperationValidationError(f"'{key}' must be >= {min_val}.", "INVALID_RANGE")
    if max_val is not None and val > max_val:
        raise OperationValidationError(f"'{key}' must be <= {max_val}.", "INVALID_RANGE")
    return val
