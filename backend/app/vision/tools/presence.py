import time
from typing import Any

import cv2
import numpy as np

from app.core.enums import PresenceResult
from app.vision.tools.base import (
    InspectionToolBase,
    ROIGeometry,
    ToolExecutionContext,
    ToolResultData,
)


def extract_roi(image: np.ndarray, geometry: ROIGeometry) -> np.ndarray:
    h, w = image.shape[:2]
    x = max(0, int(geometry.x))
    y = max(0, int(geometry.y))
    rw = min(int(geometry.width), w - x)
    rh = min(int(geometry.height), h - y)
    if rw <= 0 or rh <= 0:
        return np.array([])
    return image[y : y + rh, x : x + rw].copy()


class PresenceTool(InspectionToolBase):
    tool_type = "presence"

    def validate_configuration(self) -> list[str]:
        errors = []
        if "threshold" not in self.parameters:
            self.parameters.setdefault("threshold", 0.75)
        method = self.parameters.get("method", "template_correlation")
        if method not in (
            "template_correlation",
            "absolute_diff",
            "contour_area",
            "color_analysis",
        ):
            errors.append(f"Unknown method: {method}")
        return errors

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
                result=PresenceResult.INCONCLUSIVE.value,
                diagnostic_message="ROI vazia ou fora dos limites",
                execution_time_ms=(time.perf_counter() - start) * 1000,
            )

        method = self.parameters.get("method", "template_correlation")
        threshold = float(self.parameters.get("threshold", 0.75))
        polarity = self.parameters.get("polarity", "present_if_match")

        score = 0.0
        ref_roi = context.reference_roi

        if method == "template_correlation" and ref_roi is not None and ref_roi.size > 0:
            if ref_roi.shape != roi.shape:
                ref_roi = cv2.resize(ref_roi, (roi.shape[1], roi.shape[0]))
            roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
            ref_gray = (
                cv2.cvtColor(ref_roi, cv2.COLOR_BGR2GRAY) if len(ref_roi.shape) == 3 else ref_roi
            )
            result = cv2.matchTemplate(roi_gray, ref_gray, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, _ = cv2.minMaxLoc(result)
            score = float(max_val)
        elif method == "absolute_diff" and ref_roi is not None and ref_roi.size > 0:
            if ref_roi.shape != roi.shape:
                ref_roi = cv2.resize(ref_roi, (roi.shape[1], roi.shape[0]))
            diff = cv2.absdiff(roi, ref_roi)
            mean_diff = float(np.mean(diff))
            score = max(0.0, 1.0 - mean_diff / 255.0)
        elif method == "contour_area":
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            min_area = float(self.parameters.get("min_area", 50))
            max_area = float(self.parameters.get("max_area", roi.shape[0] * roi.shape[1]))
            valid = [c for c in contours if min_area <= cv2.contourArea(c) <= max_area]
            score = 1.0 if valid else 0.0
        else:
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
            std = float(np.std(gray))
            score = min(1.0, std / 50.0)

        if polarity == "present_if_match":
            is_present = score >= threshold
        else:
            is_present = score < threshold

        presence = PresenceResult.PRESENT if is_present else PresenceResult.ABSENT
        result_str = "OK" if is_present else "NOK"

        evidence: dict[str, np.ndarray] = {"roi": roi}
        if ref_roi is not None and ref_roi.size > 0:
            evidence["reference"] = ref_roi

        return ToolResultData(
            tool_id=self.tool_id,
            tool_name=self.name,
            tool_type=self.tool_type,
            result=result_str,
            confidence=score,
            score=score,
            diagnostic_message=f"Presença: {presence.value}, score={score:.3f}",
            data={"presence": presence.value, "method": method, "threshold": threshold},
            execution_time_ms=(time.perf_counter() - start) * 1000,
            evidence=evidence,
        )


class ReferenceCompareTool(InspectionToolBase):
    tool_type = "reference_compare"

    def execute(
        self,
        image: np.ndarray,
        roi_geometry: ROIGeometry,
        context: ToolExecutionContext,
    ) -> ToolResultData:
        start = time.perf_counter()
        roi = extract_roi(image, roi_geometry)
        ref_roi = context.reference_roi

        if roi.size == 0:
            return ToolResultData(
                tool_id=self.tool_id,
                tool_name=self.name,
                tool_type=self.tool_type,
                result="INCONCLUSIVE",
                diagnostic_message="ROI inválida",
                execution_time_ms=(time.perf_counter() - start) * 1000,
            )

        if ref_roi is None or ref_roi.size == 0:
            return ToolResultData(
                tool_id=self.tool_id,
                tool_name=self.name,
                tool_type=self.tool_type,
                result="INCONCLUSIVE",
                diagnostic_message="Imagem de referência não disponível",
                execution_time_ms=(time.perf_counter() - start) * 1000,
            )

        if ref_roi.shape != roi.shape:
            ref_roi = cv2.resize(ref_roi, (roi.shape[1], roi.shape[0]))

        method = self.parameters.get("method", "absolute_diff")
        max_diff_percent = float(self.parameters.get("max_diff_percent", 5.0))

        diff_map = cv2.absdiff(roi, ref_roi)
        if len(diff_map.shape) == 3:
            diff_gray = cv2.cvtColor(diff_map, cv2.COLOR_BGR2GRAY)
        else:
            diff_gray = diff_map

        diff_percent = float(np.mean(diff_gray) / 255.0 * 100.0)
        score = max(0.0, 100.0 - diff_percent)
        is_ok = diff_percent <= max_diff_percent
        result_str = "OK" if is_ok else "NOK"

        overlay = cv2.addWeighted(roi, 0.5, ref_roi, 0.5, 0)
        diff_colored = cv2.applyColorMap(diff_gray, cv2.COLORMAP_JET)

        return ToolResultData(
            tool_id=self.tool_id,
            tool_name=self.name,
            tool_type=self.tool_type,
            result=result_str,
            confidence=score / 100.0,
            score=score,
            diagnostic_message=f"Diferença: {diff_percent:.2f}% (limite: {max_diff_percent}%)",
            data={
                "diff_percent": diff_percent,
                "max_diff_percent": max_diff_percent,
                "method": method,
                "divergent_pixels": int(np.sum(diff_gray > 30)),
            },
            execution_time_ms=(time.perf_counter() - start) * 1000,
            evidence={
                "roi": roi,
                "reference": ref_roi,
                "diff_map": diff_colored,
                "overlay": overlay,
            },
        )
