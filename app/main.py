"""FastAPI 应用入口。"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import ping_db
from app.routers import api, pages

settings = get_settings()
BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="电商风险控制系统",
    version="0.1.0",
    description="按 docs/项目设计.md v1.1 实现",
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.include_router(api.router)
app.include_router(pages.router)


@app.get("/health")
def health():
    """进程存活 + 数据库连通性。"""
    db_ok = False
    db_error = None
    try:
        db_ok = ping_db()
    except Exception as exc:  # noqa: BLE001
        db_error = str(exc)

    body = {
        "status": "ok" if db_ok else "degraded",
        "database": "up" if db_ok else "down",
        "llm_configured": settings.llm_configured,
        "llm_model": settings.llm_model if settings.llm_configured else None,
    }
    if db_error:
        body["database_error"] = db_error

    return JSONResponse(content=body, status_code=200 if db_ok else 503)


@app.get("/")
def root():
    return RedirectResponse(url="/ui")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
    )
