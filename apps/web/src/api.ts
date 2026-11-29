// Appels à l'API FastAPI (même origine, cookie de session HttpOnly). Délai maximal : 90 s.
export class ApiError extends Error { constructor(msg: string, public status = 0) { super(msg); } }
let onUnauthorized: () => void = () => {};
export const setOnUnauthorized = (f: () => void) => { onUnauthorized = f; };

export async function api<T = any>(url: string, body?: unknown, method = "POST"): Promise<T> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 90000);
  const isForm = body instanceof FormData;
  let res: Response;
  try {
    res = await fetch(url, body === undefined ? { signal: ctl.signal } : {
      method, signal: ctl.signal,
      headers: isForm || body === null ? {} : { "Content-Type": "application/json" },
      body: body === null ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch (e) {
    throw new ApiError((e as Error).name === "AbortError" ? "Délai dépassé : le serveur n'a pas répondu en 90 s." : "Serveur injoignable.");
  } finally { clearTimeout(timer); }
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && url !== "/api/login") onUnauthorized();
  if (!res.ok) throw new ApiError(typeof data.detail === "string" ? data.detail : `Erreur HTTP ${res.status}`, res.status);
  return data as T;
}

export type Me = { id: string; roles: string[] };
export type User = { id: string; libelle: string; roles: string[] };
export type Conv = { id: string; titre: string; maj: string; messages: Msg[] | null };
export type Source = { texte: string; article: string; version: string; lien: string; page?: string | number | null };
export type Validation = { validation_id: string; outil: string; message: string; apercu: unknown; demande_par?: string;
  roles_validateurs?: string[]; statut?: string };
export type Reponse = {
  reponse?: string; etiquette?: string; agent?: string; langue?: string; duree_ms?: number; chemin?: string; modele?: string;
  hors_sujet?: boolean; sources?: Source[]; calculs?: any[]; elements?: { texte: string; etiquette: string; sources?: Source[] }[];
  informations_manquantes?: string[]; avertissements?: string[]; validations?: Validation[];
  refus_n3?: { libelle: string; preparation_proposee: string } | null; outils?: { outil: string; agent: string; statut: string; audit_id?: number }[];
  erreur?: string; question?: string;
};
export type Msg = { role: "user"; contenu: string } | { role: "assistant"; data: Reponse };
