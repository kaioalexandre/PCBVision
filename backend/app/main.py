from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.api.camera_routes import router as camera_router
from app.api.recipe_routes import router as recipe_router
from app.api.static_routes import router as static_router
from app.api.system_routes import router as system_router
from app.api.alignment_routes import router as alignment_router
from app.api.websocket import router as ws_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.state import AppState

settings = get_settings()
app_state = AppState()


def _frontend_dist() -> Path | None:
    candidates = [
        Path(__file__).resolve().parents[2] / "frontend" / "dist",
        Path(__file__).resolve().parents[1] / "frontend_dist",
    ]
    if settings.desktop_data_dir:
        candidates.insert(0, settings.desktop_data_dir / "frontend" / "dist")
    for path in candidates:
        if (path / "index.html").exists():
            return path
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.debug)
    await app_state.initialize()
    yield
    await app_state.shutdown()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix=settings.api_prefix)
app.include_router(camera_router, prefix=settings.api_prefix)
app.include_router(recipe_router, prefix=settings.api_prefix)
app.include_router(system_router, prefix=settings.api_prefix)
app.include_router(static_router, prefix=settings.api_prefix)
app.include_router(alignment_router, prefix=settings.api_prefix)
app.include_router(ws_router, prefix=settings.api_prefix)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": settings.app_version,
        "ready": app_state.is_ready,
        "desktop_mode": settings.desktop_mode,
    }


_frontend = _frontend_dist()
if _frontend is not None:
    app.mount("/", StaticFiles(directory=str(_frontend), html=True), name="frontend")
else:

    @app.get("/")
    async def root():
        return {
            "message": "PCBVision API",
            "docs": "/docs",
            "hint": "Build frontend (npm run build) or run npm run dev on port 5173",
        }
