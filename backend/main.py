"""FastAPI entrypoint for AXIOM — Causal Invariance Auditor.

Mounts the four routers (upload, dag, audit, simulate) and initialises the
SQLite database + uploads directory on startup.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.db.session import UPLOADS_ROOT, init_db
from backend.routers import audit as audit_router
from backend.routers import dag as dag_router
from backend.routers import simulate as simulate_router
from backend.routers import upload as upload_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    for sub in ("models", "datasets"):
        (UPLOADS_ROOT / sub).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="AXIOM — Causal Invariance Auditor",
    description=(
        "Audit whether a trained ML model's decisions are causally grounded "
        "or spuriously correlated, and quantify the real-world risk of that gap. "
        "No LLMs — pure causal ML, statistical inference, and classical ML pipelines."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# CORS: allow the Vercel frontend + local dev. Override via env var.
_cors_origins = os.environ.get("CORS_ORIGINS", "")
if _cors_origins:
    _origins = [o.strip() for o in _cors_origins.split(",") if o.strip()]
else:
    _origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router.router, prefix="/api/upload", tags=["upload"])
app.include_router(dag_router.router, prefix="/api/dag", tags=["dag"])
app.include_router(audit_router.router, prefix="/api/audit", tags=["audit"])
app.include_router(simulate_router.router, prefix="/api/simulate", tags=["simulate"])


@app.get("/", tags=["health"])
def root() -> dict:
    return {"name": "AXIOM", "status": "ok", "version": app.version}


@app.get("/api/health", tags=["health"])
def health() -> dict:
    return {"status": "ok"}
