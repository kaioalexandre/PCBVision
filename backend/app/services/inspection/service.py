import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.enums import InspectionResult, TriggerSource
from app.core.logging import get_logger
from app.models import (
    CapturedImage,
    EvidenceImage,
    Inspection,
    RecipeVersion,
    RegionResult,
    ToolResult,
)
from app.services.camera.adapter import CameraAdapter
from app.services.modbus.simulator import ModbusStateMachine
from app.vision.alignment.service import AlignmentService
from app.vision.pipelines.executor import PipelineExecutor
from app.vision.rules.engine import RulesEngine
from app.vision.tools.base import ROIGeometry

logger = get_logger(__name__)
settings = get_settings()


class InspectionService:
    def __init__(
        self,
        db: AsyncSession,
        camera: CameraAdapter,
        modbus: ModbusStateMachine | None = None,
    ):
        self.db = db
        self.camera = camera
        self.modbus = modbus
        self._running = False

    async def get_recipe_version_for_inspection(self, recipe_id: int | None = None) -> RecipeVersion | None:
        query = (
            select(RecipeVersion)
            .join(RecipeVersion.recipe)
            .options(
                selectinload(RecipeVersion.recipe),
                selectinload(RecipeVersion.reference_image),
                selectinload(RecipeVersion.rois).selectinload(
                    __import__("app.models", fromlist=["RegionOfInterest"]).RegionOfInterest.tools
                ),
                selectinload(RecipeVersion.rules),
            )
            .where(RecipeVersion.status == "published")
        )
        if recipe_id is not None:
            query = query.where(RecipeVersion.recipe_id == recipe_id)
        else:
            query = query.where(RecipeVersion.recipe.has(is_active=True))
        query = query.order_by(RecipeVersion.id.desc()).limit(1)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_active_recipe_version(self) -> RecipeVersion | None:
        return await self.get_recipe_version_for_inspection(None)

    async def run_inspection(
        self,
        trigger_source: TriggerSource = TriggerSource.MANUAL,
        serial_number: str | None = None,
        user_id: int | None = None,
        recipe_id: int | None = None,
        presence_threshold: float | None = None,
        max_diff_percent: float | None = None,
    ) -> Inspection:
        if self._running:
            raise RuntimeError("Inspeção já em andamento")

        self._running = True
        inspection_uuid = str(uuid.uuid4())
        started_at = datetime.now(timezone.utc)

        if self.modbus:
            self.modbus.start_acquiring()

        try:
            recipe_version = await self.get_recipe_version_for_inspection(recipe_id)
            if not recipe_version:
                raise RuntimeError(
                    "Nenhuma receita publicada encontrada"
                    if recipe_id
                    else "Nenhuma receita publicada ativa"
                )

            # Capture
            t0 = __import__("time").perf_counter()
            capture = await self.camera.capture()
            acquisition_ms = (__import__("time").perf_counter() - t0) * 1000

            if self.modbus:
                self.modbus.start_processing()

            # Load reference
            ref_path = recipe_version.reference_image.file_path if recipe_version.reference_image else None
            reference = cv2.imread(ref_path) if ref_path else None
            pixel_to_mm = (
                recipe_version.reference_image.pixel_to_mm if recipe_version.reference_image else 0.1
            )

            # Align — locate board in frame, then inspect ROIs in reference space
            t1 = __import__("time").perf_counter()
            align_config = dict(recipe_version.alignment_config or {})
            if align_config.get("method") in (None, "none"):
                align_config = {"method": "template_matching", "min_match_score": 0.45}
            aligner = AlignmentService(align_config)
            aligned, matrix, align_ok, align_msg = aligner.align(capture.image, reference)
            alignment_ms = (__import__("time").perf_counter() - t1) * 1000
            logger.info("alignment_result", ok=align_ok, message=align_msg)

            if not align_ok:
                inspection = await self._save_error_inspection(
                    inspection_uuid, recipe_version, trigger_source, serial_number, user_id,
                    "Erro de alinhamento", started_at, acquisition_ms, alignment_ms,
                )
                if self.modbus:
                    self.modbus.set_error(100, align_msg)
                return inspection

            # Process ROIs
            t2 = __import__("time").perf_counter()
            region_results_data: list[dict[str, Any]] = []
            all_region_results: list[RegionResult] = []

            for roi in sorted(recipe_version.rois, key=lambda r: r.sort_order):
                if roi.is_hidden:
                    continue

                geom_dict = aligner.transform_roi_geometry(roi.geometry, matrix)
                geometry = ROIGeometry.from_dict(geom_dict)
                ref_geometry = ROIGeometry.from_dict(roi.geometry)

                tool_configs = [
                    {
                        "id": t.id,
                        "name": t.name,
                        "tool_type": t.tool_type,
                        "enabled": t.enabled,
                        "execution_order": t.execution_order,
                        "parameters": self._override_tool_params(
                            t.parameters, t.tool_type, presence_threshold, max_diff_percent
                        ),
                        "run_condition": t.run_condition,
                        "condition_params": t.condition_params,
                        "fail_behavior": t.fail_behavior,
                        "max_execution_ms": t.max_execution_ms,
                    }
                    for t in sorted(roi.tools, key=lambda t: t.execution_order)
                    if t.enabled and t.tool_type == "presence"
                ]

                executor = PipelineExecutor(tool_configs)
                tool_results, region_result, proc_ms = executor.execute_roi(
                    aligned, geometry, reference, ref_geometry, pixel_to_mm
                )

                rules = [r for r in recipe_version.rules if r.roi_id == roi.id or r.roi_id is None]
                rules_engine = RulesEngine(
                    [
                        {
                            "name": r.name,
                            "expression": r.expression,
                            "result_on_match": r.result_on_match,
                            "priority": r.priority,
                            "enabled": r.enabled,
                        }
                        for r in rules
                    ]
                )
                final_result, rule_msg = rules_engine.evaluate_region(
                    [tr.serialize() for tr in tool_results], region_result
                )

                region_results_data.append({
                    "roi_id": roi.id,
                    "roi_name": roi.name,
                    "result": final_result,
                    "is_critical": any(r.is_critical for r in rules),
                    "message": rule_msg,
                })

                db_region = RegionResult(
                    roi_id=roi.id,
                    roi_name=roi.name,
                    result=final_result,
                    message=rule_msg or f"Processado em {proc_ms:.1f}ms",
                    processing_time_ms=proc_ms,
                )

                for tr in tool_results:
                    db_tool = ToolResult(
                        tool_id=int(tr.tool_id) if tr.tool_id.isdigit() else None,
                        tool_name=tr.tool_name,
                        tool_type=tr.tool_type,
                        result=tr.result,
                        confidence=tr.confidence,
                        score=tr.score,
                        diagnostic_message=tr.diagnostic_message,
                        data=tr.data,
                        execution_time_ms=tr.execution_time_ms,
                        skipped=tr.skipped,
                        skip_reason=tr.skip_reason,
                    )
                    db_region.tool_results.append(db_tool)

                all_region_results.append(db_region)

            processing_ms = (__import__("time").perf_counter() - t2) * 1000

            approval = recipe_version.approval_criteria or {}
            max_failures = approval.get("max_non_critical_failures", 0)
            overall, pcb_messages = RulesEngine(
                [
                    {
                        "name": r.name,
                        "expression": r.expression,
                        "result_on_match": r.result_on_match,
                        "priority": r.priority,
                        "enabled": r.enabled,
                    }
                    for r in recipe_version.rules
                    if r.roi_id is None
                ]
            ).evaluate_pcb(region_results_data, max_failures)

            total_ms = acquisition_ms + alignment_ms + processing_ms

            inspection = Inspection(
                inspection_uuid=inspection_uuid,
                product_id=recipe_version.recipe.product_id,
                recipe_id=recipe_version.recipe_id,
                recipe_version_id=recipe_version.id,
                trigger_source=trigger_source.value,
                serial_number=serial_number,
                overall_result=overall,
                user_id=user_id,
                acquisition_time_ms=acquisition_ms,
                alignment_time_ms=alignment_ms,
                processing_time_ms=processing_ms,
                total_time_ms=total_ms,
                alignment_success=True,
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
            )

            for rr in all_region_results:
                inspection.region_results.append(rr)

            # Save images
            original_path = await self._save_image(capture.image, inspection_uuid, "original")
            aligned_path = await self._save_image(aligned, inspection_uuid, "aligned")
            inspection.captured_images.extend([
                CapturedImage(image_type="original", file_path=str(original_path),
                              width=capture.width, height=capture.height),
                CapturedImage(image_type="aligned", file_path=str(aligned_path),
                              width=aligned.shape[1], height=aligned.shape[0]),
            ])

            # Save evidence
            for rr in inspection.region_results:
                for tr in rr.tool_results:
                    evidence_dir = settings.image_storage_path / inspection_uuid / "evidence"
                    evidence_dir.mkdir(parents=True, exist_ok=True)
                    for idx, (ev_type, _) in enumerate([]):
                        pass  # Evidence saved during tool execution if needed

            self.db.add(inspection)
            await self.db.flush()

            if self.modbus:
                is_ok = overall == InspectionResult.OK.value
                self.modbus.set_result(is_ok, inspection_id=inspection.id)

            logger.info(
                "inspection_completed",
                uuid=inspection_uuid,
                result=overall,
                total_ms=total_ms,
            )
            return inspection

        except Exception as exc:
            logger.error("inspection_failed", error=str(exc))
            if self.modbus:
                self.modbus.set_error(500, str(exc))
            raise
        finally:
            self._running = False

    async def _save_image(self, image: np.ndarray, inspection_uuid: str, image_type: str) -> Path:
        folder = settings.image_storage_path / inspection_uuid
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{image_type}.png"
        cv2.imwrite(str(path), image)
        return path

    async def _save_error_inspection(
        self, uuid_str, recipe_version, trigger_source, serial_number, user_id,
        error_msg, started_at, acquisition_ms, alignment_ms,
    ) -> Inspection:
        inspection = Inspection(
            inspection_uuid=uuid_str,
            product_id=recipe_version.recipe.product_id if recipe_version else None,
            recipe_id=recipe_version.recipe_id if recipe_version else None,
            recipe_version_id=recipe_version.id if recipe_version else None,
            trigger_source=trigger_source.value,
            serial_number=serial_number,
            overall_result=InspectionResult.ACQUISITION_ERROR.value,
            user_id=user_id,
            acquisition_time_ms=acquisition_ms,
            alignment_time_ms=alignment_ms,
            alignment_success=False,
            alignment_error=error_msg,
            error_message=error_msg,
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
        )
        self.db.add(inspection)
        await self.db.flush()
        return inspection

    @property
    def is_running(self) -> bool:
        return self._running

    @staticmethod
    def _override_tool_params(
        params: dict,
        tool_type: str,
        presence_threshold: float | None,
        max_diff_percent: float | None,
    ) -> dict:
        merged = dict(params or {})
        if tool_type == "presence" and presence_threshold is not None:
            merged["threshold"] = presence_threshold
        if tool_type == "reference_compare" and max_diff_percent is not None:
            merged["max_diff_percent"] = max_diff_percent
        return merged
