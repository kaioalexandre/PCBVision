import asyncio
from dataclasses import dataclass, field
from typing import Any

from app.services.camera.adapter import CameraAdapter, SimulatedCameraAdapter, create_camera_adapter
from app.services.modbus.simulator import ModbusSimulator, ModbusStateMachine


@dataclass
class AppState:
    camera: CameraAdapter = field(default_factory=lambda: SimulatedCameraAdapter())
    camera_type: str = "simulated"
    camera_config: dict[str, Any] = field(default_factory=dict)
    modbus_simulator: ModbusSimulator | None = None
    modbus_state_machine: ModbusStateMachine | None = None
    inspection_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    is_ready: bool = False

    async def initialize(self) -> None:
        await self.camera.connect()
        self.modbus_simulator = ModbusSimulator()
        self.modbus_state_machine = self.modbus_simulator.setup(
            on_trigger=self._on_modbus_trigger
        )
        await self.modbus_simulator.start()
        self.is_ready = True

    async def switch_camera(self, camera_type: str, config: dict[str, Any] | None = None) -> bool:
        await self.camera.disconnect()
        self.camera_type = camera_type
        self.camera_config = config or {}
        self.camera = create_camera_adapter(camera_type, self.camera_config)
        return await self.camera.connect()

    def _on_modbus_trigger(self) -> None:
        asyncio.get_event_loop().create_task(self._run_modbus_inspection())

    async def _run_modbus_inspection(self) -> None:
        from app.core.enums import TriggerSource
        from app.database.session import async_session_factory
        from app.services.inspection.service import InspectionService
        from app.api.websocket import broadcast_event

        async with async_session_factory() as db:
            try:
                service = InspectionService(db, self.camera, self.modbus_state_machine)
                if service.is_running:
                    return
                inspection = await service.run_inspection(trigger_source=TriggerSource.MODBUS)
                await db.commit()
                await broadcast_event("inspection_complete", {
                    "id": inspection.id,
                    "result": inspection.overall_result,
                })
            except Exception as exc:
                await db.rollback()
                if self.modbus_state_machine:
                    self.modbus_state_machine.set_error(500, str(exc))

    async def shutdown(self) -> None:
        if self.modbus_simulator:
            self.modbus_simulator.stop()
        await self.camera.disconnect()
