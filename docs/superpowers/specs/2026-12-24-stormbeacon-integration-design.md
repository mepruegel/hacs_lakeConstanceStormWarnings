# Design: Integration auf Stormbeacon umstellen

**Stand:** 24.12.2026, Vorgehen vom Nutzer freigegeben. Teil B (Display) hat einen eigenen Plan im Repo `bodensee-monitor-e1001`.

## Ziel

Einmal in Home Assistant installieren, ohne URL und Schlüssel, und alle Stormbeacon-Daten stehen als Sensoren mit festen Namen bereit. Ein ESPHome-Display abonniert diese Namen und holt sich die Werte nach dem Aufwachen selbst.

**Darf nicht passieren**
- Automationen bestehender Nutzer (Release 0.0.7) brechen.
- „Keine Warnung“ wird gezeigt, obwohl der Status unbekannt ist.

**Nicht enthalten:** Blueprint, Senden an Geräte, eigene Vorhersage, Aufnahme in HA Core.

## Ansätze

| Ansatz | Bewertung |
|---|---|
| **Feste Sensornamen, Display holt (gewählt)** | keine Einrichtung je Display; Umbenennen erfordert Änderung in der ESPHome-Config |
| Integration sendet ans Display | müsste dessen Format kennen, passt nicht zu Deep Sleep |
| Blueprint | kann nur senden, Handarbeit je Display |

## Datenquelle

`status.json` von Stormbeacon, Format laut README des Backends, Abschnitte „status.json“ und „Messwerte“. Alle Messwert-Felder können fehlen.

Die Adresse steht als `DEFAULT_STATUS_URL` in `const.py` und wird **nicht** in den Eintrag kopiert. So erreicht ein neuer Link alle Nutzer mit dem nächsten Update. Wer eine eigene Adresse in den Optionen einträgt, überschreibt sie.

Bis zum Release zeigt sie auf `https://stormbeacon.azurewebsites.net/api/v1/status` (gleiches Format, kein Schlüssel). Vor dem Release setzt der Nutzer den Nur-Lese-Link auf `status.json` ein, der viele Installationen billiger trägt.

## Entitäten

Entity-IDs sind in jeder HA-Sprache gleich.

**Bestand:** `unique_id` ist `lake_constance_storm_checker_<key>`, Entity-ID `<domain>.lake_constance_<key>`, Anzeigenamen deutsch und englisch (geändert am 25.12.2026, vorher nur englisch).

| Key | Zustand |
|---|---|
| `west_status`, `center_status`, `east_status` | `noWarning`, `StrongWindWarning`, `StormWarning`, `UnknownStatus`; Attribut `status` wie bisher, neu `event`, `severity`, `gusts`, `wind_direction`, `since` |
| `last_update` | `checked_at` |
| `west_warning`, `center_warning`, `east_warning` | an bei Starkwind oder Sturm |
| `storm_warning`, `strong_wind_warning` | an, wenn mindestens ein Bereich diese Stufe hat; Attribute `areas_with_storm_warning` bzw. `areas_with_strong_wind_warning` |

**Neu (Sensoren):** `{west,center,east}_wind_speed` (km/h), `_wind_gust` (km/h), `_wind_beaufort` (Bft), `_wind_direction` (°), `water_level` (cm), `water_level_trend` (cm), `water_level_history` (Text), `water_temperature` (°C, erste Messstelle), `visibility` (km), `forecast` (Text). Messwerte tragen `station` und `measured_at` als Attribute.

**Bewusste Änderungen**
- Veraltete Daten: Status `UnknownStatus`, Warn-Binärsensoren `unknown` statt bisher `off`, Messwerte nicht verfügbar.
- Das Debug-Attribut `full_data` entfällt; dafür gibt es die Diagnose zum Herunterladen.

**`water_level_trend`:** aktueller Wert minus jüngster 0-Uhr-Wert aus `history_30d`, höchstens 48 h alt, sonst nicht verfügbar. Attribut `reference_at` nennt den Bezugszeitpunkt. Das Backend liefert bewusst keinen Trend.

**`water_level_history`:** `cm:275,274,…`, höchstens 30 Werte, ältester zuerst.

**`forecast`:** `Name,Icon,Hoch,Tief,Detail`, Tage durch `|` getrennt, höchstens 4, Texte deutsch, z. B. `HEUTE,rainy,8,3,W 5 Bft · 22 mm|FREITAG,cloudy,6,1,SW 3 Bft`. Einheiten werden umgerechnet, vergangene Tage entfallen. Fehlt das Tief, steht dort der Hochwert (0 °C wäre falsch). Die Entität gibt es nur, wenn eine Wetter-Entität gewählt ist.

## Einrichtung und Migration

- Ein Dialog, ein optionales Feld: Wetter-Entität. Sie muss Tagesvorhersagen können, sonst Fehlermeldung. Der Dialog prüft, ob Stormbeacon erreichbar ist.
- Optionen: Wetter-Entität, abweichende Adresse. Nur ein Eintrag.
- Migration jeder Version unter 6 auf 6: alte URL und alter Schlüssel werden entfernt, Entitäten bleiben.

## Rahmen

Mindestversion Home Assistant 2026.3 (Icons im Ordner `brand/`). Abruf alle 5 Minuten. Quellenangabe an allen Entitäten: DWD, WSV/PEGELONLINE, Gewässerkundlicher Dienst Bayern. Version `1.0.0-beta.1` als Vorabversion, `1.0.0` erst nach bestandener Stufe 5 des Backends.
