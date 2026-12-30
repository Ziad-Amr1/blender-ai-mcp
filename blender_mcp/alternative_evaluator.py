"""Transparent numeric comparison of agent-proposed architectural alternatives."""
from __future__ import annotations

import math
from typing import Any


_DIRECTIONS = {"maximize", "minimize", "target"}


def compare_design_alternatives(payload: dict[str, Any]) -> dict[str, Any]:
    """Score alternatives against explicit numeric criteria; never infer design quality."""
    if not isinstance(payload, dict):
        raise ValueError("comparison payload must be a JSON object")
    criteria_raw = payload.get("criteria")
    alternatives_raw = payload.get("alternatives")
    if not isinstance(criteria_raw, list) or not criteria_raw:
        raise ValueError("at least one comparison criterion is required")
    if not isinstance(alternatives_raw, list) or len(alternatives_raw) < 2:
        raise ValueError("at least two design alternatives are required")

    criteria = []
    seen_metrics = set()
    for item in criteria_raw:
        metric = str(item.get("metric", "")).strip()
        if not metric or metric in seen_metrics:
            raise ValueError("each criterion needs a unique non-empty metric")
        seen_metrics.add(metric)
        direction = str(item.get("direction", "target")).strip().lower()
        if direction not in _DIRECTIONS:
            raise ValueError("criterion direction must be maximize, minimize, or target")
        weight = _finite_positive(item.get("weight", 1.0), f"weight for {metric}")
        target = _finite_number(item["target"], f"target for {metric}") if "target" in item else None
        tolerance = _finite_positive(item["tolerance"], f"tolerance for {metric}") if "tolerance" in item else None
        if direction == "target" and (target is None or tolerance is None):
            raise ValueError(f"target criteria require target and tolerance: {metric}")
        criteria.append({
            "metric": metric,
            "direction": direction,
            "weight": weight,
            "target": target,
            "tolerance": tolerance,
        })

    alternatives = []
    seen_ids = set()
    for item in alternatives_raw:
        alternative_id = str(item.get("alternative_id", "")).strip()
        name = str(item.get("name", "")).strip()
        metrics_raw = item.get("metrics", {})
        if not alternative_id or alternative_id in seen_ids:
            raise ValueError("each alternative needs a unique non-empty alternative_id")
        if not name:
            raise ValueError(f"alternative {alternative_id!r} needs a name")
        if not isinstance(metrics_raw, dict):
            raise ValueError(f"metrics for alternative {alternative_id!r} must be an object")
        seen_ids.add(alternative_id)
        metrics = {str(key): _finite_number(value, f"{alternative_id}.{key}") for key, value in metrics_raw.items()}
        missing = [criterion["metric"] for criterion in criteria if criterion["metric"] not in metrics]
        alternatives.append({
            "alternative_id": alternative_id,
            "name": name,
            "metrics": metrics,
            "missing_metrics": missing,
            "notes": str(item.get("notes", "")).strip(),
        })

    complete = [item for item in alternatives if not item["missing_metrics"]]
    incomplete = [item for item in alternatives if item["missing_metrics"]]
    if len(complete) < 2:
        return {
            "success": True,
            "status": "insufficient_data",
            "ranked_alternatives": [],
            "incomplete_alternatives": [
                {"alternative_id": item["alternative_id"], "name": item["name"], "missing_metrics": item["missing_metrics"]}
                for item in incomplete
            ],
            "message": "At least two alternatives need every required metric before a fair comparison can be calculated.",
        }

    ranges: dict[str, tuple[float, float]] = {}
    for criterion in criteria:
        values = [item["metrics"][criterion["metric"]] for item in complete]
        ranges[criterion["metric"]] = (min(values), max(values))

    ranked = []
    for alternative in complete:
        breakdown = []
        weighted_total = 0.0
        total_weight = 0.0
        for criterion in criteria:
            metric = criterion["metric"]
            value = alternative["metrics"][metric]
            direction = criterion["direction"]
            low, high = ranges[metric]
            if direction == "target":
                deviation_ratio = abs(value - criterion["target"]) / criterion["tolerance"]
                score = max(0.0, 100.0 * (1.0 - deviation_ratio))
            elif math.isclose(low, high):
                score = 100.0
            elif direction == "maximize":
                score = 100.0 * (value - low) / (high - low)
            else:
                score = 100.0 * (high - value) / (high - low)
            weight = criterion["weight"]
            weighted_total += score * weight
            total_weight += weight
            breakdown.append({
                "metric": metric,
                "value": value,
                "direction": direction,
                "weight": weight,
                "score": round(score, 2),
            })
        ranked.append({
            "alternative_id": alternative["alternative_id"],
            "name": alternative["name"],
            "score": round(weighted_total / total_weight, 2) if total_weight else 0.0,
            "criteria": breakdown,
            "notes": alternative["notes"],
        })

    ranked.sort(key=lambda item: (-item["score"], item["alternative_id"]))
    return {
        "success": True,
        "status": "compared",
        "ranked_alternatives": ranked,
        "incomplete_alternatives": [
            {"alternative_id": item["alternative_id"], "name": item["name"], "missing_metrics": item["missing_metrics"]}
            for item in incomplete
        ],
        "method": "weighted normalized score over supplied numeric criteria",
        "limitations": [
            "Scores are only as meaningful as the criteria, weights, targets, tolerances, and measurements supplied by the agent or user.",
            "The comparison does not evaluate aesthetics, context, functionality, code compliance, structural safety, or constructability unless explicit validated metrics represent them.",
            "Minimize/maximize criteria are normalized relative to the alternatives in this comparison; adding another alternative can change relative scores.",
        ],
    }


def _finite_number(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a finite number") from None
    if not math.isfinite(number):
        raise ValueError(f"{label} must be a finite number")
    return number


def _finite_positive(value: Any, label: str) -> float:
    number = _finite_number(value, label)
    if number <= 0:
        raise ValueError(f"{label} must be positive")
    return number
