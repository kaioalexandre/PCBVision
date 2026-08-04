from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_admin, require_user
from app.core.enums import TriggerSource
from app.core.security import create_access_token, verify_password
from app.database.session import get_db
from app.models import Inspection, Product, Recipe, RecipeVersion, Role, User
from app.schemas import (
    DashboardStats,
    InspectionResponse,
    InspectionTriggerRequest,
    LoginRequest,
    ProductCreate,
    ProductResponse,
    RecipeResponse,
    RecipeVersionResponse,
    RegionResultResponse,
    ROIResponse,
    Token,
    ToolResponse,
    ToolResultResponse,
    UserResponse,
)
from app.services.inspection.service import InspectionService

router = APIRouter()


def _get_app_state():
    from app.main import app_state
    return app_state


@router.post("/auth/login", response_model=Token)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Credenciais inválidas")
    token = create_access_token({"sub": str(user.id)})
    return Token(access_token=token)


@router.get("/auth/me", response_model=UserResponse)
async def me(user: User = Depends(require_user)):
    role_name = user.role.name if user.role else None
    return UserResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        full_name=user.full_name,
        role_name=role_name,
        is_admin=role_name == "administrator",
        is_active=user.is_active,
    )


@router.get("/products", response_model=list[ProductResponse])
async def list_products(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Product).order_by(Product.name))
    return result.scalars().all()


@router.post("/products", response_model=ProductResponse)
async def create_product(
    data: ProductCreate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    product = Product(name=data.name, code=data.code, description=data.description)
    db.add(product)
    await db.flush()
    await db.refresh(product)
    return product


@router.get("/recipes", response_model=list[RecipeResponse])
async def list_recipes(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Recipe)
        .options(selectinload(Recipe.product), selectinload(Recipe.versions))
        .order_by(Recipe.name)
    )
    recipes = result.scalars().all()
    response = []
    for r in recipes:
        display = _pick_display_version(r.versions)
        current = None
        if display:
            current = await _recipe_version_to_response(db, display)
        response.append(RecipeResponse(
            id=r.id, name=r.name, description=r.description, status=r.status,
            is_active=r.is_active, product_id=r.product_id,
            product_name=r.product.name if r.product else None,
            current_version=current,
        ))
    return response


def _pick_editable_version(versions: list[RecipeVersion]) -> RecipeVersion | None:
    draft = next((v for v in versions if v.status == "draft"), None)
    if draft:
        return draft
    published = next((v for v in versions if v.status == "published"), None)
    if published:
        return published
    return versions[0] if versions else None


def _pick_display_version(versions: list[RecipeVersion]) -> RecipeVersion | None:
    published = next((v for v in versions if v.status == "published"), None)
    if published:
        return published
    return _pick_editable_version(versions)


@router.get("/recipes/{recipe_id}", response_model=RecipeResponse)
async def get_recipe(recipe_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Recipe)
        .options(selectinload(Recipe.product), selectinload(Recipe.versions))
        .where(Recipe.id == recipe_id)
    )
    recipe = result.scalar_one_or_none()
    if not recipe:
        raise HTTPException(404, "Receita não encontrada")
    editable = _pick_editable_version(recipe.versions)
    current = await _recipe_version_to_response(db, editable) if editable else None
    return RecipeResponse(
        id=recipe.id, name=recipe.name, description=recipe.description, status=recipe.status,
        is_active=recipe.is_active, product_id=recipe.product_id,
        product_name=recipe.product.name if recipe.product else None,
        current_version=current,
    )


async def _recipe_version_to_response(db: AsyncSession, version: RecipeVersion) -> RecipeVersionResponse:
    result = await db.execute(
        select(RecipeVersion)
        .options(
            selectinload(RecipeVersion.reference_image),
            selectinload(RecipeVersion.rois).selectinload(
                __import__("app.models", fromlist=["RegionOfInterest"]).RegionOfInterest.tools
            ),
        )
        .where(RecipeVersion.id == version.id)
    )
    v = result.scalar_one()
    rois = []
    for roi in v.rois:
        rois.append(ROIResponse(
            id=roi.id, name=roi.name, designator=roi.designator,
            component_type=roi.component_type, shape_type=roi.shape_type,
            geometry=roi.geometry, color=roi.color, is_locked=roi.is_locked,
            is_hidden=roi.is_hidden, sort_order=roi.sort_order,
            tools=[ToolResponse.model_validate(t) for t in roi.tools],
        ))
    return RecipeVersionResponse(
        id=v.id, version=v.version, status=v.status,
        alignment_config=v.alignment_config, trigger_config=v.trigger_config,
        approval_criteria=v.approval_criteria, expected_resolution=v.expected_resolution,
        reference_image_path=v.reference_image.file_path if v.reference_image else None,
        rois=rois,
    )


@router.get("/recipes/{recipe_id}/versions/{version_id}", response_model=RecipeVersionResponse)
async def get_recipe_version(recipe_id: int, version_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(RecipeVersion).where(RecipeVersion.id == version_id))
    version = result.scalar_one_or_none()
    if not version:
        raise HTTPException(404, "Versão não encontrada")
    return await _recipe_version_to_response(db, version)


