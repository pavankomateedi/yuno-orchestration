// view-workflow.jsx — Visual workflow builder. Two layouts: node canvas + pipeline.

const NODE_W = 188, NODE_H = 84;

function nodeCenter(n) { return { x: n.x + NODE_W / 2, y: n.y + NODE_H / 2 }; }

function edgePath(a, b) {
  const c1 = nodeCenter(a), c2 = nodeCenter(b);
  const dx = Math.max(40, Math.abs(c2.x - c1.x) * 0.5);
  const sx = a.x + NODE_W, sy = c1.y, ex = b.x, ey = c2.y;
  // if target is left of source (loop), route around
  if (b.x < a.x) {
    const my = Math.max(sy, ey) + 120;
    return `M ${sx} ${sy} C ${sx + 60} ${my}, ${b.x - 60} ${my}, ${b.x + NODE_W / 2} ${b.y + NODE_H}`;
  }
  return `M ${sx} ${sy} C ${sx + dx} ${sy}, ${ex - dx} ${ey}, ${ex} ${ey}`;
}

function WfNode({ node, onDrag }) {
  const ref = React.useRef(null);
  const onDown = (e) => {
    e.preventDefault();
    const sx = e.clientX, sy = e.clientY, ox = node.x, oy = node.y;
    const move = (ev) => onDrag(node.id, ox + (ev.clientX - sx), oy + (ev.clientY - sy));
    const up = () => { window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up); };
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', up);
  };

  if (node.kind === 'agent') {
    const a = AGENTS.find(x => x.id === node.agent);
    return (
      <div ref={ref} className="wf-node wf-node-agent" style={{ left: node.x, top: node.y, '--nc': a.color }} onMouseDown={onDown}>
        <div className="wf-node-h"><Avatar agent={a} size={26} /><div><b>{a.name}</b><span>{a.role}</span></div><StatusDot status={a.status} size={7} /></div>
        <div className="wf-node-tools">{a.tools.slice(0, 3).map(t => <em key={t} title={TOOL_LIB[t].label}>{TOOL_LIB[t].glyph}</em>)}{a.channels.map(c => <ChannelBadge key={c} id={c} size={14} />)}</div>
        <span className="wf-port wf-port-in" /><span className="wf-port wf-port-out" />
      </div>
    );
  }
  const meta = {
    trigger: { ic: 'zap', tag: 'Trigger' },
    condition: { ic: 'branch', tag: 'Condition' },
    output: { ic: 'check', tag: 'Output' },
  }[node.kind];
  return (
    <div ref={ref} className={`wf-node wf-node-${node.kind}`} style={{ left: node.x, top: node.y }} onMouseDown={onDown}>
      <div className="wf-node-tag"><Icon name={meta.ic} size={13} />{meta.tag}</div>
      <div className="wf-node-label">{node.label}</div>
      <span className="wf-port wf-port-in" /><span className="wf-port wf-port-out" />
    </div>
  );
}

function WorkflowCanvas({ wf }) {
  const [nodes, setNodes] = React.useState(wf.nodes);
  React.useEffect(() => setNodes(wf.nodes), [wf.id]);
  const onDrag = (id, x, y) => setNodes(ns => ns.map(n => n.id === id ? { ...n, x: Math.max(0, x), y: Math.max(0, y) } : n));
  const byId = Object.fromEntries(nodes.map(n => [n.id, n]));

  return (
    <div className="wf-canvas-wrap">
      <div className="wf-canvas">
        <svg className="wf-edges">
          <defs>
            <marker id="wf-arrow" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
              <path d="M1 1L7 4.5L1 8" fill="none" stroke="var(--edge)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </marker>
            <marker id="wf-arrow-ok" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
              <path d="M1 1L7 4.5L1 8" fill="none" stroke="var(--ok)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </marker>
            <marker id="wf-arrow-bad" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
              <path d="M1 1L7 4.5L1 8" fill="none" stroke="var(--bad)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </marker>
          </defs>
          {wf.edges.map((e, i) => {
            const a = byId[e.from], b = byId[e.to]; if (!a || !b) return null;
            const tone = e.tone === 'ok' ? 'ok' : e.tone === 'bad' ? 'bad' : 'edge';
            const mk = e.tone === 'ok' ? 'wf-arrow-ok' : e.tone === 'bad' ? 'wf-arrow-bad' : 'wf-arrow';
            const c1 = nodeCenter(a), c2 = nodeCenter(b);
            const mx = (a.x + NODE_W + b.x) / 2, my = (c1.y + c2.y) / 2 + (b.x < a.x ? 120 : 0);
            return (
              <g key={i}>
                <path d={edgePath(a, b)} fill="none" stroke={`var(--${tone})`} strokeWidth="2"
                  strokeDasharray={e.loop ? '5 4' : 'none'} markerEnd={`url(#${mk})`} opacity="0.9" />
                {e.label && <foreignObject x={mx - 64} y={my - 13} width="128" height="26"><div className={`wf-edgelabel wf-edgelabel-${tone}`}>{e.label}</div></foreignObject>}
              </g>
            );
          })}
        </svg>
        {nodes.map(n => <WfNode key={n.id} node={n} onDrag={onDrag} />)}
      </div>
    </div>
  );
}

