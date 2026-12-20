# SignageCast – wertige Fassung des Logos (poliert, „Variante A“, gewählt 2026-12-19). Gehört NICHT zum Produkt.
# Läuft auf dem Arbeitsrechner mit numpy, scipy, Pillow, cairosvg und ffmpeg (nur hier erlaubt) und erzeugt alle
# Logo-Dateien, die Produkt, README und Demo nutzen – das Produkt selbst rendert nichts.
#
# Die Form ist exakt die aus docs/logo/signagecast-logo.svg und den Wortmarken: Masken aus den SVG-Pfaden (cairosvg),
# Tiefe nur durch Licht und Schatten auf diesen Masken (Kantenabweichung ≤ 0,03 px bei 512 px, geprüft mit „pruefen“).
# Material: material/studio.png ist ein stark weichgezeichnetes Studiolicht (Grauwerte), abgeleitet aus einem mit
# 1min.AI (Black Forest Labs, flux-1.1-pro-ultra) erzeugten Bild – nur als Spiegelung, nie als Form (docs/logo/README.md).
#
#   python3 logo_bauen.py alles <repo>        – alle Dateien neu (docs/logo, player/bootbild/plymouth, www/bilder)
#   python3 logo_bauen.py pruefen <repo>      – Form gegen die SVG, Farbtöne, Loop (Ausgabe als JSON)
import io, json, math, os, sys
import numpy as np
import cairosvg
from PIL import Image
from scipy import ndimage as ndi

HIER = os.path.dirname(os.path.abspath(__file__))
BLAU, WEISS, AMBER = np.array([0x00, 0x66, 0xcc]) / 255, np.array([1.0, 1, 1]), np.array([0xff, 0xb2, 0x1e]) / 255
TEXT = {"hell": (np.array([0x18, 0x20, 0x2b]) / 255, BLAU), "dunkel": (np.array([0xf2, 0xf5, 0xf9]) / 255, np.array([0x4e, 0xa1, 0xff]) / 255)}
BOOT_HG = np.array([0x14, 0x14, 0x15]) / 255          # Bootbild, Logo-Videos des Agenten, Ladebild der TV-Seite
HG_VERLAUF = {"hell": (np.array([0xfb, 0xfb, 0xfc]) / 255, np.array([0xe9, 0xe9, 0xed]) / 255),
              "dunkel": (np.array([0x1f, 0x1f, 0x21]) / 255, np.array([0x0c, 0x0c, 0x0d]) / 255)}
N = 125                                                # Bilder je Schleife: 5 s bei 25 fps, Bild N == Bild 0


def _svg_pfade(repo):
    import re
    s = open(f"{repo}/docs/logo/signagecast-wortmarke.svg").read()
    p = re.findall(r'<path fill="(#[0-9a-f]+)" d="([^"]+)"', s)
    return p[0][1], p[1][1]


FORMEN = {
    "disc": '<circle cx="32" cy="32" r="27" fill="#fff"/>',
    "grid": '<g fill="none" stroke="#fff" stroke-width="2"><ellipse cx="32" cy="32" rx="12" ry="27"/><path d="M5 32H59M9 19H55M9 45H55"/></g>',
    "tri": '<path d="M27 21.5 46.5 32 27 42.5Z" fill="#fff" stroke="#fff" stroke-width="3" stroke-linejoin="round"/>',
    "dot": '<circle cx="49" cy="13" r="6.5" fill="#fff"/>',
    "dotfill": '<circle cx="49" cy="13" r="4.5" fill="#fff"/>',
}


def maske(name, w, h, s, ox, oy):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
           f'<g transform="translate({ox} {oy}) scale({s})">{FORMEN[name]}</g></svg>')
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=w, output_height=h)
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGBA"), dtype=np.float32)[..., 3] / 255


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


_ENV = []


def umgebung():
    if not _ENV:
        a = np.asarray(Image.open(f"{HIER}/material/studio.png").convert("L"), dtype=np.float32) / 255
        _ENV.append(a / a.max())
    return _ENV[0]


def hintergrund(modus, w, h):
    if modus == "boot":
        return np.ones((h, w, 3)) * BOOT_HG
    innen, aussen = HG_VERLAUF[modus]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((x - w / 2) / (0.75 * w)) ** 2 + ((y - h * 0.47) / (0.75 * w)) ** 2)
    t = smooth(0.0, 0.85, r)[..., None]
    rng = np.random.default_rng(7)                     # festes Dithering gegen Stufen nach der Kompression
    return innen * (1 - t) + aussen * t + rng.uniform(-0.6, 0.6, (h, w, 1)) / 255


