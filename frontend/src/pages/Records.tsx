import { useState } from "react";
import { Download, Search, ShieldCheck } from "lucide-react";
import { useUser } from "../contexts/UserContext";

export default function Records() {
  const { records } = useUser();
  const [search, setSearch] = useState("");

  const filtered = records.filter((r) =>
    r.topic.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 rounded-xl border border-slate-100 bg-white p-5 shadow-sm sm:flex-row sm:items-center">
        <div>
          <h3 className="font-heading text-lg font-semibold text-slate-800">Report Records</h3>
          <p className="text-xs text-slate-500">
            Session history of WHO-grounded reports (no personal medical records stored).
          </p>
        </div>
        <div className="relative">
          <Search className="absolute start-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by topic..."
            className="rounded-xl border border-slate-200 bg-slate-50 py-2 ps-9 pe-3 text-sm outline-none focus:border-brand-blue-500 focus:bg-white"
          />
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          No matching report records found. Generate one from the AI Chat Workspace.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((rec) => (
            <div key={rec.id} className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
              <div className="flex items-start justify-between gap-2">
                <h4 className="font-heading text-sm font-semibold text-slate-800">{rec.topic}</h4>
                <span className="inline-flex items-center gap-1 rounded-full bg-brand-green-50 px-2.5 py-0.5 text-[11px] font-semibold text-brand-green-600">
                  <ShieldCheck className="h-3 w-3" />
                  {rec.status}
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-500">
                ID: {rec.reportId} • {rec.referencesCount} WHO sources • {rec.rulesFiredCount} KRR rules
              </p>
              {rec.downloadUrl && (
                <a
                  href={rec.downloadUrl}
                  download
                  className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-brand-blue-50 px-3 py-1.5 text-xs font-semibold text-brand-blue-700 hover:bg-brand-blue-100"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download ({rec.format.toUpperCase()})
                </a>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

