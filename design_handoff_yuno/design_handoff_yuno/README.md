# Handoff: Yuno — AI Agent Orchestration Platform

> **Architecture & tradeoffs** — provided in three formats:
> - `Architecture.html` — full scrolling reference doc (diagram, flows, runtime matrix, stack tradeoffs, variants). **HTML form**; also the best long-form PDF (open → Cmd/Ctrl+P → Save as PDF).
> - `Architecture Deck.html` — presentation deck of the same content + variant comparison. **HTML form**; arrow keys to navigate, prints one slide per page.
> - `Yuno Architecture.pptx` — editable PowerPoint export of the deck. **PPT form**.
> - **PDF form**: print either file above to PDF (the deck → slide-per-page; the doc → long-form).
> - `Architecture One-Pager.html` / `Architecture One-Pager.png` — single-sheet system diagram (boxes + labeled data flows + persistence + channels). **Drop the PNG straight into your repo README.**
> - `deck-stage.js` supports the deck — keep it alongside `Architecture Deck.html`.

## Overview
Yuno is a platform where users create AI agents, configure how they behave and operate
(personality, model, tools, memory, schedules, skills, interaction rules, guardrails), connect
those agents into **multi-agent workflows** (graphs with conditions and feedback loops), run them
on a schedule or in response to external events, expose them on external messaging channels
(WhatsApp / Telegram / Slack), and monitor everything live (inter-agent messages, tool calls,
token usage, and cost).

This bundle is the **design reference** for that product. It is a high-fidelity, interactive
prototype that establishes the full UI: visual language, screens, components, copy, and interaction
model. Your job is to **recreate these designs in a real application**, wired to real agent
infrastructure.

---

## About the Design Files
The files in `design/` are **design references created in HTML/React-via-Babel** — prototypes that
show the intended look and behavior. **They are not production code to copy directly.** They run
entirely in the browser with in-memory mock data and no build step (React + Babel are loaded from a
CDN and JSX is transpiled in the browser, which is fine for a prototype but not for production).

Your task is to **recreate these HTML designs in a production environment**:
- If a codebase already exists, use its established framework, component library, state management,
  and styling conventions. Match the *design* (layout, color, type, spacing, behavior) pixel-for-pixel,
  but express it in the codebase's idioms.
- If no codebase exists yet, a sensible default stack is **React + TypeScript + Vite**, with the CSS
  in `design/styles.css` adapted into CSS Modules / Tailwind / styled-components as you prefer. The
  CSS here is plain, token-driven, and portable — it ports cleanly to any of those.

How to read the prototype source:
- `Yuno.html` — entry point; lists the load order of all script files.
- `styles.css` — **the single source of truth for all design tokens and component styling.** Every
  measurement, color, font, radius, and shadow in this spec is defined here as a CSS custom property
  or rule. When in doubt, read this file.
- `data.jsx` — the shape of all domain objects (agents, tools, workflows, templates, feed events,
  chat threads). **This is effectively the data model** — use it to design your API/DB schema.
- `components.jsx` — shared primitives (Icon set, StatusDot/Pill, Avatar, ChannelBadge, Btn, Card,
  Segmented, SparkBars, Switch).
- `view-*.jsx` — one file per screen.
- `tweaks-panel.jsx` — a prototype-only theming/demo panel. **Do not port this** — it is a design-time
  tool for exploring theme/accent/density/layout options. Pick the final values (below) and bake them
  into your theme system instead.

---

## Fidelity
**High-fidelity (hifi).** Colors, typography, spacing, radii, and interactions are final. Recreate the
UI pixel-perfectly using the target codebase's libraries and patterns. The one exception is the Tweaks
panel, which is a prototype affordance, not a product feature.

---

## Requirements Coverage (traceability to the PRD)
This design covers the **UI/UX & configurability** scope of the assignment in full and *specifies* the
rest. Items marked **Build** are engineering concerns a design cannot embody — implement them from the
data model + notes below.

