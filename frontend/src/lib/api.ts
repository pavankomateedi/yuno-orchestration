// Typed client for the Yuno backend. All endpoints live under /api.
//
// - dev: Vite serves the SPA on :5173, the API runs on :8000 → cross-origin,
//   so we point at the local server (overridable with VITE_API).
// - prod: CloudFront serves the SPA and proxies /api/* (incl. the WebSocket) to
//   the ALB → same-origin, so API_ORIGIN is "" and requests are relative.
import type {
  Agent,
  ChannelReply,
  Message,
  RunSummary,
  Template,
  Workflow,
} from "./types";

const DEV_ORIGIN = "http://127.0.0.1:8000";

// Same-origin in a production build; the local server in dev. VITE_API overrides both.
export const API_ORIGIN: string =
  import.meta.env.VITE_API ?? (import.meta.env.PROD ? "" : DEV_ORIGIN);

export const API_BASE = `${API_ORIGIN}/api`;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${detail}`);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export const api = {
  listAgents: () => request<Agent[]>("/agents"),
  getAgent: (id: string) => request<Agent>(`/agents/${id}`),
  createAgent: (a: Agent) => request<Agent>("/agents", { method: "POST", body: JSON.stringify(a) }),
  updateAgent: (a: Agent) =>
    request<Agent>(`/agents/${a.id}`, { method: "PUT", body: JSON.stringify(a) }),
  deleteAgent: (id: string) => request<void>(`/agents/${id}`, { method: "DELETE" }),

  listWorkflows: () => request<Workflow[]>("/workflows"),
  getWorkflow: (id: string) => request<Workflow>(`/workflows/${id}`),
  // Runs are async: POST returns {run_id, status:"running"} immediately; the run
  // executes in the background. Poll getRun + fetch getRunMessages for the trail.
  runWorkflow: (id: string, trigger: string) =>
    request<{ run_id: string; status: string }>(`/workflows/${id}/run`, {
      method: "POST",
      body: JSON.stringify({ trigger }),
    }),
  getRun: (runId: string) => request<RunSummary>(`/runs/${runId}`),
  getRunMessages: (runId: string) => request<Message[]>(`/runs/${runId}/messages`),
  // Continue a durable (LangGraph) run from its last checkpoint after a stall/crash.
  resumeRun: (runId: string) =>
    request<{ run_id: string; status: string }>(`/runs/${runId}/resume`, { method: "POST" }),

  listTemplates: () => request<Template[]>("/templates"),
  listRuns: () => request<RunSummary[]>("/runs"),

  channelBindings: () => request<Record<string, string | null>>("/channels"),
  sendInbound: (channel: string, sender: string, text: string) =>
    request<ChannelReply>("/channels/inbound", {
      method: "POST",
      body: JSON.stringify({ channel, sender, text }),
    }),
};