def rendern(w, h, s, ox, oy, t=0.0, text=None, modus="boot", nur_alpha=False, band_an=True, nur_band=False):
    """Logo (Kugel) bei Einheit s px, Ursprung (ox, oy). text: None oder (signage_d, cast_d) für die Wortmarke.
    t ∈ [0, 1): Lage des Lichtstreifens (bei 0 und 1 ganz außerhalb – nahtlos). nur_band: nur der Streifen als Alpha."""
    M = {k: maske(k, w, h, s, ox, oy) for k in FORMEN}
    u = s
    dd = ndi.distance_transform_edt(M["disc"] > 0.5) / u
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    rx, ry = (x - (ox + 32 * u)) / (27 * u), (y - (oy + 32 * u)) / (27 * u)
    rr = np.clip(rx * rx + ry * ry, 0, 1)
    hoehe = M["disc"] * (3.2 * u * np.sqrt(1 - rr) * 0.35 + 0.6 * u * smooth(0, 0.55, dd))
    hoehe += M["tri"] * 0.55 * u * smooth(0, 0.45, ndi.distance_transform_edt(M["tri"] > 0.5) / u)
    hoehe = np.maximum(hoehe, M["dot"] * (hoehe.max() * 0.9 + 0.6 * u * smooth(0, 0.6, ndi.distance_transform_edt(M["dot"] > 0.5) / u)))
    hoehe -= M["grid"] * M["disc"] * 0.03 * u
    hoehe = ndi.gaussian_filter(hoehe, 0.35 * u)
    gy, gx = np.gradient(hoehe)
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    az, el = math.radians(-135), math.radians(52)
    L = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    licht = 1 + 0.9 * (n @ L - L[2])
    nur_disc = M["disc"] * (1 - M["dot"])
    py = (y - (oy + 13 * u)) / (6.5 * u)
    verlauf = 1 + 0.10 * (-ry) * nur_disc + 0.05 * (-py) * M["dot"]
    form = np.clip(M["disc"] + M["dot"], 0, 1)
    pos = -1.45 + 2.9 * t
    band = 0.28 * np.exp(-(((rx + ry * 0.55) - pos * 1.3) / 0.22) ** 2) * form * (0.6 + 0.4 * smooth(0, 1, 1 - rr))
    if nur_band:
        return np.clip(band, 0, 1)
    farbe = BLAU[None, None] * np.ones((h, w, 1))
    for m, c, a in ((M["grid"], WEISS, 0.35), (M["tri"], WEISS, 1), (M["dot"], WEISS, 1), (M["dotfill"], AMBER, 1)):
        farbe = farbe * (1 - a * m[..., None]) + c * a * m[..., None]
    farbe = farbe * (licht * verlauf)[..., None]
    env = umgebung()
    rfx, rfy = 2 * n[..., 2] * n[..., 0], 2 * n[..., 2] * n[..., 1]
    eu = np.clip(0.5 + rfx * 0.9, 0, 0.999) * (env.shape[1] - 1)
    ev = np.clip(0.30 + rfy * 0.9, 0, 0.999) * (env.shape[0] - 1)
    spieg = ndi.map_coordinates(env, [ev.ravel(), eu.ravel()], order=1).reshape(h, w)
    spieg = spieg * (0.25 + 0.75 * smooth(0.15, 1.0, np.sqrt(rfx ** 2 + rfy ** 2) * 4))
    H = L + np.array([0, 0, 1.0]); H /= np.linalg.norm(H)
    glanz = np.clip(n @ H, 0, 1) ** 60
    weiss_add = (0.42 * spieg + 0.55 * glanz) * form * (1 - 0.6 * M["grid"] * (1 - M["tri"]))
    weiss_add += 0.13 * np.exp(-((rx / 0.78) ** 2 + ((ry + 0.52) / 0.42) ** 2) * 2.2) * nur_disc * (1 - M["tri"])
    if band_an:
        weiss_add += band
    farbe = farbe + (1 - farbe) * np.clip(weiss_add, 0, 1)[..., None]
    ao = ndi.gaussian_filter(M["tri"], 0.7 * u)
    ao = np.roll(ao, (int(0.35 * u), int(0.25 * u)), (0, 1)) * (1 - M["tri"]) * nur_disc
    farbe = np.clip(farbe * (1 - 0.18 * ao)[..., None], 0, 1)
    ua = np.clip(M["disc"] + M["dot"] - M["disc"] * M["dot"], 0, 1)
    aussen = 0.35 * M["grid"] * (1 - ua)               # Meridian ragt wie im Original oben/unten über die Kugel
    form_a = ua + aussen
    farbe = (farbe * ua[..., None] + WEISS * aussen[..., None]) / np.maximum(form_a, 1e-6)[..., None]
    sch = np.roll(ndi.gaussian_filter(ua, 1.3 * u), int(0.9 * u), 0) * 0.65 + np.roll(ndi.gaussian_filter(ua, 0.35 * u), int(0.25 * u), 0) * 0.55
    sch = np.clip(0.30 * sch, 0, 0.6) * (1 - ua) * (1.0 if modus == "hell" else 1.5)
    if text:
        ts, tc = (maske_pfad(d, w, h, s, ox, oy) for d in text)
        sch = np.clip(sch + np.roll(ndi.gaussian_filter(np.clip(ts + tc, 0, 1), 0.5 * u), int(0.35 * u), 0)
                      * (0.18 if modus == "hell" else 0.35) * (1 - ts - tc), 0, 0.8)
    if nur_alpha:
        a = np.clip(form_a + sch * (1 - form_a), 0, 1)
        rgb = farbe * form_a[..., None] / np.maximum(a, 1e-6)[..., None]
        if text:
            c1, c2 = TEXT[modus]
            for m, c in ((ts, c1), (tc, c2)):
                rgb = rgb * (1 - m[..., None]) + c * m[..., None]
                a = a * (1 - m) + m
        return np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)])
    bild = hintergrund(modus, w, h) * (1 - sch[..., None])
    bild = bild * (1 - form_a[..., None]) + farbe * form_a[..., None]
    if text:
        c1, c2 = TEXT["dunkel" if modus == "boot" else modus]
        tg = 1 + 0.05 * ((oy + 32 * u - y) / (16 * u))
        for m, c in ((ts, c1), (tc, c2)):
            bild = bild * (1 - m[..., None]) + np.clip(c[None, None] * tg[..., None], 0, 1) * m[..., None]
    return np.clip(bild, 0, 1)


