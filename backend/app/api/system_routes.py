"""Additional API route for modbus and system."""

from fastapi import APIRouter

router = APIRouter()


def _get_app_state():
    from app.main import app_state
    return app_state


@router.get("/modbus/status")
async def modbus_status():
    state = _get_app_state()
    if state.modbus_state_machine:
        return state.modbus_state_machine.get_status()
    return {"state": "OFFLINE", "coils": {}, "holding_registers": {}, "logs": []}


@router.post("/modbus/trigger")
async def modbus_simulate_trigger():
    state = _get_app_state()
    if not state.modbus_state_machine:
        return {"error": "Modbus não inicializado"}
    state.modbus_state_machine.store.write_coil(0, True)
    state.modbus_state_machine.poll()
    return {"status": "trigger_sent", "state": state.modbus_state_machine.state.value}


@router.post("/modbus/ack")
async def modbus_simulate_ack():
    state = _get_app_state()
    if not state.modbus_state_machine:
        return {"error": "Modbus não inicializado"}
    state.modbus_state_machine.store.write_coil(7, True)
    state.modbus_state_machine.poll()
    return {"status": "ack_sent", "state": state.modbus_state_machine.state.value}


@router.post("/modbus/reset")
async def modbus_reset():
    state = _get_app_state()
    if not state.modbus_state_machine:
        return {"error": "Modbus não inicializado"}
    state.modbus_state_machine.store.write_coil(8, True)
    state.modbus_state_machine.poll()
    return {"status": "reset", "state": state.modbus_state_machine.state.value}


async def system_status():
    from app.core.config import get_settings
    settings = get_settings()
    state = _get_app_state()
    modbus = state.modbus_state_machine.get_status() if state.modbus_state_machine else {}
    return {
        "online": state.is_ready,
        "version": settings.app_version,
        "camera": state.camera.get_status(),
        "modbus": modbus,
    }
