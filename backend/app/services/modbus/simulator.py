import asyncio
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app.core.enums import ModbusState
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ModbusSignal:
    name: str
    signal_type: str  # coil, holding_register, input_register
    address: int
    bit_offset: int | None = None


@dataclass
class ModbusRegisterStore:
    coils: dict[int, bool] = field(default_factory=dict)
    holding_registers: dict[int, int] = field(default_factory=dict)
    input_registers: dict[int, int] = field(default_factory=dict)

    def read_coil(self, address: int) -> bool:
        return self.coils.get(address, False)

    def write_coil(self, address: int, value: bool) -> None:
        self.coils[address] = value

    def read_holding(self, address: int) -> int:
        return self.holding_registers.get(address, 0)

    def write_holding(self, address: int, value: int) -> None:
        self.holding_registers[address] = value


DEFAULT_MAPPING = {
    "trigger": ModbusSignal("trigger", "coil", 0),
    "system_ready": ModbusSignal("system_ready", "coil", 1),
    "system_busy": ModbusSignal("system_busy", "coil", 2),
    "result_ready": ModbusSignal("result_ready", "coil", 3),
    "result_ok": ModbusSignal("result_ok", "coil", 4),
    "result_nok": ModbusSignal("result_nok", "coil", 5),
    "error": ModbusSignal("error", "coil", 6),
    "ack": ModbusSignal("ack", "coil", 7),
    "reset": ModbusSignal("reset", "coil", 8),
    "heartbeat": ModbusSignal("heartbeat", "coil", 9),
    "error_code": ModbusSignal("error_code", "holding_register", 0),
    "recipe_code": ModbusSignal("recipe_code", "holding_register", 1),
    "inspection_id": ModbusSignal("inspection_id", "holding_register", 2),
}


class ModbusStateMachine:
    def __init__(
        self,
        store: ModbusRegisterStore,
        mapping: dict[str, ModbusSignal] | None = None,
        on_trigger: Callable[[], None] | None = None,
    ):
        self.store = store
        self.mapping = mapping or DEFAULT_MAPPING
        self.on_trigger = on_trigger
        self.state = ModbusState.OFFLINE
        self._last_trigger = False
        self._lock = threading.Lock()
        self._logs: list[dict[str, Any]] = []
        self._heartbeat_task: asyncio.Task | None = None

    def _signal(self, name: str) -> ModbusSignal | None:
        return self.mapping.get(name)

    def _write_coil(self, name: str, value: bool) -> None:
        sig = self._signal(name)
        if sig:
            self.store.write_coil(sig.address, value)

    def _read_coil(self, name: str) -> bool:
        sig = self._signal(name)
        return self.store.read_coil(sig.address) if sig else False

    def _write_register(self, name: str, value: int) -> None:
        sig = self._signal(name)
        if sig:
            self.store.write_holding(sig.address, value)

    def log(self, message: str, data: dict[str, Any] | None = None) -> None:
        entry = {"timestamp": time.time(), "message": message, "state": self.state.value, "data": data or {}}
        self._logs.append(entry)
        if len(self._logs) > 500:
            self._logs = self._logs[-500:]
        logger.info("modbus", message=message, state=self.state.value)

    def connect(self) -> None:
        with self._lock:
            self.state = ModbusState.READY
            self._write_coil("system_ready", True)
            self._write_coil("system_busy", False)
            self._write_coil("result_ready", False)
            self._write_coil("error", False)
            self.log("Modbus conectado - estado READY")

    def disconnect(self) -> None:
        with self._lock:
            self.state = ModbusState.OFFLINE
            self.log("Modbus desconectado")

    def poll(self) -> None:
        with self._lock:
            if self.state == ModbusState.OFFLINE:
                return

            trigger = self._read_coil("trigger")
            ack = self._read_coil("ack")
            reset = self._read_coil("reset")

            if reset:
                self._handle_reset()
                return

            if self.state == ModbusState.READY:
                if trigger and not self._last_trigger:
                    self._handle_trigger()
                self._last_trigger = trigger

            elif self.state == ModbusState.WAITING_ACK:
                if ack:
                    self._handle_ack()

    def _handle_trigger(self) -> None:
        if self.state != ModbusState.READY:
            self.log("Trigger ignorado - sistema não está READY")
            return

        self.state = ModbusState.TRIGGER_RECEIVED
        self._write_coil("system_ready", False)
        self._write_coil("system_busy", True)
        self.log("Trigger recebido (borda de subida)")

        if self.on_trigger:
            threading.Thread(target=self.on_trigger, daemon=True).start()

    def start_acquiring(self) -> None:
        with self._lock:
            self.state = ModbusState.ACQUIRING
            self.log("Aquisição iniciada")

    def start_processing(self) -> None:
        with self._lock:
            self.state = ModbusState.PROCESSING
            self.log("Processamento iniciado")

    def set_result(self, is_ok: bool, inspection_id: int = 0, error_code: int = 0) -> None:
        with self._lock:
            self._write_coil("result_ok", is_ok)
            self._write_coil("result_nok", not is_ok)
            self._write_coil("error", error_code > 0)
            self._write_register("inspection_id", inspection_id)
            self._write_register("error_code", error_code)
            self._write_coil("result_ready", True)
            self._write_coil("system_busy", False)
            self.state = ModbusState.WAITING_ACK
            self.log(f"Resultado disponível: {'OK' if is_ok else 'NOK'}", {"inspection_id": inspection_id})

    def set_error(self, error_code: int, message: str = "") -> None:
        with self._lock:
            self.state = ModbusState.ERROR
            self._write_coil("error", True)
            self._write_coil("system_busy", False)
            self._write_coil("system_ready", False)
            self._write_register("error_code", error_code)
            self.log(f"Erro Modbus: {message}", {"error_code": error_code})

    def _handle_ack(self) -> None:
        self._write_coil("result_ready", False)
        self._write_coil("result_ok", False)
        self._write_coil("result_nok", False)
        self._write_coil("ack", False)
        self._write_coil("trigger", False)
        self._last_trigger = False
        self.state = ModbusState.READY
        self._write_coil("system_ready", True)
        self.log("ACK recebido - retornando a READY")

    def _handle_reset(self) -> None:
        for addr in list(self.store.coils.keys()):
            self.store.write_coil(addr, False)
        self._last_trigger = False
        self.state = ModbusState.READY
        self._write_coil("system_ready", True)
        self._write_coil("reset", False)
        self.log("Reset executado")

    def toggle_heartbeat(self) -> None:
        current = self._read_coil("heartbeat")
        self._write_coil("heartbeat", not current)

    def get_status(self) -> dict[str, Any]:
        return {
            "state": self.state.value,
            "coils": dict(self.store.coils),
            "holding_registers": dict(self.store.holding_registers),
            "logs": self._logs[-20:],
        }


