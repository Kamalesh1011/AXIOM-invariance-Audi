"""Generate a comprehensive DOCX documentation for the AXIOM project.

Run:  python -m scripts.generate_docx
Output: AXIOM_Project_Documentation.docx
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "AXIOM_Project_Documentation.docx"

# Colors
AXIOM_BLUE = RGBColor(0x4F, 0x46, 0xE5)
AXIOM_DARK = RGBColor(0x1E, 0x29, 0x3B)
AXIOM_GREEN = RGBColor(0x10, 0xB9, 0x81)
AXIOM_RED = RGBColor(0xEF, 0x44, 0x44)
AXIOM_AMBER = RGBColor(0xF5, 0x9E, 0x0B)
GRAY = RGBColor(0x64, 0x74, 0x8B)


def add_code_block(doc: Document, code: str, language: str = "") -> None:
    """Add a monospace code block with light background."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.left_indent = Inches(0.3)
    for line in code.split("\n"):
        run = p.add_run(line + "\n")
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0xD1, 0xD5, 0xDB)
    # Shading
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), "1E293B")
    pPr.append(shd)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    # Header
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.bold = True
                run.font.size = Pt(10)
                run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), "4F46E5")
        cell._tc.get_or_add_tcPr().append(shd)
    # Rows
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = table.rows[r + 1].cells[c]
            cell.text = val
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9)
    if col_widths:
        for i, w in enumerate(col_widths):
            for row in table.rows:
                row.cells[i].width = Inches(w)
    doc.add_paragraph()


def heading(doc: Document, text: str, level: int = 1) -> None:
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = AXIOM_BLUE if level <= 2 else AXIOM_DARK


def read_file(rel_path: str) -> str:
    p = ROOT / rel_path
    if not p.exists():
        return f"[File not found: {rel_path}]"
    return p.read_text(encoding="utf-8")


