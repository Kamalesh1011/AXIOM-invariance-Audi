"""Model loader & introspection for sklearn / xgboost / PyTorch artifacts.

AXIOM never executes user models for real predictions in untrusted contexts,
but for the audit pipeline we need to load the model, read its feature
signature, and run predictions on the uploaded dataset. We support the three
most common serialization formats used by the target audience.
"""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


class ModelLoadError(ValueError):
    """Raised when a model artifact cannot be interpreted."""


class ModelWrapper:
    """Thin, uniform interface over heterogeneous model objects."""

    def __init__(self, model: Any, model_type: str, feature_names: list[str] | None = None):
        self.model = model
        self.model_type = model_type
        self.feature_names = feature_names or []

    # ---------- loading ----------
    @classmethod
    def load(cls, path: str | Path) -> "ModelWrapper":
        path = Path(path)
        if not path.exists():
            raise ModelLoadError(f"Model file not found: {path}")
        suffix = path.suffix.lower()

        if suffix in (".pkl", ".pickle"):
            with open(path, "rb") as f:
                obj = pickle.load(f)
            return cls._from_pickle(obj)
        if suffix in (".pt", ".pth"):
            return cls._from_torch(path)
        # Fall back to pickle for unknown extensions.
        with open(path, "rb") as f:
            obj = pickle.load(f)
        return cls._from_pickle(obj)

    @classmethod
    def _from_pickle(cls, obj: Any) -> "ModelWrapper":
        # sklearn / xgboost pipelines or estimators.
        feature_names = _extract_feature_names(obj)
        mtype = _detect_type(obj)
        return cls(obj, mtype, feature_names)

    @classmethod
    def _from_torch(cls, path: Path) -> "ModelWrapper":
        try:
            import torch  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise ModelLoadError("PyTorch is not installed; cannot load .pt model") from e
        obj = torch.load(path, map_location="cpu", weights_only=False)
        # Best-effort: torch models rarely carry feature names.
        feature_names = _extract_feature_names(obj)
        return cls(obj, "pytorch", feature_names)

    # ---------- inference ----------
    @property
    def feature_count(self) -> int:
        if self.feature_names:
            return len(self.feature_names)
        return _infer_feature_count(self.model)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Return predicted class labels (classification) or values (regression)."""
        X = _coerce_features(X, self.feature_names)
        if self.model_type == "pytorch":
            return self._predict_torch(X)
        if hasattr(self.model, "predict"):
            return np.asarray(self.model.predict(X))
        raise ModelLoadError("Model has no predict() method")

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        """Return probability of the positive class (shape [n]) when available."""
        X = _coerce_features(X, self.feature_names)
        if self.model_type == "pytorch":
            return self._predict_torch_proba(X)
        if hasattr(self.model, "predict_proba"):
            proba = np.asarray(self.model.predict_proba(X))
            if proba.ndim == 2 and proba.shape[1] == 2:
                return proba[:, 1]
            return proba[:, -1]
        # Regression or no proba: fall back to raw predictions.
        return np.asarray(self.model.predict(X), dtype=float)

    def _predict_torch(self, X: pd.DataFrame) -> np.ndarray:  # pragma: no cover
        import torch  # type: ignore

        arr = X.to_numpy(dtype=float)
        t = torch.as_tensor(arr, dtype=torch.float32)
        self.model.eval()
        with torch.no_grad():
            out = self.model(t)
        if out.ndim > 1 and out.shape[1] > 1:
            return out.argmax(dim=1).cpu().numpy()
        return out.cpu().numpy().ravel()

    def _predict_torch_proba(self, X: pd.DataFrame) -> np.ndarray:  # pragma: no cover
        import torch  # type: ignore

        arr = X.to_numpy(dtype=float)
        t = torch.as_tensor(arr, dtype=torch.float32)
        self.model.eval()
        with torch.no_grad():
            out = self.model(t)
        out = out.cpu().numpy()
        if out.ndim == 1 or out.shape[1] == 1:
            return out.ravel().astype(float)
        # softmax for multi-class, take positive class for binary
        e = np.exp(out - out.max(axis=1, keepdims=True))
        proba = e / e.sum(axis=1, keepdims=True)
        return proba[:, -1]


# ---------- helpers ----------
def _detect_type(obj: Any) -> str:
    cls = obj.__class__
    module = cls.__module__ or ""
    name = cls.__name__.lower()
    if "xgboost" in module or "xgb" in name:
        return "xgboost"
    if "lightgbm" in module:
        return "lightgbm"
    if "sklearn" in module or "pipeline" in name:
        return "sklearn"
    if hasattr(obj, "predict") and hasattr(obj, "fit"):
        return "sklearn"
    return "unknown"


def _extract_feature_names(obj: Any) -> list[str]:
    # sklearn pipelines expose feature_names_in_ on the final estimator.
    for attr in ("feature_names_in_", "feature_name_", "feature_names"):
        val = getattr(obj, attr, None)
        if val is not None:
            try:
                return [str(v) for v in val]
            except TypeError:
                continue
    # xgboost stores it on the booster.
    booster = getattr(obj, "get_booster", lambda: None)()
    if booster is not None:
        names = booster.feature_names
        if names:
            return list(names)
    # Some wrappers store columns on a private attr.
    cols = getattr(obj, "_axiom_features", None)
    if cols:
        return list(cols)
    return []


def _infer_feature_count(model: Any) -> int:
    for attr in ("n_features_in_", "n_features", "max_features"):
        val = getattr(model, attr, None)
        if isinstance(val, int):
            return val
    booster = getattr(model, "get_booster", lambda: None)()
    if booster is not None:
        try:
            return len(booster.feature_names) if booster.feature_names else booster.num_features()
        except Exception:
            pass
    return 0


def _coerce_features(X: pd.DataFrame, feature_names: list[str]) -> pd.DataFrame:
    """Reorder/select columns to match the model's expected feature signature."""
    if feature_names:
        missing = [c for c in feature_names if c not in X.columns]
        if missing:
            raise ModelLoadError(f"Dataset is missing model features: {missing}")
        return X[feature_names]
    return X
