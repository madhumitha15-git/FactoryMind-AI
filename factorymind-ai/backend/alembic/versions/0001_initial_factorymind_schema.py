"""Initial FactoryMind AI 16-table PostgreSQL schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-18 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def _jsonb() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.CheckConstraint("role IN ('admin', 'maintenance_engineer', 'viewer')", name="ck_users_role"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    op.create_table(
        "factories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column("industry_type", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("is_shared", sa.Boolean(), nullable=False),
        sa.Column("metadata_json", _jsonb(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_factories_code", "factories", ["code"], unique=True)
    op.create_index("ix_factories_name", "factories", ["name"], unique=False)
    op.create_index("ix_factories_owner_id", "factories", ["owner_id"], unique=False)

    op.create_table(
        "machines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("machine_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("machine_type", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("installation_date", sa.Date(), nullable=True),
        sa.Column("health_score", sa.Float(), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("latest_failure_probability", sa.Float(), nullable=True),
        sa.Column("latest_anomaly_score", sa.Float(), nullable=True),
        sa.Column("metadata_json", _jsonb(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.CheckConstraint("status IN ('operational', 'warning', 'critical', 'under_maintenance', 'offline')", name="ck_machines_status"),
        sa.CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_machines_risk_level"),
        sa.CheckConstraint("health_score >= 0.0 AND health_score <= 100.0", name="ck_machines_health_score_range"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_machines_machine_code", "machines", ["machine_code"], unique=True)
    op.create_index("ix_machines_factory_id", "machines", ["factory_id"], unique=False)
    op.create_index("ix_machines_factory_status", "machines", ["factory_id", "status"], unique=False)

    op.create_table(
        "dataset_imports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="SET NULL"), nullable=True),
        sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_hash", sa.String(length=128), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("imported_rows", sa.Integer(), nullable=False),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False),
        sa.Column("invalid_rows", sa.Integer(), nullable=False),
        sa.Column("error_summary", _jsonb(), nullable=True),
        sa.Column("provenance_metadata", _jsonb(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("source_type IN ('csv', 'rest_api', 'simulated_iot', 'mqtt')", name="ck_dataset_imports_source_type"),
        sa.CheckConstraint("status IN ('pending', 'processing', 'completed', 'completed_with_errors', 'failed')", name="ck_dataset_imports_status"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "sensor_readings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dataset_import_id", sa.Integer(), sa.ForeignKey("dataset_imports.id", ondelete="SET NULL"), nullable=True),
        sa.Column("udi", sa.Integer(), nullable=True),
        sa.Column("product_id", sa.String(length=64), nullable=True),
        sa.Column("product_type", sa.String(length=16), nullable=True),
        sa.Column("air_temperature_k", sa.Float(), nullable=False),
        sa.Column("process_temperature_k", sa.Float(), nullable=False),
        sa.Column("rotational_speed_rpm", sa.Float(), nullable=False),
        sa.Column("torque_nm", sa.Float(), nullable=False),
        sa.Column("tool_wear_min", sa.Float(), nullable=False),
        sa.Column("machine_failure", sa.Boolean(), nullable=True),
        sa.Column("twf", sa.Boolean(), nullable=True),
        sa.Column("hdf", sa.Boolean(), nullable=True),
        sa.Column("pwf", sa.Boolean(), nullable=True),
        sa.Column("osf", sa.Boolean(), nullable=True),
        sa.Column("rnf", sa.Boolean(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("simulated_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("extra_metadata", _jsonb(), nullable=True),
        sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sensor_readings_machine_ingested", "sensor_readings", ["machine_id", "ingested_at"], unique=False)

    op.create_table(
        "ml_model_versions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("model_type", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("algorithm", sa.String(length=64), nullable=False),
        sa.Column("artifact_path", sa.String(length=500), nullable=False),
        sa.Column("feature_columns", _jsonb(), nullable=False),
        sa.Column("metrics", _jsonb(), nullable=False),
        sa.Column("training_dataset_info", _jsonb(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("trained_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("model_type IN ('failure_prediction', 'anomaly_detection')", name="ck_ml_model_versions_type"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "prediction_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sensor_reading_id", sa.Integer(), sa.ForeignKey("sensor_readings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("model_version_id", sa.Integer(), sa.ForeignKey("ml_model_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("failure_probability", sa.Float(), nullable=False),
        sa.Column("predicted_failure", sa.Boolean(), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("health_score", sa.Float(), nullable=False),
        sa.Column("shap_values", _jsonb(), nullable=True),
        sa.Column("top_features", _jsonb(), nullable=True),
        sa.Column("explanation_summary", sa.Text(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_prediction_results_risk_level"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_prediction_results_machine_created", "prediction_results", ["machine_id", "created_at"], unique=False)

    op.create_table(
        "anomaly_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sensor_reading_id", sa.Integer(), sa.ForeignKey("sensor_readings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("model_version_id", sa.Integer(), sa.ForeignKey("ml_model_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("anomaly_score", sa.Float(), nullable=False),
        sa.Column("is_anomaly", sa.Boolean(), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("unusual_sensors", _jsonb(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("acknowledged", sa.Boolean(), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("severity IN ('low', 'medium', 'high', 'critical')", name="ck_anomaly_events_severity"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_anomaly_events_machine_detected", "anomaly_events", ["machine_id", "detected_at"], unique=False)

    op.create_table(
        "investigation_reports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("initiated_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("trigger_reason", sa.String(length=255), nullable=False),
        sa.Column("user_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("observed_facts", _jsonb(), nullable=True),
        sa.Column("model_predictions", _jsonb(), nullable=True),
        sa.Column("possible_causes", _jsonb(), nullable=True),
        sa.Column("confirmed_causes", _jsonb(), nullable=True),
        sa.Column("supporting_evidence", _jsonb(), nullable=True),
        sa.Column("citations", _jsonb(), nullable=True),
        sa.Column("evidence_sufficient", sa.Boolean(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("graph_thread_id", sa.String(length=120), nullable=False),
        sa.Column("state_snapshot", _jsonb(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'running', 'awaiting_approval', 'approved', 'rejected', 'completed', 'failed')", name="ck_investigation_reports_status"),
        sa.CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_investigation_reports_risk_level"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_investigation_reports_graph_thread_id", "investigation_reports", ["graph_thread_id"], unique=True)

    op.create_table(
        "maintenance_plans",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("investigation_id", sa.Integer(), sa.ForeignKey("investigation_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("urgency", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("inspection_steps", _jsonb(), nullable=False),
        sa.Column("maintenance_actions", _jsonb(), nullable=False),
        sa.Column("required_tools_parts", _jsonb(), nullable=False),
        sa.Column("citations", _jsonb(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("technician_comments", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.CheckConstraint("status IN ('draft', 'pending_approval', 'approved', 'rejected', 'modified', 'completed')", name="ck_maintenance_plans_status"),
        sa.CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_maintenance_plans_risk_level"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "approval_requests",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("investigation_id", sa.Integer(), sa.ForeignKey("investigation_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("maintenance_plan_id", sa.Integer(), sa.ForeignKey("maintenance_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reviewer_comments", sa.Text(), nullable=True),
        sa.Column("modifications", _jsonb(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'modified')", name="ck_approval_requests_status"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "maintenance_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_id", sa.Integer(), sa.ForeignKey("maintenance_plans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("performed_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("maintenance_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("actions_taken", sa.Text(), nullable=True),
        sa.Column("parts_replaced", _jsonb(), nullable=True),
        sa.Column("outcome", sa.String(length=64), nullable=False),
        sa.Column("downtime_hours", sa.Float(), nullable=True),
        sa.Column("cost", sa.Float(), nullable=True),
        sa.Column("performed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("maintenance_type IN ('preventive', 'corrective', 'inspection', 'emergency')", name="ck_maintenance_records_type"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="CASCADE"), nullable=True),
        sa.Column("uploaded_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=32), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("machine_type", sa.String(length=64), nullable=True),
        sa.Column("document_version", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("indexing_status", sa.String(length=32), nullable=False),
        sa.Column("metadata_json", _jsonb(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.CheckConstraint("indexing_status IN ('pending', 'indexed', 'failed')", name="ck_knowledge_documents_status"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "conversations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("conversation_id", sa.Integer(), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tool_calls", _jsonb(), nullable=True),
        sa.Column("citations", _jsonb(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant', 'tool')", name="ck_conversation_messages_role"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("factory_id", sa.Integer(), sa.ForeignKey("factories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(length=120), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("details", _jsonb(), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    for table in (
        "audit_logs",
        "conversation_messages",
        "conversations",
        "knowledge_documents",
        "maintenance_records",
        "approval_requests",
        "maintenance_plans",
        "investigation_reports",
        "anomaly_events",
        "prediction_results",
        "ml_model_versions",
        "sensor_readings",
        "dataset_imports",
        "machines",
        "factories",
        "users",
    ):
        op.drop_table(table)