def main() -> None:
    doc = Document()

    # ---- Page setup ----
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # ==================== COVER PAGE ====================
    for _ in range(6):
        doc.add_paragraph()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("AXIOM")
    run.font.size = Pt(48)
    run.font.bold = True
    run.font.color.rgb = AXIOM_BLUE

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Causal Invariance Auditor")
    run.font.size = Pt(20)
    run.font.color.rgb = AXIOM_DARK

    doc.add_paragraph()
    desc = doc.add_paragraph()
    desc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = desc.add_run(
        "A full-stack AI safety product that audits whether a trained ML model's\n"
        "decisions are causally grounded or spuriously correlated, and quantifies\n"
        "the real-world risk of that gap."
    )
    run.font.size = Pt(12)
    run.font.color.rgb = GRAY

    doc.add_paragraph()
    tag = doc.add_paragraph()
    tag.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = tag.add_run("No LLMs — Pure causal ML, statistical inference, and classical ML pipelines")
    run.font.size = Pt(10)
    run.font.italic = True
    run.font.color.rgb = AXIOM_GREEN

    doc.add_paragraph()
    doc.add_paragraph()
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = meta.add_run("Project Documentation\nVersion 1.0\nJuly 2026")
    run.font.size = Pt(11)
    run.font.color.rgb = GRAY

    doc.add_page_break()

    # ==================== TABLE OF CONTENTS ====================
    heading(doc, "Table of Contents", 1)
    toc = [
        ("1.  Project Overview", "3"),
        ("2.  Technology Stack", "4"),
        ("3.  System Architecture", "5"),
        ("4.  Project Structure", "6"),
        ("5.  Backend Implementation", "8"),
        ("    5.1  FastAPI Entrypoint (main.py)", "8"),
        ("    5.2  Pydantic Schemas", "9"),
        ("    5.3  Database Layer", "11"),
        ("    5.4  Upload Router", "12"),
        ("    5.5  DAG Inference Module", "13"),
        ("    5.6  ICP Engine (Core Algorithm)", "15"),
        ("    5.7  Spurious Scorer", "19"),
        ("    5.8  Shift Simulator", "20"),
        ("    5.9  Audit Router", "22"),
        ("    5.10  Simulate Router", "24"),
        ("6.  Frontend Implementation", "25"),
        ("    6.1  Application Structure (App.jsx)", "25"),
        ("    6.2  API Client", "26"),
        ("    6.3  Pages", "27"),
        ("    6.4  Components", "29"),
        ("7.  Demo Dataset & Model", "30"),
        ("8.  API Reference", "32"),
        ("9.  Testing & Verification", "34"),
        ("10.  Deployment (Docker)", "35"),
        ("11.  Algorithm Deep Dive", "36"),
        ("12.  Known Issues & Gotchas", "38"),
    ]
    for title_text, page in toc:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(title_text)
        run.font.size = Pt(11)
        tab = p.add_run("\t" + page)
        tab.font.size = Pt(11)
        tab.font.color.rgb = GRAY

    doc.add_page_break()

    # ==================== 1. PROJECT OVERVIEW ====================
    heading(doc, "1. Project Overview", 1)
    doc.add_paragraph(
        "AXIOM is a full-stack AI safety product designed to audit the causal "
        "grounding of machine learning models. It addresses a critical problem in "
        "ML safety: models often achieve high accuracy by exploiting spurious "
        "correlations—statistical patterns in the training data that do not reflect "
        "true causal relationships. These spurious dependencies break under "
        "distribution shift, leading to silent failures in production."
    )
    doc.add_paragraph(
        "AXIOM combines three pillars of causal ML to detect and quantify this risk:"
    )
    doc.add_paragraph("Invariant Causal Prediction (ICP) — tests whether a feature's predictive power is stable across environments.", style="List Bullet")
    doc.add_paragraph("Causal DAG Discovery — infers the causal structure via the PC algorithm.", style="List Bullet")
    doc.add_paragraph("Distribution Shift Simulation — measures accuracy degradation when spurious features are corrupted.", style="List Bullet")

    doc.add_paragraph(
        "The product is designed for ML engineers, AI safety researchers, and "
        "regulatory compliance teams in healthcare, finance, and other high-stakes "
        "domains. It provides a web-based wizard interface that guides users "
        "through a four-step audit: Upload → DAG Editor → Audit Results → Shift "
        "Simulator."
    )

    p = doc.add_paragraph()
    run = p.add_run("Key Design Principle: ")
    run.font.bold = True
    run.font.color.rgb = AXIOM_BLUE
    p.add_run(
        "No LLMs are used anywhere in the system. All analysis is performed by "
        "classical statistical methods, causal inference algorithms, and tree-based "
        "ML models. This ensures reproducibility, auditability, and no hallucination risk."
    )

    # ==================== 2. TECHNOLOGY STACK ====================
    heading(doc, "2. Technology Stack", 1)
    heading(doc, "Backend", 2)
    add_table(doc,
        ["Component", "Technology", "Version"],
        [
            ["Web Framework", "FastAPI", "0.115+"],
            ["Python", "CPython", "3.11"],
            ["ORM / DB", "SQLAlchemy + SQLite", "2.0+"],
            ["Causal Discovery", "pgmpy (PC algorithm)", "0.1.24+"],
            ["Causal Inference", "DoWhy", "0.8+"],
            ["CATE Estimation", "causalml (XGBTRegressor)", "0.15.5"],
            ["Classical ML", "scikit-learn", "1.9.x"],
            ["Gradient Boosting", "XGBoost", "2.x"],
            ["Statistical Modeling", "statsmodels", "0.14+"],
            ["Statistical Tests", "scipy", "1.13+"],
            ["Data Processing", "pandas, NumPy", "2.x / 1.26+"],
            ["Graph Operations", "NetworkX", "3.x"],
            ["Validation", "Pydantic", "2.x"],
        ],
        col_widths=[2.0, 2.5, 1.2],
    )

    heading(doc, "Frontend", 2)
    add_table(doc,
        ["Component", "Technology", "Version"],
        [
            ["UI Framework", "React", "18"],
            ["Build Tool", "Vite", "5.4"],
            ["CSS Framework", "TailwindCSS", "3.4"],
            ["DAG Visualization", "D3.js", "7"],
            ["Charts", "Recharts", "2.15"],
            ["HTTP Client", "axios", "1.7"],
        ],
        col_widths=[2.0, 2.5, 1.2],
    )

    heading(doc, "Packaging", 2)
    add_table(doc,
        ["Component", "Technology"],
        [
            ["Containerization", "Docker + docker-compose"],
            ["Backend Image", "python:3.11-slim"],
            ["Frontend Image", "node:20-alpine"],
        ],
        col_widths=[2.5, 3.0],
    )

    doc.add_page_break()

    # ==================== 3. SYSTEM ARCHITECTURE ====================
    heading(doc, "3. System Architecture", 1)
    doc.add_paragraph(
        "AXIOM follows a client-server architecture with a clear separation between "
        "the ML analysis backend and the visualization frontend."
    )

    add_code_block(doc, """┌─────────────────────────────────────────────────────────┐
│                    USER (Browser)                        │
│              http://localhost:5173                       │
└────────────────────────┬────────────────────────────────┘
                         │  HTTP (Vite proxy /api → :8000)
                         ▼
┌─────────────────────────────────────────────────────────┐
│              FRONTEND (React + Vite)                     │
│                                                         │
│  Upload → DAG Editor → Audit Results → Shift Simulator  │
│     │         │              │                │          │
│     ▼         ▼              ▼                ▼          │
│  File     D3.js         Recharts          Recharts       │
│  Upload   DAG Graph     Score Cards       Degradation    │
└────────────────────────┬────────────────────────────────┘
                         │  REST API (JSON)
                         ▼
┌─────────────────────────────────────────────────────────┐
│            BACKEND (FastAPI :8000)                       │
│                                                         │
│  ┌─────────┐ ┌──────┐ ┌───────┐ ┌─────────┐             │
│  │ Upload  │ │ DAG  │ │ Audit │ │Simulate │  (Routers)  │
│  │ Router  │ │Router│ │Router │ │ Router  │             │
│  └────┬────┘ └──┬───┘ └───┬───┘ └────┬────┘             │
│       │         │         │          │                   │
│       ▼         ▼         ▼          ▼                   │
│  ┌─────────────────────────────────────────┐            │
│  │              CORE ML PIPELINE            │            │
│  │                                         │            │
│  │  ModelWrapper → DAG Inference (pgmpy)   │            │
│  │       → ICP Engine (statsmodels)        │            │
│  │       → Spurious Scorer                 │            │
│  │       → Shift Simulator (causalml)      │            │
│  └─────────────────────────────────────────┘            │
│                         │                               │
│                         ▼                               │
│  ┌─────────────────────────────────────────┐            │
│  │  SQLite (SQLAlchemy) + uploads/         │            │
│  └─────────────────────────────────────────┘            │
└─────────────────────────────────────────────────────────┘""")

    doc.add_page_break()

    # ==================== 4. PROJECT STRUCTURE ====================
    heading(doc, "4. Project Structure", 1)
    add_code_block(doc, """AIXOM_AI_gr/
├── backend/
│   ├── main.py                    # FastAPI entrypoint
│   ├── requirements.txt           # Python dependencies
│   ├── Dockerfile                 # Backend container
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── model_wrapper.py       # Model loading (pkl/pt)
│   │   ├── dag_inference.py       # PC algorithm (pgmpy)
│   │   ├── icp_engine.py          # Invariant Causal Prediction
│   │   ├── spurious_scorer.py     # Risk scoring
│   │   └── shift_simulator.py     # Distribution shift + CATE
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── upload.py              # Model + dataset upload
│   │   ├── dag.py                 # DAG infer/save/get
│   │   ├── audit.py               # Audit run/get/export
│   │   └── simulate.py            # Shift simulation
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py             # Pydantic schemas
│   ├── db/
│   │   ├── __init__.py
│   │   └── session.py             # SQLAlchemy ORM + helpers
│   └── tests/
│       ├── __init__.py
│       └── test_icp_engine.py     # Unit tests
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   ├── Dockerfile
│   ├── index.html
│   ├── public/
│   │   └── favicon.svg
│   └── src/
│       ├── main.jsx
│       ├── App.jsx                # 4-step wizard
│       ├── index.css
│       ├── api/
│       │   └── client.js          # axios API client
│       ├── pages/
│       │   ├── Upload.jsx
│       │   ├── DAGEditor.jsx
│       │   ├── AuditResults.jsx
│       │   └── ShiftSimulator.jsx
│       └── components/
│           ├── DAGGraph.jsx       # D3 force-directed graph
│           ├── SpuriousScoreCard.jsx
│           ├── AuditSummary.jsx
│           └── ShiftChart.jsx     # Recharts degradation curve
├── scripts/
│   ├── generate_demo.py           # Demo data + model generation
│   ├── smoke_test.py              # E2E pipeline test
│   └── test_all_endpoints.py      # Comprehensive API tests
├── demo/
│   ├── icu_mortality.csv          # 2400 rows, 7 columns
│   └── icu_model.pkl              # XGBoost (intentionally biased)
├── docker-compose.yml
├── .gitignore
├── AGENTS.md
└── README.md""")

    doc.add_page_break()

    # ==================== 5. BACKEND IMPLEMENTATION ====================
    heading(doc, "5. Backend Implementation", 1)

    # 5.1 main.py
    heading(doc, "5.1 FastAPI Entrypoint (main.py)", 2)
    doc.add_paragraph(
        "The main entrypoint creates the FastAPI application, configures CORS for "
        "the frontend dev server, initializes the SQLite database and uploads "
        "directory on startup, and mounts four routers under the /api prefix."
    )
    add_code_block(doc, read_file("backend/main.py"))

    # 5.2 Schemas
    heading(doc, "5.2 Pydantic Schemas", 2)
    doc.add_paragraph(
        "All API contracts are defined as Pydantic v2 models. The schemas use "
        "ConfigDict(protected_namespaces=()) for models with fields starting with "
        "'model_' to avoid Pydantic's protected namespace warning."
    )
    add_code_block(doc, read_file("backend/models/schemas.py"))

    doc.add_page_break()

    # 5.3 Database
    heading(doc, "5.3 Database Layer", 2)
    doc.add_paragraph(
        "The database layer uses SQLAlchemy with SQLite for persistence. It stores "
        "session metadata (model path, dataset path, environments column), saved "
        "DAGs, and audit results. Helper functions handle CRUD operations."
    )
    add_code_block(doc, read_file("backend/db/session.py"))

    doc.add_page_break()

    # 5.4 Upload Router
    heading(doc, "5.4 Upload Router", 2)
    doc.add_paragraph(
        "The upload router handles two endpoints: model upload (.pkl/.pt) and "
        "dataset upload (.csv). Model upload creates a new session and inspects "
        "the model's feature names. Dataset upload validates the CSV and returns "
        "column metadata (dtype, unique values, statistics) and a preview."
    )
    add_code_block(doc, read_file("backend/routers/upload.py"))

    doc.add_page_break()

    # 5.5 DAG Inference
    heading(doc, "5.5 DAG Inference Module", 2)
    doc.add_paragraph(
        "Causal DAG inference via the PC algorithm (pgmpy). The PC algorithm learns "
        "a skeleton from conditional independence tests and orients edges into a "
        "(partial) DAG. Continuous columns are quantile-binned before estimation."
    )
    p = doc.add_paragraph()
    run = p.add_run("Robustness measures: ")
    run.font.bold = True
    p.add_run(
        "The environment column is excluded from inference (it is context, not a "
        "causal variable); high-cardinality numeric columns are coarse-binned; the "
        "conditioning set is capped at 2; any failure falls back to a "
        "correlation-skeleton DAG so the API never hard-fails."
    )
    add_code_block(doc, read_file("backend/core/dag_inference.py"))

    doc.add_page_break()

    # 5.6 ICP Engine
    heading(doc, "5.6 ICP Engine (Core Algorithm)", 2)
    doc.add_paragraph(
        "The ICP engine is the hardest and most important module. It implements a "
        "principled test for whether each feature is a causally valid parent of the "
        "target variable, based on the idea of Invariant Causal Prediction "
        "(Peters et al., 2016)."
    )

    heading(doc, "Algorithm", 3)
    doc.add_paragraph(
        "A feature is treated as a causally valid parent of Y when:"
    )
    doc.add_paragraph("it predicts Y within environments (env-adjusted semi-partial R² / deviance pseudo-R² is non-trivial), AND", style="List Number")
    doc.add_paragraph("that within-env effect is stable across environments (Cochran's Q homogeneity test on per-env slopes).", style="List Number")
    doc.add_paragraph("validity = within_env_strength × slope_stability (both in [0,1])")

    p = doc.add_paragraph()
    run = p.add_run("Spurious proxies (e.g. hospital ZIP code): ")
    run.font.bold = True
    run.font.color.rgb = AXIOM_RED
    p.add_run("fail test (1) — their predictive power comes only from between-environment variation.")

    p = doc.add_paragraph()
    run = p.add_run("Hospital-varying spurious effects (e.g. insurance type): ")
    run.font.bold = True
    run.font.color.rgb = AXIOM_AMBER
    p.add_run("fail test (2) — their within-env effect shifts across environments.")

    p = doc.add_paragraph()
    run = p.add_run("Binary targets: ")
    run.font.bold = True
    run.font.color.rgb = AXIOM_BLUE
    p.add_run(
        "use logistic regression (log-odds slopes) so a stable causal mechanism "
        "yields stable slopes. A linear-probability slope would spuriously vary "
        "with baseline prevalence."
    )

    add_code_block(doc, read_file("backend/core/icp_engine.py"))

    doc.add_page_break()

    # 5.7 Spurious Scorer
    heading(doc, "5.7 Spurious Scorer", 2)
    doc.add_paragraph(
        "Combines ICP invariance results, the model's permutation-importance "
        "reliance, and the causal DAG into a per-feature risk score:"
    )
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("spurious_risk = model_reliance × (1 − causal_validity)")
    run.font.bold = True
    run.font.size = Pt(13)
    run.font.color.rgb = AXIOM_BLUE

    doc.add_paragraph("Risk label thresholds:")
    add_table(doc,
        ["Label", "Threshold", "Meaning"],
        [
            ["CRITICAL", "> 0.7", "Severe spurious dependence — immediate action needed"],
            ["HIGH", "> 0.5", "Significant spurious risk — investigate before deployment"],
            ["MEDIUM", "> 0.3", "Moderate risk — monitor under distribution shift"],
            ["LOW", "≤ 0.3", "Low risk — causally grounded or minimal reliance"],
        ],
        col_widths=[1.2, 1.0, 3.5],
    )

    add_code_block(doc, read_file("backend/core/spurious_scorer.py"))

    doc.add_page_break()

    # 5.8 Shift Simulator
    heading(doc, "5.8 Shift Simulator", 2)
    doc.add_paragraph(
        "Corrupts the spurious features in the test set at increasing intensities "
        "(10% to 100%) and measures how the model's accuracy/AUC degrades, "
        "producing a degradation curve. causalml's XGBTRegressor estimates the "
        "Conditional Average Treatment Effect (CATE) of each spurious feature's "
        "shift on the model's predicted probability, enriching each curve point "
        "with a per-feature contribution."
    )
    add_code_block(doc, read_file("backend/core/shift_simulator.py"))

    doc.add_page_break()

    # 5.9 Audit Router
    heading(doc, "5.9 Audit Router", 2)
    doc.add_paragraph(
        "The audit router orchestrates the full pipeline: loads the model and "
        "dataset, initializes the ICP engine, computes model reliance via "
        "permutation importance, runs ICP, scores spurious risk, and persists the "
        "result. It also provides GET and export endpoints."
    )
    add_code_block(doc, read_file("backend/routers/audit.py"))

    doc.add_page_break()

    # 5.10 Simulate Router
    heading(doc, "5.10 Simulate Router", 2)
    doc.add_paragraph(
        "The simulate router loads the model and dataset, initializes the shift "
        "simulator with the spurious features (auto-derived from HIGH/CRITICAL "
        "audit results if not supplied), runs the simulation, and returns the "
        "degradation curve + worst-case scenario."
    )
    add_code_block(doc, read_file("backend/routers/simulate.py"))

    doc.add_page_break()

    # ==================== 6. FRONTEND IMPLEMENTATION ====================
    heading(doc, "6. Frontend Implementation", 1)

    heading(doc, "6.1 Application Structure (App.jsx)", 2)
    doc.add_paragraph(
        "The frontend is a single-page application built as a 4-step wizard: "
        "Upload → DAG Editor → Audit Results → Shift Simulator. State is managed "
        "with React hooks (useState, useCallback, useEffect). A stepper component "
        "at the top allows navigation between completed steps."
    )
    add_code_block(doc, read_file("frontend/src/App.jsx"))

    doc.add_page_break()

    heading(doc, "6.2 API Client", 2)
    doc.add_paragraph(
        "The API client uses axios with a base URL of /api (proxied to the backend "
        "by Vite during development). All endpoints are typed with JSDoc comments."
    )
    add_code_block(doc, read_file("frontend/src/api/client.js"))

    doc.add_page_break()

    heading(doc, "6.3 Pages", 2)
    doc.add_paragraph(
        "The four pages implement the wizard steps:"
    )
    add_table(doc,
        ["Page", "File", "Purpose"],
        [
            ["Upload", "Upload.jsx", "File upload (model + dataset), column selection, target/environments config"],
            ["DAG Editor", "DAGEditor.jsx", "D3 force-directed graph editor, PC inference, manual edge drawing, audit trigger"],
            ["Audit Results", "AuditResults.jsx", "Overall validity gauge, per-feature risk cards, ICP summary, DAG visualization"],
            ["Shift Simulator", "ShiftSimulator.jsx", "Feature selection, degradation curve (Recharts), worst-case summary, report export"],
        ],
        col_widths=[1.3, 1.5, 3.0],
    )

    heading(doc, "Upload.jsx", 3)
    add_code_block(doc, read_file("frontend/src/pages/Upload.jsx"))

    doc.add_page_break()
    heading(doc, "DAGEditor.jsx", 3)
    add_code_block(doc, read_file("frontend/src/pages/DAGEditor.jsx"))

    doc.add_page_break()
    heading(doc, "AuditResults.jsx", 3)
    add_code_block(doc, read_file("frontend/src/pages/AuditResults.jsx"))

    doc.add_page_break()
    heading(doc, "ShiftSimulator.jsx", 3)
    add_code_block(doc, read_file("frontend/src/pages/ShiftSimulator.jsx"))

    doc.add_page_break()

    heading(doc, "6.4 Components", 2)
    doc.add_paragraph(
        "Reusable visualization components:"
    )
    add_table(doc,
        ["Component", "File", "Technology", "Purpose"],
        [
            ["DAGGraph", "DAGGraph.jsx", "D3.js", "Interactive force-directed causal DAG with draggable nodes and directed edges"],
            ["SpuriousScoreCard", "SpuriousScoreCard.jsx", "CSS/Tailwind", "Per-feature risk card with color-coded label, reliance bar, validity gauge"],
            ["AuditSummary", "AuditSummary.jsx", "CSS/Tailwind", "Overall audit summary with validity score, risk label, environment info"],
            ["ShiftChart", "ShiftChart.jsx", "Recharts", "Line chart of accuracy/AUC vs shift intensity with worst-case annotation"],
        ],
        col_widths=[1.3, 1.5, 1.0, 2.5],
    )

    heading(doc, "DAGGraph.jsx (D3.js)", 3)
    add_code_block(doc, read_file("frontend/src/components/DAGGraph.jsx"))

    doc.add_page_break()
    heading(doc, "SpuriousScoreCard.jsx", 3)
    add_code_block(doc, read_file("frontend/src/components/SpuriousScoreCard.jsx"))

    doc.add_page_break()
    heading(doc, "AuditSummary.jsx", 3)
    add_code_block(doc, read_file("frontend/src/components/AuditSummary.jsx"))

    doc.add_page_break()
    heading(doc, "ShiftChart.jsx (Recharts)", 3)
    add_code_block(doc, read_file("frontend/src/components/ShiftChart.jsx"))

    doc.add_page_break()

    # ==================== 7. DEMO DATASET ====================
    heading(doc, "7. Demo Dataset & Model", 1)
    doc.add_paragraph(
        "The demo dataset simulates an ICU mortality prediction scenario with 2,400 "
        "patient records across 5 hospitals. It is designed to demonstrate AXIOM's "
        "ability to distinguish causally grounded features from spurious proxies."
    )

    heading(doc, "Dataset Schema", 2)
    add_table(doc,
        ["Column", "Type", "Role", "Description"],
        [
            ["patient_age", "numeric", "Causal", "Patient age in years — true driver of mortality"],
            ["severity_score", "numeric", "Causal", "Severity of illness (0-100) — true driver"],
            ["num_prior_admissions", "numeric", "Causal", "Number of prior ICU admissions — true driver"],
            ["hospital_zip_code", "numeric", "Spurious", "Encodes hospital → hospital quality (proxy)"],
            ["insurance_type", "categorical", "Spurious", "Socioeconomic proxy, varies by hospital"],
            ["icu_mortality", "binary", "Target", "0 = survived, 1 = died"],
            ["hospital_id", "categorical", "Environment", "5 hospitals (H1-H5) with different quality levels"],
        ],
        col_widths=[1.6, 1.0, 1.0, 2.5],
    )

    heading(doc, "Data Generation Logic", 2)
    doc.add_paragraph(
        "The generation script (scripts/generate_demo.py) creates a realistic "
        "scenario where:"
    )
    doc.add_paragraph("Hospital quality varies (H1=best → H5=worst), creating between-hospital mortality differences.", style="List Bullet")
    doc.add_paragraph("Causal features (age, severity, prior admissions) have stable within-hospital effects on mortality (logistic).", style="List Bullet")
    doc.add_paragraph("Spurious features (ZIP code, insurance) correlate with mortality only through hospital quality.", style="List Bullet")
    doc.add_paragraph("The XGBoost model is trained on all 5 features and deliberately learns to rely on the spurious proxies.", style="List Bullet")

    heading(doc, "Expected Audit Output", 2)
    add_table(doc,
        ["Feature", "Model Reliance", "Causal Validity", "Spurious Risk", "Label"],
        [
            ["hospital_zip_code", "43.9%", "2.5%", "42.8%", "MEDIUM"],
            ["insurance_type", "27.1%", "0.0%", "27.1%", "LOW"],
            ["severity_score", "13.4%", "52.9%", "6.3%", "LOW"],
            ["patient_age", "11.2%", "22.3%", "8.7%", "LOW"],
            ["num_prior_admissions", "4.5%", "2.0%", "4.4%", "LOW"],
        ],
        col_widths=[1.8, 1.2, 1.2, 1.2, 1.0],
    )
    doc.add_paragraph(
        "Invariant features (causal): [patient_age, severity_score]\n"
        "Baseline accuracy: 96.96% → Worst-case (100% shift): 86.79% (10.5% drop)"
    )

    doc.add_page_break()

    # ==================== 8. API REFERENCE ====================
    heading(doc, "8. API Reference", 1)
    doc.add_paragraph(
        "All endpoints are prefixed with /api. The OpenAPI spec is available at "
        "/openapi.json and interactive docs at /docs."
    )

    add_table(doc,
        ["Method", "Path", "Purpose"],
        [
            ["GET", "/api/health", "Health check → {\"status\": \"ok\"}"],
            ["POST", "/api/upload/model", "Upload .pkl/.pt model, returns session_id + features"],
            ["POST", "/api/upload/dataset", "Upload .csv dataset, returns columns + shape + preview"],
            ["POST", "/api/dag/infer", "Infer causal DAG via PC algorithm"],
            ["POST", "/api/dag/save", "Save a (validated acyclic) DAG"],
            ["GET", "/api/dag/{session_id}", "Retrieve saved DAG for a session"],
            ["POST", "/api/audit/run", "Run the full audit pipeline (ICP + reliance + scoring)"],
            ["GET", "/api/audit/{audit_id}", "Retrieve an audit result"],
            ["GET", "/api/audit/{audit_id}/export", "Download audit as JSON with exported_at timestamp"],
            ["POST", "/api/simulate/run", "Run distribution-shift simulation"],
        ],
        col_widths=[0.8, 2.5, 3.0],
    )

    heading(doc, "Example: Full Pipeline (curl)", 2)
    add_code_block(doc, """# 1. Upload model
curl -X POST http://localhost:8000/api/upload/model \\
  -F "file=@demo/icu_model.pkl"

# 2. Upload dataset (use session_id from step 1)
curl -X POST "http://localhost:8000/api/upload/dataset?session_id=SESSION_ID" \\
  -F "file=@demo/icu_mortality.csv"

# 3. Infer DAG
curl -X POST http://localhost:8000/api/dag/infer \\
  -H "Content-Type: application/json" \\
  -d '{"session_id":"SESSION_ID","target_column":"icu_mortality","environments_column":"hospital_id"}'

# 4. Run audit
curl -X POST http://localhost:8000/api/audit/run \\
  -H "Content-Type: application/json" \\
  -d '{"session_id":"SESSION_ID","target_column":"icu_mortality","environments_column":"hospital_id","dag_edges":[...]}'

# 5. Run shift simulation
curl -X POST http://localhost:8000/api/simulate/run \\
  -H "Content-Type: application/json" \\
  -d '{"session_id":"SESSION_ID","audit_id":"AUDIT_ID","spurious_features":["hospital_zip_code"],"target_column":"icu_mortality"}'

# 6. Export audit report
curl -O http://localhost:8000/api/audit/AUDIT_ID/export""")

    doc.add_page_break()

    # ==================== 9. TESTING ====================
    heading(doc, "9. Testing & Verification", 1)

    heading(doc, "Unit Tests", 2)
    doc.add_paragraph(
        "Located in backend/tests/test_icp_engine.py. Three tests verify the ICP "
        "engine's core logic:"
    )
    add_table(doc,
        ["Test", "Description", "Status"],
        [
            ["test_icp_flags_causal_as_invariant_and_spurious_as_non_invariant", "Verifies causal features get high validity, spurious get low", "PASS"],
            ["test_synthetic_environments_fallback_runs", "Verifies K-means synthetic environment generation works", "PASS"],
            ["test_causal_parents_from_dag", "Verifies DAG parent extraction", "PASS"],
        ],
        col_widths=[2.5, 3.0, 0.8],
    )

    heading(doc, "Comprehensive Endpoint Tests", 2)
    doc.add_paragraph(
        "scripts/test_all_endpoints.py runs 105 individual assertions covering every "
        "API endpoint, response structure, data types, value ranges, and the "
        "expected demo risk profile."
    )
    p = doc.add_paragraph()
    run = p.add_run("Result: 105/105 PASSED, 0 FAILED")
    run.font.bold = True
    run.font.color.rgb = AXIOM_GREEN

    heading(doc, "End-to-End Smoke Test", 2)
    doc.add_paragraph(
        "scripts/smoke_test.py exercises the full pipeline: upload model → upload "
        "dataset → infer DAG → save DAG → run audit → run shift simulation → export "
        "report. Verifies the complete flow works against a running server."
    )
    p = doc.add_paragraph()
    run = p.add_run("Result: SMOKE TEST PASSED")
    run.font.bold = True
    run.font.color.rgb = AXIOM_GREEN

    heading(doc, "Frontend Build Verification", 2)
    doc.add_paragraph("npm run build: 1244 modules transformed, built in 3.94s")
    doc.add_paragraph("Vite dev proxy: /api/* correctly forwards to backend :8000")
    doc.add_paragraph("All 5 SPA routes serve correctly (/, /upload, /dag, /audit, /simulate)")

    heading(doc, "Test Commands", 2)
    add_code_block(doc, """# Unit tests
.\\.venv\\Scripts\\python.exe -m pytest backend\\tests -v

# Comprehensive endpoint tests (requires running backend)
.\\.venv\\Scripts\\python.exe -m scripts.test_all_endpoints

# E2E smoke test (requires running backend)
.\\.venv\\Scripts\\python.exe -m scripts.smoke_test

# Frontend build
cd frontend && npm run build""")

    doc.add_page_break()

    # ==================== 10. DEPLOYMENT ====================
    heading(doc, "10. Deployment (Docker)", 1)
    doc.add_paragraph(
        "The project includes Docker files for both backend and frontend, plus a "
        "docker-compose.yml for orchestration."
    )

    heading(doc, "docker-compose.yml", 2)
    add_code_block(doc, read_file("docker-compose.yml"))

    heading(doc, "Backend Dockerfile", 2)
    add_code_block(doc, read_file("backend/Dockerfile"))

    heading(doc, "Frontend Dockerfile", 2)
    add_code_block(doc, read_file("frontend/Dockerfile"))

    heading(doc, "Deployment Commands", 2)
    add_code_block(doc, """# Build and start both services
docker-compose up --build

# Backend  -> http://localhost:8000
# Frontend -> http://localhost:5173

# Generate demo data inside the backend container
docker-compose exec backend python -m scripts.generate_demo""")

    doc.add_page_break()

    # ==================== 11. ALGORITHM DEEP DIVE ====================
    heading(doc, "11. Algorithm Deep Dive", 1)

    heading(doc, "Invariant Causal Prediction (ICP)", 2)
    doc.add_paragraph(
        "The core idea of ICP (Peters, Mooij, Janzing, Schölkopf & Bühlmann, 2016) "
        "is that a set S is a valid causal parent set of target Y if and only if "
        "the residual of Y given S is invariant across environments. AXIOM adapts "
        "this to test each feature individually as the candidate causal set."
    )

    heading(doc, "Within-Environment Predictive Power", 3)
    doc.add_paragraph(
        "For each feature f, we fit a model Y ~ f + C(environment) and measure the "
        "semi-partial R² of f beyond the environment:"
    )
    doc.add_paragraph("Continuous targets: OLS semi-partial R² = (SSR_base − SSR_full) / SSR_base")
    doc.add_paragraph("Binary targets: deviance pseudo-R² = (Dev_base − Dev_full) / Dev_base (logistic GLM)")
    doc.add_paragraph(
        "This measures how much the feature explains Y within environments, "
        "removing between-environment variation. A spurious proxy (e.g. hospital "
        "ZIP code) scores near zero because its predictive power comes entirely "
        "from between-hospital differences."
    )

    heading(doc, "Slope Stability (Cochran's Q)", 3)
    doc.add_paragraph(
        "For each feature, we fit per-environment regressions (logistic for binary "
        "targets, OLS for continuous) and extract the slope (coefficient) and its "
        "standard error for each environment. We then test homogeneity of slopes "
        "across environments using Cochran's Q:"
    )
    add_code_block(doc, """Q = Σ_i w_i (β_i − β_pooled)²

where:
  w_i = 1 / SE_i²          (inverse-variance weight)
  β_i = slope in environment i
  β_pooled = Σ(w_i · β_i) / Σ(w_i)  (fixed-effect pooled estimate)

Q ~ χ²(df = k − 1)  under H₀: all slopes equal

p_value = P(χ²_{k-1} > Q)

High p-value → slopes are homogeneous → effect is stable → causal
Low p-value  → slopes vary across envs → effect is unstable → spurious""")

    heading(doc, "Combined Validity Score", 3)
    doc.add_paragraph(
        "The within-environment predictive power is scaled via a logistic function "
        "with an adaptive k (half the median non-zero R²):"
    )
    add_code_block(doc, """within_strength = R² / (R² + k)

validity = within_strength × slope_stability_p_value

# Both components in [0, 1]
# validity ≈ 1 → causally valid (predicts within envs AND stable)
# validity ≈ 0 → spurious (proxy only OR unstable across envs)""")

    heading(doc, "Model Reliance (Permutation Importance)", 2)
    doc.add_paragraph(
        "Model reliance is computed via sklearn's permutation_importance with a "
        "custom ROC AUC scorer. The custom scorer handles XGBoost's 2-column "
        "predict_proba output and sklearn 1.9 compatibility. Importances are "
        "normalized to sum to 1 (reported as percentages)."
    )

    heading(doc, "Spurious Risk Score", 2)
    add_code_block(doc, """spurious_risk = model_reliance × (1 − causal_validity)

# A feature the model barely uses → low risk (regardless of validity)
# A feature the model uses heavily but fails ICP → high risk
# A feature the model uses heavily AND passes ICP → low risk (causally grounded)""")

    heading(doc, "Distribution Shift Simulation", 2)
    doc.add_paragraph(
        "The shift simulator corrupts spurious features at 10 intensity levels "
        "(10% to 100%) and measures accuracy/AUC degradation. For numeric features, "
        "corruption adds Gaussian noise proportional to the feature's std. For "
        "categorical features, values are randomly reassigned to existing categories. "
        "causalml's XGBTRegressor estimates per-feature CATE of the shift on the "
        "model's predicted probability, quantifying which spurious feature drives "
        "the accuracy drop at each intensity."
    )

    doc.add_page_break()

    # ==================== 12. GOTCHAS ====================
    heading(doc, "12. Known Issues & Gotchas", 1)

    add_table(doc,
        ["Issue", "Impact", "Mitigation"],
        [
            [
                "causalml requires scikit-learn >= 1.5",
                "Cannot pin sklearn to 1.4",
                "requirements.txt lets sklearn float (resolves to 1.9.x). Do NOT re-pin."
            ],
            [
                "sklearn 1.9 roc_auc scorer incompatible with XGBoost 2D predict_proba",
                "Built-in scorer fails on XGBoost models",
                "ICP engine uses a custom _make_scorer that slices 2D proba — keep it."
            ],
            [
                "pgmpy PC algorithm blows up on high-cardinality columns",
                "DAG inference crashes/hangs on real tabular data",
                "dag_inference excludes env column, coarse-bins numerics, caps max_cond_vars=2, falls back to correlation DAG."
            ],
            [
                "statsmodels families accessed via smf.families (wrong)",
                "Within-env R² returns 0 for all features",
                "Families live in statsmodels.api (sm.families), not smf.families."
            ],
            [
                "Linear probability slopes vary with baseline prevalence",
                "Causal features falsely flagged as unstable for binary targets",
                "Use logistic regression (log-odds slopes) for binary targets."
            ],
            [
                "Vite proxy 'localhost:8000' resolves to IPv6 on Windows",
                "Frontend proxy returns 404",
                "Use '127.0.0.1:8000' as the proxy target in vite.config.js."
            ],
            [
                "demo/*.pkl and demo/*.csv are gitignored",
                "Fresh clone has no demo data",
                "Run: python -m scripts.generate_demo"
            ],
            [
                "SQLite DB and uploads/ are gitignored runtime state",
                "Sessions don't persist across clones",
                "By design — runtime state is ephemeral."
            ],
        ],
        col_widths=[2.0, 1.8, 2.5],
    )

    # ---- Save ----
    doc.save(str(OUT))
    print(f"Generated: {OUT}")
    print(f"Size: {OUT.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
