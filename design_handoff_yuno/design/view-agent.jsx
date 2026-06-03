// view-agent.jsx — Agent detail & configuration editor.

function Field({ label, hint, children }) {
  return (
    <div className="y-field">
      <label>{label}{hint && <em>{hint}</em>}</label>
      {children}
    </div>
  );
}

function ConfigCard({ icon, title, sub, children, action }) {
  return (
    <Card className="y-cfg">
      <div className="y-cfg-head">
        <span className="y-cfg-ic"><Icon name={icon} size={16} /></span>
        <div><h3>{title}</h3>{sub && <p>{sub}</p>}</div>
        {action}
      </div>
      <div className="y-cfg-body">{children}</div>
    </Card>
  );
}

function ToggleChip({ on, glyph, label, onClick }) {
  return (
    <button className={'y-togchip' + (on ? ' is-on' : '')} onClick={onClick}>
      <em>{glyph}</em>{label}
      <span className="y-togchip-state">{on ? <Icon name="check" size={13} /> : <Icon name="plus" size={13} />}</span>
    </button>
  );
}

function AgentDetail({ agentId, onBack }) {
  const base = AGENTS.find(a => a.id === agentId) || AGENTS[0];
  const [a, setA] = React.useState(base);
  const [tab, setTab] = React.useState('personality');
  const [dirty, setDirty] = React.useState(false);
  const [confirmDel, setConfirmDel] = React.useState(false);
  React.useEffect(() => { setA(AGENTS.find(x => x.id === agentId) || AGENTS[0]); setDirty(false); setTab('personality'); setConfirmDel(false); }, [agentId]);
  const up = (patch) => { setA(p => ({ ...p, ...patch })); setDirty(true); };

  const TABS = [
    { id: 'personality', label: 'Personality', icon: 'agents' },
    { id: 'tools', label: 'Tools', icon: 'tools' },
    { id: 'memory', label: 'Memory', icon: 'memory' },
    { id: 'schedule', label: 'Schedule', icon: 'clock' },
    { id: 'skills', label: 'Skills', icon: 'zap' },
    { id: 'rules', label: 'Interaction rules', icon: 'branch' },
    { id: 'guardrails', label: 'Guardrails', icon: 'shield' },
  ];

  const toggleTool = (t) => up({ tools: a.tools.includes(t) ? a.tools.filter(x => x !== t) : [...a.tools, t] });
  const toggleChan = (c) => up({ channels: a.channels.includes(c) ? a.channels.filter(x => x !== c) : [...a.channels, c] });

  return (
    <div className="y-view y-agentdetail">
      <div className="y-crumb">
        <button onClick={onBack}>Agents</button>
        <Icon name="chevR" size={14} />
        <span>{a.name}</span>
      </div>

      <div className="y-detail-hero">
        <Avatar agent={a} size={56} />
        <div className="y-detail-id">
          <div className="y-detail-namerow">
            <input className="y-inline-name" size={Math.max(4, a.name.length)} value={a.name} onChange={e => up({ name: e.target.value })} />
            <StatusPill status={a.status} />
          </div>
          <input className="y-inline-role" size={Math.max(6, a.role.length)} value={a.role} onChange={e => up({ role: e.target.value })} />
        </div>
        <div className="y-detail-actions">
          <span className="y-runtime-tag"><Icon name="cpu" size={13} />{a.runtime}</span>
          <Btn variant="ghost" icon="play">Run</Btn>
          <Btn variant={dirty ? 'accent' : 'soft'} icon="check">{dirty ? 'Save changes' : 'Saved'}</Btn>
          <div className="y-del-wrap">
            <button className="y-icon-btn" title="Delete agent" onClick={() => setConfirmDel(v => !v)}><Icon name="trash" size={16} /></button>
            {confirmDel && (
              <div className="y-del-pop">
                <p>Delete <b>{a.name}</b>? This removes its config, memory, and schedules.</p>
                <div className="y-del-pop-actions">
                  <Btn variant="soft" size="sm" onClick={() => setConfirmDel(false)}>Cancel</Btn>
                  <button className="y-btn y-btn-sm y-btn-danger" onClick={onBack}><Icon name="trash" size={13} />Delete agent</button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="y-detail-grid">
        <nav className="y-detail-tabs">
          {TABS.map(t => (
            <button key={t.id} className={'y-detail-tab' + (tab === t.id ? ' is-on' : '')} onClick={() => setTab(t.id)}>
              <Icon name={t.icon} size={16} /><span>{t.label}</span>
            </button>
          ))}
          <div className="y-detail-mini">
            <div><span>Tasks</span><b>{a.stats.tasks}</b></div>
            <div><span>Tokens</span><b>{a.stats.tokens}</b></div>
            <div><span>Cost</span><b>${a.stats.cost.toFixed(2)}</b></div>
            <div><span>Success</span><b>{a.stats.success}%</b></div>
          </div>
        </nav>

        <div className="y-detail-panel">
          {tab === 'personality' && (
            <ConfigCard icon="agents" title="Personality & model" sub="The system prompt defines voice, scope, and boundaries.">
              <Field label="System prompt" hint="markdown · SOUL.md">
                <textarea className="y-textarea" rows={7} value={a.prompt} onChange={e => up({ prompt: e.target.value })} />
              </Field>
              <Field label="Model">
                <div className="y-model-pick">
                  {MODELS.map(m => (
                    <button key={m.id} className={'y-model-opt' + (a.model === m.id ? ' is-on' : '')} onClick={() => up({ model: m.id })}>
                      <span className="y-model-name">{m.label}</span>
                      <span className={`y-model-cls y-model-${m.cls}`}>{m.cls}</span>
                    </button>
                  ))}
                </div>
              </Field>
              <Field label="Communication channels" hint="external messaging">
                <div className="y-chan-pick">
                  {Object.keys(CHANNELS).map(c => (
                    <button key={c} className={'y-chan-opt' + (a.channels.includes(c) ? ' is-on' : '')} onClick={() => toggleChan(c)}>
                      <ChannelBadge id={c} size={20} /><span>{CHANNELS[c].label}</span>
                      {a.channels.includes(c) && <Icon name="check" size={14} />}
                    </button>
                  ))}
                </div>
              </Field>
            </ConfigCard>
          )}

          {tab === 'tools' && (
            <ConfigCard icon="tools" title="Tool access" sub={`${a.tools.length} of ${Object.keys(TOOL_LIB).length} tools enabled. The runtime actually executes these.`}>
              <div className="y-tool-grid">
                {Object.entries(TOOL_LIB).map(([id, t]) => (
                  <ToggleChip key={id} on={a.tools.includes(id)} glyph={t.glyph} label={t.label} onClick={() => toggleTool(id)} />
                ))}
              </div>
            </ConfigCard>
          )}

          {tab === 'memory' && (
            <ConfigCard icon="memory" title="Persistent memory" sub="Facts the agent retains across sessions (MEMORY.md)." action={<Btn variant="soft" size="sm" icon="plus">Add fact</Btn>}>
              <ul className="y-memlist">
                {a.memory.map((m, i) => (
                  <li key={i}><span className="y-mem-bullet" /><span className="y-mem-text">{m}</span><button className="y-mem-x"><Icon name="x" size={13} /></button></li>
                ))}
              </ul>
              <div className="y-mem-meta">Last consolidated 2h ago · 3 facts · ~120 tokens</div>
            </ConfigCard>
          )}

          {tab === 'schedule' && (
            <ConfigCard icon="clock" title="Schedule" sub="When the agent wakes to do work.">
              <div className="y-sched-modes">
                {[{ id: 'event', t: 'Event-driven', d: 'Wakes on a message or trigger' },
                  { id: 'cron', t: 'Cron', d: 'Fixed times (e.g. daily 07:00)' },
                  { id: 'interval', t: 'Interval', d: 'Every N minutes' }].map(s => (
                  <button key={s.id} className={'y-sched-opt' + (a.schedule.mode === s.id ? ' is-on' : '')}
                    onClick={() => up({ schedule: { ...a.schedule, mode: s.id } })}>
                    <b>{s.t}</b><span>{s.d}</span>
                  </button>
                ))}
              </div>
              {a.schedule.mode === 'cron' && (
                <Field label="Cron expression" hint="min hour dom mon dow">
                  <input className="y-input y-mono" defaultValue="0 7 * * *" />
                </Field>
              )}
              {a.schedule.mode === 'interval' && (
                <Field label="Run every"><input className="y-input" defaultValue="15 minutes" /></Field>
              )}
              <div className="y-sched-next"><Icon name="clock" size={14} />Next wake · <b>{a.schedule.label}</b></div>
            </ConfigCard>
          )}

          {tab === 'skills' && (
            <ConfigCard icon="zap" title="Skills" sub="Reusable step-by-step procedures combining tools." action={<Btn variant="soft" size="sm" icon="plus">New skill</Btn>}>
              <div className="y-skill-list">
                {a.skills.map((s, i) => (
                  <div key={i} className="y-skill">
                    <span className="y-skill-ic"><Icon name="zap" size={15} /></span>
                    <div className="y-skill-body"><b>{s}</b><span>{2 + (i % 3)} steps · uses {a.tools.slice(0, 2).map(t => TOOL_LIB[t].label).join(', ')}</span></div>
                    <Icon name="chevR" size={15} />
                  </div>
                ))}
              </div>
            </ConfigCard>
          )}

          {tab === 'rules' && (
            <ConfigCard icon="branch" title="Interaction rules" sub="What the agent can do alone vs. what needs a human.">
              <div className="y-autonomy">
                {[{ id: 'autonomous', t: 'Autonomous', d: 'Acts without asking' },
                  { id: 'supervised', t: 'Supervised', d: 'Sensitive actions need approval' },
                  { id: 'manual', t: 'Manual', d: 'Every action needs approval' }].map(o => (
                  <button key={o.id} className={'y-aut-opt' + (a.autonomy === o.id ? ' is-on' : '')} onClick={() => up({ autonomy: o.id })}>
                    <span className="y-aut-radio" /><div><b>{o.t}</b><span>{o.d}</span></div>
                  </button>
                ))}
              </div>
              <div className="y-rule-rows">
                {[['Send messages to other agents', true], ['Call external tools', true], ['Message a human on a channel', a.channels.length > 0], ['Deploy to production', false]].map(([r, on], i) => (
                  <div key={i} className="y-rule-row"><span>{r}</span><Switch on={on} onChange={() => {}} /></div>
                ))}
              </div>
            </ConfigCard>
          )}

          {tab === 'guardrails' && (
            <ConfigCard icon="shield" title="Guardrails" sub="Hard limits the runtime enforces.">
              <div className="y-guard-row">
                <Field label="Cost cap" hint="per day"><div className="y-input-affix"><span>$</span><input className="y-input" defaultValue={a.guardrails.costCap} /></div></Field>
                <Field label="Rate limit"><input className="y-input" defaultValue={a.guardrails.rateLimit} /></Field>
              </div>
              <Field label="Blocked actions" hint="never executed">
                <div className="y-block-list">
                  {a.guardrails.blocked.map((b, i) => <span key={i} className="y-block-chip"><Icon name="x" size={12} />{b}</span>)}
                  <button className="y-block-add"><Icon name="plus" size={12} />Add</button>
                </div>
              </Field>
              <div className="y-guard-meter">
                <div className="y-guard-meter-h"><span>Today's spend</span><b>${a.stats.cost.toFixed(2)} / ${a.guardrails.costCap.toFixed(2)}</b></div>
                <div className="y-meter"><div className="y-meter-fill" style={{ width: `${Math.min(100, (a.stats.cost / a.guardrails.costCap) * 100)}%` }} /></div>
              </div>
            </ConfigCard>
          )}
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { AgentDetail });