class ModbusSimulator:
    """In-process Modbus TCP simulator for development."""

    def __init__(self, host: str = "0.0.0.0", port: int = 5020):
        self.host = host
        self.port = port
        self.store = ModbusRegisterStore()
        self.state_machine: ModbusStateMachine | None = None
        self._server = None
        self._running = False

    def setup(self, on_trigger: Callable[[], None] | None = None) -> ModbusStateMachine:
        self.state_machine = ModbusStateMachine(self.store, on_trigger=on_trigger)
        return self.state_machine

    async def start(self) -> None:
        try:
            from pymodbus.server import StartAsyncTcpServer
            from pymodbus.datastore import ModbusSequentialDataBlock, ModbusServerContext
            from pymodbus.datastore.context import ModbusDeviceContext

            class DynamicDataBlock(ModbusSequentialDataBlock):
                def __init__(self, store: ModbusRegisterStore, block_type: str):
                    super().__init__(0, [0] * 100)
                    self._store = store
                    self._block_type = block_type

                def getValues(self, address, count=1):
                    if self._block_type == "coil":
                        return [self._store.read_coil(address + i) for i in range(count)]
                    return [self._store.read_holding(address + i) for i in range(count)]

                def setValues(self, address, values):
                    for i, val in enumerate(values):
                        if self._block_type == "coil":
                            self._store.write_coil(address + i, bool(val))
                        else:
                            self._store.write_holding(address + i, int(val))

            coils = DynamicDataBlock(self.store, "coil")
            hr = DynamicDataBlock(self.store, "hr")
            context = ModbusDeviceContext(di=coils, co=coils, hr=hr, ir=hr)
            self._server_context = ModbusServerContext(devices=context, single=True)

            self._running = True
            if self.state_machine:
                self.state_machine.connect()

            asyncio.create_task(self._poll_loop())
            logger.info("modbus_simulator_started", host=self.host, port=self.port)
        except Exception as exc:
            logger.warning("modbus_server_fallback", error=str(exc))
            if self.state_machine:
                self.state_machine.connect()

    async def _poll_loop(self) -> None:
        while self._running and self.state_machine:
            self.state_machine.poll()
            self.state_machine.toggle_heartbeat()
            await asyncio.sleep(0.1)

    def stop(self) -> None:
        self._running = False
        if self.state_machine:
            self.state_machine.disconnect()
