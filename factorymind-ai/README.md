# FactoryMind AI

**Agentic Industrial Intelligence & Predictive Maintenance Platform**

FactoryMind AI is a full-stack industrial reliability platform combining **PostgreSQL telemetry persistence**, **Scikit-learn / XGBoost / Isolation Forest + SHAP machine learning**, **Hybrid RAG (Qdrant + BM25 + Reciprocal Rank Fusion + Reranking)**, a **10-node LangGraph Human-in-the-Loop investigation agent**, an **AI Maintenance Copilot with tool calling**, **WebSocket real-time updates**, and a **React + TypeScript + Tailwind CSS dashboard**.

---

## Problem Statement & Business Use Case
Unplanned industrial downtime costs manufacturing plants thousands of dollars per hour. Maintenance teams struggle to connect raw machine telemetry with historical equipment failures and scattered PDF/DOCX maintenance manuals. FactoryMind AI bridges this gap by predicting failure risk early, isolating anomalous sensor behavior, retrieving citation-backed SOP steps, and guiding engineers through a safe, human-approved root-cause investigation workflow.

---

## 1. System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript + Vite + Tailwind + Recharts)"]
        UI[Enterprise Dashboard]
        CopilotUI[AI Maintenance Copilot]
        WSClient[WebSocket Client]
    end

    subgraph API["Backend (FastAPI + Python 3.12)"]
        REST["REST API (/api/v1)"]
        Auth["JWT + RBAC + Factory Scoping"]
        WSServer["WebSocket Manager (/ws)"]
        Ingest["Modular Ingestion Engine"]
    end

    subgraph Intelligence["ML, Hybrid RAG & Agentic AI"]
        ML["XGBoost / RF / LogReg + Isolation Forest + SHAP"]
        RAG["Qdrant + BM25 + RRF + Reranker"]
        LG["LangGraph 10-Node HITL Investigation"]
        Copilot["Tool-Calling Copilot"]
    end

    subgraph Infra["Persistence & LLM"]
        PG[("PostgreSQL 16 (16 Tables + JSONB)")]
        Redis[("Redis 7 (Cache, Rate Limit, Jobs)")]
        Qdrant[("Qdrant Vector DB")]
        Groq["Groq API (Llama 3.3 70B)"]
    end

    UI & CopilotUI --> REST
    WSClient <--> WSServer
    REST --> Auth --> Ingest & ML & RAG & LG & Copilot
    LG --> ML & RAG & PG & Redis & Groq & WSServer
    Copilot --> RAG & ML & PG & Groq
    RAG --> Qdrant
```

---

## 2. Technology Stack
- **Backend**: Python 3.11/3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Redis 7, JWT (`PyJWT`) + `bcrypt`, RBAC (`admin`, `maintenance_engineer`, `viewer`)
- **Machine Learning**: Pandas, NumPy, Scikit-learn, XGBoost, imbalanced-learn (SMOTE on train split only), Isolation Forest, Joblib, SHAP
- **Agentic AI**: LangGraph (`StateGraph`, `MemorySaver` checkpointing, `RetryPolicy`, conditional edges, `interrupt_before` HITL), LangChain Core, Groq API (`llama-3.3-70b-versatile`)
- **Hybrid RAG**: Qdrant, Sentence Transformers (`all-MiniLM-L6-v2`), `rank-bm25` (`BM25Okapi`), Reciprocal Rank Fusion (RRF), multi-signal reranker, `pypdf`, `python-docx`
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Axios, React Router, WebSockets, Vitest
- **Infrastructure**: Docker, Docker Compose, Nginx, pytest, Ruff

---

## 3. Machine Learning Pipeline

```mermaid
flowchart LR
    Raw["AI4I 2020 CSV (10,000 rows)"] --> Norm["Leak-Free Feature Engineering"]
    Norm --> Split["Stratified 80/20 Split"]
    Split --> Models["LogReg / Random Forest / XGBoost / XGBoost+SMOTE"]
    Models --> Eval["Precision, Recall, F1, Macro F1, ROC-AUC, PR-AUC"]
    Eval --> Joblib["Joblib Artifact + MLModelVersions"]
    Norm --> IF["Isolation Forest Anomaly Detector"]
    Joblib --> SHAP["SHAP Global & Local Attribution"]
    Joblib & IF --> Health["Documented Health Score (0-100)"]
