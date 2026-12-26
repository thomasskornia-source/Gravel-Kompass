# Gravel Kompass – Hinweise für Claude

Zum Abarbeiten `ABLAUF.md` lesen; für Touren gilt `TOURQUALITAET.md` (`RADFAHREN.md` nur bei Bedarf). Überblick über
Dateien und Technik: `README.md`.

## Arbeitsweise
- Änderungen direkt auf `main` committen und pushen, kurz auf Deutsch berichten, was online ist.
- Namen aus dem Formular dürfen auf der Seite stehen.
- Rennrad-Touren: `"profil": ["fastbike-lowtraffic", "fastbike"]`.
- Tour-Änderungen erst auf `main`, wenn `tools/routen-check.py` sie geprüft hat. Halbfertige Zwischenstände nie auf `main`.

## GPX-Knöpfe – so lassen (Stand 26.12.2026)
Unter jeder Tour stehen genau zwei Knöpfe (Wunsch von Thomas): **„GPX sichern“** und **„Roadbook PDF“**. „GPX sichern“ und
die Links „GPX Etappe n“ rufen am Handy `navigator.share({title, url})` mit der **Internetadresse** der festen Datei
`data/gpx/<id>.gpx` auf. Damit geht **Hammerhead** direkt (Thomas, 26.12.2026). Sie sind gesperrt, bis die Datei online ist.
Am Computer wird die Datei heruntergeladen. „Roadbook PDF“ teilt die Datei selbst.

**Komoot** lehnt den Link ab („Wir können diesen Link nicht öffnen“, zweimal am 26.12.2026, auch bei vorhandener Datei; alte
und neue GPX-Dateien sind gleich aufgebaut). Komoots Hilfe nennt nur den Import von Dateien. Dafür gibt es die kleinen Links
„Datei für Komoot“: In Dateien sichern → Datei lange drücken → Teilen → Komoot (von Thomas bestätigt).
Thomas hätte gern Komoot direkt nach einem Tipp. Laut WebKit-Fehler 261498 zeigte iOS 16 Komoot beim Teilen einer
GPX-Datei aus einer Webseite, iOS 17 und 18 nicht mehr.

Die festen Dateien erzeugt die GitHub-Aktion `.github/workflows/gpx.yml` (`tools/gpx-export.py`) nach jedem Push, der
`data/tours/` ändert – mit den Sperren der Etappen und vereinfacht (2 m), damit sie klein bleiben.

Ausprobiert (September 2026):
- **Datei selbst teilen** (`navigator.share({files: [File]})`, egal welcher Dateityp): iOS zeigt dann nur Apps mit
  eigener Teilen-Erweiterung (WhatsApp, Drive, Nachrichten) – Hammerhead, Komoot, Garmin fehlen. Nur für „Datei für Komoot“ gewollt.
- Gescheitert, nicht wieder einbauen: **Datei im Browser öffnen** (`window.open`, Link mit `target=_blank`, auch über jsDelivr oder mit wechselnder
  Adresse): aus der Home-Bildschirm-App bleibt das Safari-Fenster weiß oder lädt beim zweiten Mal nicht mehr.
- **Menü mit mehreren Wegen** unter dem Knopf: unnötig kompliziert, von Thomas nicht gewollt.
