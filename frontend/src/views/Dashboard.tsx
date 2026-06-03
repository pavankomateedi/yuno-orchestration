import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import type { Agent } from "../lib/types";
import { Icon } from "../components/Icon";
import { Avatar, Btn, ChannelBadge, ModelChip, StatusDot } from "../components/ui";

type Filter = "all" | "running" | "channels" | "attention";

export function Dashboard({
  onOpenAgent,
  onGoWorkflows,
  onCreateAgent,
}: {
  onOpenAgent: (id: string) => void;
  onGoWorkflows: () => void;
  onCreateAgent: () => void;
}) {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [pendingDelete, setPendingDelete] = useState<Agent | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const confirmDelete = async () => {
    if (!pendingDelete) return;
    const id = pendingDelete.id;
    try {
      await api.deleteAgent(id);
      setAgents((prev) => prev.filter((a) => a.id !== id)); // optimistic removal
      setPendingDelete(null);
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : "Delete failed");
    }
  };

  useEffect(() => {
    api.listAgents().then(setAgents).catch(console.error);
  }, []);

  const shown = useMemo(() => {
    const needle = q.toLowerCase();
    return agents.filter((a) => {
      const matchesQ =
        !needle ||
        `${a.name} ${a.role} ${a.prompt}`.toLowerCase().includes(needle);
      const matchesFilter =
        filter === "all" ||
        (filter === "running" && a.status === "running") ||
        (filter === "channels" && a.channels.length > 0) ||
        (filter === "attention" && (a.status === "error" || a.status === "needs_approval"));
      return matchesQ && matchesFilter;
    });
  }, [agents, q, filter]);

  const active = agents.filter((a) => a.status === "running").length;
  const spend = agents.reduce((s, a) => s + a.stats.cost, 0);
  const tasks = agents.reduce((s, a) => s + a.stats.tasks, 0);

  return (
    <div>
      <header className="y-viewhead">
        <div>
          <h1>Mission Control</h1>
          <p className="y-sub">Your agent fleet at a glance — status, spend, and quick access.</p>
        </div>
        <div className="y-viewhead__actions">
          <Btn variant="ghost" onClick={onGoWorkflows}>Workflows</Btn>
          <Btn variant="accent" onClick={onCreateAgent}><Icon name="plus" size={15} /> New agent</Btn>
        </div>
      </header>

      <div className="y-statrow">
        <Stat label="Active agents" value={`${active}/${agents.length}`} accent />
        <Stat label="Tasks today" value={String(tasks)} />
        <Stat label="Spend today" value={`$${spend.toFixed(2)}`} sub="of $80 budget" />
        <Stat label="Msg reliability" value="99.2%" sub="412 delivered · 0 lost" />
      </div>

      <div className="y-rosterbar">
        <div className="y-search">
          <Icon name="search" size={16} />
          <input
            placeholder="Search agents, roles, prompts…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <div className="y-seg">
          {(["all", "running", "channels", "attention"] as Filter[]).map((f) => (
            <button
              key={f}
              className={`y-seg__item ${filter === f ? "is-active" : ""}`}
              onClick={() => setFilter(f)}
            >
              {f === "all" ? "All" : f === "channels" ? "On channels" : f === "attention" ? "Needs attention" : "Running"}
            </button>
          ))}
        </div>
      </div>

      <div className="ag-grid">
        {shown.map((a) => (
          <div
            key={a.id}
            className="ag-card"
            role="button"
            tabIndex={0}
            onClick={() => onOpenAgent(a.id)}
            onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onOpenAgent(a.id)}
          >
            <button
              className="ag-card__del"
              title={`Delete ${a.name}`}
              onClick={(e) => {
                e.stopPropagation();
                setPendingDelete(a);
              }}
            >
              <Icon name="trash" size={15} />
            </button>
            <div className="ag-card__top">
              <Avatar name={a.name} color={a.color} />
              <div className="ag-card__id">
                <div className="ag-card__name">{a.name}</div>
                <div className="ag-card__role">{a.role}</div>
              </div>
              <StatusDot status={a.status} />
            </div>
            <p className="ag-card__prompt">{a.prompt}</p>
            <div className="ag-card__tools">
              {a.tools.slice(0, 4).map((t) => (
                <span key={t} className="y-chip">{t}</span>
              ))}
              {a.tools.length > 4 && <span className="y-chip">+{a.tools.length - 4}</span>}
            </div>
            <div className="ag-card__foot">
              <ModelChip model={a.model} />
              <div className="ag-card__chans">
                {a.channels.length === 0 ? (
                  <span className="y-faint">internal</span>
                ) : (
                  a.channels.map((c) => <ChannelBadge key={c} channel={c} />)
                )}
              </div>
            </div>
          </div>
        ))}
        <button className="ag-card ag-card--create" onClick={onCreateAgent}>
          <Icon name="plus" size={22} />
          <span>Create agent</span>
        </button>
      </div>

      {pendingDelete && (
        <div className="ag-modal" onClick={() => setPendingDelete(null)}>
          <div className="ag-modal__box" onClick={(e) => e.stopPropagation()}>
            <div className="ag-modal__title">Delete {pendingDelete.name}?</div>
            <p className="ag-modal__body">
              This permanently removes its config, memory, schedules, and channel
              connections. This can't be undone.
            </p>
            {deleteError && <div className="ag-saveerror">{deleteError}</div>}
            <div className="ag-modal__actions">
              <Btn variant="soft" onClick={() => setPendingDelete(null)}>Cancel</Btn>
              <button className="ag-del__confirm" onClick={confirmDelete}>Delete agent</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: boolean }) {
  return (
    <div className="y-stat">
      <div className="y-stat__label">{label}</div>
      <div className={`y-stat__value ${accent ? "y-stat__value--accent" : ""}`}>{value}</div>
      {sub && <div className="y-stat__sub">{sub}</div>}
    </div>
  );
}
