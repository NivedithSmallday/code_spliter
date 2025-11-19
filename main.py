"""FastAPI application entry point"""
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from api.routes import router
from src.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="PR Splitter",
    description="Automatically split large PRs into functional branches based on dependency analysis",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router)

# Create temp directory
settings.temp_dir.mkdir(parents=True, exist_ok=True)


@app.on_event("startup")
async def startup_event():
    """Startup event"""
    logger.info("=" * 60)
    logger.info("🚀 PR SPLITTER SERVER STARTING")
    logger.info("=" * 60)
    logger.info(f"Host: {settings.server_host}")
    logger.info(f"Port: {settings.server_port}")
    logger.info(f"PR File Threshold: {settings.pr_file_threshold}")
    logger.info(f"Temp Directory: {settings.temp_dir}")
    logger.info("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown event"""
    logger.info("PR Splitter server shutting down...")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=False,
        log_level="info"
    )