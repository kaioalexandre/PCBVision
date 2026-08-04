import io
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from app.services.camera.adapter import list_usb_cameras

router = APIRouter()


def _get_app_state():
    from app.main import app_state
    return app_state


class CameraSwitchRequest(BaseModel):
    camera_type: str  # simulated | usb
    device_index: int = 1
    width: int = 0
    height: int = 0


@router.get("/cameras/status")
async def camera_status():
    state = _get_app_state()
    return {**state.camera.get_status(), "camera_type": state.camera_type}


@router.get("/cameras/list")
async def camera_list(force: bool = False):
    state = _get_app_state()
    active = state.camera.get_status() if state.camera_type == "usb" else None
    devices = await list_usb_cameras(force=force, active_status=active)
    return {"devices": devices}


@router.post("/cameras/connect")
async def camera_connect():
    state = _get_app_state()
    ok = await state.camera.connect()
    return {"connected": ok, **state.camera.get_status()}


@router.post("/cameras/switch")
async def camera_switch(data: CameraSwitchRequest):
    state = _get_app_state()
    config: dict[str, Any] = {}
    if data.camera_type == "usb":
        config = {"device_index": data.device_index, "width": data.width, "height": data.height}
        if (
            state.camera_type == "usb"
            and state.camera.is_connected()
            and state.camera_config.get("device_index") == data.device_index
        ):
            return {"connected": True, **state.camera.get_status(), "camera_type": state.camera_type}
    ok = await state.switch_camera(data.camera_type, config)
    if not ok:
        raise HTTPException(400, f"Não foi possível conectar câmera {data.camera_type}")
    return {"connected": ok, **state.camera.get_status(), "camera_type": state.camera_type}


@router.post("/cameras/live-view/start")
async def live_view_start():
    state = _get_app_state()
    await state.camera.start_live_view()
    return {"live_view": True}


@router.post("/cameras/live-view/stop")
async def live_view_stop():
    state = _get_app_state()
    await state.camera.stop_live_view()
    return {"live_view": False}


def _encode_jpeg(image: np.ndarray, quality: int = 85) -> bytes:
    ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise HTTPException(500, "Falha ao codificar imagem")
    return buf.tobytes()


@router.get("/cameras/preview")
async def camera_preview():
    state = _get_app_state()
    frame = await state.camera.get_preview_frame()
    if frame is None:
        raise HTTPException(503, "Câmera não disponível")
    return Response(content=_encode_jpeg(frame), media_type="image/jpeg")


@router.post("/cameras/capture")
async def camera_capture():
    """Capture a single frame and return as JPEG."""
    state = _get_app_state()
    try:
        result = await state.camera.capture()
    except Exception as exc:
        raise HTTPException(503, str(exc)) from exc
    return Response(
        content=_encode_jpeg(result.image),
        media_type="image/jpeg",
        headers={
            "X-Image-Width": str(result.width),
            "X-Image-Height": str(result.height),
        },
    )
