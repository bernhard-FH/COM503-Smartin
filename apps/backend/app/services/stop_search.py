import csv
import re
import unicodedata
from pathlib import Path

from app.domain.transit import Stop

SOURCE = "wienerlinien"


def normalize(text: str) -> str:
    """Kleinschreibung, ohne Umlaute/Akzente und Satzzeichen ('Wäh. Str.' -> 'wah str')."""
    text = text.casefold().replace("ß", "ss")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


class StopSearchService:
    """Haltestellensuche über die OGD-Haltestellenliste der Wiener Linien.

    `provider_id` ist die DIVA-Nummer der Haltestelle (nicht der Steig/RBL).
    Die Liste wird beim ersten Gebrauch geladen, nicht beim Start.
    """

    def __init__(self, csv_path: Path) -> None:
        self._csv_path = csv_path
        self._stops: list[tuple[str, Stop]] | None = None

    def _load(self) -> list[tuple[str, Stop]]:
        if self._stops is None:
            with self._csv_path.open(encoding="utf-8-sig", newline="") as file:
                rows = csv.DictReader(file, delimiter=";")
                self._stops = [
                    (
                        normalize(row["PlatformText"]),
                        Stop(
                            provider=SOURCE,
                            provider_id=row["DIVA"].strip(),
                            name=row["PlatformText"].strip(),
                        ),
                    )
                    for row in rows
                    if row.get("DIVA") and row.get("PlatformText")
                ]
        return self._stops

    def get(self, diva: str) -> Stop | None:
        """Haltestelle zur DIVA-Nummer oder None, wenn sie nicht in der Liste steht."""
        return next((stop for _, stop in self._load() if stop.provider_id == diva), None)

    def search(self, query: str, limit: int = 5) -> list[Stop]:
        """Treffer nach Güte: exakt, Präfix, Wortanfänge, enthalten.

        Mehrere Treffer bedeuten: beim Nutzer nachfragen.
        """
        q = normalize(query)
        if len(q) < 2:
            return []
        tokens = q.split()
        scored: list[tuple[int, str, Stop]] = []
        for norm, stop in self._load():
            if norm == q:
                rank = 0
            elif norm.startswith(q):
                rank = 1
            elif all(any(w.startswith(t) for w in norm.split()) for t in tokens):
                rank = 2
            elif q in norm:
                rank = 3
            else:
                continue
            scored.append((rank, stop.name, stop))
        scored.sort(key=lambda item: (item[0], item[1]))
        return [stop for _, _, stop in scored[:limit]]
