import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { BarChart3, ClipboardCheck, FileText, Scale, Gavel, LogOut, Menu, MessageSquare, Moon, PanelLeftClose, PanelLeftOpen, Plus, Sun, Wrench, X } from "lucide-react";
import { api, setOnUnauthorized, type Conv, type Me, type Reponse, type Validation, type ValidationResult } from "./api";
import { currentTheme, toggleTheme } from "./theme";
import { Attente, BotMessage } from "./components/Message";
import { Composer } from "./components/Composer";
import { Sidebar } from "./components/Sidebar";
import { Login } from "./components/Login";
import { Palette, type Cmd } from "./components/Palette";
import { Markdown } from "./markdown";
import { Tricolore } from "./components/Tricolore";
import { ProgressPanel } from "./components/ProgressPanel";
import { ValidationInbox } from "./components/ValidationInbox";

const CAS = [
  { agent: "Passation", sous: "Procédure, seuils, dossier et commission", pastille: "bg-bleu", bord: "border-t-bleu", icon: <Gavel aria-hidden className="size-4" />, questions: [
    "Un marché de travaux de 350 000 DT relève-t-il de la procédure simplifiée ?",
    "L'AFI souhaite acquérir 50 ordinateurs. Aide-moi à préparer ce marché."] },
  { agent: "Exécution", sous: "Avancement, retards et pénalités", pastille: "bg-vert", bord: "border-t-vert", icon: <Wrench aria-hidden className="size-4" />, questions: [
    "Le marché est réalisé à 40 % alors que 65 % du délai est écoulé. Analyse la situation."] },
  { agent: "Direction Générale", sous: "Indicateurs et marchés critiques (lecture seule)", pastille: "bg-orange-brule", bord: "border-t-orange", icon: <BarChart3 aria-hidden className="size-4" />, questions: [
    "Présente les marchés les plus critiques pour la Direction Générale."] },
];

type Etat = { pret: boolean | null; etat: string; modele: string };

