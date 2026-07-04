"""Comprehensive per-endpoint test for the AXIOM backend.

Tests each API endpoint individually with explicit pass/fail assertions.
Requires a running backend at http://127.0.0.1:8000 and demo artifacts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "demo" / "icu_model.pkl"
CSV = ROOT / "demo" / "icu_mortality.csv"

passed = 0
failed = 0
results: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        results.append(f"  PASS  {name}" + (f"  ({detail})" if detail else ""))
    else:
        failed += 1
        results.append(f"  FAIL  {name}" + (f"  ({detail})" if detail else ""))


def section(title: str) -> None:
    results.append(f"\n{'='*60}\n{title}\n{'='*60}")


def main() -> int:
    session_id = None
    audit_id = None

    # ---- 0. Health ----
    section("0. HEALTH CHECK")
    r = requests.get(f"{BASE}/api/health", timeout=10)
    check("GET /api/health returns 200", r.status_code == 200, f"status={r.status_code}")
    check("Health status is 'ok'", r.json().get("status") == "ok", str(r.json()))

    # ---- 1. Upload model ----
    section("1. UPLOAD MODEL")
    check("Demo model file exists", MODEL.exists(), str(MODEL))
    with open(MODEL, "rb") as f:
        r = requests.post(f"{BASE}/api/upload/model", files={"file": (MODEL.name, f)}, timeout=30)
    check("POST /api/upload/model returns 200", r.status_code == 200, f"status={r.status_code}")
    model_resp = r.json()
    check("Response has session_id", "session_id" in model_resp, str(model_resp.keys()))
    check("Response has features list", isinstance(model_resp.get("features"), list), str(model_resp.get("features")))
    check("Feature count is 5", model_resp.get("feature_count") == 5, str(model_resp.get("feature_count")))
    check("Model type is xgboost", model_resp.get("model_type") == "xgboost", str(model_resp.get("model_type")))
    expected_feats = {"patient_age", "severity_score", "hospital_zip_code", "insurance_type", "num_prior_admissions"}
    check("Features match expected set", set(model_resp.get("features", [])) == expected_feats, str(model_resp.get("features")))
    session_id = model_resp["session_id"]
    check("Session ID is 12-char hex", len(session_id) == 12 and all(c in "0123456789abcdef" for c in session_id), session_id)

    # ---- 2. Upload dataset ----
    section("2. UPLOAD DATASET")
    check("Demo CSV file exists", CSV.exists(), str(CSV))
    with open(CSV, "rb") as f:
        r = requests.post(
            f"{BASE}/api/upload/dataset",
            params={"session_id": session_id},
            files={"file": (CSV.name, f)},
            timeout=30,
        )
    check("POST /api/upload/dataset returns 200", r.status_code == 200, f"status={r.status_code}")
    data_resp = r.json()
    check("Response has columns", isinstance(data_resp.get("columns"), list), str(data_resp.keys()))
    check("Response has shape", isinstance(data_resp.get("shape"), list) and len(data_resp["shape"]) == 2, str(data_resp.get("shape")))
    check("Dataset has 2400 rows", data_resp["shape"][0] == 2400, str(data_resp["shape"]))
    check("Dataset has 7 columns", data_resp["shape"][1] == 7, str(data_resp["shape"]))
    col_names = [c["name"] for c in data_resp["columns"]]
    check("Columns include icu_mortality", "icu_mortality" in col_names, str(col_names))
    check("Columns include hospital_id", "hospital_id" in col_names, str(col_names))

    # ---- 3. DAG infer ----
    section("3. DAG INFERENCE")
    r = requests.post(
        f"{BASE}/api/dag/infer",
        json={"session_id": session_id, "target_column": "icu_mortality", "significance_level": 0.05, "environments_column": "hospital_id"},
        timeout=120,
    )
    check("POST /api/dag/infer returns 200", r.status_code == 200, f"status={r.status_code}")
    dag = r.json()
    check("DAG has nodes list", isinstance(dag.get("nodes"), list), str(dag.keys()))
    check("DAG has edges list", isinstance(dag.get("edges"), list), str(dag.keys()))
    check("DAG has method field", "method" in dag, str(dag.get("method")))
    check("DAG has >= 4 nodes", len(dag.get("nodes", [])) >= 4, f"nodes={len(dag.get('nodes', []))}")
    check("DAG has >= 1 edge", len(dag.get("edges", [])) >= 1, f"edges={len(dag.get('edges', []))}")
    check("Each node has id+label", all("id" in n and "label" in n for n in dag.get("nodes", [])), "node structure")
    check("Each edge has source+target", all("source" in e and "target" in e for e in dag.get("edges", [])), "edge structure")

    # ---- 4. DAG save (manual DAG) ----
    section("4. DAG SAVE")
    manual_edges = [
        {"source": "patient_age", "target": "icu_mortality"},
        {"source": "severity_score", "target": "icu_mortality"},
        {"source": "num_prior_admissions", "target": "icu_mortality"},
        {"source": "hospital_zip_code", "target": "icu_mortality"},
        {"source": "insurance_type", "target": "icu_mortality"},
    ]
    manual_nodes = [{"id": n, "label": n} for n in ["patient_age", "severity_score", "num_prior_admissions", "hospital_zip_code", "insurance_type", "icu_mortality"]]
    r = requests.post(
        f"{BASE}/api/dag/save",
        json={"session_id": session_id, "nodes": manual_nodes, "edges": manual_edges},
        timeout=10,
    )
    check("POST /api/dag/save returns 200", r.status_code == 200, f"status={r.status_code}")
    save_resp = r.json()
    check("Save response has nodes", isinstance(save_resp.get("nodes"), list), str(save_resp.keys()))
    check("Save response has edges", isinstance(save_resp.get("edges"), list), str(save_resp.keys()))
    check("Saved 5 edges", len(save_resp.get("edges", [])) == 5, str(len(save_resp.get("edges", []))))

    # ---- 4b. DAG get ----
    section("4b. DAG GET")
    r = requests.get(f"{BASE}/api/dag/{session_id}", timeout=10)
    check("GET /api/dag/{session_id} returns 200", r.status_code == 200, f"status={r.status_code}")
    dag_get = r.json()
    check("Retrieved DAG has edges", isinstance(dag_get.get("edges"), list) and len(dag_get["edges"]) == 5, str(dag_get.get("edges")))

    # ---- 5. Audit run ----
    section("5. AUDIT RUN")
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
    check("POST /api/audit/run returns 200", r.status_code == 200, f"status={r.status_code}")
    audit = r.json()
    check("Audit has audit_id", "audit_id" in audit, str(audit.keys()))
    audit_id = audit.get("audit_id")
    check("Audit has feature_scores list", isinstance(audit.get("feature_scores"), list), str(audit.keys()))
    check("Audit has 5 feature scores", len(audit.get("feature_scores", [])) == 5, str(len(audit.get("feature_scores", []))))
    check("Audit has overall_causal_validity_score", "overall_causal_validity_score" in audit, str(audit.get("overall_causal_validity_score")))
    check("Audit has overall_risk_label", "overall_risk_label" in audit, str(audit.get("overall_risk_label")))
    check("Audit has icp_summary", "icp_summary" in audit, str(audit.keys()))
    check("Audit has baseline_accuracy (not None)", audit.get("baseline_accuracy") is not None, str(audit.get("baseline_accuracy")))
    check("Audit has environments_used", "environments_used" in audit, str(audit.get("environments_used")))
    check("Environments used is 5", audit.get("environments_used") == 5, str(audit.get("environments_used")))
    check("Synthetic environments is False", audit.get("synthetic_environments") is False, str(audit.get("synthetic_environments")))

    # Check each feature score structure
    for fs in audit.get("feature_scores", []):
        fname = fs.get("feature", "?")
        check(f"  {fname}: has model_reliance_pct", "model_reliance_pct" in fs, str(fs.keys()))
        check(f"  {fname}: has causal_validity_score", "causal_validity_score" in fs, str(fs.keys()))
        check(f"  {fname}: has spurious_risk_score", "spurious_risk_score" in fs, str(fs.keys()))
        check(f"  {fname}: has risk_label", "risk_label" in fs, str(fs.get("risk_label")))
        check(f"  {fname}: risk_label is valid", fs.get("risk_label") in ("LOW", "MEDIUM", "HIGH", "CRITICAL"), str(fs.get("risk_label")))
        check(f"  {fname}: reliance in [0,100]", 0 <= fs.get("model_reliance_pct", -1) <= 100, str(fs.get("model_reliance_pct")))
        check(f"  {fname}: validity in [0,1]", 0 <= fs.get("causal_validity_score", -1) <= 1, str(fs.get("causal_validity_score")))

    # Check expected risk profile
    fs_by_name = {fs["feature"]: fs for fs in audit["feature_scores"]}
    check("hospital_zip_code is MEDIUM risk", fs_by_name.get("hospital_zip_code", {}).get("risk_label") == "MEDIUM", str(fs_by_name.get("hospital_zip_code", {}).get("risk_label")))
    check("hospital_zip_code has highest reliance", fs_by_name.get("hospital_zip_code", {}).get("model_reliance_pct", 0) > 0.4, str(fs_by_name.get("hospital_zip_code", {}).get("model_reliance_pct")))
    check("severity_score is LOW risk", fs_by_name.get("severity_score", {}).get("risk_label") == "LOW", str(fs_by_name.get("severity_score", {}).get("risk_label")))
    check("severity_score has high validity", fs_by_name.get("severity_score", {}).get("causal_validity_score", 0) > 0.3, str(fs_by_name.get("severity_score", {}).get("causal_validity_score")))
    check("patient_age is LOW risk", fs_by_name.get("patient_age", {}).get("risk_label") == "LOW", str(fs_by_name.get("patient_age", {}).get("risk_label")))
    check("patient_age + severity_score are invariant", set(audit["icp_summary"].get("invariant_features", [])) == {"patient_age", "severity_score"}, str(audit["icp_summary"].get("invariant_features")))

    # ---- 6. Audit get ----
    section("6. AUDIT GET")
    r = requests.get(f"{BASE}/api/audit/{audit_id}", timeout=10)
    check("GET /api/audit/{audit_id} returns 200", r.status_code == 200, f"status={r.status_code}")
    check("Retrieved audit matches audit_id", r.json().get("audit_id") == audit_id, str(r.json().get("audit_id")))

    # ---- 7. Audit export ----
    section("7. AUDIT EXPORT")
    r = requests.get(f"{BASE}/api/audit/{audit_id}/export", timeout=10)
    check("GET /api/audit/{audit_id}/export returns 200", r.status_code == 200, f"status={r.status_code}")
    export_data = r.json()
    check("Export has audit_id", export_data.get("audit_id") == audit_id, str(export_data.get("audit_id")))
    check("Export has feature_scores", isinstance(export_data.get("feature_scores"), list), str(export_data.keys()))
    check("Export has icp_summary", "icp_summary" in export_data, str(export_data.keys()))
    check("Export has exported_at timestamp", "exported_at" in export_data, str(export_data.get("exported_at")))

    # ---- 8. Simulate run ----
    section("8. SHIFT SIMULATION")
    spurious = [fs["feature"] for fs in audit["feature_scores"] if fs["risk_label"] in ("HIGH", "CRITICAL", "MEDIUM")]
    check("Found spurious features for simulation", len(spurious) > 0, str(spurious))
    r = requests.post(
        f"{BASE}/api/simulate/run",
        json={
            "session_id": session_id,
            "audit_id": audit_id,
            "spurious_features": spurious,
            "target_column": "icu_mortality",
        },
        timeout=120,
    )
    check("POST /api/simulate/run returns 200", r.status_code == 200, f"status={r.status_code}")
    sim = r.json()
    check("Sim has baseline_accuracy", "baseline_accuracy" in sim, str(sim.keys()))
    check("Sim baseline_accuracy > 0.9", sim.get("baseline_accuracy", 0) > 0.9, str(sim.get("baseline_accuracy")))
    check("Sim has degradation_curve", isinstance(sim.get("degradation_curve"), list), str(sim.keys()))
    check("Sim curve has 10 points", len(sim.get("degradation_curve", [])) == 10, str(len(sim.get("degradation_curve", []))))
    check("Sim has worst_case", "worst_case" in sim, str(sim.keys()))
    check("Sim worst_case has summary_text", "summary_text" in sim.get("worst_case", {}), str(sim.get("worst_case")))
    check("Sim worst_case has accuracy", "accuracy" in sim.get("worst_case", {}), str(sim.get("worst_case")))
    # Check curve is monotonically decreasing (accuracy drops as intensity increases)
    curve = sim.get("degradation_curve", [])
    check("Sim curve points have cate_contribution", all("cate_contribution" in p for p in curve), "cate_contribution field")
    accs = [p["accuracy"] for p in curve]
    check("Curve accuracy is monotonically non-increasing", all(accs[i] >= accs[i + 1] - 0.01 for i in range(len(accs) - 1)), str([round(a, 3) for a in accs]))
    check("Curve intensity ranges 0.1 to 1.0", curve[0]["shift_intensity"] == 0.1 and curve[-1]["shift_intensity"] == 1.0, f"{curve[0]['shift_intensity']}->{curve[-1]['shift_intensity']}")
    check("Worst-case accuracy < baseline", sim["worst_case"]["accuracy"] < sim["baseline_accuracy"], f"{sim['worst_case']['accuracy']} < {sim['baseline_accuracy']}")
    check("Worst-case has accuracy_drop_pct", "accuracy_drop_pct" in sim["worst_case"], str(sim["worst_case"].keys()))

    # ---- Summary ----
    section("SUMMARY")
    print("\n".join(results))
    print(f"\n{'='*60}")
    print(f"TOTAL: {passed} passed, {failed} failed")
    print(f"{'='*60}")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
