import React, { useEffect, useState } from "react";
import { BookOpen, Search, Trash2, Upload } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { knowledgeApi } from "../services/api";
import type { KnowledgeDocument, KnowledgeSearchResponse } from "../types";

export const KnowledgeBasePage: React.FC = () => {
  const [docs, setDocs] = useState<KnowledgeDocument[]>([]);
  const [title, setTitle] = useState("");
  const [machineType, setMachineType] = useState("M");
  const [file, setFile] = useState<File | null>(null);
  const [query, setQuery] = useState("");
  const [searchResult, setSearchResult] = useState<KnowledgeSearchResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const res = await knowledgeApi.list();
      setDocs(res.items);
    } catch {
      setError("Unable to load knowledge documents.");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !title.trim()) return;
    setBusy(true);
    setError("");
    try {
      await knowledgeApi.upload(title.trim(), file, undefined, machineType);
      setTitle("");
      setFile(null);
      await load();
    } catch {
      setError("Document upload & indexing failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    try {
      const res = await knowledgeApi.search(query.trim());
      setSearchResult(res);
    } catch {
      setError("Hybrid RAG search failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await knowledgeApi.remove(id);
      await load();
    } catch {
      setError("Unable to delete document.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Hybrid RAG Knowledge Base</h1>
        <p className="text-sm text-slate-400">
          Upload PDF, DOCX, TXT, or Markdown manuals indexed across Qdrant + BM25 with Reciprocal Rank Fusion.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleUpload}
          className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Upload className="w-4 h-4 text-cyan-400" />
            Upload Maintenance Manual / SOP
          </h2>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Document title (e.g., CNC Spindle Torque Manual)"
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            required
          />
          <div className="grid grid-cols-2 gap-3">
            <select
              value={machineType}
              onChange={(e) => setMachineType(e.target.value)}
              className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            >
              <option value="L">Machine Type L</option>
              <option value="M">Machine Type M</option>
              <option value="H">Machine Type H</option>
            </select>
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="text-xs text-slate-300 file:mr-2 file:py-1.5 file:px-3 file:rounded file:border-0 file:bg-slate-800 file:text-cyan-300"
              required
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm"
          >
            {busy ? "Indexing..." : "Upload & Index"}
          </button>
        </form>

        <form
          onSubmit={handleSearch}
          className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Search className="w-4 h-4 text-cyan-400" />
            Hybrid RAG Evidence Query
          </h2>
          <div className="flex gap-2">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask about torque thresholds, heat dissipation SOP, tool wear..."
              className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              required
            />
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm"
            >
              Search
            </button>
          </div>

          {searchResult && (
            <div className="space-y-3 pt-2 border-t border-slate-800 text-xs">
              <div className="text-slate-200 whitespace-pre-wrap leading-relaxed">
                {searchResult.answer}
              </div>
              {searchResult.citations.length > 0 && (
                <div className="space-y-1.5">
                  <div className="text-slate-400 font-semibold uppercase">Citations</div>
                  {searchResult.citations.map((c, idx) => (
                    <div key={idx} className="p-2 rounded bg-slate-950 border border-slate-800">
                      <span className="text-cyan-300 font-semibold">{c.document_name}</span>
                      {c.page_number ? ` (p.${c.page_number})` : ""} — {c.excerpt}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </form>
      </div>

      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-x-auto">
        <div className="px-5 py-3 border-b border-slate-800 flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-cyan-400" />
          <h2 className="text-sm font-semibold text-white">Indexed Technical Documents</h2>
        </div>
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-800/60 text-xs uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Title</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Machine Type</th>
              <th className="px-4 py-3">Chunks</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Delete</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {docs.map((d) => (
              <tr key={d.id}>
                <td className="px-4 py-3">
                  <div className="font-medium text-white">{d.title}</div>
                  <div className="text-xs text-slate-400">{d.filename}</div>
                </td>
                <td className="px-4 py-3 uppercase text-xs text-slate-300">{d.file_type}</td>
                <td className="px-4 py-3 text-slate-300">{d.machine_type || "All"}</td>
                <td className="px-4 py-3 text-slate-200">{d.chunk_count}</td>
                <td className="px-4 py-3">
                  <StatusBadge value={d.indexing_status} />
                </td>
                <td className="px-4 py-3 text-right">
                  <button
                    type="button"
                    onClick={() => handleDelete(d.id)}
                    className="p-1.5 text-slate-400 hover:text-rose-400"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
