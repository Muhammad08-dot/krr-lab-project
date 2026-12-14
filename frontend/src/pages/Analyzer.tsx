import { useState } from "react";
import { CheckCircle2, FileUp, Loader2, ShieldAlert } from "lucide-react";
import { analyzePrescription } from "../services/api";
import type { PrescriptionAnalysis } from "../types";

export default function Analyzer() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PrescriptionAnalysis | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleFile(selected: File) {
    setFile(selected);
    setLoading(true);
    setError(null);
    try {
      const data = await analyzePrescription(selected);
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-100 bg-white p-6 shadow-sm">
        <h3 className="font-heading text-lg font-semibold text-slate-800">
          Dual-Pass Prescription & Note Analyzer
        </h3>
        <p className="mt-1 text-sm text-slate-500">
          Images are processed strictly in-memory (Pass 1 Extract → Pass 2 Verify) and never saved to disk.
        </p>

        <label
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const dropped = e.dataTransfer.files?.[0];
            if (dropped) handleFile(dropped);
          }}
          className="mt-5 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50/70 p-10 text-center transition hover:border-brand-blue-500 hover:bg-brand-blue-50/30"
        >
          <FileUp className="h-8 w-8 text-brand-blue-500" />
          <span className="mt-3 text-sm font-semibold text-slate-700">
            {file ? file.name : "Click or drag & drop a prescription image"}
          </span>
          <span className="mt-1 text-xs text-slate-500">PNG, JPG supported</span>
          <input
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleFile(f);
            }}
          />
        </label>
      </div>

      {loading && (
        <div className="flex items-center gap-2 rounded-xl border border-slate-100 bg-white p-5 text-sm text-slate-600 shadow-sm">
          <Loader2 className="h-5 w-5 animate-spin text-brand-blue-500" />
          <span>Running Dual-Pass Vision Analyzer…</span>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {result && (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <h4 className="font-heading text-sm font-semibold text-slate-800">Pass 1: Extraction</h4>
              <span className="rounded-full bg-brand-blue-50 px-2.5 py-0.5 text-xs font-semibold text-brand-blue-700">
                {result.mode}
              </span>
            </div>
            <p className="mt-3 text-sm text-slate-600">{result.pass_1_extract}</p>
          </div>

          <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <h4 className="font-heading text-sm font-semibold text-slate-800">Pass 2: Verification</h4>
              <span className="inline-flex items-center gap-1 rounded-full bg-brand-green-50 px-2.5 py-0.5 text-xs font-semibold text-brand-green-600">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {result.confidence}
              </span>
            </div>
            <p className="mt-3 text-sm text-slate-600">{result.pass_2_verify}</p>
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 md:col-span-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <span>{result.disclaimer}</span>
          </div>
        </div>
      )}
    </div>
  );
}

