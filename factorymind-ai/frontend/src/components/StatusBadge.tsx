import React from "react";

const STATUS_STYLES: Record<string, string> = {
  operational: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  low: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  completed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  approved: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  indexed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  warning: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  medium: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  awaiting_approval: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  pending_approval: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  pending: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  high: "bg-orange-500/15 text-orange-300 border-orange-500/30",
  critical: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  rejected: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  failed: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  under_maintenance: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  modified: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  running: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  offline: "bg-slate-500/20 text-slate-300 border-slate-500/30",
};

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const key = (value || "unknown").toLowerCase();
  const cls = STATUS_STYLES[key] || "bg-slate-700/40 text-slate-300 border-slate-600";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border uppercase tracking-wider ${cls}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
};
