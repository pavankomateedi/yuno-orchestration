// view-monitoring.jsx — Live monitoring: feed, inter-agent messages, token/cost.

function FeedRow({ ev, agents }) {
  if (ev.kind === 'msg') {
    const fa = agents.find(a => a.id === ev.from), ta = agents.find(a => a.id === ev.to);
    const tone = ev.tone === 'ok' ? 'ok' : ev.tone === 'bad' ? 'bad' : 'neutral';
    return (
      <div className="y-feed-row y-feed-msg">
        <span className="y-feed-t">{ev.t}</span>
        <div className={`y-feed-card y-feed-${tone}`}>
          <div className="y-feed-route">
            <Avatar agent={fa} size={20} /><b>{fa.name}</b>
            <Icon name="arrowR" size={13} />
            <Avatar agent={ta} size={20} /><b>{ta.name}</b>
            <span className={`y-feed-badge y-feed-badge-${tone}`}>{tone === 'ok' ? 'approved' : tone === 'bad' ? 'feedback' : 'handoff'}</span>
          </div>
          <p>{ev.text}</p>
          <div className="y-feed-cost">{ev.tokens.toLocaleString()} tok · ${ev.cost.toFixed(3)}</div>
        </div>
      </div>
    );
  }
  if (ev.kind === 'channel') {
    const a = agents.find(x => x.id === ev.agent);
    return (
      <div className="y-feed-row y-feed-channel">
        <span className="y-feed-t">{ev.t}</span>
        <div className="y-feed-card y-feed-chan">
          <div className="y-feed-route"><ChannelBadge id={ev.channel} size={18} /><b>inbound → {a.name}</b></div>
          <p>{ev.text}</p>
        </div>
      </div>
    );
  }
  if (ev.kind === 'tool') {
    const a = agents.find(x => x.id === ev.agent);
    return (
      <div className="y-feed-row y-feed-tool">
        <span className="y-feed-t">{ev.t}</span>
        <div className="y-feed-line"><Avatar agent={a} size={18} /><span className="y-feed-toolname">{a.name}</span><code>{ev.text}</code><span className="y-feed-cost">{ev.cost > 0 ? `$${ev.cost.toFixed(3)}` : ''}</span></div>
      </div>
    );
  }
  // status
  const a = agents.find(x => x.id === ev.agent);
  return (
    <div className="y-feed-row y-feed-status">
      <span className="y-feed-t">{ev.t}</span>
      <div className="y-feed-line y-feed-statusline"><StatusDot status="running" size={7} /><span>{ev.text}</span></div>
    </div>
  );
}

function Monitoring() {
  const [live, setLive] = React.useState(true);
  const [feed, setFeed] = React.useState(FEED);
  const [filter, setFilter] = React.useState('all');

  // simulate a live tick that prepends a tool event occasionally
  React.useEffect(() => {
    if (!live) return;
    const samples = [
      { kind: 'tool', agent: 'iris', text: 'web_search → 4 sources', tokens: 800, cost: 0.012 },
      { kind: 'tool', agent: 'atlas', text: 'shell → pnpm build · ok', tokens: 420, cost: 0.005 },
      { kind: 'msg', from: 'atlas', to: 'sentry', tone: 'neutral', text: 'Re-submitted with the empty-file test added.', tokens: 1600, cost: 0.024 },
      { kind: 'tool', agent: 'echo', text: 'kb_search → 3 articles', tokens: 300, cost: 0.004 },
    ];
    let i = 0;
    const id = setInterval(() => {
      const now = new Date();
      const t = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}:${String(now.getSeconds()).padStart(2, '0')}`;
      setFeed(f => [{ ...samples[i % samples.length], t }, ...f].slice(0, 40));
      i++;
    }, 3200);
    return () => clearInterval(id);
  }, [live]);

  const filtered = feed.filter(e => filter === 'all' || (filter === 'msgs' && e.kind === 'msg') || (filter === 'channels' && e.kind === 'channel') || (filter === 'tools' && e.kind === 'tool'));
  const liveAgents = AGENTS.filter(a => a.status === 'running' || a.status === 'needs_approval');

  return (
    <div className="y-view y-monitor">
      <ViewHead title="Live Monitoring" sub="Real-time agent activity, inter-agent messages, and spend.">
        <button className={'y-live' + (live ? ' is-on' : '')} onClick={() => setLive(l => !l)}>
          <span className="y-live-dot" />{live ? 'Live' : 'Paused'}
        </button>
      </ViewHead>

      <div className="y-monitor-grid">
        <div className="y-monitor-main">
          <div className="y-feed-bar">
            <Segmented value={filter} onChange={setFilter} options={[
              { value: 'all', label: 'All activity' }, { value: 'msgs', label: 'Agent messages' },
              { value: 'channels', label: 'Channels' }, { value: 'tools', label: 'Tool calls' },
            ]} />
          </div>
          <div className="y-feed">
            {filtered.map((ev, i) => <FeedRow key={i + ev.t} ev={ev} agents={AGENTS} />)}
          </div>
        </div>

        <aside className="y-monitor-side">
          <Card className="y-mon-card">
            <h4>Tasks in progress</h4>
            <div className="y-task-list">
              {[{ a: 'atlas', t: 'Implement config loader', p: 72 },
                { a: 'iris', t: 'Synthesize cited brief', p: 45 },
                { a: 'echo', t: 'Triage export ticket #88231', p: 90 }].map((x, i) => {
                const ag = AGENTS.find(z => z.id === x.a);
                return (
                  <div key={i} className="y-task">
                    <div className="y-task-h"><Avatar agent={ag} size={20} /><span className="y-task-t">{x.t}</span><b>{x.p}%</b></div>
                    <div className="y-meter y-task-meter"><div className="y-meter-fill" style={{ width: x.p + '%', background: ag.color }} /></div>
                  </div>
                );
              })}
            </div>
          </Card>

          <Card className="y-mon-card">
            <h4>Token & cost · today</h4>
            <div className="y-mon-big">$<span>42.</span>89</div>
            <SparkBars data={COST_SERIES} height={64} />
            <div className="y-mon-split">
              <div><span>Tokens</span><b>9.4M</b></div>
              <div><span>Budget</span><b>$80.00</b></div>
            </div>
          </Card>

          <Card className="y-mon-card">
            <h4>Agents live</h4>
            <div className="y-mon-agents">
              {liveAgents.map(a => (
                <div key={a.id} className="y-mon-agent">
                  <Avatar agent={a} size={26} />
                  <div className="y-mon-agent-id"><b>{a.name}</b><span>{a.role}</span></div>
                  <StatusDot status={a.status} />
                  <span className="y-mon-agent-cost">${a.stats.cost.toFixed(2)}</span>
                </div>
              ))}
            </div>
          </Card>

          <Card className="y-mon-card y-mon-reliability">
            <h4>Message reliability</h4>
            <div className="y-mon-ring"><svg viewBox="0 0 36 36"><circle className="y-ring-bg" cx="18" cy="18" r="15.5" /><circle className="y-ring-fill" cx="18" cy="18" r="15.5" strokeDasharray="97 100" /></svg><b>99.2%</b></div>
            <span className="y-mon-rel-sub">412 delivered · 3 retried · 0 lost</span>
          </Card>
        </aside>
      </div>
    </div>
  );
}

Object.assign(window, { Monitoring });
