"""Spurious dependence risk scorer.

Combines ICP invariance results, the model's permutation-importance reliance,
and the causal DAG into a per-feature risk score:

    spurious_risk_score = model_reliance * (1 - causal_validity_score)

where ``causal_validity_score`` is the ICP p-value (high p => invariant =>
causally valid). Features the model barely uses are low-risk regardless of
causal validity; features the model uses heavily but which fail invariance
are high-risk.
"""
from __future__ import annotations

from typing import Any

THRESHOLDS = {
    "CRITICAL": 0.7,
    "HIGH": 0.5,
    "MEDIUM": 0.3,
    "LOW": 0.0,
}


def _risk_label(score: float) -> str:
    if score > THRESHOLDS["CRITICAL"]:
        return "CRITICAL"
    if score > THRESHOLDS["HIGH"]:
        return "HIGH"
    if score > THRESHOLDS["MEDIUM"]:
        return "MEDIUM"
    return "LOW"


def _explain(
    feature: str,
    reliance_pct: float,
    validity: float,
    is_parent: bool,
    invariant: bool,
) -> str:
    if reliance_pct < 5:
        return (
            f"Model relies minimally on '{feature}' ({reliance_pct:.0f}% of total "
            f"importance); risk is low regardless of causal status."
        )
    if invariant and is_parent:
        return (
            f"'{feature}' is a direct causal parent and its effect is invariant "
            f"across environments (validity {validity*100:.0f}%). Model reliance "
            f"{reliance_pct:.0f}% is causally grounded."
        )
    if not invariant:
        return (
            f"Model relies {reliance_pct:.0f}% on '{feature}', but its effect is "
            f"NOT invariant across environments (validity {validity*100:.0f}%). "
            f"This is a spurious dependence likely to break under distribution shift."
        )
    return (
        f"Model relies {reliance_pct:.0f}% on '{feature}' (validity "
        f"{validity*100:.0f}%). Not flagged as a direct causal parent; treat as "
        f"moderate risk pending domain review."
    )


class SpuriousScorer:
    def compute(
        self,
        icp_results: dict[str, dict[str, Any]],
        model_reliance: dict[str, dict[str, float]],
        dag_edges: list[tuple[str, str]],
        target_col: str,
    ) -> list[dict[str, Any]]:
        parents = {src for (src, dst) in dag_edges if dst == target_col}
        scores: list[dict[str, Any]] = []

        for feature, info in model_reliance.items():
            reliance = float(info.get("model_reliance", 0.0))
            validity = float(info.get("causal_validity_score", 0.0))
            icp_p = float(info.get("icp_p_value", validity))
            invariant = bool(info.get("invariant", icp_p > 0.05))
            is_parent = feature in parents

            risk = reliance * (1.0 - validity)
            risk = float(max(0.0, min(1.0, risk)))
            reliance_pct = reliance * 100.0

            scores.append(
                {
                    "feature": feature,
                    "model_reliance_pct": round(reliance_pct, 2),
                    "causal_validity_score": round(validity, 4),
                    "spurious_risk_score": round(risk, 4),
                    "risk_label": _risk_label(risk),
                    "explanation": _explain(
                        feature, reliance_pct, validity, is_parent, invariant
                    ),
                    "is_causal_parent": is_parent,
                    "icp_p_value": round(icp_p, 4),
                }
            )

        # Sort by risk descending so the worst offenders appear first.
        scores.sort(key=lambda s: s["spurious_risk_score"], reverse=True)
        return scores

    @staticmethod
    def overall_score(feature_scores: list[dict[str, Any]]) -> tuple[float, str]:
        """Weighted average causal validity, weighted by model reliance.

        Returns (score 0-100, risk_label).
        """
        total_reliance = sum(s["model_reliance_pct"] for s in feature_scores)
        if total_reliance <= 0:
            return 100.0, "LOW"
        weighted = sum(
            s["causal_validity_score"] * s["model_reliance_pct"] for s in feature_scores
        )
        validity = weighted / total_reliance  # 0-1
        score = validity * 100.0
        # Overall risk is the complement, weighted by reliance concentration.
        overall_risk = sum(
            s["spurious_risk_score"] * s["model_reliance_pct"] for s in feature_scores
        ) / total_reliance
        return round(score, 2), _risk_label(overall_risk)
