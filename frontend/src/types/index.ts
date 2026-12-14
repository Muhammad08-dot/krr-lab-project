export type OutputFormat = "pdf" | "docx" | "pptx";

export interface RuleTraceItem {
  rule_id: string;
  rule_name: string;
  condition: string;
  conclusion: string;
  matched_entities: string[];
}

export interface ChatResponse {
  reply: string;
  needs_clarification: boolean;
  clarification_question?: string | null;
  is_emergency: boolean;
  report_id?: string | null;
  download_url?: string | null;
  references: string[];
  reasoning_trace: RuleTraceItem[];
  logs: string[];
}

export interface PrescriptionAnalysis {
  filename: string;
  mode: string;
  pass_1_extract: string;
  pass_2_verify: string;
  confidence: "HIGH" | "MEDIUM" | "LOW" | string;
  disclaimer: string;
  message: string;
}

export interface ReportRecord {
  id: string;
  topic: string;
  format: string;
  reportId: string;
  downloadUrl?: string | null;
  referencesCount: number;
  rulesFiredCount: number;
  createdAt: string;
  status: "Verified" | "Draft";
}

export interface UserProfile {
  name: string;
  role: string;
  preferredFormat: "auto" | OutputFormat;
}

