import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi, beforeEach } from "vitest";

import { LoginPage } from "../pages/LoginPage";
import { OverviewDashboardPage } from "../pages/OverviewDashboardPage";
import { FactoriesPage } from "../pages/FactoriesPage";
import { MachineDetailPage } from "../pages/MachineDetailPage";
import { InvestigationsPage } from "../pages/InvestigationsPage";

const mockLogin = vi.fn();

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    user: { id: 1, email: "eng@factorymind.ai", full_name: "Lead Engineer", role: "maintenance_engineer", is_active: true, created_at: "2026-01-01" },
    loading: false,
    login: mockLogin,
    register: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }),
}));

vi.mock("../contexts/WebSocketContext", () => ({
  useWebSocket: () => ({ connected: true, lastEvent: null, events: [] }),
}));

vi.mock("../services/api", () => ({
  authApi: { login: vi.fn(), register: vi.fn(), me: vi.fn(), updateMe: vi.fn() },
  dashboardApi: {
    overview: vi.fn().mockResolvedValue({
      total_factories: 2,
      total_machines: 5,
      operational_machines: 3,
      warning_machines: 1,
      critical_machines: 1,
      under_maintenance_machines: 0,
      offline_machines: 0,
      total_predictions: 12,
      high_risk_predictions: 2,
      anomalies_detected: 3,
      pending_approvals: 1,
      risk_distribution: [{ name: "Low", value: 3 }, { name: "Critical", value: 1 }],
      failure_prediction_distribution: [{ bucket: "0-25%", count: 10 }],
      factory_health_overview: [{ factory_id: 1, factory_name: "Detroit Fab", machine_count: 5, avg_health_score: 84.5, critical_count: 1 }],
      sensor_trends: [],
      anomaly_timeline: [],
    }),
  },
  factoryApi: {
    list: vi.fn().mockResolvedValue({
      items: [{ id: 1, name: "Detroit Fab", code: "DET-01", location: "Detroit", industry_type: "CNC", owner_id: 1, is_shared: true, created_at: "2026-01-01", stats: { total_machines: 2, avg_health_score: 90, critical_machines: 0 } }],
      total: 1, page: 1, page_size: 50, pages: 1,
    }),
    create: vi.fn().mockResolvedValue({ id: 2, name: "Austin Plant", code: "AUS-01" }),
    remove: vi.fn(),
  },
  machineApi: {
    list: vi.fn().mockResolvedValue({
      items: [{ id: 10, machine_code: "M-101", name: "CNC Spindle #1", factory_id: 1, machine_type: "M", status: "warning", health_score: 72.5, risk_level: "high", created_at: "2026-01-01" }],
      total: 1, page: 1, page_size: 50, pages: 1,
    }),
    get: vi.fn().mockResolvedValue({ id: 10, machine_code: "M-101", name: "CNC Spindle #1", factory_id: 1, machine_type: "M", status: "warning", health_score: 72.5, risk_level: "high", created_at: "2026-01-01" }),
    health: vi.fn().mockResolvedValue({
      machine_id: 10,
      machine_code: "M-101",
      machine_name: "CNC Spindle #1",
      status: "warning",
      health_score: 72.5,
      risk_level: "high",
      failure_probability: 0.68,
      anomaly_score: 0.74,
      is_anomaly_detected: true,
      supporting_evidence: ["Elevated torque load (62 Nm > 55 Nm)."],
      recommended_next_action: "Trigger AI root-cause investigation.",
      thresholds_applied: {},
      top_shap_features: [{ feature: "torque_nm", value: 62, shap_value: 0.41, abs_impact: 0.41, direction: "increases_risk" }],
    }),
    history: vi.fn().mockResolvedValue({ sensor_readings: [] }),
  },
  investigationApi: {
    list: vi.fn().mockResolvedValue({
      items: [{
        id: 5,
        machine_id: 10,
        factory_id: 1,
        trigger_reason: "High torque alert",
        status: "awaiting_approval",
        risk_level: "high",
        observed_facts: ["Torque=62 Nm"],
        possible_causes: ["Spindle overstrain"],
        citations: [{ document_id: 1, document_name: "CNC Manual", page_number: 1, chunk_id: "c1", excerpt: "Check torque." }],
        evidence_sufficient: true,
        summary: "OSF risk detected.",
        graph_thread_id: "inv-10-abc",
        created_at: "2026-01-01",
        maintenance_plan: {
          id: 9, investigation_id: 5, machine_id: 10, factory_id: 1, risk_level: "high", urgency: "high", confidence: 0.85,
          summary: "Inspect inserts", inspection_steps: ["Verify LOTO"], maintenance_actions: ["Replace carbide inserts"],
          required_tools_parts: ["Torque wrench"], citations: [], status: "pending_approval", created_at: "2026-01-01",
        },
      }],
      total: 1, page: 1, page_size: 50, pages: 1,
    }),
    approve: vi.fn().mockResolvedValue({ id: 5, status: "completed" }),
    reject: vi.fn(),
    create: vi.fn(),
  },
}));

import { factoryApi, investigationApi } from "../services/api";

describe("FactoryMind AI Frontend Suite", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders login form and submits credentials", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    await user.type(screen.getByLabelText(/work email/i), "eng@factorymind.ai");
    await user.type(screen.getByLabelText(/password/i), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => expect(mockLogin).toHaveBeenCalledWith("eng@factorymind.ai", "StrongPass123!"));
  });

  it("renders overview dashboard with real backend metrics", async () => {
    render(
      <MemoryRouter>
        <OverviewDashboardPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Operations Overview")).toBeInTheDocument();
    expect(await screen.findByText("Total Factories")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
  });

  it("renders factories and submits new factory creation", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <FactoriesPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Detroit Fab")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /new factory/i }));
    await user.type(screen.getByPlaceholderText("Detroit Precision Plant"), "Austin Plant");
    await user.type(screen.getByPlaceholderText("DET-01"), "AUS-01");
    await user.click(screen.getByRole("button", { name: /create factory/i }));
    await waitFor(() => expect(factoryApi.create).toHaveBeenCalled());
  });

  it("renders machine details, health assessment, and SHAP evidence", async () => {
    render(
      <MemoryRouter initialEntries={["/machines/10"]}>
        <Routes>
          <Route path="/machines/:machineId" element={<MachineDetailPage />} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByText("CNC Spindle #1")).toBeInTheDocument();
    expect(screen.getByText("72.5%")).toBeInTheDocument();
    expect(screen.getByText("68.0%")).toBeInTheDocument();
  });

  it("renders investigation center and submits plan approval", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <InvestigationsPage />
      </MemoryRouter>
    );
    const matches = await screen.findAllByText("High torque alert");
    expect(matches.length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: /approve plan/i }));
    await waitFor(() => expect(investigationApi.approve).toHaveBeenCalledWith(5, ""));
  });
});
