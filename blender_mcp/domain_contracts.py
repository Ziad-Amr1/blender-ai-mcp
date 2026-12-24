"""Cross-backend requirement and evidence contracts.

Lighting targets are tagged so normative requirements, project targets and
advisory preferences cannot be silently conflated. Evidence carries provenance
so external estimates are never presented as native application results.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Literal


RequirementLevel = Literal["normative", "project-target", "advisory"]
LIGHTING_METRICS = frozenset({
    "illuminance_avg",
    "uniformity_u0",
    "ugr",
    "lpd_w_m2",
    "color_temperature_k",
    "color_rendering_index",
})


@dataclass(frozen=True)
class RequirementTarget:
    metric: str
    value: float
    unit: str
    level: RequirementLevel
    reference: str | None = None

    def __post_init__(self) -> None:
        if self.metric not in LIGHTING_METRICS:
            raise ValueError(f"unsupported lighting metric: {self.metric!r}")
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

    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "warnings": list(self.warnings),
            "limitations": list(self.limitations),
        }
