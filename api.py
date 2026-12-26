"""
FastAPI server for CVR AI API.
Run with: uvicorn api:app --host 0.0.0.0 --port 8000
"""

import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from api.routes import router as api_router

app = FastAPI(
    title="CVR AI API",
    description=(
        "AI-powered Cost Value Reconciliation for construction projects. "
        "Generate CVR reports, AI narratives, and professional exports."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "name": "CVR AI API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "generate_cvr": "POST /api/v1/cvr/generate",
            "narrative": "POST /api/v1/cvr/narrative",
            "export_excel": "POST /api/v1/cvr/export/excel",
            "export_pdf": "POST /api/v1/cvr/export/pdf",
            "template": "GET /api/v1/cvr/template",
            "create_key": "POST /api/v1/auth/key",
            "usage": "GET /api/v1/auth/usage",
        },
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


app.include_router(api_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
