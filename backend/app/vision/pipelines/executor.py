import time
from typing import Any

import cv2
import numpy as np

from app.core.enums import InspectionResult
from app.vision.tools.base import ROIGeometry, ToolExecutionContext, ToolResultData
from app.vision.tools.ai_classification import create_tool_from_config


class PipelineExecutor:
    def __init__(self, tool_configs: list[dict[str, Any]]):
        sorted_configs = sorted(tool_configs, key=lambda c: c.get("execution_order", 0))
        self.tools = [create_tool_from_config(cfg) for cfg in sorted_configs]
        self.tool_configs = sorted_configs

    def execute_roi(
        self,
        image: np.ndarray,
        roi_geometry: ROIGeometry,
        reference_image: np.ndarray | None,
        reference_geometry: ROIGeometry | None,
        pixel_to_mm: float = 0.1,
    ) -> tuple[list[ToolResultData], str, float]:
        from app.vision.tools.presence import extract_roi

        start = time.perf_counter()
        ref_roi = None
        if reference_image is not None and reference_geometry is not None:
            ref_roi = extract_roi(reference_image, reference_geometry)

        context = ToolExecutionContext(
            reference_image=reference_image,
            reference_roi=ref_roi,
            pixel_to_mm=pixel_to_mm,
        )

        results: list[ToolResultData] = []
        pipeline_stopped = False

        for tool in self.tools:
            if pipeline_stopped:
                results.append(
                    ToolResultData(
                        tool_id=tool.tool_id,
                        tool_name=tool.name,
                        tool_type=tool.tool_type,
                        result="IGNORED",
                        skipped=True,
                        skip_reason="Pipeline interrompido",
                    )
                )
                continue

            should_run, skip_reason = tool.should_run(context)
            if not should_run:
                results.append(
                    ToolResultData(
                        tool_id=tool.tool_id,
                        tool_name=tool.name,
                        tool_type=tool.tool_type,
                        result="IGNORED",
                        skipped=True,
                        skip_reason=skip_reason,
                    )
                )
                continue

            try:
                result = tool.execute(image, roi_geometry, context)
            except Exception as exc:
                result = ToolResultData(
                    tool_id=tool.tool_id,
                    tool_name=tool.name,
                    tool_type=tool.tool_type,
                    result="PROCESSING_ERROR",
                    diagnostic_message=str(exc),
                )

            results.append(result)
            context.previous_results[tool.tool_id] = result

            if result.result == "NOK" and tool.fail_behavior == "stop_pipeline":
                pipeline_stopped = True
            elif result.result == "NOK" and tool.fail_behavior == "review":
                pass  # Rules engine will handle

        region_result = self._compute_region_result(results)
        elapsed = (time.perf_counter() - start) * 1000
        return results, region_result, elapsed

    def _compute_region_result(self, results: list[ToolResultData]) -> str:
        active = [r for r in results if not r.skipped]
        if not active:
            return InspectionResult.IGNORED.value

        if any(r.result == "PROCESSING_ERROR" for r in active):
            return InspectionResult.PROCESSING_ERROR.value

        if any(r.result == "INCONCLUSIVE" for r in active):
            return InspectionResult.INCONCLUSIVE.value

        nok = [r for r in active if r.result == "NOK"]
        if nok:
            return InspectionResult.NOK.value

        return InspectionResult.OK.value
