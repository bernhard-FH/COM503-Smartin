# Wiener-Linien-Haltestellenliste

| Datei | Verwendung |
| --- | --- |
| `wienerlinien-ogd-haltestellen.csv` | Wird vom Backend für die Haltestellensuche geladen (`StopSearchService`, Pfad über `WIENERLINIEN_STOPS_CSV` änderbar). |
| `wienerlinien-ogd-version.csv` | Nur Stand-Hinweis (`VersionDate`); kein Code liest sie. |

## Quelle und Lizenz

- **Herausgeber:** Wiener Linien, bereitgestellt über die Datendrehscheibe der Stadt Wien
  (Open Government Data, [data.wien.gv.at](https://data.wien.gv.at) bzw.
  [data.gv.at](https://www.data.gv.at)).
- **Lizenz:** Creative Commons Namensnennung (CC BY). Die Wiener Linien nennen auf
  [wienerlinien.at/open-data](https://www.wienerlinien.at/open-data) CC BY mit Angabe der
  Datenherkunft als Bedingung.
- **Namensnennung:** „Datenquelle: Stadt Wien – data.wien.gv.at; Wiener Linien“.
- **Stand der Daten:** siehe `wienerlinien-ogd-version.csv` (`VersionDate`). Die Liste wird nicht
  automatisch aktualisiert.
- **Zu prüfen:** Lizenzversion (vermutlich 4.0) und genauer Namensnennungstext stehen auf der
  Katalogseite des Datensatzes auf data.gv.at. Das ist noch nicht bestätigt; bei einer
  Änderung die Hinweise hier, im Haupt-README und im Frontend (`App.tsx`) anpassen.

Die Daten wurden unverändert übernommen.
