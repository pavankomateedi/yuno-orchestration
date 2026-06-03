// data.jsx — sample data for the Yuno agent orchestration platform.
// A mix across templates: a dev pipeline, a research pipeline, a support desk.

const MODELS = [
  { id: 'claude-opus-4', label: 'Claude Opus 4', cls: 'frontier' },
  { id: 'claude-sonnet-4', label: 'Claude Sonnet 4', cls: 'balanced' },
  { id: 'gpt-4o', label: 'GPT-4o', cls: 'balanced' },
  { id: 'llama-3.3-70b', label: 'Llama 3.3 70B', cls: 'local' },
];

const TOOL_LIB = {
  shell:       { label: 'Shell',        glyph: '›_' },
  file_edit:   { label: 'File Edit',    glyph: '✎' },
  file_read:   { label: 'File Read',    glyph: '⌖' },
  git:         { label: 'Git',          glyph: '⑂' },
  docker:      { label: 'Docker',       glyph: '⬡' },
  http:        { label: 'HTTP Request', glyph: '⇄' },
  web_search:  { label: 'Web Search',   glyph: '⌕' },
  browser:     { label: 'Browser',      glyph: '◎' },
  lint:        { label: 'Linter',       glyph: '⚑' },
  sql:         { label: 'SQL',          glyph: '⊞' },
  python:      { label: 'Python',       glyph: 'py' },
  kb_search:   { label: 'KB Search',    glyph: '❏' },
  email:       { label: 'Email',        glyph: '✉' },
  summarize:   { label: 'Summarize',    glyph: '≡' },
  chart:       { label: 'Chart',        glyph: '◔' },
};

