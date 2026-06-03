// view-dashboard.jsx — Agent fleet overview + roster.

function StatCard({ label, value, sub, accent, spark }) {
  return (
    <Card className="y-stat">
      <div className="y-stat-label">{label}</div>
      <div className="y-stat-value" style={accent ? { color: 'var(--accent)' } : null}>{value}</div>
      {spark ? spark : <div className="y-stat-sub">{sub}</div>}
    </Card>
  );
}

function AgentCard({ agent, onOpen }) {
  return (
    <Card hover className="y-agentcard" onClick={() => onOpen(agent.id)}>
      <div className="y-agentcard-top">
        <Avatar agent={agent} size={42} />
        <div className="y-agentcard-id">
          <div className="y-agentcard-name">{agent.name}</div>
          <div className="y-agentcard-role">{agent.role}</div>
        </div>
        <StatusDot status={agent.status} />
      </div>

      <div className="y-agentcard-prompt">{agent.prompt}</div>

      <div className="y-agentcard-tools">
        {agent.tools.slice(0, 4).map(t => (
          <span key={t} className="y-tool-chip" title={TOOL_LIB[t].label}>
            <em>{TOOL_LIB[t].glyph}</em>{TOOL_LIB[t].label}
          </span>
        ))}
        {agent.tools.length > 4 && <span className="y-tool-chip y-tool-more">+{agent.tools.length - 4}</span>}
      </div>

      <div className="y-agentcard-foot">
        <span className="y-model-chip">{(MODELS.find(m => m.id === agent.model) || {}).label}</span>
        <div className="y-agentcard-chans">
          {agent.channels.map(c => <ChannelBadge key={c} id={c} size={18} />)}
          {agent.channels.length === 0 && <span className="y-agentcard-internal">internal</span>}
        </div>
      </div>
    </Card>
  );
}

function Dashboard({ onOpenAgent, onNav }) {
  const [q, setQ] = React.useState('');
  const [filter, setFilter] = React.useState('all');

  const running = AGENTS.filter(a => a.status === 'running').length;
  const totalCost = AGENTS.reduce((s, a) => s + a.stats.cost, 0);
  const filtered = AGENTS.filter(a => {
    if (filter === 'running' && a.status !== 'running') return false;
    if (filter === 'channels' && a.channels.length === 0) return false;
    if (filter === 'attention' && !['needs_approval', 'error', 'paused'].includes(a.status)) return false;
    if (q && !(`${a.name} ${a.role} ${a.prompt}`.toLowerCase().includes(q.toLowerCase()))) return false;
    return true;
  });

  return (
    <div className="y-view">
      <ViewHead title="Mission Control" sub="Your agent fleet at a glance — status, spend, and live activity.">
        <Btn variant="ghost" icon="workflow" onClick={() => onNav('workflows')}>Workflows</Btn>
        <Btn variant="accent" icon="plus" onClick={() => onOpenAgent('atlas')}>New agent</Btn>
      </ViewHead>

      <div className="y-stat-row">
        <StatCard label="Active agents" value={`${running} / ${AGENTS.length}`} sub="2 awaiting approval" accent />
        <StatCard label="Tasks today" value="63" sub="+18% vs. yesterday" />
        <StatCard label="Spend today" value={`$${totalCost.toFixed(2)}`} sub="of $80.00 budget" />
        <StatCard label="Msg reliability" value="99.2%" sub="inter-agent delivery"
          spark={<SparkBars data={COST_SERIES} height={40} />} />
      </div>

      <div className="y-roster-bar">
        <div className="y-search">
          <Icon name="search" size={15} />
          <input value={q} onChange={e => setQ(e.target.value)} placeholder="Search agents, roles, prompts…" />
        </div>
        <Segmented value={filter} onChange={setFilter} options={[
          { value: 'all', label: 'All' },
          { value: 'running', label: 'Running' },
          { value: 'channels', label: 'On channels' },
          { value: 'attention', label: 'Needs attention' },
        ]} />
      </div>

      <div className="y-agent-grid">
        {filtered.map(a => <AgentCard key={a.id} agent={a} onOpen={onOpenAgent} />)}
        <button className="y-agentcard y-agentcard-new" onClick={() => onOpenAgent('atlas')}>
          <Icon name="plus" size={22} />
          <span>Create agent</span>
          <em>Start from blank or a template</em>
        </button>
      </div>
    </div>
  );
}

Object.assign(window, { Dashboard });
