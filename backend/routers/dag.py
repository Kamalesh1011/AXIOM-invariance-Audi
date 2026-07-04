"""DAG CRUD endpoints: infer, save, retrieve."""
from __future__ import annotations

from pathlib import Path

import networkx as nx
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.dag_inference import infer_dag_pc, is_acyclic
from backend.db.session import AuditSessionRow, get_db, load_dag, save_dag
from backend.models.schemas import (
    DAGInferRequest,
    DAGResponse,
    DAGSaveRequest,
)

router = APIRouter()


def _load_dataset(session_id: str, db: Session) -> pd.DataFrame:
    row = db.query(AuditSessionRow).filter(AuditSessionRow.session_id == session_id).one_or_none()
    if not row or not row.dataset_path:
        raise HTTPException(status_code=404, detail=f"No dataset uploaded for session '{session_id}'.")
    path = Path(row.dataset_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Dataset file missing on disk: {path}")
    return pd.read_csv(path)


@router.post("/infer", response_model=DAGResponse)
def infer_dag(req: DAGInferRequest, db: Session = Depends(get_db)) -> DAGResponse:
    df = _load_dataset(req.session_id, db)
    if req.target_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail=f"Target column '{req.target_column}' not in dataset columns: {list(df.columns)}",
        )
    # Exclude the environments column from causal discovery when present.
    env_col = req.environments_column
    if not env_col:
        row = db.query(AuditSessionRow).filter(AuditSessionRow.session_id == req.session_id).one_or_none()
        if row and row.environments_column and row.environments_column in df.columns:
            env_col = row.environments_column
    result = infer_dag_pc(
        df,
        req.target_column,
        significance_level=req.significance_level,
        environments_column=env_col,
    )
    nodes = result["nodes"]
    edges = result["edges"]
    save_dag(db, req.session_id, nodes, edges, method=result["method"])
    return DAGResponse(nodes=nodes, edges=edges, method=result["method"])


@router.post("/save", response_model=DAGResponse)
def save_dag_endpoint(req: DAGSaveRequest, db: Session = Depends(get_db)) -> DAGResponse:
    edge_tuples = [(e.source, e.target) for e in req.edges]
    if edge_tuples and not is_acyclic(edge_tuples):
        raise HTTPException(
            status_code=400,
            detail="The submitted graph contains a cycle. A DAG must be acyclic.",
        )
    # Ensure every node referenced by edges is present in the node list.
    node_ids = {n.id for n in req.nodes}
    for u, v in edge_tuples:
        node_ids.update([u, v])
    nodes = [{"id": nid, "label": nid} for nid in sorted(node_ids)]
    edges = [{"source": u, "target": v} for u, v in edge_tuples]
    save_dag(db, req.session_id, nodes, edges, method="manual")
    return DAGResponse(nodes=nodes, edges=edges, method="manual")


@router.get("/{session_id}", response_model=DAGResponse)
def get_dag(session_id: str, db: Session = Depends(get_db)) -> DAGResponse:
    dag = load_dag(db, session_id)
    if not dag:
        raise HTTPException(status_code=404, detail=f"No DAG saved for session '{session_id}'.")
    return DAGResponse(nodes=dag["nodes"], edges=dag["edges"], method=dag.get("method", "manual"))
