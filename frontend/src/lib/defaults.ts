// A blank-but-valid Agent for the "New agent" flow. Mirrors the backend's domain
// invariants (non-empty name/role/prompt, a known model, cost_cap > 0) so the
// POST never 422s — the user then edits it in Agent Detail.
import type { Agent } from "./types";

export function newAgent(): Agent {
  const id = `agent-${(crypto.randomUUID?.() ?? String(Date.now())).slice(0, 8)}`;
  return {
    id,
    name: "New Agent",
    role: "Assistant",
    status: "idle",
    color: "#b6f24a",
    model: "claude-sonnet-4",
    prompt: "You are a helpful agent. Describe your role, scope, and boundaries here.",
    tools: [],
    channels: [],
    runtime: "OpenClaw",
    skills: [],
    memory: [],
    schedule: { mode: "event", label: "On workflow trigger" },
    autonomy: "supervised",
    guardrails: { cost_cap: 5.0, rate_limit: "60 / min", blocked: [] },
    stats: { tasks: 0, tokens: "0", cost: 0, success: 0 },
  };
}
