# AGENTS.md — project guide for AI agents working on AXIOM

## What this is
AXIOM is a full-stack **Causal Invariance Auditor**. It audits whether a trained
ML model's decisions are causally grounded or spuriously correlated, and
quantifies the real-world risk of that gap. **No LLMs are used anywhere** —
pure causal ML, statistical inference, and classical ML pipelines.

## Stack
- **Backend**: FastAPI (Python 3.11), SQLAlchemy + SQLite, pgmpy (PC algorithm),
  DoWhy, scikit-learn, XGBoost, statsmodels, scipy, causalml (CATE in shift sim).
- **Frontend**: React 18 + Vite + TailwindCSS + D3.js (DAG editor) + Recharts.
- **Packaging**: Docker + docker-compose.

## Layout
```
backend/
  main.py                 FastAPI entrypoint (CORS, router mounts, lifespan)
  routers/                upload, dag, audit, simulate
  core/                   icp_engine, dag_inference, spurious_scorer,
                          shift_simulator, model_wrapper
  models/schemas.py       Pydantic schemas
  db/session.py           SQLAlchemy ORM + helpers
  tests/test_icp_engine.py  unit tests for the ICP core
frontend/
  src/App.jsx             4-step wizard (Upload -> DAG -> Audit -> Shift)
  src/pages/              Upload, DAGEditor, AuditResults, ShiftSimulator
  src/components/         DAGGraph (D3), SpuriousScoreCard, AuditSummary, ShiftChart
  src/api/client.js       axios API client
scripts/
  generate_demo.py        synthesizes demo/icu_mortality.csv + demo/icu_model.pkl
  smoke_test.py           end-to-end pipeline test against a running backend
demo/                     generated dataset + model (gitignored artifacts)
```

## Build / run commands

### Backend (local, Windows)
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m scripts.generate_demo      # build demo data + model
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
```
Backend API docs: http://127.0.0.1:8000/docs

### Frontend (local)
```powershell
cd frontend
npm install
npm run dev      # http://localhost:5173 (proxies /api -> :8000)
npm run build    # production build
```

### Tests
```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### End-to-end smoke test
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000   # in one shell
.\.venv\Scripts\python.exe -m scripts.smoke_test                       # in another
```

### Docker
```powershell
docker-compose up --build
# backend  -> http://localhost:8000
# frontend -> http://localhost:5173
```

## Key algorithm notes (ICP engine)
`backend/core/icp_engine.py` is the hardest module. A feature is treated as a
causally valid parent of Y when:
1. it predicts Y **within** environments (env-adjusted semi-partial R² /
   deviance pseudo-R² is non-trivial), AND
2. that within-env effect is **stable** across environments (Cochran's Q
   homogeneity test on per-env slopes).

`validity = within_env_strength * slope_stability` (both in [0,1]).
- Spurious proxies (e.g. a hospital ZIP code) fail (1): their power comes only
  from between-env variation.
- Hospital-varying spurious effects (e.g. insurance) fail (2): their within-env
  effect shifts across envs.
- **Binary targets use logistic regression** (log-odds slopes) so a stable
  causal mechanism yields stable slopes; a linear-probability slope would
  spuriously vary with baseline prevalence.

`spurious_risk = model_reliance * (1 - validity)` where model_reliance is
normalized permutation importance (custom roc_auc scorer for sklearn 1.9 +
XGBoost compatibility). Risk labels: CRITICAL>0.7, HIGH>0.5, MEDIUM>0.3, LOW.

## Demo expected output
Running the audit on `demo/icu_mortality.csv` with `hospital_id` as the
environment column:
- `hospital_zip_code` -> MEDIUM/HIGH spurious risk (high reliance, low validity)
- `insurance_type`    -> LOW/MEDIUM spurious risk (non-invariant)
- `severity_score`    -> LOW risk (causal, invariant)
- `patient_age`       -> LOW risk (causal, invariant)
- invariant_features: `[patient_age, severity_score]`

## Gotchas
- `causalml` requires scikit-learn>=1.5; requirements.txt lets sklearn float
  for that reason (currently resolves to 1.9.x). Do NOT re-pin sklearn to 1.4.
- sklearn 1.9's built-in `roc_auc` scorer does not slice 2-column
  `predict_proba` for XGBoost; the ICP engine uses a custom scorer
  (`_make_scorer`) — keep it.
- pgmpy's PC algorithm can blow up on high-cardinality columns; `dag_inference`
  excludes the environment column, coarse-bins numerics, caps `max_cond_vars=2`,
  and falls back to a correlation-skeleton DAG on any failure.
- `demo/*.pkl` and `demo/*.csv` are gitignored generated artifacts — regenerate
  with `python -m scripts.generate_demo`.
- The SQLite DB (`backend/axiom.db`) and `uploads/` are gitignored runtime state.
