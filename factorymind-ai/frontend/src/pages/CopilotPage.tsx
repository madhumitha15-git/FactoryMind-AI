import React, { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { Bot, Send, Wrench } from "lucide-react";
import { copilotApi, machineApi } from "../services/api";
import type { Conversation, ConversationMessage, Machine } from "../types";

export const CopilotPage: React.FC = () => {
  const [machines, setMachines] = useState<Machine[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [selectedMachineId, setSelectedMachineId] = useState<string>("");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const loadInit = async () => {
    try {
      const [mRes, cRes] = await Promise.all([machineApi.list(), copilotApi.conversations()]);
      setMachines(mRes.items);
      setConversations(cRes);
    } catch {
      setError("Failed to load Copilot workspace.");
    }
  };

  useEffect(() => {
    loadInit();
  }, []);

  const openConversation = async (id: number) => {
    setActiveConvId(id);
    try {
      const detail = await copilotApi.conversationDetail(id);
      setMessages(detail.messages);
    } catch {
      setError("Unable to load conversation messages.");
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    setSending(true);
    setError("");
    try {
      const res = await copilotApi.chat(
        input.trim(),
        selectedMachineId ? Number(selectedMachineId) : null,
        activeConvId
      );
      setActiveConvId(res.conversation_id);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setInput("");
      const cRes = await copilotApi.conversations();
      setConversations(cRes);
    } catch {
      setError("Copilot request failed.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">AI Maintenance Copilot</h1>
          <p className="text-sm text-slate-400">
            Tool-calling reliability assistant grounded in PostgreSQL telemetry, ML SHAP, and Hybrid RAG.
          </p>
        </div>
        <select
          value={selectedMachineId}
          onChange={(e) => setSelectedMachineId(e.target.value)}
          className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
        >
          <option value="">All / No Specific Machine</option>
          {machines.map((m) => (
            <option key={m.id} value={m.id}>
              {m.machine_code} — {m.name}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-5 h-[620px]">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-3 flex flex-col">
          <button
            type="button"
            onClick={() => {
              setActiveConvId(null);
              setMessages([]);
            }}
            className="w-full py-2 mb-3 rounded-lg bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 text-xs font-semibold"
          >
            + New Conversation
          </button>
          <div className="flex-1 overflow-y-auto space-y-1.5">
            {conversations.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => openConversation(c.id)}
                className={`w-full text-left px-3 py-2 rounded-lg text-xs truncate ${
                  activeConvId === c.id
                    ? "bg-slate-800 text-white"
                    : "text-slate-400 hover:bg-slate-800/50"
                }`}
              >
                {c.title}
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-3 bg-slate-900 border border-slate-800 rounded-xl flex flex-col overflow-hidden">
          <div className="flex-1 p-5 overflow-y-auto space-y-4">
            {messages.length === 0 && (
              <div className="text-center text-slate-400 text-sm py-16">
                <Bot className="w-10 h-10 text-cyan-400 mx-auto mb-3" />
                Ask about machine risk, SHAP drivers, torque manuals, or maintenance history.
              </div>
            )}
            {messages.map((m) => (
              <div
                key={m.id}
                className={`p-4 rounded-xl text-sm ${
                  m.role === "user"
                    ? "bg-cyan-500/15 border border-cyan-500/30 ml-12 text-white"
                    : "bg-slate-950 border border-slate-800 mr-8 text-slate-200"
                }`}
              >
                <div className="prose prose-invert prose-sm max-w-none">
                  <ReactMarkdown>{m.content}</ReactMarkdown>
                </div>
                {m.tool_calls && m.tool_calls.length > 0 && (
                  <div className="mt-3 pt-2 border-t border-slate-800 flex flex-wrap gap-1.5">
                    {m.tool_calls.map((tc, idx) => (
                      <span
                        key={idx}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-slate-800 text-[11px] text-cyan-300"
                      >
                        <Wrench className="w-3 h-3" />
                        {tc.tool}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form onSubmit={handleSend} className="p-4 border-t border-slate-800 flex gap-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="e.g., Why is this machine showing high failure risk and what should a technician inspect first?"
              className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm text-white focus:outline-none focus:border-cyan-500"
            />
            <button
              type="submit"
              disabled={sending}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 text-slate-950 font-semibold text-sm"
            >
              <Send className="w-4 h-4" />
              {sending ? "Thinking..." : "Send"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
