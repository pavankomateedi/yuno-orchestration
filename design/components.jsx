// components.jsx — shared primitives + line-icon set for Yuno.

// ── Icons ────────────────────────────────────────────────────────────────────
// Simple stroked line icons (24x24). Functional UI glyphs only.
const ICON_PATHS = {
  dashboard: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z',
  agents: 'M12 3a4 4 0 0 1 4 4v1a4 4 0 0 1-8 0V7a4 4 0 0 1 4-4zM5 21v-1a7 7 0 0 1 14 0v1',
  workflow: 'M6 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM18 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM18 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM8 6h6a4 4 0 0 1 4 4v6M6 8v8a2 2 0 0 0 2 2h6',
  templates: 'M12 3 3 8l9 5 9-5-9-5zM3 13l9 5 9-5M3 18l9 5 9-5',
  monitor: 'M3 12h4l3 8 4-16 3 8h4',
  chat: 'M21 12a8 8 0 0 1-11.3 7.3L3 21l1.7-6.7A8 8 0 1 1 21 12z',
  settings: 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-2.7 1.1V21a2 2 0 1 1-4 0v-.1A1.6 1.6 0 0 0 7 19.4a1.6 1.6 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0-1.1-2.7H1a2 2 0 1 1 0-4h.1A1.6 1.6 0 0 0 2.6 7a1.6 1.6 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 1.8.3H7a1.6 1.6 0 0 0 1-1.5V1a2 2 0 1 1 4 0v.1A1.6 1.6 0 0 0 17 2.6a1.6 1.6 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0-.3 1.8V7a1.6 1.6 0 0 0 1.5 1H23a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z',
  plus: 'M12 5v14M5 12h14',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-4.3-4.3',
  play: 'M6 4l14 8-14 8z',
  pause: 'M8 5v14M16 5v14',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  chevR: 'M9 6l6 6-6 6',
  chevD: 'M6 9l6 6 6-6',
  check: 'M5 12l5 5 9-11',
  x: 'M6 6l12 12M18 6L6 18',
  clock: 'M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z',
  memory: 'M12 3a4 4 0 0 0-4 4 4 4 0 0 0-1 7.9V18a3 3 0 0 0 6 0M12 3a4 4 0 0 1 4 4 4 4 0 0 1 1 7.9V18a3 3 0 0 1-6 0M12 3v15',
  tools: 'M14 7a4 4 0 0 1-5.5 5.5L4 17l3 3 4.5-4.5A4 4 0 0 1 17 10l-3-3z',
  shield: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z',
  zap: 'M13 2 4 14h7l-1 8 9-12h-7l1-8z',
  bell: 'M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0',
  sun: 'M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10zM12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4',
  moon: 'M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z',
  send: 'M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z',
  cost: 'M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6',
  cpu: 'M9 9h6v6H9zM4 9h2M4 15h2M18 9h2M18 15h2M9 4v2M15 4v2M9 18v2M15 18v2M6 6h12v12H6z',
  dot: 'M12 12h.01',
  arrowR: 'M5 12h14M13 6l6 6-6 6',
  edit: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z',
  trash: 'M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6',
  copy: 'M9 9h11v11H9zM5 15H4V4h11v1',
  filter: 'M3 5h18l-7 8v6l-4-2v-4z',
  branch: 'M6 3v12M18 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 15a6 6 0 0 0 6-6 3 3 0 0 1 3-3',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z',
  list: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01',
  link: 'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1',
  logo: 'M4 7l8-4 8 4v10l-8 4-8-4z',
  globe: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3a14 14 0 0 1 0 18 14 14 0 0 1 0-18z',
};

