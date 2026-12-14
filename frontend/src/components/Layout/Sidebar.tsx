import { NavLink } from "react-router-dom";
import {
  Activity,
  FileSearch,
  FolderClock,
  LayoutDashboard,
  MessageSquareHeart,
  Settings,
  ShieldPlus,
  X,
} from "lucide-react";

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/assistant", label: "AI Chat Workspace", icon: MessageSquareHeart },
  { to: "/analyzer", label: "Upload & Analyzer", icon: FileSearch },
  { to: "/records", label: "Report Records", icon: FolderClock },
  { to: "/settings", label: "Profile & Settings", icon: Settings },
];

export default function Sidebar({ open, onClose }: SidebarProps) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/30 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 start-0 z-50 flex w-72 flex-col justify-between border-e border-slate-100 bg-white p-5 transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full rtl:translate-x-full lg:rtl:translate-x-0"
        }`}
      >
        <div>
          <div className="mb-8 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-blue-50 text-brand-blue-500">
                <ShieldPlus className="h-5 w-5" />
              </div>
              <div>
                <div className="font-heading text-base font-bold text-slate-800">
                  Carely
                </div>
                <div className="text-[10px] font-semibold uppercase tracking-widest text-brand-green-600">
                  Multi-Agent KRR
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 lg:hidden"
              aria-label="Close sidebar"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <nav className="space-y-1.5">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={onClose}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? "border border-brand-blue-100/50 bg-brand-blue-50 text-brand-blue-700 shadow-sm"
                      : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="rounded-xl border border-slate-100 bg-slate-50/80 p-3.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
            <Activity className="h-4 w-4 text-brand-green-600" />
            <span>System Active</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            LangGraph + CrewAI + WHO KRR
          </p>
        </div>
      </aside>
    </>
  );
}

