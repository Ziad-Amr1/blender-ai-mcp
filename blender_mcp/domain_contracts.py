"""Typed architectural requirements and analysis provenance contracts.

Requirement levels keep external standards, project-defined targets, and
non-binding advice distinct. Analysis evidence records where a result came
from and what it does not prove.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Literal


RequirementLevel = Literal["normative", "project-target", "advisory"]


@dataclass(frozen=True)
class RequirementTarget:
    metric: str
    value: float
    unit: str
    level: RequirementLevel
    reference: str | None = None

    def __post_init__(self) -> None:
        if not self.metric.strip():
            raise ValueError("requirement metric is required")
        if not math.isfinite(float(self.value)):
            raise ValueError("requirement value must be finite")
        if not self.unit.strip():
            raise ValueError("requirement unit is required")
        if self.level not in {"normative", "project-target", "advisory"}:
            raise ValueError("level must be normative, project-target, or advisory")
        if self.level == "normative" and not (self.reference or "").strip():
            raise ValueError("normative requirements require a reference")


@dataclass(frozen=True)
class AnalysisEvidence:
    engine: str
    provenance: str
    result_kind: str
    native_result: bool
    warnings: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.engine.strip():
            raise ValueError("evidence engine is required")
        if not self.provenance.strip():
            raise ValueError("evidence provenance is required")
        if not self.result_kind.strip():
            raise ValueError("evidence result_kind is required")

    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "warnings": list(self.warnings),
            "limitations": list(self.limitations),
        }
