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


# ---------- Tannenzweige (seit Entwurf 4): ein Baukasten, mehrere Varianten ----------
# Ein Zweig = Ast mit Seitenzweigen, Nadeln flach zweizeilig (Weißtanne), je Schritt mehrere Nadeln in leicht
# verschiedenen Winkeln, damit er dicht wirkt; hinten dunkler, vorn heller, Triebspitzen hellgrün. Ganzzahlige
# Koordinaten halten die Dateien klein. Varianten mit hängenden Kugeln gibt es nur für die oberen Ecken (Kugeln
# hängen immer nach unten), siehe HAENGT.
DUNKEL, MITTEL, HELL, NEU = "#1c4426", "#2a5f34", "#3b7a42", "#67a556"


class Tanne:
    def __init__(self, samen, versatz=(0,)):
        self.r = random.Random(samen)
        self.hinten, self.vorn, self.holz = {}, {}, []
        self.versatz = versatz                              # Girlande: jede Form zusätzlich um ±Breite versetzt (nahtlos)

    @staticmethod
    def kurve(x0, y0, laenge, winkel, haengen, schritt=3.0):
        pts, n = [(x0, y0, winkel)], max(6, int(laenge / schritt))
        for k in range(1, n + 1):
            w = winkel + haengen * k / n
            px, py, _ = pts[-1]
            pts.append((px + math.cos(w) * laenge / n, py + math.sin(w) * laenge / n, w))
        return pts

    def nadel(self, x, y, w, lg, liste, farbe):
        r = self.r
        sx, sy = x + math.cos(w) * lg, y + math.sin(w) * lg
        nx, ny = -math.sin(w), math.cos(w)
        b = lg * .13 + .8
        mx, my = x + math.cos(w) * lg * .45, y + math.sin(w) * lg * .45
        bog = lg * .1 * (1 if r.random() < .5 else -1)
        for v in self.versatz:
            liste.setdefault(farbe, []).append(f'M{x + v:.0f} {y:.0f}Q{mx + v + nx * (b + bog):.0f} {my + ny * (b + bog):.0f} {sx + v:.0f} {sy:.0f}'
                                               f'Q{mx + v - nx * (b - bog):.0f} {my - ny * (b - bog):.0f} {x + v:.0f} {y:.0f}Z')

    def zweig(self, x0, y0, laenge, winkel, haengen=.25, nadel=20, dicke=6, seiten=6, vorn=True, tiefe=2):
        r, pts = self.r, self.kurve(x0, y0, laenge, winkel, haengen, 2.6)
        for v in self.versatz:
            self.holz.append(f'<path d="M{" L".join(f"{x + v:.0f} {y:.0f}" for x, y, _ in pts[::3])}" fill="none" stroke="#6b4a2c" '
                             f'stroke-width="{f(dicke)}" stroke-linecap="round"/>')
        n = len(pts) - 1
        for k in range(1, n + 1):
            x, y, w = pts[k]
            t = k / n
            lg0 = nadel * (1 - .5 * t ** 1.6)
            for seite in (-1, 1):
                for j in range(2):                         # zwei Nadeln je Seite und Schritt: dichter, leicht gefächert
                    a = w + seite * r.uniform(.7, 1.05) + j * seite * .28
                    lg = lg0 * r.uniform(.8, 1.08)
                    if t > .85:
                        farbe = NEU if r.random() < .75 else HELL
                    elif j == 0:
                        farbe = DUNKEL if r.random() < .6 else MITTEL
                    else:
                        farbe = HELL if (vorn and r.random() < .55) else MITTEL
                    self.nadel(x, y, a, lg, self.vorn if (vorn and j) else self.hinten, farbe)
        if tiefe:
            for k in range(seiten):
                t = .08 + .78 * k / max(1, seiten - 1)
                x, y, w = pts[int(t * n)]
                seite = 1 if k % 2 else -1
                self.zweig(x, y, laenge * (.5 - .34 * t) * r.uniform(.85, 1.1), w + seite * r.uniform(.55, .8),
                           haengen * .5 + seite * .06, nadel * .86, dicke * .5, 3 if tiefe > 1 else 0, vorn and seite > 0, tiefe - 1)
        return pts

    def inhalt(self, *dazwischen):
        lage = lambda L: "".join(f'<path fill="{c}" d="{"".join(L[c])}"/>' for c in (DUNKEL, MITTEL, HELL, NEU) if c in L)
        return lage(self.hinten) + "".join(self.holz) + "".join(dazwischen) + lage(self.vorn)


def beeren(x, y, n, r, rr=9):
    aus = []
    for k in range(n):
        bx, by = x + r.uniform(-1, 1) * rr * 1.6, y + r.uniform(-1, 1) * rr * 1.4
        aus.append(f'<circle cx="{bx:.0f}" cy="{by:.0f}" r="{rr * r.uniform(.8, 1.1):.1f}" fill="#c0182a"/>'
                   f'<circle cx="{bx:.0f}" cy="{by:.0f}" r="{rr:.1f}" fill="url(#glanz)"/>')
    return "".join(aus)


