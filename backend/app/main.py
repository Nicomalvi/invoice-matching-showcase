from contextlib import asynccontextmanager
from pathlib import Path

import logging

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse, JSONResponse

from app.api.invoices import router as invoices_router
from app.api.auth import User, get_current_user
from app.api.review import router as review_router
from app.db.database import SessionLocal, database_is_reachable, init_db
from app.db.reference_repo import ensure_reference_data

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # create the tables that do not exist yet
    with SessionLocal() as session:
        ensure_reference_data(session)
    yield


app = FastAPI(title="Invoice Matching", lifespan=lifespan)
app.include_router(invoices_router)
app.include_router(review_router)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/auth/me")
def current_user(user: User = Depends(get_current_user)):
    return {"username": user.username, "role": user.role, "actor": user.actor}


@app.get("/health")
def health():
    """Used by Render's health check: the service is healthy only if the database answers."""
    if not database_is_reachable():
        return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})
    return {"status": "ok", "database": "ok"}
