import { useEffect, useRef, useState, type ReactNode } from "react";
import { motion } from "framer-motion";
import { Search } from "lucide-react";

export type Cmd = { id: string; label: string; group: string; icon?: ReactNode; run: () => void };

// Palette de commandes (Ctrl+K) : recherche floue, flèches, Entrée, Échap ; le focus revient à l'élément d'origine.
export function Palette({ open, onClose, cmds }: { open: boolean; onClose: () => void; cmds: Cmd[] }) {
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const back = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (open) { back.current = document.activeElement as HTMLElement; setQ(""); setSel(0); }
    else back.current?.focus?.();
  }, [open]);
  const s = q.toLowerCase();
  const flou = (l: string) => { let i = 0; for (const ch of l.toLowerCase()) if (ch === s[i]) i++; return i === s.length; };
  const items = cmds.filter((c) => flou(c.label));
  const exec = (c?: Cmd) => { if (!c) return; onClose(); c.run(); };
  let last = "";
  return (
    // sans animation de sortie : la fermeture ne dépend jamais d'une image d'animation (fiable sur Échap)
    open && (
        <motion.div key="fond" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.12 }}
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 px-4 pt-[12vh]" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
          <motion.div role="dialog" aria-modal="true" aria-label="Palette de commandes"
            initial={{ opacity: 0, scale: 0.97, y: -6 }} animate={{ opacity: 1, scale: 1, y: 0 }}
            transition={{ type: "spring", stiffness: 500, damping: 36 }}
            className="w-full max-w-lg overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl">
            <div className="flex items-center gap-2 border-b border-line px-3">
              <Search aria-hidden className="size-4 text-muted" />
              <input autoFocus aria-label="Rechercher une commande" role="combobox" aria-expanded="true" aria-controls="pal-liste"
                aria-activedescendant={items[sel] ? `pal-${items[sel].id}` : undefined} value={q} placeholder="Commande ou conversation…"
                onChange={(e) => { setQ(e.target.value); setSel(0); }}
                onKeyDown={(e) => {
                  if (e.key === "ArrowDown") { e.preventDefault(); setSel((x) => Math.min(x + 1, items.length - 1)); }
                  else if (e.key === "ArrowUp") { e.preventDefault(); setSel((x) => Math.max(x - 1, 0)); }
                  else if (e.key === "Enter") { e.preventDefault(); exec(items[sel]); }
                  else if (e.key === "Escape") onClose();
                }}
                className="w-full bg-transparent py-3 text-sm placeholder:text-muted focus:outline-none" />
              <kbd className="rounded border border-line px-1 text-[11px] text-muted">Échap</kbd>
            </div>
            <ul id="pal-liste" role="listbox" className="max-h-80 overflow-y-auto p-1.5">
              {!items.length && <li className="px-3 py-6 text-center text-sm text-muted">Aucune commande.</li>}
              {items.map((c, i) => {
                const head = c.group !== last; last = c.group;
                return (
                  <li key={c.id} role="presentation">
                    {head && <div className="px-2 pt-2 pb-1 text-[11px] font-semibold tracking-wide text-muted uppercase" aria-hidden>{c.group}</div>}
                    <div id={`pal-${c.id}`} role="option" aria-selected={i === sel} onMouseEnter={() => setSel(i)} onClick={() => exec(c)}
                      className={`flex cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-sm ${i === sel ? "bg-accent-soft text-ink" : ""}`}>
                      <span className="text-muted">{c.icon}</span><span dir="auto" className="truncate">{c.label}</span>
                    </div>
                  </li>
                );
              })}
            </ul>
          </motion.div>
        </motion.div>
    )
  );
}
