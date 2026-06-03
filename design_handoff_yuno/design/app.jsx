// app.jsx — Yuno shell: sidebar nav, theme/density/accent, tweaks panel.

const ACCENTS = {
  lime:   '#b6f24a',
  cyan:   '#2dd4bf',
  violet: '#b483ff',
  amber:  '#f5a524',
  blue:   '#5b9dff',
};

const TWEAK_DEFAULTS = /*EDITMODE-BEGIN*/{
  "theme": "dark",
  "accent": "lime",
  "density": "comfortable",
  "sidebar": "expanded",
  "workflowLayout": "canvas"
}/*EDITMODE-END*/;

const NAV = [
  { id: 'dashboard', label: 'Mission Control', icon: 'dashboard' },
  { id: 'workflows', label: 'Workflows', icon: 'workflow' },
  { id: 'templates', label: 'Templates', icon: 'templates' },
  { id: 'monitor', label: 'Monitoring', icon: 'monitor' },
  { id: 'chat', label: 'Channel Chat', icon: 'chat' },
];

function Sidebar({ view, setView, layout, t, setTweak }) {
  const rail = layout === 'rail';
  return (
    <aside className={'y-sidebar' + (rail ? ' is-rail' : '')}>
      <div className="y-brand">
        <span className="y-brand-mark"><Icon name="logo" size={20} /></span>
        {!rail && <span className="y-brand-name">Yuno</span>}
      </div>

      <nav className="y-nav">
        {NAV.map(n => (
          <button key={n.id} className={'y-nav-item' + (view === n.id ? ' is-on' : '')} onClick={() => setView(n.id)} title={n.label}>
            <Icon name={n.icon} size={18} />
            {!rail && <span>{n.label}</span>}
            {view === n.id && <span className="y-nav-bar" />}
          </button>
        ))}
      </nav>

      <div className="y-side-foot">
        <button className="y-nav-item y-theme-toggle" onClick={() => setTweak('theme', t.theme === 'dark' ? 'light' : 'dark')} title="Toggle theme">
          <Icon name={t.theme === 'dark' ? 'sun' : 'moon'} size={18} />
          {!rail && <span>{t.theme === 'dark' ? 'Light mode' : 'Dark mode'}</span>}
        </button>
        <div className="y-user">
          <span className="y-user-av">P</span>
          {!rail && <div className="y-user-id"><b>Pavan K.</b><span>Workspace owner</span></div>}
        </div>
      </div>
    </aside>
  );
}

function App() {
  const [t, setTweak] = useTweaks(TWEAK_DEFAULTS);
  const [view, setView] = React.useState('dashboard');
  const [agentId, setAgentId] = React.useState(null);

  const accentHex = ACCENTS[t.accent] || ACCENTS.lime;
  const openAgent = (id) => { setAgentId(id); setView('agent'); };

  const rootStyle = { '--accent': accentHex };

  let body;
  if (view === 'dashboard') body = <Dashboard onOpenAgent={openAgent} onNav={setView} />;
  else if (view === 'agent') body = <AgentDetail agentId={agentId} onBack={() => setView('dashboard')} />;
  else if (view === 'workflows') body = <WorkflowView layout={t.workflowLayout} onNav={setView} />;
  else if (view === 'templates') body = <Templates onNav={setView} />;
  else if (view === 'monitor') body = <Monitoring />;
  else if (view === 'chat') body = <ChannelChat />;

  return (
    <div className="y-root" data-theme={t.theme} data-density={t.density} style={rootStyle}>
      <Sidebar view={view === 'agent' ? 'dashboard' : view} setView={setView} layout={t.sidebar} t={t} setTweak={setTweak} />
      <main className="y-main">{body}</main>

      <TweaksPanel title="Tweaks">
        <TweakSection label="Theme" />
        <TweakRadio label="Mode" value={t.theme} options={[{ value: 'dark', label: 'Dark' }, { value: 'light', label: 'Light' }]} onChange={v => setTweak('theme', v)} />
        <TweakColor label="Accent" value={accentHex}
          options={Object.values(ACCENTS)}
          onChange={v => setTweak('accent', Object.keys(ACCENTS).find(k => ACCENTS[k] === v) || 'lime')} />

        <TweakSection label="Layout" />
        <TweakRadio label="Density" value={t.density} options={[{ value: 'compact', label: 'Compact' }, { value: 'comfortable', label: 'Comfy' }]} onChange={v => setTweak('density', v)} />
        <TweakRadio label="Sidebar" value={t.sidebar} options={[{ value: 'expanded', label: 'Expanded' }, { value: 'rail', label: 'Rail' }]} onChange={v => setTweak('sidebar', v)} />

        <TweakSection label="Workflow builder" />
        <TweakRadio label="Layout" value={t.workflowLayout} options={[{ value: 'canvas', label: 'Node canvas' }, { value: 'pipeline', label: 'Pipeline' }]} onChange={v => setTweak('workflowLayout', v)} />
      </TweaksPanel>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
