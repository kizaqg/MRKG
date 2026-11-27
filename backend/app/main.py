"""Точка входа backend: API + раздача собранного интерфейса."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import catalog, coefficients, exports, imports, plans
from .config import BACKEND_DIR, settings


def migrate_and_seed():
    """Накатывает миграции и при пустой БД заполняет справочники и тестовые МП."""
    from alembic import command
    from alembic.config import Config

    from .db import SessionLocal
    from .services import seed

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(cfg, "head")
    with SessionLocal() as s:
        seed(s)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    migrate_and_seed()
    yield


app = FastAPI(title="MRKG API", version="0.3.0", lifespan=lifespan,
              description="Программа для работы с медиапланами")
# Разрешаем запросы dev-сервера интерфейса (vite на порту 5173)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

for r in (catalog.router, coefficients.router, plans.router, exports.router, imports.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"ok": True}


dist: Path = settings.frontend_dist
if (dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        # все не-API адреса отдают интерфейс (маршрутизация на стороне React)
        if path.startswith("api/"):
            return JSONResponse({"detail": "Не найдено"}, status_code=404)
        f = dist / path
        if path and f.is_file():
            return FileResponse(f)
        return FileResponse(dist / "index.html")
