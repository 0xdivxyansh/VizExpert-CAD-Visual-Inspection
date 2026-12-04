"""FastAPI application entrypoint for VizExpert."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import settings
from app.core.database import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("vizexpert")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing VizExpert database and storage directories...")
    init_db()
    yield
    logger.info("Shutting down VizExpert backend.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="CAD-Based Industrial Visual Quality Inspection System REST API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-VizExpert-Session"],
)

app.include_router(api_router)