def blatt(x, y, w, s=1.0):
    # Stechpalmenblatt: gezackte Kontur aus Bögen, Mittelrippe
    pk = []
    for k in range(7):
        t = k / 6
        pk.append((t * 60, -14 * math.sin(t * math.pi) - (3 if k % 2 else 0)))
    oben = " ".join(f"Q{(a + c) / 2:.0f} {(b + d) / 2 - 4:.0f} {c:.0f} {d:.0f}" for (a, b), (c, d) in zip(pk, pk[1:]))
    unten = " ".join(f"Q{(a + c) / 2:.0f} {-((b + d) / 2 - 4):.0f} {a:.0f} {-b:.0f}" for (a, b), (c, d) in reversed(list(zip(pk, pk[1:]))))
    return (f'<g transform="translate({x:.0f} {y:.0f}) rotate({w:.0f}) scale({s})"><path d="M0 0 {oben} {unten}Z" fill="#2f7a3a"/>'
            f'<path d="M0 0 {oben} {unten}Z" fill="url(#glanz)" opacity=".7"/><path d="M2 0 L56 0" stroke="#1f5528" stroke-width="2"/></g>')


def stern_klein(x, y, rr, w=0):
    pk = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5 + math.radians(w)
        q = rr if i % 2 == 0 else rr * .42
        pk.append(f"{x + q * math.cos(a):.1f} {y + q * math.sin(a):.1f}")
    return f'<path d="M{" L".join(pk)}Z" fill="url(#gold)"/>'


def kugel_h(x, y, faden, rr, farbe, k, gestreift=False):
    cy = y + faden + 10 + rr
    streifen = ""
    if gestreift:
        streifen = "".join(f'<path d="M{x + dx * rr:.0f} {cy - rr * .98:.0f} Q{x + dx * rr * 1.25:.0f} {cy:.0f} {x + dx * rr:.0f} {cy + rr * .98:.0f}" '
                           f'fill="none" stroke="#fff" stroke-width="{rr * .2:.0f}" opacity=".9"/>' for dx in (-.62, 0, .62))
    return (f'<g class="kugel kugel{k}"><line x1="{x}" y1="{y}" x2="{x}" y2="{y + faden}" stroke="{GOLD_D}" stroke-width="1.6"/>'
            f'<rect x="{x - rr * .22:.0f}" y="{y + faden}" width="{rr * .44:.0f}" height="11" rx="2" fill="url(#gold)"/>'
            f'<circle cx="{x}" cy="{cy:.0f}" r="{rr}" fill="{farbe}"/>{streifen}<circle cx="{x}" cy="{cy:.0f}" r="{rr}" fill="url(#glanz)"/></g>')


