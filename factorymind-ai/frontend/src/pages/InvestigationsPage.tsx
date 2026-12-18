import React, { useEffect, useState } from "react";
import { Check, FileText, Plus, X } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { investigationApi, machineApi } from "../services/api";
import type { Investigation, Machine } from "../types";

export const InvestigationsPage: React.FC = () => {
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [commentMap, setCommentMap] = useState<Record<number, string>>({});
  const [newMachineId, setNewMachineId] = useState("");
  const [triggerReason, setTriggerReason] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const [invRes, mRes] = await Promise.all([investigationApi.list(), machineApi.list()]);
      setInvestigations(invRes.items);
      setMachines(mRes.items);
      if (!selectedId && invRes.items.length > 0) setSelectedId(invRes.items[0].id);
      if (!newMachineId && mRes.items.length > 0) setNewMachineId(String(mRes.items[0].id));
    } catch {
      setError("Failed to fetch investigations.");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const created = await investigationApi.create(Number(newMachineId), triggerReason);
      setShowNew(false);
      setTriggerReason("");
      setSelectedId(created.id);
      await load();
    } catch {
      setError("Could not start LangGraph investigation.");
    }
  };

  const handleDecision = async (id: number, action: "approve" | "reject") => {
    setError("");
    try {
      const comments = commentMap[id] || "";
      if (action === "approve") {
        await investigationApi.approve(id, comments);
      } else {
        await investigationApi.reject(id, comments);
      }
      await load();
    } catch {
      setError("Failed to submit approval decision.");
    }
  };

  const active = investigations.find((i) => i.id === selectedId) || investigations[0];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Investigation Center</h1>
          <p className="text-sm text-slate-400">
            LangGraph multi-step root-cause analysis with Human-in-the-Loop maintenance plan approval.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowNew((v) => !v)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
        >
          <Plus className="w-4 h-4" />
          New Investigation
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      {showNew && (
        <form
          onSubmit={handleCreate}
          className="bg-slate-900 border border-slate-800 rounded-xl p-5 grid grid-cols-1 md:grid-cols-3 gap-4"
        >
          <select
            value={newMachineId}
            onChange={(e) => setNewMachineId(e.target.value)}
            className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            required
          >
            {machines.map((m) => (
              <option key={m.id} value={m.id}>
                {m.machine_code} — {m.name}
              </option>
            ))}
          </select>
          <input
            value={triggerReason}
            onChange={(e) => setTriggerReason(e.target.value)}
            placeholder="Trigger reason (e.g., Excessive spindle torque & wear)"
            className="md:col-span-2 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            required
          />
          <div className="md:col-span-3 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowNew(false)}
              className="px-4 py-2 rounded-lg bg-slate-800 text-slate-300 text-sm"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-cyan-500 text-slate-950 font-semibold text-sm"
            >
              Run LangGraph Workflow
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="space-y-3">
          {investigations.map((inv) => (
            <button
              key={inv.id}
              type="button"
              onClick={() => setSelectedId(inv.id)}
              className={`w-full text-left p-4 rounded-xl border transition-colors ${
                active?.id === inv.id
                  ? "bg-slate-800/80 border-cyan-500/50"
                  : "bg-slate-900 border-slate-800 hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-mono text-slate-400">INV #{inv.id}</span>
                <StatusBadge value={inv.status} />
              </div>
              <div className="text-sm font-semibold text-white mt-1.5 line-clamp-2">
                {inv.trigger_reason}
              </div>
              <div className="flex items-center justify-between mt-2">
                <span className="text-xs text-slate-400">Machine #{inv.machine_id}</span>
                <StatusBadge value={inv.risk_level} />
              </div>
            </button>
          ))}
          {investigations.length === 0 && (
            <div className="p-6 bg-slate-900 border border-slate-800 rounded-xl text-sm text-slate-400 text-center">
              No investigations yet.
            </div>
          )}
        </div>

        <div className="lg:col-span-2">
          {active ? (
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-800">
                <div>
                  <h2 className="text-lg font-bold text-white">Investigation #{active.id}</h2>
                  <p className="text-sm text-slate-400">{active.trigger_reason}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge value={active.risk_level} />
                  <StatusBadge value={active.status} />
                </div>
              </div>

              {active.limitations && (
                <div className="p-3 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-200 text-xs">
                  <strong>Evidence Limitation:</strong> {active.limitations}
                </div>
              )}

              <div>
                <h3 className="text-xs uppercase tracking-wider text-slate-400 font-semibold mb-2">
                  Investigation Summary
                </h3>
                <p className="text-sm text-slate-200 leading-relaxed">{active.summary}</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-4">
                  <h4 className="text-xs font-semibold text-cyan-400 uppercase mb-2">Observed Facts</h4>
                  <ul className="text-xs text-slate-300 space-y-1.5 list-disc pl-4">
                    {(active.observed_facts || []).map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                </div>
                <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-4">
                  <h4 className="text-xs font-semibold text-amber-400 uppercase mb-2">
                    Possible Root Causes
                  </h4>
                  <ul className="text-xs text-slate-300 space-y-1.5 list-disc pl-4">
                    {(active.possible_causes || []).map((c, i) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {active.maintenance_plan && (
                <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-semibold text-white">
                      Recommended Maintenance Plan (Urgency: {active.maintenance_plan.urgency})
                    </h4>
                    <span className="text-xs text-cyan-400">
                      Confidence: {(active.maintenance_plan.confidence * 100).toFixed(0)}%
                    </span>
                  </div>
                  <div>
                    <div className="text-xs text-slate-400 font-semibold mb-1">Inspection Steps</div>
                    <ul className="text-xs text-slate-300 list-decimal pl-4 space-y-1">
                      {active.maintenance_plan.inspection_steps.map((s, idx) => (
                        <li key={idx}>{s}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <div className="text-xs text-slate-400 font-semibold mb-1">Maintenance Actions</div>
                    <ul className="text-xs text-slate-300 list-disc pl-4 space-y-1">
                      {active.maintenance_plan.maintenance_actions.map((a, idx) => (
                        <li key={idx}>{a}</li>
                      ))}
                    </ul>
                  </div>
                  {active.maintenance_plan.required_tools_parts.length > 0 && (
                    <div>
                      <div className="text-xs text-slate-400 font-semibold mb-1">
                        Document-Backed Tools & Parts
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {active.maintenance_plan.required_tools_parts.map((t, idx) => (
                          <span
                            key={idx}
                            className="px-2 py-0.5 rounded bg-slate-800 text-slate-200 text-xs"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {(active.citations || []).length > 0 && (
                <div>
                  <h4 className="text-xs font-semibold text-slate-400 uppercase mb-2 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5" />
                    Hybrid RAG Citations
                  </h4>
                  <div className="space-y-2">
                    {(active.citations || []).map((c, idx) => (
                      <div key={idx} className="text-xs bg-slate-950 border border-slate-800 rounded p-2.5">
                        <span className="font-semibold text-cyan-300">{c.document_name}</span>
                        {c.page_number ? ` (Page ${c.page_number})` : ""} —{" "}
                        <span className="text-slate-400">{c.excerpt}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {active.status === "awaiting_approval" && (
                <div className="pt-4 border-t border-slate-800 space-y-3">
                  <textarea
                    value={commentMap[active.id] || ""}
                    onChange={(e) => setCommentMap({ ...commentMap, [active.id]: e.target.value })}
                    placeholder="Engineer review comments (optional)..."
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-sm text-white"
                    rows={2}
                  />
                  <div className="flex gap-3">
                    <button
                      type="button"
                      onClick={() => handleDecision(active.id, "approve")}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm"
                    >
                      <Check className="w-4 h-4" />
                      Approve Plan
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDecision(active.id, "reject")}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-rose-300 font-semibold text-sm"
                    >
                      <X className="w-4 h-4" />
                      Reject Plan
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
