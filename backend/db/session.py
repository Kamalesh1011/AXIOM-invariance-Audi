"""SQLAlchemy session + ORM models for AXIOM audit sessions.

Stores: uploaded model/dataset paths, saved DAGs, and full audit results.
SQLite is used for zero-config local persistence.

On Vercel (serverless), the DB and uploads are stored in /tmp which is
writable within a single invocation and may persist across warm starts.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from sqlalchemy import Column, DateTime, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# On Vercel, use /tmp for ephemeral storage (the only writable directory).
_IS_VERCEL = os.environ.get("VERCEL") == "1"
if _IS_VERCEL:
    _ROOT = Path("/tmp/axiom")
    _ROOT.mkdir(parents=True, exist_ok=True)
    DB_PATH = _ROOT / "axiom.db"
    UPLOADS_ROOT = _ROOT / "uploads"
else:
    DB_PATH = Path(__file__).resolve().parent.parent / "axiom.db"
    UPLOADS_ROOT = Path(__file__).resolve().parent.parent / "uploads"

DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class AuditSessionRow(Base):
    __tablename__ = "audit_sessions"

    session_id = Column(String, primary_key=True)
    model_path = Column(String, nullable=True)
    model_type = Column(String, nullable=True)
    dataset_path = Column(String, nullable=True)
    target_column = Column(String, nullable=True)
    environments_column = Column(String, nullable=True)
    features_json = Column(Text, nullable=True)  # list of feature names
    created_at = Column(DateTime, default=datetime.utcnow)


class DAGRow(Base):
    __tablename__ = "dags"

    id = Column(String, primary_key=True)  # == session_id (one DAG per session)
    session_id = Column(String, index=True)
    nodes_json = Column(Text, nullable=False)
    edges_json = Column(Text, nullable=False)
    method = Column(String, default="manual")
    created_at = Column(DateTime, default=datetime.utcnow)


class AuditResultRow(Base):
    __tablename__ = "audit_results"

    audit_id = Column(String, primary_key=True)
    session_id = Column(String, index=True)
    result_json = Column(Text, nullable=False)  # full AuditResult payload
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db() -> None:
    """Create all tables and the uploads directory tree. Idempotent."""
    Base.metadata.create_all(bind=engine)
    for sub in ("models", "datasets"):
        (UPLOADS_ROOT / sub).mkdir(parents=True, exist_ok=True)


def get_db():
    """FastAPI dependency that yields a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def save_dag(db, session_id: str, nodes: list, edges: list, method: str = "manual") -> None:
    payload = {
        "session_id": session_id,
        "nodes_json": json.dumps(nodes),
        "edges_json": json.dumps(edges),
        "method": method,
    }
    existing = db.query(DAGRow).filter(DAGRow.id == session_id).one_or_none()
    if existing:
        existing.nodes_json = payload["nodes_json"]
        existing.edges_json = payload["edges_json"]
        existing.method = method
    else:
        db.add(DAGRow(id=session_id, **payload))
    db.commit()


def load_dag(db, session_id: str) -> dict | None:
    row = db.query(DAGRow).filter(DAGRow.id == session_id).one_or_none()
    if not row:
        return None
    return {
        "nodes": json.loads(row.nodes_json),
        "edges": json.loads(row.edges_json),
        "method": row.method,
    }


def save_audit_result(db, audit_id: str, session_id: str, result: dict) -> None:
    existing = db.query(AuditResultRow).filter(AuditResultRow.audit_id == audit_id).one_or_none()
    if existing:
        existing.result_json = json.dumps(result)
    else:
        db.add(AuditResultRow(audit_id=audit_id, session_id=session_id, result_json=json.dumps(result)))
    db.commit()


def load_audit_result(db, audit_id: str) -> dict | None:
    row = db.query(AuditResultRow).filter(AuditResultRow.audit_id == audit_id).one_or_none()
    if not row:
        return None
    return json.loads(row.result_json)
