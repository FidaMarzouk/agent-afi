"""Client de test de l'API : se connecte par /api/login (comptes FICTIFS) avant une requête qui porte un user_id.

Le serveur ignore ce user_id (l'identité vient du cookie de session) : il sert seulement à dire au test
« agir en tant que ». La connexion passe par le vrai point d'entrée, mot de passe compris.
"""

from fastapi.testclient import TestClient

MOT_DE_PASSE_DEMO = "AFI-demo-2026"  # comptes FICTIFS : voir docs/securite.md


class LoginClient(TestClient):
    utilisateur: str | None = None

    def request(self, method, url, **kw):
        uid = next((src.get("user_id") for src in (kw.get("json"), kw.get("data"), kw.get("params"))
                    if isinstance(src, dict) and src.get("user_id")), None)
        if uid and uid != self.utilisateur and not str(url).endswith("/api/login"):
            self.cookies.clear()
            ok = super().request("POST", "/api/login", json={"user_id": uid, "mot_de_passe": MOT_DE_PASSE_DEMO})
            self.utilisateur = uid if ok.status_code == 200 else None
        return super().request(method, url, **kw)
