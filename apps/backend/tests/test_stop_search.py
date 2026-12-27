from pathlib import Path

import pytest

from app.config import Settings
from app.services.stop_search import StopSearchService, normalize

# TESTDATEN: kleine, vom Format der OGD-Haltestellenliste abgeleitete Auswahl.
CSV = """DIVA;PlatformText;Municipality;MunicipalityID;Longitude;Latitude\r
60201510;Währinger Straße-Volksoper;Wien;49000001;16.3493292;48.2252706\r
60200001;Schrankenberggasse;Wien;49000001;16.3898073;48.1738011\r
60200100;Karlsplatz;Wien;49000001;16.3700000;48.2000000\r
60200101;Karlsplatz Oper;Wien;49000001;16.3690000;48.2010000\r
60200200;Wien Hauptbahnhof;Wien;49000001;16.3770000;48.1850000\r
60200201;Bahnhof Meidling;Wien;49000001;16.3300000;48.1750000\r
"""


def make_service(tmp_path):
    path = tmp_path / "haltestellen.csv"
    path.write_text(CSV, encoding="utf-8")
    return StopSearchService(path)


def test_normalize_handles_umlauts_and_punctuation():
    assert normalize("Währinger Straße-Volksoper") == "wahringer strasse volksoper"


def test_exact_match_ranked_first_and_uses_diva(tmp_path):
    stops = make_service(tmp_path).search("Karlsplatz")
    assert [s.name for s in stops] == ["Karlsplatz", "Karlsplatz Oper"]
    assert stops[0].provider == "wienerlinien"
    assert stops[0].provider_id == "60200100"


def test_search_ignores_umlauts_and_case(tmp_path):
    stops = make_service(tmp_path).search("wahringer strasse")
    assert [s.provider_id for s in stops] == ["60201510"]


def test_word_prefix_and_ambiguity(tmp_path):
    stops = make_service(tmp_path).search("bahnhof")
    assert {s.name for s in stops} == {"Wien Hauptbahnhof", "Bahnhof Meidling"}


def test_short_or_unknown_query_returns_nothing(tmp_path):
    service = make_service(tmp_path)
    assert service.search("k") == []
    assert service.search("Nirgendwo") == []


def test_bundled_csv_default_path_exists():
    assert Settings().wienerlinien_stops_csv.is_file()


# Abgleich ähnlicher Namen an der echten Haltestellenliste im Repository.
REAL_LIST = Path(__file__).resolve().parent.parent / "data" / "wienerlinien-ogd-haltestellen.csv"


@pytest.fixture(scope="module")
def real_stops():
    return StopSearchService(REAL_LIST)


@pytest.mark.parametrize(
    ("heard", "expected"),
    [
        ("Otto Kring", "Ottakring"),
        ("Stefansplatz", "Stephansplatz"),
        ("Florids Dorf", "Floridsdorf"),
        ("Schottentur", "Schottentor"),
        ("Westbanhof", "Westbahnhof"),
        ("Simering", "Simmering"),
        ("Rossauer Lende", "Roßauer Lände"),
    ],
)
def test_misheard_name_finds_single_stop(real_stops, heard, expected):
    assert real_stops.match(heard) == []
    assert [stop.name for stop in real_stops.search(heard)] == [expected]


def test_better_part_of_name_wins_over_weaker_whole_name(real_stops):
    names = [stop.name for stop in real_stops.search("Landstrase")]
    assert names and all("Landstraße" in name for name in names)  # nicht "Arndtstraße"


def test_similar_part_of_name_returns_several_stops_to_choose(real_stops):
    names = [stop.name for stop in real_stops.search("atzgersdorrf")]
    assert len(names) > 1
    assert all("Atzgersdorf" in name for name in names)


@pytest.mark.parametrize(
    "query",
    [
        "Graz Hauptbahnhof",
        "Graz Hauptbanhof",
        "Linz Hbf",
        "Salzburg",
        "Mödling",
        "Baden",
        "Krems",
        "Zuhause",
        "Graz",
    ],
)
def test_other_places_are_not_mapped_to_vienna(real_stops, query):
    assert real_stops.similar(query) == []


def test_direct_match_wins_over_similar_names(real_stops):
    assert real_stops.search("Karlsplatz") == real_stops.match("Karlsplatz") != []
