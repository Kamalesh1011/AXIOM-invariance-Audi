"""Core audit pipeline endpoint.

Wires together: model + dataset load -> environment resolution -> ICP ->
permutation importance -> spurious scoring -> overall causal validity score.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from backend.core.icp_engine import ICPEngine
from backend.core.model_wrapper import ModelLoadError, ModelWrapper
from backend.core.spurious_scorer import SpuriousScorer
from backend.db.session import (
    AuditSessionRow,
    get_db,
    load_audit_result,
    load_dag,
    save_audit_result,
)
from backend.models.schemas import (
    AuditResult,
    AuditRunRequest,
    DAGSchema,
    FeatureRiskScore,
    ICPSummary,
)

router = APIRouter()


def _load_session(session_id: str, db: Session) -> AuditSessionRow:
    row = db.query(AuditSessionRow).filter(AuditSessionRow.session_id == session_id).one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail=f"Unknown session_id '{session_id}'.")
    return row


def _load_model(row: AuditSessionRow) -> ModelWrapper:
    if not row.model_path or not Path(row.model_path).exists():
        raise HTTPException(status_code=404, detail="Model file missing for this session.")
    try:
        return ModelWrapper.load(row.model_path)
    except ModelLoadError as e:
        raise HTTPException(status_code=422, detail=f"Could not load model: {e}") from e


def _load_dataset(row: AuditSessionRow) -> pd.DataFrame:
    if not row.dataset_path or not Path(row.dataset_path).exists():
        raise HTTPException(status_code=404, detail="Dataset file missing for this session.")
    return pd.read_csv(row.dataset_path)


@router.post("/run", response_model=AuditResult)
def run_audit(req: AuditRunRequest, db: Session = Depends(get_db)) -> AuditResult:
    row = _load_session(req.session_id, db)
    wrapper = _load_model(row)
    df = _load_dataset(row)

    if req.target_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail=f"Target column '{req.target_column}' not in dataset.",
        )

    dag_edges = [(e.source, e.target) for e in req.dag_edges] if req.dag_edges else []
    if not dag_edges:
        # Use a saved DAG if one exists for the session.
        saved = load_dag(db, req.session_id)
        if saved:
            dag_edges = [(e["source"], e["target"]) for e in saved["edges"]]

    # Persist config on the session row.
    row.target_column = req.target_column
    row.environments_column = req.environments_column
    db.commit()

    # --- ICP + model reliance ---
    engine = ICPEngine(
        df,
        target_col=req.target_column,
        environments_col=req.environments_column,
        dag_edges=dag_edges,
        significance_level=req.significance_level,
    )

    feature_cols = [
        c for c in df.columns if c != req.target_column and c != engine.environments_col
    ]
    # If the model declares its own feature list, use it (and drop env col).
    model_features = list(getattr(wrapper.model, "_axiom_features", None) or feature_cols)
    X = df[model_features].copy()
    y = df[req.target_column]

    reliance = engine.compute_model_reliance_vs_icp(wrapper.model, X, y)

    # --- Spurious scoring ---
    scorer = SpuriousScorer()
    feature_scores = scorer.compute(
        icp_results=engine.run_icp(),
        model_reliance=reliance,
        dag_edges=dag_edges,
        target_col=req.target_column,
    )

    overall_score, overall_label = scorer.overall_score(feature_scores)

    # Baseline accuracy for context (encode categoricals the same way the
    # reliance computation does so the model receives the features it expects).
    baseline_acc = None
    try:
        from sklearn.metrics import accuracy_score

        X_eval = engine._prepare_for_model(X, model_features)
        preds = wrapper.predict(X_eval)
        baseline_acc = float(accuracy_score(y, preds))
    except Exception:
        baseline_acc = None

    # ICP summary.
    icp = engine.run_icp()
    invariant = [f for f, v in icp.items() if v["invariant"]]
    non_invariant = [f for f, v in icp.items() if not v["invariant"]]

    audit_id = uuid.uuid4().hex[:12]
    dag_schema = None
    saved_dag = load_dag(db, req.session_id)
    if saved_dag:
        dag_schema = DAGSchema(nodes=saved_dag["nodes"], edges=saved_dag["edges"])

    result = AuditResult(
        audit_id=audit_id,
        session_id=req.session_id,
        overall_causal_validity_score=overall_score,
        overall_risk_label=overall_label,
        feature_scores=[FeatureRiskScore(**fs) for fs in feature_scores],
        environments_used=len(engine.environments),
        environments_column=req.environments_column,
        synthetic_environments=engine.synthetic,
        icp_summary=ICPSummary(
            invariant_features=invariant,
            non_invariant_features=non_invariant,
            environments_tested=len(engine.environments),
            environments_column=req.environments_column,
            synthetic=engine.synthetic,
        ),
        dag=dag_schema,
        baseline_accuracy=baseline_acc,
        created_at=datetime.utcnow(),
    )

    save_audit_result(db, audit_id, req.session_id, result.model_dump(mode="json"))
    return result


@router.get("/{audit_id}", response_model=AuditResult)
def get_audit(audit_id: str, db: Session = Depends(get_db)) -> AuditResult:
    payload = load_audit_result(db, audit_id)
    if not payload:
        raise HTTPException(status_code=404, detail=f"Unknown audit_id '{audit_id}'.")
    return AuditResult(**payload)


@router.get("/{audit_id}/export", response_class=PlainTextResponse)
def export_audit(audit_id: str, db: Session = Depends(get_db)) -> PlainTextResponse:
    payload = load_audit_result(db, audit_id)
    if not payload:
        raise HTTPException(status_code=404, detail=f"Unknown audit_id '{audit_id}'.")
    payload = {**payload, "exported_at": datetime.utcnow().isoformat()}
    text = json.dumps(payload, indent=2, default=str)
    return PlainTextResponse(
        content=text,
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=axiom_audit_{audit_id}.json"},
    )
