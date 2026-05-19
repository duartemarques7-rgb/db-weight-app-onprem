"""
backend/main.py  (updated)

Registers the unified /api/v1/components router that targets the single
SAP_PAD_SUSTAINABILITY_component_DEV table in the GLOBAL database.

The three original routers (materials, products, packaging) are removed.
If you want to keep them for backwards-compat you can re-import them below.
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import db
from .routes.components import router as components_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "app", "static")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up — initialising store …")
    db.init_store()
    yield
    logger.info("Shutting down")


app = FastAPI(
    title="SAP Sustainability Component App",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API routes ────────────────────────────────────────────────────────────────
app.include_router(components_router)


# ── Health probe (required by Databricks Apps) ────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok"}


# ── Serve the pre-built React SPA ─────────────────────────────────────────────
if os.path.isdir(STATIC_DIR):
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
