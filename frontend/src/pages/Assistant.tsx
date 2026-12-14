import { useState } from "react";
import { AlertTriangle, Download, Loader2, Send, Sparkles } from "lucide-react";
import { sendChatMessage, sendClarification } from "../services/api";
import { useUser } from "../contexts/UserContext";
import type { ChatResponse, OutputFormat } from "../types";

interface Bubble {
  role: "user" | "assistant";
  content: string;
  data?: ChatResponse;
}

const EXAMPLES = [
  "Make a Word report on dengue: symptoms, prevention, and statistics.",
  "report about fever",
  "Prepare a PowerPoint on tuberculosis prevention for students",
];

export default function Assistant() {
  const { profile, addRecord } = useUser();
  const [sessionId] = useState(() => `sess-${Math.random().toString(36).slice(2, 8)}`);
  const [messages, setMessages] = useState<Bubble[]>([]);
  const [input, setInput] = useState("");
  const [format, setFormat] = useState<"auto" | OutputFormat>(profile.preferredFormat);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [awaitingClarify, setAwaitingClarify] = useState(false);

  async function handleSend(textOverride?: string) {
    const text = (textOverride ?? input).trim();
    if (!text || loading) return;
    if (!textOverride) setInput("");
    setError(null);
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setLoading(true);

    try {
      const fmt = format === "auto" ? null : format;
      const res = awaitingClarify
        ? await sendClarification(sessionId, text, fmt)
        : await sendChatMessage(text, sessionId, fmt);

      setAwaitingClarify(res.needs_clarification);
      setMessages((prev) => [...prev, { role: "assistant", content: res.reply, data: res }]);

      if (res.report_id && res.download_url) {
        addRecord({
          id: res.report_id,
          topic: text,
          format: format === "auto" ? "report" : format,
          reportId: res.report_id,
          downloadUrl: res.download_url,
          referencesCount: res.references.length,
          rulesFiredCount: res.reasoning_trace.length,
          createdAt: new Date().toISOString(),
          status: "Verified",
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach backend API.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex h-[calc(100vh-10rem)] flex-col rounded-xl border border-slate-100 bg-white shadow-sm">
      {error && (
        <div className="flex items-center gap-2 border-b border-red-100 bg-red-50 px-4 py-2.5 text-xs font-medium text-red-700">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error} — Ensure FastAPI is running on port 8000.</span>
        </div>
      )}

      <div className="flex-1 space-y-4 overflow-y-auto p-5">
        {messages.length === 0 ? (
          <div className="mx-auto max-w-xl py-8 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-brand-blue-50 text-brand-blue-600">
              <Sparkles className="h-6 w-6" />
            </div>
            <h3 className="mt-4 font-heading text-lg font-semibold text-slate-800">
              Start a WHO-Grounded Health Report
            </h3>
            <p className="mt-1 text-sm text-slate-500">
              Ask a health question or choose an example below to trigger LangGraph + CrewAI + KRR.
            </p>
            <div className="mt-5 grid gap-2.5 text-start">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => handleSend(ex)}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm font-medium text-slate-700 transition hover:border-brand-blue-500 hover:bg-brand-blue-50/50"
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap ${
                  m.role === "user"
                    ? "bg-brand-blue-600 text-white"
                    : m.data?.is_emergency
                    ? "border border-red-300 bg-red-50 text-red-900"
                    : m.data?.needs_clarification
                    ? "border-s-4 border-amber-500 bg-amber-50 text-slate-800"
                    : "border border-slate-100 bg-slate-50 text-slate-800"
                }`}
              >
                {m.data?.is_emergency && (
                  <div className="mb-1 text-xs font-bold uppercase text-red-700">
                    Emergency Priority Notice
                  </div>
                )}
                {m.content}

                {m.data?.download_url && (
                  <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-200/70 pt-2.5">
                    <a
                      href={m.data.download_url}
                      download
                      className="inline-flex items-center gap-1.5 rounded-lg bg-brand-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-blue-500"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download Report ({m.data.report_id})
                    </a>
                    <span className="rounded-full bg-brand-green-50 px-2.5 py-1 text-[11px] font-semibold text-brand-green-600">
                      {m.data.references.length} WHO sources • {m.data.reasoning_trace.length} KRR rules
                    </span>
                  </div>
                )}
              </div>
            </div>
          ))
        )}

        {loading && (
          <div className="inline-flex items-center gap-2 rounded-xl border border-slate-100 bg-slate-50 px-4 py-2.5 text-xs font-medium text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin text-brand-blue-500" />
            <span>Running Parent Agent → WHO RAG → KRR Reasoning…</span>
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSend();
        }}
        className="border-t border-slate-100 p-3.5"
      >
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              awaitingClarify
                ? "Reply to clarification (e.g. fever, pdf)..."
                : "Type a health topic or symptoms..."
            }
            className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm outline-none focus:border-brand-blue-500 focus:bg-white"
          />
          <select
            value={format}
            onChange={(e) => setFormat(e.target.value as "auto" | OutputFormat)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700"
          >
            <option value="auto">Format: Auto</option>
            <option value="pdf">PDF</option>
            <option value="docx">Word (DOCX)</option>
            <option value="pptx">PowerPoint (PPTX)</option>
          </select>
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-brand-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-blue-500 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            <span>{awaitingClarify ? "Clarify" : "Send"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}

