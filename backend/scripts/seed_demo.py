"""Seed demo data for PCBVision."""

import asyncio
from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.security import get_password_hash
from app.database.base import Base
from app.models import (
    AIModel,
    AIModelVersion,
    CameraConfiguration,
    InspectionToolModel,
    ModbusConfiguration,
    ModbusMapping,
    Product,
    Recipe,
    RecipeVersion,
    ReferenceImage,
    RegionOfInterest,
    Role,
    Rule,
    Station,
    User,
)

settings = get_settings()


def generate_demo_pcb(path: Path) -> tuple[int, int]:
    """Generate a synthetic PCB reference image."""
    w, h = 800, 600
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:] = (25, 22, 18)  # Dark background

    # PCB substrate (green)
    cv2.rectangle(img, (40, 40), (760, 560), (15, 55, 15), -1)
    cv2.rectangle(img, (40, 40), (760, 560), (30, 80, 30), 2)

    # Capacitor C12 (blue rectangle) - ROI 1
    cv2.rectangle(img, (120, 150), (200, 230), (180, 80, 40), -1)
    cv2.rectangle(img, (120, 150), (200, 230), (220, 120, 60), 2)
    cv2.putText(img, "C12", (130, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    # Resistor R8 (yellow) - ROI 2
    cv2.rectangle(img, (300, 180), (420, 210), (40, 180, 220), -1)
    cv2.putText(img, "R8", (340, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)

    # IC U1 (black) - ROI 3
    cv2.rectangle(img, (500, 120), (620, 280), (20, 20, 20), -1)
    cv2.rectangle(img, (500, 120), (620, 280), (60, 60, 60), 2)
    for i in range(8):
        cv2.rectangle(img, (490, 130 + i * 18), (500, 140 + i * 18), (180, 180, 180), -1)
        cv2.rectangle(img, (620, 130 + i * 18), (630, 140 + i * 18), (180, 180, 180), -1)
    cv2.putText(img, "U1", (540, 210), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

    # Fiducials
    cv2.circle(img, (60, 60), 8, (200, 200, 200), -1)
    cv2.circle(img, (740, 60), 8, (200, 200, 200), -1)
    cv2.circle(img, (60, 540), 8, (200, 200, 200), -1)
    cv2.circle(img, (740, 540), 8, (200, 200, 200), -1)

    cv2.putText(img, "PCBVision Demo PCB v1.0", (250, 500), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (150, 150, 150), 2)

    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), img)

    # Also save as capture image (slightly different for comparison testing)
    capture = img.copy()
    noise = np.random.randint(-5, 5, capture.shape, dtype=np.int16)
    capture = np.clip(capture.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    capture_path = path.parent / "capture_demo.png"
    cv2.imwrite(str(capture_path), capture)

    return w, h


async def seed(session: AsyncSession) -> None:
    # Roles
    admin_role = Role(name="administrator", description="Administrador do sistema")
    operator_role = Role(name="operator", description="Operador de inspeção")
    session.add_all([admin_role, operator_role])
    await session.flush()

    # Users
    admin = User(
        email=settings.default_admin_email,
        username="admin",
        hashed_password=get_password_hash(settings.default_admin_password),
        full_name="Administrador PCBVision",
        role_id=admin_role.id,
    )
    operator = User(
        email="operador@pcbvision.com",
        username="operador",
        hashed_password=get_password_hash("operador123"),
        full_name="Operador Demo",
        role_id=operator_role.id,
    )
    session.add_all([admin, operator])
    await session.flush()

    # Station
    station = Station(name="Estação 01", description="Estação principal de inspeção")
    session.add(station)
    await session.flush()

    # Camera config
    camera = CameraConfiguration(
        name="Câmera Simulada",
        camera_type="simulated",
        is_active=True,
        config={"folder": str(settings.demo_images_path)},
    )
    session.add(camera)

    # Modbus config
    modbus = ModbusConfiguration(
        name="Modbus Simulador",
        mode="server",
        host=settings.modbus_host,
        port=settings.modbus_port,
        is_active=True,
    )
    session.add(modbus)
    await session.flush()

    signals = [
        ("trigger", "coil", 0), ("system_ready", "coil", 1), ("system_busy", "coil", 2),
        ("result_ready", "coil", 3), ("result_ok", "coil", 4), ("result_nok", "coil", 5),
        ("error", "coil", 6), ("ack", "coil", 7), ("reset", "coil", 8), ("heartbeat", "coil", 9),
        ("error_code", "holding_register", 0), ("recipe_code", "holding_register", 1),
        ("inspection_id", "holding_register", 2),
    ]
    for name, sig_type, addr in signals:
        session.add(ModbusMapping(
            modbus_config_id=modbus.id, signal_name=name,
            signal_type=sig_type, address=addr,
        ))

    # AI Model (fictitious)
    ai_model = AIModel(name="Classificador Demo", model_type="classification", description="Modelo fictício para demonstração")
    session.add(ai_model)
    await session.flush()
    ai_version = AIModelVersion(
        ai_model_id=ai_model.id, version="1.0.0", is_fictitious=True, is_active=True,
        classes=["normal", "damaged", "displaced", "wrong_polarity", "insufficient_solder"],
    )
    session.add(ai_version)
    await session.flush()

    # Product & Recipe
    product = Product(name="PCB Demo Board", code="PCB-DEMO-001", description="Placa de demonstração PCBVision")
    session.add(product)
    await session.flush()

    recipe = Recipe(
        product_id=product.id, name="Receita Demo PCB", description="Receita de demonstração com 3 ROIs",
        status="published", is_active=True,
    )
    session.add(recipe)
    await session.flush()

    # Generate reference image
    ref_path = settings.demo_images_path / "reference_pcb.png"
    width, height = generate_demo_pcb(ref_path)

    recipe_version = RecipeVersion(
        recipe_id=recipe.id, version="1.0.0", status="published", author_id=admin.id,
        alignment_config={
            "method": "fiducials",
            "fiducials": [
                {"x": 60, "y": 60, "label": "F1"},
                {"x": 740, "y": 60, "label": "F2"},
                {"x": 60, "y": 540, "label": "F3"},
            ],
            "fiducial_patch_size": 30,
            "fiducial_match_score": 0.55,
            "min_match_score": 0.45,
        },
        trigger_config={"manual_enabled": True, "modbus_enabled": True},
        approval_criteria={"max_non_critical_failures": 0},
        expected_resolution=f"{width}x{height}",
        camera_config={"type": "simulated"},
    )
    session.add(recipe_version)
    await session.flush()

    ref_image = ReferenceImage(
        recipe_version_id=recipe_version.id, file_path=str(ref_path),
        width=width, height=height, pixel_to_mm=0.05,
    )
    session.add(ref_image)

    # ROI 1 - Capacitor C12
    roi1 = RegionOfInterest(
        recipe_version_id=recipe_version.id, name="Capacitor C12", designator="C12",
        component_type="capacitor", geometry={"shape_type": "rectangle", "x": 120, "y": 150, "width": 80, "height": 80, "rotation": 0},
        color="#2F8FFF", sort_order=0,
    )
    session.add(roi1)
    await session.flush()

    session.add_all([
        InspectionToolModel(roi_id=roi1.id, name="Presença C12", tool_type="presence", enabled=True, execution_order=0,
                            parameters={"method": "template_correlation", "threshold": 0.6}),
    ])

    # ROI 2 - Resistor R8
    roi2 = RegionOfInterest(
        recipe_version_id=recipe_version.id, name="Resistor R8", designator="R8",
        component_type="resistor", geometry={"shape_type": "rectangle", "x": 300, "y": 180, "width": 120, "height": 30, "rotation": 0},
        color="#35C76F", sort_order=1,
    )
    session.add(roi2)
    await session.flush()

    session.add_all([
        InspectionToolModel(roi_id=roi2.id, name="Presença R8", tool_type="presence", enabled=True, execution_order=0,
                            parameters={"method": "template_correlation", "threshold": 0.6}),
    ])

    # ROI 3 - IC U1
    roi3 = RegionOfInterest(
        recipe_version_id=recipe_version.id, name="Circuito Integrado U1", designator="U1",
        component_type="ic", geometry={"shape_type": "rectangle", "x": 500, "y": 120, "width": 120, "height": 160, "rotation": 0},
        color="#F5B82E", sort_order=2,
    )
    session.add(roi3)
    await session.flush()

    session.add_all([
        InspectionToolModel(roi_id=roi3.id, name="Presença U1", tool_type="presence", enabled=True, execution_order=0,
                            parameters={"method": "template_correlation", "threshold": 0.55}),
    ])

    # Rules
    session.add_all([
        Rule(recipe_version_id=recipe_version.id, roi_id=roi1.id, name="C12 ausente = NOK",
             expression={"type": "presence_false"}, result_on_match="NOK", priority=10, is_critical=True),
        Rule(recipe_version_id=recipe_version.id, name="Regra global PCB OK",
             expression={"type": "diff_below", "threshold": 15.0}, result_on_match="OK", priority=1),
    ])

    await session.commit()
    print("Seed concluído com sucesso!")
    print(f"  Admin: {settings.default_admin_email} / {settings.default_admin_password}")
    print(f"  Operador: operador@pcbvision.com / operador123")
    print(f"  Imagem referência: {ref_path}")


async def main():
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        existing = await session.execute(select(Product).where(Product.code == "PCB-DEMO-001"))
        if existing.scalar_one_or_none():
            print("Dados demo já existem, pulando seed.")
            return
        await seed(session)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
