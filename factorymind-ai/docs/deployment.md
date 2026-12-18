# FactoryMind AI — Deployment & Local Execution Guide

## 1. Prerequisites
- Docker Desktop (Docker + Docker Compose v2)
- Optional for local non-Docker dev: Python 3.11/3.12+, Node.js 20+, PostgreSQL 16, Redis 7, Qdrant v1.12+
- Free Groq API key from https://console.groq.com/keys (required only for Groq Llama natural-language synthesis; ML, Hybrid RAG retrieval, and workflow orchestration run locally without paid cloud services)

## 2. Quick Start with Docker Compose (Recommended)

```bash
# 1. Configure environment variables
cp .env.example .env
# Optionally set GROQ_API_KEY in .env

# 2. Download the AI4I 2020 dataset & train ML models (if not already present)
python scripts/download_dataset.py
python scripts/train_models.py

# 3. Start PostgreSQL, Redis, Qdrant, FastAPI Backend (with Alembic migrations), and React Frontend
docker compose up --build -d

# 4. Seed a demo factory, machines, AI4I sample telemetry, and industrial manuals
python scripts/seed_demo_data.py
```

### Service Endpoints
- **React Dashboard**: http://localhost:3000
- **FastAPI Swagger Docs**: http://localhost:8000/docs
- **Qdrant Dashboard**: http://localhost:6333/dashboard
- **PostgreSQL**: `localhost:5432` (`factorymind_db`)
- **Redis**: `localhost:6379`

## 3. Local Development Mode (Without Containerizing App Code)

Start only the backing services (PostgreSQL, Redis, Qdrant) or point `.env` to your local instances:

```bash
docker compose up -d postgres redis qdrant

# Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

## 4. Running Automated Tests & Linters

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