def kugel(x, y, rr, farbe):
    return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rr}" fill="{farbe}"/><circle cx="{x:.0f}" cy="{y:.0f}" r="{rr}" fill="url(#glanz)"/>'


def zapfen(x, y, w, s=1.0):
    return (f'<g transform="translate({x} {y}) rotate({w}) scale({s})"><ellipse rx="13" ry="27" fill="#7a5230"/>'
            + "".join(f'<path d="M-12 {yy} Q0 {yy + 8} 12 {yy}" fill="none" stroke="#4e321b" stroke-width="2"/>' for yy in (-17, -9, -1, 7, 15))
            + '<ellipse rx="13" ry="27" fill="url(#glanz)"/></g>')


def band_gold(punkte, breite=5):
    d = "M" + " ".join(f"{x:.0f} {y:.0f}" if i == 0 else f"S{x - 18:.0f} {y + 14:.0f} {x:.0f} {y:.0f}" for i, (x, y) in enumerate(punkte))
    return f'<path d="{d}" fill="none" stroke="url(#gold)" stroke-width="{breite}" stroke-linecap="round"/>'


def tannenzweig():
    d = GLANZ + GOLDV
    # Natur: schlicht, ein Zapfen
    t = Tanne(11)
    t.zweig(-14, -8, 470, math.radians(30), .3, 22, 6, 6)
    svg("tannenzweig", "0 0 400 340", d, t.inhalt() + zapfen(150, 120, 18))
    # Beeren: Zweig mit roten Beerenbüscheln (wie Ilex)
    t = Tanne(21)
    t.zweig(-14, -8, 460, math.radians(32), .28, 22, 6, 6)
    r = random.Random(5)
    stiele = "".join(f'<path d="M{x} {y} q{dx} {dy} {dx * 2} {dy * 2}" stroke="#5b2a1e" stroke-width="2" fill="none"/>'
                     for x, y, dx, dy in ((120, 95, 10, 18), (230, 175, 8, 20), (60, 40, 14, 10)))
    svg("tannenzweig-beeren", "0 0 400 340", d,
        t.inhalt(stiele, beeren(140, 128, 7, r, 10), beeren(250, 205, 6, r, 9), beeren(85, 60, 5, r, 9)))
    # Sterne: üppige Ecke mit goldenen Sternen, roten und goldenen Kugeln, Goldband
    t = Tanne(31)
    t.zweig(-14, -10, 440, math.radians(12), .18, 20, 6, 6)
    t.zweig(-10, -14, 360, math.radians(72), -.12, 20, 6, 5)
    t.zweig(-6, -6, 330, math.radians(42), .1, 19, 5, 4)
    r = random.Random(9)
    deko = (band_gold([(30, 120), (110, 70), (190, 120), (270, 60), (340, 100)], 5)
            + kugel(95, 95, 20, HAUPT) + kugel(205, 70, 16, GOLD) + kugel(60, 215, 17, GOLD) + kugel(150, 170, 14, HAUPT)
            + beeren(130, 55, 6, r, 8) + beeren(55, 160, 6, r, 8)
            + stern_klein(175, 120, 26, 8) + stern_klein(70, 290, 20, -10) + stern_klein(300, 40, 18, 15)
            + "".join(stern_klein(x, y, rr, w) for x, y, rr, w in ((345, 150, 9, 0), (260, 210, 8, 20), (170, 250, 7, 5), (110, 320, 8, 30))))
    svg("tannenzweig-sterne", "0 0 400 340", d, t.inhalt() + deko)
    # Zapfen: waagrechter Zweig mit Zapfen, Beeren und hängenden Kugeln (gestreift und glatt) – nur oben
    t = Tanne(41)
    t.zweig(-14, 40, 460, math.radians(4), .14, 22, 6, 6)
    t.zweig(-14, 70, 300, math.radians(24), .2, 20, 5, 4)
    r = random.Random(13)
    haengend = (kugel_h(150, 70, 70, 26, HAUPT, 1, True) + kugel_h(265, 64, 40, 22, HAUPT, 2) + kugel_h(330, 52, 90, 20, HAUPT, 3, True))
    svg("tannenzweig-zapfen", "0 0 400 300", d,
        t.inhalt() + zapfen(70, 56, 70, .9) + zapfen(210, 44, -60, .85) + beeren(110, 30, 6, r, 8) + haengend)


def girlande():
    # Girlande als Rand oben: ein Abschnitt von 480 Breite, wird gereiht wie die Lichterkette. Jeder Zweig und jedes
    # Teil liegt zusätzlich um ±480 versetzt im Bild – so passen die Ränder aneinander (nahtlos).
    W = 480
    d = GLANZ + GOLDV + """<radialGradient id="schein" r=".5"><stop offset="0" stop-color="#fff2b0" stop-opacity=".9"/>
<stop offset=".35" stop-color="#ffd860" stop-opacity=".55"/><stop offset="1" stop-color="#ffd860" stop-opacity="0"/></radialGradient>"""
    t = Tanne(51, (-W, 0, W))
    for x0, y0, w, lg in ((0, 62, -6, 300), (240, 66, 186, 290), (120, 58, 8, 260), (360, 60, 176, 250), (60, 70, 172, 200), (300, 64, -4, 220)):
        reicht = abs(math.cos(math.radians(w))) * lg * 1.15 + 40       # nur Zweige über den Rand brauchen Kopien
        t.versatz = (-W, 0, W) if x0 - reicht < 0 or x0 + reicht > W else (0,)
        t.zweig(x0, y0, lg, math.radians(w), .1 if w < 90 else -.1, 20, 5, 5, tiefe=1)
    r = random.Random(17)
    def je(x, teil):
        return "".join(teil(x + v) for v in (-W, 0, W))
    lampen = "".join(je(x, lambda xx, y=y: f'<g class="lampe"><circle cx="{xx}" cy="{y}" r="18" fill="url(#schein)"/><circle cx="{xx}" cy="{y}" r="4.5" fill="#fff6cc"/></g>')
                     for x, y in ((30, 50), (110, 82), (200, 48), (290, 84), (370, 52), (450, 80)))
    schleife = je(150, lambda xx: f'<g transform="translate({xx} 56)"><path d="M0 0 C-34 -24 -42 12 0 0Z M0 0 C34 -24 42 12 0 0Z" fill="#f2ede4"/>'
                                   f'<path d="M0 0 l-13 34 M0 0 l13 34" stroke="#f2ede4" stroke-width="8" stroke-linecap="round"/><circle r="7" fill="url(#gold)"/></g>')
    bee = je(0, lambda xx: beeren(xx + 70, 66, 4, random.Random(3), 8) + beeren(xx + 330, 70, 4, random.Random(4), 8))
    kug = je(0, lambda xx: kugel_h(xx + 240, 78, 22, 24, HAUPT, 1) + kugel_h(xx + 420, 74, 46, 20, GOLD, 2))
    svg("girlande", f"0 0 {W} 200", d, t.inhalt() + bee + lampen + schleife + kug)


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
    for z in (lichterkette, girlande, kugeln, tannenzweig, stern, geschenke, zuckerstange, schneeflocke, sektglaeser, luftschlangen, feuerwerk):
        z()
    print("\n".join(sorted(os.listdir(ZIEL))))
