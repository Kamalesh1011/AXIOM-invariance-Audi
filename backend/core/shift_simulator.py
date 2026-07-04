"""Distribution shift simulator.

Corrupts the spurious features in the test set at increasing intensities and
measures how the model's accuracy/AUC degrades, producing a degradation curve.

causalml is used to estimate the Conditional Average Treatment Effect (CATE)
of each spurious feature's shift on the model's predicted probability. This
enriches each curve point with a per-feature contribution, quantifying *which*
spurious feature drives the accuracy drop at that intensity. If causalml is
not available, the simulator still works without the CATE enrichment.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, roc_auc_score

from backend.core.model_wrapper import ModelWrapper


class ShiftSimulator:
    def __init__(self, model: Any, df: pd.DataFrame, target_col: str, rng_seed: int = 42):
        self.wrapper = model if isinstance(model, ModelWrapper) else ModelWrapper(model, "unknown")
        self.df = df.copy()
        self.target_col = target_col
        self.rng = np.random.default_rng(rng_seed)
        self._baseline_acc: float | None = None

    # ---------- helpers ----------
    def _features_for_model(self) -> list[str]:
        return list(getattr(self.wrapper.model, "_axiom_features", None) or self.df.columns.drop(self.target_col))

    def _prepare(self, frame: pd.DataFrame) -> pd.DataFrame:
        feats = self._features_for_model()
        X = frame[feats].copy()
        for c in feats:
            if c in X.columns and not pd.api.types.is_numeric_dtype(X[c]):
                X[c] = X[c].astype("category").cat.codes
        return X[feats]

    def _metrics(self, X: pd.DataFrame, y: pd.Series) -> tuple[float, float | None]:
        preds = self.wrapper.predict(X)
        acc = float(accuracy_score(y, preds))
        auc = None
        try:
            proba = self.wrapper.predict_proba(X)
            if len(np.unique(y)) == 2:
                auc = float(roc_auc_score(y, proba))
        except Exception:
            auc = None
        return acc, auc

    def _corrupt(self, frame: pd.DataFrame, features: list[str], intensity: float) -> pd.DataFrame:
        out = frame.copy()
        for feat in features:
            if feat not in out.columns:
                continue
            s = out[feat]
            mask = self.rng.random(len(s)) < intensity
            if pd.api.types.is_numeric_dtype(s):
                std = float(s.std()) if s.std() > 0 else 1.0
                if mask.any():
                    out.loc[mask, feat] = s.loc[mask] + self.rng.normal(
                        0, intensity * std, size=int(mask.sum())
                    )
            else:
                # Categorical: reassign to a random existing value with prob=intensity.
                cats = s.dropna().unique()
                if len(cats) > 1:
                    new_vals = self.rng.choice(cats, size=int(mask.sum()))
                    out.loc[mask, feat] = new_vals
        return out

    # ---------- public API ----------
    def baseline_accuracy(self) -> float:
        if self._baseline_acc is None:
            X = self._prepare(self.df)
            y = self.df[self.target_col]
            self._baseline_acc, _ = self._metrics(X, y)
        return self._baseline_acc

    def simulate(
        self,
        spurious_features: list[str],
        intensities: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        intensities = intensities or [round(0.1 * i, 2) for i in range(1, 11)]
        baseline = self.baseline_accuracy()
        y = self.df[self.target_col]

        curve: list[dict[str, Any]] = []
        for intensity in intensities:
            corrupted = self._corrupt(self.df, spurious_features, intensity)
            X = self._prepare(corrupted)
            acc, auc = self._metrics(X, y)
            drop_pct = (baseline - acc) / baseline * 100.0 if baseline > 0 else 0.0
            cate = self._cate_contributions(corrupted, spurious_features, intensity)
            curve.append(
                {
                    "shift_intensity": float(intensity),
                    "accuracy": round(acc, 4),
                    "auc": round(auc, 4) if auc is not None else None,
                    "accuracy_drop_pct": round(drop_pct, 2),
                    "cate_contribution": cate,
                }
            )
        return curve

    def worst_case_scenario(self, results: list[dict[str, Any]], threshold_pct: float = 30.0) -> dict[str, Any]:
        """First intensity where accuracy drops below (100 - threshold_pct)% of baseline."""
        baseline = self.baseline_accuracy()
        floor = baseline * (1.0 - threshold_pct / 100.0)
        worst = None
        for r in results:
            if r["accuracy"] < floor:
                worst = r
                break
        if worst is None:
            # No point crossed the threshold; report the most degraded point.
            worst = max(results, key=lambda r: r["accuracy_drop_pct"])
        summary = (
            f"At {int(worst['shift_intensity'] * 100)}% distribution shift on spurious "
            f"features, model accuracy drops from {baseline*100:.0f}% to "
            f"{worst['accuracy']*100:.0f}%."
        )
        return {
            "shift_intensity": worst["shift_intensity"],
            "accuracy": worst["accuracy"],
            "baseline_accuracy": round(baseline, 4),
            "accuracy_drop_pct": worst["accuracy_drop_pct"],
            "summary_text": summary,
        }

    # ---------- causalml CATE enrichment ----------
    def _cate_contributions(
        self, corrupted: pd.DataFrame, features: list[str], intensity: float
    ) -> dict[str, float] | None:
        """Estimate per-feature CATE of the shift on the model's predicted prob.

        Uses causalml's XGBTRegressor (T-learner with XGBoost) when available.
        Treatment = whether the feature was actually corrupted for a row;
        Outcome = model's predicted probability. Returns mean CATE per feature.
        """
        if intensity <= 0 or not features:
            return None
        try:
            from causalml.inference.meta import XGBTRegressor  # type: ignore
        except Exception:
            return None

        feats = self._features_for_model()
        X_full = self._prepare(corrupted)
        try:
            proba = self.wrapper.predict_proba(X_full)
        except Exception:
            return None

        contributions: dict[str, float] = {}
        for feat in features:
            if feat not in corrupted.columns:
                continue
            # Treatment indicator: row was corrupted if its value differs from
            # the original within a tolerance (numeric) or exactly (categorical).
            orig = self.df[feat]
            new = corrupted[feat]
            if pd.api.types.is_numeric_dtype(orig):
                treated = (np.abs(new.to_numpy() - orig.to_numpy()) > 1e-6).astype(int)
            else:
                treated = (new.astype(str).to_numpy() != orig.astype(str).to_numpy()).astype(int)
            if treated.sum() < 5 or (1 - treated).sum() < 5:
                contributions[feat] = 0.0
                continue
            try:
                learner = XGBTRegressor(random_state=42)
                # Control features: everything except the treated feature.
                X_ctrl = self._prepare(corrupted.drop(columns=[feat, self.target_col], errors="ignore"))
                cate = learner.estimate_ate(X=X_ctrl, treatment=treated, y=proba)
                # estimate_ate returns (ate, lb, ub) tuple.
                ate = float(np.ravel(cate)[0])
                contributions[feat] = round(ate, 4)
            except Exception:
                contributions[feat] = 0.0
        return contributions or None
