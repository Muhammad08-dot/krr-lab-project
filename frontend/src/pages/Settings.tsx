import { useState } from "react";
import { Check } from "lucide-react";
import { useUser } from "../contexts/UserContext";
import type { OutputFormat } from "../types";

export default function Settings() {
  const { profile, updateProfile } = useUser();
  const [name, setName] = useState(profile.name);
  const [role, setRole] = useState(profile.role);
  const [preferredFormat, setPreferredFormat] = useState<"auto" | OutputFormat>(
    profile.preferredFormat
  );
  const [saved, setSaved] = useState(false);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    updateProfile({ name: name.trim(), role, preferredFormat });
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  }

  return (
    <div className="mx-auto max-w-xl rounded-xl border border-slate-100 bg-white p-6 shadow-sm">
      <h3 className="font-heading text-lg font-semibold text-slate-800">Profile & Preferences</h3>
      <p className="mt-1 text-sm text-slate-500">
        Customize your display name and default report export format.
      </p>

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700">Display Name</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Ayesha / Student"
            className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm outline-none focus:border-brand-blue-500 focus:bg-white"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700">Role</label>
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm outline-none focus:border-brand-blue-500 focus:bg-white"
          >
            <option>Student / Researcher</option>
            <option>Teacher / Health Educator</option>
            <option>General User</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700">Default Output Format</label>
          <select
            value={preferredFormat}
            onChange={(e) => setPreferredFormat(e.target.value as "auto" | OutputFormat)}
            className="mt-1.5 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm outline-none focus:border-brand-blue-500 focus:bg-white"
          >
            <option value="auto">Auto</option>
            <option value="pdf">PDF</option>
            <option value="docx">Word (DOCX)</option>
            <option value="pptx">PowerPoint (PPTX)</option>
          </select>
        </div>

        <div className="flex items-center gap-3 pt-2">
          <button
            type="submit"
            className="rounded-xl bg-brand-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-blue-500"
          >
            Save Preferences
          </button>
          {saved && (
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-green-600">
              <Check className="h-4 w-4" /> Saved
            </span>
          )}
        </div>
      </form>
    </div>
  );
}

