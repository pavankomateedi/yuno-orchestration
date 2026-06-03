// view-chat.jsx — External channel chat (WhatsApp / Telegram / Slack).

function ChatBubble({ m, channel }) {
  const isAgent = m.side === 'agent';
  return (
    <div className={'cx-row ' + (isAgent ? 'cx-agent' : 'cx-them')}>
      <div className={'cx-bubble cx-' + channel + (isAgent ? ' cx-bubble-agent' : '')}>
        {m.text}
        <div className="cx-meta">{m.tag && <span className="cx-tag"><Icon name="zap" size={10} />{m.tag}</span>}<span className="cx-time">{m.t}{isAgent && <Icon name="check" size={11} />}</span></div>
      </div>
    </div>
  );
}

function PhoneFrame({ channel, thread, agent }) {
  const c = CHANNELS[channel];
  const [draft, setDraft] = React.useState('');
  return (
    <div className={'cx-phone cx-phone-' + channel}>
      <div className="cx-topbar" style={{ '--cc': c.color }}>
        <Icon name="chevR" size={16} style={{ transform: 'scaleX(-1)' }} />
        <Avatar agent={agent} size={30} />
        <div className="cx-topbar-id">
          <b>{agent.name}</b>
          <span><StatusDot status="running" size={6} />agent · {agent.role}</span>
        </div>
        <span className="cx-chanmark" style={{ background: c.color }}>{c.glyph}</span>
      </div>
      <div className="cx-thread">
        <div className="cx-daystamp">{c.label} · today</div>
        {thread.msgs.map((m, i) => <ChatBubble key={i} m={m} channel={channel} />)}
      </div>
      <div className="cx-compose">
        <input value={draft} onChange={e => setDraft(e.target.value)} placeholder={`Message ${agent.name}…`} />
        <button className="cx-send" style={{ background: c.color }} onClick={() => setDraft('')}><Icon name="send" size={16} /></button>
      </div>
    </div>
  );
}

function ChannelChat() {
  const [channel, setChannel] = React.useState('whatsapp');
  const thread = CHAT_THREADS[channel];
  const agent = AGENTS.find(a => a.id === thread.agent);

  return (
    <div className="y-view y-chatview">
      <ViewHead title="Channel Chat" sub="Talk to an agent the way a real user would — through an external messaging app.">
        <Segmented value={channel} onChange={setChannel} options={Object.keys(CHANNELS).map(k => ({ value: k, label: CHANNELS[k].label }))} />
      </ViewHead>

      <div className="y-chat-grid">
        <PhoneFrame channel={channel} thread={thread} agent={agent} />

        <div className="y-chat-side">
          <Card className="y-chat-card">
            <div className="y-chat-conn">
              <span className="y-chat-conn-glyph" style={{ background: CHANNELS[channel].color }}>{CHANNELS[channel].glyph}</span>
              <div><b>{CHANNELS[channel].label}</b><span className="y-chat-conn-status"><StatusDot status="running" size={6} />Connected · webhook live</span></div>
            </div>
            <div className="y-chat-route">
              <div className="y-chat-route-step"><ChannelBadge id={channel} size={18} /><span>Inbound message</span></div>
              <span className="y-chat-route-arrow"><Icon name="chevD" size={14} /></span>
              <div className="y-chat-route-step"><Avatar agent={agent} size={22} /><span>{agent.name} · {agent.runtime} runtime</span></div>
              <span className="y-chat-route-arrow"><Icon name="chevD" size={14} /></span>
              <div className="y-chat-route-step"><Icon name="memory" size={16} /><span>Memory + tools applied</span></div>
              <span className="y-chat-route-arrow"><Icon name="chevD" size={14} /></span>
              <div className="y-chat-route-step"><Icon name="send" size={15} /><span>Reply sent to channel</span></div>
            </div>
          </Card>

          <Card className="y-chat-card">
            <h4>This agent</h4>
            <div className="y-chat-agent">
              <Avatar agent={agent} size={36} />
              <div><b>{agent.name}</b><span>{agent.role}</span></div>
              <StatusPill status={agent.status} />
            </div>
            <div className="y-chat-agenttools">
              {agent.tools.map(t => <span key={t} className="y-tool-chip"><em>{TOOL_LIB[t].glyph}</em>{TOOL_LIB[t].label}</span>)}
            </div>
            <p className="y-chat-agentmem"><Icon name="memory" size={13} />Remembers: {agent.memory[0].toLowerCase()}</p>
          </Card>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { ChannelChat });
