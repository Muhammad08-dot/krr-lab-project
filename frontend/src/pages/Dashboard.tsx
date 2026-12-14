import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BookOpenCheck,
  FileSearch,
  FolderClock,
  MessageSquareHeart,
  ShieldCheck,
} from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { useUser } from "../contexts/UserContext";

const CHART_DATA = [
  { name: "Dengue", rules: 4 },
  { name: "TB", rules: 3 },
  { name: "Malaria", rules: 4 },
  { name: "Influenza", rules: 3 },
  { name: "Cholera", rules: 2 },
];

export default function Dashboard() {
  const { records } = useUser();

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="space-y-6"
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase">WHO Fact Sheets</span>
            <BookOpenCheck className="h-4 w-4 text-brand-blue-500" />
          </div>
          <div className="mt-2 font-heading text-2xl font-bold text-slate-800">13 Indexed</div>
          <p className="mt-1 text-xs text-slate-500">100% official who.int links</p>
        </div>

        <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase">KRR Knowledge Graph</span>
            <ShieldCheck className="h-4 w-4 text-brand-green-600" />
          </div>
          <div className="mt-2 font-heading text-2xl font-bold text-slate-800">12 Diseases</div>
          <p className="mt-1 text-xs text-slate-500">4 forward-chaining rules</p>
        </div>

        <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase">Generated Reports</span>
            <FolderClock className="h-4 w-4 text-brand-blue-500" />
          </div>
          <div className="mt-2 font-heading text-2xl font-bold text-slate-800">{records.length}</div>
          <p className="mt-1 text-xs text-slate-500">PDF, DOCX & PPTX ready</p>
        </div>

        <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase">Citation Grounding</span>
            <ShieldCheck className="h-4 w-4 text-brand-green-600" />
          </div>
          <div className="mt-2 font-heading text-2xl font-bold text-brand-green-600">100%</div>
          <p className="mt-1 text-xs text-slate-500">Target ≥ 95% verified</p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Link
          to="/assistant"
          className="group rounded-xl border border-slate-100 bg-white p-6 shadow-sm transition hover:border-brand-blue-100"
        >
          <div className="flex items-center justify-between">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-blue-50 text-brand-blue-600">
              <MessageSquareHeart className="h-5 w-5" />
            </div>
            <ArrowRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-1 group-hover:text-brand-blue-600" />
          </div>
          <h3 className="mt-4 font-heading text-lg font-semibold text-slate-800">
            AI Chat Workspace
          </h3>
          <p className="mt-1 text-sm text-slate-500">
            Chat with the LangGraph Parent Agent to generate WHO-grounded PDF, Word, or PowerPoint reports.
          </p>
        </Link>

        <Link
          to="/analyzer"
          className="group rounded-xl border border-slate-100 bg-white p-6 shadow-sm transition hover:border-brand-green-100"
        >
          <div className="flex items-center justify-between">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-green-50 text-brand-green-600">
              <FileSearch className="h-5 w-5" />
            </div>
            <ArrowRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-1 group-hover:text-brand-green-600" />
          </div>
          <h3 className="mt-4 font-heading text-lg font-semibold text-slate-800">
            Prescription & Note Analyzer
          </h3>
          <p className="mt-1 text-sm text-slate-500">
            Upload a prescription image for dual-pass in-memory extraction and WHO awareness framing.
          </p>
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm lg:col-span-2">
          <h3 className="font-heading text-base font-semibold text-slate-800">
            KRR Symbolic Rule Coverage by Topic
          </h3>
          <div className="mt-4 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={CHART_DATA}>
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="rules" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-100 bg-white p-5 shadow-sm">
          <h3 className="font-heading text-base font-semibold text-slate-800">Recent Activity</h3>
          {records.length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">
              No reports generated yet. Start in the AI Chat Workspace.
            </p>
          ) : (
            <ul className="mt-3 space-y-2.5">
              {records.slice(0, 5).map((r) => (
                <li
                  key={r.id}
                  className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2 text-xs"
                >
                  <span className="truncate font-medium text-slate-700">{r.topic}</span>
                  <span className="ml-2 rounded-full bg-brand-blue-50 px-2 py-0.5 font-semibold uppercase text-brand-blue-700">
                    {r.format}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </motion.div>
  );
}

