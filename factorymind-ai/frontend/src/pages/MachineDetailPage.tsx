import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, BrainCircuit, Play, SearchCheck, Upload } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { investigationApi, machineApi } from "../services/api";
import type { Machine, MachineHealth, SensorReading } from "../types";

export const MachineDetailPage: React.FC = () => {
  const { machineId } = useParams<{ machineId: string }>();
  const id = Number(machineId);
  const navigate = useNavigate();

  const [machine, setMachine] = useState<Machine | null>(null);
  const [health, setHealth] = useState<MachineHealth | null>(null);
  const [readings, setReadings] = useState<SensorReading[]>([]);
  const [busyMsg, setBusyMsg] = useState("");
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const [m, h, hist] = await Promise.all([
        machineApi.get(id),
        machineApi.health(id),
        machineApi.history(id),
      ]);
      setMachine(m);
      setHealth(h);
      setReadings((hist.sensor_readings as SensorReading[]) || []);
    } catch {
      setError("Failed to load machine diagnostics.");
    }
  };

  useEffect(() => {
    if (id) load();
  }, [id]);

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !machine) return;
    setBusyMsg("Uploading & validating AI4I CSV...");
    setError("");
    try {
      const res = await machineApi.uploadCsv(machine.factory_id, machine.id, file);
      setFeedback(res.message);
      await load();
    } catch {
      setError("CSV ingestion failed. Check file format.");
    } finally {
      setBusyMsg("");
    }
  };

  const handlePredict = async () => {
    setBusyMsg("Running XGBoost/RF failure model & SHAP...");
    try {
      await machineApi.predictFailure(id);
      setFeedback("Failure prediction & SHAP attribution updated.");
      await load();
    } catch {
      setError("Prediction failed. Ensure telemetry exists.");
    } finally {
      setBusyMsg("");
    }
  };

  const handleAnomaly = async () => {
    setBusyMsg("Running Isolation Forest anomaly detection...");
    try {
      await machineApi.detectAnomaly(id);
      setFeedback("Anomaly detection completed.");
      await load();
    } catch {
      setError("Anomaly detection failed.");
    } finally {
      setBusyMsg("");
    }
  };

  const handleSimulate = async (mode: "normal" | "high_torque_drift" | "thermal_drift") => {
    setBusyMsg(`Running simulated telemetry (${mode})...`);
    try {
      const res = await machineApi.simulateTelemetry(id, mode);
      setFeedback(
        `Simulated telemetry recorded [SIMULATED]: status=${res.status}, health=${res.health_score}%`
      );
      await load();
    } catch {
      setError("Telemetry simulation failed.");
    } finally {
      setBusyMsg("");
    }
  };

  const handleInvestigate = async () => {
    setBusyMsg("Executing 10-node LangGraph AI Investigation...");
    try {
      await investigationApi.create(
        id,
        `Automated investigation for ${machine?.machine_code} (risk=${health?.risk_level})`,
        "Triggered from Machine Monitoring detail view"
      );
      navigate("/investigations");
    } catch {
      setError("Failed to start LangGraph investigation.");
    } finally {
      setBusyMsg("");
    }
  };

  if (!machine || !health) {
    return <div className="text-slate-400 text-sm">{error || "Loading machine telemetry..."}</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <span className="text-xs font-mono text-cyan-400 bg-cyan-500/10 px-2 py-0.5 rounded">
              {machine.machine_code}
            </span>
            <StatusBadge value={health.status} />
            <StatusBadge value={health.risk_level} />
          </div>
          <h1 className="text-2xl font-bold text-white mt-2">{machine.name}</h1>
          <p className="text-sm text-slate-400">{machine.description || `AI4I Type ${machine.machine_type}`}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          <label className="cursor-pointer inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-200">
            <Upload className="w-3.5 h-3.5" />
            Upload AI4I CSV
            <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
          </label>
          <button
            type="button"
            onClick={handlePredict}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
          >
            <BrainCircuit className="w-3.5 h-3.5" />
            Predict Failure
          </button>
          <button
            type="button"
            onClick={handleAnomaly}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-medium"
          >
            <AlertTriangle className="w-3.5 h-3.5" />
            Detect Anomaly
          </button>
          <button
            type="button"
            onClick={() => handleSimulate("high_torque_drift")}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-cyan-500/40 text-cyan-300 text-xs font-medium"
          >
            <Play className="w-3.5 h-3.5" />
            Simulate Torque Drift
          </button>
          <button
            type="button"
            onClick={handleInvestigate}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-semibold"
          >
            <SearchCheck className="w-3.5 h-3.5" />
            Start AI Investigation
          </button>
        </div>
      </div>

      {busyMsg && <div className="p-3 rounded-lg bg-cyan-500/15 text-cyan-300 text-sm">{busyMsg}</div>}
      {feedback && <div className="p-3 rounded-lg bg-emerald-500/15 text-emerald-300 text-sm">{feedback}</div>}
      {error && <div className="p-3 rounded-lg bg-rose-500/15 text-rose-300 text-sm">{error}</div>}

      {/* Health Assessment Summary */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Health Score</div>
          <div className="text-3xl font-bold text-white mt-1">{health.health_score.toFixed(1)}%</div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Predicted Failure Prob</div>
          <div className="text-3xl font-bold text-cyan-400 mt-1">
            {health.failure_probability != null
              ? `${(health.failure_probability * 100).toFixed(1)}%`
              : "N/A"}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">Model risk (distinct from confirmed failure)</div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Anomaly Score</div>
          <div className="text-3xl font-bold text-amber-400 mt-1">
            {health.anomaly_score != null ? health.anomaly_score.toFixed(2) : "N/A"}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            {health.is_anomaly_detected ? "Anomaly flagged" : "Within baseline"}
          </div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Recommended Next Action</div>
          <div className="text-xs text-slate-200 mt-1.5 leading-relaxed">
            {health.recommended_next_action}
          </div>
        </div>
      </div>

      {/* Evidence + SHAP */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Activity className="w-4 h-4 text-cyan-400" />
            Health Assessment Supporting Evidence
          </h2>
          <ul className="space-y-2 text-sm text-slate-300 list-disc pl-5">
            {health.supporting_evidence.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white mb-3">SHAP Feature Contributions</h2>
          {health.top_shap_features.length > 0 ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={health.top_shap_features.slice(0, 6)} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                  <YAxis dataKey="feature" type="category" stroke="#94a3b8" width={120} fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                  <Bar dataKey="shap_value" fill="#06b6d4" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="text-sm text-slate-400 py-8 text-center">
              Run "Predict Failure" to generate per-prediction SHAP attributions.
            </div>
          )}
        </div>
      </div>

      {/* Telemetry Readings Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
        <div className="px-5 py-3 border-b border-slate-800 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Recent Sensor Telemetry</h2>
          <span className="text-xs text-slate-400">Showing latest {readings.length} readings</span>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-800/60 text-slate-400 uppercase">
            <tr>
              <th className="px-4 py-2.5">Source</th>
              <th className="px-4 py-2.5">Type</th>
              <th className="px-4 py-2.5">Air Temp (K)</th>
              <th className="px-4 py-2.5">Proc Temp (K)</th>
              <th className="px-4 py-2.5">Speed (rpm)</th>
              <th className="px-4 py-2.5">Torque (Nm)</th>
              <th className="px-4 py-2.5">Tool Wear (min)</th>
              <th className="px-4 py-2.5">Confirmed Failure</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {readings.slice(0, 15).map((r) => (
              <tr key={r.id}>
                <td className="px-4 py-2.5">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-semibold uppercase ${
                      r.is_simulated
                        ? "bg-amber-500/20 text-amber-300"
                        : "bg-slate-700 text-slate-200"
                    }`}
                  >
                    {r.is_simulated ? "SIMULATED" : r.source.toUpperCase()}
                  </span>
                </td>
                <td className="px-4 py-2.5 text-slate-300">{r.product_type || "M"}</td>
                <td className="px-4 py-2.5 text-slate-200">{r.air_temperature_k.toFixed(1)}</td>
                <td className="px-4 py-2.5 text-slate-200">{r.process_temperature_k.toFixed(1)}</td>
                <td className="px-4 py-2.5 text-slate-200">{r.rotational_speed_rpm.toFixed(0)}</td>
                <td className="px-4 py-2.5 text-slate-200">{r.torque_nm.toFixed(1)}</td>
                <td className="px-4 py-2.5 text-slate-200">{r.tool_wear_min.toFixed(1)}</td>
                <td className="px-4 py-2.5">
                  {r.machine_failure === true
                    ? "Yes (Confirmed)"
                    : r.machine_failure === false
                    ? "No"
                    : "Unlabeled"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
