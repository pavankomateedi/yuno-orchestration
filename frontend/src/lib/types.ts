// Mirrors the backend domain JSON (FastAPI serializes with field aliases, so
// graph/message edges use `from`). Kept hand-written and small.

export type AgentStatus = "running" | "idle" | "paused" | "error" | "needs_approval";
export type Autonomy = "autonomous" | "supervised" | "manual";
export type Channel = "whatsapp" | "telegram" | "slack";
export type Tone = "ok" | "bad" | "neutral";
export type NodeKind = "trigger" | "agent" | "condition" | "output";

export interface Guardrails {
  cost_cap: number;
  rate_limit: string;
  blocked: string[];
}
export interface Schedule {
  mode: "event" | "cron" | "interval";
  label: string;
}
export interface AgentStats {
  tasks: number;
  tokens: string;
  cost: number;
  success: number;
}
export interface Agent {
  id: string;
  name: string;
  role: string;
  status: AgentStatus;
  color: string;
  model: string;
  prompt: string;
  tools: string[];
  channels: Channel[];
  runtime: string;
  skills: string[];
  memory: string[];
  schedule: Schedule;
  autonomy: Autonomy;
  guardrails: Guardrails;
  stats: AgentStats;
}
export interface WorkflowNode {
  id: string;
  kind: NodeKind;
  label?: string | null;
  agent?: string | null;
  x: number;
  y: number;
}
export interface WorkflowEdge {
  from: string;
  to: string;
  label?: string | null;
  tone: Tone;
  loop: boolean;
}
export interface Workflow {
  id: string;
  name: string;
  status: string;
  runs: number;
  desc: string;
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
}
export interface Template {
  id: string;
  name: string;
  tag: string;
  agents: number;
  steps: number;
  accent: string;
  desc: string;
}
export interface Message {
  run_id: string;
  seq: number;
  from: string;
  to: string;
  text: string;
  tone: Tone;
  tokens: number;
  cost: number;
  loop: boolean;
}
export interface FeedEvent {
  t: string;
  kind: "msg" | "tool" | "channel" | "status";
  agent?: string | null;
  from?: string | null;
  to?: string | null;
  channel?: Channel | null;
  text: string;
  tone: Tone;
  tokens: number;
  cost: number;
}
export interface RunResult {
  run_id: string;
  workflow_id: string;
  status: "completed" | "needs_approval" | "blocked" | "failed";
  terminal?: string | null;
  loop_count: number;
  steps: number;
  total_tokens: number;
  total_cost: number;
  trail: Message[];
  feed: FeedEvent[];
  error?: string | null;
  halted_at?: string | null;
}
export interface RunSummary {
  run_id: string;
  workflow_id: string;
  status: string;
  terminal?: string | null;
  loop_count: number;
  steps: number;
  total_tokens: number;
  total_cost: number;
  error?: string | null;
  started_at: string;
}
export interface ChannelReply {
  status: "replied" | "escalated";
  text: string;
  agent_id: string;
  channel: Channel;
}
