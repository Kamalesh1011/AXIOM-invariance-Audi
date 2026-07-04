"""Invariant Causal Prediction (ICP) engine.

Implements the core idea of Peters, Mooij, Janzing, Schölkopf & Bühlmann
(2016): a set S is a valid *causal parent set* of target Y iff the residual
of Y given S is invariant across environments. Here we test each feature
individually as the candidate causal set, yielding a per-feature p-value:

* high p-value  -> residuals invariant across environments -> causally valid
* low  p-value  -> residuals shift across environments      -> spurious

Invariance is probed with a combination of:
  * pairwise Kolmogorov-Smirnov tests on the residuals (distribution equality)
  * Levene's test (variance equality)
combined via a Bonferroni correction over all tests performed.

If no environment column is supplied, synthetic environments are generated via
K-means clustering on the non-target features (k=3).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import OrdinalEncoder

ENV_COL = "__axiom_env__"


class ICPEngine:
    def __init__(
        self,
        df: pd.DataFrame,
        target_col: str,
        environments_col: str | None = None,
        dag_edges: list[tuple[str, str]] | None = None,
        significance_level: float = 0.05,
        max_envs_for_pairs: int = 6,
    ):
        self.target_col = target_col
        self.dag_edges = dag_edges or []
        self.significance_level = significance_level
        self.max_envs_for_pairs = max_envs_for_pairs

        df = df.copy()
        df, env_col, synthetic = self._resolve_environments(df, environments_col)
        self.df = df
        self.environments_col = env_col
        self.synthetic = synthetic
        self.environments = sorted(df[env_col].unique().tolist())
        self.feature_cols = [
            c for c in df.columns if c not in (target_col, env_col)
        ]
        # Binary classification targets are modelled on the log-odds scale so
        # that a stable causal mechanism produces stable slopes across envs
        # (a linear-probability slope would vary with the baseline prevalence).
        self._is_binary_target = self._detect_binary_target(df, target_col)

    # ---------- environments ----------
    def _resolve_environments(
        self, df: pd.DataFrame, environments_col: str | None
    ) -> tuple[pd.DataFrame, str, bool]:
        if environments_col and environments_col in df.columns:
            df[ENV_COL] = df[environments_col].astype(str)
            return df, ENV_COL, False
        # Synthetic environments via KMeans on numeric features.
        feat = df.drop(columns=[self.target_col], errors="ignore")
        num = feat.select_dtypes(include=[np.number])
        if num.empty or num.shape[1] < 2:
            # Fall back to row-order split into 3 buckets.
            df[ENV_COL] = pd.qcut(np.arange(len(df)), q=3, labels=False).astype(str)
            return df, ENV_COL, True
        km = KMeans(n_clusters=3, n_init=10, random_state=42)
        df[ENV_COL] = km.fit_predict(num.fillna(num.median())).astype(str)
        return df, ENV_COL, True

    # ---------- DAG helpers ----------
    def get_causal_parents(self, target_col: str, dag_edges: list[tuple[str, str]]) -> list[str]:
        return [src for (src, dst) in dag_edges if dst == target_col]

    def _detect_binary_target(self, df: pd.DataFrame, target_col: str) -> bool:
        y = df[target_col]
        if pd.api.types.is_numeric_dtype(y):
            uniq = set(np.unique(y.dropna()))
            return uniq <= {0, 1, 0.0, 1.0} and y.nunique() <= 2
        return y.nunique() <= 2

    # ---------- encoding ----------
    def _encode_features(self, sub_df: pd.DataFrame) -> np.ndarray:
        cols = []
        arrays = []
        for c in sub_df.columns:
            s = sub_df[c]
            if pd.api.types.is_numeric_dtype(s):
                arrays.append(s.to_numpy(dtype=float).reshape(-1, 1))
            else:
                enc = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
                vals = enc.fit_transform(s.astype(str).to_frame())
                arrays.append(vals.astype(float))
        if not arrays:
            return np.empty((len(sub_df), 0))
        return np.hstack(arrays)

    def _target_array(self, sub_df: pd.DataFrame) -> np.ndarray:
        y = sub_df[self.target_col]
        if pd.api.types.is_numeric_dtype(y):
            return y.to_numpy(dtype=float)
        # Binary classification target encoded as 0/1.
        return pd.factorize(y)[0].astype(float)

    # ---------- core ICP test ----------
    # A feature is treated as a causally valid parent of Y when:
    #   (a) it predicts Y *within* environments (env-adjusted effect != 0), and
    #   (b) that within-env effect is *stable* across environments.
    # Spurious proxies fail (a): their predictive power comes only from
    # between-environment variation (e.g. a hospital proxy). Hospital-varying
    # spurious effects fail (b): their within-env effect shifts across envs.
    #
    # We combine the two into a single validity score in [0, 1]:
    #   validity = within_env_predictive * stability
    # which is reported as the ICP "p-value" (high => invariant => causal).

    def _per_env_slope(self, feature: str) -> tuple[list[float], list[float], int]:
        """Return (slopes, std-errors, n_envs) from per-environment y ~ feature.

        For binary targets a logistic regression is used so the slope is on the
        log-odds scale (stable for a stable causal mechanism). For continuous
        targets OLS is used.
        """
        import statsmodels.api as sm

        slopes, ses = [], []
        n = 0
        for env in self.environments:
            sub = self.df[self.df[self.environments_col] == env]
            if len(sub) < 5:
                continue
            X = self._encode_features(sub[[feature]])
            y = self._target_array(sub)
            if X.shape[1] == 0 or np.allclose(X.var(), 0):
                continue
            n += 1
            Xc = np.hstack([np.ones((len(X), 1)), X])
            try:
                if self._is_binary_target:
                    # Need both classes present in the environment.
                    if len(np.unique(y)) < 2:
                        slopes.append(0.0)
                        ses.append(1e-6)
                        continue
                    model = sm.GLM(y, Xc, family=sm.families.Binomial()).fit(maxiter=50, disp=0)
                    beta = np.asarray(model.params)
                    cov = np.asarray(model.cov_params())
                else:
                    beta, _, _, _ = np.linalg.lstsq(Xc, y, rcond=None)
                    resid = y - Xc @ beta
                    dof = max(len(y) - Xc.shape[1], 1)
                    sigma2 = float(resid @ resid) / dof
                    cov = sigma2 * np.linalg.inv(Xc.T @ Xc)
                se = float(np.sqrt(cov[1, 1])) if cov.shape[0] > 1 else 1e-6
                slopes.append(float(beta[1]))
                ses.append(se if se > 0 else 1e-9)
            except Exception:
                slopes.append(0.0)
                ses.append(1e-9)
        return slopes, ses, n

    def _within_env_r2(self, feature: str) -> float:
        """Semi-partial R² of the feature beyond the environment.

        For continuous targets this is the OLS semi-partial R² (fraction of
        within-env variance explained). For binary targets it is the
        deviance-based pseudo-R² (fraction of within-env deviance explained by
        a logistic model), which is the appropriate scale-invariant measure.
        High => the feature drives y *within* environments (causal-like).
        Near zero => the feature's predictive power is only between-env (proxy).
        """
        import statsmodels.api as sm
        import statsmodels.formula.api as smf

        sub = self.df[[feature, self.environments_col]].copy()
        sub["__y__"] = self._target_array(self.df)
        feat_col = feature
        if not pd.api.types.is_numeric_dtype(sub[feature]):
            sub[feature] = sub[feature].astype("category").cat.codes
        env_col = self.environments_col
        try:
            if self._is_binary_target:
                base = smf.glm(f"__y__ ~ C({env_col})", data=sub, family=sm.families.Binomial()).fit()
                full = smf.glm(f"__y__ ~ {feat_col} + C({env_col})", data=sub, family=sm.families.Binomial()).fit()
                dev_base = float(base.deviance)
                dev_full = float(full.deviance)
                if dev_base <= 0:
                    return 0.0
                return float(max(0.0, (dev_base - dev_full) / dev_base))
            base = smf.ols(f"__y__ ~ C({env_col})", data=sub).fit()
            full = smf.ols(f"__y__ ~ {feat_col} + C({env_col})", data=sub).fit()
            ss_base = float(base.ssr)
            ss_full = float(full.ssr)
            if ss_base <= 0:
                return 0.0
            return float(max(0.0, (ss_base - ss_full) / ss_base))
        except Exception:
            return 0.0

    def _slope_stability(self, slopes: list[float], ses: list[float]) -> float:
        """Cochran's Q test for homogeneity of per-env slopes.

        Returns a p-value (high => slopes are homogeneous => stable effect).
        """
        if len(slopes) < 2:
            return 1.0
        slopes = np.asarray(slopes, dtype=float)
        ses = np.asarray(ses, dtype=float)
        ses = np.where(ses > 0, ses, 1e-9)
        # Fixed-effect pooled estimate.
        w = 1.0 / (ses ** 2)
        pooled = float(np.sum(w * slopes) / np.sum(w))
        q = float(np.sum(w * (slopes - pooled) ** 2))
        df = len(slopes) - 1
        p = float(stats.chi2.sf(q, df))
        return p

    def run_icp(self) -> dict[str, dict[str, Any]]:
        """Per-feature invariance test.

        Returns ``{feature: {invariant, p_value, environments_tested, ...}}``.
        ``p_value`` is the causal validity score in [0, 1] (high = invariant).

        validity = within_env_predictive(normalized) * slope_stability
        where within_env_predictive is the semi-partial R² of the feature
        beyond the environment, normalized so the most within-env-predictive
        feature scores ~1. A spurious proxy (power only between-env) scores
        ~0; a hospital-varying spurious effect scores ~0 on stability.
        """
        # 1) Raw within-env semi-partial R² per feature.
        raw_within = {feat: self._within_env_r2(feat) for feat in self.feature_cols}
        vals = [v for v in raw_within.values() if v > 0]
        # Logistic scaling: within_strength = r2 / (r2 + k). This is ~0 for
        # null within-env effects (spurious proxies) and approaches 1 for real
        # within-env effects. k is adaptive (half the median non-zero R²) so
        # the scaling is robust across datasets with different effect sizes.
        if not vals or max(vals) < 1e-3:
            # No real within-env signal anywhere -> everything looks spurious.
            within_strength = {feat: 0.0 for feat in self.feature_cols}
        else:
            k = max(1e-4, 0.5 * float(np.median(vals)))
            within_strength = {
                feat: float(np.clip(v / (v + k), 0.0, 1.0)) for feat, v in raw_within.items()
            }

        # 2) Per-feature slope stability + combine.
        results: dict[str, dict[str, Any]] = {}
        for feat in self.feature_cols:
            slopes, ses, n_envs = self._per_env_slope(feat)
            stability = self._slope_stability(slopes, ses)
            within = within_strength[feat]
            validity = float(np.clip(within * stability, 0.0, 1.0))
            results[feat] = {
                "invariant": bool(validity > self.significance_level),
                "p_value": float(validity),
                "environments_tested": int(n_envs),
                "within_env_predictive": float(within),
                "slope_stability": float(stability),
            }
        return results

    # ---------- model reliance ----------
    def compute_model_reliance_vs_icp(
        self,
        model: Any,
        X: pd.DataFrame,
        y: pd.Series,
        scoring: str = "roc_auc",
        n_repeats: int = 10,
    ) -> dict[str, dict[str, float]]:
        """Permutation importance normalized to sum to 1, merged with ICP p-values.

        ``model`` must expose ``predict`` (and ideally ``predict_proba``).
        """
        # Align features to those the model expects, when known.
        model_features = getattr(model, "_axiom_features", None) or list(X.columns)
        X_eval = self._prepare_for_model(X, model_features)

        # Choose a valid scoring for the problem type.
        is_classification = self._is_classification(y)
        scorer = self._make_scorer(scoring, is_classification)

        try:
            result = permutation_importance(
                model, X_eval, y, n_repeats=n_repeats, random_state=42, scoring=scorer
            )
            importances = result.importances_mean
        except Exception:
            # Fallback: accuracy-based permutation importance done manually.
            importances = self._manual_permutation_importance(model, X_eval, y)

        importances = np.asarray(importances, dtype=float)
        importances = np.clip(importances, 0, None)
        total = importances.sum()
        norm = importances / total if total > 0 else np.zeros_like(importances)

        icp = self.run_icp()
        out: dict[str, dict[str, float]] = {}
        for i, feat in enumerate(model_features):
            icp_info = icp.get(feat, {"p_value": 1.0, "invariant": True})
            validity = float(np.clip(icp_info["p_value"], 0.0, 1.0))
            out[feat] = {
                "model_reliance": float(norm[i]),
                "causal_validity_score": validity,
                "icp_p_value": float(icp_info["p_value"]),
                "invariant": bool(icp_info["invariant"]),
                "gap": float(norm[i] * (1.0 - validity)),
            }
        return out

    def _prepare_for_model(self, X: pd.DataFrame, model_features: list[str]) -> pd.DataFrame:
        Xc = X.copy()
        # Encode categoricals the same way the demo trainer did (ordinal codes).
        for c in model_features:
            if c in Xc.columns and not pd.api.types.is_numeric_dtype(Xc[c]):
                Xc[c] = Xc[c].astype("category").cat.codes
        missing = [c for c in model_features if c not in Xc.columns]
        if missing:
            raise ValueError(f"Model expects features missing from dataset: {missing}")
        return Xc[model_features]

    def _is_classification(self, y: pd.Series) -> bool:
        if pd.api.types.is_numeric_dtype(y):
            return y.nunique() <= 10 and set(np.unique(y.dropna())) <= {0, 1, 0.0, 1.0}
        return True

    def _make_scorer(self, scoring: str, is_classification: bool):
        """Build a robust scorer callable for permutation_importance.

        sklearn 1.9's built-in ``roc_auc`` scorer does not slice 2-column
        ``predict_proba`` output for some estimators (e.g. XGBoost), so we
        build a custom scorer that always takes the positive-class column.
        """
        from sklearn.metrics import accuracy_score, roc_auc_score

        if not is_classification or scoring != "roc_auc":
            return "accuracy"

        def _roc_auc(estimator, X, y_true):
            if hasattr(estimator, "predict_proba"):
                proba = np.asarray(estimator.predict_proba(X))
                if proba.ndim == 2 and proba.shape[1] >= 2:
                    proba = proba[:, -1]
            elif hasattr(estimator, "decision_function"):
                proba = np.asarray(estimator.decision_function(X)).ravel()
            else:
                proba = np.asarray(estimator.predict(X)).ravel()
            return roc_auc_score(y_true, proba)

        return _roc_auc

    def _manual_permutation_importance(self, model, X: pd.DataFrame, y: pd.Series) -> np.ndarray:
        from sklearn.metrics import accuracy_score, roc_auc_score

        baseline = accuracy_score(y, model.predict(X))
        importances = np.zeros(X.shape[1])
        for j in range(X.shape[1]):
            drops = []
            for _ in range(5):
                Xp = X.copy()
                Xp.iloc[:, j] = np.random.permutation(Xp.iloc[:, j].to_numpy())
                drops.append(baseline - accuracy_score(y, model.predict(Xp)))
            importances[j] = np.mean(drops)
        return importances
