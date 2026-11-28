"""Authentification de démonstration : comptes FICTIFS, mots de passe hachés (scrypt), sessions par cookie.

- Les empreintes sont dans data/fixtures/users.yaml (`mot_de_passe`), jamais les mots de passe.
- La session est un jeton aléatoire gardé en mémoire du serveur (cookie HttpOnly, SameSite=Strict) : un redémarrage
  déconnecte tout le monde. shortcut: sessions et limites de débit en mémoire d'un seul processus ; passer à une
  table ou à Redis s'il y a plusieurs processus.
- Le serveur ne croit jamais un user_id envoyé par le client : l'utilisateur vient de la session.
"""

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque

SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
SESSION_TTL_S = 8 * 3600
_LEURRE = "scrypt$00000000000000000000000000000000$" + "0" * 64  # temps constant si l'utilisateur est inconnu


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **SCRYPT).hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    try:
        algo, salt, digest = (stored or _LEURRE).split("$")
        calc = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **SCRYPT).hex()
    except ValueError:
        return False
    return algo == "scrypt" and stored is not None and hmac.compare_digest(calc, digest)


class Sessions:
    def __init__(self, ttl_s: int = SESSION_TTL_S):
        self.ttl_s, self._d, self._lock = ttl_s, {}, threading.Lock()

    def create(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._d[token] = (user_id, time.monotonic() + self.ttl_s)
        return token

    def get(self, token: str | None) -> str | None:
        with self._lock:
            item = self._d.get(token or "")
            if item and item[1] > time.monotonic():
                return item[0]
            self._d.pop(token or "", None)
        return None

    def delete(self, token: str | None) -> None:
        with self._lock:
            self._d.pop(token or "", None)


class RateLimiter:
    """Fenêtre glissante : au plus `limit` appels par `window_s` secondes et par clé."""

    def __init__(self):
        self._d: dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_s: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._d.setdefault(key, deque())
            while q and q[0] <= now - window_s:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True