function Icon({ name, size = 18, stroke = 2, className = '', style = {} }) {
  const d = ICON_PATHS[name] || ICON_PATHS.dot;
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 24 24"
      fill="none" stroke="currentColor" strokeWidth={stroke}
      strokeLinecap="round" strokeLinejoin="round" style={style} aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

// ── Status ───────────────────────────────────────────────────────────────────
const STATUS_META = {
  running:        { label: 'Running',  color: 'var(--ok)',    pulse: true },
  idle:           { label: 'Idle',     color: 'var(--faint)', pulse: false },
  paused:         { label: 'Paused',   color: 'var(--warn)',  pulse: false },
  error:          { label: 'Error',    color: 'var(--bad)',   pulse: true },
  needs_approval: { label: 'Needs approval', color: 'var(--warn)', pulse: true },
  active:         { label: 'Active',   color: 'var(--ok)',    pulse: true },
};

function StatusDot({ status, size = 8 }) {
  const m = STATUS_META[status] || STATUS_META.idle;
  return (
    <span className={'y-dot' + (m.pulse ? ' y-dot-pulse' : '')}
      style={{ width: size, height: size, background: m.color, '--dot-c': m.color }} />
  );
}

function StatusPill({ status }) {
  const m = STATUS_META[status] || STATUS_META.idle;
  return (
    <span className="y-pill" style={{ color: m.color }}>
      <StatusDot status={status} size={7} />
      {m.label}
    </span>
  );
}

// ── Avatar ───────────────────────────────────────────────────────────────────
function Avatar({ agent, size = 36 }) {
  const a = typeof agent === 'string' ? AGENTS.find(x => x.id === agent) : agent;
  if (!a) return null;
  return (
    <span className="y-avatar" style={{
      width: size, height: size, borderRadius: size * 0.28,
      background: `color-mix(in oklch, ${a.color} 20%, transparent)`,
      color: a.color, border: `1px solid color-mix(in oklch, ${a.color} 40%, transparent)`,
      fontSize: size * 0.42,
    }}>{a.name[0]}</span>
  );
}

// ── Channel badge ─────────────────────────────────────────────────────────────
function ChannelBadge({ id, withLabel = false, size = 20 }) {
  const c = CHANNELS[id];
  if (!c) return null;
  return (
    <span className="y-chan" title={c.label}>
      <span className="y-chan-glyph" style={{ width: size, height: size, background: c.color, fontSize: size * 0.5 }}>{c.glyph}</span>
      {withLabel && <span>{c.label}</span>}
    </span>
  );
}

// ── Button ───────────────────────────────────────────────────────────────────
function Btn({ children, variant = 'ghost', icon, size = 'md', onClick, active, title, style }) {
  const cls = `y-btn y-btn-${variant} y-btn-${size}` + (active ? ' is-active' : '');
  return (
    <button className={cls} onClick={onClick} title={title} style={style}>
      {icon && <Icon name={icon} size={size === 'sm' ? 14 : 16} />}
      {children && <span>{children}</span>}
    </button>
  );
}

// ── Card ─────────────────────────────────────────────────────────────────────
function Card({ children, className = '', style, onClick, hover }) {
  return (
    <div className={`y-card${hover ? ' y-card-hover' : ''} ${className}`} style={style} onClick={onClick}>
      {children}
    </div>
  );
}

// ── Section header ─────────────────────────────────────────────────────────────
function ViewHead({ title, sub, children }) {
  return (
    <div className="y-viewhead">
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      <div className="y-viewhead-actions">{children}</div>
    </div>
  );
}

// ── Toggle pill group (segmented) ──────────────────────────────────────────────
function Segmented({ options, value, onChange }) {
  return (
    <div className="y-seg">
      {options.map(o => {
        const v = typeof o === 'object' ? o.value : o;
        const l = typeof o === 'object' ? o.label : o;
        const ic = typeof o === 'object' ? o.icon : null;
        return (
          <button key={v} className={'y-seg-b' + (v === value ? ' is-on' : '')} onClick={() => onChange(v)}>
            {ic && <Icon name={ic} size={14} />}{l && <span>{l}</span>}
          </button>
        );
      })}
    </div>
  );
}

// ── Sparkbar (cost chart) ──────────────────────────────────────────────────────
function SparkBars({ data, max, height = 56 }) {
  const m = max || Math.max(...data.map(d => d.v));
  return (
    <div className="y-spark" style={{ height }}>
      {data.map((d, i) => (
        <div key={i} className="y-spark-col" title={`${d.h}:00 — $${d.v.toFixed(2)}`}>
          <div className="y-spark-bar" style={{ height: `${(d.v / m) * 100}%` }} />
          <span className="y-spark-x">{d.h}</span>
        </div>
      ))}
    </div>
  );
}

// ── Toggle switch ──────────────────────────────────────────────────────────────
function Switch({ on, onChange }) {
  return (
    <button className={'y-switch' + (on ? ' is-on' : '')} onClick={() => onChange(!on)} role="switch" aria-checked={!!on}>
      <i />
    </button>
  );
}

Object.assign(window, {
  Icon, StatusDot, StatusPill, STATUS_META, Avatar, ChannelBadge,
  Btn, Card, ViewHead, Segmented, SparkBars, Switch,
});
