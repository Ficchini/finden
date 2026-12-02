from __future__ import annotations

from fastapi import FastAPI, HTTPException

from app.database import check_db_health
from app.modules.admin.router import router as admin_router
from app.modules.briefing_matching.router import router as matching_router
from app.modules.catalog.router import router as catalog_router
from app.modules.identity.router import router as identity_router

app = FastAPI(
    title="FINDENHUB API",
    version="0.1.0",
    description="API REST (Monolito Modular) da V1 do FINDENHUB — Eventos Corporativos.",
)

app.include_router(identity_router, prefix="/api/v1/auth", tags=["identity"])
app.include_router(catalog_router, prefix="/api/v1/vendors", tags=["catalog"])
app.include_router(matching_router, prefix="/api/v1/projects", tags=["briefing_matching"])
app.include_router(admin_router, prefix="/api/v1/admin", tags=["admin"])


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    try:
        check_db_health()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}