// status: running | idle | paused | error | needs_approval
const AGENTS = [
  {
    id: 'atlas', name: 'Atlas', role: 'Coder', status: 'running',
    color: '#7dd3fc', model: 'claude-sonnet-4',
    prompt: 'You are Atlas, a senior software engineer. You write clean, tested code from a spec, run it, and hand the diff to the reviewer. You never deploy. When blocked, you ask one sharp question.',
    tools: ['shell', 'file_edit', 'file_read', 'git'],
    channels: [],
    runtime: 'OpenClaw',
    skills: ['Implement from spec', 'Write unit tests', 'Reproduce bug'],
    memory: ['Repo uses pnpm + Vite', 'Lint config is strict; no unused vars', 'Prefers small, atomic commits'],
    schedule: { mode: 'event', label: 'On workflow trigger' },
    autonomy: 'supervised',
    guardrails: { costCap: 8.0, rateLimit: '40 / min', blocked: ['rm -rf', 'force-push to main'] },
    stats: { tasks: 142, tokens: '1.2M', cost: 4.82, success: 94 },
  },
  {
    id: 'sentry', name: 'Sentry', role: 'Reviewer', status: 'running',
    color: '#b6f24a', model: 'claude-opus-4',
    prompt: 'You are Sentry, a meticulous staff engineer reviewing diffs. Approve only if correctness, tests, and style all pass. Otherwise return specific, actionable feedback and route back to the coder.',
    tools: ['file_read', 'lint', 'web_search'],
    channels: [],
    runtime: 'OpenClaw',
    skills: ['Review diff', 'Check test coverage', 'Security scan'],
    memory: ['Team standard: 80% coverage floor', 'Block any new dependency without a note'],
    schedule: { mode: 'event', label: 'On message from Atlas' },
    autonomy: 'autonomous',
    guardrails: { costCap: 6.0, rateLimit: '40 / min', blocked: ['approve own diffs'] },
    stats: { tasks: 138, tokens: '2.0M', cost: 9.10, success: 91 },
  },
  {
    id: 'vector', name: 'Vector', role: 'Deployer', status: 'needs_approval',
    color: '#c084fc', model: 'claude-sonnet-4',
    prompt: 'You are Vector. On an approved diff, you build, run the smoke suite, and deploy to staging. Production deploys always require a human approval.',
    tools: ['shell', 'docker', 'http'],
    channels: [],
    runtime: 'OpenClaw',
    skills: ['Deploy to staging', 'Run smoke suite', 'Rollback'],
    memory: ['Staging = fly.io app yuno-stg', 'Production deploys need human sign-off'],
    schedule: { mode: 'event', label: 'On approval from Sentry' },
    autonomy: 'supervised',
    guardrails: { costCap: 4.0, rateLimit: '20 / min', blocked: ['deploy to prod without approval'] },
    stats: { tasks: 61, tokens: '320K', cost: 1.44, success: 98 },
  },
  {
    id: 'iris', name: 'Iris', role: 'Research Lead', status: 'running',
    color: '#fb923c', model: 'claude-opus-4',
    prompt: 'You are Iris. You break a research question into sub-queries, dispatch sources, and synthesize a cited brief. You flag low-confidence claims.',
    tools: ['web_search', 'browser', 'summarize'],
    channels: ['telegram'],
    runtime: 'OpenClaw',
    skills: ['Decompose question', 'Source & cite', 'Write brief'],
    memory: ['House style: cite every claim', 'Prefer primary sources'],
    schedule: { mode: 'cron', label: 'Daily · 07:00' },
    autonomy: 'autonomous',
    guardrails: { costCap: 12.0, rateLimit: '60 / min', blocked: ['paywalled scraping'] },
    stats: { tasks: 88, tokens: '3.1M', cost: 14.2, success: 89 },
  },
  {
    id: 'echo', name: 'Echo', role: 'Support Concierge', status: 'running',
    color: '#34d399', model: 'claude-sonnet-4',
    prompt: 'You are Echo, the front-line support concierge. You greet the customer, resolve common issues from the KB, and escalate anything billing- or outage-related to a human with a clean summary.',
    tools: ['kb_search', 'email', 'http'],
    channels: ['whatsapp', 'slack'],
    runtime: 'OpenClaw',
    skills: ['Triage ticket', 'Answer from KB', 'Escalate with summary'],
    memory: ['Refund window is 30 days', 'Never promise dates for fixes', 'Tone: warm, concise'],
    schedule: { mode: 'event', label: 'On inbound message' },
    autonomy: 'supervised',
    guardrails: { costCap: 10.0, rateLimit: '120 / min', blocked: ['issue refunds', 'share internal URLs'] },
    stats: { tasks: 412, tokens: '2.6M', cost: 11.9, success: 96 },
  },
  {
    id: 'nova', name: 'Nova', role: 'Data Analyst', status: 'paused',
    color: '#f472b6', model: 'llama-3.3-70b',
    prompt: 'You are Nova. You answer data questions by writing SQL, validating the result, and returning a short chart-ready summary.',
    tools: ['sql', 'python', 'chart'],
    channels: [],
    runtime: 'OpenClaw',
    skills: ['Write SQL', 'Validate result', 'Summarize trend'],
    memory: ['Warehouse = DuckDB local', 'Round currency to 2dp'],
    schedule: { mode: 'cron', label: 'Weekdays · 09:30' },
    autonomy: 'autonomous',
    guardrails: { costCap: 3.0, rateLimit: '30 / min', blocked: ['DROP / DELETE statements'] },
    stats: { tasks: 53, tokens: '180K', cost: 0.62, success: 92 },
  },
];

const CHANNELS = {
  whatsapp: { label: 'WhatsApp', color: '#25D366', glyph: 'W' },
  telegram: { label: 'Telegram', color: '#2AABEE', glyph: 'T' },
  slack:    { label: 'Slack',    color: '#E01E5A', glyph: 'S' },
};

