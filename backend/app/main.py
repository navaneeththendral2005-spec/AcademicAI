from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import db
from app.core.config import FRONTEND_DIR
from app.api.routes.auth import router as auth_router
from app.api.routes.documents import router as document_router
from app.api.routes.learning import router as learning_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="Academic Intelligence Platform",
    description="AI-powered academic document intelligence and examination preparation system",
    version="1.0.0",
    lifespan=lifespan,
)


app.include_router(document_router)
app.include_router(auth_router)
app.include_router(learning_router)


@app.get("/health")
async def health_check():

    return {
        "status": "healthy"
    }


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
