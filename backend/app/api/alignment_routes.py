from pathlib import Path

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_user
from app.database.session import get_db
from app.models import Recipe, RecipeVersion
from app.vision.alignment.service import AlignmentService

router = APIRouter()


def _get_app_state():
    from app.main import app_state
    return app_state


def _load_reference_bgr(file_path: str) -> np.ndarray | None:
    path = Path(file_path)
    if not path.exists():
        return None
    img = cv2.imread(str(path))
    return img


@router.get("/alignment/preview")
async def alignment_preview(
    recipe_id: int,
    db: AsyncSession = Depends(get_db),
    _user=Depends(require_user),
):
    """Detect board on live frame and return rotated ROI positions for overlay."""
    state = _get_app_state()
    frame = await state.camera.get_preview_frame()
    if frame is None:
        raise HTTPException(503, "Câmera indisponível")

    result = await db.execute(
        select(Recipe)
        .where(Recipe.id == recipe_id)
        .options(
            selectinload(Recipe.versions).selectinload(RecipeVersion.reference_image),
            selectinload(Recipe.versions).selectinload(RecipeVersion.rois),
        )
    )
    recipe = result.scalar_one_or_none()
    if recipe is None:
        raise HTTPException(404, "Receita não encontrada")

    version = next((v for v in recipe.versions if v.status == "published"), None)
    if version is None:
        version = max(recipe.versions, key=lambda v: v.id, default=None)
    if version is None or not version.reference_image:
        raise HTTPException(400, "Receita sem imagem de referência")

    reference = _load_reference_bgr(version.reference_image.file_path)
    if reference is None:
        raise HTTPException(404, "Arquivo de referência não encontrado")

    align_config = dict(version.alignment_config or {})
    if align_config.get("method") in (None, "none"):
        align_config = {"method": "template_matching", "min_match_score": 0.45}

    aligner = AlignmentService(align_config)
    rois = [
        {"id": r.id, "name": r.name, "color": r.color, "geometry": r.geometry}
        for r in sorted(version.rois, key=lambda r: r.sort_order)
    ]
    overlay = aligner.compute_overlay(frame, reference, rois)
    overlay["recipe_id"] = recipe_id
    overlay["recipe_name"] = recipe.name
    return overlay
