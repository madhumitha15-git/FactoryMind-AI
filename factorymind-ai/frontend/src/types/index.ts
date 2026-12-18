export type UserRole = "admin" | "maintenance_engineer" | "viewer";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface FactoryStats {
  total_machines: number;
  operational_machines: number;
  warning_machines: number;
  critical_machines: number;
  under_maintenance_machines: number;
  offline_machines: number;
  avg_health_score: number;
  active_anomalies: number;
  pending_approvals: number;
}

export interface Factory {
  id: number;
  name: string;
  code: string;
  location?: string | null;
  industry_type: string;
  description?: string | null;
  owner_id: number;
  is_shared: boolean;
  created_at: string;
  stats?: FactoryStats | null;
}

export interface Machine {
  id: number;
  machine_code: string;
  name: string;
  factory_id: number;
  machine_type: string;
  description?: string | null;
  installation_date?: string | null;
  status: "operational" | "warning" | "critical" | "under_maintenance" | "offline";
  health_score: number;
  risk_level: "low" | "medium" | "high" | "critical";
  latest_failure_probability?: number | null;
  latest_anomaly_score?: number | null;
  created_at: string;
}

export interface SensorReading {
  id: number;
  machine_id: number;
  udi?: number | null;
  product_id?: string | null;
  product_type?: string | null;
  air_temperature_k: number;
  process_temperature_k: number;
  rotational_speed_rpm: number;
  torque_nm: number;
  tool_wear_min: number;
  machine_failure?: boolean | null;
  is_simulated: boolean;
  source: string;
  simulated_timestamp?: string | null;
  ingested_at: string;
}

export interface ShapFeature {
  feature: string;
  value: number;
  shap_value: number;
  abs_impact: number;
  direction: string;
}

export interface MachineHealth {
  machine_id: number;
  machine_code: string;
  machine_name: string;
  status: string;
  health_score: number;
  risk_level: string;
  failure_probability?: number | null;
  anomaly_score?: number | null;
  is_anomaly_detected: boolean;
  confirmed_failure_in_latest_reading?: boolean | null;
  supporting_evidence: string[];
  recommended_next_action: string;
  thresholds_applied: Record<string, number>;
  latest_reading?: SensorReading | null;
  top_shap_features: ShapFeature[];
}

export interface DashboardOverview {
  total_factories: number;
  total_machines: number;
  operational_machines: number;
  warning_machines: number;
  critical_machines: number;
  under_maintenance_machines: number;
  offline_machines: number;
  total_predictions: number;
  high_risk_predictions: number;
  anomalies_detected: number;
  pending_approvals: number;
  risk_distribution: Array<{ name: string; value: number }>;
  failure_prediction_distribution: Array<{ bucket: string; count: number }>;
  factory_health_overview: Array<{
    factory_id: number;
    factory_name: string;
    machine_count: number;
    avg_health_score: number;
    critical_count: number;
  }>;
  sensor_trends: Array<{
    reading_id: number;
    machine_id: number;
    torque_nm: number;
    rotational_speed_rpm: number;
    tool_wear_min: number;
    air_temperature_k: number;
    process_temperature_k: number;
    is_simulated: boolean;
  }>;
  anomaly_timeline: Array<{
    id: number;
    machine_id: number;
    anomaly_score: number;
    severity: string;
    is_simulated: boolean;
    detected_at: string;
  }>;
}

export interface Citation {
  document_id: number;
  document_name: string;
  document_version?: string;
  page_number?: number | null;
  chunk_id: string;
  source?: string;
  score?: number;
  excerpt?: string;
}

export interface MaintenancePlan {
  id: number;
  investigation_id: number;
  machine_id: number;
  factory_id: number;
  risk_level: string;
  urgency: string;
  confidence: number;
  summary: string;
  inspection_steps: string[];
  maintenance_actions: string[];
  required_tools_parts: string[];
  citations: Citation[];
  status: string;
  technician_comments?: string | null;
  created_at: string;
}

export interface ApprovalRequest {
  id: number;
  investigation_id: number;
  maintenance_plan_id: number;
  status: string;
  reviewer_comments?: string | null;
  requested_at: string;
  reviewed_at?: string | null;
}

export interface Investigation {
  id: number;
  machine_id: number;
  factory_id: number;
  trigger_reason: string;
  user_notes?: string | null;
  status: string;
  risk_level: string;
  observed_facts?: string[];
  model_predictions?: Record<string, unknown>;
  possible_causes?: string[];
  confirmed_causes?: string[];
  supporting_evidence?: Array<Record<string, unknown>>;
  citations?: Citation[];
  evidence_sufficient: boolean;
  limitations?: string | null;
  summary?: string | null;
  graph_thread_id: string;
  created_at: string;
  completed_at?: string | null;
  maintenance_plan?: MaintenancePlan | null;
  approval_request?: ApprovalRequest | null;
}

export interface KnowledgeDocument {
  id: number;
  factory_id?: number | null;
  title: string;
  filename: string;
  file_type: string;
  machine_type?: string | null;
  document_version: string;
  source: string;
  chunk_count: number;
  indexing_status: string;
  created_at: string;
}

export interface KnowledgeSearchResponse {
  query: string;
  answer?: string | null;
  evidence_sufficient: boolean;
  citations: Citation[];
  results: Array<{
    chunk_id: string;
    document_id: number;
    document_name: string;
    document_version: string;
    page_number?: number | null;
    content: string;
    score: number;
  }>;
}

export interface Conversation {
  id: number;
  title: string;
  machine_id?: number | null;
  factory_id?: number | null;
  created_at: string;
}

export interface ConversationMessage {
  id: number;
  role: "user" | "assistant" | "tool";
  content: string;
  tool_calls?: Array<{ tool: string; args: Record<string, unknown> }> | null;
  citations?: Citation[] | null;
  created_at: string;
}

export interface MaintenanceRecord {
  id: number;
  machine_id: number;
  factory_id: number;
  plan_id?: number | null;
  maintenance_type: string;
  title: string;
  description: string;
  actions_taken?: string | null;
  outcome: string;
  downtime_hours?: number | null;
  cost?: number | null;
  performed_at: string;
}

export interface MLModelVersion {
  id: number;
  model_name: string;
  model_type: string;
  version: string;
  algorithm: string;
  feature_columns: string[];
  metrics: Record<string, unknown>;
  is_active: boolean;
  trained_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}