| PRD requirement | Status | Where in the design |
|---|---|---|
| Agent CRUD — create | Designed | Dashboard "New agent" + create tile |
| Agent CRUD — edit | Designed | Agent Detail (all fields) |
| Agent CRUD — delete | Designed | Agent Detail hero → trash → confirm popover |
| Name/Role/Prompt/Model/Tools/Channels | Designed | Personality + Tools tabs |
| Schedules (cron/interval) | Designed | Schedule tab |
| Memory | Designed | Memory tab |
| Skills | Designed | Skills tab |
| Interaction rules (autonomy vs approval) | Designed | Interaction rules tab |
| Guardrails (cost/rate/blocked) | Designed | Guardrails tab |
| Workflow builder (order/conditions/loops) | Designed | Workflow Builder (canvas + pipeline) |
| Dev Environment example w/ feedback loop | Designed | "Dev Environment" workflow |
| Loop configurable, not hardcoded | Build | Data-driven model (`data.jsx`); make edit controls live |
| Workflow templates (≥2) | Designed | 6 templates |
| External channel chat + connection shown | Designed | Channel Chat + channel badges |
| Live monitoring: status/logs/messages/cost | Designed | Monitoring view |
| Task progress | Designed | Monitoring → "Tasks in progress" card |
| Real runtime executes agents + real tools | Build | Runtime tag (OpenClaw) + tool list; wire to runtime |
| Async agent messaging + persisted history | Build | Monitoring is the view; persist the message log |
| Persistence layer | Build | See Data Model + State Management |
| Real-time transport (WebSocket/SSE) | Build | Live feed is the consumer |
| Tests / architecture separation / README diagram | Build | Engineering deliverables |
| Recorded end-to-end demo | Deliverable | Record once built |

---

## Design Tokens
All defined in `design/styles.css`. Reproduce these as your theme.

### Typography
- **Display / headings:** `Space Grotesk` (weights 400/500/600/700). Used for h1, agent names, stat
  values, section titles. Letter-spacing `-0.02em` on large sizes.
- **UI / body:** `IBM Plex Sans` (400/500/600). Default UI font.
- **Mono / data:** `JetBrains Mono` (400/500). Used for timestamps, token/cost figures, tool-call
  output, cron expressions, model chips, edge labels.
- Base body size `14px`, line-height `1.5`.
- Heading scale: view title `27px/600`, card title `16–16.5px/600`, stat value `30px/600`,
  big metric `32px/600`.

### Color — Dark theme (primary)
| Token | Value | Use |
|---|---|---|
| `--bg` | `#0a0b0e` | app background |
| `--surface` | `#101318` | cards, sidebar |
| `--surface-2` | `#161a21` | insets, inputs, chips |
| `--surface-3` | `#1d222b` | active/hover insets |
| `--border` | `rgba(255,255,255,.07)` | hairline borders |
| `--border-2` | `rgba(255,255,255,.13)` | stronger borders |
| `--text` | `#e8ebef` | primary text |
| `--dim` | `#969da8` | secondary text |
| `--faint` | `#646b76` | tertiary / meta |
| `--ok` | `#4ade80` | success / running / approved |
| `--warn` | `#f6b35a` | paused / needs-approval / conditions |
| `--bad` | `#ff6b6b` | error / rejected / blocked actions |
| `--edge` | `rgba(255,255,255,.24)` | workflow connector lines |

### Color — Light theme (secondary, supported)
`--bg #eceef1`, `--surface #ffffff`, `--surface-2 #f6f7f9`, `--surface-3 #eef1f4`,
`--text #15191f`, `--dim #5b636e`, `--faint #929aa6`, `--ok #16a34a`, `--warn #d98423`,
`--bad #e0484b`, borders darker-on-light. Full set in `styles.css` under `.y-root[data-theme="light"]`.

### Accent
The signature neon accent. **Final default: electric lime `#b6f24a`.** It drives the brand mark glow,
primary buttons, active-nav indicators, focus rings, spark bars, and meters. Provide it as a single
token `--accent` with `--on-accent: #0a0b0e` for text/icons placed on top of accent fills.
The prototype also offered cyan `#2dd4bf`, violet `#b483ff`, amber `#f5a524`, blue `#5b9dff` — these
were exploration options; ship lime unless product decides otherwise.

### Spacing / density
Two density modes via `--pad`, `--gap`, `--vpad`:
- **Comfortable (default):** `--pad 22px`, `--gap 16px`, `--vpad 32px`.
- **Compact:** `--pad 14px`, `--gap 10px`, `--vpad 22px`.

