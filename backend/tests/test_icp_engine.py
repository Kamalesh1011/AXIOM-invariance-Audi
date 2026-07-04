"""Unit tests for the ICP engine on synthetic data with known structure.

We build a dataset where:
  * ``causal`` drives ``y`` directly and stably across environments.
  * ``spurious`` correlates with ``y`` only through the environment (so its
    residual shifts across environments -> low ICP p-value).

The ICP engine should assign a high p-value (invariant) to ``causal`` and a
low p-value (non-invariant) to ``spurious``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from backend.core.icp_engine import ICPEngine


def _make_synthetic(n: int = 600, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    env = rng.choice(["A", "B", "C"], size=n)
    # ``causal`` is the TRUE parent of y with a stable mechanism across envs.
    # ``spurious`` is a proxy of ``causal`` whose strength differs per env, so
    # y | spurious shifts across environments (the ICP failure mode).
    strength = {"A": 1.0, "B": 0.5, "C": 0.0}
    causal = rng.normal(0, 1, size=n)
    a = np.array([strength[e] for e in env])
    spurious = a * causal + rng.normal(0, 0.5, size=n)
    y = 2.0 * causal + rng.normal(0, 0.3, size=n)
    return pd.DataFrame(
        {
            "causal": causal,
            "spurious": spurious,
            "y": y,
            "env": env,
        }
    )


def test_icp_flags_causal_as_invariant_and_spurious_as_non_invariant():
    df = _make_synthetic()
    engine = ICPEngine(df, target_col="y", environments_col="env")
    results = engine.run_icp()

    assert results["causal"]["p_value"] > 0.05, (
        f"causal feature should be invariant, got p={results['causal']['p_value']}"
    )
    assert results["causal"]["invariant"] is True

    assert results["spurious"]["p_value"] < 0.05, (
        f"spurious feature should be non-invariant, got p={results['spurious']['p_value']}"
    )
    assert results["spurious"]["invariant"] is False

    # Validity score = p-value (clipped 0-1): causal > spurious.
    assert results["causal"]["p_value"] > results["spurious"]["p_value"]


def test_synthetic_environments_fallback_runs():
    df = _make_synthetic().drop(columns=["env"])
    engine = ICPEngine(df, target_col="y", environments_col=None)
    assert engine.synthetic is True
    results = engine.run_icp()
    # Should still produce a result for every feature.
    assert set(results.keys()) == {"causal", "spurious"}
    assert all("p_value" in v for v in results.values())


def test_causal_parents_from_dag():
    df = _make_synthetic()
    engine = ICPEngine(
        df,
        target_col="y",
        environments_col="env",
        dag_edges=[("causal", "y"), ("spurious", "y")],
    )
    parents = engine.get_causal_parents("y", engine.dag_edges)
    assert set(parents) == {"causal", "spurious"}
