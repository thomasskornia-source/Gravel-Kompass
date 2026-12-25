#!/usr/bin/env python3
"""Druckbares Roadbook je Tour: data/roadbook/<id>.pdf (A4, Übersicht + je Etappe Karte, Höhenprofil, Streckenliste).

Grundlage: Tourdatei, feste GPX-Dateien (data/gpx/) und Versorgung (data/versorgung/) – darum nach gpx-export.py und
versorgung.py aufrufen. Neu gebaut wird nur, was sich geändert hat (Stand in data/roadbook/stand.json).
Braucht: pip install reportlab pillow.   Aufruf: python3 tools/roadbook.py [<id> …] [--alle]
"""
import hashlib, io, json, math, pathlib, re, sys, tempfile, time, urllib.request
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, Image as Bild, KeepTogether, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "roadbook"
SCHRIFT = ROOT / "tools" / "schrift"
KACHELN = pathlib.Path(tempfile.gettempdir()) / "gk-kacheln"
VERSION = 1          # erhöhen, wenn sich das Aussehen ändert -> alle Roadbooks werden neu gebaut
SEITE = "https://thomasskornia-source.github.io/Gravel-Kompass/#tour/"
FARBEN = ["#C1501E", "#2F6FAB", "#46613C", "#8E44AD", "#B08A1E", "#1F8A87", "#A63D5A", "#5B6553"]   # wie index.html
ART = {"wasser": ("Wasser", "#2F6FAB", "Trinkwasser"), "laden": ("Laden", "#46613C", "Laden"), "bahn": ("Bahn", "#5B6553", "Bahnhof"),
       "rad": ("Rad", "#C1501E", "Radladen"), "schutz": ("Schutz", "#8A6A10", "Unterstand"), "bett": ("Bett", "#8E44AD", "Unterkunft"),
       "ort": ("Ort", "#202A1E", "")}
ZEILEN = 30          # so viele Punkte je Etappe höchstens in der Streckenliste
TINTE, GRAU, LINIE = HexColor("#202A1E"), HexColor("#5B6553"), HexColor("#D9DFC9")
BREITE = A4[0] - 90

for n, d in (("W", "WorkSans-Regular"), ("WB", "WorkSans-SemiBold"), ("B", "BigShoulders-Bold")):
    pdfmetrics.registerFont(TTFont(n, str(SCHRIFT / f"{d}.ttf")))


def stil(name="W", groesse=10.5, zeile=None, farbe=TINTE, **k):
    return ParagraphStyle(name + str(groesse), fontName=name, fontSize=groesse, leading=zeile or groesse * 1.38, textColor=farbe, **k)


TITEL, H2 = stil("B", 28, 31), stil("B", 20, 24)
TEXT, KLEIN, ZELLE, ZELLE_B = stil(), stil(groesse=9, farbe=GRAU), stil(groesse=9, zeile=11), stil("WB", 9, 11)


def P(text, s=TEXT):
    return Paragraph(escape(str(text)), s)


# ---------- Strecke ----------
def dist(a, b):
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot((a[0] - b[0]) * 111195, (a[1] - b[1]) * 111195 * k)


def lesen(f):
    pts = [(float(a), float(b), float(e) if e else None) for a, b, e in
           re.findall(r'<trkpt lat="([-\d.]+)" lon="([-\d.]+)">(?:<ele>([-\d.]+)</ele>)?', f.read_text())]
    m, out = 0.0, []
    for i, p in enumerate(pts):
        if i:
            m += dist(pts[i - 1], p)
        out.append((p[0], p[1], p[2], m))
    return out


def hoehenmeter(pts, schwelle=10):
    """Anstieg erst zählen, wenn er über dem Rauschen der Höhendaten liegt."""
    hoehen = [p[2] for p in pts if p[2] is not None]
    if not hoehen:
        return None
    summe, tief, hoch = 0, hoehen[0], hoehen[0]
    for h in hoehen:
        if h > hoch:
            hoch = h
        elif hoch - h > schwelle:
            if hoch - tief > schwelle:
                summe += hoch - tief
            tief = hoch = h
        if h < tief:
            tief = hoch = h
    return summe + (hoch - tief if hoch - tief > schwelle else 0)


