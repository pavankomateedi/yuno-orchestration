import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useFeed } from "../lib/useFeed";
import type { FeedEvent, RunSummary, Workflow } from "../lib/types";
import { Btn } from "../components/ui";

type FeedFilter = "all" | "msg" | "channel" | "tool";

export function Monitoring() {
  const [live, setLive] = useState(true);
  const [filter, setFilter] = useState<FeedFilter>("all");
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const events = useFeed(live);

  const refresh = () => api.listRuns().then(setRuns);
  useEffect(() => {
    refresh();
    api.listWorkflows().then(setWorkflows);
  }, []);

  const trigger = async () => {
    const wf = workflows[0];
    if (wf) {
      await api.runWorkflow(wf.id, "Monitoring trigger");
      refresh();
    }
  };

  const shown = events.filter((e) => filter === "all" || e.kind === filter);
  const spend = runs.reduce((s, r) => s + r.total_cost, 0);

  return (
    <div>
      <header className="y-viewhead">
        <div>
          <h1>Live Monitoring</h1>
          <p className="y-sub">What every agent is doing, what they say to each other, and cost.</p>
        </div>
        <div className="y-viewhead__actions">
          <Btn variant="soft" onClick={trigger}>Trigger a run</Btn>
          <button className={`mon-live ${live ? "is-live" : ""}`} onClick={() => setLive(!live)}>
            <span className="mon-live__dot" /> {live ? "Live" : "Paused"}
          </button>
        </div>
      </header>

      <div className="mon-grid">
        <div>
          <div className="y-seg mon-filter">
            {(["all", "msg", "channel", "tool"] as FeedFilter[]).map((f) => (
              <button key={f} className={`y-seg__item ${filter === f ? "is-active" : ""}`} onClick={() => setFilter(f)}>
                {f === "all" ? "All activity" : f === "msg" ? "Agent messages" : f === "channel" ? "Channels" : "Tool calls"}
              </button>
            ))}
          </div>
          <div className="mon-feed">
            {shown.length === 0 && <div className="y-empty">No events yet — trigger a run to see the live feed.</div>}
            {shown.map((e) => <FeedRow key={e.seq} event={e} />)}
          </div>
        </div>

        <div className="mon-side">
          <div className="y-card mon-card">
            <div className="mon-card__title">Token & cost · today</div>
            <div className="mon-bigmetric">${spend.toFixed(2)}</div>
            <div className="y-sub">{runs.length} runs recorded</div>
          </div>
          <div className="y-card mon-card">
            <div className="mon-card__title">Recent runs</div>
            {runs.slice(-6).reverse().map((r) => (
              <div key={r.run_id} className="mon-runrow">
                <span className={`y-pill mon-pill--${r.status}`}>{r.status}</span>
                <span className="mon-runrow__wf">{r.workflow_id}</span>
                <span className="y-mono">${r.total_cost.toFixed(3)}</span>
              </div>
            ))}
            {runs.length === 0 && <div className="y-sub">No runs yet.</div>}
          </div>
        </div>
      </div>
    </div>
  );
}

function FeedRow({ event }: { event: FeedEvent }) {
  if (event.kind === "msg") {
    return (
      <div className={`mon-row mon-row--msg mon-row--${event.tone}`}>
        <span className="y-mono mon-row__t">{event.t}</span>
        <div>
          <div className="mon-row__route">{event.from} → {event.to}</div>
          <div className="mon-row__text">{event.text}</div>
          <div className="y-mono mon-row__cost">{event.tokens} tok · ${event.cost.toFixed(3)}</div>
        </div>
      </div>
    );
  }
  if (event.kind === "channel") {
    return (
      <div className="mon-row mon-row--channel">
        <span className="y-mono mon-row__t">{event.t}</span>
        <div><b>{event.channel}</b> · {event.agent}: {event.text}</div>
      </div>
    );
  }
  if (event.kind === "tool") {
    return (
      <div className="mon-row mon-row--tool">
        <span className="y-mono mon-row__t">{event.t}</span>
        <div>{event.agent} <code className="y-mono">{event.text}</code></div>
      </div>
    );
  }
  return (
    <div className="mon-row mon-row--status">
      <span className="y-mono mon-row__t">{event.t}</span>
      <div className="y-sub">{event.text}</div>
    </div>
  );
}
