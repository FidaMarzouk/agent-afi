// Interface de conversation de l'Agent IA AFI : HTML/CSS/JS sans build ni CDN.
// Conversations gardées dans le navigateur (localStorage) ; le serveur reçoit l'historique à chaque question.
"use strict";

const $ = (s) => document.querySelector(s);
const I18N = {
  fr: {
    skip: "Aller à la saisie", titre: "Agent des marchés publics", prototype: "Prototype : données FICTIVES",
    nouvelle: "Nouvelle conversation", historique: "Conversations", utilisateur: "Utilisateur",
    accueil: "Comment puis-je aider sur vos marchés ?",
    accueil2: "Passation, exécution, délais, textes et pilotage. L'agent prépare ; une personne habilitée décide.",
    deposer: "Déposez un PDF, DOCX ou XLSX", votre_question: "Votre question",
    placeholder: "Posez votre question…", envoyer: "Envoyer",
    note: "Dictée : reconnaissance vocale du navigateur (démo uniquement, l'audio part vers un service externe). Réponses à vérifier : « Projet à valider ».",
    note_local: "Dictée : transcription vocale locale sur ce poste (l'audio ne quitte pas la machine). Réponses à vérifier : « Projet à valider ».",
    voix_traitement: "Transcription locale en cours…", voix_nomic: "Microphone inaccessible ou refusé.",
    menu: "Ouvrir les conversations", joindre: "Joindre un fichier", micro: "Dicter la question",
    sources: "Sources", calculs: "Calculs pas à pas", elements: "Détail étiqueté", manque: "Informations manquantes",
    avert: "Avertissements", valid: "Validation requise (N2)", approuver: "Approuver", rejeter: "Rejeter",
    pasdroit: "Votre rôle ne permet pas de valider : une personne habilitée doit le faire.",
    autre: "Votre demande attend la validation d'une autre personne habilitée (séparation des tâches).", refus: "Action réservée (N3) : refusée",
    prep: "Préparation proposée", outils: "Outils appelés", attente: "L'agent analyse…", erreur: "Erreur",
    nouvelleconv: "Nouvelle conversation", import: "Fichier importé", horssujet: "Hors périmètre",
    g_auj: "Aujourd'hui", g_hier: "Hier", g_sem: "7 derniers jours", g_old: "Plus ancien", renommer: "Renommer",
    supprimer: "Supprimer", confirm_suppr: "Supprimer définitivement cette conversation ?", aucune_conv: "Aucune conversation",
    conv_suppr: "Conversation supprimée", conv_renommee: "Conversation renommée", nouveau_titre: "Nouveau titre",
    approuvee: "Approuvée et exécutée.", rejetee: "Rejetée : rien n'a été modifié.", controle: "Contrôle du dossier",
    novoice: "La dictée n'est pas disponible dans ce navigateur.",
    deconnexion: "Se déconnecter", connexion: "Connexion", compte: "Compte (FICTIF)", motdepasse: "Mot de passe",
    seconnecter: "Se connecter", erreur_login: "Identifiant ou mot de passe incorrect.",
    raccourci: "commandes et recherche", rechercher: "Rechercher dans les conversations",
    replier: "Masquer ou afficher l'historique", theme: "Thème clair ou sombre", attente_s: "Préparation de la réponse",
    delai: "Délai dépassé : pas de réponse du serveur après 90 s. Réessayez.", reseau: "Serveur injoignable : vérifiez qu'il est démarré.",
    mic_rec: "Enregistrement : cliquez à nouveau sur le micro pour arrêter (30 s maximum).", mic_trans: "Transcription en cours…",
    mic_relire: "Texte dicté ajouté : relisez-le, puis Envoyer.", mic_vide: "Aucune parole détectée.",
    c_nouvelle: "Nouvelle conversation", c_chercher: "Rechercher dans l'historique", c_theme: "Changer de thème",
    c_replier: "Masquer ou afficher l'historique", c_micro: "Dicter une question", c_deco: "Se déconnecter",
    c_ouvrir: "Ouvrir", c_aucun: "Aucun résultat",
    copier: "Copier", copie: "Copié", signaler: "Signaler", signaler_q: "Qu'est-ce qui est erroné dans cette réponse ?", signale: "Signalement enregistré : il sera examiné par un administrateur juridique.", toast_n2: "Validation humaine requise (N2) : voir la carte dans la conversation.",
    tag_legale: "légale", tag_contractuelle: "contractuelle", tag_interne: "interne", tag_recommandation: "recommandation",
    chip_agent: "agent", chip_langue: "langue", llm: "LLM", projet: "Projet à valider", lien: "lien", art: "art.", version: "version", page: "p.",
    sugg: [
      "Un marché de travaux de 350 000 DT relève-t-il de la procédure simplifiée ?",
      "L'AFI souhaite acquérir 50 ordinateurs. Aide-moi à préparer ce marché.",
      "Le marché est réalisé à 40 % alors que 65 % du délai est écoulé. Analyse la situation.",
      "Présente les marchés les plus critiques pour la Direction Générale.",
    ],
  },
  ar: {
    skip: "الانتقال إلى خانة الكتابة", titre: "مساعد الصفقات العمومية", prototype: "نموذج أولي: معطيات وهمية",
    nouvelle: "محادثة جديدة", historique: "المحادثات", utilisateur: "المستخدم",
    accueil: "كيف يمكنني مساعدتك في صفقاتك؟",
    accueil2: "الإبرام والتنفيذ والآجال والنصوص والمتابعة. المساعد يُعِدّ والقرار لشخص مؤهل.",
    deposer: "أفلت ملف PDF أو DOCX أو XLSX", votre_question: "سؤالك",
    placeholder: "اكتب سؤالك (بالعربية أو الفرنسية أو الإنجليزية أو التونسية)…", envoyer: "إرسال",
    note: "الإملاء الصوتي عبر المتصفح للعرض فقط (يُرسل الصوت إلى خدمة خارجية). الأجوبة تحتاج إلى تحقق: «مشروع للمصادقة».",
    note_local: "الإملاء الصوتي: تفريغ محلي على الجهاز (لا يغادر الصوت الحاسوب). الأجوبة تحتاج إلى تحقق: «مشروع للمصادقة».",
    voix_traitement: "جاري التفريغ الصوتي المحلي…", voix_nomic: "الميكروفون غير متاح أو مرفوض.",
    menu: "فتح المحادثات", joindre: "إرفاق ملف", micro: "إملاء السؤال",
    sources: "المصادر", calculs: "الحسابات خطوة بخطوة", elements: "تفاصيل مصنفة", manque: "معلومات ناقصة",
    avert: "تنبيهات", valid: "مصادقة مطلوبة (N2)", approuver: "مصادقة", rejeter: "رفض",
    pasdroit: "دورك لا يسمح بالمصادقة: يجب أن يقوم بها شخص مؤهل.", autre: "طلبك في انتظار مصادقة شخص آخر مؤهل (فصل المهام).", refus: "إجراء محفوظ (N3): مرفوض",
    prep: "الإعداد المقترح", outils: "الأدوات المستعملة", attente: "المساعد يحلل…", erreur: "خطأ",
    nouvelleconv: "محادثة جديدة", import: "ملف مستورد", horssujet: "خارج الاختصاص",
    approuvee: "تمت المصادقة والتنفيذ.", rejetee: "مرفوض: لم يتغير أي شيء.", controle: "مراقبة الملف",
    novoice: "الإملاء الصوتي غير متوفر في هذا المتصفح.",
    deconnexion: "تسجيل الخروج", connexion: "تسجيل الدخول", compte: "الحساب (وهمي)", motdepasse: "كلمة المرور",
    seconnecter: "دخول", erreur_login: "المعرف أو كلمة المرور غير صحيحة.",
    raccourci: "Ctrl+K: محادثة جديدة", rechercher: "البحث في المحادثات",
    copier: "نسخ", copie: "تم النسخ", signaler: "إبلاغ عن خطأ", signaler_q: "ما الخطأ في هذه الإجابة؟", signale: "تم تسجيل البلاغ وسيتولى مراجعته مسؤول قانوني.", toast_n2: "مصادقة بشرية مطلوبة (N2): انظر البطاقة في المحادثة.",
    sugg: [
      "صفقة أشغال بقيمة 350 ألف دينار، هل تخضع للإجراءات المبسطة؟",
      "الوكالة تريد اقتناء 50 حاسوبا. ساعدني في إعداد هذه الصفقة.",
      "الصفقة منجزة بنسبة 40 % بينما انقضى 65 % من الأجل. حلل الوضعية.",
      "اعرض على الإدارة العامة الصفقات الحرجة.",
    ],
    tag_legale: "قانوني", tag_contractuelle: "تعاقدي", tag_interne: "داخلي", tag_recommandation: "توصية",
    chip_agent: "المساعد", chip_langue: "اللغة", llm: "النموذج اللغوي", projet: "مشروع للمصادقة", lien: "الرابط", art: "الفصل", version: "النسخة", page: "ص",
  },
};
const USERS_AR = {  // utilisateurs FICTIFS : libellés de l'interface arabe
  agent_marches: "عون مصلحة الصفقات (وهمي)", acheteur: "ممثل المشتري العمومي (وهمي)",
  tech_amenagement: "رئيس مشروع، الإدارة الفنية للتهيئة (وهمي)", financier: "عون الإدارة المالية (وهمي)",
  dg: "الإدارة العامة (وهمي)", membre_commission: "عضو لجنة (وهمي)", secretariat: "الكتابة القارة (وهمي)",
  admin_juridique: "المسؤول القانوني (وهمي)", juriste_2: "المسؤول القانوني الثاني (وهمي)", invite: "مستخدم دون صلاحيات (وهمي، لاختبارات الرفض)",
};
const userLabel = (u) => (state.lang === "ar" ? USERS_AR[u.id] || u.libelle : `${u.libelle}${u.roles.length ? "" : " — aucun rôle"}`);
const etatLLM = () => state.etat || state.info?.etat_llm || "…";
const modelLabel = () => {
  const e = etatLLM();
  $("#modele").dataset.etat = e.startsWith("LLM") ? "actif" : e.startsWith("mode secours") ? "secours" : "";
  return state.info ? (e.startsWith("LLM") ? `${e} · ${state.info.llm_model}` : e) : "…";
};
const tag = (k) => (I18N[state.lang]["tag_" + k] ?? k);

