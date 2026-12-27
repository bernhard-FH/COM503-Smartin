import csv
import math
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from app.domain.transit import Location, NearbyStop, Stop

SOURCE = "wienerlinien"
EARTH_RADIUS_M = 6_371_000
# Luftlinie, danach ist eine Haltestelle nicht mehr sinnvoll "in der Nähe".
NEARBY_RADIUS_M = 1500
# Abgleich ähnlicher Namen, erprobt mit typischen Hör- und Tippfehlern an der echten Liste.
MIN_SIMILARITY = 0.82  # darunter z. B. Mödling/Meidling (0,8)
SIMILARITY_GAP = 0.05
MIN_SIMILAR_LENGTH = 5
# Größere Unterschiede sind meist andere Orte ("Graz Hauptbahnhof" ist nicht "Hauptbahnhof").
MAX_LENGTH_DIFFERENCE = 2


def normalize(text: str) -> str:
    """Kleinschreibung, ohne Umlaute/Akzente und Satzzeichen ('Wäh. Str.' -> 'wah str')."""
    text = text.casefold().replace("ß", "ss")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Luftlinie in Metern (Haversine)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((phi2 - phi1) / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def _similarity(matcher: SequenceMatcher, name: str) -> float:
    """Ähnlichkeit zur gesuchten Zeichenfolge (`seq2`), 0 unterhalb der Mindestwerte."""
    if abs(len(name) - len(matcher.b)) > MAX_LENGTH_DIFFERENCE:
        return 0.0
    matcher.set_seq1(name)
    if matcher.quick_ratio() < MIN_SIMILARITY:
        return 0.0
    ratio = matcher.ratio()
    return ratio if ratio >= MIN_SIMILARITY else 0.0


class StopSearchService:
    """Haltestellensuche über die OGD-Haltestellenliste der Wiener Linien.

    `provider_id` ist die DIVA-Nummer der Haltestelle (nicht der Steig/RBL).
    Die Liste wird beim ersten Gebrauch geladen, nicht beim Start.
    """

    def __init__(self, csv_path: Path) -> None:
        self._csv_path = csv_path
        self._stops: list[tuple[str, Stop]] | None = None
        self._coordinates: dict[str, tuple[float, float]] = {}

    def _load(self) -> list[tuple[str, Stop]]:
        if self._stops is None:
            with self._csv_path.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file, delimiter=";"))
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
                self._coordinates = {
                    row["DIVA"].strip(): (float(row["Latitude"]), float(row["Longitude"]))
                    for row in rows
                    if row.get("DIVA") and row.get("Latitude") and row.get("Longitude")
                }
        return self._stops

    def get(self, diva: str) -> Stop | None:
        """Haltestelle zur DIVA-Nummer oder None, wenn sie nicht in der Liste steht."""
        return next((stop for _, stop in self._load() if stop.provider_id == diva), None)

    def nearby(self, location: Location, radius_m: int, limit: int) -> list[NearbyStop]:
        """Nächstgelegene Haltestellen im Umkreis, nach Luftlinie sortiert."""
        found: list[NearbyStop] = []
        for _, stop in self._load():
            position = self._coordinates.get(stop.provider_id)
            if position is None:
                continue
            distance = distance_m(location.latitude, location.longitude, *position)
            if distance <= radius_m:
                found.append(NearbyStop(**stop.model_dump(), distance_m=round(distance)))
        found.sort(key=lambda stop: stop.distance_m)
        return found[:limit]

    def search(self, query: str, limit: int = 5) -> list[Stop]:
        """Direkte Treffer, sonst ähnlich geschriebene Namen.

        Mehrere Treffer bedeuten: beim Nutzer nachfragen.
        """
        return self.match(query, limit) or self.similar(query, limit)

    def similar(self, query: str, limit: int = 5) -> list[Stop]:
        """Ähnlich geschriebene Namen, z. B. nach Hör- oder Tippfehlern ("Otto Kring").

        Leerzeichen zählen nicht. Passt ein ganzer Name mindestens so gut wie jeder Namensteil,
        entfallen Treffer, bei denen nur ein Teil passt ("Ottakring" vor "Klinik Ottakring").
        """
        wanted = "".join(normalize(query).split())
        if len(wanted) < MIN_SIMILAR_LENGTH:
            return []
        matcher = SequenceMatcher(b=wanted, autojunk=False)
        whole: list[tuple[float, Stop]] = []
        partial: list[tuple[float, Stop]] = []
        for norm, stop in self._load():
            score = _similarity(matcher, norm.replace(" ", ""))
            if score:
                whole.append((score, stop))
            words = norm.split()
            score = max(
                (
                    _similarity(matcher, "".join(words[start:end]))
                    for start in range(len(words))
                    for end in range(start + 1, len(words) + 1)
                ),
                default=0.0,
            )
            if score:
                partial.append((score, stop))
        best_whole = max((score for score, _ in whole), default=0.0)
        best_partial = max((score for score, _ in partial), default=0.0)
        found = whole if best_whole >= best_partial else partial
        found.sort(key=lambda item: (-item[0], item[1].name))
        return [stop for score, stop in found if score >= found[0][0] - SIMILARITY_GAP][:limit]

    def match(self, query: str, limit: int = 5) -> list[Stop]:
        """Direkte Treffer nach Güte: exakt, Präfix, Wortanfänge, enthalten."""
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
