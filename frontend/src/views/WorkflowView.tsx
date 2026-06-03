import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { Message, RunSummary, Workflow } from "../lib/types";
import { Icon } from "../components/Icon";
import { Btn, Pill } from "../components/ui";

export function WorkflowView() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [selected, setSelected] = useState<string>("");
  const [running, setRunning] = useState(false);
  const [summary, setSummary] = useState<RunSummary | null>(null);
  const [trail, setTrail] = useState<Message[]>([]);
  const [lastRunId, setLastRunId] = useState<string>("");

  useEffect(() => {
    api.listWorkflows().then((w) => {
      setWorkflows(w);
      if (w.length) setSelected(w[0].id);
    });
  }, []);

  const wf = workflows.find((w) => w.id === selected);

  // Poll a run until it leaves "running", then load its persisted trail.
  const pollUntilDone = async (run_id: string) => {
    const deadline = Date.now() + 120_000;
    while (Date.now() < deadline) {
      const s = await api.getRun(run_id);
      if (s && s.status !== "running") {
        setSummary(s);
        setTrail(await api.getRunMessages(run_id));
        return;
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
    setSummary({ ...emptySummary(run_id, wf?.id ?? ""), status: "failed", error: "timed out" });
  };

  // Async run: POST returns a run_id immediately, then we poll for completion.
  const run = async () => {
    if (!wf) return;
    setRunning(true);
    setSummary(null);
    setTrail([]);
    setLastRunId("");
    try {
      const { run_id } = await api.runWorkflow(wf.id, "Manual run from builder");
      setLastRunId(run_id);
      await pollUntilDone(run_id);
    } catch (e) {
      setSummary({ ...emptySummary("", wf.id), status: "failed", error: String(e) });
    } finally {
      setRunning(false);
    }
  };

  // Continue a durable run from its last checkpoint (LangGraph engine only).
  const resume = async () => {
    if (!lastRunId) return;
    setRunning(true);
    try {
      await api.resumeRun(lastRunId);
      await pollUntilDone(lastRunId);
    } catch (e) {
      setSummary((prev) => ({ ...(prev ?? emptySummary(lastRunId, wf?.id ?? "")),
        status: "failed", error: String(e) }));
    } finally {
      setRunning(false);
    }
  };

  return (
    <div>
      <header className="y-viewhead">
        <div>
          <h1>Workflow Builder</h1>
          <p className="y-sub">Compose agents into a runnable graph with conditions and feedback loops.</p>
        </div>
        <div className="y-seg">
          {workflows.map((w) => (
            <button key={w.id} className={`y-seg__item ${selected === w.id ? "is-active" : ""}`} onClick={() => setSelected(w.id)}>
              {w.name}
            </button>
          ))}
        </div>
      </header>

      {wf && (
        <>
          <div className="wf-meta">
            <Pill tone={wf.status === "active" ? "ok" : "neutral"}>{wf.status}</Pill>
            <span className="y-mono">{wf.runs} runs</span>
            <span className="y-sub">{wf.desc}</span>
            <div className="wf-meta__actions">
              <Btn variant="accent" onClick={run} disabled={running}>
                {running ? "Running…" : <><Icon name="play" size={14} /> Test run</>}
              </Btn>
            </div>
          </div>

          <div className="wf-pipeline">
            {wf.nodes.map((n, i) => {
              const out = wf.edges.filter((e) => e.from === n.id);
              return (
                <div key={n.id} className="wf-stage-wrap">
                  <div className={`wf-stage wf-stage--${n.kind}`}>
                    <span className="wf-stage__num">{String(i + 1).padStart(2, "0")}</span>
                    <span className="wf-stage__kind">{n.kind}</span>
                    <span className="wf-stage__label">{n.label ?? n.agent}</span>
                  </div>
                  <div className="wf-conns">
                    {out.map((e, j) => (
                      <span key={j} className={`wf-conn wf-conn--${e.tone}`}>
                        {e.loop ? "↺ " : "→ "}
                        {e.label ?? e.to}
                      </span>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
          <p className="y-hint">
            Numbered stages run top-to-bottom; <span className="wf-conn--bad">↺ red</span> connectors are
            feedback loops (e.g. a rejected diff routes back to the coder). The graph is data — edit nodes/edges to reshape it.
          </p>

          {summary && (
            <RunPanel
              summary={summary}
              trail={trail}
              onResume={lastRunId ? resume : undefined}
              resuming={running}
            />
          )}
        </>
      )}
    </div>
  );
}

function emptySummary(runId: string, workflowId: string): RunSummary {
  return {
    run_id: runId, workflow_id: workflowId, status: "running",
    loop_count: 0, steps: 0, total_tokens: 0, total_cost: 0, started_at: "",
  };
}

function RunPanel({
  summary,
  trail,
  onResume,
  resuming,
}: {
  summary: RunSummary;
  trail: Message[];
  onResume?: () => void;
  resuming?: boolean;
}) {
  const toneClass =
    summary.status === "completed" ? "ok" : summary.status === "needs_approval" ? "neutral" : "bad";
  // A stalled/crashed durable run can be continued from its last checkpoint.
  const canResume =
    !!onResume && (summary.status === "failed" || summary.status === "needs_approval");
  return (
    <div className="y-card wf-runpanel">
      <div className="wf-runpanel__head">
        <Pill tone={toneClass as "ok" | "bad" | "neutral"}>{summary.status}</Pill>
        {summary.terminal && <span>→ {summary.terminal}</span>}
        <span className="y-mono">
          {summary.loop_count} loop(s) · {trail.length} msgs · ${summary.total_cost.toFixed(3)}
        </span>
        {summary.error && <span className="wf-err">{summary.error}</span>}
        {canResume && (
          <Btn variant="accent" onClick={onResume} disabled={resuming}>
            {resuming ? "Resuming…" : <><Icon name="play" size={14} /> Resume</>}
          </Btn>
        )}
      </div>
      <div className="wf-trail">
        {trail.map((m, i) => (
          <div key={i} className={`wf-msg wf-msg--${m.tone}`}>
            <span className="y-mono wf-msg__route">{m.from} → {m.to}{m.loop ? " ↺" : ""}</span>
            <span className="wf-msg__text">{m.text}</span>
            <span className="y-mono wf-msg__cost">{m.tokens} tok · ${m.cost.toFixed(3)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