export default function App() {
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const [convs, setConvs] = useState<Conv[]>([]);
  const [current, setCurrent] = useState<Conv | null>(null);
  const [busy, setBusy] = useState(false);
  const [, force] = useState(0);
  const [toast, setToast] = useState("");
  const [drawer, setDrawer] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [palette, setPalette] = useState(false);
  const [validationsOpen, setValidationsOpen] = useState(false);
  const [theme, setTheme] = useState(currentTheme());
  const [etat, setEtat] = useState<Etat>({ pret: null, etat: "", modele: "" });
  const [voix, setVoix] = useState({ locale: false, max: 30 });
  const input = useRef<HTMLTextAreaElement>(null);
  const fil = useRef<HTMLDivElement>(null);
  const toastT = useRef(0);

  const notify = useCallback((m: string) => { setToast(m); clearTimeout(toastT.current); toastT.current = window.setTimeout(() => setToast(""), 5000); }, []);
  useEffect(() => { setOnUnauthorized(() => setMe(null)); api<Me>("/api/me").then(setMe).catch(() => setMe(null)); }, []);

  useEffect(() => { // état du modèle : prêt / secours / indisponible
    let stop = false;
    const poll = async () => {
      try {
        const [h, i] = await Promise.all([api("/health"), api("/api/info")]);
        if (!stop) setEtat((e) => ({ pret: !!h.pret, etat: e.etat || i.etat_llm || "", modele: i.llm_model || i.llm_provider }));
      } catch { if (!stop) setEtat((e) => ({ ...e, pret: false, etat: "serveur injoignable" })); }
    };
    poll(); const iv = setInterval(poll, 30000);
    return () => { stop = true; clearInterval(iv); };
  }, []);

  useEffect(() => {
    if (!me) return;
    setCurrent(null);
    api<{ conversation_id: string; titre: string; maj: string }[]>("/api/conversations")
      .then((l) => setConvs(l.map((c) => ({ id: c.conversation_id, titre: c.titre, maj: c.maj, messages: null }))))
      .catch((e) => notify(`Erreur : ${e.message}`));
    api("/api/voix/config").then((v) => setVoix({ locale: v.stt_provider === "local", max: v.max_secondes || 30 })).catch(() => {});
  }, [me, notify]);

  useEffect(() => {
    const k = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((p) => !p); } else if (e.key === "Escape") setPalette(false); };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, []);

  useEffect(() => { if (drawer) setTimeout(() => document.getElementById("recherche")?.focus(), 50); }, [drawer]);

  // défilement au début de la dernière réponse (pas au bas du fil : les réponses ont des blocs)
  const nbMsg = current?.messages?.length ?? 0;
  useEffect(() => {
    const last = fil.current?.querySelector("[data-last]");
    last?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  }, [nbMsg, busy]);

  const nouvelle = () => { setCurrent(null); setDrawer(false); setTimeout(() => input.current?.focus()); };
  const ensureConv = () => {
    if (current) return current;
    const c: Conv = { id: crypto.randomUUID(), titre: "", maj: new Date().toISOString(), messages: [] };
    setConvs((l) => [c, ...l]); setCurrent(c); return c;
  };
  const touch = (c: Conv) => { c.maj = new Date().toISOString(); setConvs((l) => [c, ...l.filter((x) => x.id !== c.id)]); force((n) => n + 1); };

  const ouvrir = async (c: Conv) => {
    setDrawer(false); setCurrent(c);
    if (!c.messages) {
      try {
        const d = await api<{ messages: { role: string; contenu: string; donnees?: any }[] }>(`/api/conversations/${encodeURIComponent(c.id)}`);
        c.messages = d.messages.map((m) => m.role === "user" ? { role: "user" as const, contenu: m.contenu }
          : { role: "assistant" as const, data: (m.donnees && m.donnees.affichage) || { reponse: m.contenu, etiquette: "interne" } });
      } catch (e) { c.messages = []; notify(`Erreur : ${(e as Error).message}`); }
      force((n) => n + 1);
    }
  };

  const send = async (text: string): Promise<boolean> => {
    if (busy) return false;
    const c = ensureConv();
    c.messages ??= [];
    const historique = c.messages.map((m) => ({ role: m.role, contenu: m.role === "user" ? m.contenu : m.data.reponse || "" })).slice(-12);
    if (!c.titre) c.titre = text.slice(0, 60);
    c.messages.push({ role: "user", contenu: text });
    setBusy(true); touch(c);
    try {
      const r = await api<Reponse>("/api/chat", { conversation_id: c.id, historique, message: text });
      c.messages.push({ role: "assistant", data: { ...r, question: text } });
      if (r.chemin) setEtat((e) => ({ ...e, etat: r.chemin === "llm" ? "LLM local actif" : r.chemin === "deterministe" ? e.etat : "mode secours" }));
      if (r.validations?.length) notify("Validation humaine requise (N2) : voir la carte dans la réponse.");
    } catch (e) { c.messages.push({ role: "assistant", data: { erreur: (e as Error).message } }); }
    setBusy(false); touch(c);
    input.current?.focus();
    const lastMessage = c.messages.at(-1);
    return lastMessage?.role === "assistant" && !lastMessage.data.erreur;
  };

  const consulterHistorique = (marketId: string) =>
    send(`Consulter l'historique des relevés d'avancement physique pour ${marketId}.`);

  const validationResult = (validation: Validation, result: ValidationResult) => {
    if (validation.outil !== "record_physical_progress" || result.statut !== "executee") return;
    const preview = validation.apercu;
    if (preview && typeof preview === "object" && "marche_id" in preview &&
        typeof preview.marche_id === "string") {
      void consulterHistorique(preview.marche_id);
    }
  };

  const upload = async (f: File) => {
    const c = ensureConv();
    c.messages ??= [];
    if (!c.titre) c.titre = f.name;
    c.messages.push({ role: "user", contenu: `Pièce jointe : ${f.name}` });
    setBusy(true); touch(c);
    const fd = new FormData(); fd.append("fichier", f);
    try {
      const r = await api("/api/upload", fd);
      c.messages.push({ role: "assistant", data: { reponse: `**Fichier importé** : ${r.fichier}\n\n${r.message}`, etiquette: "interne", agent: "passation",
        validations: r.validation ? [r.validation] : [], outils: [{ outil: "import_file", agent: "passation", statut: r.statut }] } });
      if (r.validation) notify("Validation humaine requise (N2) : voir la carte dans la réponse.");
    } catch (e) { c.messages.push({ role: "assistant", data: { erreur: (e as Error).message } }); }
    setBusy(false); touch(c);
  };

  const renommer = async (c: Conv, titre: string) => {
    try { await api(`/api/conversations/${encodeURIComponent(c.id)}`, { titre }, "PATCH"); c.titre = titre; force((n) => n + 1); notify("Conversation renommée."); }
    catch (e) { notify(`Erreur : ${(e as Error).message}`); }
  };
  const supprimer = async (c: Conv) => {
    try {
      if (c.messages === null || c.messages.length) await api(`/api/conversations/${encodeURIComponent(c.id)}`, null, "DELETE");
      setConvs((l) => l.filter((x) => x.id !== c.id)); if (current?.id === c.id) setCurrent(null); notify("Conversation supprimée.");
    } catch (e) { notify(`Erreur : ${(e as Error).message}`); }
  };
  const deconnexion = async () => { await api("/api/logout", {}).catch(() => {}); setMe(null); setConvs([]); setCurrent(null); };
  const basculerTheme = () => setTheme(toggleTheme());

  const cmds: Cmd[] = useMemo(() => [
    { id: "new", group: "Actions", label: "Nouvelle conversation", icon: <Plus className="size-4" />, run: nouvelle },
    { id: "theme", group: "Actions", label: theme === "dark" ? "Thème clair" : "Thème sombre", icon: theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />, run: basculerTheme },
    { id: "out", group: "Actions", label: "Se déconnecter", icon: <LogOut className="size-4" />, run: deconnexion },
    ...CAS.flatMap((g) => g.questions.map((q, i) => ({ id: `cas-${g.agent}-${i}`, group: `Démo · ${g.agent}`, label: q, icon: <FileText className="size-4" />, run: () => send(q) }))),
    ...convs.slice(0, 20).map((c) => ({ id: `c-${c.id}`, group: "Conversations", label: c.titre || "Sans titre", icon: <MessageSquare className="size-4" />, run: () => ouvrir(c) })),
  ], [convs, theme, busy, current]); // eslint-disable-line react-hooks/exhaustive-deps

  if (me === undefined) return <div className="flex h-full items-center justify-center" role="status"><span className="sr-only">Chargement…</span><div className="size-6 animate-spin rounded-full border-2 border-line border-t-accent" /></div>;
  if (me === null) return <Login onLogged={setMe} />;

  const couleur = etat.pret === null ? "bg-line-strong" : !etat.pret ? "bg-orange" : etat.etat === "mode secours" ? "bg-orange-brule" : "bg-vert";
  const libelleEtat = etat.pret === null ? "état inconnu" : !etat.pret ? (etat.etat || "modèles en préparation") : etat.etat || "prêt";
  const side = <Sidebar convs={convs} currentId={current?.id ?? null} onOpen={ouvrir} onNew={nouvelle} onRename={renommer} onDelete={supprimer} />;

  return (
    <div className="flex h-full flex-col">
      <a href="#saisie" className="sr-only focus:not-sr-only focus:fixed focus:start-2 focus:top-2 focus:z-50 focus:rounded-lg focus:bg-surface focus:px-3 focus:py-2">Aller à la saisie</a>
      <header className="translucide relative z-10 flex h-16 shrink-0 items-center gap-2 border-b border-line px-3 lg:h-[88px] lg:px-5">
        <button className="rounded-lg p-2 text-muted hover:bg-surface-3 lg:hidden" aria-label="Ouvrir les conversations" aria-expanded={drawer} onClick={() => setDrawer(true)}><Menu aria-hidden className="size-5" /></button>
        <button className="hidden rounded-lg p-2 text-muted hover:bg-surface-3 lg:block" aria-label={collapsed ? "Déplier la barre latérale" : "Replier la barre latérale"} aria-expanded={!collapsed} onClick={() => setCollapsed(!collapsed)}>
          {collapsed ? <PanelLeftOpen aria-hidden className="size-5" /> : <PanelLeftClose aria-hidden className="size-5" />}
        </button>
        <img src="/static/brand/logo-afi.png" alt="AFI" className="h-10 w-auto rounded-lg bg-white p-0.5 lg:h-14" />
        <span aria-hidden className="mx-1.5 hidden h-11 w-px bg-line sm:block" />
        <span aria-hidden className="hidden size-11 shrink-0 place-items-center rounded-2xl bg-linear-to-br from-bleu to-bleu-fonce text-white shadow-sm md:grid"><Scale className="size-5" /></span>
        <div className="hidden min-w-0 sm:block">
          <h1 className="truncate text-base font-bold tracking-wider text-bleu-fonce uppercase lg:text-2xl dark:text-ink">Agent des marchés publics</h1>
          <div className="mt-0.5 flex items-center gap-2"><Tricolore /><p className="hidden truncate text-xs text-muted lg:block lg:text-sm">Passation, exécution et pilotage des marchés de l'AFI</p></div>
        </div>
        <span className="rounded border border-line px-1.5 py-0.5 text-[11px] font-medium tracking-wide text-muted" title="Prototype : données fictives et textes publics uniquement">FICTIF</span>
        <div className="ms-auto hidden border-e border-line pe-3 text-end leading-tight xl:block">
          <p className="text-sm font-semibold text-bleu-fonce dark:text-ink">République tunisienne</p>
          <p className="text-xs text-muted">Ministère de l'Industrie, des Mines et de l'Énergie</p>
        </div>
        <div className="ms-auto flex items-center gap-1 xl:ms-0">
          <span className="hidden items-center gap-1.5 rounded-full border border-line px-2.5 py-1 text-xs text-muted md:inline-flex" title={etat.modele}>
            <span aria-hidden className={`size-2 rounded-full ${couleur}`} /><span className="sr-only">État du modèle : </span>{libelleEtat}
          </span>
          <span aria-hidden className={`size-2 rounded-full md:hidden ${couleur}`} title={libelleEtat} />
          <button onClick={basculerTheme} aria-label={theme === "dark" ? "Passer au thème clair" : "Passer au thème sombre"} className="rounded-lg p-2 text-muted hover:bg-surface-3">
            {theme === "dark" ? <Sun aria-hidden className="size-5" /> : <Moon aria-hidden className="size-5" />}
          </button>
          <button onClick={() => setValidationsOpen(true)} aria-label="Ouvrir les validations N2"
            className="inline-flex items-center gap-1.5 rounded-lg p-2 text-muted hover:bg-surface-3 sm:px-3">
            <ClipboardCheck aria-hidden className="size-5" /><span className="hidden text-sm sm:inline">Validations N2</span>
          </button>
          <span className="hidden max-w-40 truncate text-sm text-muted md:inline xl:hidden 2xl:inline" title={me.roles.join(", ")}>{me.id}</span>
          <button onClick={deconnexion} aria-label={`Se déconnecter (${me.id})`} title={`Se déconnecter (${me.id})`} className="rounded-lg p-2 text-muted hover:bg-surface-3"><LogOut aria-hidden className="size-5" /></button>
        </div>
      </header>
      <div className="flex min-h-0 flex-1">
        <motion.aside initial={false} animate={{ width: collapsed ? 0 : 280 }} transition={{ type: "spring", stiffness: 400, damping: 40 }}
          className="translucide hidden shrink-0 overflow-hidden border-e border-line lg:block" aria-label="Historique" inert={collapsed}>
          <div className="h-full w-[280px]">{!drawer && side}</div>
        </motion.aside>
        <AnimatePresence>
          {drawer && (
            <motion.div className="fixed inset-0 z-40 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <div className="absolute inset-0 bg-black/40" onClick={() => setDrawer(false)} aria-hidden />
              <motion.aside role="dialog" aria-modal="true" aria-label="Historique" initial={{ x: "-100%" }} animate={{ x: 0 }} exit={{ x: "-100%" }}
                transition={{ type: "spring", stiffness: 400, damping: 40 }} onKeyDown={(e) => e.key === "Escape" && setDrawer(false)}
                className="translucide absolute inset-y-0 start-0 w-[min(300px,85vw)] shadow-xl">{side}</motion.aside>
            </motion.div>
          )}
        </AnimatePresence>
        <main className="flex min-w-0 flex-1 flex-col">
          <div ref={fil} className="flex-1 overflow-y-auto" aria-live="polite">
            {!current?.messages?.length ? (
              <section className="mx-auto max-w-4xl space-y-4 px-4 py-8 md:py-10">
                <div className="halo flex items-start gap-3">
                  <span aria-hidden className="grid size-11 shrink-0 place-items-center rounded-2xl bg-linear-to-br from-bleu to-bleu-fonce text-white shadow-sm"><Scale className="size-5" /></span>
                  <div className="rounded-2xl border border-line bg-surface px-5 py-4 shadow-sm">
                    <h2 className="text-lg font-semibold text-bleu-fonce md:text-xl dark:text-ink">Comment puis-je aider sur vos marchés ?</h2>
                    <p className="mt-1 text-[15px] text-muted">Passation, exécution, délais, textes et pilotage. Chaque réponse cite sa source ; l'agent prépare, une personne habilitée décide.</p>
                  </div>
                </div>
                {CAS.map((g, gi) => (
                  <motion.div key={g.agent} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, delay: 0.06 * gi, ease: [0.2, 0.8, 0.2, 1] }}
                    className="rounded-2xl border border-line bg-surface p-4 shadow-sm transition-shadow hover:shadow-md md:p-5">
                    <div className="flex items-center gap-3">
                      <span className={`grid size-10 shrink-0 place-items-center rounded-full text-white ${g.pastille}`}>{g.icon}</span>
                      <div><h3 className="font-semibold">{g.agent}</h3><p className="text-sm text-muted">{g.sous}</p></div>
                    </div>
                    <ul className="mt-3 flex flex-wrap gap-2">
                      {g.questions.map((q) => (
                        <li key={q}><button disabled={busy} onClick={() => send(q)}
                          className="rounded-xl border border-line-strong/60 bg-surface px-3.5 py-2 text-start text-sm font-medium text-bleu-fonce transition-[background-color,border-color,transform] hover:-translate-y-0.5 hover:border-accent hover:bg-accent-soft disabled:opacity-50 motion-reduce:hover:translate-y-0 dark:text-accent">{q}</button></li>
                      ))}
                    </ul>
                  </motion.div>
                ))}
              </section>
            ) : (
              <div className="mx-auto max-w-3xl space-y-4 px-4 py-6">
                {current.messages.map((m, i) => {
                  const last = i === current.messages!.length - 1;
                  return m.role === "user" ? (
                    <motion.div key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2, ease: [0.2, 0.8, 0.2, 1] }}
                      className="flex justify-end" data-last={last && !busy ? "" : undefined}>
                      <div dir="auto" className="max-w-[85%] rounded-2xl bg-accent-soft px-4 py-2.5 text-ink"><Markdown src={m.contenu} /></div>
                    </motion.div>
                  ) : <div key={i} data-last={last ? "" : undefined}>
                    <BotMessage r={m.data} me={me} onValidationResult={validationResult} />
                  </div>;
                })}
                {busy && <div data-last=""><Attente /></div>}
              </div>
            )}
          </div>
          <div className="mx-auto w-full max-w-3xl px-4 pb-2">
            <ProgressPanel busy={busy} onRecord={send} onConsult={consulterHistorique} />
          </div>
          <Composer busy={busy} onSend={send} onFile={upload} maxSec={voix.max} voixLocale={voix.locale} notify={notify} inputRef={input} />
        </main>
      </div>
      <Palette open={palette} onClose={() => setPalette(false)} cmds={cmds} />
      <AnimatePresence>
        {validationsOpen && (
          <motion.div className="fixed inset-0 z-50 bg-black/40" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            onMouseDown={(e) => e.target === e.currentTarget && setValidationsOpen(false)}>
            <motion.section role="dialog" aria-modal="true" aria-labelledby="validation-inbox-title"
              initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }}
              transition={{ type: "spring", stiffness: 400, damping: 40 }}
              className="absolute inset-y-0 end-0 flex w-full max-w-2xl flex-col bg-bg shadow-2xl">
              <header className="flex shrink-0 items-center gap-3 border-b border-line bg-surface px-4 py-4 sm:px-6">
                <ClipboardCheck aria-hidden className="size-5 text-accent" />
                <h2 id="validation-inbox-title" className="min-w-0 flex-1 text-lg font-semibold">Validations N2</h2>
                <button type="button" aria-label="Fermer les validations" onClick={() => setValidationsOpen(false)}
                  className="rounded-lg p-2 text-muted hover:bg-surface-3"><X aria-hidden className="size-5" /></button>
              </header>
              <div className="min-h-0 flex-1 overflow-y-auto p-4 sm:p-6">
                <ValidationInbox me={me} onValidationResult={validationResult} />
              </div>
            </motion.section>
          </motion.div>
        )}
      </AnimatePresence>
      <AnimatePresence>
        {toast && (
          <motion.div role="status" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 8 }}
            className="fixed bottom-24 left-1/2 z-50 max-w-[90vw] -translate-x-1/2 rounded-xl border border-line bg-surface px-4 py-2 text-sm shadow-lg">{toast}</motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
