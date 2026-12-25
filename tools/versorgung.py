#!/usr/bin/env python3
"""Versorgung entlang der Strecke: data/versorgung/<id>.json je Tour (Daten: OpenStreetMap über Overpass).

Grundlage sind die festen GPX-Dateien (data/gpx/), darum nach tools/gpx-export.py aufrufen. Neu geholt wird nur,
wenn sich die GPX-Dateien der Tour geändert haben ("stand"). Die GitHub-Aktion gpx.yml macht das automatisch.
Aufruf: python3 tools/versorgung.py [<id> …] [--alle]

Je Etappe: "km", "punkte" [[Art, lat, lon, Name, km, Abstand in m, Öffnungszeiten]] und "luecke" [von km, bis km]
= längster Abschnitt ohne Laden/Bäcker. Unterkünfte nur rund um das Etappenziel (nicht bei der letzten Etappe).
"""
import hashlib, json, math, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "versorgung"
SERVER = ["https://overpass.openstreetmap.fr/api/interpreter",
          "https://overpass-api.de/api/interpreter",
          "https://overpass.private.coffee/api/interpreter",
          "https://overpass.kumi.systems/api/interpreter"]
VERSION = 1            # erhöhen, wenn sich Arten oder Abstände ändern -> alles wird neu geholt
RADIUS = {"wasser": 300, "laden": 500, "schutz": 200, "rad": 800, "bahn": 1500}
JE_ART = {"wasser": 1000, "laden": 1500, "schutz": 1500, "rad": 3000, "bahn": 500}   # höchstens ein Punkt je … m
ZIEL_RADIUS, ZIEL_MAX = 2500, 12


def art(t):
    if t.get("access") in ("private", "no", "customers"):
        return None
    if t.get("tourism") in ("hotel", "guest_house", "hostel"):
        return "bett"
    if t.get("shop") and re.search(r"shisha|hookah|vape|tabak", t.get("name", ""), re.I):
        return None
    if t.get("shop") in ("supermarket", "convenience", "bakery"):
        return "laden"
    if t.get("shop") == "bicycle" or t.get("amenity") == "bicycle_repair_station":
        return "rad"
    if t.get("railway") in ("station", "halt"):
        ok = t.get("station") not in ("subway", "light_rail", "funicular", "miniature", "monorail")
        return "bahn" if ok and t.get("usage") != "tourism" else None
    if t.get("amenity") == "shelter":
        return None if t.get("shelter_type") in ("public_transport", "field_shelter") else "schutz"
    if t.get("drinking_water") != "no" and (t.get("amenity") == "drinking_water" or t.get("drinking_water") == "yes"):
        return "wasser"
    return None


def dist(a, b):
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot((a[0] - b[0]) * 111195, (a[1] - b[1]) * 111195 * k)


def lesen(f):
    return [(float(a), float(b)) for a, b in re.findall(r'<trkpt lat="([-\d.]+)" lon="([-\d.]+)"', f.read_text())]


def dicht(pts, schritt=50):
    """Punkte höchstens 50 m auseinander, dazu Kilometerstand."""
    out, m = [(pts[0], 0.0)], 0.0
    for a, b in zip(pts, pts[1:]):
        d = dist(a, b); n = max(1, math.ceil(d / schritt))
        for i in range(1, n + 1):
            out.append(((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n), m + d * i / n))
        m += d
    return out


def overpass(q):
    for versuch in range(3):
        for s in SERVER:
            try:
                r = urllib.request.Request(s, urllib.parse.urlencode({"data": q}).encode(),
                                           {"User-Agent": "GravelKompass/1.0 (github.com/thomasskornia-source/Gravel-Kompass)"})
                with urllib.request.urlopen(r, timeout=120) as a:
                    j = json.load(a)
                if "remark" in j:      # Zeitüberschreitung: Antwort wäre unvollständig
                    raise RuntimeError(j["remark"])
                return j["elements"]
            except Exception as e:
                print("   ", s.split("/")[2], e, file=sys.stderr)
        time.sleep(15 * (versuch + 1))
    raise RuntimeError("Overpass nicht erreichbar")


