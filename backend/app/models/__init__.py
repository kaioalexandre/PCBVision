from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, utcnow


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id"))

    role: Mapped["Role | None"] = relationship(back_populates="users")


class Role(Base, TimestampMixin):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    users: Mapped[list[User]] = relationship(back_populates="role")
    permissions: Mapped[list["Permission"]] = relationship(back_populates="role")


class Permission(Base):
    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("role_id", "resource", "action"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    resource: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(50))

    role: Mapped[Role] = relationship(back_populates="permissions")


class Station(Base, TimestampMixin):
    __tablename__ = "stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Product(Base, TimestampMixin):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    revisions: Mapped[list["ProductRevision"]] = relationship(back_populates="product")
    recipes: Mapped[list["Recipe"]] = relationship(back_populates="product")


class ProductRevision(Base, TimestampMixin):
    __tablename__ = "product_revisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    revision: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(Text)

    product: Mapped[Product] = relationship(back_populates="revisions")


class Recipe(Base, TimestampMixin):
    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)

    product: Mapped[Product] = relationship(back_populates="recipes")
    versions: Mapped[list["RecipeVersion"]] = relationship(back_populates="recipe")


class RecipeVersion(Base, TimestampMixin):
    __tablename__ = "recipe_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"))
    version: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    alignment_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    trigger_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    modbus_mapping: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    approval_criteria: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    expected_resolution: Mapped[str | None] = mapped_column(String(50))
    camera_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    notes: Mapped[str | None] = mapped_column(Text)

    recipe: Mapped[Recipe] = relationship(back_populates="versions")
    reference_image: Mapped["ReferenceImage | None"] = relationship(
        back_populates="recipe_version", uselist=False
    )
    rois: Mapped[list["RegionOfInterest"]] = relationship(back_populates="recipe_version")
    rules: Mapped[list["Rule"]] = relationship(back_populates="recipe_version")


class ReferenceImage(Base, TimestampMixin):
    __tablename__ = "reference_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_version_id: Mapped[int] = mapped_column(ForeignKey("recipe_versions.id"), unique=True)
    file_path: Mapped[str] = mapped_column(String(500))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    pixel_to_mm: Mapped[float] = mapped_column(Float, default=0.1)

    recipe_version: Mapped[RecipeVersion] = relationship(back_populates="reference_image")


class RegionOfInterest(Base, TimestampMixin):
    __tablename__ = "regions_of_interest"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_version_id: Mapped[int] = mapped_column(ForeignKey("recipe_versions.id"))
    name: Mapped[str] = mapped_column(String(100))
    designator: Mapped[str | None] = mapped_column(String(50))
    component_type: Mapped[str | None] = mapped_column(String(50))
    shape_type: Mapped[str] = mapped_column(String(20), default="rectangle")
    geometry: Mapped[dict[str, Any]] = mapped_column(JSON)
    color: Mapped[str] = mapped_column(String(20), default="#2F8FFF")
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    mask: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    exclusion_zones: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    recipe_version: Mapped[RecipeVersion] = relationship(back_populates="rois")
    tools: Mapped[list["InspectionToolModel"]] = relationship(back_populates="roi")
    rules: Mapped[list["Rule"]] = relationship(back_populates="roi")


class InspectionToolModel(Base, TimestampMixin):
    __tablename__ = "inspection_tools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    roi_id: Mapped[int] = mapped_column(ForeignKey("regions_of_interest.id"))
    name: Mapped[str] = mapped_column(String(100))
    tool_type: Mapped[str] = mapped_column(String(50))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    execution_order: Mapped[int] = mapped_column(Integer, default=0)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    run_condition: Mapped[str] = mapped_column(String(50), default="always")
    condition_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    fail_behavior: Mapped[str] = mapped_column(String(30), default="continue")
    max_execution_ms: Mapped[int] = mapped_column(Integer, default=5000)
    config_version: Mapped[str] = mapped_column(String(20), default="1.0")
    ai_model_version_id: Mapped[int | None] = mapped_column(ForeignKey("ai_model_versions.id"))

    roi: Mapped[RegionOfInterest] = relationship(back_populates="tools")
    dependencies: Mapped[list["ToolDependency"]] = relationship(
        back_populates="tool", foreign_keys="ToolDependency.tool_id"
    )
    ai_model_version: Mapped["AIModelVersion | None"] = relationship()


