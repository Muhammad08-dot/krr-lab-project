import React, { createContext, useContext, useState } from "react";
import type { ReportRecord, UserProfile } from "../types";

interface UserContextValue {
  profile: UserProfile;
  updateProfile: (next: UserProfile) => void;
  records: ReportRecord[];
  addRecord: (rec: ReportRecord) => void;
}

const DEFAULT_PROFILE: UserProfile = {
  name: "",
  role: "Student / Researcher",
  preferredFormat: "auto",
};

const UserContext = createContext<UserContextValue | undefined>(undefined);

export function UserProvider({ children }: { children: React.ReactNode }) {
  const [profile, setProfile] = useState<UserProfile>(() => {
    const saved = localStorage.getItem("who_user_profile");
    return saved ? (JSON.parse(saved) as UserProfile) : DEFAULT_PROFILE;
  });

  const [records, setRecords] = useState<ReportRecord[]>(() => {
    const saved = localStorage.getItem("who_report_records");
    return saved ? (JSON.parse(saved) as ReportRecord[]) : [];
  });

  function updateProfile(next: UserProfile) {
    setProfile(next);
    localStorage.setItem("who_user_profile", JSON.stringify(next));
  }

  function addRecord(rec: ReportRecord) {
    setRecords((prev) => {
      const updated = [rec, ...prev].slice(0, 25);
      localStorage.setItem("who_report_records", JSON.stringify(updated));
      return updated;
    });
  }

  return (
    <UserContext.Provider value={{ profile, updateProfile, records, addRecord }}>
      {children}
    </UserContext.Provider>
  );
}

export function useUser() {
  const ctx = useContext(UserContext);
  if (!ctx) throw new Error("useUser must be used inside UserProvider");
  return ctx;
}

