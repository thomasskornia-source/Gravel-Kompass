# Gravel Kompass – Hinweise für Claude

Zum Abarbeiten `ABLAUF.md` lesen; für Touren gilt `TOURQUALITAET.md` (`RADFAHREN.md` nur bei Bedarf). Überblick über
Dateien und Technik: `README.md`.

## Arbeitsweise
- Änderungen direkt auf `main` committen und pushen, kurz auf Deutsch berichten, was online ist.
- Namen aus dem Formular dürfen auf der Seite stehen.
- Rennrad-Touren: `"profil": ["fastbike-lowtraffic", "fastbike"]`.
- Tour-Änderungen erst auf `main`, wenn `tools/routen-check.py` sie geprüft hat. Halbfertige Zwischenstände nie auf `main`.

## GPX-Knöpfe (Stand 26.12.2026, Wunsch von Thomas: je Tour genau zwei Knöpfe)
Unter jeder Tour stehen nur **„GPX sichern“** und **„Roadbook PDF“**. Beide teilen die **Datei selbst** (`setupFile()` in
`index.html`); am Computer wird sie heruntergeladen. Komoot nimmt nur Dateien, keine Links: ein geteilter Link endet dort
mit „Wir können diesen Link nicht öffnen“. Weg am iPhone: In Dateien sichern → Datei lange drücken → Teilen → Komoot.

Die Links „GPX Etappe n“ rufen weiter `navigator.share({title, url})` mit der **Internetadresse** der festen Datei
`data/gpx/<id>-etappe-<n>.gpx` auf (Code: `gpxUrl()` und der Klick-Handler für `[data-gpx]` in `index.html`).
Das öffnet sofort das iOS-Teilen-Menü – genau wie „Tour teilen“ oben – und von dort geht die Tour
zu Hammerhead & Co. Ohne Teilen-Menü (Computer) wird die Datei heruntergeladen.

Die festen Dateien erzeugt die GitHub-Aktion `.github/workflows/gpx.yml` (`tools/gpx-export.py`) nach jedem Push, der
`data/tours/` ändert – mit den Sperren der Etappen und vereinfacht (2 m), damit sie klein bleiben.

Ausprobiert (September 2026):
- **Datei selbst teilen** (`navigator.share({files: [File]})`, egal welcher Dateityp): iOS zeigt dann nur Apps mit
  eigener Teilen-Erweiterung (WhatsApp, Drive, Nachrichten) – Hammerhead, Komoot, Garmin fehlen. Für „GPX sichern“ gewollt, weil „In Dateien sichern“ damit geht.
- Gescheitert, nicht wieder einbauen: **Datei im Browser öffnen** (`window.open`, Link mit `target=_blank`, auch über jsDelivr oder mit wechselnder
  Adresse): aus der Home-Bildschirm-App bleibt das Safari-Fenster weiß oder lädt beim zweiten Mal nicht mehr.
- **Menü mit mehreren Wegen** unter dem Knopf: unnötig kompliziert, von Thomas nicht gewollt.
