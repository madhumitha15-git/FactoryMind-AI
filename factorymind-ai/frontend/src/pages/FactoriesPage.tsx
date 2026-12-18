import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Building2, MapPin, Plus, Trash2 } from "lucide-react";
import { factoryApi } from "../services/api";
import type { Factory } from "../types";

export const FactoriesPage: React.FC = () => {
  const [factories, setFactories] = useState<Factory[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [location, setLocation] = useState("");
  const [industryType, setIndustryType] = useState("CNC Precision Machining");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const res = await factoryApi.list();
      setFactories(res.items);
    } catch {
      setError("Unable to load factories.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await factoryApi.create({
        name,
        code,
        location,
        industry_type: industryType,
        description,
        is_shared: true,
      });
      setShowForm(false);
      setName("");
      setCode("");
      setLocation("");
      setDescription("");
      await load();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        "Failed to create factory.";
      setError(msg);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await factoryApi.remove(id);
      await load();
    } catch {
      setError("Only factory owner or admin can delete this factory.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Factory Management</h1>
          <p className="text-sm text-slate-400">
            Create and manage manufacturing plants with isolated asset & RAG scopes.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
        >
          <Plus className="w-4 h-4" />
          New Factory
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
          <div>
            <label className="block text-xs text-slate-300 mb-1">Factory Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Detroit Precision Plant"
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              required
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Factory Code</label>
            <input
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="DET-01"
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              required
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Location</label>
            <input
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Detroit, MI"
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Industry Type</label>
            <input
              value={industryType}
              onChange={(e) => setIndustryType(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs text-slate-300 mb-1">Description</label>
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Primary spindle & CNC machining facility"
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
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
              Create Factory
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="text-slate-400 text-sm">Loading factories...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {factories.map((f) => (
            <div
              key={f.id}
              className="bg-slate-900 border border-slate-800 rounded-xl p-5 flex flex-col justify-between space-y-4"
            >
              <div>
                <div className="flex items-start justify-between">
                  <div>
                    <span className="text-xs font-mono text-cyan-400">{f.code}</span>
                    <h3 className="text-lg font-semibold text-white mt-0.5">{f.name}</h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDelete(f.id)}
                    title="Delete Factory"
                    className="p-1.5 text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-400 mt-2">
                  <MapPin className="w-3.5 h-3.5" />
                  <span>{f.location || "Unspecified"}</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-400 mt-1">
                  <Building2 className="w-3.5 h-3.5" />
                  <span>{f.industry_type}</span>
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2 pt-3 border-t border-slate-800 text-center">
                <div>
                  <div className="text-xs text-slate-400">Machines</div>
                  <div className="text-base font-bold text-white">{f.stats?.total_machines ?? 0}</div>
                </div>
                <div>
                  <div className="text-xs text-slate-400">Avg Health</div>
                  <div className="text-base font-bold text-emerald-400">
                    {f.stats?.avg_health_score ?? 100}%
                  </div>
                </div>
                <div>
                  <div className="text-xs text-slate-400">Critical</div>
                  <div className="text-base font-bold text-rose-400">
                    {f.stats?.critical_machines ?? 0}
                  </div>
                </div>
              </div>

              <Link
                to={`/machines?factory_id=${f.id}`}
                className="block text-center py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-cyan-300"
              >
                View Factory Machines →
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