class ToolDependency(Base):
    __tablename__ = "tool_dependencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tool_id: Mapped[int] = mapped_column(ForeignKey("inspection_tools.id"))
    depends_on_tool_id: Mapped[int] = mapped_column(ForeignKey("inspection_tools.id"))
    condition: Mapped[str] = mapped_column(String(50))

    tool: Mapped[InspectionToolModel] = relationship(
        back_populates="dependencies", foreign_keys=[tool_id]
    )


class Rule(Base, TimestampMixin):
    __tablename__ = "rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_version_id: Mapped[int] = mapped_column(ForeignKey("recipe_versions.id"))
    roi_id: Mapped[int | None] = mapped_column(ForeignKey("regions_of_interest.id"))
    name: Mapped[str] = mapped_column(String(100))
    expression: Mapped[dict[str, Any]] = mapped_column(JSON)
    result_on_match: Mapped[str] = mapped_column(String(30))
    priority: Mapped[int] = mapped_column(Integer, default=0)
    is_critical: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    recipe_version: Mapped[RecipeVersion] = relationship(back_populates="rules")
    roi: Mapped[RegionOfInterest | None] = relationship(back_populates="rules")


class CameraConfiguration(Base, TimestampMixin):
    __tablename__ = "camera_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    camera_type: Mapped[str] = mapped_column(String(30))
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class ModbusConfiguration(Base, TimestampMixin):
    __tablename__ = "modbus_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    mode: Mapped[str] = mapped_column(String(20), default="server")
    host: Mapped[str] = mapped_column(String(100), default="0.0.0.0")
    port: Mapped[int] = mapped_column(Integer, default=5020)
    unit_id: Mapped[int] = mapped_column(Integer, default=1)
    timeout_ms: Mapped[int] = mapped_column(Integer, default=3000)
    reconnect_interval_ms: Mapped[int] = mapped_column(Integer, default=5000)
    max_retries: Mapped[int] = mapped_column(Integer, default=3)
    polling_interval_ms: Mapped[int] = mapped_column(Integer, default=100)
    endianness: Mapped[str] = mapped_column(String(10), default="big")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    extra_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class ModbusMapping(Base, TimestampMixin):
    __tablename__ = "modbus_mappings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    modbus_config_id: Mapped[int] = mapped_column(ForeignKey("modbus_configurations.id"))
    signal_name: Mapped[str] = mapped_column(String(50))
    signal_type: Mapped[str] = mapped_column(String(20))
    address: Mapped[int] = mapped_column(Integer)
    bit_offset: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text)


class AIModel(Base, TimestampMixin):
    __tablename__ = "ai_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    model_type: Mapped[str] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    versions: Mapped[list["AIModelVersion"]] = relationship(back_populates="ai_model")


class AIModelVersion(Base, TimestampMixin):
    __tablename__ = "ai_model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ai_model_id: Mapped[int] = mapped_column(ForeignKey("ai_models.id"))
    version: Mapped[str] = mapped_column(String(20))
    file_path: Mapped[str | None] = mapped_column(String(500))
    input_width: Mapped[int] = mapped_column(Integer, default=224)
    input_height: Mapped[int] = mapped_column(Integer, default=224)
    normalization: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    classes: Mapped[list[str]] = mapped_column(JSON, default=list)
    min_confidence: Mapped[float] = mapped_column(Float, default=0.7)
    device: Mapped[str] = mapped_column(String(20), default="cpu")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_fictitious: Mapped[bool] = mapped_column(Boolean, default=False)

    ai_model: Mapped[AIModel] = relationship(back_populates="versions")


class DefectType(Base, TimestampMixin):
    __tablename__ = "defect_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    severity: Mapped[str] = mapped_column(String(20), default="minor")
    description: Mapped[str | None] = mapped_column(Text)


