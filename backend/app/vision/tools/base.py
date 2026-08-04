from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass
class ROIGeometry:
    shape_type: str
    x: float
    y: float
    width: float
    height: float
    rotation: float = 0.0
    points: list[list[float]] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "shape_type": self.shape_type,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "rotation": self.rotation,
            "points": self.points,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ROIGeometry":
        return cls(
            shape_type=data.get("shape_type", "rectangle"),
            x=float(data.get("x", 0)),
            y=float(data.get("y", 0)),
            width=float(data.get("width", 0)),
            height=float(data.get("height", 0)),
            rotation=float(data.get("rotation", 0)),
            points=data.get("points"),
        )


@dataclass
class ToolExecutionContext:
    reference_image: np.ndarray | None = None
    reference_roi: np.ndarray | None = None
    alignment_matrix: np.ndarray | None = None
    pixel_to_mm: float = 0.1
    previous_results: dict[str, "ToolResultData"] = field(default_factory=dict)
    global_context: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResultData:
    tool_id: str
    tool_name: str
    tool_type: str
    result: str
    confidence: float | None = None
    score: float | None = None
    diagnostic_message: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    execution_time_ms: float = 0.0
    skipped: bool = False
    skip_reason: str | None = None
    evidence: dict[str, np.ndarray] = field(default_factory=dict)

    def serialize(self) -> dict[str, Any]:
        return {
            "tool_id": self.tool_id,
            "tool_name": self.tool_name,
            "tool_type": self.tool_type,
            "result": self.result,
            "confidence": self.confidence,
            "score": self.score,
            "diagnostic_message": self.diagnostic_message,
            "data": self.data,
            "execution_time_ms": self.execution_time_ms,
            "skipped": self.skipped,
            "skip_reason": self.skip_reason,
        }


class InspectionToolBase(ABC):
    tool_type: str = "base"
    enabled: bool = True

    def __init__(
        self,
        tool_id: str,
        name: str,
        parameters: dict[str, Any] | None = None,
        enabled: bool = True,
        fail_behavior: str = "continue",
        run_condition: str = "always",
        condition_params: dict[str, Any] | None = None,
        max_execution_ms: int = 5000,
    ):
        self.tool_id = tool_id
        self.name = name
        self.parameters = parameters or {}
        self.enabled = enabled
        self.fail_behavior = fail_behavior
        self.run_condition = run_condition
        self.condition_params = condition_params or {}
        self.max_execution_ms = max_execution_ms

    def validate_configuration(self) -> list[str]:
        return []

    def should_run(self, context: ToolExecutionContext) -> tuple[bool, str | None]:
        if not self.enabled:
            return False, "Tool disabled"

        if self.run_condition == "always":
            return True, None

        if self.run_condition == "if_previous_ok":
            if not context.previous_results:
                return False, "No previous results"
            last = list(context.previous_results.values())[-1]
            if last.result not in ("OK", "present"):
                return False, f"Previous result was {last.result}"
            return True, None

        if self.run_condition == "if_present":
            for result in context.previous_results.values():
                if result.tool_type == "presence" and result.result == "present":
                    return True, None
            return False, "Object not present"

        if self.run_condition == "if_inconclusive":
            for result in context.previous_results.values():
                if result.result in ("INCONCLUSIVE", "inconclusive"):
                    return True, None
            return False, "No inconclusive result"

        if self.run_condition == "if_confidence_below":
            threshold = self.condition_params.get("threshold", 0.7)
            for result in context.previous_results.values():
                if result.confidence is not None and result.confidence < threshold:
                    return True, None
            return False, "Confidence above threshold"

        return True, None

    @abstractmethod
    def execute(
        self,
        image: np.ndarray,
        roi_geometry: ROIGeometry,
        context: ToolExecutionContext,
    ) -> ToolResultData:
        ...

    def generate_evidence(self, result: ToolResultData) -> dict[str, np.ndarray]:
        return result.evidence

    def serialize_result(self, result: ToolResultData) -> dict[str, Any]:
        return result.serialize()