### Radius & shadow
- Cards `14px`; nodes/inputs/buttons `9–13px`; pills/switches `999px`.
- Shadow (dark): `0 1px 2px rgba(0,0,0,.5), 0 8px 24px rgba(0,0,0,.4)`.
- Accent glow on primary buttons / brand mark: `0 0 20px color-mix(in oklch, var(--accent) 30%, transparent)`.

---

## Global Layout / App Shell
A fixed full-viewport flex layout: **left sidebar + scrolling main column.**

- **Sidebar** (`.y-sidebar`): `248px` wide (expanded) or `68px` (rail mode). Contains: brand mark
  (rounded-square logo glyph with accent fill + glow) + wordmark "Yuno"; vertical nav; footer with a
  theme toggle and the current user. Active nav item gets a `--surface-3` background, accent-colored
  icon, and a `3px` accent bar flush to the sidebar's left edge.
- **Nav items:** Mission Control (dashboard), Workflows, Templates, Monitoring, Channel Chat.
- **Main** (`.y-main`): vertical scroll; each view is max-width `1320px`, centered, padded
  `var(--vpad)` vertical and `clamp(20px,4vw,44px)` horizontal.
- **View header** (`.y-viewhead`): left = `h1` (27px Space Grotesk) + a dim subtitle; right = action
  buttons / segmented controls. Bottom margin `24px`.

State at the shell level: `view` (which screen), `agentId` (which agent is open in detail), plus the
theme/density/accent/sidebar settings (in the product these are user/workspace preferences, not a
floating panel).

---

## Data Model
Derived from `data.jsx`. Use this to shape your backend.

### Agent
```
id: string
name: string
role: string                 // e.g. "Coder", "Reviewer", "Support Concierge"
status: 'running' | 'idle' | 'paused' | 'error' | 'needs_approval'
color: string (hex)          // per-agent accent used in avatar + workflow node left-border
model: enum                  // see Models
prompt: string               // system prompt (markdown); persona, scope, boundaries
tools: string[]              // tool ids the runtime may execute (see Tool library)
channels: ('whatsapp'|'telegram'|'slack')[]   // external messaging surfaces
runtime: string              // execution runtime label (prototype shows "OpenClaw")
skills: string[]             // named multi-step procedures combining tools
memory: string[]             // persistent facts retained across sessions
schedule: { mode: 'event'|'cron'|'interval', label: string }
autonomy: 'autonomous' | 'supervised' | 'manual'
guardrails: { costCap: number, rateLimit: string, blocked: string[] }
stats: { tasks: number, tokens: string, cost: number, success: number }
```

### Models
`claude-opus-4` (frontier), `claude-sonnet-4` (balanced), `gpt-4o` (balanced),
`llama-3.3-70b` (local). Each renders a class tag (frontier/balanced/local) with its own color.

### Tool library (id → label, all executed by the runtime)
shell, file_edit, file_read, git, docker, http, web_search, browser, lint, sql, python,
kb_search, email, summarize, chart. Each has a short monospace glyph for compact display.

