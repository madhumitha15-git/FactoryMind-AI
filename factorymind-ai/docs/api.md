# FactoryMind AI — REST & WebSocket API Reference

Base URL: `/api/v1`

## Authentication
- `POST /api/v1/auth/register` — Register user (`admin`, `maintenance_engineer`, `viewer`) and return JWT.
- `POST /api/v1/auth/login` — Authenticate email/password and return JWT.
- `GET /api/v1/auth/me` — Retrieve authenticated user profile.
- `PUT /api/v1/auth/me` — Update current user display name.

## Factories
- `POST /api/v1/factories` — Create factory (Engineer/Admin).
- `GET /api/v1/factories` — List accessible factories with computed machine & anomaly stats.
- `GET /api/v1/factories/{factory_id}` — Get factory details and statistics.
- `PUT /api/v1/factories/{factory_id}` — Update factory (Owner/Admin).
- `DELETE /api/v1/factories/{factory_id}` — Delete factory (Owner/Admin).

## Machines
- `POST /api/v1/machines` — Register machine in a factory.
- `GET /api/v1/machines` — Paginated machine list with optional `factory_id`, `status`, `risk_level` filters.
- `GET /api/v1/machines/{machine_id}` — Get machine metadata.
- `PUT /api/v1/machines/{machine_id}` — Update machine details or operational status.
- `GET /api/v1/machines/{machine_id}/health` — Deterministic health assessment + SHAP drivers.
- `GET /api/v1/machines/{machine_id}/history` — Telemetry readings, predictions, anomalies, maintenance, and investigations.

## Dataset Ingestion
- `POST /api/v1/ingestion/upload` — Multipart AI4I CSV upload with schema, type, missing-value, and duplicate validation.
- `POST /api/v1/ingestion/rest` — Modular REST sensor ingestion endpoint.
- `GET /api/v1/ingestion/jobs` — List import provenance jobs.
- `GET /api/v1/ingestion/jobs/{job_id}` — Get import job summary and sample row errors.

## Machine Learning & Dashboard
- `POST /api/v1/predictions/failure` — Run failure prediction + SHAP attribution and persist `PredictionResult`.
- `POST /api/v1/predictions/anomaly` — Run Isolation Forest anomaly detection and persist `AnomalyEvent`.
- `GET /api/v1/predictions` — Paginated prediction history.
- `GET /api/v1/predictions/anomalies` — Paginated anomaly events.
- `GET /api/v1/predictions/global-shap` — Global mean `|SHAP|` feature importance.
- `GET /api/v1/models` — List registered `MLModelVersions` and evaluation metrics.
- `GET /api/v1/dashboard/overview` — Real-time dashboard KPIs and chart series (Redis cached).

## LangGraph Investigations & HITL Approvals
- `POST /api/v1/investigations` — Trigger 10-node LangGraph workflow (pauses at `awaiting_approval`).
- `GET /api/v1/investigations` — List investigations with attached plans and approval records.
- `GET /api/v1/investigations/{investigation_id}` — Get full investigation report.
- `POST /api/v1/investigations/{investigation_id}/approve` — Approve or modify maintenance plan and resume finalization.
- `POST /api/v1/investigations/{investigation_id}/reject` — Reject maintenance plan with reviewer comments.

## Hybrid RAG Knowledge Base
- `POST /api/v1/knowledge/upload` — Upload PDF, DOCX, TXT, or Markdown manual and index in Qdrant + BM25.
- `GET /api/v1/knowledge/documents` — List indexed documents.
- `DELETE /api/v1/knowledge/documents/{document_id}` — Delete document from PostgreSQL, Qdrant, and BM25.
- `POST /api/v1/knowledge/search` — Hybrid retrieval (Qdrant + BM25 + RRF + Reranking) + cited answer.

## AI Maintenance Copilot & Maintenance Logs
- `POST /api/v1/copilot/chat` — Conversational AI Copilot with tool calling and PostgreSQL persistence.
- `GET /api/v1/copilot/conversations` — List user's conversations.
- `GET /api/v1/copilot/conversations/{conversation_id}` — Retrieve conversation message history.
- `POST /api/v1/maintenance/records` — Create maintenance execution record.
- `GET /api/v1/maintenance/records` — List maintenance records.
- `GET /api/v1/maintenance/plans` — List generated/approved maintenance plans.

## Real-Time Telemetry & WebSockets
- `POST /api/v1/telemetry/simulate` — Trigger explicitly labeled simulated telemetry (`is_simulated=True`) for live demo.
- `WS /ws` — WebSocket endpoint streaming `machine_status_updated`, `anomaly_detected`, `investigation_progress`, `approval_updated`, and `dashboard_refresh`.
