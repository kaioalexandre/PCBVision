from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    username: str
    full_name: str | None
    role_name: str | None = None
    is_admin: bool = False
    is_active: bool

    model_config = {"from_attributes": True}


class ProductCreate(BaseModel):
    name: str
    code: str
    description: str | None = None


class ProductResponse(BaseModel):
    id: int
    name: str
    code: str
    description: str | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ROICreate(BaseModel):
    name: str
    designator: str | None = None
    component_type: str | None = None
    shape_type: str = "rectangle"
    geometry: dict[str, Any]
    color: str = "#2F8FFF"
    sort_order: int = 0


class ROIResponse(BaseModel):
    id: int
    name: str
    designator: str | None
    component_type: str | None
    shape_type: str
    geometry: dict[str, Any]
    color: str
    is_locked: bool
    is_hidden: bool
    sort_order: int
    tools: list["ToolResponse"] = []

    model_config = {"from_attributes": True}


class ToolCreate(BaseModel):
    name: str
    tool_type: str
    enabled: bool = True
    execution_order: int = 0
    parameters: dict[str, Any] = Field(default_factory=dict)
    run_condition: str = "always"
    condition_params: dict[str, Any] = Field(default_factory=dict)
    fail_behavior: str = "continue"
    max_execution_ms: int = 5000


class ToolResponse(BaseModel):
    id: int
    name: str
    tool_type: str
    enabled: bool
    execution_order: int
    parameters: dict[str, Any]
    run_condition: str
    fail_behavior: str
    max_execution_ms: int

    model_config = {"from_attributes": True}


class RecipeVersionResponse(BaseModel):
    id: int
    version: str
    status: str
    alignment_config: dict[str, Any]
    trigger_config: dict[str, Any]
    approval_criteria: dict[str, Any]
    expected_resolution: str | None
    reference_image_path: str | None = None
    rois: list[ROIResponse] = []

    model_config = {"from_attributes": True}


class RecipeResponse(BaseModel):
    id: int
    name: str
    description: str | None
    status: str
    is_active: bool
    product_id: int
    product_name: str | None = None
    current_version: RecipeVersionResponse | None = None

    model_config = {"from_attributes": True}


class ToolResultResponse(BaseModel):
    id: int
    tool_name: str
    tool_type: str
    result: str
    confidence: float | None
    score: float | None
    diagnostic_message: str | None
    data: dict[str, Any] | None
    execution_time_ms: float | None
    skipped: bool

    model_config = {"from_attributes": True}


class RegionResultResponse(BaseModel):
    id: int
    roi_name: str
    result: str
    message: str | None
    processing_time_ms: float | None
    tool_results: list[ToolResultResponse] = []

    model_config = {"from_attributes": True}


class InspectionResponse(BaseModel):
    id: int
    inspection_uuid: str
    overall_result: str
    trigger_source: str
    serial_number: str | None
    acquisition_time_ms: float | None
    alignment_time_ms: float | None
    processing_time_ms: float | None
    total_time_ms: float | None
    started_at: datetime
    completed_at: datetime | None
    recipe_name: str | None = None
    product_name: str | None = None
    region_results: list[RegionResultResponse] = []

    model_config = {"from_attributes": True}


class InspectionTriggerRequest(BaseModel):
    serial_number: str | None = None
    recipe_id: int | None = None
    presence_threshold: float | None = Field(None, ge=0.1, le=0.99)
    max_diff_percent: float | None = Field(None, ge=0.5, le=50.0)


class DashboardStats(BaseModel):
    system_online: bool
    camera_connected: bool
    modbus_state: str
    active_recipe: str | None
    inspections_today: int
    ok_count: int
    nok_count: int
    fpy: float
    avg_time_ms: float
    recent_inspections: list[InspectionResponse]


class ModbusStatusResponse(BaseModel):
    state: str
    coils: dict[int, bool]
    holding_registers: dict[int, int]
    logs: list[dict[str, Any]]


class CameraStatusResponse(BaseModel):
    connected: bool
    live_view: bool
    type: str


class SystemStatusResponse(BaseModel):
    online: bool
    version: str
    camera: CameraStatusResponse
    modbus: ModbusStatusResponse