def etappe(pts, ziel):
    d = dicht(pts); gesamt = d[-1][1]
    elemente = {}
    # Kartenkacheln (0,05°) entlang der Strecke statt "around" – das schaffen die öffentlichen Server schnell;
    # der genaue Abstand zur Strecke wird unten selbst gerechnet
    kacheln = set()
    for (la, lo), _ in d[::4]:
        for dla in (-0.014, 0, 0.014):          # 1,5 km Rand für Bahnhöfe
            for dlo in (-0.021, 0, 0.021):
                kacheln.add((math.floor((la + dla) / 0.05), math.floor((lo + dlo) / 0.05)))
    kacheln = sorted(kacheln)
    for s in range(0, len(kacheln), 12):
        teile = []
        for y, x in kacheln[s:s + 12]:
            bb = f"({y * .05:.2f},{x * .05:.2f},{(y + 1) * .05:.2f},{(x + 1) * .05:.2f})"
            teile.append(f'nwr["amenity"~"^(drinking_water|shelter|bicycle_repair_station)$"]{bb};node["drinking_water"="yes"]{bb};'
                         f'nwr["shop"~"^(supermarket|convenience|bakery|bicycle)$"]{bb};nwr["railway"~"^(station|halt)$"]{bb};')
        for e in overpass("[out:json][timeout:60];(" + "".join(teile) + ");out center tags;"):
            elemente[(e["type"], e["id"])] = e
        time.sleep(4)
    if ziel:
        a, b = pts[-1]
        for e in overpass('[out:json][timeout:60];nwr["tourism"~"^(hotel|guest_house|hostel)$"]["name"]'
                          f'(around:{ZIEL_RADIUS},{a:.5f},{b:.5f});out center tags;'):
            elemente[(e["type"], e["id"])] = e
    roh = []
    for e in elemente.values():
        t = e.get("tags", {}); c = e.get("center", e); k = art(t)
        if not k or "lat" not in c:
            continue
        p = (c["lat"], c["lon"])
        if k == "bett":
            if not ziel:
                continue
            ab, km = dist(p, pts[-1]), gesamt
            if ab > ZIEL_RADIUS:
                continue
        else:
            ab, km = min((dist(p, x), m) for x, m in d)
            if ab > RADIUS[k]:
                continue
        name = t.get("name") or t.get("brand") or ("Reparaturstation" if t.get("amenity") == "bicycle_repair_station" else "")
        roh.append([k, round(p[0], 5), round(p[1], 5), name[:60], round(km / 1000, 1), round(ab), t.get("opening_hours", "")[:90]])
    kms = sorted({x[4] for x in roh if x[0] == "laden"})
    grenzen = [0.0] + kms + [round(gesamt / 1000, 1)]
    luecke = max(((b - a, a, b) for a, b in zip(grenzen, grenzen[1:])), key=lambda x: x[0])
    punkte = []
    for k in list(RADIUS) + ["bett"]:
        von = sorted((x for x in roh if x[0] == k), key=lambda x: x[5])
        if k == "bett":
            punkte += von[:ZIEL_MAX]; continue
        nah = []
        for x in von:          # der Strecke nächster Punkt gewinnt, Doppelte dicht daneben fallen weg
            if all(abs(x[4] - y[4]) * 1000 >= JE_ART[k] for y in nah):
                nah.append(x)
        punkte += sorted(nah, key=lambda x: x[4])
    return {"km": round(gesamt / 1000, 1), "luecke": [luecke[1], luecke[2]], "punkte": punkte}


def main(args):
    OUT.mkdir(parents=True, exist_ok=True)
    ids = [a for a in args if not a.startswith("--")]
    touren = sorted((ROOT / "data" / "tours").glob("*.json"))
    for f in OUT.glob("*.json"):
        if not (ROOT / "data" / "tours" / f.name).exists():
            f.unlink()
    fehler = 0
    for t in touren:
        if ids and t.stem not in ids:
            continue
        n = len(json.loads(t.read_text())["etappen"])
        gpx = [ROOT / "data" / "gpx" / (f"{t.stem}-etappe-{i + 1}.gpx" if n > 1 else f"{t.stem}.gpx") for i in range(n)]
        if not all(g.exists() for g in gpx):
            print(f"{t.stem}: GPX fehlt, übersprungen"); continue
        stand = hashlib.sha1((str(VERSION) + "".join(g.read_text() for g in gpx)).encode()).hexdigest()[:12]
        ziel = OUT / t.name
        if ziel.exists() and "--alle" not in args and json.loads(ziel.read_text()).get("stand") == stand:
            continue
        try:
            et = [etappe(lesen(g), i < n - 1) for i, g in enumerate(gpx)]
        except Exception as e:
            print(f"{t.stem}: {e}"); fehler += 1; continue
        ziel.write_text(json.dumps({"stand": stand, "datum": time.strftime("%Y-%m-%d"), "etappen": et}, ensure_ascii=False, separators=(",", ":")) + "\n")
        print(t.stem, [(e["km"], e["luecke"], len(e["punkte"])) for e in et], flush=True)
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
