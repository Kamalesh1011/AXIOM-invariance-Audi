# AXIOM — Causal Invariance Auditor

AXIOM audits whether a trained ML model's decisions are **causally grounded**
or **spuriously correlated**, and quantifies the real-world risk of that gap.

No LLMs are used anywhere — AXIOM is built entirely on causal ML, statistical
inference, and classical ML pipelines (Invariant Causal Prediction, the PC
algorithm, permutation importance, and counterfactual shift simulation).

> Target users: ML engineers, AI safety researchers, and regulatory compliance
> teams in healthcare and finance.

---

## 5-minute quickstart (local)

### 1. Backend
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m scripts.generate_demo      # build demo dataset + model
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
```
API docs at http://127.0.0.1:8000/docs

### 2. Frontend (new shell)
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

### 3. Run the demo
1. **Upload** — drop `demo/icu_model.pkl` then `demo/icu_mortality.csv`.
   Select `icu_mortality` as the target column and `hospital_id` as the
   environments column.
2. **DAG Editor** — click *Infer automatically* (PC algorithm) or draw the DAG
   manually, then *Use this DAG & Run Audit*.
3. **Audit Results** — review the overall causal-validity gauge and per-feature
   spurious-risk cards.
4. **Shift Simulator** — select the spurious features and *Run Simulation* to
   see the accuracy-degradation curve under distribution shift. Export the
   full report as JSON.

---

## 5-minute quickstart (Docker)

```powershell
docker-compose up --build
```
- Backend: http://localhost:8000
- Frontend: http://localhost:5173

Generate the demo artifacts inside the backend container if needed:
```powershell
docker-compose exec backend python -m scripts.generate_demo
```

---

## How it works

### The audit pipeline
1. **Load** the uploaded model (sklearn / XGBoost / PyTorch) and dataset.
2. **Environments** — use the supplied environment column (e.g. `hospital_id`)
   or auto-generate synthetic environments via k-means clustering.
3. **Invariant Causal Prediction** (`core/icp_engine.py`) — for each feature,
   test whether it predicts the target **within** environments (env-adjusted
   semi-partial R² / deviance pseudo-R²) **and** whether that effect is
   **stable** across environments (Cochran's Q on per-environment slopes).
   `validity = within_env_strength × slope_stability`.
4. **Model reliance** — permutation importance (normalized to sum to 1).
5. **Spurious risk** — `spurious_risk = model_reliance × (1 − causal_validity)`,
   labeled `LOW / MEDIUM / HIGH / CRITICAL`.
6. **Overall causal validity** — reliance-weighted average of per-feature
   validity.

### Distribution shift simulation (`core/shift_simulator.py`)
Corrupts the spurious features at increasing intensities (0–100%) and measures
accuracy/AUC degradation. `causalml`'s `XGBTRegressor` estimates the per-feature
CATE of each shift on the model's predicted probability, enriching the
degradation curve with a causal-effect contribution per feature.

### DAG inference (`core/dag_inference.py`)
pgmpy's PC algorithm with conditional-independence tests on binned data,
excluding the environment column, with a correlation-skeleton fallback.

---

## Demo dataset

`scripts/generate_demo.py` synthesizes `demo/icu_mortality.csv` (2400 rows, 5
hospitals) where:
- **Causal** drivers of `icu_mortality`: `patient_age`, `severity_score`,
  `num_prior_admissions`.
- **Spurious** proxies: `hospital_zip_code` (encodes hospital → hospital
  quality), `insurance_type` (hospital-varying socioeconomic proxy).
- **Environment**: `hospital_id` (5 hospitals).

The trained XGBoost model is deliberately allowed to rely on the spurious
proxies — exactly the failure mode AXIOM is built to surface.

**Expected audit outcome:**
| Feature | Model reliance | Causal validity | Spurious risk |
|---|---|---|---|
| `hospital_zip_code` | ~44% | low | **MEDIUM/HIGH** |
| `insurance_type` | ~27% | low (non-invariant) | LOW/MEDIUM |
| `severity_score` | ~13% | high (invariant) | **LOW** |
| `patient_age` | ~11% | high (invariant) | **LOW** |

---

## API summary

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/upload/model` | Upload `.pkl` / `.pt` model |
| POST | `/api/upload/dataset` | Upload `.csv` dataset |
| POST | `/api/dag/infer` | Infer causal DAG (PC algorithm) |
| POST | `/api/dag/save` | Save a (validated acyclic) DAG |
| GET  | `/api/dag/{session_id}` | Retrieve saved DAG |
| POST | `/api/audit/run` | Run the full audit pipeline |
| GET  | `/api/audit/{audit_id}` | Retrieve an audit result |
| GET  | `/api/audit/{audit_id}/export` | Download audit as JSON |
| POST | `/api/simulate/run` | Run distribution-shift simulation |
| GET  | `/api/health` | Health check |

---

## Testing
```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
.\.venv\Scripts\python.exe -m scripts.smoke_test   # end-to-end (needs running server)
```

---

## Tech stack
- **Backend**: FastAPI, SQLAlchemy + SQLite, pgmpy, DoWhy, scikit-learn,
  XGBoost, statsmodels, scipy, causalml.
- **Frontend**: React 18, Vite, TailwindCSS, D3.js, Recharts, axios.
- **Packaging**: Docker + docker-compose.

## License
MIT
