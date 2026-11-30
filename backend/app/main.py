"""GOSQR AI FastAPI Backend Entrypoint (Cloud Run ready)."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.services.demo_provisioning import sync_configured_demo_operators
from app.services.seed_nexus import NEXUS_COMPANY_ID, seed_nexus_technologies
from app.services.store import store

logging.basicConfig(
    level=logging.INFO,
    format='{"timestamp":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
)
logger = logging.getLogger("gosqr-backend")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not store.get_company(NEXUS_COMPANY_ID):
        seed_nexus_technologies(store)
        logger.info("Seeded deterministic Nexus Technologies baseline.")
    sync_configured_demo_operators(store)
    yield


app = FastAPI(
    title="GOSQR AI Intelligence & Simulation Engine",
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins = os.environ.get(
    "GOSQR_CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "gosqr-backend"}
