"""General architectural requirement and analysis evidence contracts.

Requirement levels keep normative standards, project-defined targets, and
non-binding advice distinct. Evidence records where a result came from and
what it does not prove.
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
        if not isinstance(self.metric, str) or not self.metric.strip():
            raise ValueError("requirement metric is required")
        if not math.isfinite(float(self.value)):
            raise ValueError("requirement value must be finite")
        if not isinstance(self.unit, str) or not self.unit.strip():
            raise ValueError("requirement unit is required")
        if self.level not in {"normative", "project-target", "advisory"}:
            raise ValueError("level must be normative, project-target, or advisory")
        if self.reference is not None and not isinstance(self.reference, str):
            raise ValueError("requirement reference must be a string")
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
        for label, value in (
            ("engine", self.engine),
            ("provenance", self.provenance),
            ("result_kind", self.result_kind),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"evidence {label} is required")
        if not isinstance(self.native_result, bool):
            raise ValueError("native_result must be a boolean")

    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "warnings": list(self.warnings),
            "limitations": list(self.limitations),
        }