const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* stockage indisponible */ } },
};
const state = {
  lang: "fr",  // interface entièrement en français (remarque du jury) ; la réponse suit la langue du message
  me: null,  // utilisateur connecté (session côté serveur)
  users: [],
  convs: [],  // conversations de l'utilisateur connecté seulement (clé par compte)
  current: null,
  voix: { stt_provider: "navigateur", max_secondes: 30 },
  voixMode: "auto",
};
const t = (k) => I18N[state.lang][k] ?? I18N.fr[k] ?? k;

// ------------------------------------------------------------------ Markdown minimal et sûr
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function inline(s) {
  return esc(s)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])_([^_]+)_(?=[\s.,;:)!?]|$)/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
}
function markdown(src) {
  const lines = String(src ?? "").replace(/\r/g, "").split("\n");
  const out = [];
  let i = 0;
  const cells = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  while (i < lines.length) {
    const l = lines[i];
    if (/^\s*\|.*\|\s*$/.test(l) && /^\s*\|?[\s:|-]+\|?\s*$/.test(lines[i + 1] || "")) {
      const head = cells(l);
      i += 2;
      const rows = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) rows.push(cells(lines[i++]));
      out.push("<table><thead><tr>" + head.map((h) => `<th scope="col">${inline(h)}</th>`).join("") + "</tr></thead><tbody>"
        + rows.map((r) => "<tr>" + r.map((c) => `<td>${inline(c)}</td>`).join("") + "</tr>").join("") + "</tbody></table>");
      continue;
    }
    let m;
    if ((m = l.match(/^(#{1,4})\s+(.*)/))) { out.push(`<h4>${inline(m[2])}</h4>`); i++; continue; }
    if (/^\s*([-*]|\d+[.)])\s+/.test(l)) {
      const ordered = /^\s*\d/.test(l);
      const items = [];
      while (i < lines.length && /^\s*([-*]|\d+[.)])\s+/.test(lines[i])) items.push(lines[i++].replace(/^\s*([-*]|\d+[.)])\s+/, ""));
      const tag = ordered ? "ol" : "ul";
      out.push(`<${tag}>` + items.map((x) => `<li>${inline(x)}</li>`).join("") + `</${tag}>`);
      continue;
    }
    if (!l.trim()) { i++; continue; }
    const para = [];
    while (i < lines.length && lines[i].trim() && !/^\s*\|/.test(lines[i]) && !/^\s*([-*]|\d+[.)])\s+/.test(lines[i]) && !/^#/.test(lines[i])) para.push(lines[i++]);
    out.push(`<p>${para.map(inline).join("<br>")}</p>`);
  }
  return out.join("");
}

