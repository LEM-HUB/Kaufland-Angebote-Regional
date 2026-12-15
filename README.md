<p align="center">
  <img src="custom_components/kaufland_angebote_regional/brand/icon@2x.png" alt="Logo der Integration Kaufland-Angebote-Regional" width="180">
</p>

# Kaufland-Angebote-Regional für Home Assistant

Inoffizielle Home-Assistant-Integration, die den wöchentlichen Kaufland-Prospekt für eine Filiale abruft. Die Integration ist an den Aufbau von [`FaserF/ha-aldi`](https://github.com/FaserF/ha-aldi) angelehnt.

Regionalcode und Filialnummer werden bei der Einrichtung manuell eingegeben. Die Integration sucht danach automatisch den passenden Prospekt zur aktuellen Kalenderwoche und lädt die Angebote.

## Funktionen

- **Angebote nach Kalenderwoche**: erkennt die aktuelle ISO-Kalenderwoche und ruft den passenden Prospekt ab.
- **Drei Wochen-Sensoren**:
  - `Angebote` – aktueller Prospekt
  - `Nächste Woche` – Prospekt der nächsten Woche, falls schon veröffentlicht
  - `Vorschau` – Prospekt der übernächsten Woche, falls schon veröffentlicht
- **Preise und Produktdaten**: Produkte und Seiten kommen aus der Prospekt-API. Preise, Streichpreise, Rabatte und Kategorien werden aus der öffentlichen Angebotsübersicht derselben Filiale ergänzt, sofern verfügbar.
- **Produktfilter**: Stichwörter wie `Butter` oder `Kaffee` erzeugen eigene Sensoren mit dem besten passenden Preis.
- **Gerät mit Prospekt-Link**: Alle Entitäten liegen unter einem Gerät. Die Geräte-URL zeigt auf die aktuelle Prospektseite (`.../view/flyer/page/1`).
- **Manuelles Aktualisieren**: Schaltfläche `Aktualisierung erzwingen` (standardmäßig deaktiviert).
- **Cache und Zurückhaltung bei Fehlern**: Die zuletzt gültigen Daten werden gespeichert. Bei HTTP 403/429 oder Verbindungsfehlern pausiert die Integration temporär.
- **Diagnose**: Home-Assistant-Diagnose für den Konfigurationseintrag.

## Installation

### HACS (benutzerdefiniertes Repository)

1. In HACS auf das Drei-Punkte-Menü klicken und **Benutzerdefinierte Repositories** wählen.
2. `LEM-HUB/Kaufland-Angebote-Regional` als Repository mit Kategorie **Integration** hinzufügen.
3. **Kaufland-Angebote-Regional** installieren.
4. Home Assistant neu starten.

### Manuell

1. Den Ordner `custom_components/kaufland_angebote_regional` in den Ordner `custom_components` der Home-Assistant-Konfiguration kopieren.
2. Home Assistant neu starten.

Die Integration benötigt keine zusätzlichen Python-Pakete. Die Mindestversion in `hacs.json` ist Home Assistant 2024.3.

## Einrichtung

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen** öffnen.
2. Nach **Kaufland-Angebote-Regional** suchen.
3. **Regionalcode** und **Filialnummer** eingeben.

Beide Werte stehen in der Prospekt-URL. Beispiel:

```text
https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D51-P/view/flyer/page/1
```

| Feld | Wert im Beispiel |
| --- | --- |
| Regionalcode | `KDZ1` |
| Filialnummer | `1980` |
| Kalenderwoche im Prospekt | `51` (`D51-P`) |

Die Einrichtung prüft, ob die Filiale existiert, ob der Regionalcode zur Filiale passt und ob für die aktuelle Kalenderwoche ein Prospekt vorliegt.

## Sensoren

### Wochen-Sensoren

| Sensor | Bedeutung |
| --- | --- |
| `sensor.kaufland_filiale_<nummer>_angebote` | Anzahl der Angebote im aktuellen Prospekt |
| `sensor.kaufland_filiale_<nummer>_nachste_woche` | Anzahl der Angebote für die nächste Woche |
| `sensor.kaufland_filiale_<nummer>_vorschau` | Anzahl der Angebote für die übernächste Woche |

Wichtige Attribute:

| Attribut | Bedeutung |
| --- | --- |
| `discounts` | Liste der Angebote |
| `valid_until` | Letzter Gültigkeitstag des Prospekts |
| `leaflet_url` | Link zur Prospektseite (`.../view/flyer/page/1`) |
| `calendar_week` | Kalenderwoche des Prospekts |
| `flyer_title` | Titel des Prospekts |
| `pdf_url` | Link zum PDF-Prospekt |
| `pages` | Anzahl der Prospektseiten |
| `store_name`, `store_number`, `region_code` | Filialdaten |
| `attribution` | Datenquelle |

Jedes Element in `discounts` enthält unter anderem:

```yaml
product: DALLMAYR Prodomo
price: 5,49 €
old_price: 9,99 €
discount: 45
base_price: je 500-g-Packg. · (1 kg = 10,98)
picture_link: https://kaufland.media.schwarz/...
category: Kaffee, Tee, Süßwaren, Knabberartikel
product_id: "02433639"
valid_until: "2026-12-19"
page: 3
```

Die Feldnamen `product`, `price`, `base_price`, `picture_link`, `category` und `valid_until` entsprechen dem Schema von `ha-aldi`, damit vorhandene Dashboards und Karten weiterverwendet werden können. Zusätzlich sind `title`, `old_price`, `regular_price`, `discount`, `discount_percent`, `description`, `unit`, `image`, `product_id`, `valid_from` und `page` enthalten.

### Produktfilter

Unter **Konfigurieren** können Stichwörter angegeben werden. Für jedes Stichwort entsteht ein Sensor `Filter <Stichwort>`:

- Zustand: bester gefundener Preis oder `Nicht im Angebot`
- Attribute: `on_sale`, `match_count`, `best_price`, `base_price`, `product_title`, `brand`, `category`, `valid_until`, `picture_link`, `matches`

## Optionen

- **Aktualisierungsintervall**: 1 bis 24 Stunden, Standard 12 Stunden.
- **Produktfilter**: Stichwörter, mehrere erlaubt. Entfernte Stichwörter werden beim Neuladen aus der Entitätsregistrierung entfernt.

## Wie die Kalenderwoche aufgelöst wird

Kaufland-Prospekte starten am Sonntag, einen Tag vor der ISO-Kalenderwoche. Deshalb gilt am Sonntag bereits die kommende Kalenderwoche als Prospektwoche.

1. Die Integration lädt die öffentliche Filialseite:
   `https://filiale.kaufland.de/service/filiale.storeName=DE<Filialnummer>.html`
2. Dort stehen die aktuellen und angekündigten Prospekte der Filiale inklusive Regionalcode und Kalenderwoche, zum Beispiel:
   `DE_de_KDZ1_1980_D51-P` und `DE_de_KDZ1_3000_D52`.
3. Für die aktuelle, die nächste und die übernächste ISO-Kalenderwoche wird der Prospekt mit passendem Regionalcode und passender Filialnummer gesucht.
4. Fehlt der aktuelle Prospekt auf der Filialseite, werden direkt Kennungen wie `DE_de_KDZ1_1980_D51` und `DE_de_KDZ1_1980_D51-P` probiert.
5. Die Prospektdaten kommen von der öffentlichen API der Prospektseite:
   `https://endpoints.leaflets.schwarz/v4/flyer?flyer_identifier=...`
6. Preise werden aus `https://filiale.kaufland.de/angebote/uebersicht.html?storeName=DE<Filialnummer>` über die Artikelnummer (`klNr`) ergänzt. Ist diese Seite nicht erreichbar, bleiben die Prospektangebote ohne Preis verfügbar.

Die Prospekt-URL wird bei jedem Aktualisieren neu gebildet. Ändert sich die Kalenderwoche, zeigt das Gerät automatisch auf den neuen Prospekt.

## Bekannte Grenzen

- Kein offizielles Angebot von Kaufland. Kaufland kann URLs, Kennungen oder HTML-Aufbau jederzeit ändern.
- Unterstützt wird der deutsche Kaufland-Auftritt (`filiale.kaufland.de`, `leaflets.kaufland.com/de-DE`).
- Einzelne Produkte aus dem Prospekt haben keinen Preis in der Angebotsübersicht. Sie werden trotzdem aufgeführt, dann mit leerem `price`.
- Die Prospekt-API liefert manchmal nur einen Teil der Produktdetails. Produktname und Bild stammen aus dem Prospekt, Preis und Kategorie, wenn vorhanden, aus der Angebotsübersicht.
- Regionale Prospekte werden nur über den angegebenen Regionalcode gefunden. Gibt es für eine Woche keinen Prospekt mit diesem Code, bleibt der jeweilige Sensor bei `0`.

## Entwicklung

Die reinen Parser- und API-Funktionen liegen in `custom_components/kaufland_angebote_regional/api.py`. Tests liegen unter `tests/`.

```bash
pip install pytest-homeassistant-custom-component
pytest
```

## Lizenz

MIT
