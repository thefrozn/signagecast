# SignageCast – zeichnet die Objekte des Bausteins „Saison-Deko“ (seit 0.95) als SVG nach www/deko/. Gehört NICHT zum
# Produkt; die fertigen SVGs liegen im Repo. Selbst gezeichnet (keine fremden Grafiken), ein Stil: flach mit dezentem
# Verlauf. Die Hauptfarbe kommt aus der CSS-Variable --deko (Akzent des Layouts oder frei gewählt), Gold und Grün sind
# fest. Bewegliche Teile tragen Klassen (lampe, kugel …), die Bewegung macht stil.css – im SVG selbst läuft nichts.
#   python3 werkzeug/deko_zeichnen.py
import math, os, random

ZIEL = os.path.join(os.path.dirname(__file__), "..", "www", "deko")
GOLD, GOLD_D, GOLD_H = "#e9b949", "#b8821f", "#fff0b8"
GRUEN = ("#24552e", "#2f6b3a", "#3f8a4a", "#4f9d58")
HAUPT = "var(--deko,#c62828)"

# Glanz über jeder Farbe: weißer Verlauf von oben links, dunkler unten rechts – so passt er zu jeder Hauptfarbe
GLANZ = """<radialGradient id="glanz" cx=".35" cy=".3" r=".75"><stop offset="0" stop-color="#fff" stop-opacity=".55"/>
<stop offset=".45" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".35"/></radialGradient>"""
GOLDV = f"""<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GOLD_H}"/>
<stop offset=".45" stop-color="{GOLD}"/><stop offset="1" stop-color="{GOLD_D}"/></linearGradient>"""
SCHATTEN = """<linearGradient id="seite" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity=".18"/>
<stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".25"/></linearGradient>"""


def svg(name, vb, defs, inhalt):
    text = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" class="deko-{name}" aria-hidden="true" focusable="false">'
            f'<defs>{defs}</defs>{inhalt}</svg>\n')
    with open(os.path.join(ZIEL, name + ".svg"), "w") as f:
        f.write(text)


