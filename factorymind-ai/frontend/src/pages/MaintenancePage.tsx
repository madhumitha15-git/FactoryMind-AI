import React, { useEffect, useState } from "react";
import { Plus, Wrench } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { machineApi, maintenanceApi } from "../services/api";
import type { Machine, MaintenancePlan, MaintenanceRecord } from "../types";

export const MaintenancePage: React.FC = () => {
  const [records, setRecords] = useState<MaintenanceRecord[]>([]);
  const [plans, setPlans] = useState<MaintenancePlan[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [machineId, setMachineId] = useState("");
  const [maintenanceType, setMaintenanceType] = useState("corrective");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [actionsTaken, setActionsTaken] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const [rRes, pRes, mRes] = await Promise.all([
        maintenanceApi.records(),
        maintenanceApi.plans(),
        machineApi.list(),
      ]);
      setRecords(rRes.items);
      setPlans(pRes.items);
      setMachines(mRes.items);
      if (!machineId && mRes.items.length > 0) setMachineId(String(mRes.items[0].id));
    } catch {
      setError("Failed to fetch maintenance history.");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await maintenanceApi.createRecord({
        machine_id: Number(machineId),
        maintenance_type: maintenanceType,
        title,
        description,
        actions_taken: actionsTaken,
        outcome: "completed",
      });
      setShowForm(false);
      setTitle("");
      setDescription("");
      setActionsTaken("");
      await load();
    } catch {
      setError("Failed to create maintenance record.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Maintenance Management</h1>
          <p className="text-sm text-slate-400">
            Track approved maintenance plans, technician comments, and completed work orders.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
        >
          <Plus className="w-4 h-4" />
          Log Maintenance Record
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="bg-slate-900 border border-slate-800 rounded-xl p-5 grid grid-cols-1 md:grid-cols-2 gap-4"
        >
          <select
            value={machineId}
            onChange={(e) => setMachineId(e.target.value)}
            className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            required
          >
            {machines.map((m) => (
              <option key={m.id} value={m.id}>
                {m.machine_code} — {m.name}
              </option>
            ))}
          </select>
          <select
            value={maintenanceType}
            onChange={(e) => setMaintenanceType(e.target.value)}
            className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
          >
            <option value="corrective">Corrective</option>
            <option value="preventive">Preventive</option>
            <option value="inspection">Inspection</option>
            <option value="emergency">Emergency</option>
          </select>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Work order title (e.g., Spindle carbide insert replacement)"
            className="md:col-span-2 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            required
          />
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Issue description"
            className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            required
          />
          <input
            value={actionsTaken}
            onChange={(e) => setActionsTaken(e.target.value)}
            placeholder="Actions taken by technician"
            className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
          />
          <div className="md:col-span-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="px-4 py-2 rounded-lg bg-slate-800 text-slate-300 text-sm"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-cyan-500 text-slate-950 font-semibold text-sm"
            >
              Save Record
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">AI Maintenance Plans & Approvals</h2>
          <div className="space-y-3">
            {plans.map((p) => (
              <div key={p.id} className="p-3.5 rounded-lg bg-slate-950 border border-slate-800 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono text-cyan-400">
                    Plan #{p.id} · Machine #{p.machine_id}
                  </span>
                  <StatusBadge value={p.status} />
                </div>
                <p className="text-xs text-slate-200">{p.summary}</p>
                {p.technician_comments && (
                  <p className="text-xs text-amber-300">
                    Engineer comment: {p.technician_comments}
                  </p>
                )}
              </div>
            ))}
            {plans.length === 0 && (
              <p className="text-sm text-slate-400">No maintenance plans generated yet.</p>
            )}
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Wrench className="w-4 h-4 text-cyan-400" />
            Maintenance Execution History
          </h2>
          <div className="space-y-3">
            {records.map((r) => (
              <div key={r.id} className="p-3.5 rounded-lg bg-slate-950 border border-slate-800 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-white">{r.title}</span>
                  <StatusBadge value={r.outcome} />
                </div>
                <div className="text-xs text-cyan-400 uppercase">{r.maintenance_type}</div>
                <p className="text-xs text-slate-300">{r.description}</p>
                {r.actions_taken && (
                  <p className="text-xs text-slate-400">Actions: {r.actions_taken}</p>
                )}
              </div>
            ))}
            {records.length === 0 && (
              <p className="text-sm text-slate-400">No maintenance records logged yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
