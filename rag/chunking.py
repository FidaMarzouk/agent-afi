"""Découpage des documents en passages.

Format d'entrée (Markdown) :
- `## Article 50` / `## الفصل 50` : un passage par article ; un article long est découpé par alinéa avec rappel
  de l'article parent ;
- `## Q-...` avec `**Question :**`, `**Réponse :**`, `**Contexte :**` : la paire question-réponse reste ENTIÈRE ;
  `(aucune)` marque une question sans réponse ;
- `## Section ...` : une section avec son titre ;
- tableaux Markdown : conservés avec leurs en-têtes (en-tête répété si le tableau est découpé) ;
- `<!-- page: N -->` : numéro de page ; `<!-- regle: cle=valeur -->` : assertion servant à détecter les
  contradictions entre sources (retirée du texte affiché).
"""

import re
from dataclasses import dataclass, field

HEAD = re.compile(r"^##\s+(.+?)\s*$")
ARTICLE = re.compile(r"^(?:Article|Art\.)\s+(\d+[a-z]*(?:\s*bis)?)\b|^الفصل\s+(\d+)", re.IGNORECASE)
PAGE = re.compile(r"<!--\s*page:\s*(\d+)\s*-->")
RULE = re.compile(r"<!--\s*regle:\s*([\w.]+)\s*=\s*([^\s>]+)\s*-->")
QA_FIELD = re.compile(r"^\*\*(Question|Réponse|Reponse|Contexte)\s*:\*\*\s*(.*)$")
MAX_CHARS = 1500


@dataclass
class RawChunk:
    kind: str
    titre: str
    texte: str
    article: str | None = None
    page: int | None = None
    qa_statut: str | None = None
    assertions: dict[str, str] = field(default_factory=dict)


def _split_long(titre: str, body: str) -> list[str]:
    if len(body) <= MAX_CHARS:
        return [body]
    parts, cur = [], ""
    blocks = re.split(r"\n\s*\n", body)
    for b in blocks:
        lines = b.splitlines()
        if len(lines) > 2 and lines[0].startswith("|") and set(lines[1].replace("|", "").strip()) <= set("-: "):
            header, rows = lines[:2], lines[2:]
            chunk_rows: list[str] = []
            for row in rows:  # tableau découpé : en-têtes répétés
                if len("\n".join(header + chunk_rows + [row])) > MAX_CHARS and chunk_rows:
                    parts.append("\n".join(header + chunk_rows))
                    chunk_rows = []
                chunk_rows.append(row)
            if chunk_rows:
                parts.append("\n".join(header + chunk_rows))
            continue
        if len(cur) + len(b) > MAX_CHARS and cur:
            parts.append(cur)
            cur = ""
        cur = f"{cur}\n\n{b}" if cur else b
    if cur:
        parts.append(cur)
    return [f"{titre} (suite {i + 1}/{len(parts)})\n{p}" if len(parts) > 1 else p for i, p in enumerate(parts)]


def chunk_markdown(text: str) -> list[RawChunk]:
    sections: list[tuple[str, list[str], int | None]] = []
    page: int | None = None
    cur_title, cur_lines, cur_page = None, [], None
    for line in text.splitlines():
        m = PAGE.search(line)
        if m:
            page = int(m.group(1))
            continue
        h = HEAD.match(line)
        if h:
            if cur_title is not None:
                sections.append((cur_title, cur_lines, cur_page))
            cur_title, cur_lines, cur_page = h.group(1), [], page
            continue
        if cur_title is not None:
            cur_lines.append(line)
    if cur_title is not None:
        sections.append((cur_title, cur_lines, cur_page))

    out: list[RawChunk] = []
    for titre, lines, pg in sections:
        raw = "\n".join(lines)
        assertions = {k: v for k, v in RULE.findall(raw)}
        body = RULE.sub("", raw).strip()
        qa = {}
        for line in body.splitlines():
            q = QA_FIELD.match(line.strip())
            if q:
                qa[q.group(1).replace("Reponse", "Réponse")] = q.group(2).strip()
        if "Question" in qa:
            rep = qa.get("Réponse", "")
            sans = not rep or rep.lower().strip("() ") in ("aucune", "néant", "")
            out.append(RawChunk("qa", titre, f"{titre}\n{body}", page=pg, assertions=assertions,
                                qa_statut="sans_reponse" if sans else "repondue"))
            continue
        a = ARTICLE.match(titre)
        kind = "article" if a else ("table" if body.lstrip().startswith("|") else "section")
        article = (a.group(1) or a.group(2)) if a else None
        for piece in _split_long(titre, body):
            out.append(RawChunk(kind, titre, f"{titre}\n{piece}" if not piece.startswith(titre) else piece,
                                article=article, page=pg, assertions=assertions))
    return out
