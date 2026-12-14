from fastapi import FastAPI

from app.upload import router as upload_router
from app.processing import router as processing_router
from app.stage2.router import router as stage2_router

app = FastAPI(title="Scan-to-Text API")

app.include_router(upload_router)
app.include_router(processing_router)
app.include_router(stage2_router)


@app.get("/api/health")
def health_check():
    return {"status": "healthy"}