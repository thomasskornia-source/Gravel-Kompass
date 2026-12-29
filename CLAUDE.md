# Gravel Kompass – Hinweise für Claude

Zum Abarbeiten `ABLAUF.md` lesen; für Touren gilt `TOURQUALITAET.md` (`RADFAHREN.md` nur bei Bedarf). Überblick über
Dateien und Technik: `README.md`.

## Arbeitsweise
- Änderungen direkt auf `main` committen und pushen, kurz auf Deutsch berichten, was online ist.
- Namen aus dem Formular dürfen auf der Seite stehen.
- Rennrad-Touren: `"profil": ["fastbike-lowtraffic", "fastbike"]`.
- Tour-Änderungen erst auf `main`, wenn `tools/routen-check.py` sie geprüft hat. Halbfertige Zwischenstände nie auf `main`.

## GPX-Knöpfe – so lassen (Stand 29.12.2026)
Unter jeder Tour stehen genau zwei Knöpfe (Wunsch von Thomas): **„GPX herunterladen“** und **„Roadbook PDF“**, kein Hinweistext
und kein Komoot-Link darunter. Beide und die Links „GPX Etappe n“ geben die **Datei selbst** weiter: am Handy über das
Teilen-Menü („In Dateien sichern“), am Computer als Download. Sie sind gesperrt, bis die Datei online ist.

Bis 29.12.2026 teilte der GPX-Knopf nur die Internetadresse. Hammerhead ging damit direkt, aber es gab keinen Download und
Komoot lehnt Links ab. Thomas wollte ausdrücklich den Download. Nach Komoot: Datei in „Dateien“ lange drücken → Teilen →
Komoot (von ihm bestätigt). Laut WebKit-Fehler 261498 zeigt iOS 17 und 18 Komoot beim Teilen aus einer Webseite nicht direkt.

Die festen Dateien erzeugt die GitHub-Aktion `.github/workflows/gpx.yml` (`tools/gpx-export.py`) nach jedem Push, der
`data/tours/` ändert – mit den Sperren der Etappen und vereinfacht (2 m), damit sie klein bleiben.

Ausprobiert (September 2026):
- **Datei selbst teilen** (`navigator.share({files: [File]})`, egal welcher Dateityp): iOS zeigt dann nur Apps mit
  eigener Teilen-Erweiterung (WhatsApp, Drive, Nachrichten) – Hammerhead, Komoot, Garmin fehlen. Seit 29.12.2026 trotzdem so gewollt, wegen „In Dateien sichern“.
- Gescheitert, nicht wieder einbauen: **Datei im Browser öffnen** (`window.open`, Link mit `target=_blank`, auch über jsDelivr oder mit wechselnder
  Adresse): aus der Home-Bildschirm-App bleibt das Safari-Fenster weiß oder lädt beim zweiten Mal nicht mehr.
- **Menü mit mehreren Wegen** unter dem Knopf: unnötig kompliziert, von Thomas nicht gewollt.
