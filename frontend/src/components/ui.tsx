// Shared presentational primitives, using the design's token classes.
import type { ReactNode } from "react";
import type { AgentStatus, Channel, Tone } from "../lib/types";

export const CHANNELS: Record<Channel, { label: string; color: string; glyph: string }> = {
  whatsapp: { label: "WhatsApp", color: "#25D366", glyph: "W" },
  telegram: { label: "Telegram", color: "#2AABEE", glyph: "T" },
  slack: { label: "Slack", color: "#E01E5A", glyph: "S" },
};

const STATUS_COLOR: Record<AgentStatus, string> = {
  running: "var(--ok)",
  idle: "var(--faint)",
  paused: "var(--warn)",
  error: "var(--bad)",
  needs_approval: "var(--warn)",
};

const TONE_COLOR: Record<Tone, string> = {
  ok: "var(--ok)",
  bad: "var(--bad)",
  neutral: "var(--dim)",
};

export function Btn({
  children,
  variant = "ghost",
  onClick,
  disabled,
}: {
  children: ReactNode;
  variant?: "ghost" | "soft" | "accent";
  onClick?: () => void;
  disabled?: boolean;
}) {
  return (
    <button className={`y-btn y-btn--${variant}`} onClick={onClick} disabled={disabled}>
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`y-card ${className}`}>{children}</div>;
}

export function StatusDot({ status }: { status: AgentStatus }) {
  const pulses = status === "running" || status === "error" || status === "needs_approval";
  return (
    <span
      className={`y-dot ${pulses ? "y-dot--pulse" : ""}`}
      style={{ background: STATUS_COLOR[status] }}
      title={status.replace("_", " ")}
    />
  );
}

export function Pill({ children, tone = "neutral" }: { children: ReactNode; tone?: Tone }) {
  return (
    <span className="y-pill" style={{ color: TONE_COLOR[tone], borderColor: TONE_COLOR[tone] }}>
      {children}
    </span>
  );
}

export function Avatar({ name, color, size = 42 }: { name: string; color: string; size?: number }) {
  const initials = name.slice(0, 2).toUpperCase();
  return (
    <span
      className="y-avatar"
      style={{
        width: size,
        height: size,
        background: `color-mix(in oklch, ${color} 20%, transparent)`,
        border: `1px solid color-mix(in oklch, ${color} 40%, transparent)`,
        color,
        fontSize: size * 0.34,
      }}
    >
      {initials}
    </span>
  );
}

export function ChannelBadge({ channel }: { channel: Channel }) {
  const c = CHANNELS[channel];
  return (
    <span className="y-chanbadge" style={{ background: c.color }} title={c.label}>
      {c.glyph}
    </span>
  );
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div className="y-seg">
      {options.map((o) => (
        <button
          key={o.value}
          className={`y-seg__item ${o.value === value ? "is-active" : ""}`}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function ModelChip({ model }: { model: string }) {
  return <span className="y-modelchip">{model}</span>;
}
