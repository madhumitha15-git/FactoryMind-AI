# FactoryMind AI — System Architecture

## 1. Overview

**FactoryMind AI** is a production-oriented Agentic Industrial Intelligence & Predictive Maintenance Platform. It integrates relational telemetry storage (PostgreSQL), high-speed caching and coordination (Redis), machine learning failure prediction & anomaly detection (Scikit-learn, XGBoost, Isolation Forest, SHAP), hybrid retrieval-augmented generation (Qdrant + BM25 + Reciprocal Rank Fusion + cross-signal reranking), multi-step LangGraph agentic investigation workflows with Human-in-the-Loop (HITL) approval, an AI Maintenance Copilot with tool calling, and a real-time WebSocket-enabled React + TypeScript industrial dashboard.

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend Layer (React + TypeScript + Vite + Tailwind)"]
        UI[Enterprise Industrial Dashboard]
        Charts[Recharts Analytics & SHAP Viz]
        CopilotUI[AI Maintenance Copilot Chat]
        WSClient[WebSocket Real-Time Listener]
    end

    subgraph API["Backend Layer (FastAPI + Python 3.11+)"]
        REST["Versioned REST API (/api/v1)"]
        Auth["JWT Auth + RBAC + Factory Access"]
        RateLimit["Redis Rate Limiter"]
        WSServer["WebSocket Manager (/ws)"]
        Ingest["Modular Ingestion Engine (CSV / REST / Sim)"]
        Sim["Controlled Telemetry Simulator"]
    end

    subgraph Intelligence["AI & ML Layer"]
        ML["ML Engine (XGBoost / RF / LogReg + Isolation Forest + SHAP)"]
        RAG["Hybrid RAG (Qdrant Dense + BM25 Sparse + RRF + Reranker)"]
        LG["LangGraph Investigation Agent (10-Node HITL Workflow)"]
        CopilotAgent["Copilot Agent (Tool Calling + Groq Llama)"]
    end

    subgraph Data["Data & Infrastructure Layer"]
        PG[("PostgreSQL 16 (16 Relational Tables + JSONB)")]
        Redis[("Redis 7 (Cache, Rate Limit, Workflow State)")]
        Qdrant[("Qdrant (Vector Embeddings Store)")]
        Groq["Groq Cloud API (Llama Models)"]
    end

    UI --> REST
    CopilotUI --> REST
    WSClient <--> WSServer
    REST --> Auth --> RateLimit
    REST --> Ingest --> PG
    REST --> ML --> PG
    REST --> RAG --> Qdrant
    REST --> LG
    REST --> CopilotAgent
    LG --> ML
    LG --> RAG
    LG --> PG
    LG --> Redis
    LG --> Groq
    CopilotAgent --> RAG
    CopilotAgent --> ML
    CopilotAgent --> PG
    CopilotAgent --> Groq
    Sim --> ML
    Sim --> WSServer
    LG --> WSServer
    RateLimit --> Redis
```

## 3. Core Architectural Principles

1. **Strict Separation of Concerns**: Route handlers only validate requests, enforce auth/RBAC, and delegate to services/repositories. Business logic lives in `app/services/`, `app/ml/`, `app/rag/`, and `app/agents/`.
2. **Data Integrity & Provenance**:
   - Original AI4I 2020 dataset rows do **not** have synthetic timestamps invented; `event_timestamp` remains `NULL` with `is_simulated=False` and `ingested_at` tracking database persistence time.
   - Simulated telemetry rows are explicitly flagged with `is_simulated=True` and `source='simulator'`.
   - Predictions and anomalies are strictly distinguished from confirmed `machine_failure` events.
3. **Human-in-the-Loop Safety**: The LangGraph investigation workflow pauses (`awaiting_approval`) before finalizing any maintenance plan. Autonomous destructive actions are prohibited; engineers must explicitly approve, reject, or modify recommendations.
4. **Evidence-Grounded AI**: Hybrid RAG combines Qdrant dense vector search with BM25 lexical matching via Reciprocal Rank Fusion (RRF) and reranking, returning explicit document/page/chunk citations. Both the investigation agent and the AI Maintenance Copilot explicitly report insufficient evidence rather than fabricating readings or citations.
5. **Factory-Scoped Access Control**: Role-Based Access Control (`admin`, `maintenance_engineer`, `viewer`) combined with factory ownership/membership scoping protects all factory, machine, ingestion, knowledge, and investigation endpoints.

## 4. Module Breakdown

| Module | Path | Responsibility |
|---|---|---|
| Core & Security | `backend/app/core/` | Settings, JWT/bcrypt, RBAC, Redis client, rate limiting, logging, error handlers |
| Data Models & Migrations | `backend/app/models/`, `backend/alembic/` | 16 PostgreSQL SQLAlchemy 2.0 ORM models + Alembic schema migrations |
| API Layer | `backend/app/api/v1/` | Versioned `/api/v1/*` REST routes and dependency injection |
| Ingestion Engine | `backend/app/ingestion/` | CSV schema/type validation, duplicate/missing-value handling, batch DB ingestion |
| ML Pipeline | `backend/app/ml/` | Preprocessing, XGBoost/RF/LogReg failure prediction, Isolation Forest anomaly detection, health scoring, SHAP explainability |
| Hybrid RAG | `backend/app/rag/` | PDF/DOCX/TXT/MD parsing, recursive chunking, SentenceTransformer embeddings, Qdrant + BM25, RRF, reranking, grounded generation |
| Agentic AI | `backend/app/agents/` | 10-node LangGraph investigation workflow + checkpointing + HITL + Maintenance Copilot with tool calling |
| Real-Time & Workers | `backend/app/websocket/`, `backend/app/workers/` | WebSocket event broadcasting, Redis-backed job status, controlled telemetry simulator |
| Frontend | `frontend/src/` | React 18 + TypeScript + Vite + Tailwind CSS + Recharts enterprise dashboard |