def f(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


# ---------- Weihnachten ----------
def lichterkette():
    # Ein Abschnitt (Draht im Bogen, eine Lampe); seite.js reiht so viele nebeneinander, wie in die Breite passen.
    # Jede zweite Lampe in der Hauptfarbe, die andere warmgold – Glimmen: stil.css (.lampe, langsam, versetzt)
    d = GLANZ + """<radialGradient id="schein" r=".5"><stop offset="0" stop-color="#fff6d0" stop-opacity=".7"/>
<stop offset="1" stop-color="#fff6d0" stop-opacity="0"/></radialGradient>"""
    draht = '<path d="M0 8 Q50 34 100 8" fill="none" stroke="#2b3a2e" stroke-width="2.6" stroke-linecap="round"/>'
    def lampe(farbe):
        return (f'<g class="lampe"><circle cx="50" cy="56" r="30" fill="url(#schein)"/>'
                f'<rect x="43" y="18" width="14" height="12" rx="3" fill="#3a4a3d"/>'
                f'<path d="M50 29 C33 34 32 56 38 68 C42 79 58 79 62 68 C68 56 67 34 50 29Z" fill="{farbe}"/>'
                f'<path d="M50 29 C33 34 32 56 38 68 C42 79 58 79 62 68 C68 56 67 34 50 29Z" fill="url(#glanz)"/></g>')
    svg("lichterkette-a", "0 0 100 90", d, draht + lampe(HAUPT))
    svg("lichterkette-b", "0 0 100 90", d, draht + lampe(GOLD))


def kugeln():
    d = GLANZ + GOLDV
    teile = []
    for i, (x, faden, r) in enumerate(((60, 70, 38), (150, 120, 46), (240, 50, 34))):
        cy = faden + r + 12
        band = (f'<path d="M{x - r * .96} {cy - r * .18} Q{x} {cy + r * .12} {x + r * .96} {cy - r * .18}" fill="none" '
                f'stroke="url(#gold)" stroke-width="{f(r * .14)}" opacity=".9"/>')
        punkte = "".join(f'<circle cx="{f(x + dx * r)}" cy="{f(cy + r * .3)}" r="{f(r * .06)}" fill="{GOLD_H}" opacity=".85"/>'
                         for dx in (-.5, -.17, .17, .5))
        teile.append(f'<g class="kugel kugel{i + 1}"><line x1="{x}" y1="0" x2="{x}" y2="{faden}" stroke="{GOLD_D}" stroke-width="2"/>'
                     f'<rect x="{x - 8}" y="{faden}" width="16" height="13" rx="3" fill="url(#gold)"/>'
                     f'<circle cx="{x}" cy="{cy}" r="{r}" fill="{HAUPT}"/>{band}{punkte}'
                     f'<circle cx="{x}" cy="{cy}" r="{r}" fill="url(#glanz)"/></g>')
    svg("kugeln", "0 0 300 230", d, "".join(teile))


def stern():
    d = GOLDV
    spitzen, innen = [], []
    for i in range(5):
        a = -math.pi / 2 + i * 2 * math.pi / 5
        spitzen.append((100 + 92 * math.cos(a), 100 + 92 * math.sin(a)))
        b = a + math.pi / 5
        innen.append((100 + 38 * math.cos(b), 100 + 38 * math.sin(b)))
    teile = []
    for i in range(5):
        s, l, r = spitzen[i], innen[i - 1], innen[i]
        # jede Spitze zweifarbig: linke Hälfte heller, rechte dunkler (Facetten)
        teile.append(f'<path d="M100 100 L{f(l[0])} {f(l[1])} L{f(s[0])} {f(s[1])}Z" fill="{HAUPT}"/>'
                     f'<path d="M100 100 L{f(l[0])} {f(l[1])} L{f(s[0])} {f(s[1])}Z" fill="#fff" opacity=".28"/>'
                     f'<path d="M100 100 L{f(s[0])} {f(s[1])} L{f(r[0])} {f(r[1])}Z" fill="{HAUPT}"/>'
                     f'<path d="M100 100 L{f(s[0])} {f(s[1])} L{f(r[0])} {f(r[1])}Z" fill="#000" opacity=".16"/>')
    schein = ('<radialGradient id="sschein" r=".5"><stop offset=".3" stop-color="#ffd977" stop-opacity=".32"/>'
              '<stop offset="1" stop-color="#fff5c4" stop-opacity="0"/></radialGradient>')
    svg("stern", "0 0 200 200", d + schein, '<circle class="schein" cx="100" cy="100" r="100" fill="url(#sschein)"/>' + "".join(teile))


def geschenke():
    d = SCHATTEN + GOLDV
    def paket(x, y, w, h, farbe, band):
        deckel = 14
        return (f'<g><rect x="{x}" y="{y + deckel}" width="{w}" height="{h - deckel}" rx="4" fill="{farbe}"/>'
                f'<rect x="{x}" y="{y + deckel}" width="{w}" height="{h - deckel}" rx="4" fill="url(#seite)"/>'
                f'<rect x="{x - 5}" y="{y}" width="{w + 10}" height="{deckel + 2}" rx="4" fill="{farbe}"/>'
                f'<rect x="{x - 5}" y="{y}" width="{w + 10}" height="{deckel + 2}" rx="4" fill="#fff" opacity=".15"/>'
                f'<rect x="{x + w / 2 - 7}" y="{y}" width="14" height="{h}" fill="{band}"/>'
                f'<path d="M{x + w / 2} {y} C{x + w / 2 - 34} {y - 30} {x + w / 2 - 40} {y + 4} {x + w / 2} {y}Z" fill="{band}"/>'
                f'<path d="M{x + w / 2} {y} C{x + w / 2 + 34} {y - 30} {x + w / 2 + 40} {y + 4} {x + w / 2} {y}Z" fill="{band}"/>'
                f'<circle cx="{x + w / 2}" cy="{y}" r="6" fill="{band}"/></g>')
    inhalt = (paket(30, 100, 110, 110, HAUPT, "url(#gold)") + paket(160, 130, 80, 80, "#2f6b3a", "#f3efe6")
              + paket(95, 158, 70, 52, GOLD, HAUPT))
    svg("geschenke", "0 0 270 215", d, inhalt)


def zuckerstange():
    # Zuckerstange (seit Entwurf 2): Mittellinie Stab + Haken, Streifen als schräge Bänder, die der Biegung folgen
    # (links früher als rechts – wirkt wie eine Spirale um den Stab), dazu Glanzkante links und Schatten rechts.
    halb = 14
    mitte = []
    for k in range(0, 161, 2):                              # Stab von unten nach oben
        mitte.append((70, 236 - k))
    for k in range(1, 61):                                  # Haken: Halbkreis, Radius 34, nach rechts
        a = math.pi - k / 60 * math.pi
        mitte.append((104 + 34 * math.cos(a), 76 - 34 * math.sin(a)))
    for k in range(1, 9):
        mitte.append((138, 76 + k * 2.5))
    # Länge entlang der Linie, Normale je Punkt
    L, s = [0.0], 0.0
    for i in range(1, len(mitte)):
        s += math.dist(mitte[i - 1], mitte[i]); L.append(s)
    def punkt(l, seite):
        i = max(1, min(len(mitte) - 1, next((j for j, v in enumerate(L) if v >= l), len(L) - 1)))
        (xa, ya), (xb, yb) = mitte[i - 1], mitte[i]
        t = 0 if L[i] == L[i - 1] else (l - L[i - 1]) / (L[i] - L[i - 1])
        x, y = xa + (xb - xa) * t, ya + (yb - ya) * t
        d = math.hypot(xb - xa, yb - ya) or 1
        nx, ny = -(yb - ya) / d, (xb - xa) / d
        return x + nx * halb * seite, y + ny * halb * seite

    def rand(l0, l1, seite):
        return [punkt(l0 + (l1 - l0) * k / 6, seite) for k in range(7)]
    pfad = "M" + " L".join(f"{f(x)} {f(y)}" for x, y in mitte)
    # Streifen als Schraube um den Stab (seit Entwurf 3): Ein Punkt der Schraube im Winkel θ (sichtbar −90° … 90°) liegt
    # quer bei u = sin θ und längs bei l0 + steigung · θ / 2π – die Kante ist also eine S-Kurve über die ganze Breite.
    # Je Windung ein breiter Streifen und zwei feine daneben, wie bei echten Zuckerstangen.
    steigung = 46
    def band(l0, w):
        us = [math.sin(-math.pi / 2 + k * math.pi / 12) for k in range(13)]
        kante = lambda l, u: punkt(l + steigung * math.asin(max(-1, min(1, u))) / (2 * math.pi), u)
        pk = [kante(l0, u) for u in us] + [kante(l0 + w, u) for u in reversed(us)]
        return "M" + " L".join(f"{f(x)} {f(y)}" for x, y in pk) + "Z"
    baender, fein = [], []
    l = -steigung
    while l < s + steigung:
        baender.append(band(l, steigung * .36))
        fein += [band(l + steigung * .46, steigung * .05), band(l + steigung * .58, steigung * .05)]
        l += steigung
    def linie(seite):
        return "M" + " L".join(f"{f(x)} {f(y)}" for x, y in (punkt(l, seite) for l in [k * 3 for k in range(int(s / 3) + 1)]))
    # Maske statt clipPath: clipPath kennt keine Striche (schnitt früher die Fläche innerhalb des Hakens aus)
    inhalt = (f'<mask id="stab"><path d="{pfad}" fill="none" stroke="#fff" stroke-width="{2 * halb}" stroke-linecap="round"/></mask>'
              f'<path d="{pfad}" fill="none" stroke="#f7f3ec" stroke-width="{2 * halb}" stroke-linecap="round"/>'
              f'<g mask="url(#stab)"><path d="{" ".join(baender)}" fill="{HAUPT}"/><path d="{" ".join(fein)}" fill="{HAUPT}" opacity=".85"/>'
              f'<path d="{linie(.62)}" fill="none" stroke="#000" stroke-opacity=".18" stroke-width="9" stroke-linecap="round"/>'
              f'<path d="{linie(-.5)}" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="3.5" stroke-linecap="round"/></g>')
    svg("zuckerstange", "0 0 200 250", "", inhalt)


def schneeflocke():
    arme = []
    for i in range(6):
        a = i * 60
        arme.append(f'<g transform="rotate({a} 100 100)"><line x1="100" y1="100" x2="100" y2="14"/>'
                    '<path d="M100 40 L84 26 M100 40 L116 26 M100 62 L80 46 M100 62 L120 46"/></g>')
    inhalt = (f'<g fill="none" stroke="{HAUPT}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round">{"".join(arme)}</g>'
              '<g fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="3" stroke-linecap="round">'
              + "".join(f'<line x1="100" y1="100" x2="100" y2="16" transform="rotate({i * 60} 100 100)"/>' for i in range(6)) + "</g>"
              f'<circle cx="100" cy="100" r="12" fill="{HAUPT}"/>')
    svg("schneeflocke", "0 0 200 200", "", inhalt)


# ---------- Silvester ----------
def sektglaeser():
    d = GOLDV + """<linearGradient id="glas" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity=".45"/>
<stop offset=".5" stop-color="#fff" stop-opacity=".08"/><stop offset="1" stop-color="#fff" stop-opacity=".3"/></linearGradient>"""
    def glas(dreh, cx):
        kelch = "M-26 0 L26 0 L20 92 Q0 112 -20 92Z"
        perlen = "".join(f'<circle class="perle perle{k % 3 + 1}" cx="{x}" cy="{y}" r="2.6" fill="#fff" opacity=".8"/>'
                         for k, (x, y) in enumerate(((-6, 80), (5, 62), (-3, 46), (8, 34), (0, 22))))
        return (f'<g transform="translate({cx} 40) rotate({dreh} 0 110)">'
                f'<clipPath id="k{cx}"><path d="{kelch}"/></clipPath>'
                f'<g clip-path="url(#k{cx})"><rect x="-30" y="16" width="60" height="100" fill="url(#gold)"/>{perlen}</g>'
                f'<path d="{kelch}" fill="url(#glas)" stroke="#fff" stroke-opacity=".7" stroke-width="2.5"/>'
                f'<rect x="-2.5" y="104" width="5" height="62" fill="#fff" opacity=".75"/>'
                f'<ellipse cx="0" cy="168" rx="28" ry="6" fill="#fff" opacity=".75"/></g>')
    funkeln = "".join(f'<path class="funkeln" d="M{x} {y - 9} L{x + 2.5} {y - 2.5} L{x + 9} {y} L{x + 2.5} {y + 2.5} L{x} {y + 9} '
                      f'L{x - 2.5} {y + 2.5} L{x - 9} {y} L{x - 2.5} {y - 2.5}Z" fill="{GOLD_H}"/>'
                      for x, y in ((150, 22), (122, 40), (178, 44)))
    svg("sektglaeser", "0 0 300 220", d, glas(-14, 112) + glas(14, 188) + funkeln)


def luftschlangen():
    r = random.Random(3)
    farben = (HAUPT, GOLD, "#3fa7d6", "#f2f2f2", "#8e5bd6")
    teile = []
    for i, (x, y) in enumerate(((20, 30), (90, 10), (170, 40), (240, 15))):
        pfad, px, py = [f"M{x} {y}"], x, y
        for k in range(5):
            nx, ny = px + r.uniform(-14, 22), py + 34
            pfad.append(f"C{px + 40} {py + 6} {nx - 40} {ny - 6} {nx} {ny}")
            px, py = nx, ny
        teile.append(f'<path d="{" ".join(pfad)}" fill="none" stroke="{farben[i % len(farben)]}" stroke-width="7" stroke-linecap="round"/>'
                     f'<path d="{" ".join(pfad)}" fill="none" stroke="#fff" stroke-opacity=".3" stroke-width="2" stroke-linecap="round" transform="translate(-1.5 -1.5)"/>')
    konfetti = "".join(f'<rect x="{f(r.uniform(5, 290))}" y="{f(r.uniform(5, 200))}" width="7" height="12" rx="1.5" '
                       f'transform="rotate({r.randint(0, 180)} {f(r.uniform(5, 290))} {f(r.uniform(5, 200))})" fill="{r.choice(farben)}" opacity=".9"/>'
                       for _ in range(26))
    svg("luftschlangen", "0 0 300 210", "", "".join(teile) + konfetti)


def feuerwerk():
    # Standbild (Editor-Vorschau, „weniger Bewegung“); laufend zeichnet partikel.js die Art „feuerwerk“
    teile = []
    for cx, cy, rr, farbe in ((90, 90, 70, HAUPT), (215, 70, 52, GOLD), (205, 165, 38, "#f2f2f2")):
        for i in range(24):
            a = i * 2 * math.pi / 24
            for k, t in enumerate((.45, .7, .95)):
                teile.append(f'<circle cx="{f(cx + math.cos(a) * rr * t)}" cy="{f(cy + math.sin(a) * rr * t)}" r="{f(2.2 + k * .9)}" '
                             f'fill="{farbe}" opacity="{f(.45 + k * .25)}"/>')
        teile.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="#fff" opacity=".9"/>')
    svg("feuerwerk", "0 0 300 220", "", "".join(teile))


if __name__ == "__main__":
    os.makedirs(ZIEL, exist_ok=True)
    for z in (lichterkette, kugeln, stern, geschenke, zuckerstange, schneeflocke, sektglaeser, luftschlangen, feuerwerk):
        z()
    print("\n".join(sorted(os.listdir(ZIEL))))
