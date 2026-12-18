import React, { useEffect, useState } from "react";
import { Cpu, Shield, User as UserIcon } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { authApi, modelsApi } from "../services/api";
import type { MLModelVersion } from "../types";

export const SettingsPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [models, setModels] = useState<MLModelVersion[]>([]);
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    setFullName(user?.full_name || "");
    modelsApi.list().then(setModels).catch(() => {});
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    await authApi.updateMe(fullName);
    await refreshUser();
    setSavedMsg("Profile updated.");
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Platform Settings & ML Registry</h1>
        <p className="text-sm text-slate-400">
          Manage your user profile, inspect RBAC role permissions, and review trained ML model versions.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleSave}
          className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <UserIcon className="w-4 h-4 text-cyan-400" />
            User Profile
          </h2>
          {savedMsg && <div className="text-xs text-emerald-400">{savedMsg}</div>}
          <div>
            <label className="block text-xs text-slate-400 mb-1">Full Name</label>
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Email</label>
            <input
              value={user?.email || ""}
              disabled
              className="w-full bg-slate-950/50 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-400"
            />
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-300">
            <Shield className="w-4 h-4 text-cyan-400" />
            <span>Active Role:</span>
            <span className="font-semibold text-cyan-300 uppercase">{user?.role}</span>
          </div>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-cyan-500 text-slate-950 font-semibold text-sm"
          >
            Save Profile
          </button>
        </form>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-cyan-400" />
            Registered ML Model Versions
          </h2>
          <div className="space-y-3">
            {models.map((m) => (
              <div key={m.id} className="p-3.5 rounded-lg bg-slate-950 border border-slate-800 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-white">{m.model_name}</span>
                  <span className="text-xs font-mono text-cyan-400">{m.version}</span>
                </div>
                <div className="text-xs text-slate-400">
                  Algorithm: <span className="text-slate-200">{m.algorithm}</span> · Type:{" "}
                  <span className="text-slate-200">{m.model_type}</span>
                </div>
                <pre className="text-[11px] text-slate-300 bg-slate-900 p-2 rounded overflow-x-auto">
                  {JSON.stringify(m.metrics, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
