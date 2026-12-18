# FactoryMind AI — PostgreSQL Database Architecture (16 Entities)

PostgreSQL 16 is the primary relational source of truth, managed via SQLAlchemy 2.0 ORM and Alembic migrations (`backend/alembic/versions/0001_initial_factorymind_schema.py`). JSONB columns (`JSONBVariant`) store flexible metadata, SHAP feature attributions, tool calls, and citations.

## Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ FACTORIES : owns
    USERS ||--o{ CONVERSATIONS : starts
    USERS ||--o{ AUDIT_LOGS : triggers
    FACTORIES ||--o{ MACHINES : contains
    FACTORIES ||--o{ DATASET_IMPORTS : scopes
    FACTORIES ||--o{ KNOWLEDGE_DOCUMENTS : scopes
    MACHINES ||--o{ SENSOR_READINGS : records
    DATASET_IMPORTS ||--o{ SENSOR_READINGS : produces
    MACHINES ||--o{ PREDICTION_RESULTS : evaluated_by
    ML_MODEL_VERSIONS ||--o{ PREDICTION_RESULTS : generates
    MACHINES ||--o{ ANOMALY_EVENTS : exhibits
    ML_MODEL_VERSIONS ||--o{ ANOMALY_EVENTS : detects
    MACHINES ||--o{ INVESTIGATION_REPORTS : investigated_in
    INVESTIGATION_REPORTS ||--|| MAINTENANCE_PLANS : generates
    INVESTIGATION_REPORTS ||--|| APPROVAL_REQUESTS : requires
    MAINTENANCE_PLANS ||--|| APPROVAL_REQUESTS : reviewed_via
    MAINTENANCE_PLANS ||--o{ MAINTENANCE_RECORDS : executed_as
    MACHINES ||--o{ MAINTENANCE_RECORDS : serviced_by
    CONVERSATIONS ||--o{ CONVERSATION_MESSAGES : contains
```

## Timestamp & Provenance Rules
- `sensor_readings.simulated_timestamp` is strictly `NULL` for imported AI4I 2020 CSV records (`is_simulated=False`) so no synthetic event timestamps are fabricated.
- `sensor_readings.ingested_at` records the UTC persistence timestamp in PostgreSQL.
- Simulated telemetry sets `is_simulated=True`, `source='simulator'`, and `simulated_timestamp` explicitly.