@router.post("/inspections/trigger", response_model=InspectionResponse)
async def trigger_inspection(
    data: InspectionTriggerRequest,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user),
):
    state = _get_app_state()
    service = InspectionService(db, state.camera, state.modbus_state_machine)
    if service.is_running:
        raise HTTPException(409, "Inspeção já em andamento")

    inspection = await service.run_inspection(
        trigger_source=TriggerSource.MANUAL,
        serial_number=data.serial_number,
        user_id=user.id if user else None,
        recipe_id=data.recipe_id,
        presence_threshold=data.presence_threshold,
        max_diff_percent=data.max_diff_percent,
    )
    await db.commit()
    return await _inspection_to_response(db, inspection)


@router.get("/inspections", response_model=list[InspectionResponse])
async def list_inspections(limit: int = 50, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Inspection)
        .options(selectinload(Inspection.region_results).selectinload(
            __import__("app.models", fromlist=["RegionResult"]).RegionResult.tool_results
        ))
        .order_by(Inspection.started_at.desc())
        .limit(limit)
    )
    inspections = result.scalars().all()
    responses = []
    for insp in inspections:
        responses.append(await _inspection_to_response(db, insp))
    return responses


@router.get("/inspections/{inspection_id}", response_model=InspectionResponse)
async def get_inspection(inspection_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Inspection)
        .options(selectinload(Inspection.region_results).selectinload(
            __import__("app.models", fromlist=["RegionResult"]).RegionResult.tool_results
        ))
        .where(Inspection.id == inspection_id)
    )
    inspection = result.scalar_one_or_none()
    if not inspection:
        raise HTTPException(404, "Inspeção não encontrada")
    return await _inspection_to_response(db, inspection)


async def _inspection_to_response(db: AsyncSession, inspection: Inspection) -> InspectionResponse:
    recipe_name = product_name = None
    if inspection.recipe_id:
        r = await db.execute(select(Recipe).options(selectinload(Recipe.product)).where(Recipe.id == inspection.recipe_id))
        recipe = r.scalar_one_or_none()
        if recipe:
            recipe_name = recipe.name
            product_name = recipe.product.name if recipe.product else None

    return InspectionResponse(
        id=inspection.id,
        inspection_uuid=inspection.inspection_uuid,
        overall_result=inspection.overall_result,
        trigger_source=inspection.trigger_source,
        serial_number=inspection.serial_number,
        acquisition_time_ms=inspection.acquisition_time_ms,
        alignment_time_ms=inspection.alignment_time_ms,
        processing_time_ms=inspection.processing_time_ms,
        total_time_ms=inspection.total_time_ms,
        started_at=inspection.started_at,
        completed_at=inspection.completed_at,
        recipe_name=recipe_name,
        product_name=product_name,
        region_results=[
            RegionResultResponse(
                id=rr.id, roi_name=rr.roi_name, result=rr.result,
                message=rr.message, processing_time_ms=rr.processing_time_ms,
                tool_results=[ToolResultResponse.model_validate(tr) for tr in rr.tool_results],
            )
            for rr in inspection.region_results
        ],
    )


@router.get("/dashboard/stats", response_model=DashboardStats)
async def dashboard_stats(db: AsyncSession = Depends(get_db)):
    state = _get_app_state()
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    total_today = await db.scalar(
        select(func.count(Inspection.id)).where(Inspection.started_at >= today)
    ) or 0
    ok_count = await db.scalar(
        select(func.count(Inspection.id)).where(
            Inspection.started_at >= today, Inspection.overall_result == "OK"
        )
    ) or 0
    nok_count = await db.scalar(
        select(func.count(Inspection.id)).where(
            Inspection.started_at >= today, Inspection.overall_result == "NOK"
        )
    ) or 0
    avg_time = await db.scalar(
        select(func.avg(Inspection.total_time_ms)).where(Inspection.started_at >= today)
    ) or 0

    fpy = (ok_count / total_today * 100) if total_today > 0 else 100.0

    recent_result = await db.execute(
        select(Inspection).order_by(Inspection.started_at.desc()).limit(10)
    )
    recent = []
    for insp in recent_result.scalars().all():
        recent.append(await _inspection_to_response(db, insp))

    active_recipe = None
    rv = await db.execute(
        select(Recipe).where(Recipe.is_active == True).limit(1)  # noqa: E712
    )
    recipe = rv.scalar_one_or_none()
    if recipe:
        active_recipe = recipe.name

    modbus_state = "OFFLINE"
    if state.modbus_state_machine:
        modbus_state = state.modbus_state_machine.state.value

    return DashboardStats(
        system_online=True,
        camera_connected=state.camera.is_connected(),
        modbus_state=modbus_state,
        active_recipe=active_recipe,
        inspections_today=total_today,
        ok_count=ok_count,
        nok_count=nok_count,
        fpy=round(fpy, 1),
        avg_time_ms=round(float(avg_time), 1),
        recent_inspections=recent,
    )
