"""Structured operations engine for Blender AI MCP.

Provides typed operation contracts, argument validation, capability discovery,
and normalized execution results without relying on arbitrary Python execution.
"""

from .contracts import (
    MutationKind,
    OperationRequest,
    OperationResult,
    OperationSpec,
    OperationValidationError,
)
from .registry import OperationRegistry, get_default_registry

__all__ = [
    "MutationKind",
    "OperationRequest",
    "OperationResult",
    "OperationSpec",
    "OperationValidationError",
    "OperationRegistry",
    "get_default_registry",
]