// ------------------------------------------------------------------ interface
function el(tag, attrs = {}, html = "") {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (html) e.innerHTML = html;
  return e;
}
function applyLang() {
  document.documentElement.lang = state.lang;
  document.documentElement.dir = state.lang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = t(n.dataset.i18n); });
  document.querySelectorAll("[data-i18n-ph]").forEach((n) => { n.placeholder = t(n.dataset.i18nPh); });
  document.querySelectorAll("[data-i18n-label]").forEach((n) => { n.setAttribute("aria-label", t(n.dataset.i18nLabel)); n.title = t(n.dataset.i18nLabel); });
  if (state.voix?.stt_provider === "local") {
    const noteEl = document.querySelector("[data-i18n='note']");
    if (noteEl) noteEl.textContent = t("note_local");
  }
  document.querySelectorAll("#login-user option").forEach((o) => { const u = state.users.find((x) => x.id === o.value); if (u) o.textContent = userLabel(u); });
  renderMoi();
  if (state.info) $("#modele").textContent = modelLabel();
  const s = $("#sugg");
  s.innerHTML = "";
  t("sugg").forEach((q) => {
    const b = el("button", { type: "button", class: "glass" });
    b.textContent = q;
    b.addEventListener("click", () => send(q));
    s.append(b);
  });
  renderConvs();
}

