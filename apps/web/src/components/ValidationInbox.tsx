import { useCallback, useEffect, useState } from "react";
import { Check, RefreshCw, ShieldAlert, X } from "lucide-react";
import { api, type Me, type Validation, type ValidationInboxItem, type ValidationResult } from "../api";
import { ValidationDecisionControls } from "./ValidationDecisionControls";

function statutLabel(statut: string) {
  if (statut === "en_attente") return "En attente de validation";
  if (statut === "executee") return "Approuvée et exécutée";
  if (statut === "rejetee") return "Refusée, action non exécutée";
  if (statut === "approuvee") return "Approuvée, exécution non confirmée";
  return `Statut : ${statut}`;
}

function marketId(apercu: unknown) {
  if (!apercu || typeof apercu !== "object") return null;
  const data = apercu as Record<string, unknown>;
  const value = data.marche_id ?? data.market_id;
  return typeof value === "string" ? value : null;
}

function RequestDetails({ item }: { item: ValidationInboxItem }) {
  const mid = marketId(item.apercu);
  return (
    <>
      <dl className="mt-2 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
        <div><dt className="inline text-muted">Outil : </dt><dd dir="ltr" className="inline break-all font-medium">{item.outil}</dd></div>
        {mid && <div><dt className="inline text-muted">Marché : </dt><dd dir="ltr" className="inline font-medium">{mid}</dd></div>}
        <div><dt className="inline text-muted">Demandeur : </dt><dd dir="ltr" className="inline font-medium">{item.demande_par}</dd></div>
        {item.created_at && <div><dt className="inline text-muted">Demandée le : </dt>
          <dd dir="ltr" className="inline">{new Date(item.created_at).toLocaleString("fr-FR")}</dd></div>}
      </dl>
      <details className="mt-2 rounded-lg border border-line bg-surface-2">
        <summary className="cursor-pointer px-3 py-2 text-sm font-medium">Détails de la demande</summary>
        <pre dir="ltr" className="max-h-64 overflow-auto border-t border-line p-3 text-xs">{JSON.stringify(item.apercu, null, 2)}</pre>
      </details>
    </>
  );
}

function ValidationItem({ item, onResult }: {
  item: ValidationInboxItem;
  onResult: (item: ValidationInboxItem, result: ValidationResult) => void;
}) {
  return (
    <article className="rounded-xl border border-line bg-surface p-3 sm:p-4">
      <div className="flex flex-wrap items-center gap-2">
        <ShieldAlert aria-hidden className="size-4 shrink-0 text-warn" />
        <h3 dir="ltr" className="min-w-0 flex-1 break-words text-sm font-semibold">{item.outil}</h3>
        <span className="rounded-full border border-orange-brule px-2 py-0.5 text-xs font-medium text-warn">À traiter</span>
      </div>
      <RequestDetails item={item} />
      <ValidationDecisionControls validationId={item.validation_id} onResult={(result) => onResult(item, result)} />
    </article>
  );
}

function OwnRequest({ item }: { item: ValidationInboxItem }) {
  const terminal = item.statut !== "en_attente";
  return (
    <article className="rounded-xl border border-line bg-surface p-3 sm:p-4">
      <div className="flex flex-wrap items-center gap-2">
        {item.statut === "executee" ? <Check aria-hidden className="size-4 text-ok" />
          : item.statut === "rejetee" ? <X aria-hidden className="size-4 text-danger" />
            : <ShieldAlert aria-hidden className="size-4 text-warn" />}
        <h3 dir="ltr" className="min-w-0 flex-1 break-words text-sm font-semibold">{item.outil}</h3>
        <span className="text-xs font-medium text-muted">{statutLabel(item.statut)}</span>
      </div>
      <RequestDetails item={item} />
      {item.decide_par && <p className="mt-2 text-sm text-muted">Décidée par <bdi dir="ltr">{item.decide_par}</bdi>
        {item.decided_at ? ` · ${new Date(item.decided_at).toLocaleString("fr-FR")}` : ""}</p>}
      {item.motif && <p className="mt-1 text-sm"><span className="font-medium">Motif :</span> <bdi dir="auto">{item.motif}</bdi></p>}
      {!terminal && <p className="mt-2 text-sm text-warn">Votre demande attend une autre personne habilitée.</p>}
    </article>
  );
}

export function ValidationInbox({ me, onValidationResult }: {
  me: Me;
  onValidationResult?: (validation: Validation, result: ValidationResult) => void;
}) {
  const [items, setItems] = useState<ValidationInboxItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastDecision, setLastDecision] = useState("");
  const [lastDecisionResult, setLastDecisionResult] = useState<ValidationResult | null>(null);

  const refresh = useCallback(async () => {
    setError("");
    setLoading(true);
    try {
      setItems(await api<ValidationInboxItem[]>("/api/validations"));
    } catch (e) {
      setItems([]);
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 15000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const onResult = (item: ValidationInboxItem, result: ValidationResult) => {
    const validation: Validation = {
      validation_id: item.validation_id, outil: item.outil, apercu: item.apercu,
      demande_par: item.demande_par, statut: result.statut,
    };
    const outcome = result.message || statutLabel(result.statut);
    setLastDecision(`${item.outil} : ${outcome}`);
    setLastDecisionResult(result);
    onValidationResult?.(validation, result);
    void refresh();
  };

  const actionable = items.filter((item) => item.statut === "en_attente" && item.peut_valider);
  const mine = items.filter((item) => item.demande_par === me.id);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted">La liste respecte les habilitations appliquées par le serveur.</p>
        <button type="button" onClick={() => void refresh()} disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-line-strong px-3 py-1.5 text-sm hover:bg-surface-3 disabled:opacity-50">
          <RefreshCw aria-hidden className={`size-4 ${loading ? "animate-spin" : ""}`} /> Actualiser
        </button>
      </div>
      {error && <p role="alert" className="rounded-lg border border-danger/50 bg-surface p-3 text-sm text-danger">{error}</p>}
      {lastDecision && <p role="status" dir="auto" className="rounded-lg border border-line bg-surface p-3 text-sm">{lastDecision}</p>}
      {lastDecisionResult && (lastDecisionResult.resultat || lastDecisionResult.controle) && (
        <details className="rounded-lg border border-line bg-surface">
          <summary className="cursor-pointer px-3 py-2 text-sm font-medium">Détails du résultat retourné</summary>
          <pre dir="ltr" className="max-h-64 overflow-auto border-t border-line p-3 text-xs">
            {JSON.stringify({ resultat: lastDecisionResult.resultat, controle: lastDecisionResult.controle }, null, 2)}
          </pre>
        </details>
      )}
      <section aria-labelledby="n2-pending-title" className="space-y-3">
        <h2 id="n2-pending-title" className="text-base font-semibold">Demandes à valider ({actionable.length})</h2>
        {!loading && !error && !actionable.length && <p className="rounded-lg border border-dashed border-line-strong p-4 text-sm text-muted">
          Aucune demande en attente pour vos habilitations.
        </p>}
        {actionable.map((item) => <ValidationItem key={item.validation_id} item={item} onResult={onResult} />)}
      </section>
      <section aria-labelledby="n2-mine-title" className="space-y-3">
        <h2 id="n2-mine-title" className="text-base font-semibold">Mes demandes ({mine.length})</h2>
        {!loading && !error && !mine.length && <p className="rounded-lg border border-dashed border-line-strong p-4 text-sm text-muted">
          Vous n’avez pas de demande récente à afficher.
        </p>}
        {mine.map((item) => <OwnRequest key={item.validation_id} item={item} />)}
      </section>
    </div>
  );
}