# ---------- Karte ----------
def welt(lat, lon, z):
    n = 256 * 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def kachel(z, x, y):
    f = KACHELN / f"{z}-{x}-{y}.png"
    if not f.exists():
        KACHELN.mkdir(parents=True, exist_ok=True)
        r = urllib.request.Request(f"https://tile.openstreetmap.org/{z}/{x}/{y}.png",
                                   headers={"User-Agent": "GravelKompass-Roadbook/1.0 (github.com/thomasskornia-source/Gravel-Kompass)"})
        for v in range(3):
            try:
                f.write_bytes(urllib.request.urlopen(r, timeout=30).read()); break
            except Exception:
                if v == 2:
                    raise
                time.sleep(3)
    return Image.open(f).convert("RGB")


def karte(linien, punkte, w, h):
    """linien: [(Punkte, Farbe)], punkte: [(lat, lon, Farbe, Text)]; w/h in Bildpunkten."""
    alle = [p for l, _ in linien for p in l]
    zw, zh, rand = w, h, 45      # fertige Bildgröße
    xy = [welt(p[0], p[1], 0) for p in alle]
    x0, x1, y0, y1 = min(a for a, _ in xy), max(a for a, _ in xy), min(b for _, b in xy), max(b for _, b in xy)
    zoom = min(14, math.log2(min((w - 2 * rand) / max(x1 - x0, 1e-9), (h - 2 * rand) / max(y1 - y0, 1e-9))))
    z = math.floor(zoom + .6)    # ganze Kachelstufe, danach passend skaliert: die Strecke füllt das Bild
    f = 2 ** (z - zoom); w, h = math.ceil(w * f), math.ceil(h * f)
    ox, oy = ((x0 + x1) * 2 ** z - w) / 2, ((y0 + y1) * 2 ** z - h) / 2
    img = Image.new("RGB", (w, h), "#EEF1E4")
    for tx in range(math.floor(ox / 256), math.floor((ox + w) / 256) + 1):
        for ty in range(math.floor(oy / 256), math.floor((oy + h) / 256) + 1):
            img.paste(kachel(z, tx, ty), (round(tx * 256 - ox), round(ty * 256 - oy)))
    img = Image.blend(img, Image.new("RGB", (w, h), "white"), .22)
    # doppelt so groß zeichnen und verkleinern: glatte Linien
    w, h = zw, zh; img = img.resize((w * 2, h * 2), Image.LANCZOS); d = ImageDraw.Draw(img)
    skala = f
    pos = lambda p: tuple(2 * (a - b) / skala for a, b in zip(welt(p[0], p[1], z), (ox, oy)))
    for l, f in linien:
        pp = [pos(p) for p in l]
        d.line(pp, fill="white", width=15, joint="curve"); d.line(pp, fill=f, width=9, joint="curve")
    font = ImageFont.truetype(str(SCHRIFT / "WorkSans-SemiBold.ttf"), 25)
    for la, lo, f, t in punkte:
        x, y = pos((la, lo)); r = 21 if t else 10
        d.ellipse((x - r, y - r, x + r, y + r), fill=f, outline="white", width=4)
        if t:
            d.text((x, y), t, font=font, fill="white", anchor="mm")
    b = io.BytesIO(); img.resize((w, h), Image.LANCZOS).save(b, "JPEG", quality=80); b.seek(0)
    return b


class Profil(Flowable):
    def __init__(self, pts, farbe, luecke=None, h=62):
        super().__init__(); self.pts, self.farbe, self.luecke, self.width, self.height = pts, farbe, luecke, BREITE, h + 16

    def draw(self):
        c, h0, links = self.canv, 14, 40
        w, h = self.width - links, self.height - h0 - 4
        pts = [(p[3], p[2]) for p in self.pts if p[2] is not None]
        lo, hi, ges = min(p[1] for p in pts), max(p[1] for p in pts), self.pts[-1][3]
        spanne = max(hi - lo, 80)
        X, Y = lambda m: links + m / ges * w, lambda e: h0 + 3 + (e - lo) / spanne * (h - 3)
        if self.luecke:
            c.setFillColor(HexColor("#F3E3D8")); c.rect(X(self.luecke[0] * 1000), h0, X(self.luecke[1] * 1000) - X(self.luecke[0] * 1000), h, stroke=0, fill=1)
        p = c.beginPath(); p.moveTo(X(0), h0)
        for m, e in pts:
            p.lineTo(X(m), Y(e))
        p.lineTo(X(ges), h0); p.close()
        c.setFillColor(HexColor(self.farbe), alpha=.35); c.setStrokeColor(HexColor(self.farbe)); c.setLineWidth(.8); c.drawPath(p, fill=1, stroke=1)
        c.setFillAlpha(1); c.setFillColor(GRAU); c.setFont("W", 8)
        c.drawRightString(links - 5, Y(hi) - 6, f"{hi:.0f} m"); c.drawRightString(links - 5, h0, f"{lo:.0f} m")
        km = ges / 1000; schritt = 20 if km > 70 else 10 if km > 30 else 5
        for k in range(0, int(km) + 1, schritt):
            if k == 0 or km - k > schritt * .45:
                c.drawCentredString(X(k * 1000), 3, str(k))
        c.drawRightString(X(ges), 3, f"{km:.0f} km")