// Conversations conservées côté serveur (base privée, par compte) : liste, reprise, renommage, suppression.
function conv() {
  if (!state.current) {
    state.current = { id: crypto.randomUUID(), titre: "", maj: new Date().toISOString(), messages: [] };
    state.convs.unshift(state.current);
  }
  return state.current;
}
function save() { if (state.current) state.current.maj = new Date().toISOString(); renderConvs(); }
async function loadConvs() {
  state.convs = [];
  state.current = null;
  state.trouves = null;
  renderFil();
  renderConvs();
  if (!state.me) return;
  try {
    state.convs = (await api("/api/conversations")).map((c) => ({ id: c.conversation_id, titre: c.titre, maj: c.maj, messages: null }));
  } catch (e) { toast(`${t("erreur")} : ${e.message}`); }
  renderConvs();
}
async function ouvrir(c) {
  state.current = c;
  if ($("#side").classList.contains("open")) tiroir(false);
  if (!c.messages) {
    try {
      const d = await api(`/api/conversations/${encodeURIComponent(c.id)}`);
      c.messages = d.messages.map((m) => (m.role === "user" ? { role: "user", contenu: m.contenu }
        : { role: "assistant", data: (m.donnees && m.donnees.affichage) || { reponse: m.contenu, etiquette: "interne" } }));
    } catch (e) { c.messages = []; toast(`${t("erreur")} : ${e.message}`); }
  }
  renderFil();
  renderConvs();
}
function groupe(iso) {
  const d = new Date(iso), j = new Date(); j.setHours(0, 0, 0, 0);
  const ecart = (j - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / 86400000;
  return ecart <= 0 ? "g_auj" : ecart === 1 ? "g_hier" : ecart <= 7 ? "g_sem" : "g_old";
}
async function renommer(c) {
  const titre = (prompt(t("nouveau_titre"), c.titre || "") || "").trim();
  if (!titre || titre === c.titre) return;
  try { await api(`/api/conversations/${encodeURIComponent(c.id)}`, { titre }, false, "PATCH"); c.titre = titre; toast(t("conv_renommee")); }
  catch (e) { toast(`${t("erreur")} : ${e.message}`); }
  renderConvs();
}
async function supprimer(c) {
  if (!confirm(t("confirm_suppr"))) return;
  try {
    if (c.messages === null || c.messages.length) await api(`/api/conversations/${encodeURIComponent(c.id)}`, null, false, "DELETE");
    state.convs = state.convs.filter((x) => x !== c);
    if (state.current === c) { state.current = null; renderFil(); }
    toast(t("conv_suppr"));
  } catch (e) { toast(`${t("erreur")} : ${e.message}`); }
  renderConvs();
}
let rechercheTimer = null;
function rechercher() {
  clearTimeout(rechercheTimer);
  const q = ($("#recherche")?.value || "").trim();
  if (!q) { state.trouves = null; renderConvs(); return; }
  rechercheTimer = setTimeout(async () => {
    try { state.trouves = new Set((await api("/api/conversations/recherche", { q })).map((c) => c.conversation_id)); }
    catch { state.trouves = null; }
    renderConvs();
  }, 250);
}
function renderConvs() {
  const ul = $("#convs");
  ul.innerHTML = "";
  const liste = state.convs.filter((c) => !state.trouves || state.trouves.has(c.id));
  if (!liste.length) { const li = el("li", { class: "vide-liste" }); li.textContent = t("aucune_conv"); ul.append(li); return; }
  let g = null;
  liste.forEach((c) => {
    const gg = groupe(c.maj || new Date().toISOString());
    if (gg !== g) { g = gg; const h = el("li", { class: "groupe", role: "presentation" }); h.textContent = t(g); ul.append(h); }
    const li = el("li", { class: "conv" });
    const b = el("button", { type: "button", class: "conv-titre", "aria-current": String(c === state.current) });
    b.textContent = c.titre || t("nouvelleconv");
    b.addEventListener("click", () => ouvrir(c));
    const rn = el("button", { type: "button", class: "btn ghost icon mini", "aria-label": `${t("renommer")} : ${c.titre || ""}`, title: t("renommer") });
    rn.textContent = "✎";
    rn.addEventListener("click", () => renommer(c));
    const sp = el("button", { type: "button", class: "btn ghost icon mini", "aria-label": `${t("supprimer")} : ${c.titre || ""}`, title: t("supprimer") });
    sp.textContent = "🗑";
    sp.addEventListener("click", () => supprimer(c));
    li.append(b, rn, sp);
    ul.append(li);
  });
}
function renderFil() {
  const fil = $("#fil");
  fil.querySelectorAll(".msg").forEach((n) => n.remove());
  const msgs = state.current?.messages || [];
  $("#vide").hidden = msgs.length > 0;
  msgs.forEach((m) => fil.append(m.role === "user" ? userMsg(m.contenu) : botMsg(m.data)));
  const dernier = fil.querySelector(".msg:last-of-type");
  if (dernier && dernier.classList.contains("bot")) dernier.scrollIntoView({ block: "start" });  // la réponse d'abord
  else fil.scrollTop = fil.scrollHeight;
}
function userMsg(text) {
  const d = el("div", { class: "msg user" });
  const b = el("div", { class: "bulle", dir: "auto" });
  b.textContent = text;
  d.append(b);
  return d;
}

function section(title, inner, open = false) {
  const d = el("details");
  if (open) d.open = true;
  d.append(el("summary", {}, esc(title)));
  d.append(inner);
  return d;
}
function sourceHtml(s) {
  const lien = /^https?:\/\//.test(s.lien || "") ? ` — <a href="${esc(s.lien)}" target="_blank" rel="noopener noreferrer">${esc(t("lien"))}</a>` : ` — ${esc(t("lien"))} : ${esc(s.lien)}`;
  return `<div class="src"><strong>${esc(s.texte)}</strong>, ${esc(t("art"))} ${esc(s.article)} · ${esc(t("version"))} : ${esc(s.version)}${s.page ? ` · ${esc(t("page"))} ${esc(s.page)}` : ""}${lien}</div>`;
}

function validationCard(v) {
  const c = el("div", { class: "card n2", role: "group", "aria-label": t("valid") });
  c.innerHTML = `<h3>⚠ ${esc(t("valid"))} — ${esc(v.outil)}</h3><p>${esc(v.message)}</p>`
    + `<pre dir="ltr">${esc(JSON.stringify(v.apercu, null, 2))}</pre><span class="projet">${esc(t("projet"))}</span>`;
  const actions = el("div", { class: "actions" });
  const status = el("p", { role: "status" });
  const mine = state.me && v.demande_par === state.me.id;  // séparation des tâches : jamais juge de sa propre demande
  const can = !mine && state.me && state.me.roles.some((r) => (v.roles_validateurs || []).includes(r));
  if (v.statut && v.statut !== "en_attente") {
    status.textContent = v.statut === "rejetee" ? t("rejetee") : t("approuvee");
  } else if (can) {
    const ok = el("button", { class: "btn primary", type: "button" }); ok.textContent = t("approuver");
    const ko = el("button", { class: "btn danger", type: "button" }); ko.textContent = t("rejeter");
    const decide = async (approuve) => {
      ok.disabled = ko.disabled = true;
      try {
        const r = await api(`/api/validations/${encodeURIComponent(v.validation_id)}`, { approuve });
        v.statut = r.statut;
        status.textContent = approuve ? t("approuvee") : t("rejetee");
        actions.remove();
        if (r.controle) c.append(controleBlock(r.controle));
        save();
      } catch (e) { status.textContent = `${t("erreur")} : ${e.message}`; ok.disabled = ko.disabled = false; }
    };
    ok.addEventListener("click", () => decide(true));
    ko.addEventListener("click", () => decide(false));
    actions.append(ok, ko);
  } else if (mine) {
    status.textContent = t("autre") + ` (${(v.roles_validateurs || []).join(", ")})`;
  } else {
    status.textContent = t("pasdroit") + ` (${(v.roles_validateurs || []).join(", ")})`;
  }
  c.append(actions, status);
  return c;
}
function controleBlock(ctrl) {
  const d = ctrl.donnees || {};
  const md = [`**${t("controle")}** : ${d.resultat ?? ctrl.statut}`, ""]
    .concat((d.anomalies || []).map((a) => `- ${a.libelle || a.message || a.code || JSON.stringify(a)}`))
    .concat((d.avertissements || []).map((a) => `- ⚠ ${a}`));
  const b = el("div", { class: "md" }, markdown(md.join("\n")));
  if ((d.sources || []).length) b.append(section(t("sources"), el("div", {}, d.sources.map(sourceHtml).join(""))));
  return b;
}

function botMsg(r) {
  const d = el("div", { class: "msg bot" });
  const b = el("div", { class: "bulle", dir: "auto" });
  if (r.erreur) { b.innerHTML = `<p role="alert">${esc(t("erreur"))} : ${esc(r.erreur)}</p>`; d.append(b); return d; }
  if (r.attente) {
    b.innerHTML = `<div class="squelette" role="status"><i></i><i></i><i></i><small>${esc(t("attente_s"))} <span class="compteur">0</span> s</small></div>`;
    const debut = Date.now();
    const iv = setInterval(() => { const c = b.querySelector(".compteur"); if (!c) return clearInterval(iv); c.textContent = Math.round((Date.now() - debut) / 1000); }, 1000);
    d.append(b); return d;
  }
  const meta = el("div", { class: "meta" });
  if (r.etiquette && !r.hors_sujet) meta.innerHTML += `<span class="tag ${esc(r.etiquette)}">${esc(tag(r.etiquette))}</span>`;
  if (r.agent) meta.innerHTML += `<span class="chip">${esc(t("chip_agent"))} : ${esc(r.agent)}</span>`;
  if (r.langue) meta.innerHTML += `<span class="chip">${esc(t("chip_langue"))} : ${esc(r.langue)}</span>`;
  if (r.duree_ms != null) meta.innerHTML += `<span class="chip">${(r.duree_ms / 1000).toFixed(1)} s</span>`;
  if (r.chemin && r.chemin !== "deterministe") {  // badge : état réel du dernier passage par le moteur
    state.etat = r.chemin === "llm" ? "LLM local actif" : "mode secours";
    if (r.chemin !== "llm") d.classList.add("secours");
    if (r.chemin !== "llm") meta.innerHTML += `<span class="chip" title="${esc(r.chemin)}">mode secours</span>`;
    if (state.info) $("#modele").textContent = modelLabel();
  }
  b.append(meta);
  const cp = el("button", { class: "btn ghost copier", type: "button" });
  cp.textContent = t("copier");
  cp.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(r.reponse || ""); cp.textContent = t("copie"); setTimeout(() => { cp.textContent = t("copier"); }, 1500); } catch { /* presse-papiers refusé */ }
  });
  b.append(cp);
  const sg = el("button", { class: "btn ghost copier signaler", type: "button" });
  sg.textContent = t("signaler");
  sg.addEventListener("click", async () => {
    const description = (window.prompt(t("signaler_q")) || "").trim();
    if (description.length < 5) return;
    try {
      await api("/api/signalements", { description, reponse: r.reponse || "", question: r.question || "", conversation_id: r.conversation_id || null });
      toast(t("signale"));
    } catch (e) { toast(`${t("erreur")} : ${e.message}`); }
  });
  b.append(sg);
  b.append(el("div", { class: "md", dir: "auto" }, markdown(r.reponse)));
  if ((r.informations_manquantes || []).length)
    b.append(el("div", { class: "box-miss" }, `<strong>${esc(t("manque"))}</strong><ul>${r.informations_manquantes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`));
  if (r.refus_n3) {
    const c = el("div", { class: "card refus" });
    c.innerHTML = `<h3>⛔ ${esc(t("refus"))} : ${esc(r.refus_n3.libelle)}</h3><p><strong>${esc(t("prep"))} :</strong> ${esc(r.refus_n3.preparation_proposee)}</p><span class="projet">${esc(t("projet"))}</span>`;
    b.append(c);
  }
  (r.validations || []).forEach((v) => b.append(validationCard(v)));
  if ((r.calculs || []).length) {
    const box = el("div", { class: "calc" });
    r.calculs.forEach((c) => {
      const etapes = Array.isArray(c) ? c : (c.etapes || [typeof c === "string" ? c : JSON.stringify(c)]);
      box.innerHTML += `${c.titre ? `<strong>${esc(c.titre)}</strong>` : ""}<ol>${etapes.map((e) => `<li>${esc(e)}</li>`).join("")}</ol>`
        + (c.resultat ? `<p>→ <strong>${esc(c.resultat)}</strong></p>` : "");
    });
    b.append(section(t("calculs"), box, true));
  }
  if ((r.elements || []).length)
    b.append(section(t("elements"), el("div", {}, r.elements.map((e) => `<div class="elem"><span class="tag ${esc(e.etiquette)}">${esc(tag(e.etiquette))}</span> ${esc(e.texte)}${(e.sources || []).map(sourceHtml).join("")}</div>`).join(""))));
  if ((r.sources || []).length) b.append(section(`${t("sources")} (${r.sources.length})`, el("div", { class: "srcs" }, r.sources.map(sourceHtml).join(""))));
  if ((r.avertissements || []).length)
    b.append(el("div", { class: "box-warn" }, `<strong>${esc(t("avert"))}</strong><ul>${r.avertissements.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`));
  if ((r.outils || []).length)
    b.append(section(t("outils"), el("div", {}, `<ul>${r.outils.map((o) => `<li><code>${esc(o.outil)}</code> (${esc(o.agent)}) : ${esc(o.statut)}${o.audit_id ? ` · journal #${esc(o.audit_id)}` : ""}</li>`).join("")}</ul>`)));
  d.append(b);
  return d;
}