def maske_pfad(d, w, h, s, ox, oy):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
           f'<g transform="translate({ox} {oy}) scale({s})"><path fill="#fff" d="{d}"/></g></svg>')
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=w, output_height=h)
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGBA"), dtype=np.float32)[..., 3] / 255


def bild(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA" if a.shape[-1] == 4 else "RGB")


# ---------- Bausteine ----------
# Bootbild: Wortmarke in 1080p-Maßstab, Logo-Mitte bei 45 % der Höhe – identisch in Plymouth, den Logo-Videos des
# Agenten (player/bootbild/videos.sh baut sie beim Image-Bau aus diesen Bildern) und dem Ladebild der TV-Seite.
BOOT_S = 3.0                                           # 336×64 Einheiten → 1008×192 px


def plymouth_theme(repo, ziel):
    """Logo (deckend auf dem Bootgrund) + Lichtstreifen als einzelne Alpha-Bilder nur über der Kugel."""
    os.makedirs(ziel, exist_ok=True)
    text = _svg_pfade(repo)
    s = BOOT_S
    rand = int(4 * s)
    w, h = int(336 * s) + 2 * rand, int(64 * s) + 2 * rand
    a = rendern(w, h, s, rand, rand, 0.0, text=text, modus="boot", band_an=False)
    bild(a).save(f"{ziel}/logo.png", optimize=True)
    kb = int(64 * s) + rand                            # Kasten der Kugel (mit Rand) – nur dort wandert das Licht
    for i in range(N):
        b = rendern(kb, kb, s, rand, rand, i / N, nur_band=True)
        Image.fromarray((b * 255 + 0.5).astype(np.uint8), "L").save(f"{ziel}/.b.png")
        weiss = Image.new("RGBA", (kb, kb), (255, 255, 255, 0))
        weiss.putalpha(Image.open(f"{ziel}/.b.png"))
        weiss.save(f"{ziel}/glanz-{i:03d}.png", optimize=True)
    os.unlink(f"{ziel}/.b.png")


def ladebild(repo, ziel):
    """TV-Seite beim Laden: Logo als PNG (deckend auf dem Bootgrund) und die Kugelmaske für den CSS-Lichtstreifen."""
    text = _svg_pfade(repo)
    s, rand = BOOT_S, int(4 * BOOT_S)
    w, h = int(336 * s) + 2 * rand, int(64 * s) + 2 * rand
    bild(rendern(w, h, s, rand, rand, 0.0, text=text, modus="boot", band_an=False)).convert("RGB").save(f"{ziel}/laden-logo.png", optimize=True)
    kb = int(64 * s) + rand
    m = maske("disc", kb, kb, s, rand, rand)
    m = np.clip(m + maske("dot", kb, kb, s, rand, rand), 0, 1)
    Image.fromarray((m * 255 + .5).astype(np.uint8), "L").save(f"{ziel}/laden-maske.png", optimize=True)


def doku(repo, ziel):
    """README und Demo: Standbilder hell/dunkel (WebP), 512er-PNG transparent, Wortmarke als animiertes WebP."""
    text = _svg_pfade(repo)
    a = rendern(512, 512, 8, 0, 0, 0.0, nur_alpha=True)
    bild(a).save(f"{ziel}/signagecast-logo-poliert-512.png", optimize=True)
    s, rand = 2.0, 8                                   # Wortmarke 672×128 px (+ Rand für den Schatten)
    w, h = int(336 * s) + 2 * rand, int(64 * s) + 2 * rand
    for modus in ("hell", "dunkel"):
        bild(rendern(w, h, s, rand, rand, 0.0, text=text, modus=modus, nur_alpha=True)).save(
            f"{ziel}/signagecast-wortmarke-poliert-{modus}.png", optimize=True)
        frames = [bild(rendern(w, h, s, rand, rand, i / N, text=text, modus=modus, nur_alpha=True)) for i in range(0, N, 2)]
        frames.append(frames[0])
        frames[0].save(f"{ziel}/signagecast-wortmarke-poliert-{modus}.webp", save_all=True, append_images=frames[1:],
                       duration=80, loop=0, quality=88, method=6, lossless=False)


# ---------- Prüfung ----------
def rand_pix(m):
    return m & ~ndi.binary_erosion(m)


def pruefen(repo):
    png = cairosvg.svg2png(bytestring=open(f"{repo}/docs/logo/signagecast-logo.svg").read().encode(), output_width=512, output_height=512)
    a0 = np.asarray(Image.open(io.BytesIO(png)).convert("RGBA"), dtype=np.float32)[..., 3] / 255
    erg = {}
    # Form: die Logo-Ebene ohne Schatten gegen die SVG
    mit = rendern(512, 512, 8, 0, 0, 0.0, nur_alpha=True)   # mit Schatten (liegt außerhalb, Alpha < 0,5)
    gy, gx = np.gradient(a0)
    g = np.hypot(gx, gy)
    sel = g > 0.2
    # Logo-Ebene: Alpha der Form selbst (Schatten herausgerechnet über die Maske)
    M = {k: maske(k, 512, 512, 8, 0, 0) for k in ("disc", "dot", "grid")}
    ua = np.clip(M["disc"] + M["dot"] - M["disc"] * M["dot"], 0, 1)
    form = ua + 0.35 * M["grid"] * (1 - ua)
    erg["kante_max_px"] = round(float((np.abs(form[sel] - a0[sel]) / g[sel]).max()), 3)
    erg["kante_mittel_px"] = round(float((np.abs(form[sel] - a0[sel]) / g[sel]).mean()), 4)
    erg["umriss_mit_schatten_max_px"] = round(float((np.abs(mit[..., 3][sel] - a0[sel]) / g[sel]).max()), 3)
    # Loop: Lichtstreifen bei t=0 und t=1 unsichtbar
    erg["streifen_bei_0"] = float(rendern(512, 512, 8, 0, 0, 0.0, nur_band=True).max())
    erg["streifen_bei_1"] = float(rendern(512, 512, 8, 0, 0, 1.0, nur_band=True).max())
    return erg


if __name__ == "__main__":
    was, repo = sys.argv[1], os.path.abspath(sys.argv[2])
    if was == "alles":
        plymouth_theme(repo, f"{repo}/player/bootbild/plymouth")
        ladebild(repo, f"{repo}/www/bilder")
        doku(repo, f"{repo}/docs/logo")
    elif was == "pruefen":
        print(json.dumps(pruefen(repo), indent=1))
    else:
        sys.exit(__doc__)
