import axios from "axios";
import type {
  Conversation,
  ConversationMessage,
  DashboardOverview,
  Factory,
  Investigation,
  KnowledgeDocument,
  KnowledgeSearchResponse,
  Machine,
  MachineHealth,
  MaintenancePlan,
  MaintenanceRecord,
  MLModelVersion,
  PaginatedResponse,
  TokenResponse,
  User,
} from "../types";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("fm_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const authApi = {
  login: async (email: string, password: string): Promise<TokenResponse> => {
    const { data } = await apiClient.post<TokenResponse>("/auth/login", { email, password });
    return data;
  },
  register: async (
    email: string,
    full_name: string,
    password: string,
    role: string
  ): Promise<TokenResponse> => {
    const { data } = await apiClient.post<TokenResponse>("/auth/register", {
      email,
      full_name,
      password,
      role,
    });
    return data;
  },
  me: async (): Promise<User> => {
    const { data } = await apiClient.get<User>("/auth/me");
    return data;
  },
  updateMe: async (full_name: string): Promise<User> => {
    const { data } = await apiClient.put<User>("/auth/me", { full_name });
    return data;
  },
};

export const dashboardApi = {
  overview: async (): Promise<DashboardOverview> => {
    const { data } = await apiClient.get<DashboardOverview>("/dashboard/overview");
    return data;
  },
};

export const factoryApi = {
  list: async (page = 1, page_size = 50): Promise<PaginatedResponse<Factory>> => {
    const { data } = await apiClient.get<PaginatedResponse<Factory>>("/factories", {
      params: { page, page_size },
    });
    return data;
  },
  create: async (payload: Partial<Factory>): Promise<Factory> => {
    const { data } = await apiClient.post<Factory>("/factories", payload);
    return data;
  },
  remove: async (id: number): Promise<void> => {
    await apiClient.delete(`/factories/${id}`);
  },
};

export const machineApi = {
  list: async (factory_id?: number, page = 1, page_size = 50): Promise<PaginatedResponse<Machine>> => {
    const { data } = await apiClient.get<PaginatedResponse<Machine>>("/machines", {
      params: { factory_id, page, page_size },
    });
    return data;
  },
  get: async (id: number): Promise<Machine> => {
    const { data } = await apiClient.get<Machine>(`/machines/${id}`);
    return data;
  },
  create: async (payload: Record<string, unknown>): Promise<Machine> => {
    const { data } = await apiClient.post<Machine>("/machines", payload);
    return data;
  },
  health: async (id: number): Promise<MachineHealth> => {
    const { data } = await apiClient.get<MachineHealth>(`/machines/${id}/health`);
    return data;
  },
  history: async (id: number): Promise<Record<string, unknown>> => {
    const { data } = await apiClient.get(`/machines/${id}/history`);
    return data;
  },
  uploadCsv: async (factory_id: number, machine_id: number, file: File) => {
    const form = new FormData();
    form.append("factory_id", String(factory_id));
    form.append("machine_id", String(machine_id));
    form.append("file", file);
    const { data } = await apiClient.post("/ingestion/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  predictFailure: async (machine_id: number) => {
    const { data } = await apiClient.post("/predictions/failure", { machine_id });
    return data;
  },
  detectAnomaly: async (machine_id: number) => {
    const { data } = await apiClient.post("/predictions/anomaly", { machine_id });
    return data;
  },
  simulateTelemetry: async (
    machine_id: number,
    mode: "normal" | "high_torque_drift" | "thermal_drift"
  ) => {
    const { data } = await apiClient.post("/telemetry/simulate", { machine_id, mode });
    return data;
  },
};

export const investigationApi = {
  list: async (page = 1, page_size = 50): Promise<PaginatedResponse<Investigation>> => {
    const { data } = await apiClient.get<PaginatedResponse<Investigation>>("/investigations", {
      params: { page, page_size },
    });
    return data;
  },
  create: async (machine_id: number, trigger_reason: string, user_notes?: string): Promise<Investigation> => {
    const { data } = await apiClient.post<Investigation>("/investigations", {
      machine_id,
      trigger_reason,
      user_notes,
    });
    return data;
  },
  approve: async (
    id: number,
    comments?: string,
    modified_urgency?: string
  ): Promise<Investigation> => {
    const { data } = await apiClient.post<Investigation>(`/investigations/${id}/approve`, {
      comments,
      modified_urgency,
    });
    return data;
  },
  reject: async (id: number, comments?: string): Promise<Investigation> => {
    const { data } = await apiClient.post<Investigation>(`/investigations/${id}/reject`, {
      comments,
    });
    return data;
  },
};

export const knowledgeApi = {
  list: async (): Promise<PaginatedResponse<KnowledgeDocument>> => {
    const { data } = await apiClient.get<PaginatedResponse<KnowledgeDocument>>(
      "/knowledge/documents",
      { params: { page: 1, page_size: 50 } }
    );
    return data;
  },
  upload: async (
    title: string,
    file: File,
    factory_id?: number,
    machine_type?: string
  ): Promise<KnowledgeDocument> => {
    const form = new FormData();
    form.append("title", title);
    form.append("file", file);
    if (factory_id) form.append("factory_id", String(factory_id));
    if (machine_type) form.append("machine_type", machine_type);
    const { data } = await apiClient.post<KnowledgeDocument>("/knowledge/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  remove: async (id: number): Promise<void> => {
    await apiClient.delete(`/knowledge/documents/${id}`);
  },
  search: async (query: string, factory_id?: number): Promise<KnowledgeSearchResponse> => {
    const { data } = await apiClient.post<KnowledgeSearchResponse>("/knowledge/search", {
      query,
      factory_id: factory_id || null,
      top_k: 5,
      generate_answer: true,
    });
    return data;
  },
};

export const copilotApi = {
  conversations: async (): Promise<Conversation[]> => {
    const { data } = await apiClient.get<Conversation[]>("/copilot/conversations");
    return data;
  },
  conversationDetail: async (
    id: number
  ): Promise<Conversation & { messages: ConversationMessage[] }> => {
    const { data } = await apiClient.get(`/copilot/conversations/${id}`);
    return data;
  },
  chat: async (
    message: string,
    machine_id?: number | null,
    conversation_id?: number | null
  ) => {
    const { data } = await apiClient.post("/copilot/chat", {
      message,
      machine_id: machine_id || null,
      conversation_id: conversation_id || null,
    });
    return data;
  },
};

export const maintenanceApi = {
  records: async (): Promise<PaginatedResponse<MaintenanceRecord>> => {
    const { data } = await apiClient.get<PaginatedResponse<MaintenanceRecord>>("/maintenance/records");
    return data;
  },
  createRecord: async (payload: Record<string, unknown>): Promise<MaintenanceRecord> => {
    const { data } = await apiClient.post<MaintenanceRecord>("/maintenance/records", payload);
    return data;
  },
  plans: async (): Promise<PaginatedResponse<MaintenancePlan>> => {
    const { data } = await apiClient.get<PaginatedResponse<MaintenancePlan>>("/maintenance/plans");
    return data;
  },
};

export const modelsApi = {
  list: async (): Promise<MLModelVersion[]> => {
    const { data } = await apiClient.get<MLModelVersion[]>("/models");
    return data;
  },
};
