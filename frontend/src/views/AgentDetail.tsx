import { useEffect, useState, type ReactNode } from "react";
import { api } from "../lib/api";
import type { Agent, Autonomy, Channel } from "../lib/types";
import { Icon } from "../components/Icon";
import { Avatar, Btn, CHANNELS, StatusDot } from "../components/ui";

const TOOLS = [
  "shell", "file_edit", "file_read", "git", "docker", "http", "web_search",
  "browser", "lint", "sql", "python", "kb_search", "email", "summarize", "chart",
];
const MODELS = ["claude-opus-4", "claude-sonnet-4", "gpt-4o", "llama-3.3-70b"];
const TABS = ["Personality", "Tools", "Memory", "Schedule", "Skills", "Interaction", "Guardrails"];
const AUTONOMY: Autonomy[] = ["autonomous", "supervised", "manual"];

export function AgentDetail({
  agentId,
  onBack,
  onDeleted,
}: {
  agentId: string;
  onBack: () => void;
  onDeleted: () => void;
}) {
  const [agent, setAgent] = useState<Agent | null>(null);
  const [dirty, setDirty] = useState(false);
  const [tab, setTab] = useState("Personality");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    api.getAgent(agentId).then((a) => {
      setAgent(a);
      setDirty(false);
      setSaveError(null);
      setConfirmDelete(false);
    });
  }, [agentId]);

  if (!agent) return <div className="y-loading">Loading…</div>;

  const patch = (p: Partial<Agent>) => {
    setAgent({ ...agent, ...p });
    setDirty(true);
  };
  const save = async () => {
    setSaveError(null);
    try {
      await api.updateAgent(agent);
      setDirty(false);
    } catch (e) {
      // Surface the failure instead of leaving the button silently "Save changes".
      setSaveError(e instanceof Error ? e.message : "Save failed");
    }
  };
  const remove = async () => {
    try {
      await api.deleteAgent(agent.id);
      onDeleted();
    } catch (e) {
      setSaveError(e instanceof Error ? e.message : "Delete failed");
      setConfirmDelete(false);
    }
  };

  return (
    <div>
      <div className="y-crumb">
        <button onClick={onBack}><Icon name="back" size={15} /> Agents</button>
        <span>›</span>
        <span>{agent.name}</span>
      </div>

      <div className="ag-hero">
        <Avatar name={agent.name} color={agent.color} size={56} />
        <div className="ag-hero__id">
          <div className="ag-hero__namerow">
            <input
              className="ag-hero__name"
              value={agent.name}
              onChange={(e) => patch({ name: e.target.value })}
            />
            <StatusDot status={agent.status} />
          </div>
          <input
            className="ag-hero__role"
            value={agent.role}
            onChange={(e) => patch({ role: e.target.value })}
          />
        </div>
        <div className="ag-hero__actions">
          <span className="y-modelchip y-modelchip--accent">{agent.runtime}</span>
          <Btn variant="ghost"><Icon name="play" size={14} /> Run</Btn>
          <Btn variant={dirty ? "accent" : "soft"} onClick={save} disabled={!dirty}>
            {dirty ? "Save changes" : "Saved"}
          </Btn>
          <div className="ag-del">
            <button
              className="ag-del__btn"
              title={`Delete ${agent.name}`}
              onClick={() => setConfirmDelete((v) => !v)}
            >
              <Icon name="trash" size={16} />
            </button>
            {confirmDelete && (
              <div className="ag-del__pop">
                <p>
                  Delete <b>{agent.name}</b>? This removes its config, memory, and
                  schedules.
                </p>
                <div className="ag-del__row">
                  <Btn variant="soft" onClick={() => setConfirmDelete(false)}>Cancel</Btn>
                  <button className="ag-del__confirm" onClick={remove}>Delete agent</button>
                </div>
              </div>
            )}
          </div>
          {saveError && <span className="ag-saveerror">{saveError}</span>}
        </div>
      </div>

      <div className="ag-body">
        <div className="ag-rail">
          {TABS.map((t) => (
            <button key={t} className={`ag-tab ${tab === t ? "is-active" : ""}`} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
          <div className="ag-ministats">
            <Mini label="Tasks" value={String(agent.stats.tasks)} />
            <Mini label="Tokens" value={agent.stats.tokens} />
            <Mini label="Cost" value={`$${agent.stats.cost}`} />
            <Mini label="Success" value={`${agent.stats.success}%`} />
          </div>
        </div>

        <div className="ag-panel">
          {tab === "Personality" && (
            <ConfigCard title="Personality" sub="markdown · SOUL.md">
              <textarea
                className="y-field y-field--area"
                rows={8}
                value={agent.prompt}
                onChange={(e) => patch({ prompt: e.target.value })}
              />
              <div className="ag-label">Model</div>
              <div className="ag-modelgrid">
                {MODELS.map((m) => (
                  <button
                    key={m}
                    className={`ag-modelcard ${agent.model === m ? "is-active" : ""}`}
                    onClick={() => patch({ model: m })}
                  >
                    {m}
                  </button>
                ))}
              </div>
              <div className="ag-label">Channels</div>
              <div className="ag-togglerow">
                {(Object.keys(CHANNELS) as Channel[]).map((c) => {
                  const on = agent.channels.includes(c);
                  return (
                    <button
                      key={c}
                      className={`ag-toggle ${on ? "is-on" : ""}`}
                      onClick={() =>
                        patch({ channels: on ? agent.channels.filter((x) => x !== c) : [...agent.channels, c] })
                      }
                    >
                      <span className="y-chanbadge" style={{ background: CHANNELS[c].color }}>{CHANNELS[c].glyph}</span>
                      {CHANNELS[c].label} {on && <Icon name="check" size={13} />}
                    </button>
                  );
                })}
              </div>
            </ConfigCard>
          )}

          {tab === "Tools" && (
            <ConfigCard title="Tools" sub="executed by the runtime">
              <div className="ag-togglegrid">
                {TOOLS.map((t) => {
                  const on = agent.tools.includes(t);
                  return (
                    <button
                      key={t}
                      className={`ag-toggle ${on ? "is-on" : ""}`}
                      onClick={() =>
                        patch({ tools: on ? agent.tools.filter((x) => x !== t) : [...agent.tools, t] })
                      }
                    >
                      {t} <Icon name={on ? "check" : "plus"} size={13} />
                    </button>
                  );
                })}
              </div>
            </ConfigCard>
          )}

          {tab === "Memory" && (
            <ConfigCard title="Memory" sub="MEMORY.md · persisted facts">
              <ul className="ag-list">
                {agent.memory.map((m, i) => (
                  <li key={i}>
                    <span className="ag-bullet" />
                    {m}
                    <button className="ag-del" onClick={() => patch({ memory: agent.memory.filter((_, j) => j !== i) })}>
                      <Icon name="x" size={13} />
                    </button>
                  </li>
                ))}
              </ul>
              <Btn variant="soft" onClick={() => patch({ memory: [...agent.memory, "New fact"] })}>
                <Icon name="plus" size={13} /> Add fact
              </Btn>
            </ConfigCard>
          )}

          {tab === "Schedule" && (
            <ConfigCard title="Schedule" sub="when the agent wakes">
              <div className="ag-togglerow">
                {(["event", "cron", "interval"] as const).map((m) => (
                  <button
                    key={m}
                    className={`ag-toggle ${agent.schedule.mode === m ? "is-on" : ""}`}
                    onClick={() => patch({ schedule: { ...agent.schedule, mode: m } })}
                  >
                    {m}
                  </button>
                ))}
              </div>
              <input
                className="y-field"
                value={agent.schedule.label}
                onChange={(e) => patch({ schedule: { ...agent.schedule, label: e.target.value } })}
              />
            </ConfigCard>
          )}

          {tab === "Skills" && (
            <ConfigCard title="Skills" sub="multi-step procedures">
              <ul className="ag-list">
                {agent.skills.map((s, i) => (
                  <li key={i}><Icon name="bolt" size={14} /> {s}</li>
                ))}
              </ul>
            </ConfigCard>
          )}

          {tab === "Interaction" && (
            <ConfigCard title="Interaction rules" sub="autonomy vs approval">
              <div className="ag-togglerow">
                {AUTONOMY.map((a) => (
                  <button
                    key={a}
                    className={`ag-toggle ${agent.autonomy === a ? "is-on" : ""}`}
                    onClick={() => patch({ autonomy: a })}
                  >
                    {a}
                  </button>
                ))}
              </div>
            </ConfigCard>
          )}

          {tab === "Guardrails" && (
            <ConfigCard title="Guardrails" sub="cost / rate / blocked">
              <div className="ag-grid2">
                <label className="ag-inp">
                  Cost cap
                  <input
                    className="y-field"
                    type="number"
                    min="0.01"
                    step="0.01"
                    value={agent.guardrails.cost_cap}
                    onChange={(e) => {
                      // Backend requires cost_cap > 0; an empty/NaN field must not
                      // silently send 0 and 422 the whole save. Keep the last valid
                      // value until a positive number is entered.
                      const n = Number(e.target.value);
                      const cost_cap = Number.isFinite(n) && n > 0 ? n : agent.guardrails.cost_cap;
                      patch({ guardrails: { ...agent.guardrails, cost_cap } });
                    }}
                  />
                </label>
                <label className="ag-inp">
                  Rate limit
                  <input
                    className="y-field"
                    value={agent.guardrails.rate_limit}
                    onChange={(e) => patch({ guardrails: { ...agent.guardrails, rate_limit: e.target.value } })}
                  />
                </label>
              </div>
              <div className="ag-label">Blocked actions</div>
              <div className="ag-chips">
                {agent.guardrails.blocked.map((b, i) => (
                  <span key={i} className="y-chip y-chip--bad">
                    {b}
                    <button onClick={() => patch({ guardrails: { ...agent.guardrails, blocked: agent.guardrails.blocked.filter((_, j) => j !== i) } })}>
                      <Icon name="x" size={11} />
                    </button>
                  </span>
                ))}
              </div>
            </ConfigCard>
          )}
        </div>
      </div>
    </div>
  );
}

function ConfigCard({ title, sub, children }: { title: string; sub: string; children: ReactNode }) {
  return (
    <div className="y-card ag-config">
      <div className="ag-config__head">
        <Icon name="gear" size={16} />
        <div>
          <div className="ag-config__title">{title}</div>
          <div className="ag-config__sub">{sub}</div>
        </div>
      </div>
      <div className="ag-config__body">{children}</div>
    </div>
  );
}

function Mini({ label, value }: { label: string; value: string }) {
  return (
    <div className="ag-mini">
      <div className="ag-mini__label">{label}</div>
      <div className="ag-mini__value">{value}</div>
    </div>
  );
}