### Channels
`whatsapp` (#25D366, "W"), `telegram` (#2AABEE, "T"), `slack` (#E01E5A, "S").

### Workflow
```
id, name, status: 'active'|'paused', runs: number, desc: string
nodes: { id, kind: 'trigger'|'agent'|'condition'|'output', label?, agent?, x, y }[]
edges: { from, to, label?, tone?: 'ok'|'bad', loop?: boolean }[]
```
Edges with `loop:true` render dashed and route back (feedback loops). `tone` colors the edge:
ok=green (approved path), bad=red (rejected/escalation path), default=neutral.

### Template
`id, name, tag (category), agents:number, steps:number, accent (hex), desc`.

### Feed event (live monitoring)
A union over `kind`:
- `msg` — inter-agent message: `{ from, to, tone, text, tokens, cost }`
- `tool` — tool call: `{ agent, text, tokens, cost }`
- `channel` — inbound external message: `{ agent, channel, text }`
- `status` — lifecycle line: `{ agent, text }`
Each carries a `t` timestamp (HH:MM:SS, mono).

### Chat thread (per channel)
`{ agent, who, handle, msgs: [{ side:'them'|'agent', t, text, tag? }] }`. `tag` annotates an
agent message with what produced it (e.g. "KB + job lookup", "6 sources · cited").

---

## Screens / Views

### 1. Mission Control (`view-dashboard.jsx`)
**Purpose:** Fleet overview — see every agent's status, today's spend, and jump into any agent.
**Layout:**
- View header: title "Mission Control", subtitle; actions = "Workflows" (ghost) + "New agent" (accent).
- **Stat row:** 4 equal cards (`grid-template-columns: repeat(4,1fr)`, `--gap`): Active agents
  (accent value `n/total`), Tasks today, Spend today (`$x of $80 budget`), Msg reliability (with a
  mini sparkbar chart of hourly cost).
- **Roster bar:** left = search input (icon + placeholder "Search agents, roles, prompts…",
  `40px` tall, max-width `420px`); right = segmented filter [All / Running / On channels / Needs attention].
- **Agent grid:** `repeat(auto-fill, minmax(310px,1fr))`. Each **AgentCard** (clickable → detail):
  - Top row: Avatar (42px rounded-square, agent color at 20% bg / 40% border) + name (Space Grotesk
    16/600) + role (dim 12.5) + status dot (right).
  - System-prompt excerpt, clamped to 3 lines (`-webkit-line-clamp:3`), dim.
  - Tool chips (first 4 + "+N"): each chip = mono glyph (accent) + label, surface-2 bg.
  - Footer (top border): model chip (mono) on the left; channel badges (or "internal") on the right.
  - Hover: lift `-2px`, stronger border, shadow.
  - Final card is a dashed "Create agent" tile.
**Behavior:** search filters by name/role/prompt; segmented filter narrows by status/channel/attention.
Clicking a card opens that agent's detail view.

### 2. Agent Detail & Configuration (`view-agent.jsx`)
**Purpose:** The deep configuration surface — everything about how one agent behaves and operates.
**Layout:**
- Breadcrumb ("Agents › {name}").
- **Hero row:** Avatar (56px) + editable inline name (Space Grotesk 24/600, `field-sizing:content`)
  with a status pill beside it + editable inline role beneath. Right cluster: runtime tag
  (mono, accent, e.g. "OpenClaw") + "Run" (ghost) + "Save changes / Saved" (accent when dirty).
- **Two-column body** (`228px` sticky tab rail + content panel):
  - **Tab rail:** Personality, Tools, Memory, Schedule, Skills, Interaction rules, Guardrails — each
    an icon+label row; active = surface-3 bg + accent icon. Below it a "mini stats" card (Tasks /
    Tokens / Cost / Success in a 2×2 grid).
  - **Content panel:** a ConfigCard (icon + title + subtitle header, then body) per tab:
    - **Personality:** large system-prompt textarea (labeled "markdown · SOUL.md", 7 rows); model
      picker (2-col grid of selectable cards, each with a colored class tag); channel picker (toggle
      buttons with channel badge + check when on).
    - **Tools:** responsive grid of toggle chips (glyph + label + +/✓ state box). On = accent-tinted.
    - **Memory:** list of facts (accent bullet + text + delete ✕), "Add fact" action, and a mono
      meta line ("Last consolidated 2h ago · 3 facts · ~120 tokens"). Labeled MEMORY.md.
    - **Schedule:** 3 mode cards (Event-driven / Cron / Interval); choosing Cron reveals a mono cron
      input, Interval reveals an interval input; a "Next wake" summary line.
    - **Skills:** list of skill rows (zap icon + name + "N steps · uses ToolA, ToolB" + chevron).
    - **Interaction rules:** autonomy radio cards (Autonomous / Supervised / Manual) + a list of
      capability rows each with a Switch (Send messages to other agents, Call external tools, Message
      a human on a channel, Deploy to production).
    - **Guardrails:** cost cap ($ affixed input) + rate-limit input side by side; "Blocked actions"
      as red ✕ chips + an "Add" chip; a spend meter (today's cost / cap) with a gradient fill.
  - **Delete:** the hero action row includes a trash icon that opens a confirmation popover
    ("Delete {name}? This removes its config, memory, and schedules." → Cancel / Delete agent). This
    completes the CRUD's destroy operation. In production this is a DELETE that also tears down the
    agent's schedules and channel webhooks.
**Behavior:** all fields are live-editable local state; editing flips the Save button to an active
"Save changes". Switching `agentId` resets the form. (In production: load agent, PATCH on save.)

### 3. Workflow Builder (`view-workflow.jsx`)
**Purpose:** Compose agents into a runnable multi-agent graph with conditions and feedback loops.
**Layout:**
- Header with a segmented selector to switch between workflows (Dev Environment / Research Pipeline /
  Support Triage).
- A meta bar: status pill + run count + one-line description; right side tools: "Add node",
  "Add condition", "Test run" (accent; toggles to "Running…").
- **Two layout modes** (a product setting; prototype exposed it as a tweak):
  - **Node canvas (default):** a `1280×520` absolutely-positioned canvas inside a scrollable framed
    area (`height: min(560px,68vh)`) with a dotted-grid background. Nodes are draggable
    (mouse-drag updates x/y in state). Node types:
    - *Agent node* (`188px`, left-border in agent color): avatar + name/role + status dot, plus a row
      of tool glyphs and channel badges. In/out ports on the sides.
    - *Trigger / Condition / Output nodes*: a small uppercase mono tag (Trigger/Condition/Output) +
      a label. Condition nodes are amber-tinted.
    - **Edges** are SVG bezier curves with arrowheads. ok=green, bad=red, neutral=white-ish. `loop`
      edges are dashed and route down-and-around to a node to their left (feedback). Edge labels
      render as small mono pills at the midpoint (e.g. "diff", "approved", "rejected · feedback").
  - **Pipeline (vertical):** the same nodes linearized top-to-bottom as numbered stages (01, 02…),
    each a full-width row; connectors between stages show the edge labels. Good for linear reading.
- Hint line under the canvas explaining drag + dashed-loop semantics.
**Reference workflow — "Dev Environment" (the PRD's example):**
`Push to branch → Atlas (Coder) → Sentry (Reviewer) → [Approved?] →(approved) Vector (Deployer) →
Shipped to staging`, with a dashed red loop `[Approved?] →(rejected · feedback) Atlas`. This loop is
the key thing to get right — it demonstrates conditional routing + agent-to-agent feedback.

### 4. Templates (`view-templates.jsx`)
**Purpose:** Start from a pre-built multi-agent workflow.
**Layout:** category filter pills (All + tags) over a card grid (`minmax(330px,1fr)`). Each template
card: a header "art" band (diagonal stripes + a row of connected node dots tinted by the template's
accent + a category tag chip), title, description, a meta row ("N agents", "N steps"), and a footer
with "Preview" (soft) + "Use template" (accent). 6 templates: Dev Environment, Research Pipeline,
Support Triage, Content Factory, Data ETL & Report, Incident Response.
**Behavior:** filter narrows the grid; "Use template" navigates to the Workflow Builder (in
production: clones the template into a new editable workflow).

### 5. Live Monitoring (`view-monitoring.jsx`)
**Purpose:** Real-time observability — what every agent is doing, what they say to each other, and cost.
**Layout:** header with a "Live / Paused" toggle (pulsing green dot when live). Two columns
(`1fr / 320px`):
- **Main feed:** a segmented filter [All activity / Agent messages / Channels / Tool calls] over a
  scrolling feed (`max-height: 64vh`). Row types:
  - *msg* — a bordered card, left-border colored by tone (green approved / red feedback / neutral
    handoff): route line "Avatar From → Avatar To" + a tone badge, the message text, and a mono
    `"N tok · $0.0xx"` cost line.
  - *channel* — accent-left-border card: channel badge + "inbound → Agent" + the message.
  - *tool* — a single line: avatar + agent name + a mono `code` chip of the call + cost.
  - *status* — a dim line with a pulsing dot.
  - Each row is prefixed by a mono timestamp column.
- **Side column:** a **"Tasks in progress"** card (per-task rows: agent avatar + task name + percent +
  a colored progress meter), a "Token & cost · today" card (big $ metric + sparkbar + tokens/budget
  split); "Agents live" card (avatar + name/role + status + per-agent cost); "Message reliability"
  card (an SVG donut ring at 99.2% + "412 delivered · 3 retried · 0 lost").
**Behavior:** when Live, a timer prepends new synthetic events every ~3.2s (cap 40). In production
this is a websocket/SSE stream; the filter and the live/pause control are real.

### 6. Channel Chat (`view-chat.jsx`)
**Purpose:** Show what it's like to talk to an agent through a real external messenger.
**Layout:** header segmented [WhatsApp / Telegram / Slack]. Two columns (`380px` phone + flexible side):
- **Phone frame** (`.cx-phone`, `600px` tall, `26px` radius): a messenger-style top bar (back chevron,
  agent avatar, name + "agent · role" with a live dot, a colored channel mark square), a threaded
  message area (their bubbles left/neutral, agent bubbles right/accent-tinted; agent bubbles can show
  a small mono "tag" of what produced the reply + time + check), and a compose bar (rounded input +
  channel-colored circular send button).
- **Side column:** a "connection" card (channel glyph + "Connected · webhook live") with a vertical
  route diagram (Inbound message → Agent · runtime → Memory + tools applied → Reply sent), and a
  "This agent" card (avatar, role, status pill, full tool-chip list, and one remembered fact).
**Behavior:** switching channel swaps the thread + the bound agent. Compose is cosmetic in the
prototype; in production it posts to the channel webhook → runtime → agent.

---

## Interactions & Behavior (cross-cutting)
- **Navigation:** sidebar sets the active view; agent cards deep-link into Agent Detail; "Use
  template" and "Workflows" buttons navigate to the Workflow Builder.
- **Status semantics:** `running`/`active` pulse green; `needs_approval` and `error` pulse (warn/bad);
  `paused` is warn steady; `idle` is faint. The pulse is a CSS ping ring — see `@keyframes y-pulse`.
- **Hover/active:** cards lift + shadow; nav/tab items get surface-3 bg + accent icon; buttons have
  ghost/soft/accent variants (accent has a glow).
- **Focus:** inputs/textarea move border to accent and lighten background on focus.
- **Drag:** workflow nodes are draggable on the canvas (pointer math in `WfNode`), clamped to ≥0.
- **Live tick:** monitoring feed auto-prepends events on an interval while "Live".
- **Theme:** `data-theme="dark|light"` + `data-density="comfortable|compact"` on the root toggle the
  token sets. `--accent` is a single overridable custom property.
- **Responsive:** under `1080px`, stat row → 2 cols, monitoring/chat/agent-detail grids collapse to a
  single column, the agent-detail tab rail becomes a horizontal wrap, mini-stats hide.

## State Management
- **Shell:** `view`, `agentId`, theme/density/accent/sidebar (workspace/user preferences in prod).
- **Dashboard:** `q` (search), `filter`.
- **Agent detail:** full editable copy of the agent + `tab` + `dirty` flag.
- **Workflow:** selected `wfId`, node positions (`nodes`), `running` flag.
- **Templates:** `cat` filter.
- **Monitoring:** `live`, `feed` (capped list), `filter`; interval timer when live.
- **Chat:** selected `channel` (+ derived thread/agent), compose `draft`.
Data fetching in production: list/get/patch agents; list/get/run workflows; list templates; subscribe
to a live activity stream; channel webhook in/out.

## Assets
No external image assets. All iconography is inline stroked SVG (24×24, `currentColor`, 2px stroke) —
see the `ICON_PATHS` map in `components.jsx`; port it as an icon component or swap for your codebase's
icon set (e.g. Lucide, which these closely resemble). Avatars and channel marks are CSS (initials /
letters), no images. Fonts are Google Fonts: Space Grotesk, IBM Plex Sans, JetBrains Mono.

## Files (in `design/`)
- `Yuno.html` — entry / script load order
- `styles.css` — **all tokens + component styles (source of truth)**
- `data.jsx` — domain data shapes / sample content
- `components.jsx` — shared primitives + icon set
- `view-dashboard.jsx` — Mission Control
- `view-agent.jsx` — Agent Detail & Configuration
- `view-workflow.jsx` — Workflow Builder (canvas + pipeline)
- `view-templates.jsx` — Templates gallery
- `view-monitoring.jsx` — Live Monitoring
- `view-chat.jsx` — Channel Chat
- `tweaks-panel.jsx` — prototype-only theming panel (**do not port**)

## How to use this with Claude Code
1. Open this `design_handoff_yuno/` folder in VS Code.
2. Open it in Claude Code and start with a prompt like:
   *"Read README.md and the files in design/. Recreate this UI in <my stack>. Start with the app
   shell + Mission Control, then we'll go screen by screen. Use the design tokens exactly."*
3. Build screen-by-screen; keep `styles.css` open as the token reference.
4. Wire the data model to your real agent runtime and replace the mock data in `data.jsx`.