// Workflows ───────────────────────────────────────────────────────────────
const WORKFLOWS = [
  {
    id: 'dev', name: 'Dev Environment', status: 'active', runs: 142,
    desc: 'Coder writes → Reviewer checks → loops on rejection → Deployer ships.',
    nodes: [
      { id: 'n_trigger', kind: 'trigger', label: 'Push to branch', x: 60,  y: 180 },
      { id: 'n_atlas',   kind: 'agent', agent: 'atlas',  x: 280, y: 160 },
      { id: 'n_sentry',  kind: 'agent', agent: 'sentry', x: 540, y: 160 },
      { id: 'n_gate',    kind: 'condition', label: 'Approved?', x: 800, y: 178 },
      { id: 'n_vector',  kind: 'agent', agent: 'vector', x: 1020, y: 70 },
      { id: 'n_done',    kind: 'output', label: 'Shipped to staging', x: 1020, y: 300 },
    ],
    edges: [
      { from: 'n_trigger', to: 'n_atlas' },
      { from: 'n_atlas',   to: 'n_sentry', label: 'diff' },
      { from: 'n_sentry',  to: 'n_gate' },
      { from: 'n_gate',    to: 'n_vector', label: 'approved', tone: 'ok' },
      { from: 'n_gate',    to: 'n_atlas',  label: 'rejected · feedback', tone: 'bad', loop: true },
      { from: 'n_vector',  to: 'n_done' },
    ],
  },
  {
    id: 'research', name: 'Research Pipeline', status: 'active', runs: 88,
    desc: 'Iris decomposes a question, sources and cites, then writes a brief.',
    nodes: [
      { id: 'r_in',   kind: 'trigger', label: 'Question (Telegram)', x: 60, y: 170 },
      { id: 'r_iris', kind: 'agent', agent: 'iris', x: 300, y: 150 },
      { id: 'r_nova', kind: 'agent', agent: 'nova', x: 560, y: 150 },
      { id: 'r_out',  kind: 'output', label: 'Cited brief', x: 820, y: 168 },
    ],
    edges: [
      { from: 'r_in', to: 'r_iris' },
      { from: 'r_iris', to: 'r_nova', label: 'data ask' },
      { from: 'r_nova', to: 'r_iris', label: 'figures', tone: 'ok', loop: true },
      { from: 'r_iris', to: 'r_out' },
    ],
  },
  {
    id: 'support', name: 'Support Triage', status: 'paused', runs: 412,
    desc: 'Echo greets and triages; resolves from KB or escalates with a summary.',
    nodes: [
      { id: 's_in',  kind: 'trigger', label: 'Inbound (WhatsApp)', x: 60, y: 175 },
      { id: 's_echo',kind: 'agent', agent: 'echo', x: 300, y: 155 },
      { id: 's_gate',kind: 'condition', label: 'Resolvable?', x: 560, y: 173 },
      { id: 's_kb',  kind: 'output', label: 'Auto-resolved', x: 800, y: 70 },
      { id: 's_esc', kind: 'output', label: 'Escalated to human', x: 800, y: 290 },
    ],
    edges: [
      { from: 's_in', to: 's_echo' },
      { from: 's_echo', to: 's_gate' },
      { from: 's_gate', to: 's_kb', label: 'yes · KB', tone: 'ok' },
      { from: 's_gate', to: 's_esc', label: 'no · escalate', tone: 'bad' },
    ],
  },
];

const TEMPLATES = [
  { id: 't_dev', name: 'Dev Environment', tag: 'Engineering', agents: 3, steps: 6, accent: '#7dd3fc',
    desc: 'Coder → Reviewer → Deployer with a rejection feedback loop. The PRD reference pipeline.' },
  { id: 't_research', name: 'Research Pipeline', tag: 'Knowledge', agents: 2, steps: 4, accent: '#fb923c',
    desc: 'Decompose a question, gather & cite sources, synthesize a structured brief.' },
  { id: 't_support', name: 'Support Triage', tag: 'CX', agents: 2, steps: 5, accent: '#34d399',
    desc: 'Concierge triages inbound chat, resolves from the KB, or escalates to a human.' },
  { id: 't_content', name: 'Content Factory', tag: 'Marketing', agents: 4, steps: 7, accent: '#c084fc',
    desc: 'Brief → Draft → Edit → SEO pass. Brand-voice guardrails baked in.' },
  { id: 't_etl', name: 'Data ETL & Report', tag: 'Data', agents: 2, steps: 5, accent: '#f472b6',
    desc: 'Scheduled extract, validate, transform, and a daily summary to Slack.' },
  { id: 't_incident', name: 'Incident Response', tag: 'Ops', agents: 3, steps: 6, accent: '#fb7185',
    desc: 'Detect → diagnose → propose fix → page a human on sev-1. Always supervised.' },
];

