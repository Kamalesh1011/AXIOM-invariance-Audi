"""Pydantic schemas for all AXIOM API contracts."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# ---------- Upload ----------
class ModelUploadResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    session_id: str
    features: list[str]
    feature_count: int
    model_type: str


class ColumnInfo(BaseModel):
    name: str
    dtype: str
    unique: int
    mean: float | None = None
    std: float | None = None
    sample: list[Any] = []


class DatasetUploadResponse(BaseModel):
    session_id: str
    columns: list[ColumnInfo]
    shape: list[int]
    preview: list[dict]


# ---------- DAG ----------
class DAGNode(BaseModel):
    id: str
    label: str


class DAGEdge(BaseModel):
    source: str
    target: str


class DAGSchema(BaseModel):
    nodes: list[DAGNode]
    edges: list[DAGEdge]


class DAGInferRequest(BaseModel):
    session_id: str
    target_column: str
    significance_level: float = 0.05
    environments_column: str | None = None


class DAGSaveRequest(BaseModel):
    session_id: str
    nodes: list[DAGNode]
    edges: list[DAGEdge]


class DAGResponse(BaseModel):
    nodes: list[DAGNode]
    edges: list[DAGEdge]
    method: str = "manual"


# ---------- Audit ----------
class FeatureRiskScore(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    feature: str
    model_reliance_pct: float
    causal_validity_score: float
    spurious_risk_score: float
    risk_label: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    explanation: str
    is_causal_parent: bool = False
    icp_p_value: float | None = None


class ICPSummary(BaseModel):
    invariant_features: list[str]
    non_invariant_features: list[str]
    environments_tested: int
    environments_column: str | None = None
    synthetic: bool = False


class AuditRunRequest(BaseModel):
    session_id: str
    target_column: str
    environments_column: str | None = None
    dag_edges: list[DAGEdge] = []
    significance_level: float = 0.05


class AuditResult(BaseModel):
    audit_id: str
    session_id: str
    overall_causal_validity_score: float
    overall_risk_label: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    feature_scores: list[FeatureRiskScore]
    environments_used: int
    environments_column: str | None = None
    synthetic_environments: bool = False
    icp_summary: ICPSummary
    dag: DAGSchema | None = None
    baseline_accuracy: float | None = None
    created_at: datetime | None = None


# ---------- Simulation ----------
class ShiftRunRequest(BaseModel):
    session_id: str
    audit_id: str
    spurious_features: list[str]
    target_column: str


class ShiftPoint(BaseModel):
    shift_intensity: float
    accuracy: float
    auc: float | None = None
    accuracy_drop_pct: float
    cate_contribution: dict[str, float] | None = None


class WorstCase(BaseModel):
    shift_intensity: float
    accuracy: float
    baseline_accuracy: float
    accuracy_drop_pct: float
    summary_text: str


class ShiftSimulationResult(BaseModel):
    degradation_curve: list[ShiftPoint]
    worst_case: WorstCase
    baseline_accuracy: float
    spurious_features: list[str]
