import random
import time
from typing import Any

import cv2
import numpy as np

from app.vision.tools.base import (
    InspectionToolBase,
    ROIGeometry,
    ToolExecutionContext,
    ToolResultData,
)
from app.vision.tools.presence import extract_roi


class AIClassificationTool(InspectionToolBase):
    """Fictitious AI classifier - simulates ONNX inference without requiring a model."""

    tool_type = "ai_classification"

    def execute(
        self,
        image: np.ndarray,
        roi_geometry: ROIGeometry,
        context: ToolExecutionContext,
    ) -> ToolResultData:
        start = time.perf_counter()
        roi = extract_roi(image, roi_geometry)

        if roi.size == 0:
            return ToolResultData(
                tool_id=self.tool_id,
                tool_name=self.name,
                tool_type=self.tool_type,
                result="INCONCLUSIVE",
                diagnostic_message="ROI inválida para IA",
                execution_time_ms=(time.perf_counter() - start) * 1000,
            )

        classes = self.parameters.get(
            "classes",
            ["normal", "damaged", "displaced", "wrong_polarity", "insufficient_solder"],
        )
        min_confidence = float(self.parameters.get("min_confidence", 0.7))
        simulate_defect = self.parameters.get("simulate_defect", False)

        # Simulate inference delay
        time.sleep(0.05)

        if simulate_defect:
            predicted_class = random.choice(classes[1:])
            confidence = random.uniform(0.75, 0.95)
        else:
            predicted_class = "normal"
            confidence = random.uniform(0.85, 0.99)

        if confidence < min_confidence:
            result_str = "INCONCLUSIVE"
            message = f"Baixa confiança ({confidence:.2f}) para classe '{predicted_class}'"
        elif predicted_class == "normal":
            result_str = "OK"
            message = f"Classificação: {predicted_class} ({confidence:.2f})"
        else:
            result_str = "NOK"
            message = f"Defeito detectado: {predicted_class} ({confidence:.2f})"

        # Generate fake heatmap
        h, w = roi.shape[:2]
        heatmap = np.zeros((h, w), dtype=np.float32)
        if predicted_class != "normal":
            cx, cy = w // 2, h // 2
            cv2.circle(heatmap, (cx, cy), min(w, h) // 4, 1.0, -1)
            heatmap = cv2.GaussianBlur(heatmap, (15, 15), 0)
        heatmap_colored = cv2.applyColorMap((heatmap * 255).astype(np.uint8), cv2.COLORMAP_JET)

        return ToolResultData(
            tool_id=self.tool_id,
            tool_name=self.name,
            tool_type=self.tool_type,
            result=result_str,
            confidence=confidence,
            score=confidence,
            diagnostic_message=message,
            data={
                "predicted_class": predicted_class,
                "classes": classes,
                "is_fictitious": True,
                "model_version": self.parameters.get("model_version", "demo-1.0"),
            },
            execution_time_ms=(time.perf_counter() - start) * 1000,
            evidence={"roi": roi, "heatmap": heatmap_colored},
        )


def create_tool_from_config(config: dict[str, Any]) -> InspectionToolBase:
    tool_type = config.get("tool_type", "")
    common = {
        "tool_id": str(config.get("id", config.get("tool_id", "0"))),
        "name": config.get("name", "Tool"),
        "parameters": config.get("parameters", {}),
        "enabled": config.get("enabled", True),
        "fail_behavior": config.get("fail_behavior", "continue"),
        "run_condition": config.get("run_condition", "always"),
        "condition_params": config.get("condition_params", {}),
        "max_execution_ms": config.get("max_execution_ms", 5000),
    }

    from app.vision.tools.presence import PresenceTool, ReferenceCompareTool

    registry: dict[str, type[InspectionToolBase]] = {
        "presence": PresenceTool,
        "reference_compare": ReferenceCompareTool,
        "ai_classification": AIClassificationTool,
    }

    cls = registry.get(tool_type)
    if cls is None:
        raise ValueError(f"Unknown tool type: {tool_type}")
    return cls(**common)
