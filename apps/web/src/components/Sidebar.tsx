import { useEffect, useState } from "react";
import { Check, MessageSquare, Pencil, Plus, Search, Trash2, X } from "lucide-react";
import { api, type Conv } from "../api";

const GROUPES = ["Aujourd'hui", "Hier", "7 derniers jours", "Plus ancien"];
function groupe(iso: string) {
  const d = new Date(iso), j = new Date(); j.setHours(0, 0, 0, 0);
  const ecart = (j.getTime() - new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()) / 86400000;
  return ecart <= 0 ? 0 : ecart === 1 ? 1 : ecart <= 7 ? 2 : 3;
}

export function Sidebar({ convs, currentId, onOpen, onNew, onRename, onDelete }: {
  convs: Conv[]; currentId: string | null; onOpen: (c: Conv) => void; onNew: () => void;
  onRename: (c: Conv, titre: string) => void; onDelete: (c: Conv) => void;
}) {
  const [q, setQ] = useState("");
  const [trouves, setTrouves] = useState<Set<string> | null>(null);
  const [edit, setEdit] = useState<string | null>(null);
  const [titre, setTitre] = useState("");
  const [suppr, setSuppr] = useState<string | null>(null);

  useEffect(() => { // recherche plein texte côté serveur (titres et messages de SES conversations)
    const s = q.trim();
    if (!s) { setTrouves(null); return; }
    const t = setTimeout(async () => {
      try { setTrouves(new Set((await api<{ conversation_id: string }[]>("/api/conversations/recherche", { q: s })).map((c) => c.conversation_id))); }
      catch { setTrouves(null); }
    }, 250);
    return () => clearTimeout(t);
  }, [q]);

  const liste = convs.filter((c) => !trouves || trouves.has(c.id));
  let last = -1;
  return (
    <div className="flex h-full flex-col">
      <div className="space-y-2 p-3">
        <button onClick={onNew} className="flex w-full items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-sm font-medium hover:bg-surface-3">
          <Plus aria-hidden className="size-4 shrink-0" /> <span className="whitespace-nowrap">Nouvelle conversation</span>
          <kbd className="ms-auto hidden rounded border border-line px-1 text-[10px] whitespace-nowrap text-muted sm:inline">Ctrl K</kbd>
        </button>
        <div className="relative">
          <Search aria-hidden className="pointer-events-none absolute start-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <label htmlFor="recherche" className="sr-only">Rechercher dans les conversations</label>
          <input id="recherche" type="search" dir="auto" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Rechercher…" maxLength={100}
            className="w-full rounded-lg border border-line-strong bg-surface py-1.5 ps-8 pe-2 text-sm placeholder:text-muted focus:border-accent focus:outline-none" />
        </div>
      </div>
      <nav aria-label="Conversations" className="flex-1 overflow-y-auto px-2 pb-3">
        {!liste.length && <p className="px-2 py-4 text-sm text-muted">{q ? "Aucun résultat." : "Aucune conversation."}</p>}
        <ul>
          {liste.map((c) => {
            const g = groupe(c.maj); const head = g !== last; last = g;
            const actif = c.id === currentId;
            return (
              <li key={c.id}>
                {head && <h2 className="px-2 pt-3 pb-1 text-[11px] font-semibold tracking-wide text-muted uppercase">{GROUPES[g]}</h2>}
                {edit === c.id ? (
                  <form className="flex items-center gap-1 px-1 py-0.5" onSubmit={(e) => { e.preventDefault(); if (titre.trim()) onRename(c, titre.trim()); setEdit(null); }}>
                    <label htmlFor={`t-${c.id}`} className="sr-only">Nouveau titre</label>
                    <input id={`t-${c.id}`} autoFocus dir="auto" value={titre} maxLength={120} onChange={(e) => setTitre(e.target.value)}
                      onKeyDown={(e) => e.key === "Escape" && setEdit(null)} className="min-w-0 flex-1 rounded-md border border-accent bg-surface px-2 py-1 text-sm focus:outline-none" />
                    <button type="submit" aria-label="Enregistrer le titre" className="rounded p-1 hover:bg-surface-3"><Check aria-hidden className="size-4" /></button>
                    <button type="button" aria-label="Annuler" onClick={() => setEdit(null)} className="rounded p-1 hover:bg-surface-3"><X aria-hidden className="size-4" /></button>
                  </form>
                ) : suppr === c.id ? (
                  <div className="flex items-center gap-1 rounded-lg bg-surface-3 px-2 py-1.5 text-sm" role="group" aria-label="Confirmer la suppression">
                    <span className="flex-1">Supprimer ?</span>
                    <button onClick={() => { onDelete(c); setSuppr(null); }} className="rounded px-2 py-0.5 font-medium text-danger hover:bg-surface">Supprimer</button>
                    <button onClick={() => setSuppr(null)} className="rounded px-2 py-0.5 hover:bg-surface">Annuler</button>
                  </div>
                ) : (
                  <div className={`group flex items-center rounded-lg ${actif ? "bg-accent-soft" : "hover:bg-surface-3"}`}>
                    <button onClick={() => onOpen(c)} aria-current={actif ? "page" : undefined}
                      className="flex min-w-0 flex-1 items-center gap-2 px-2 py-1.5 text-start text-sm">
                      <MessageSquare aria-hidden className={`size-3.5 shrink-0 ${actif ? "text-accent" : "text-muted"}`} />
                      <span dir="auto" className="truncate">{c.titre || "Sans titre"}</span>
                    </button>
                    <div className="flex opacity-100 transition-opacity md:opacity-0 md:group-focus-within:opacity-100 md:group-hover:opacity-100">
                      <button aria-label={`Renommer « ${c.titre || "Sans titre"} »`} onClick={() => { setEdit(c.id); setTitre(c.titre); }} className="rounded p-1.5 text-muted hover:text-ink"><Pencil aria-hidden className="size-3.5" /></button>
                      <button aria-label={`Supprimer « ${c.titre || "Sans titre"} »`} onClick={() => setSuppr(c.id)} className="rounded p-1.5 text-muted hover:text-danger"><Trash2 aria-hidden className="size-3.5" /></button>
                    </div>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </nav>
    </div>
  );
}
