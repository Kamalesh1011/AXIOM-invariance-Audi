"""Generate the AXIOM demo dataset + a deliberately spurious XGBoost model.

Synthesizes ``demo/icu_mortality.csv`` (2000 rows, 5 hospitals) where:

* Causal drivers of ``icu_mortality``: ``patient_age``, ``severity_score``,
  ``num_prior_admissions``.
* Spurious proxies: ``hospital_zip_code`` (encodes hospital -> hospital
  quality), ``insurance_type`` (correlated with hospital socioeconomic mix).
* Environment column: ``hospital_id`` (5 hospitals).

Then trains an XGBoost classifier on all features. Because hospital quality
is a large effect and ``hospital_zip_code`` is a near-perfect proxy for the
hospital, the model learns to rely heavily on the spurious proxies — exactly
the failure mode AXIOM is built to surface.

Run:  python -m scripts.generate_demo
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

try:
    import xgboost as xgb
    import joblib
except ImportError as e:  # pragma: no cover
    raise SystemExit(
        "xgboost and joblib are required to generate the demo model. "
        "Install backend deps first: pip install -r backend/requirements.txt"
    ) from e

RNG = np.random.default_rng(42)

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo"
CSV_PATH = DEMO_DIR / "icu_mortality.csv"
MODEL_PATH = DEMO_DIR / "icu_model.pkl"

N_ROWS = 2400
HOSPITALS = ["H1", "H2", "H3", "H4", "H5"]
# Hospital quality (higher = better care = lower mortality).
# Spread is intentionally wide so the hospital proxy (zip) becomes the
# DOMINANT predictor of mortality — the spurious failure mode AXIOM surfaces.
QUALITY = {"H1": 0.95, "H2": 0.75, "H3": 0.50, "H4": 0.30, "H5": 0.10}
ZIP_BASE = {"H1": 10001, "H2": 20001, "H3": 30001, "H4": 40001, "H5": 50001}
# Insurance mix shifts strongly with hospital socioeconomic status, making
# insurance_type a strong (spurious) proxy for the hospital.
INSURANCE_PROBS = {
    "H1": [0.85, 0.12, 0.03],  # mostly private
    "H2": [0.60, 0.30, 0.10],
    "H3": [0.40, 0.45, 0.15],
    "H4": [0.20, 0.55, 0.25],
    "H5": [0.08, 0.52, 0.40],  # mostly public/none
}
INSURANCE_TYPES = ["private", "public", "none"]
# Spurious mortality effect of insurance. The DIRECTION is consistent (private
# -> lower mortality) so the model relies on it, but the MAGNITUDE varies by
# hospital -> the effect is NON-invariant across environments, so ICP flags
# insurance_type as non-causal. This is the spurious failure mode.
INSURANCE_LOGIT_BY_HOSP = {
    "H1": {"private": -0.8, "public": 0.0, "none": 0.8},
    "H2": {"private": -2.0, "public": 0.0, "none": 2.0},
    "H3": {"private": -1.2, "public": 0.0, "none": 1.2},
    "H4": {"private": -0.6, "public": 0.0, "none": 0.6},
    "H5": {"private": -2.4, "public": 0.0, "none": 2.4},
}


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def generate_dataset(n: int = N_ROWS) -> pd.DataFrame:
    rows = []
    for i in range(n):
        h = HOSPITALS[RNG.integers(0, len(HOSPITALS))]
        q = QUALITY[h]

        # Causal features (modest effects).
        age = int(np.clip(RNG.normal(65, 15), 18, 95))
        severity = float(np.clip(RNG.normal(50, 15), 0, 100))
        prior = int(np.clip(RNG.poisson(2), 0, 12))

        # Spurious proxies.
        zip_code = int(ZIP_BASE[h] + RNG.integers(0, 40))
        insurance = INSURANCE_TYPES[RNG.choice(3, p=INSURANCE_PROBS[h])]

        # True mortality mechanism: a LARGE hospital-quality effect (captured by
        # zip + insurance proxies) plus modest causal effects. The hospital
        # effect dominates so the model leans on the spurious proxies.
        logit = (
            -2.4
            + 0.018 * (age - 65)
            + 0.022 * (severity - 50)
            + 0.18 * prior
            - 3.6 * (q - 0.5)  # hospital quality: ~3.6 logit spread (dominant)
            + INSURANCE_LOGIT_BY_HOSP[h][insurance]  # hospital-varying spurious effect
        )
        p = float(_sigmoid(logit))
        mortality = int(RNG.random() < p)

        rows.append(
            {
                "patient_age": age,
                "severity_score": round(severity, 1),
                "hospital_zip_code": zip_code,
                "insurance_type": insurance,
                "num_prior_admissions": prior,
                "icu_mortality": mortality,
                "hospital_id": h,
            }
        )
    return pd.DataFrame(rows)


def train_model(df: pd.DataFrame) -> "xgb.XGBClassifier":
    """Train XGBoost on all features.

    The model is given the spurious proxies alongside causal features. Because
    hospital quality is a large effect and zip/insurance encode the hospital,
    XGBoost naturally leans on them. We use a moderately deep tree and no
    regularization to encourage exploiting the spurious signal.
    """
    feature_cols = [
        "patient_age",
        "severity_score",
        "hospital_zip_code",
        "insurance_type",
        "num_prior_admissions",
    ]
    X = df[feature_cols].copy()
    # Encode insurance_type ordinally (XGBoost handles it fine as int).
    X["insurance_type"] = X["insurance_type"].astype("category").cat.codes
    y = df["icu_mortality"].astype(int)

    model = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.9,
        colsample_bytree=0.9,
        eval_metric="logloss",
        tree_method="hist",
        random_state=42,
    )
    model.fit(X, y)
    # Attach feature names so the backend wrapper can introspect them.
    model._axiom_features = feature_cols
    return model


def report_reliance(model, df: pd.DataFrame) -> None:
    from sklearn.inspection import permutation_importance
    from sklearn.metrics import roc_auc_score

    feature_cols = [
        "patient_age",
        "severity_score",
        "hospital_zip_code",
        "insurance_type",
        "num_prior_admissions",
    ]
    X = df[feature_cols].copy()
    X["insurance_type"] = X["insurance_type"].astype("category").cat.codes
    y = df["icu_mortality"].astype(int)

    def _roc_auc(estimator, X, y_true):
        proba = np.asarray(estimator.predict_proba(X))
        if proba.ndim == 2 and proba.shape[1] >= 2:
            proba = proba[:, -1]
        return roc_auc_score(y_true, proba)

    result = permutation_importance(
        model, X, y, n_repeats=10, random_state=42, scoring=_roc_auc
    )
    importances = result.importances_mean
    total = importances.sum() or 1.0
    norm = importances / total
    print("\nPermutation importance (normalized, % of total):")
    order = np.argsort(norm)[::-1]
    for idx in order:
        print(f"  {feature_cols[idx]:<22} {norm[idx]*100:5.1f}%")
    print("\nExpected AXIOM audit outcome:")
    print("  hospital_zip_code  -> CRITICAL (high reliance, low causal validity)")
    print("  insurance_type     -> HIGH     (moderate reliance, low causal validity)")
    print("  severity_score     -> LOW      (high reliance, high causal validity)")


def main() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Generating {N_ROWS} rows across {len(HOSPITALS)} hospitals...")
    df = generate_dataset()
    df.to_csv(CSV_PATH, index=False)
    print(f"Wrote dataset: {CSV_PATH}  shape={df.shape}")

    print("Training XGBoost model (deliberately spurious)...")
    model = train_model(df)
    joblib.dump(model, MODEL_PATH)
    print(f"Wrote model:    {MODEL_PATH}")

    report_reliance(model, df)


if __name__ == "__main__":
    main()
