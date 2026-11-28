"""Mémoire des conversations, conservée côté serveur.

- L'historique stocké fait foi : un client ne peut pas injecter de fausses réponses de l'assistant. Pour une
  conversation encore vide côté serveur (ancienne conversation du navigateur), seuls les messages UTILISATEUR
  envoyés par le client sont repris.
- Toute la conversation sert à extraire les faits (marché, montant, nature, secteur : `conversation_context`).
- Le LLM reçoit les derniers échanges ET une mémoire structurée de toute la conversation : articles cités, outils
  utilisés, refus, validations demandées, fichiers joints, questions plus anciennes.
"""

from collections import Counter
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from core.context import Principal
from core.models import Conversation, ConversationFile, ConversationMessage, utcnow

DERNIERS_ECHANGES = 8  # transmis tels quels au LLM ; le reste est résumé


class ConversationInterdite(PermissionError):
    pass


def _conversation(session: Session, p: Principal, conversation_id: str, creer: bool) -> Conversation | None:
    c = session.get(Conversation, conversation_id)
    if c is not None and c.user_id != p.user_id:
        raise ConversationInterdite("Conversation introuvable.")
    if c is None and creer:
        c = Conversation(id=conversation_id, user_id=p.user_id)
        session.add(c)
        session.flush()
    return c


def messages(session: Session, conversation_id: str) -> list[ConversationMessage]:
    return list(session.scalars(select(ConversationMessage).where(ConversationMessage.conversation_id == conversation_id)
                                .order_by(ConversationMessage.id)))


def resume(session: Session, conversation_id: str, msgs: list[ConversationMessage]) -> dict[str, Any]:
    articles, outils, refus, validations = [], Counter(), [], []
    for m in msgs:
        if m.role != "assistant":
            continue
        d = m.donnees or {}
        for s in d.get("sources", []):
            key = f"{s.get('texte')}, art. {s.get('article')}"
            if key not in articles:
                articles.append(key)
        outils.update(d.get("outils", []))
        if d.get("refus_n3"):
            refus.append(d["refus_n3"])
        validations += d.get("validations", [])
    anciennes = [m.contenu[:150] for m in msgs[:-DERNIERS_ECHANGES] if m.role == "user"]
    fichiers = [{"fichier_id": f.id, "nom": f.nom} for f in session.scalars(
        select(ConversationFile).where(ConversationFile.conversation_id == conversation_id))]
    # les premières questions posent souvent le sujet : on garde les 2 premières et les 8 plus récentes
    anciennes = anciennes if len(anciennes) <= 10 else anciennes[:2] + anciennes[-8:]
    return {"echanges": len(msgs), "questions_anterieures": anciennes, "articles_cites": articles[-15:],
            "outils_utilises": dict(outils), "refus_actions_reservees": refus[-5:], "validations_demandees": validations[-5:],
            "fichiers_joints": fichiers}


def preparer(session: Session, p: Principal, inp):
    """Remplace l'historique envoyé par le client par celui du serveur et ajoute la mémoire structurée."""
    if not inp.conversation_id:
        return inp.model_copy(update={"memoire": None})
    c = _conversation(session, p, inp.conversation_id, creer=False)
    msgs = messages(session, c.id) if c else []
    if msgs:
        from agents.orchestrator.chat import Tour as T

        hist = [T(role=m.role, contenu=m.contenu[:8000]) for m in msgs]
    else:  # conversation inconnue du serveur : on ne reprend que les questions de l'utilisateur
        hist = [h for h in inp.historique if h.role == "user"]
    return inp.model_copy(update={"historique": hist, "memoire": resume(session, inp.conversation_id, msgs) if msgs else None})


def enregistrer(session: Session, p: Principal, conversation_id: str | None, question: str, out) -> None:
    if not conversation_id:
        return
    c = _conversation(session, p, conversation_id, creer=True)
    if not c.titre:
        c.titre = question[:80]
    donnees = {"sources": [s.model_dump() for s in out.sources], "outils": [o.get("outil") or o.get("nom") for o in out.outils],
               "intention": out.intention, "refus_n3": out.refus_n3,
               "validations": [v.get("validation_id") for v in out.validations if isinstance(v, dict)]}
    session.add(ConversationMessage(conversation_id=c.id, role="user", contenu=question))
    session.add(ConversationMessage(conversation_id=c.id, role="assistant", contenu=out.reponse, donnees=donnees))
    c.updated_at = utcnow()
    session.commit()


def lister(session: Session, p: Principal) -> list[Conversation]:
    return list(session.scalars(select(Conversation).where(Conversation.user_id == p.user_id)
                                .order_by(Conversation.updated_at.desc())))


def supprimer(session: Session, p: Principal, conversation_id: str) -> bool:
    c = _conversation(session, p, conversation_id, creer=False)
    if c is None:
        return False
    session.execute(delete(ConversationMessage).where(ConversationMessage.conversation_id == c.id))
    session.execute(delete(ConversationFile).where(ConversationFile.conversation_id == c.id))
    session.delete(c)
    session.commit()
    return True