let toastTimer = null;
function toast(msg, type = "") {
  const n = $("#toast");
  n.className = `toast ${type}`;
  n.textContent = msg;
  n.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { n.hidden = true; }, 6000);
}

// ------------------------------------------------------------------ échanges avec l'API
async function api(url, body, isForm = false, method = "POST") {
  const ctl = new AbortController();
  const minuteur = setTimeout(() => ctl.abort(), 90000);
  let res;
  try {
    res = await fetch(url, body === undefined ? { signal: ctl.signal } : {
      method, signal: ctl.signal,
      headers: isForm || body === null ? {} : { "Content-Type": "application/json" },
      body: body === null ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch (e) {
    throw new Error(e.name === "AbortError" ? t("delai") : t("reseau"));
  } finally {
    clearTimeout(minuteur);
  }
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && url !== "/api/login") showLogin();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${res.status}`);
  return data;
}

let busy = false;
async function send(text) {
  text = (text || "").trim();
  if (!text || busy) return;
  busy = true;
  $("#envoyer").disabled = true;
  const c = conv();
  const historique = c.messages.map((m) => ({ role: m.role, contenu: m.role === "user" ? m.contenu : (m.data.reponse || "") })).slice(-12);
  if (!c.titre) c.titre = text.slice(0, 60);
  c.messages.push({ role: "user", contenu: text });
  $("#saisie").value = "";
  renderFil();
  const wait = botMsg({ attente: true });
  $("#fil").append(wait);
  try {
    const r = await api("/api/chat", { conversation_id: c.id, historique, message: text });
    c.messages.push({ role: "assistant", data: { ...r, question: text } });
    if ((r.validations || []).length) toast(t("toast_n2"));
  } catch (e) {
    c.messages.push({ role: "assistant", data: { erreur: e.message } });
  }
  busy = false;
  $("#envoyer").disabled = false;
  save();
  renderFil();
  $("#saisie").focus();
}

async function upload(file) {
  if (!file) return;
  const c = conv();
  if (!c.titre) c.titre = file.name;
  c.messages.push({ role: "user", contenu: `📎 ${file.name}` });
  renderFil();
  const fd = new FormData();
  fd.append("fichier", file);
  try {
    const r = await api("/api/upload", fd, true);
    c.messages.push({ role: "assistant", data: {
      reponse: `**${t("import")}** : ${r.fichier}\n\n${r.message}`, etiquette: "interne", agent: "passation",
      validations: r.validation ? [r.validation] : [], outils: [{ outil: "import_file", agent: "passation", statut: r.statut }],
    } });
    if (r.validation) toast(t("toast_n2"));
  } catch (e) {
    c.messages.push({ role: "assistant", data: { erreur: e.message } });
  }
  save();
  renderFil();
}

// ------------------------------------------------------------------ connexion (comptes FICTIFS)
function renderMoi() {
  const u = state.me && state.users.find((x) => x.id === state.me.id);
  $("#moi").textContent = u ? userLabel(u) : "";
  $("#deconnexion").hidden = !state.me;
}
function showLogin() {
  state.me = null;
  try { localStorage.removeItem("afi.convs"); } catch { /* ancienne clé partagée entre comptes */ }
  loadConvs();  // rien de l'utilisateur précédent ne reste à l'écran
  renderMoi();
  const sel = $("#login-user");
  if (!sel.options.length) state.users.forEach((u) => { const o = el("option", { value: u.id }); o.textContent = userLabel(u); sel.append(o); });
  $("#login").hidden = false;
  $("#login-mdp").focus();
}
async function doLogin(e) {
  e.preventDefault();
  $("#login-erreur").textContent = "";
  try {
    state.me = await api("/api/login", { user_id: $("#login-user").value, mot_de_passe: $("#login-mdp").value });
    $("#login-mdp").value = "";
    $("#login").hidden = true;
    renderMoi();
    loadConvs();
    $("#saisie").focus();
  } catch { $("#login-erreur").textContent = t("erreur_login"); }
}

// ------------------------------------------------------------------ dictée (navigateur ou locale WAV 16 kHz)
function encodeWav16k(chunks, srcRate) {
  const total = chunks.reduce((a, c) => a + c.length, 0);
  const merged = new Float32Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.length; }
  const ratio = srcRate / 16000;
  const outLen = Math.max(1, Math.round(total / ratio));
  const buf = new ArrayBuffer(44 + outLen * 2);
  const v = new DataView(buf);
  const str = (p, s) => { for (let i = 0; i < s.length; i++) v.setUint8(p + i, s.charCodeAt(i)); };
  str(0, "RIFF"); v.setUint32(4, 36 + outLen * 2, true); str(8, "WAVE");
  str(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  str(36, "data"); v.setUint32(40, outLen * 2, true);
  for (let i = 0; i < outLen; i++) {
    const pos = i * ratio;
    const idx = Math.floor(pos);
    const frac = pos - idx;
    const s0 = merged[idx] || 0;
    const s1 = merged[Math.min(idx + 1, total - 1)] || s0;
    const s = Math.max(-1, Math.min(1, s0 + (s1 - s0) * frac));
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}

function micUI(etat) {  // null | "rec" | "trans"
  const box = $("#micetat");
  box.hidden = !etat;
  $(".box").classList.toggle("enregistre", etat === "rec");
  $("#micrec").hidden = etat !== "rec";
  $("#micspin").hidden = etat !== "trans";
  $("#micduree").hidden = etat !== "rec";
  box.querySelector(".niveau").hidden = etat !== "rec";
  $("#mictexte").textContent = etat === "rec" ? t("mic_rec") : etat === "trans" ? t("mic_trans") : "";
  if (etat === "rec") { $("#micduree").textContent = "0:00"; $("#micniveau").style.width = "0"; }
}

function setupLocalVoice(maxSec) {
  const mic = $("#micro");
  if (!navigator.mediaDevices?.getUserMedia) { mic.disabled = true; mic.title = t("novoice"); return; }
  let recState = null;
  const stopAndSend = async () => {
    if (!recState) return;
    const { ctx, proc, src, stream, chunks, timer, tick } = recState;
    recState = null;
    clearTimeout(timer);
    clearInterval(tick);
    proc.disconnect(); src.disconnect();
    stream.getTracks().forEach((tr) => tr.stop());
    const rate = ctx.sampleRate || 16000;
    await ctx.close().catch(() => {});
    mic.setAttribute("aria-pressed", "false");
    mic.disabled = true;
    micUI("trans");
    try {
      const fd = new FormData();
      if (chunks.reduce((a, c) => a + c.length, 0) < 800) { mic.disabled = false; micUI(null); toast(t("mic_vide")); return; }
      fd.append("fichier", encodeWav16k(chunks, rate), "question.wav");
      fd.append("mode", "auto");  // seul mode : langue détectée sur l'audio
      const r = await api("/api/upload/voix", fd, true);
      const before = $("#saisie").value;
      $("#saisie").value = (before ? before + " " : "") + (r.texte || ""); // affiché avant l'envoi, jamais envoyé seul
      $("#saisie").dispatchEvent(new Event("input"));
      toast(r.texte ? t("mic_relire") : t("mic_vide"));
    } catch (e) {
      toast(`${t("erreur")} : ${e.message}`, "erreur");
    }
    micUI(null);
    mic.disabled = false;
    $("#saisie").focus();
  };
  mic.addEventListener("click", async () => {
    if (recState) { await stopAndSend(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AC = window.AudioContext || window.webkitAudioContext;
      const ctx = new AC();
      const src = ctx.createMediaStreamSource(stream);
      const proc = ctx.createScriptProcessor(4096, 1, 1);
      const chunks = [];
      const zero = ctx.createGain();
      zero.gain.value = 0;
      proc.onaudioprocess = (ev) => { chunks.push(new Float32Array(ev.inputBuffer.getChannelData(0))); };
      src.connect(proc); proc.connect(zero); zero.connect(ctx.destination);
      const ana = ctx.createAnalyser();
      ana.fftSize = 512;
      src.connect(ana);
      const buf = new Uint8Array(ana.fftSize);
      const t0 = Date.now();
      const tick = setInterval(() => {  // durée et niveau sonore pendant l'enregistrement
        ana.getByteTimeDomainData(buf);
        let crete = 0;
        for (const v of buf) crete = Math.max(crete, Math.abs(v - 128));
        $("#micniveau").style.width = `${Math.min(100, Math.round(crete / 1.28))}%`;
        const s = Math.floor((Date.now() - t0) / 1000);
        $("#micduree").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
      }, 100);
      const timer = setTimeout(() => { stopAndSend(); }, (maxSec || 30) * 1000);
      recState = { ctx, proc, src, stream, chunks, timer, tick };
      micUI("rec");
      mic.setAttribute("aria-pressed", "true");
    } catch {
      toast(t("voix_nomic"));
    }
  });
}

function setupVoice() {
  if (state.voix?.stt_provider === "local") {
    applyLang();
    setupLocalVoice(state.voix.max_secondes || 30);
    return;
  }
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const mic = $("#micro");
  if (!SR) { mic.disabled = true; mic.title = t("novoice"); return; }
  let rec = null;
  mic.addEventListener("click", () => {
    if (rec) { rec.stop(); return; }
    rec = new SR();
    rec.lang = "fr-FR";  // repli navigateur (STT_PROVIDER=navigateur dans .env seulement)
    rec.interimResults = true;
    const before = $("#saisie").value;
    rec.onresult = (ev) => {
      const txt = Array.from(ev.results).map((r) => r[0].transcript).join(" ");
      $("#saisie").value = (before ? before + " " : "") + txt; // affiché avant l'envoi, jamais envoyé seul
    };
    rec.onend = () => { rec = null; mic.setAttribute("aria-pressed", "false"); $("#saisie").focus(); };
    rec.onerror = () => rec && rec.stop();
    mic.setAttribute("aria-pressed", "true");
    rec.start();
  });
}

// ------------------------------------------------------------------ thème, barre latérale, palette (lot 4)
function appliquerTheme(th) {
  if (th) document.documentElement.dataset.theme = th; else delete document.documentElement.dataset.theme;
  const sombre = th ? th === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  $("#theme").setAttribute("aria-pressed", String(sombre));
}
function basculerTheme() {
  const sombre = $("#theme").getAttribute("aria-pressed") === "true";
  const th = sombre ? "light" : "dark";
  store.set("afi.theme", th);
  appliquerTheme(th);
}
function replier(force) {
  const ferme = force ?? !$(".app").classList.contains("side-fermee");
  $(".app").classList.toggle("side-fermee", ferme);
  $("#replier").setAttribute("aria-expanded", String(!ferme));
  store.set("afi.side_fermee", ferme);
}
function tiroir(ouvert) {
  $("#side").classList.toggle("open", ouvert);
  $("#voile").classList.toggle("visible", ouvert);
  $("#menu").setAttribute("aria-expanded", String(ouvert));
  if (ouvert) $("#nouvelle").focus();
}
const COMMANDES = () => [
  { label: t("c_nouvelle"), kbd: "", run: () => { state.current = null; renderFil(); renderConvs(); $("#saisie").focus(); } },
  { label: t("c_chercher"), kbd: "", run: () => { if (innerWidth <= 900) tiroir(true); else replier(false); $("#recherche").focus(); } },
  { label: t("c_micro"), kbd: "", run: () => $("#micro").click() },
  { label: t("c_theme"), kbd: "", run: basculerTheme },
  { label: t("c_replier"), kbd: "", run: () => replier() },
  { label: t("c_deco"), kbd: "", run: () => $("#deconnexion").click() },
];
let palSel = 0, palItems = [], palRetour = null;
function paletteRendu() {
  const q = $("#palette-saisie").value.trim().toLowerCase();
  const flou = (s) => { let i = 0; for (const ch of s.toLowerCase()) if (ch === q[i]) i++; return i === q.length; };  // recherche floue
  const convs = state.convs.filter((c) => c.titre).map((c) => ({ label: c.titre, kbd: t("c_ouvrir"), run: () => ouvrir(c) }));
  palItems = [...COMMANDES(), ...convs].filter((x) => !q || flou(x.label)).slice(0, 12);
  palSel = Math.min(palSel, Math.max(0, palItems.length - 1));
  const ul = $("#palette-liste");
  ul.innerHTML = "";
  if (!palItems.length) { const li = el("li", { class: "vide-pal", role: "option", "aria-disabled": "true" }); li.textContent = t("c_aucun"); ul.append(li); return; }
  palItems.forEach((x, i) => {
    const li = el("li", { role: "option", id: `pal-${i}`, "aria-selected": String(i === palSel) });
    const s = el("span"); s.textContent = x.label;
    li.append(s);
    if (x.kbd) { const k = el("kbd"); k.textContent = x.kbd; li.append(k); }
    li.addEventListener("click", () => { palSel = i; paletteExec(); });
    ul.append(li);
  });
  $("#palette-saisie").setAttribute("aria-activedescendant", `pal-${palSel}`);
  ul.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
}
function paletteOuvrir() {
  if (!state.me) return;
  palRetour = document.activeElement;
  $("#palette-fond").hidden = false;
  $("#palette-saisie").value = "";
  palSel = 0;
  paletteRendu();
  $("#palette-saisie").focus();
}
function paletteFermer() { $("#palette-fond").hidden = true; palRetour?.focus?.(); }
function paletteExec() { const x = palItems[palSel]; paletteFermer(); x?.run(); }

// ------------------------------------------------------------------ démarrage
async function init() {
  appliquerTheme(store.get("afi.theme", null));
  if (store.get("afi.side_fermee", false) && innerWidth > 900) replier(true);
  $("#theme").addEventListener("click", basculerTheme);
  $("#replier").addEventListener("click", () => replier());
  $("#voile").addEventListener("click", () => tiroir(false));
  $("#palette-saisie").addEventListener("input", () => { palSel = 0; paletteRendu(); });
  $("#palette-saisie").addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); palSel = (palSel + 1) % Math.max(1, palItems.length); paletteRendu(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); palSel = (palSel - 1 + palItems.length) % Math.max(1, palItems.length); paletteRendu(); }
    else if (e.key === "Enter") { e.preventDefault(); paletteExec(); }
    else if (e.key === "Escape") { e.preventDefault(); paletteFermer(); }
    else if (e.key === "Tab") e.preventDefault();  // focus gardé dans la palette (fenêtre modale)
  });
  $("#palette-fond").addEventListener("click", (e) => { if (e.target === $("#palette-fond")) paletteFermer(); });
  applyLang();
  const nouvelle = () => { state.current = null; renderFil(); renderConvs(); $("#saisie").focus(); };
  $("#nouvelle").addEventListener("click", nouvelle);
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("#palette-fond").hidden ? paletteOuvrir() : paletteFermer(); }
    else if (e.key === "Escape" && $("#side").classList.contains("open")) tiroir(false);
  });
  $("#recherche").addEventListener("input", rechercher);
  $("#menu").addEventListener("click", () => tiroir(!$("#side").classList.contains("open")));
  $("#form").addEventListener("submit", (e) => { e.preventDefault(); send($("#saisie").value); });
  $("#saisie").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send($("#saisie").value); }
  });
  $("#saisie").addEventListener("input", (e) => { e.target.style.height = "auto"; e.target.style.height = Math.min(e.target.scrollHeight, 200) + "px"; });
  $("#joindre").addEventListener("click", () => $("#file").click());
  $("#file").addEventListener("change", (e) => { upload(e.target.files[0]); e.target.value = ""; });
  const drop = $("#drop");
  let depth = 0;
  document.addEventListener("dragenter", (e) => { e.preventDefault(); depth++; drop.hidden = false; });
  document.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; drop.hidden = true; } });
  document.addEventListener("dragover", (e) => e.preventDefault());
  document.addEventListener("drop", (e) => { e.preventDefault(); depth = 0; drop.hidden = true; upload(e.dataTransfer.files[0]); });

  try {
    state.voix = await api("/api/voix/config").catch(() => ({ stt_provider: "navigateur", max_secondes: 30 }));
    setupVoice();
    state.users = await api("/api/users");
    $("#login-form").addEventListener("submit", doLogin);
    $("#deconnexion").addEventListener("click", async () => { await api("/api/logout", {}).catch(() => {}); showLogin(); });
    state.me = await api("/api/me").catch(() => null);  // 401 : écran de connexion
    renderMoi();
    state.info = await api("/api/info");
    $("#modele").textContent = modelLabel();
  } catch (e) {
    $("#modele").textContent = `${t("erreur")} : ${e.message}`;
  }
  loadConvs();
}
init();
