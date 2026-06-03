import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import type { Template } from "../lib/types";
import { Btn } from "../components/ui";

export function Templates({ onUse }: { onUse: () => void }) {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [cat, setCat] = useState("All");

  useEffect(() => {
    api.listTemplates().then(setTemplates);
  }, []);

  const cats = useMemo(() => ["All", ...new Set(templates.map((t) => t.tag))], [templates]);
  const shown = templates.filter((t) => cat === "All" || t.tag === cat);

  return (
    <div>
      <header className="y-viewhead">
        <div>
          <h1>Templates</h1>
          <p className="y-sub">Start from a pre-built multi-agent workflow.</p>
        </div>
      </header>

      <div className="tpl-cats">
        {cats.map((c) => (
          <button key={c} className={`tpl-cat ${cat === c ? "is-active" : ""}`} onClick={() => setCat(c)}>
            {c}
          </button>
        ))}
      </div>

      <div className="tpl-grid">
        {shown.map((t) => (
          <div key={t.id} className="y-card tpl-card">
            <div className="tpl-art" style={{ background: `color-mix(in oklch, ${t.accent} 16%, var(--surface-2))` }}>
              <div className="tpl-art__dots">
                {Array.from({ length: t.steps }).map((_, i) => (
                  <span key={i} style={{ background: t.accent }} />
                ))}
              </div>
              <span className="tpl-tag">{t.tag}</span>
            </div>
            <div className="tpl-card__name">{t.name}</div>
            <p className="tpl-card__desc">{t.desc}</p>
            <div className="tpl-card__meta">
              <span>{t.agents} agents</span>
              <span>{t.steps} steps</span>
            </div>
            <div className="tpl-card__foot">
              <Btn variant="soft">Preview</Btn>
              <Btn variant="accent" onClick={onUse}>Use template</Btn>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