class Marke(Flowable):
    """Kleines farbiges Etikett; mit Wort, damit es auch schwarz-weiß gedruckt lesbar ist."""
    def __init__(self, k):
        super().__init__(); self.t, self.f, _ = ART[k]; self.width, self.height = 42, 11

    def draw(self):
        c = self.canv; c.setFillColor(HexColor(self.f)); c.roundRect(0, -1, self.width, 12, 3, stroke=0, fill=1)
        c.setFillColor(white); c.setFont("WB", 8); c.drawCentredString(self.width / 2, 2.2, self.t)


# ---------- Streckenliste ----------
def deutsch(h):
    for a, b in (("Tu", "Di"), ("We", "Mi"), ("Th", "Do"), ("Su", "So"), ("PH", "Feiertag"), ("off", "zu"), ("closed", "zu")):
        h = re.sub(rf"\b{a}\b", b, h)
    h = re.sub(r"\b0(\d:)", r"\1", h)
    return re.sub(r"\s*([;,])\s*", r"\1 ", h).replace("-", "–")


def auswahl(punkte, luecke):
    """Lange Etappen ausdünnen: je Art größere Mindestabstände, bis die Liste auf die Seite passt."""
    # der letzte Laden vor dem längsten Stück ohne Laden bleibt immer drin
    letzter = max((p for p in punkte if p[0] == "laden" and p[4] <= luecke[0] + .05), key=lambda p: p[4], default=None)
    for faktor in (1, 1.5, 2, 3, 4, 6):
        abst = {"wasser": 2 * faktor, "laden": 2 * faktor, "schutz": 4 * faktor, "bahn": 6 * faktor, "rad": 8 * faktor}
        out = []
        for k in abst:
            nah = [letzter] if k == "laden" and letzter else []
            # Läden mit bekannten Öffnungszeiten zuerst, dann nach Abstand zur Strecke
            for p in sorted((p for p in punkte if p[0] == k), key=lambda p: (k == "laden" and not p[6], p[5])):
                if all(abs(p[4] - q[4]) >= abst[k] for q in nah):
                    nah.append(p)
            out += nah
        if len(out) <= ZEILEN - 8:
            break
    return out


def orte(etappe, pts):
    """Wegpunkte mit Ortsnamen auf der Strecke, in Fahrtrichtung (Rundtouren!)."""
    out, ab = [], 0
    wps = etappe["wegpunkte"]
    for n, w in enumerate(wps):
        if n == 0:
            i = 0
        elif n == len(wps) - 1:
            i = len(pts) - 1
        else:
            i, best = ab, 1e9
            for j in range(ab, len(pts)):
                a = dist(w, pts[j])
                if a < best - 1:
                    i, best = j, a
                elif best < 150 and pts[j][3] - pts[i][3] > 3000:   # Punkt gefunden, spätere Begegnungen zählen nicht
                    break
        ab = i
        name = w[2] if len(w) > 2 else ""
        if name and not name.startswith("Abstecher"):
            out.append(["ort", w[0], w[1], name, pts[i][3] / 1000, 0, ""])
    return out