class Inspection(Base, TimestampMixin):
    __tablename__ = "inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_uuid: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    recipe_id: Mapped[int | None] = mapped_column(ForeignKey("recipes.id"))
    recipe_version_id: Mapped[int | None] = mapped_column(ForeignKey("recipe_versions.id"))
    station_id: Mapped[int | None] = mapped_column(ForeignKey("stations.id"))
    trigger_source: Mapped[str] = mapped_column(String(20))
    serial_number: Mapped[str | None] = mapped_column(String(100))
    overall_result: Mapped[str] = mapped_column(String(30))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    acquisition_time_ms: Mapped[float | None] = mapped_column(Float)
    alignment_time_ms: Mapped[float | None] = mapped_column(Float)
    processing_time_ms: Mapped[float | None] = mapped_column(Float)
    total_time_ms: Mapped[float | None] = mapped_column(Float)
    alignment_success: Mapped[bool | None] = mapped_column(Boolean)
    alignment_error: Mapped[str | None] = mapped_column(Text)
    modbus_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    region_results: Mapped[list["RegionResult"]] = relationship(back_populates="inspection")
    captured_images: Mapped[list["CapturedImage"]] = relationship(back_populates="inspection")
    defects: Mapped[list["Defect"]] = relationship(back_populates="inspection")


class RegionResult(Base, TimestampMixin):
    __tablename__ = "region_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"))
    roi_id: Mapped[int | None] = mapped_column(ForeignKey("regions_of_interest.id"))
    roi_name: Mapped[str] = mapped_column(String(100))
    result: Mapped[str] = mapped_column(String(30))
    message: Mapped[str | None] = mapped_column(Text)
    processing_time_ms: Mapped[float | None] = mapped_column(Float)

    inspection: Mapped[Inspection] = relationship(back_populates="region_results")
    tool_results: Mapped[list["ToolResult"]] = relationship(back_populates="region_result")


class ToolResult(Base, TimestampMixin):
    __tablename__ = "tool_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    region_result_id: Mapped[int] = mapped_column(ForeignKey("region_results.id"))
    tool_id: Mapped[int | None] = mapped_column(ForeignKey("inspection_tools.id"))
    tool_name: Mapped[str] = mapped_column(String(100))
    tool_type: Mapped[str] = mapped_column(String(50))
    result: Mapped[str] = mapped_column(String(30))
    confidence: Mapped[float | None] = mapped_column(Float)
    score: Mapped[float | None] = mapped_column(Float)
    diagnostic_message: Mapped[str | None] = mapped_column(Text)
    data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    execution_time_ms: Mapped[float | None] = mapped_column(Float)
    skipped: Mapped[bool] = mapped_column(Boolean, default=False)
    skip_reason: Mapped[str | None] = mapped_column(String(200))

    region_result: Mapped[RegionResult] = relationship(back_populates="tool_results")
    evidence_images: Mapped[list["EvidenceImage"]] = relationship(back_populates="tool_result")


class Defect(Base, TimestampMixin):
    __tablename__ = "defects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"))
    region_result_id: Mapped[int | None] = mapped_column(ForeignKey("region_results.id"))
    defect_type_id: Mapped[int | None] = mapped_column(ForeignKey("defect_types.id"))
    description: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(20), default="minor")

    inspection: Mapped[Inspection] = relationship(back_populates="defects")


class CapturedImage(Base, TimestampMixin):
    __tablename__ = "captured_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"))
    image_type: Mapped[str] = mapped_column(String(30))
    file_path: Mapped[str] = mapped_column(String(500))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)

    inspection: Mapped[Inspection] = relationship(back_populates="captured_images")


class EvidenceImage(Base, TimestampMixin):
    __tablename__ = "evidence_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tool_result_id: Mapped[int] = mapped_column(ForeignKey("tool_results.id"))
    evidence_type: Mapped[str] = mapped_column(String(30))
    file_path: Mapped[str] = mapped_column(String(500))

    tool_result: Mapped[ToolResult] = relationship(back_populates="evidence_images")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100))
    resource_type: Mapped[str] = mapped_column(String(50))
    resource_id: Mapped[str | None] = mapped_column(String(50))
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    ip_address: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SystemEvent(Base):
    __tablename__ = "system_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(20), default="info")
    message: Mapped[str] = mapped_column(Text)
    data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Deployment(Base, TimestampMixin):
    __tablename__ = "deployments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"))
    recipe_version_id: Mapped[int] = mapped_column(ForeignKey("recipe_versions.id"))
    deployed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    deployed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
