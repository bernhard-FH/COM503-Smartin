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
