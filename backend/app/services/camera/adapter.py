import asyncio
import sys
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)

PREFERRED_RESOLUTION = (1280, 720)
FALLBACK_RESOLUTION = (640, 480)
PROBE_INDICES = (1, 0, 2, 3)
_CAMERA_LIST_CACHE: tuple[float, list[dict[str, Any]]] | None = None
_CAMERA_LIST_TTL = 30.0
_ACTIVE_USB_INDEX: int | None = None


@dataclass
class CaptureResult:
    image: np.ndarray
    width: int
    height: int
    metadata: dict[str, Any]


class CameraAdapter(ABC):
    @abstractmethod
    async def connect(self) -> bool:
        ...

    @abstractmethod
    async def disconnect(self) -> None:
        ...

    @abstractmethod
    async def capture(self) -> CaptureResult:
        ...

    @abstractmethod
    async def start_live_view(self) -> None:
        ...

    @abstractmethod
    async def stop_live_view(self) -> None:
        ...

    @abstractmethod
    def is_connected(self) -> bool:
        ...

    @abstractmethod
    def get_status(self) -> dict[str, Any]:
        ...

    async def get_preview_frame(self) -> np.ndarray | None:
        result = await self.capture()
        return result.image


class SimulatedCameraAdapter(CameraAdapter):
    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}
        self._connected = False
        self._live_view = False
        self._image_folder = Path(self.config.get("folder", "demo_data/images"))
        self._image_index = 0
        self._fallback_image: np.ndarray | None = None

    async def connect(self) -> bool:
        self._connected = True
        return True

    async def disconnect(self) -> None:
        self._connected = False
        self._live_view = False

    def _get_images(self) -> list[Path]:
        if not self._image_folder.exists():
            return []
        return sorted(self._image_folder.glob("*.png")) + sorted(self._image_folder.glob("*.jpg"))

    def _load_image(self) -> np.ndarray:
        images = self._get_images()
        if images:
            path = images[self._image_index % len(images)]
            self._image_index += 1
            img = cv2.imread(str(path))
            if img is not None:
                return img

        if self._fallback_image is not None:
            return self._fallback_image.copy()

        img = np.zeros((600, 800, 3), dtype=np.uint8)
        img[:] = (40, 35, 30)
        cv2.rectangle(img, (50, 50), (750, 550), (20, 60, 20), -1)
        cv2.putText(img, "PCB DEMO", (300, 400), cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
        return img

    async def capture(self) -> CaptureResult:
        if not self._connected:
            await self.connect()
        image = self._load_image()
        h, w = image.shape[:2]
        return CaptureResult(image=image, width=w, height=h, metadata={"source": "simulated"})

    async def start_live_view(self) -> None:
        self._live_view = True

    async def stop_live_view(self) -> None:
        self._live_view = False

    def is_connected(self) -> bool:
        return self._connected

    def get_status(self) -> dict[str, Any]:
        return {
            "connected": self._connected,
            "live_view": self._live_view,
            "type": "simulated",
            "folder": str(self._image_folder),
        }

    def set_fallback_image(self, image: np.ndarray) -> None:
        self._fallback_image = image


def _set_active_usb(index: int | None) -> None:
    global _ACTIVE_USB_INDEX
    _ACTIVE_USB_INDEX = index


def _backend_order() -> list[tuple[int, str]]:
    if sys.platform == "win32":
        return [(cv2.CAP_DSHOW, "DSHOW"), (cv2.CAP_MSMF, "MSMF")]
    return [(cv2.CAP_V4L2, "V4L2"), (cv2.CAP_ANY, "ANY")]


def _apply_low_latency(cap: cv2.VideoCapture) -> None:
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    try:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    except Exception:
        pass


def _configure_camera_quality(cap: cv2.VideoCapture, width: int = 0, height: int = 0) -> tuple[int, int]:
    _apply_low_latency(cap)
    if width > 0 and height > 0:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    else:
        tw, th = PREFERRED_RESOLUTION
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, tw)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, th)
        aw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        ah = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if aw < tw * 0.8 or ah < th * 0.8:
            fw, fh = FALLBACK_RESOLUTION
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, fw)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, fh)
    return int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))


def _read_frame_from_cap(cap: cv2.VideoCapture, retries: int = 4) -> np.ndarray | None:
    for _ in range(retries):
        cap.grab()
        ret, frame = cap.retrieve()
        if ret and frame is not None and frame.size > 0:
            return frame
        ret, frame = cap.read()
        if ret and frame is not None and frame.size > 0:
            return frame
        time.sleep(0.03)
    return None


def _open_usb_capture(index: int) -> tuple[cv2.VideoCapture | None, tuple[int, int]]:
    """Open camera, configure, warmup — single stable handle."""
    for backend, name in _backend_order():
        cap = cv2.VideoCapture(index, backend)
        if not cap.isOpened():
            cap.release()
            continue
        aw, ah = _configure_camera_quality(cap)
        frame = _read_frame_from_cap(cap, retries=5)
        if frame is None:
            cap.release()
            continue
        logger.info("camera_opened", index=index, backend=name, width=aw, height=ah)
        return cap, (aw, ah)
    return None, (0, 0)


def _probe_camera_index(index: int) -> dict[str, Any] | None:
    cap, (w, h) = _open_usb_capture(index)
    if cap is None:
        return None
    cap.release()
    return {"index": index, "width": w or 640, "height": h or 480}


