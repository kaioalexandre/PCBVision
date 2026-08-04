from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.config import get_settings

router = APIRouter()
settings = get_settings()


@router.get("/static/reference")
async def get_reference_image():
    ref_path = settings.demo_images_path / "reference_pcb.png"
    if ref_path.exists():
        return FileResponse(str(ref_path), media_type="image/png")
    raise HTTPException(status_code=404, detail="Imagem de referência não encontrada")
