"""Upload endpoints: model + dataset ingestion."""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.core.model_wrapper import ModelLoadError, ModelWrapper
from backend.db.session import UPLOADS_ROOT, get_db
from backend.db.session import AuditSessionRow
from backend.models.schemas import (
    ColumnInfo,
    DatasetUploadResponse,
    ModelUploadResponse,
)

router = APIRouter()

ALLOWED_MODEL_SUFFIXES = {".pkl", ".pickle", ".pt", ".pth"}
ALLOWED_DATASET_SUFFIXES = {".csv"}


def _new_session_id() -> str:
    return uuid.uuid4().hex[:12]


def _session_dir(session_id: str, kind: str) -> Path:
    d = UPLOADS_ROOT / kind / session_id
    d.mkdir(parents=True, exist_ok=True)
    return d


@router.post("/model", response_model=ModelUploadResponse)
async def upload_model(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_MODEL_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported model file type '{suffix}'. Allowed: {sorted(ALLOWED_MODEL_SUFFIXES)}",
        )

    session_id = _new_session_id()
    out_dir = _session_dir(session_id, "models")
    # Always persist under a stable name; keep original extension.
    dest = out_dir / f"model{suffix or '.pkl'}"
    content = await file.read()
    dest.write_bytes(content)

    try:
        wrapper = ModelWrapper.load(dest)
    except ModelLoadError as e:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=f"Could not load model: {e}") from e
    except Exception as e:  # noqa: BLE001
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=f"Could not load model: {e}") from e

    features = wrapper.feature_names or []

    # Persist session metadata.
    row = AuditSessionRow(
        session_id=session_id,
        model_path=str(dest),
        model_type=wrapper.model_type,
        features_json=json.dumps(features),
    )
    db.add(row)
    db.commit()

    return ModelUploadResponse(
        session_id=session_id,
        features=features,
        feature_count=wrapper.feature_count,
        model_type=wrapper.model_type,
    )


@router.post("/dataset", response_model=DatasetUploadResponse)
async def upload_dataset(
    session_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_DATASET_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported dataset type '{suffix}'. Allowed: {sorted(ALLOWED_DATASET_SUFFIXES)}",
        )

    row = db.query(AuditSessionRow).filter(AuditSessionRow.session_id == session_id).one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail=f"Unknown session_id '{session_id}'. Upload a model first.")

    out_dir = _session_dir(session_id, "datasets")
    dest = out_dir / "data.csv"
    content = await file.read()
    dest.write_bytes(content)

    try:
        df = pd.read_csv(dest)
    except Exception as e:  # noqa: BLE001
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=f"Could not read CSV: {e}") from e

    if df.empty:
        raise HTTPException(status_code=422, detail="CSV is empty.")

    columns: list[ColumnInfo] = []
    for col in df.columns:
        s = df[col]
        unique = int(s.nunique(dropna=True))
        mean = std = None
        if pd.api.types.is_numeric_dtype(s):
            mean = float(s.mean()) if not s.isna().all() else None
            std = float(s.std()) if not s.isna().all() else None
        sample = [None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in s.head(5).tolist()]
        columns.append(
            ColumnInfo(
                name=str(col),
                dtype=str(s.dtype),
                unique=unique,
                mean=mean,
                std=std,
                sample=sample,
            )
        )

    row.dataset_path = str(dest)
    db.commit()

    preview = df.head(5).to_dict(orient="records")
    # Make JSON-serializable (numpy types -> python).
    preview = [
        {k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in r.items()}
        for r in preview
    ]

    return DatasetUploadResponse(
        session_id=session_id,
        columns=columns,
        shape=[int(df.shape[0]), int(df.shape[1])],
        preview=preview,
    )
