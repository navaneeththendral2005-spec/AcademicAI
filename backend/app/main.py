from fastapi import FastAPI

from app.api.routes.documents import router as document_router


app = FastAPI(
    title="Academic Intelligence Platform",
    description="AI-powered academic document intelligence and examination preparation system",
    version="1.0.0"
)


app.include_router(document_router)


@app.get("/")
async def root():

    return {
        "message": "Academic Intelligence Platform API",
        "status": "Running",
        "phase": "Phase 1 - Document Intelligence Engine"
    }


@app.get("/health")
async def health_check():

    return {
        "status": "healthy"
    }