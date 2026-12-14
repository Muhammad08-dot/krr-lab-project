import { Link } from "react-router-dom";
import { Menu, UserCheck, AlertCircle } from "lucide-react";
import { useUser } from "../../contexts/UserContext";

interface HeaderProps {
  onMenuClick: () => void;
}

export default function Header({ onMenuClick }: HeaderProps) {
  const { profile } = useUser();

  const today = new Date().toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });

  return (
    <header className="sticky top-0 z-30 border-b border-slate-100/80 bg-white/80 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onMenuClick}
            className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div>
            <h2 className="font-heading text-sm font-semibold text-slate-800 sm:text-base">
              {profile.name ? `Welcome back, ${profile.name}` : "Carely Workspace"}
            </h2>
            <p className="text-xs text-slate-500">{today} • Informational only, not medical advice</p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <Link
            to="/settings"
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition ${
              profile.name
                ? "border border-brand-green-100 bg-brand-green-50 text-brand-green-600"
                : "border border-amber-200 bg-amber-50 text-amber-700"
            }`}
          >
            {profile.name ? (
              <>
                <UserCheck className="h-3.5 w-3.5" />
                <span>{profile.name}</span>
              </>
            ) : (
              <>
                <AlertCircle className="h-3.5 w-3.5" />
                <span>Complete Profile</span>
              </>
            )}
          </Link>
        </div>
      </div>
    </header>
  );
}

