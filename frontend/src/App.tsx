import { useState } from "react";
import { api } from "./lib/api";
import { newAgent } from "./lib/defaults";
import { Icon } from "./components/Icon";
import { Dashboard } from "./views/Dashboard";
import { AgentDetail } from "./views/AgentDetail";
import { WorkflowView } from "./views/WorkflowView";
import { Templates } from "./views/Templates";
import { Monitoring } from "./views/Monitoring";
import { Chat } from "./views/Chat";

export type View = "dashboard" | "workflows" | "templates" | "monitoring" | "chat" | "agent";

const NAV: { view: View; icon: string; label: string }[] = [
  { view: "dashboard", icon: "dashboard", label: "Mission Control" },
  { view: "workflows", icon: "workflow", label: "Workflows" },
  { view: "templates", icon: "template", label: "Templates" },
  { view: "monitoring", icon: "monitor", label: "Monitoring" },
  { view: "chat", icon: "chat", label: "Channel Chat" },
];

export default function App() {
  const [view, setView] = useState<View>("dashboard");
  const [agentId, setAgentId] = useState<string | null>(null);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  // Bumped after a create/delete so the Dashboard re-fetches its roster.
  const [rosterVersion, setRosterVersion] = useState(0);

  const openAgent = (id: string) => {
    setAgentId(id);
    setView("agent");
  };

  // Create a blank-but-valid agent, then drop straight into its config screen.
  const createAgent = async () => {
    const created = await api.createAgent(newAgent());
    setRosterVersion((v) => v + 1);
    openAgent(created.id);
  };

  // After a delete, return to the roster and refresh it.
  const afterDelete = () => {
    setRosterVersion((v) => v + 1);
    setAgentId(null);
    setView("dashboard");
  };

  return (
    <div className="y-root" data-theme={theme} data-density="comfortable">
      <aside className="y-sidebar">
        <button className="y-brand" onClick={() => setView("dashboard")} title="Mission Control">
          <span className="y-brand__mark">Y</span>
          <span className="y-wordmark">Yuno</span>
        </button>
        <nav className="y-nav">
          {NAV.map((item) => (
            <button
              key={item.view}
              className={`y-nav__item ${view === item.view ? "is-active" : ""}`}
              onClick={() => setView(item.view)}
            >
              <Icon name={item.icon} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="y-sidebar__foot">
          <button
            className="y-nav__item"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            <Icon name="sun" />
            <span>{theme === "dark" ? "Light" : "Dark"} theme</span>
          </button>
          <div className="y-user">
            <span className="y-avatar y-avatar--user">PK</span>
            <div>
              <div className="y-user__name">Pavan</div>
              <div className="y-user__role">Operator</div>
            </div>
          </div>
        </div>
      </aside>

      <main className="y-main">
        {view === "dashboard" && (
          <Dashboard
            key={rosterVersion}
            onOpenAgent={openAgent}
            onGoWorkflows={() => setView("workflows")}
            onCreateAgent={createAgent}
          />
        )}
        {view === "agent" && agentId && (
          <AgentDetail
            agentId={agentId}
            onBack={() => setView("dashboard")}
            onDeleted={afterDelete}
          />
        )}
        {view === "workflows" && <WorkflowView />}
        {view === "templates" && <Templates onUse={() => setView("workflows")} />}
        {view === "monitoring" && <Monitoring />}
        {view === "chat" && <Chat />}
      </main>
    </div>
  );
}
