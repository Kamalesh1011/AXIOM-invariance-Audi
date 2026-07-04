"""Distribution shift simulation endpoint."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.model_wrapper import ModelLoadError, ModelWrapper
from backend.core.shift_simulator import ShiftSimulator
from backend.db.session import AuditSessionRow, get_db, load_audit_result
from backend.models.schemas import (
    ShiftPoint,
    ShiftRunRequest,
    ShiftSimulationResult,
    WorstCase,
)

router = APIRouter()


@router.post("/run", response_model=ShiftSimulationResult)
def run_shift(req: ShiftRunRequest, db: Session = Depends(get_db)) -> ShiftSimulationResult:
    row = (
        db.query(AuditSessionRow)
        .filter(AuditSessionRow.session_id == req.session_id)
        .one_or_none()
    )
    if not row:
        raise HTTPException(status_code=404, detail=f"Unknown session_id '{req.session_id}'.")

    # If no spurious features supplied, derive HIGH/CRITICAL ones from the audit.
    spurious = list(req.spurious_features)
    if not spurious:
        audit = load_audit_result(db, req.audit_id)
        if audit:
            spurious = [
                fs["feature"]
                for fs in audit.get("feature_scores", [])
                if fs["risk_label"] in ("HIGH", "CRITICAL")
            ]
    if not spurious:
        raise HTTPException(
            status_code=400,
            detail="No spurious features supplied and none flagged HIGH/CRITICAL in the audit.",
        )

    # Load model + dataset.
    if not row.model_path or not Path(row.model_path).exists():
        raise HTTPException(status_code=404, detail="Model file missing for this session.")
    try:
        wrapper = ModelWrapper.load(row.model_path)
    except ModelLoadError as e:
        raise HTTPException(status_code=422, detail=f"Could not load model: {e}") from e
    if not row.dataset_path or not Path(row.dataset_path).exists():
        raise HTTPException(status_code=404, detail="Dataset file missing for this session.")
    df = pd.read_csv(row.dataset_path)

    if req.target_column not in df.columns:
        raise HTTPException(status_code=400, detail=f"Target column '{req.target_column}' not in dataset.")

    sim = ShiftSimulator(wrapper, df, target_col=req.target_column)
    curve = sim.simulate(spurious_features=spurious)
    worst = sim.worst_case_scenario(curve)

    return ShiftSimulationResult(
        degradation_curve=[ShiftPoint(**c) for c in curve],
        worst_case=WorstCase(**worst),
        baseline_accuracy=round(sim.baseline_accuracy(), 4),
        spurious_features=spurious,
    )