def _list_usb_cameras_sync(
    force: bool = False,
    active_status: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    global _CAMERA_LIST_CACHE
    now = time.monotonic()

    if active_status and active_status.get("connected") and active_status.get("type") == "usb":
        device = {
            "index": int(active_status.get("device_index", 0)),
            "width": int(active_status.get("width", 640)),
            "height": int(active_status.get("height", 480)),
        }
        _CAMERA_LIST_CACHE = (now, [device])
        return [device]

    if _ACTIVE_USB_INDEX is not None and not force:
        if _CAMERA_LIST_CACHE is not None:
            return _CAMERA_LIST_CACHE[1]
        return []

    if not force and _CAMERA_LIST_CACHE is not None:
        cached_at, devices = _CAMERA_LIST_CACHE
        if now - cached_at < _CAMERA_LIST_TTL:
            return devices

    found: list[dict[str, Any]] = []
    for i in PROBE_INDICES:
        device = _probe_camera_index(i)
        if device is not None:
            found.append(device)

    _CAMERA_LIST_CACHE = (now, found)
    return found


def invalidate_camera_list_cache() -> None:
    global _CAMERA_LIST_CACHE
    _CAMERA_LIST_CACHE = None


async def list_usb_cameras(
    force: bool = False,
    active_status: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    return await asyncio.to_thread(_list_usb_cameras_sync, force, active_status)


def _enhance_frame(frame: np.ndarray) -> np.ndarray:
    blurred = cv2.GaussianBlur(frame, (0, 0), 1.0)
    return cv2.addWeighted(frame, 1.25, blurred, -0.25, 0)


class UsbCameraAdapter(CameraAdapter):
    """USB camera via OpenCV VideoCapture."""

    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}
        self.device_index = int(self.config.get("device_index", 1))
        self.width = int(self.config.get("width", 0))
        self.height = int(self.config.get("height", 0))
        self._cap: cv2.VideoCapture | None = None
        self._connected = False
        self._live_view = False
        self._lock = asyncio.Lock()
        self._actual_size = (0, 0)
        self._last_frame: np.ndarray | None = None
        self._fail_count = 0

    def _connect_sync(self) -> bool:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        _set_active_usb(None)

        cap, (aw, ah) = _open_usb_capture(self.device_index)
        if cap is None:
            logger.error("usb_camera_open_failed", device=self.device_index)
            self._connected = False
            _set_active_usb(None)
            return False

        self._cap = cap
        self._actual_size = (aw, ah)
        self._connected = True
        self._fail_count = 0
        _set_active_usb(self.device_index)
        invalidate_camera_list_cache()
        logger.info("usb_camera_connected", device=self.device_index, width=aw, height=ah)
        return True

    async def connect(self) -> bool:
        async with self._lock:
            return await asyncio.to_thread(self._connect_sync)

    def _disconnect_sync(self) -> None:
        self._live_view = False
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self._connected = False
        self._last_frame = None
        if _ACTIVE_USB_INDEX == self.device_index:
            _set_active_usb(None)

    async def disconnect(self) -> None:
        async with self._lock:
            await asyncio.to_thread(self._disconnect_sync)

    def _read_frame_sync(self, *, enhance: bool) -> CaptureResult:
        if not self._connected or self._cap is None or not self._cap.isOpened():
            raise RuntimeError(f"Câmera USB não conectada (índice {self.device_index})")

        frame = _read_frame_from_cap(self._cap, retries=3)
        if frame is None:
            self._fail_count += 1
            if self._fail_count >= 3:
                logger.warning("usb_reconnect_after_failures", device=self.device_index)
                if not self._connect_sync():
                    raise RuntimeError("Falha ao reconectar câmera USB")
                frame = _read_frame_from_cap(self._cap, retries=5)
            elif self._last_frame is not None:
                frame = self._last_frame.copy()
            else:
                raise RuntimeError("Falha ao capturar frame da câmera USB")

        self._fail_count = 0
        self._last_frame = frame.copy()
        if enhance:
            frame = _enhance_frame(frame)
        h, w = frame.shape[:2]
        return CaptureResult(
            image=frame,
            width=w,
            height=h,
            metadata={"source": "usb", "device_index": self.device_index},
        )

    async def capture(self) -> CaptureResult:
        async with self._lock:
            if not self.is_connected():
                ok = await asyncio.to_thread(self._connect_sync)
                if not ok:
                    raise RuntimeError(f"Não foi possível abrir câmera USB (índice {self.device_index})")
            return await asyncio.to_thread(self._read_frame_sync, enhance=True)

    async def get_preview_frame(self) -> np.ndarray | None:
        try:
            async with self._lock:
                if not self.is_connected():
                    ok = await asyncio.to_thread(self._connect_sync)
                    if not ok:
                        return self._last_frame.copy() if self._last_frame is not None else None
                result = await asyncio.to_thread(self._read_frame_sync, enhance=False)
                return result.image
        except Exception as exc:
            logger.warning("usb_preview_failed", error=str(exc), device=self.device_index)
            if self._last_frame is not None:
                return self._last_frame.copy()
            return None

    async def start_live_view(self) -> None:
        if not self.is_connected():
            await self.connect()
        self._live_view = True

    async def stop_live_view(self) -> None:
        self._live_view = False

    def is_connected(self) -> bool:
        return self._connected and self._cap is not None and self._cap.isOpened()

    def get_status(self) -> dict[str, Any]:
        actual_w, actual_h = self._actual_size
        if self._cap and self._cap.isOpened():
            actual_w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return {
            "connected": self.is_connected(),
            "live_view": self._live_view,
            "type": "usb",
            "device_index": self.device_index,
            "width": actual_w,
            "height": actual_h,
        }


def create_camera_adapter(camera_type: str, config: dict[str, Any] | None = None) -> CameraAdapter:
    if camera_type in ("simulated", "folder", "file"):
        return SimulatedCameraAdapter(config)
    if camera_type == "usb":
        return UsbCameraAdapter(config)
    raise ValueError(f"Unsupported camera type: {camera_type}")
