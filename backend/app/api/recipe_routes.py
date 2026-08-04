from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select, update, delete, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_admin
from app.core.config import get_settings
from app.database.session import get_db
from app.models import (
    Deployment,
    Inspection,
    InspectionToolModel,
    Product,
    Recipe,
    RecipeVersion,
    ReferenceImage,
    RegionOfInterest,
    RegionResult,
    Rule,
    ToolDependency,
    ToolResult,
    User,
)
from app.schemas import (
    ROICreate,
    ROIResponse,
    ToolCreate,
    ToolResponse,
    RecipeVersionResponse,
)

router = APIRouter()
settings = get_settings()


def _ref_dir(version_id: int) -> Path:
    d = settings.image_storage_path / "references" / str(version_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


class RecipeCreateRequest(BaseModel):
    product_id: int
    name: str
    description: str | None = None


class RecipeUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None


class AlignmentUpdateRequest(BaseModel):
    method: str = "fiducials"
    fiducials: list[dict] = []
    fiducial_patch_size: int = 30
    fiducial_match_score: float = 0.55
    min_match_score: float = 0.45


class RecipeVersionCreateRequest(BaseModel):
    version: str = "1.0.0"


@router.put("/recipes/{recipe_id}")
async def update_recipe(
    recipe_id: int,
    data: RecipeUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    recipe = await db.get(Recipe, recipe_id)
    if not recipe:
        raise HTTPException(404, "Receita não encontrada")
    if data.name is not None:
        recipe.name = data.name
    if data.description is not None:
        recipe.description = data.description
    await db.flush()
    return {"recipe_id": recipe.id, "name": recipe.name, "description": recipe.description}


@router.put("/recipes/{recipe_id}/versions/{version_id}/alignment")
async def update_alignment(
    recipe_id: int,
    version_id: int,
    data: AlignmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    version = await _get_version(db, recipe_id, version_id)
    version.alignment_config = {
        "method": data.method,
        "fiducials": data.fiducials,
        "fiducial_patch_size": data.fiducial_patch_size,
        "fiducial_match_score": data.fiducial_match_score,
        "min_match_score": data.min_match_score,
    }
    await db.flush()
    return {"version_id": version_id, "alignment_config": version.alignment_config}


@router.delete("/recipes/{recipe_id}")
async def delete_recipe(
    recipe_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    recipe = await db.get(Recipe, recipe_id, options=[selectinload(Recipe.versions)])
    if not recipe:
        raise HTTPException(404, "Receita não encontrada")

    version_ids = [v.id for v in recipe.versions]

    # Desvincular inspeções ANTES de apagar versões (FK inspections.recipe_version_id)
    conditions = [Inspection.recipe_id == recipe_id]
    if version_ids:
        conditions.append(Inspection.recipe_version_id.in_(version_ids))
    await db.execute(
        update(Inspection).where(or_(*conditions)).values(recipe_id=None, recipe_version_id=None)
    )

    if version_ids:
        roi_result = await db.execute(
            select(RegionOfInterest.id).where(RegionOfInterest.recipe_version_id.in_(version_ids))
        )
        roi_ids = [r[0] for r in roi_result.all()]

        if roi_ids:
            tool_result = await db.execute(
                select(InspectionToolModel.id).where(InspectionToolModel.roi_id.in_(roi_ids))
            )
            tool_ids = [t[0] for t in tool_result.all()]

            if tool_ids:
                await db.execute(
                    update(ToolResult).where(ToolResult.tool_id.in_(tool_ids)).values(tool_id=None)
                )
                await db.execute(
                    delete(ToolDependency).where(
                        (ToolDependency.tool_id.in_(tool_ids))
                        | (ToolDependency.depends_on_tool_id.in_(tool_ids))
                    )
                )
                await db.execute(delete(InspectionToolModel).where(InspectionToolModel.id.in_(tool_ids)))

            await db.execute(
                update(RegionResult).where(RegionResult.roi_id.in_(roi_ids)).values(roi_id=None)
            )
            await db.execute(delete(Rule).where(Rule.roi_id.in_(roi_ids)))
            await db.execute(delete(RegionOfInterest).where(RegionOfInterest.id.in_(roi_ids)))

        await db.execute(delete(Deployment).where(Deployment.recipe_version_id.in_(version_ids)))
        await db.execute(delete(Rule).where(Rule.recipe_version_id.in_(version_ids)))
        await db.execute(delete(ReferenceImage).where(ReferenceImage.recipe_version_id.in_(version_ids)))
        await db.execute(delete(RecipeVersion).where(RecipeVersion.id.in_(version_ids)))

    await db.delete(recipe)
    await db.flush()
    return {"deleted": True, "recipe_id": recipe_id}


@router.post("/recipes")
async def create_recipe(
    data: RecipeCreateRequest,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    product = await db.get(Product, data.product_id)
    if not product:
        raise HTTPException(404, "Produto não encontrado")

    recipe = Recipe(
        product_id=data.product_id,
        name=data.name,
        description=data.description,
        status="draft",
        is_active=False,
    )
    db.add(recipe)
    await db.flush()

    version = RecipeVersion(
        recipe_id=recipe.id,
        version="1.0.0",
        status="draft",
        alignment_config={"method": "template_matching", "min_match_score": 0.45},
        trigger_config={"manual_enabled": True},
        approval_criteria={"max_non_critical_failures": 0},
    )
    db.add(version)
    await db.flush()

    return {
        "recipe_id": recipe.id,
        "version_id": version.id,
        "name": recipe.name,
        "status": version.status,
    }


@router.post("/recipes/{recipe_id}/versions/{version_id}/reference/capture")
async def set_reference_from_camera(
    recipe_id: int,
    version_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Capture from active camera and save as reference image."""
    from app.main import app_state

    version = await _get_version(db, recipe_id, version_id)
    try:
        capture = await app_state.camera.capture()
    except Exception as exc:
        raise HTTPException(503, f"Falha na captura: {exc}") from exc

    ref_path = _ref_dir(version_id) / "reference.png"
    cv2.imwrite(str(ref_path), capture.image)

    await _upsert_reference(db, version, str(ref_path), capture.width, capture.height)
    version.expected_resolution = f"{capture.width}x{capture.height}"
    await db.flush()
    return {
        "file_path": str(ref_path),
        "width": capture.width,
        "height": capture.height,
        "url": f"/api/v1/recipes/{recipe_id}/versions/{version_id}/reference/image",
    }


@router.post("/recipes/{recipe_id}/versions/{version_id}/reference/upload")
async def upload_reference_image(
    recipe_id: int,
    version_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    version = await _get_version(db, recipe_id, version_id)
    contents = await file.read()
    arr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(400, "Arquivo de imagem inválido")

    ref_path = _ref_dir(version_id) / "reference.png"
    cv2.imwrite(str(ref_path), image)
    h, w = image.shape[:2]

    await _upsert_reference(db, version, str(ref_path), w, h)
    version.expected_resolution = f"{w}x{h}"
    await db.flush()
    return {
        "file_path": str(ref_path),
        "width": w,
        "height": h,
        "url": f"/api/v1/recipes/{recipe_id}/versions/{version_id}/reference/image",
    }


@router.get("/recipes/{recipe_id}/versions/{version_id}/reference/image")
async def get_reference_image(recipe_id: int, version_id: int, db: AsyncSession = Depends(get_db)):
    from fastapi.responses import FileResponse

    version = await _get_version(db, recipe_id, version_id)
    if not version.reference_image:
        raise HTTPException(404, "Imagem de referência não definida")
    path = Path(version.reference_image.file_path)
    if not path.exists():
        raise HTTPException(404, "Arquivo de referência não encontrado")
    return FileResponse(str(path), media_type="image/png")


@router.post("/recipes/{recipe_id}/versions/{version_id}/rois", response_model=ROIResponse)
async def create_roi(
    recipe_id: int,
    version_id: int,
    data: ROICreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    await _get_version(db, recipe_id, version_id)
    roi = RegionOfInterest(
        recipe_version_id=version_id,
        name=data.name,
        designator=data.designator,
        component_type=data.component_type,
        shape_type=data.shape_type,
        geometry=data.geometry,
        color=data.color,
        sort_order=data.sort_order,
    )
    db.add(roi)
    await db.flush()

    # Ferramenta padrão: apenas presença/ausência
    db.add(InspectionToolModel(
        roi_id=roi.id, name=f"Presença {data.name}", tool_type="presence",
        enabled=True, execution_order=0,
        parameters={"method": "template_correlation", "threshold": 0.6},
    ))
    await db.flush()
    await db.refresh(roi, ["tools"])
    return _roi_to_response(roi)


@router.put("/rois/{roi_id}", response_model=ROIResponse)
async def update_roi(
    roi_id: int,
    data: ROICreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    roi = await db.get(RegionOfInterest, roi_id, options=[selectinload(RegionOfInterest.tools)])
    if not roi:
        raise HTTPException(404, "ROI não encontrada")
    roi.name = data.name
    roi.designator = data.designator
    roi.component_type = data.component_type
    roi.geometry = data.geometry
    roi.color = data.color
    roi.sort_order = data.sort_order
    await db.flush()
    return _roi_to_response(roi)


@router.delete("/rois/{roi_id}")
async def delete_roi(
    roi_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    roi = await db.get(RegionOfInterest, roi_id)
    if not roi:
        raise HTTPException(404, "ROI não encontrada")
    await db.execute(delete(InspectionToolModel).where(InspectionToolModel.roi_id == roi_id))
    await db.delete(roi)
    return {"deleted": True}


@router.post("/recipes/{recipe_id}/versions/{version_id}/publish")
async def publish_recipe_version(
    recipe_id: int,
    version_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    version = await _get_version(db, recipe_id, version_id)
    if not version.reference_image:
        raise HTTPException(400, "Defina uma imagem de referência antes de publicar")

    rois = await db.execute(
        select(RegionOfInterest).where(RegionOfInterest.recipe_version_id == version_id)
    )
    if not rois.scalars().first():
        raise HTTPException(400, "Adicione pelo menos uma ROI antes de publicar")

    version.status = "published"
    version.published_at = datetime.now(timezone.utc)
    if not version.alignment_config or version.alignment_config.get("method") == "none":
        version.alignment_config = {"method": "template_matching", "min_match_score": 0.45}

    recipe = await db.get(Recipe, recipe_id)
    if recipe:
        recipe.status = "published"
        # Deactivate other recipes
        await db.execute(update(Recipe).where(Recipe.id != recipe_id).values(is_active=False))
        recipe.is_active = True

    await db.flush()
    return {"status": "published", "version_id": version_id}


@router.post("/recipes/{recipe_id}/activate")
async def activate_recipe(
    recipe_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    recipe = await db.get(Recipe, recipe_id)
    if not recipe:
        raise HTTPException(404, "Receita não encontrada")
    await db.execute(update(Recipe).values(is_active=False))
    recipe.is_active = True
    await db.flush()
    return {"recipe_id": recipe_id, "is_active": True}


async def _get_version(db: AsyncSession, recipe_id: int, version_id: int) -> RecipeVersion:
    version = await db.get(
        RecipeVersion,
        version_id,
        options=[selectinload(RecipeVersion.reference_image)],
    )
    if not version or version.recipe_id != recipe_id:
        raise HTTPException(404, "Versão da receita não encontrada")
    return version


async def _upsert_reference(
    db: AsyncSession, version: RecipeVersion, file_path: str, width: int, height: int
) -> None:
    if version.reference_image:
        version.reference_image.file_path = file_path
        version.reference_image.width = width
        version.reference_image.height = height
    else:
        ref = ReferenceImage(
            recipe_version_id=version.id,
            file_path=file_path,
            width=width,
            height=height,
        )
        db.add(ref)


def _roi_to_response(roi: RegionOfInterest) -> ROIResponse:
    return ROIResponse(
        id=roi.id,
        name=roi.name,
        designator=roi.designator,
        component_type=roi.component_type,
        shape_type=roi.shape_type,
        geometry=roi.geometry,
        color=roi.color,
        is_locked=roi.is_locked,
        is_hidden=roi.is_hidden,
        sort_order=roi.sort_order,
        tools=[ToolResponse.model_validate(t) for t in (roi.tools or [])],
    )