// Live monitoring feed (most recent first will be derived) ───────────────────
const FEED = [
  { t: '12:04:18', kind: 'msg', from: 'sentry', to: 'atlas', tone: 'bad',
    text: 'Rejected: `parseConfig` lacks a test for the empty-file case. Add it and re-submit.', tokens: 1840, cost: 0.028 },
  { t: '12:04:02', kind: 'tool', agent: 'sentry', text: 'lint → 0 errors, 2 warnings', tokens: 320, cost: 0.004 },
  { t: '12:03:51', kind: 'msg', from: 'atlas', to: 'sentry', tone: 'neutral',
    text: 'Diff ready: 3 files, +118 / −12. Implemented config loader + tests.', tokens: 2210, cost: 0.033 },
  { t: '12:03:40', kind: 'tool', agent: 'atlas', text: 'shell → pnpm test · 24 passed', tokens: 540, cost: 0.006 },
  { t: '12:03:12', kind: 'status', agent: 'atlas', text: 'Atlas started task #143 — “add config loader”' },
  { t: '12:02:55', kind: 'channel', agent: 'echo', channel: 'whatsapp',
    text: '+1 415 ••• 0192: “my export is stuck, order #88231”', tokens: 0, cost: 0 },
  { t: '12:02:56', kind: 'msg', from: 'echo', to: 'nova', tone: 'neutral',
    text: 'Customer reports stuck export on order 88231 — can you check job status?', tokens: 760, cost: 0.011 },
  { t: '12:01:30', kind: 'tool', agent: 'iris', text: 'web_search → 6 sources retrieved', tokens: 1120, cost: 0.017 },
  { t: '12:00:02', kind: 'status', agent: 'iris', text: 'Iris woke on schedule (Daily · 07:00 → 12:00 UTC)' },
];

const COST_SERIES = [
  { h: '07', v: 1.2 }, { h: '08', v: 2.1 }, { h: '09', v: 3.4 }, { h: '10', v: 2.8 },
  { h: '11', v: 4.6 }, { h: '12', v: 5.9 }, { h: '13', v: 3.2 }, { h: '14', v: 2.4 },
];

// External channel chat transcripts ─────────────────────────────────────────
const CHAT_THREADS = {
  whatsapp: {
    agent: 'echo', who: 'Maya Okonjo', handle: '+1 415 ••• 0192',
    msgs: [
      { side: 'them', t: '12:02', text: 'hey — my data export has been stuck for an hour. order #88231' },
      { side: 'agent', t: '12:02', text: 'Hi Maya 👋 thanks for flagging. Let me pull up order 88231 and check the export job for you.' },
      { side: 'agent', t: '12:03', text: 'Found it — the job hit a transient timeout and auto-retried. It just finished. Your CSV is ready in Downloads → Exports.', tag: 'KB + job lookup' },
      { side: 'them', t: '12:03', text: 'oh amazing, got it. thank you!' },
      { side: 'agent', t: '12:03', text: 'Anytime. I’ll keep an eye on that export queue for the next hour just in case. 🙌' },
    ],
  },
  telegram: {
    agent: 'iris', who: 'Devon Pryce', handle: '@devonp',
    msgs: [
      { side: 'them', t: '07:58', text: '/research what are the leading open-source agent runtimes in 2026?' },
      { side: 'agent', t: '07:58', text: 'On it. Decomposing into: (1) active projects, (2) tool/extension model, (3) memory + scheduling. Dispatching sources…' },
      { side: 'agent', t: '08:01', text: 'Brief ready — 6 sources, 3 flagged low-confidence. Top contenders: OpenClaw, OpenCode, Goose. Want the full cited brief or the TL;DR?' },
      { side: 'them', t: '08:01', text: 'TL;DR please' },
      { side: 'agent', t: '08:01', text: 'OpenClaw = always-on + markdown-defined memory; OpenCode = terminal/code-first; Goose = extension-based, provider-agnostic. Full brief: yuno.app/brief/r-204', tag: '6 sources · cited' },
    ],
  },
  slack: {
    agent: 'echo', who: '#support-escalations', handle: 'Slack',
    msgs: [
      { side: 'agent', t: '12:05', text: '🔺 Escalation — billing. Customer Maya O. (order 88231) asked about a duplicate charge. Outside my refund guardrail, routing to a human.', tag: 'auto-escalated' },
      { side: 'them', t: '12:06', text: 'got it, taking this one — thanks Echo' },
      { side: 'agent', t: '12:06', text: 'Summary attached: 2 charges of $24.00 on May 28, same order. Customer is calm, prefers WhatsApp. Context thread linked.' },
    ],
  },
};

Object.assign(window, {
  MODELS, TOOL_LIB, AGENTS, CHANNELS, WORKFLOWS, TEMPLATES, FEED, COST_SERIES, CHAT_THREADS,
});
