import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { api, type Me, type User } from "../api";

export function Login({ onLogged }: { onLogged: (m: Me) => void }) {
  const [users, setUsers] = useState<User[]>([]);
  const [uid, setUid] = useState("");
  const [mdp, setMdp] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api<User[]>("/api/users").then((u) => { setUsers(u); setUid(u[0]?.id ?? ""); }).catch((e) => setErr(e.message)); }, []);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try { onLogged(await api<Me>("/api/login", { user_id: uid, mot_de_passe: mdp })); }
    catch (e) { setErr((e as Error).message); setBusy(false); }
  };
  return (
    <main className="flex min-h-full items-center justify-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl border border-line bg-surface p-6 shadow-sm">
        <img src="/static/brand/logo-afi.png" alt="Agence Foncière Industrielle" className="h-12 w-auto rounded-lg bg-white p-1" />
        <h1 className="mt-5 text-xl font-semibold">Agent des marchés publics</h1>
        <p className="mt-1 text-sm text-muted">Connexion · comptes de démonstration <span className="font-medium">FICTIFS</span></p>
        <label htmlFor="login-user" className="mt-5 block text-sm font-medium">Compte</label>
        <select id="login-user" value={uid} onChange={(e) => setUid(e.target.value)} required
          className="mt-1 w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm focus:border-accent focus:outline-none">
          {users.map((u) => <option key={u.id} value={u.id}>{u.libelle}{u.roles.length ? "" : " (aucun rôle)"}</option>)}
        </select>
        <label htmlFor="login-mdp" className="mt-3 block text-sm font-medium">Mot de passe</label>
        <input id="login-mdp" type="password" autoComplete="current-password" required value={mdp} onChange={(e) => setMdp(e.target.value)}
          className="mt-1 w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm focus:border-accent focus:outline-none" />
        {err && <p role="alert" className="mt-3 text-sm text-danger">{err}</p>}
        <button disabled={busy || !uid} className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-3 py-2 text-sm font-semibold text-accent-ink hover:opacity-90 disabled:opacity-50">
          {busy && <Loader2 aria-hidden className="size-4 animate-spin" />} Se connecter
        </button>
      </form>
    </main>
  );
}
