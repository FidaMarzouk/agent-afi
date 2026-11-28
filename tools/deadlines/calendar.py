"""Calendrier de computation (jours ouvrables). Données : rules/calendrier.yaml (FICTIF à ce stade)."""

from dataclasses import dataclass
from datetime import date, timedelta

from tools.rules.repository import RuleRepository

JOURS = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6}


class OutOfCalendar(ValueError):
    """Date hors de la période couverte par le calendrier : jours ouvrables non calculables."""


@dataclass(frozen=True)
class Calendar:
    weekend: frozenset[int]
    jours_feries: dict[date, str]
    debut: date
    fin: date
    fictif: bool
    version: str

    @classmethod
    def load(cls, repo: RuleRepository | None = None) -> "Calendar":
        data = (repo or RuleRepository()).get("CALENDRIER").data
        return cls(
            weekend=frozenset(JOURS[j] for j in data["jours_non_ouvrables_semaine"]),
            jours_feries={date.fromisoformat(str(f["date"])): f["libelle"] for f in data.get("jours_feries", [])},
            debut=date.fromisoformat(str(data["couverture"]["debut"])),
            fin=date.fromisoformat(str(data["couverture"]["fin"])),
            fictif=bool(data.get("fictif")),
            version=str(data.get("version")),
        )

    def _check(self, d: date) -> None:
        if not (self.debut <= d <= self.fin):
            raise OutOfCalendar(f"{d.isoformat()} hors du calendrier ({self.debut} → {self.fin}).")

    def is_working_day(self, d: date) -> bool:
        self._check(d)
        return d.weekday() not in self.weekend and d not in self.jours_feries

    def why_not_working(self, d: date) -> str | None:
        if d in self.jours_feries:
            return self.jours_feries[d]
        if d.weekday() in self.weekend:
            return "fin de semaine"
        return None

    def count_days(self, start: date, end: date, *, ouvrables: bool, include_start: bool) -> int:
        """Jours dans l'intervalle (start, end) exclusif, ou [start, end) si include_start."""
        d = start if include_start else start + timedelta(days=1)
        n = 0
        while d < end:
            if not ouvrables or self.is_working_day(d):
                n += 1
            d += timedelta(days=1)
        return n
