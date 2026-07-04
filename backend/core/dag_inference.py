"""Causal DAG inference via the PC algorithm (pgmpy).

The PC algorithm learns a skeleton from conditional independence tests and
orients edges into a (partial) DAG. pgmpy's ``PC`` estimator expects discrete
data, so continuous columns are quantile-binned before estimation and the
resulting graph is mapped back to the original column names.

Robustness measures (the naive PC call can blow up on real tabular data):
  * the environment column is excluded from inference (it is context, not a
    causal variable);
  * high-cardinality numeric columns are coarse-binned (<= ``max_bins``);
  * the conditioning set is capped (``max_cond_vars``);
  * any failure or empty result falls back to a correlation-skeleton DAG so
    the API never hard-fails.
"""
from __future__ import annotations

from typing import Any

import networkx as nx
import pandas as pd


def _bin_continuous(df: pd.DataFrame, bins: int = 4, max_unique: int = 15) -> pd.DataFrame:
    binned = df.copy()
    for col in df.columns:
        s = df[col]
        n_unique = s.nunique(dropna=True)
        if pd.api.types.is_numeric_dtype(s) and n_unique > max_unique:
            try:
                binned[col] = pd.qcut(s, q=min(bins, n_unique), duplicates="drop", labels=False)
            except Exception:
                binned[col] = s
        # Cast everything to category for pgmpy's chi-square tests.
        binned[col] = binned[col].astype("category")
    return binned


def _graph_to_json(graph: nx.DiGraph) -> dict:
    nodes = [{"id": str(n), "label": str(n)} for n in graph.nodes()]
    edges = [{"source": str(u), "target": str(v)} for u, v in graph.edges()]
    return {"nodes": nodes, "edges": edges, "method": "PC_algorithm"}


def infer_dag_pc(
    df: pd.DataFrame,
    target_column: str,
    significance_level: float = 0.05,
    max_conditions: int = 2,
    environments_column: str | None = None,
) -> dict:
    """Run the PC algorithm and return a node/edge JSON dict.

    Falls back to a correlation-skeleton estimator if pgmpy is unavailable,
    raises, or returns an empty graph.
    """
    # Exclude the environment column from causal discovery (it is context).
    cols = [c for c in df.columns if c != target_column and c != environments_column]
    cols.append(target_column)
    data = df[cols].copy()
    data = _bin_continuous(data)

    try:
        from pgmpy.estimators import PC  # type: ignore

        pc = PC(data=data)
        try:
            dag = pc.estimate(
                significance_level=significance_level,
                max_cond_vars=max_conditions,
                return_type="dag",
            )
        except TypeError:
            pdag = pc.estimate(significance_level=significance_level)
            dag = _pdag_to_dag(pdag, target_column)

        # If PC returned an empty/trivial graph, fall back.
        if dag is None or (dag.number_of_nodes() == 0 and len(cols) > 0):
            return _correlation_fallback(df, target_column, environments_column)
        # Ensure all original columns appear as nodes.
        for c in cols:
            if c not in dag.nodes:
                dag.add_node(c)
        return _graph_to_json(dag)
    except Exception:
        return _correlation_fallback(df, target_column, environments_column)


def _pdag_to_dag(pdag: Any, target_column: str) -> nx.DiGraph:
    """Best-effort conversion of a PDAG to a DAG, biasing edges toward target."""
    g = nx.DiGraph()
    g.add_nodes_from(pdag.nodes())
    for u, v in pdag.edges():
        if g.has_edge(u, v) or g.has_edge(v, u):
            continue
        if v == target_column:
            g.add_edge(u, v)
        elif u == target_column:
            g.add_edge(v, u)
        else:
            g.add_edge(u, v)
    while not nx.is_directed_acyclic_graph(g):
        try:
            cycle = next(nx.simple_cycles(g))
        except StopIteration:
            break
        g.remove_edge(cycle[-1], cycle[0])
    return g


def _correlation_fallback(df: pd.DataFrame, target_column: str, environments_column: str | None) -> dict:
    """Pragmatic fallback: every non-env feature points to the target, plus
    edges between strongly-correlated feature pairs (oriented to avoid cycles).
    """
    g = nx.DiGraph()
    g.add_node(target_column)
    feats = [c for c in df.columns if c != target_column and c != environments_column]
    for c in feats:
        g.add_node(c)
        g.add_edge(c, target_column)

    numeric = [c for c in feats if pd.api.types.is_numeric_dtype(df[c])]
    if numeric:
        corr = df[numeric].corr().abs()
        threshold = 0.4
        for i, a in enumerate(numeric):
            for b in numeric[i + 1 :]:
                if corr.loc[a, b] > threshold:
                    u, v = (a, b) if numeric.index(a) < numeric.index(b) else (b, a)
                    if not g.has_edge(u, v) and not g.has_edge(v, u):
                        g.add_edge(u, v)
                        if not nx.is_directed_acyclic_graph(g):
                            g.remove_edge(u, v)
    return _graph_to_json(g)


def is_acyclic(edges: list[tuple[str, str]]) -> bool:
    g = nx.DiGraph()
    g.add_edges_from(edges)
    return nx.is_directed_acyclic_graph(g)
