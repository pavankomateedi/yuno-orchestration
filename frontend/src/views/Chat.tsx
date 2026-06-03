import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import type { Channel } from "../lib/types";
import { CHANNELS, Segmented } from "../components/ui";

interface Bubble {
  side: "them" | "agent";
  text: string;
  tag?: string;
}

export function Chat() {
  const [channel, setChannel] = useState<Channel>("slack");
  const [bindings, setBindings] = useState<Record<string, string | null>>({});
  const [threads, setThreads] = useState<Record<string, Bubble[]>>({});
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.channelBindings().then(setBindings);
  }, []);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [threads, channel]);

  const agentId = bindings[channel];
  const msgs = threads[channel] ?? [];
  const c = CHANNELS[channel];

  const send = async () => {
    const text = draft.trim();
    if (!text || sending) return;
    setDraft("");
    setThreads((t) => ({ ...t, [channel]: [...(t[channel] ?? []), { side: "them", text }] }));
    setSending(true);
    try {
      const reply = await api.sendInbound(channel, "you", text);
      setThreads((t) => ({
        ...t,
        [channel]: [...(t[channel] ?? []), { side: "agent", text: reply.text, tag: reply.status }],
      }));
    } catch {
      setThreads((t) => ({
        ...t,
        [channel]: [...(t[channel] ?? []), { side: "agent", text: "(no agent connected to this channel)" }],
      }));
    } finally {
      setSending(false);
    }
  };

  return (
    <div>
      <header className="y-viewhead">
        <div>
          <h1>Channel Chat</h1>
          <p className="y-sub">Talk to an agent through a real external messenger.</p>
        </div>
        <Segmented
          value={channel}
          onChange={setChannel}
          options={[
            { value: "slack", label: "Slack" },
            { value: "whatsapp", label: "WhatsApp" },
            { value: "telegram", label: "Telegram" },
          ]}
        />
      </header>

      <div className="cx-grid">
        <div className="cx-phone">
          <div className="cx-phone__bar">
            <span className="y-chanbadge" style={{ background: c.color }}>{c.glyph}</span>
            <div>
              <div className="cx-phone__name">{agentId ?? "no agent"}</div>
              <div className="cx-phone__sub">agent · {c.label}</div>
            </div>
          </div>
          <div className="cx-thread">
            {msgs.length === 0 && <div className="y-empty">Send a message to start the conversation.</div>}
            {msgs.map((m, i) => (
              <div key={i} className={`cx-bubble cx-bubble--${m.side}`}>
                {m.text}
                {m.tag && <span className="cx-bubble__tag">{m.tag}</span>}
              </div>
            ))}
            <div ref={endRef} />
          </div>
          <div className="cx-compose">
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && send()}
              placeholder={`Message ${agentId ?? "agent"}…`}
            />
            <button className="cx-send" style={{ background: c.color }} onClick={send} disabled={sending}>
              →
            </button>
          </div>
        </div>

        <div className="cx-side">
          <div className="y-card">
            <div className="cx-conn">
              <span className="y-chanbadge" style={{ background: c.color }}>{c.glyph}</span>
              <span>Connected · {agentId ? "webhook live" : "no agent bound"}</span>
            </div>
            <div className="cx-route">
              <div>Inbound message</div>
              <div>→ Agent · runtime</div>
              <div>→ Memory + tools applied</div>
              <div>→ Reply sent</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