function WorkflowPipeline({ wf }) {
  // Linearize: trigger → agents/conditions in x-order → outputs
  const ordered = [...wf.nodes].sort((a, b) => a.x - b.x);
  return (
    <div className="wf-pipe">
      {ordered.map((n, i) => {
        const a = n.kind === 'agent' ? AGENTS.find(x => x.id === n.agent) : null;
        const outEdge = wf.edges.find(e => e.from === n.id);
        return (
          <React.Fragment key={n.id}>
            <div className={`wf-pipe-stage wf-pipe-${n.kind}`} style={a ? { '--nc': a.color } : null}>
              <div className="wf-pipe-step">{String(i + 1).padStart(2, '0')}</div>
              {a ? (
                <>
                  <Avatar agent={a} size={40} />
                  <div className="wf-pipe-body"><b>{a.name} · {a.role}</b><span>{a.tools.slice(0, 3).map(t => TOOL_LIB[t].label).join(' · ')}</span></div>
                  <div className="wf-pipe-side">{a.channels.map(c => <ChannelBadge key={c} id={c} size={18} />)}<StatusDot status={a.status} /></div>
                </>
              ) : (
                <>
                  <span className={`wf-pipe-ic wf-pipe-ic-${n.kind}`}><Icon name={n.kind === 'condition' ? 'branch' : n.kind === 'trigger' ? 'zap' : 'check'} size={16} /></span>
                  <div className="wf-pipe-body"><b>{n.label}</b><span>{n.kind}</span></div>
                </>
              )}
            </div>
            {i < ordered.length - 1 && (
              <div className="wf-pipe-conn">
                <span className="wf-pipe-line" />
                {wf.edges.filter(e => e.from === n.id && e.label).map((e, j) => (
                  <span key={j} className={`wf-edgelabel wf-edgelabel-${e.tone === 'ok' ? 'ok' : e.tone === 'bad' ? 'bad' : 'edge'}`}>{e.label}</span>
                ))}
              </div>
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
}

function WorkflowView({ layout, onNav }) {
  const [wfId, setWfId] = React.useState('dev');
  const wf = WORKFLOWS.find(w => w.id === wfId);
  const [running, setRunning] = React.useState(false);

  return (
    <div className="y-view y-wfview">
      <ViewHead title="Workflow Builder" sub="Connect agents into a graph with conditions and feedback loops.">
        <Segmented value={wfId} onChange={setWfId} options={WORKFLOWS.map(w => ({ value: w.id, label: w.name }))} />
      </ViewHead>

      <div className="y-wf-bar">
        <div className="y-wf-meta">
          <StatusPill status={wf.status} />
          <span className="y-wf-runs">{wf.runs} runs</span>
          <span className="y-wf-desc">{wf.desc}</span>
        </div>
        <div className="y-wf-tools">
          <Btn variant="soft" icon="plus" size="sm">Add node</Btn>
          <Btn variant="soft" icon="branch" size="sm">Add condition</Btn>
          <Btn variant={running ? 'soft' : 'accent'} icon={running ? 'pause' : 'play'} size="sm" onClick={() => { setRunning(r => !r); }}>{running ? 'Running…' : 'Test run'}</Btn>
        </div>
      </div>

      {layout === 'pipeline' ? <WorkflowPipeline wf={wf} /> : <WorkflowCanvas wf={wf} />}

      {layout !== 'pipeline' && <div className="y-wf-hint"><Icon name="dot" size={14} />Drag nodes to rearrange · dashed lines are feedback loops · switch to Pipeline layout in Tweaks</div>}
    </div>
  );
}

Object.assign(window, { WorkflowView });