def liste(etappe, vers, pts):
    zeilen = orte(etappe, pts) + (auswahl(vers["punkte"], vers["luecke"]) if vers else [])
    if vers and vers["luecke"][1] - vers["luecke"][0] >= 15:
        zeilen.append(["warnung", 0, 0, "", vers["luecke"][0], 0, ""])
    rang = {"ort": 0, "warnung": 2}
    zeilen.sort(key=lambda p: (round(p[4], 1), rang.get(p[0], 1)))
    daten = [[P(t, KLEIN) for t in ("km", "", "Was", "Abseits", "Öffnungszeiten")]]
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), .4, LINIE), ("LEFTPADDING", (0, 0), (-1, -1), 3),
          ("RIGHTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6)]
    for p in zeilen:
        ort = p[0] == "ort"
        if p[0] == "warnung":
            z = len(daten)
            daten.append(["", "", P(f"Ab hier {vers['luecke'][1] - vers['luecke'][0]:.0f} km kein Laden – vorher auffüllen", stil("WB", 9, 11, HexColor("#A33E12"))), "", ""])
            st += [("SPAN", (2, z), (4, z)), ("NOSPLIT", (0, max(1, z - 1)), (-1, z))]
            continue
        if ort:
            st.append(("BACKGROUND", (0, len(daten)), (-1, len(daten)), HexColor("#EEF1E4")))
        daten.append([P(f"{p[4]:.1f}".replace(".", ","), ZELLE_B if ort else ZELLE), "" if ort else Marke(p[0]), P(p[3] or ART[p[0]][2], ZELLE_B if ort else ZELLE),
                      P("" if ort else "an der Strecke" if p[5] < 50 else f"{p[5]} m", ZELLE), P(deutsch(p[6]), ZELLE)])
    t = Table(daten, colWidths=[34, 50, 178, 72, BREITE - 334], repeatRows=1); t.setStyle(TableStyle(st))
    return t


# ---------- PDF ----------
def fuss(titel):
    def f(c, doc):
        c.saveState(); c.setFont("W", 8); c.setFillColor(GRAU)
        c.drawString(45, 24, "Gravel Kompass · Karte und Daten © OpenStreetMap-Mitwirkende"); c.drawRightString(A4[0] - 45, 24, f"Seite {doc.page}")
        c.restoreState()
    return f


def bauen(tour, gpx, vers, ziel):
    et = tour["etappen"]; n = len(et)
    strecken = [lesen(g) for g in gpx]
    v = vers["etappen"] if vers and len(vers["etappen"]) == n else [None] * n
    km = [s[-1][3] / 1000 for s in strecken]
    hm = [hoehenmeter(s) for s in strecken]
    hm = [round(h if h is not None else e.get("hmPlan", 0), -1) for h, e in zip(hm, et)]
    zahl = lambda x: f"{x:,.0f}".replace(",", ".")
    bild = lambda l, p, h: Bild(karte(l, p, 1100, round(1100 * h / BREITE)), BREITE, h)
    s = [P(tour["title"], TITEL)]
    if tour.get("subtitle"):
        s.append(P(tour["subtitle"], stil(farbe=GRAU)))
    s += [Spacer(1, 6), P(f"{zahl(sum(km))} km · ca. {zahl(sum(hm))} Höhenmeter · {n} {'Etappe' if n == 1 else 'Etappen'} · {tour.get('fahrradtyp', '')} · {tour.get('anspruch', '')}", stil("WB", 11)), Spacer(1, 8)]
    if n > 1:
        s += [bild([(p, FARBEN[i % 8]) for i, p in enumerate(strecken)],
                   [(p[-1][0], p[-1][1], "#202A1E", "Z") for p in strecken[-1:]] + [(p[0][0], p[0][1], FARBEN[i % 8], str(i + 1)) for i, p in reversed(list(enumerate(strecken)))], 270), Spacer(1, 10)]
        daten = [[P(x, KLEIN) for x in ("", "Etappe", "km", "Hm", "Längstes Stück ohne Laden")]]
        for i, e in enumerate(et):
            l = v[i]["luecke"] if v[i] else None
            daten.append([P(i + 1, ZELLE_B), P(f"{e['von']} → {e['nach']}", ZELLE_B), P(zahl(km[i]), ZELLE), P(zahl(hm[i]), ZELLE),
                          P(f"{l[1] - l[0]:.0f} km, ab km {l[0]:.0f}" if l and l[1] - l[0] >= 15 else "unter 15 km" if l else "–", ZELLE)])
        t = Table(daten, colWidths=[20, BREITE - 250, 40, 45, 145]); t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), .4, LINIE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        s += [t, Spacer(1, 10)]
    s += [P(tour.get("beschreibung", "")), Spacer(1, 8)]
    link = SEITE + tour["id"]
    s.append(Paragraph(f'Aktuelle Fassung mit GPX: <link href="{escape(link)}" color="#2E4029">{escape(link.replace("https://", ""))}</link>', KLEIN))
    if vers:
        s.append(P("Versorgung aus OpenStreetMap, Stand " + ".".join(reversed(vers["datum"].split("-"))) + ". Öffnungszeiten und Brunnen vor langen Lücken selbst prüfen.", KLEIN))
    for i, e in enumerate(et):
        f = FARBEN[i % 8]; l = v[i]["luecke"] if v[i] else None
        if l and l[1] - l[0] < 15:
            l = None
        s += [PageBreak() if n > 1 else Spacer(1, 12), P((f"Etappe {i + 1}: " if n > 1 else "") + f"{e['von']} → {e['nach']}", H2),
              P(f"{zahl(km[i])} km · ca. {zahl(hm[i])} Höhenmeter", stil("WB", 11)), Spacer(1, 4)]
        if e.get("text") and n > 1:
            s += [P(e["text"]), Spacer(1, 4)]
        pk = [(p[1], p[2], ART[p[0]][1], "") for p in (auswahl(v[i]["punkte"], v[i]["luecke"]) if v[i] else []) if p[0] in ("wasser", "laden")]
        a, z = strecken[i][0], strecken[i][-1]
        s += [bild([(strecken[i], f)], pk + [(z[0], z[1], "#202A1E", "Z"), (a[0], a[1], f, "S")], 215), Spacer(1, 6)]
        if any(p[2] is not None for p in strecken[i]):
            s.append(Profil(strecken[i], f, l))
        s.append(P("S = Start, Z = Ziel. Punkte: blau Wasser, grün Laden." + (" Im Profil hinterlegt: längstes Stück ohne Laden." if l else ""), KLEIN))
        s += [Spacer(1, 6), liste(e, v[i], strecken[i])]
        betten = [p for p in (v[i]["punkte"] if v[i] else []) if p[0] == "bett"]
        betten = [p for j, p in enumerate(betten) if p[3] not in [q[3] for q in betten[:j]]][:8]     # Doppelte aus der Karte
        if betten:
            t = Table([[P(p[3], ZELLE), P(f"{p[5]} m vom Ziel", ZELLE)] for p in betten], colWidths=[BREITE - 110, 110])
            t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), .4, LINIE), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            s.append(KeepTogether([Spacer(1, 10), P(f"Unterkünfte in {e['nach']}", stil("B", 14)), Spacer(1, 3), t]))
    b = io.BytesIO()
    doc = BaseDocTemplate(b, pagesize=A4, title=tour["title"] + " – Roadbook", author="Gravel Kompass", lang="de", invariant=1)
    doc.addPageTemplates(PageTemplate(frames=[Frame(45, 40, BREITE, A4[1] - 76, 0, 0, 0, 0)], onPage=fuss(tour["title"])))
    doc.build(s); ziel.write_bytes(b.getvalue())
    return doc.page


