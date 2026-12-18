import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Cpu, Plus } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { factoryApi, machineApi } from "../services/api";
import type { Factory, Machine } from "../types";

export const MachinesPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialFactory = searchParams.get("factory_id");

  const [machines, setMachines] = useState<Machine[]>([]);
  const [factories, setFactories] = useState<Factory[]>([]);
  const [filterFactoryId, setFilterFactoryId] = useState<string>(initialFactory || "");
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [machineCode, setMachineCode] = useState("");
  const [name, setName] = useState("");
  const [factoryId, setFactoryId] = useState(initialFactory || "");
  const [machineType, setMachineType] = useState("M");
  const [description, setDescription] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const [mRes, fRes] = await Promise.all([
        machineApi.list(filterFactoryId ? Number(filterFactoryId) : undefined),
        factoryApi.list(),
      ]);
      setMachines(mRes.items);
      setFactories(fRes.items);
      if (!factoryId && fRes.items.length > 0) {
        setFactoryId(String(fRes.items[0].id));
      }
    } catch {
      setError("Failed to fetch machines.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [filterFactoryId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await machineApi.create({
        machine_code: machineCode,
        name,
        factory_id: Number(factoryId),
        machine_type: machineType,
        description,
      });
      setShowForm(false);
      setMachineCode("");
      setName("");
      setDescription("");
      await load();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        "Failed to register machine.";
      setError(msg);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Machine Monitoring</h1>
          <p className="text-sm text-slate-400">
            Track asset operational status, health score, failure probability, and telemetry.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={filterFactoryId}
            onChange={(e) => setFilterFactoryId(e.target.value)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200"
          >
            <option value="">All Factories</option>
            {factories.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name} ({f.code})
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setShowForm((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
          >
            <Plus className="w-4 h-4" />
            Register Machine
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="bg-slate-900 border border-slate-800 rounded-xl p-5 grid grid-cols-1 md:grid-cols-3 gap-4"
        >
          <div>
            <label className="block text-xs text-slate-300 mb-1">Machine Code</label>
            <input
              value={machineCode}
              onChange={(e) => setMachineCode(e.target.value)}
              placeholder="M-102"
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              required
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Machine Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="CNC Milling Center #2"
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              required
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Factory</label>
            <select
              value={factoryId}
              onChange={(e) => setFactoryId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              required
            >
              {factories.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">AI4I Machine Type</label>
            <select
              value={machineType}
              onChange={(e) => setMachineType(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            >
              <option value="L">Type L (Low-duty)</option>
              <option value="M">Type M (Medium-duty)</option>
              <option value="H">Type H (Heavy-duty)</option>
            </select>
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs text-slate-300 mb-1">Description</label>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="5-axis milling spindle with coolant chiller"
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="md:col-span-3 flex justify-end gap-2">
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
              Register Machine
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="text-slate-400 text-sm">Loading machines...</div>
      ) : (
        <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-800/60 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Machine</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Risk</th>
                <th className="px-4 py-3">Health Score</th>
                <th className="px-4 py-3">Failure Prob</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {machines.map((m) => (
                <tr key={m.id} className="hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2.5">
                      <Cpu className="w-4 h-4 text-cyan-400" />
                      <div>
                        <div className="font-semibold text-white">{m.name}</div>
                        <div className="text-xs font-mono text-slate-400">{m.machine_code}</div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{m.machine_type}</td>
                  <td className="px-4 py-3">
                    <StatusBadge value={m.status} />
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={m.risk_level} />
                  </td>
                  <td className="px-4 py-3 font-semibold text-white">{m.health_score.toFixed(1)}%</td>
                  <td className="px-4 py-3 text-slate-300">
                    {m.latest_failure_probability != null
                      ? `${(m.latest_failure_probability * 100).toFixed(1)}%`
                      : "—"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/machines/${m.id}`}
                      className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-cyan-300 text-xs font-medium"
                    >
                      Inspect Details
                    </Link>
                  </td>
                </tr>
              ))}
              {machines.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    No machines registered yet. Click "Register Machine" to begin.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
