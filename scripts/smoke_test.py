"""End-to-end smoke test against a running AXIOM backend.

Usage:
  1. Start the backend:  python -m uvicorn backend.main:app --port 8000
  2. Generate demo data: python -m scripts.generate_demo
  3. Run this:           python -m scripts.smoke_test
"""
from __future__ import annotations

import json
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "demo" / "icu_model.pkl"
CSV = ROOT / "demo" / "icu_mortality.csv"


def main() -> None:
    print("Health:", requests.get(f"{BASE}/api/health").json())

    print("\n1) Upload model...")
    with open(MODEL, "rb") as f:
        r = requests.post(f"{BASE}/api/upload/model", files={"file": (MODEL.name, f)})
    r.raise_for_status()
    model_resp = r.json()
    print(json.dumps(model_resp, indent=2))
    session_id = model_resp["session_id"]

    print("\n2) Upload dataset...")
    with open(CSV, "rb") as f:
        r = requests.post(
            f"{BASE}/api/upload/dataset",
            params={"session_id": session_id},
            files={"file": (CSV.name, f)},
        )
    r.raise_for_status()
    data_resp = r.json()
    print("columns:", [c["name"] for c in data_resp["columns"]], "shape:", data_resp["shape"])

    print("\n3) Infer DAG (with fallback)...")
    r = requests.post(
        f"{BASE}/api/dag/infer",
        json={"session_id": session_id, "target_column": "icu_mortality", "significance_level": 0.05},
        timeout=60,
    )
    r.raise_for_status()
    dag = r.json()
    print(f"nodes={len(dag['nodes'])} edges={len(dag['edges'])} method={dag['method']}")

    # Use a manually-specified causal DAG for the audit (the known structure)
    # so the audit is deterministic and does not depend on PC convergence.
    manual_edges = [
        {"source": "patient_age", "target": "icu_mortality"},
        {"source": "severity_score", "target": "icu_mortality"},
        {"source": "num_prior_admissions", "target": "icu_mortality"},
        {"source": "hospital_zip_code", "target": "icu_mortality"},
        {"source": "insurance_type", "target": "icu_mortality"},
    ]
    r = requests.post(
        f"{BASE}/api/dag/save",
        json={"session_id": session_id, "nodes": dag["nodes"], "edges": manual_edges},
    )
    r.raise_for_status()
    print("Saved manual DAG:", manual_edges)

    print("\n4) Run audit (environments=hospital_id)...")
    r = requests.post(
        f"{BASE}/api/audit/run",
        json={
            "session_id": session_id,
            "target_column": "icu_mortality",
            "environments_column": "hospital_id",
            "dag_edges": manual_edges,
        },
        timeout=120,
    )
    r.raise_for_status()
    audit = r.json()
    print(f"audit_id={audit['audit_id']}")
    print(f"overall_causal_validity_score={audit['overall_causal_validity_score']} label={audit['overall_risk_label']}")
    print(f"environments_used={audit['environments_used']} synthetic={audit['synthetic_environments']}")
    print(f"baseline_accuracy={audit['baseline_accuracy']}")
    print("feature scores:")
    for fs in audit["feature_scores"]:
        print(
            f"  {fs['feature']:<22} reliance={fs['model_reliance_pct']:5.1f}%  "
            f"validity={fs['causal_validity_score']:.3f}  risk={fs['spurious_risk_score']:.3f}  "
            f"{fs['risk_label']}"
        )
    print("icp_summary:", audit["icp_summary"])

    print("\n5) Run shift simulation on HIGH/CRITICAL features...")
    spurious = [fs["feature"] for fs in audit["feature_scores"] if fs["risk_label"] in ("HIGH", "CRITICAL")]
    if not spurious:
        spurious = [audit["feature_scores"][0]["feature"]]
    print("spurious features:", spurious)
    r = requests.post(
        f"{BASE}/api/simulate/run",
        json={
            "session_id": session_id,
            "audit_id": audit["audit_id"],
            "spurious_features": spurious,
            "target_column": "icu_mortality",
        },
    )
    r.raise_for_status()
    sim = r.json()
    print(f"baseline_accuracy={sim['baseline_accuracy']}")
    print("worst_case:", sim["worst_case"]["summary_text"])
    print("curve:")
    for p in sim["degradation_curve"]:
        print(f"  intensity={p['shift_intensity']:.1f}  acc={p['accuracy']:.3f}  drop={p['accuracy_drop_pct']:.1f}%")

    print("\n6) Export audit report...")
    r = requests.get(f"{BASE}/api/audit/{audit['audit_id']}/export")
    r.raise_for_status()
    out = ROOT / "demo" / "sample_audit_report.json"
    out.write_text(r.text, encoding="utf-8")
    print(f"saved {out}")

    print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