```

### Verified Evaluation Results (AI4I 2020 Test Set, n=2,000, positives=68)

| Model | Precision | Recall | F1-Score | Macro F1 | ROC-AUC | PR-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression (Balanced) | 0.1780 | 0.8824 | 0.2963 | 0.6085 | 0.9393 | 0.4336 |
| Random Forest (Balanced) | 0.9643 | 0.7941 | 0.8710 | 0.9334 | 0.9802 | 0.8770 |
| XGBoost (`scale_pos_weight`) | 0.8358 | 0.8235 | 0.8296 | 0.9118 | 0.9841 | 0.8848 |
| XGBoost + SMOTE (Train Only) | 0.6064 | 0.8382 | 0.7037 | 0.8456 | 0.9833 | 0.8649 |

---

## 4. Hybrid RAG Pipeline

```mermaid
flowchart TB
    Doc["PDF / DOCX / TXT / MD Upload"] --> Extract["Text & Page Extraction"]
    Extract --> Chunk["Recursive Chunking + Metadata"]
    Chunk --> DenseIndex["SentenceTransformer -> Qdrant"]
    Chunk --> SparseIndex["BM25Okapi Index"]
    Query["Technical Query"] --> Dense["Qdrant Vector Search"]
    Query --> Sparse["BM25 Keyword Search"]
    Dense & Sparse --> RRF["Reciprocal Rank Fusion"]
    RRF --> Rerank["Semantic + Lexical Reranking"]
    Rerank --> Answer["Grounded Response + Page Citations"]
```

---

## 5. LangGraph Investigation Workflow

```mermaid
stateDiagram-v2
    [*] --> investigation_intake
    investigation_intake --> machine_context_retrieval
    machine_context_retrieval --> ml_risk_analysis
    ml_risk_analysis --> anomaly_analysis
    anomaly_analysis --> knowledge_retrieval
    knowledge_retrieval --> root_cause_investigation
    root_cause_investigation --> evidence_validation
    evidence_validation --> knowledge_retrieval : Retry if No Docs
    evidence_validation --> maintenance_plan_generation
    maintenance_plan_generation --> human_approval : HITL Interrupt
    human_approval --> investigation_finalization : Approve / Reject / Modify
    investigation_finalization --> [*]
```

---

## 6. Database Schema (16 PostgreSQL Tables)

```mermaid
erDiagram
    USERS ||--o{ FACTORIES : owns
    FACTORIES ||--o{ MACHINES : contains
    MACHINES ||--o{ SENSOR_READINGS : records
    DATASET_IMPORTS ||--o{ SENSOR_READINGS : imports
    MACHINES ||--o{ PREDICTION_RESULTS : evaluated_by
    MACHINES ||--o{ ANOMALY_EVENTS : exhibits
    MACHINES ||--o{ INVESTIGATION_REPORTS : investigated_in
    INVESTIGATION_REPORTS ||--|| MAINTENANCE_PLANS : generates
    INVESTIGATION_REPORTS ||--|| APPROVAL_REQUESTS : requires
    MAINTENANCE_PLANS ||--o{ MAINTENANCE_RECORDS : executed_as
    CONVERSATIONS ||--o{ CONVERSATION_MESSAGES : contains
    USERS ||--o{ AUDIT_LOGS : creates
```

---

## 7. Quick Start (Docker Compose)

```bash
cp .env.example .env
# Optional: add GROQ_API_KEY in .env for Llama 3.3 70B natural-language synthesis

python scripts/download_dataset.py
python scripts/train_models.py

docker compose up --build -d
python scripts/seed_demo_data.py
```

Open **http://localhost:3000** (Dashboard) and **http://localhost:8000/docs** (OpenAPI).

---

## 8. Testing

```bash
# Backend + ML + RAG + LangGraph tests
cd backend
pytest tests -v
ruff check app tests

# Frontend TypeScript build + Vitest tests
cd frontend
npm run build
npm test
```

---

## 9. Dataset & Telemetry Provenance
- Uses the UCI **AI4I 2020 Predictive Maintenance Dataset** (`10,000` rows, `3.39%` failure rate).
- Original AI4I rows do not contain real event timestamps (`simulated_timestamp=NULL`, `is_simulated=False`).
- Live telemetry demonstrations use the controlled simulator (`POST /api/v1/telemetry/simulate`), explicitly labeled `is_simulated=True`.

## 10. Limitations & Future Enhancements
- LangGraph uses in-memory checkpointing (`MemorySaver`) paired with PostgreSQL report snapshots; migrating to `langgraph-checkpoint-postgres` enables cross-restart graph replay.
- Future ingestion connectors: MQTT broker consumer and OPC-UA industrial edge gateway.
- Automated RAGAS evaluation suite and Prometheus/Grafana observability exporters.

See detailed guides in [`docs/`](./docs/architecture.md):
- [`docs/architecture.md`](./docs/architecture.md)
- [`docs/api.md`](./docs/api.md)
- [`docs/database.md`](./docs/database.md)
- [`docs/ml_pipeline.md`](./docs/ml_pipeline.md)
- [`docs/rag_pipeline.md`](./docs/rag_pipeline.md)
- [`docs/agent_workflow.md`](./docs/agent_workflow.md)
- [`docs/deployment.md`](./docs/deployment.md)
