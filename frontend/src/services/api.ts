import axios from "axios";
import type { ChatResponse, OutputFormat, PrescriptionAnalysis } from "../types";

export const api = axios.create({
  baseURL: "/api",
});

export async function checkHealth(): Promise<{ status: string; version: string }> {
  const { data } = await api.get("/health");
  return data;
}

export async function sendChatMessage(
  message: string,
  sessionId: string,
  format?: OutputFormat | null
): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>("/chat", {
    message,
    session_id: sessionId,
    format: format ?? null,
  });
  return data;
}

export async function sendClarification(
  sessionId: string,
  answer: string,
  format?: OutputFormat | null
): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>("/clarify", {
    session_id: sessionId,
    answer,
    format: format ?? null,
  });
  return data;
}

export async function analyzePrescription(file: File): Promise<PrescriptionAnalysis> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await api.post<PrescriptionAnalysis>("/upload-prescription", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

