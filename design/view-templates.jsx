// view-templates.jsx — Workflow templates gallery.

function TemplateCard({ tpl, onUse }) {
  return (
    <Card hover className="y-tpl" style={{ '--ta': tpl.accent }}>
      <div className="y-tpl-art">
        <div className="y-tpl-art-stripes" />
        <div className="y-tpl-nodes">
          {Array.from({ length: tpl.agents }).map((_, i) => <span key={i} className="y-tpl-node" />)}
        </div>
        <span className="y-tpl-tag">{tpl.tag}</span>
      </div>
      <div className="y-tpl-body">
        <h3>{tpl.name}</h3>
        <p>{tpl.desc}</p>
        <div className="y-tpl-meta">
          <span><Icon name="agents" size={14} />{tpl.agents} agents</span>
          <span><Icon name="workflow" size={14} />{tpl.steps} steps</span>
        </div>
      </div>
      <div className="y-tpl-foot">
        <Btn variant="soft" size="sm" icon="copy">Preview</Btn>
        <Btn variant="accent" size="sm" icon="plus" onClick={() => onUse(tpl)}>Use template</Btn>
      </div>
    </Card>
  );
}

function Templates({ onNav }) {
  const [cat, setCat] = React.useState('all');
  const cats = ['all', ...Array.from(new Set(TEMPLATES.map(t => t.tag)))];
  const shown = TEMPLATES.filter(t => cat === 'all' || t.tag === cat);
  return (
    <div className="y-view">
      <ViewHead title="Templates" sub="Pre-built multi-agent workflows. Load one and make it yours.">
        <Btn variant="ghost" icon="plus">Blank workflow</Btn>
      </ViewHead>
      <div className="y-tpl-cats">
        {cats.map(c => (
          <button key={c} className={'y-tpl-cat' + (cat === c ? ' is-on' : '')} onClick={() => setCat(c)}>{c === 'all' ? 'All' : c}</button>
        ))}
      </div>
      <div className="y-tpl-grid">
        {shown.map(t => <TemplateCard key={t.id} tpl={t} onUse={() => onNav('workflows')} />)}
      </div>
    </div>
  );
}

Object.assign(window, { Templates });