def main(args):
    OUT.mkdir(parents=True, exist_ok=True)
    sf = OUT / "stand.json"; stand = json.loads(sf.read_text()) if sf.exists() else {}
    ids = [a for a in args if not a.startswith("--")]; fehler = 0
    for f in OUT.glob("*.pdf"):
        if not (ROOT / "data" / "tours" / f"{f.stem}.json").exists():
            f.unlink(); stand.pop(f.stem, None)
    for t in sorted((ROOT / "data" / "tours").glob("*.json")):
        if ids and t.stem not in ids:
            continue
        tour = json.loads(t.read_text()); n = len(tour["etappen"]); vf = ROOT / "data" / "versorgung" / t.name
        gpx = [ROOT / "data" / "gpx" / (f"{t.stem}-etappe-{i + 1}.gpx" if n > 1 else f"{t.stem}.gpx") for i in range(n)]
        if not all(g.exists() for g in gpx):
            print(f"{t.stem}: GPX fehlt, übersprungen"); continue
        inhalt = {k: v for k, v in tour.items() if k not in ("aenderungen", "quellen")}
        h = hashlib.sha1((str(VERSION) + json.dumps(inhalt, sort_keys=True) + "".join(g.read_text() for g in gpx) + (vf.read_text() if vf.exists() else "")).encode()).hexdigest()[:12]
        ziel = OUT / f"{t.stem}.pdf"
        if ziel.exists() and stand.get(t.stem) == h and "--alle" not in args:
            continue
        try:
            seiten = bauen(tour, gpx, json.loads(vf.read_text()) if vf.exists() else None, ziel)
        except Exception as e:
            print(f"{t.stem}: FEHLER {type(e).__name__}: {e}"); fehler += 1; continue
        stand[t.stem] = h; print(f"{t.stem}: {seiten} Seiten, {ziel.stat().st_size // 1024} kB", flush=True)
    sf.write_text(json.dumps(stand, indent=0, sort_keys=True) + "\n")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
