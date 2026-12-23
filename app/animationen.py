# Animationen der Bausteine im Layout-Designer (seit 0.90) – nach dem Vorbild von PowerPoint: Erscheinen,
# Verschwinden, Betonung. Abgespielt mit der Web Animations API (element.animate) in www/seite.js – ohne Bibliothek.
#
# Datenmodell: Jede Animation steht am Baustein in der Liste „animationen“ als Keyframes plus Parameter:
#   {"typ": "erscheinen" | "verschwinden" | "betonung", "effekt": "<Kennung des Effekts>" oder "eigen",
#    "keyframes": [{"offset": 0, "opacity": 0, "transform": "…"}, …], "dauer_ms": 1000, "verzoegerung_ms": 0,
#    "easing": "ease", "wiederholung": 1}                    # wiederholung: 1 = aus, 2–100 = so oft, 0 = endlos
# Ein Effekt (EFFEKTE) ist nur eine Vorlage: Er füllt die Keyframes und Standardwerte, seine Kennung wird mitgespeichert.
# Gespeichert werden immer die Keyframes selbst – so bleibt später eine Zeitleiste ohne Umbau möglich.
# Bausteine ohne Animation haben keinen Schlüssel „animationen“ (bestehende Layouts bleiben Byte für Byte gleich).
#
# Die Effekte sind eigene Nachbauten nach dem Vorbild von Animate.css (MIT, https://animate.style, Herkunft in THIRD_PARTY_NOTICES.md)
# und den bekannten PowerPoint-Effekten (Wischen, Teilen, Kreis, Hereinfliegen, Schweben). Bevorzugt nur transform und
# opacity (laufen auf der Grafikkarte); Effekte mit filter, clip-path oder 3D-Perspektive heißen „aufwendig“.
import copy, re
from meldung import Meldung

TYPEN = ("erscheinen", "verschwinden", "betonung")
DAUER = (100, 20000)                  # ms
VERZOEGERUNG = (0, 60000)             # ms
WIEDERHOLUNG = (0, 100)               # 0 = endlos (nur Betonung), 1 = einmal
MAX_KEYFRAMES = 30
EASINGS = ("linear", "ease", "ease-in", "ease-out", "ease-in-out")

# ---------- Prüfung der Keyframes: nur diese Eigenschaften, nur harmlose Werte ----------
_Z = r"-?(?:\d+(?:\.\d+)?|\.\d+)"                                   # Zahl
_L = _Z + r"(?:px|%|deg|turn|rad|em|vw|vh)?"                         # Zahl mit Einheit
_TF = ("translate", "translateX", "translateY", "translateZ", "translate3d", "scale", "scaleX", "scaleY", "scaleZ",
       "scale3d", "rotate", "rotateX", "rotateY", "rotateZ", "rotate3d", "skew", "skewX", "skewY", "perspective")
_TRANSFORM = re.compile(r"none|(?:(?:%s)\(\s*%s(?:\s*,\s*%s){0,3}\s*\)\s*){1,8}" % ("|".join(_TF), _L, _L))
_ORIGIN = re.compile(r"(?:(?:left|right|top|bottom|center|%s)\s*){1,3}" % _L)
_FILTER = re.compile(r"none|(?:(?:blur|brightness|contrast|grayscale|saturate|opacity|hue-rotate)\(\s*%s\s*\)\s*){1,4}" % _L)
_CLIP = re.compile(r"none|inset\(\s*%s(?:\s+%s){0,3}\s*\)|circle\(\s*%s\s+at\s+%s\s+%s\s*\)" % (_L, _L, _L, _L, _L))
_EASING = re.compile(r"(?:linear|ease|ease-in|ease-out|ease-in-out)|cubic-bezier\(\s*%s\s*,\s*%s\s*,\s*%s\s*,\s*%s\s*\)|"
                     r"steps\(\s*\d{1,3}\s*(?:,\s*(?:start|end|jump-start|jump-end|jump-none|jump-both))?\s*\)" % (_Z, _Z, _Z, _Z))
# Maske (seit 0.91, Gruppe „Magisch“): nur Verläufe von schwarz (sichtbar) nach transparent – keine Bilder, keine Adressen
_STOP = r"(?:black|transparent)\s+%s%%" % _Z
_MASKE = re.compile(r"none|linear-gradient\(\s*(?:to (?:left|right|top|bottom)|%sdeg)\s*(?:,\s*%s\s*){2,6}\)|"
                    r"radial-gradient\(\s*circle(?: at %s%% %s%%)?\s*(?:,\s*%s\s*){2,6}\)" % (_Z, _STOP, _Z, _Z, _STOP))
_MASKE_GROESSE = re.compile(r"auto|%s%%(?:\s+%s%%)?" % (_Z, _Z))
_MASKE_LAGE = re.compile(r"%s%%\s+%s%%" % (_Z, _Z))
_MASKE_WDH = re.compile(r"no-repeat|repeat")
EIGENSCHAFTEN = {"transform": _TRANSFORM, "transformOrigin": _ORIGIN, "filter": _FILTER, "clipPath": _CLIP,
                 "maskImage": _MASKE, "maskSize": _MASKE_GROESSE, "maskPosition": _MASKE_LAGE, "maskRepeat": _MASKE_WDH}
NEUTRAL = {"opacity": 1, "transform": "none", "filter": "blur(0px)", "clipPath": "inset(0% 0% 0% 0%)"}
MASKE = ("maskImage", "maskSize", "maskPosition", "maskRepeat")     # wie transformOrigin: Wert vom Nachbarn übernehmen


def _easing(w):
    w = str(w or "").strip()
    if len(w) > 120 or not _EASING.fullmatch(w):
        raise Meldung("l_anim_wert", feld="easing", w=w[:40])
    return w


def keyframes_pruefen(kf):
    """Keyframes prüfen und vereinheitlichen: offset 0 … 1 aufsteigend, erster und letzter Keyframe tragen jede benutzte
    Eigenschaft (fehlt sie, gilt der Grundzustand des Bausteins – wie bei CSS)."""
    if not isinstance(kf, list) or not 2 <= len(kf) <= MAX_KEYFRAMES:
        raise Meldung("l_anim_keyframes", n=MAX_KEYFRAMES)
    aus, letzter = [], -1.0
    for i, k in enumerate(kf):
        if not isinstance(k, dict):
            raise Meldung("l_anim_keyframes", n=MAX_KEYFRAMES)
        n = {}
        for feld, w in k.items():
            if feld == "offset":
                try:
                    w = round(float(w), 6)
                except (TypeError, ValueError):
                    raise Meldung("l_anim_wert", feld="offset", w=str(w)[:40]) from None
                if not 0 <= w <= 1 or w < letzter:
                    raise Meldung("l_anim_wert", feld="offset", w=str(w)[:40])
                n["offset"] = letzter = w
            elif feld == "opacity":
                try:
                    w = round(float(w), 4)
                except (TypeError, ValueError):
                    raise Meldung("l_anim_wert", feld="opacity", w=str(w)[:40]) from None
                if not 0 <= w <= 1:
                    raise Meldung("l_anim_wert", feld="opacity", w=str(w)[:40])
                n["opacity"] = w
            elif feld == "easing":
                n["easing"] = _easing(w)
            elif feld in EIGENSCHAFTEN:
                w = re.sub(r"\s+", " ", str(w or "")).strip()
                if len(w) > 300 or not EIGENSCHAFTEN[feld].fullmatch(w):
                    raise Meldung("l_anim_wert", feld=feld, w=w[:40])
                n[feld] = w
            else:
                raise Meldung("l_anim_eigenschaft", feld=str(feld)[:30])
        if "offset" not in n:
            n["offset"] = letzter = round(max(letzter, i / (len(kf) - 1)), 6)
        aus.append(n)
    if aus[0]["offset"] != 0 or aus[-1]["offset"] != 1:
        raise Meldung("l_anim_wert", feld="offset", w=f'{aus[0]["offset"]} … {aus[-1]["offset"]}')
    benutzt = {f for k in aus for f in k if f in NEUTRAL or f == "transformOrigin" or f in MASKE}
    for k in (aus[0], aus[-1]):
        for f in benutzt:
            if f not in k:
                k[f] = next((x[f] for x in aus if f in x), None) if f not in NEUTRAL else NEUTRAL[f]
    return aus


def aufwendig(kf, partikel=None):
    """filter, clip-path, Maske, 3D-Perspektive oder Teilchen: rechnet nicht allein die Grafikkarte."""
    return bool(partikel) or any("filter" in k or "clipPath" in k or "maskImage" in k or "perspective(" in k.get("transform", "")
                                 for k in kf)


# ---------- Teilchen (seit 0.91): optionale Angabe neben den Keyframes, gezeichnet von www/partikel.js ----------
# {"art": "glitzer" | "staub" | "rauch" | "glut", "quelle": "flaeche" | "mitte" | "kante_links" | … , "menge": 10–150}
# quelle kante_<seite>: Teilchen entstehen an der Kante, die von dieser Seite her durch den Baustein wandert. Ihre Lage
# folgt dem Fortschritt t der Animation (0 … 1): Abstand von der Seite = 2·t − 0,5 der Breite bzw. Höhe – passend zu
# einer Maske mit maskSize 300 % und dem Übergang in der Mitte des Verlaufs (so bauen es die magischen Effekte unten).
# Nur beim Verschwinden. Schnee und Feuerwerk gibt es seit 0.95 in partikel.js – nicht als Effekt hier, sondern als
# Schneefall am Layout und als Feuerwerk im Baustein „Saison-Deko“ (siehe layouts.py).
PARTIKEL_ARTEN = ("glitzer", "staub", "rauch", "glut")
PARTIKEL_QUELLEN = ("flaeche", "mitte", "kante_links", "kante_rechts", "kante_oben", "kante_unten")
PARTIKEL_MENGE = (10, 150)

def _ganz(w, feld, lo, hi):
    try:
        w = int(w)
    except (TypeError, ValueError, OverflowError):
        raise Meldung("l_anim_wert", feld=feld, w=str(w)[:40]) from None
    if not lo <= w <= hi:
        raise Meldung("e_bereich", w=w, lo=lo, hi=hi)
    return w


def pruefe_partikel(p, typ):
    if p in (None, {}):
        return None
    if not isinstance(p, dict) or typ != "verschwinden":
        raise Meldung("l_anim_partikel")
    art, quelle = p.get("art"), p.get("quelle", "flaeche")
    if art not in PARTIKEL_ARTEN or quelle not in PARTIKEL_QUELLEN or set(p) - {"art", "quelle", "menge"}:
        raise Meldung("l_anim_partikel")
    aus = {"art": art, "quelle": quelle}
    if "menge" in p:
        aus["menge"] = _ganz(p["menge"], "menge", *PARTIKEL_MENGE)
    return aus


# ---------- Effekte ----------
# (Kennung, Typ, Name deutsch, Name englisch, Keyframes, Dauer ms, Easing, Vorbild)
_E = []


def _k(offset, **w):
    if "origin" in w:
        w["transformOrigin"] = w.pop("origin")
    if "clip" in w:
        w["clipPath"] = w.pop("clip")
    if "e" in w:
        w["easing"] = w.pop("e")
    if "op" in w:
        w["opacity"] = w.pop("op")
    if "t" in w:
        w["transform"] = w.pop("t")
    return dict(offset=offset, **w)


def _eff(kennung, typ, de, en, kf, dauer=1000, easing="ease", vorbild="", gruppe="", partikel=None):
    _E.append((kennung, typ, de, en, kf, dauer, easing, vorbild, gruppe, partikel))


BZ1, BZ2 = "cubic-bezier(0.215, 0.61, 0.355, 1)", "cubic-bezier(0.755, 0.05, 0.855, 0.06)"
RICHTUNG = {"oben": ("von oben", "from top", "nach oben", "upwards"), "unten": ("von unten", "from bottom", "nach unten", "downwards"),
            "links": ("von links", "from left", "nach links", "to the left"), "rechts": ("von rechts", "from right", "nach rechts", "to the right")}
# Verschiebung je Richtung: (x, y) als Vorzeichen
VEKTOR = {"oben": (0, -1), "unten": (0, 1), "links": (-1, 0), "rechts": (1, 0)}


def _tr(x, y):
    return f"translate3d({x}, {y}, 0)"


def _px(r, n):
    vx, vy = VEKTOR[r]
    return _tr(f"{vx * n}px" if vx else "0", f"{vy * n}px" if vy else "0")


def _pz(r, n):
    vx, vy = VEKTOR[r]
    return _tr(f"{vx * n}%" if vx else "0", f"{vy * n}%" if vy else "0")


# --- Erscheinen und Verschwinden: Blenden (Animate.css fadeIn…/fadeOut…) ---
_eff("einblenden", "erscheinen", "Einblenden", "Fade in", [_k(0, op=0), _k(1, op=1)], vorbild="fadeIn")
_eff("ausblenden", "verschwinden", "Ausblenden", "Fade out", [_k(0, op=1), _k(1, op=0)], vorbild="fadeOut")
for r, (von, frm, nach, to) in RICHTUNG.items():
    # fadeInDown kommt von oben: Startpunkt in Richtung r; fadeOutDown geht nach unten
    _eff(f"einblenden_{r}", "erscheinen", f"Einblenden {von}", f"Fade in {frm}", [_k(0, op=0, t=_pz(r, 100)), _k(1, op=1, t="none")],
         vorbild="fadeIn" + {"oben": "Down", "unten": "Up", "links": "Left", "rechts": "Right"}[r])
    _eff(f"einblenden_{r}_weit", "erscheinen", f"Einblenden {von.replace('von ', 'von weit ')}", f"Fade in {frm} (far)",
         [_k(0, op=0, t=_px(r, 2000)), _k(1, op=1, t="none")], vorbild="fadeIn" + {"oben": "Down", "unten": "Up", "links": "Left", "rechts": "Right"}[r] + "Big")
    _eff(f"ausblenden_{r}", "verschwinden", f"Ausblenden {nach}", f"Fade out {to}", [_k(0, op=1, t="none"), _k(1, op=0, t=_pz(r, 100))],
         vorbild="fadeOut" + {"oben": "Up", "unten": "Down", "links": "Left", "rechts": "Right"}[r])
    _eff(f"ausblenden_{r}_weit", "verschwinden", f"Ausblenden weit {nach}", f"Fade out far {to}",
         [_k(0, op=1, t="none"), _k(1, op=0, t=_px(r, 2000))], vorbild="fadeOut" + {"oben": "Up", "unten": "Down", "links": "Left", "rechts": "Right"}[r] + "Big")
for (ry, rx), (de_e, en_e, ani) in {("oben", "links"): ("oben links", "top left", "TopLeft"), ("oben", "rechts"): ("oben rechts", "top right", "TopRight"),
                                    ("unten", "links"): ("unten links", "bottom left", "BottomLeft"),
                                    ("unten", "rechts"): ("unten rechts", "bottom right", "BottomRight")}.items():
    x, y = ("-100%" if rx == "links" else "100%"), ("-100%" if ry == "oben" else "100%")
    _eff(f"einblenden_{ry}_{rx}", "erscheinen", f"Einblenden von {de_e}", f"Fade in from {en_e}",
         [_k(0, op=0, t=_tr(x, y)), _k(1, op=1, t="none")], vorbild="fadeIn" + ani)
    _eff(f"ausblenden_{ry}_{rx}", "verschwinden", f"Ausblenden nach {de_e}", f"Fade out to {en_e}",
         [_k(0, op=1, t="none"), _k(1, op=0, t=_tr(x, y))], vorbild="fadeOut" + ani)

# --- PowerPoint: Schweben (kurzer Weg mit Blenden), Hereinfliegen (vom Bildrand, ohne Blenden) ---
_eff("hineinschweben", "erscheinen", "Hineinschweben", "Float in", [_k(0, op=0, t=_tr(0, "60px")), _k(1, op=1, t="none")],
     dauer=800, easing="ease-out", vorbild="PowerPoint")
_eff("hinausschweben", "verschwinden", "Hinausschweben", "Float out", [_k(0, op=1, t="none"), _k(1, op=0, t=_tr(0, "-60px"))],
     dauer=800, easing="ease-in", vorbild="PowerPoint")
for r, (von, frm, nach, to) in RICHTUNG.items():
    weit = 2000 if r in ("links", "rechts") else 1200
    _eff(f"hereinfliegen_{r}", "erscheinen", f"Hereinfliegen {von}", f"Fly in {frm}", [_k(0, t=_px(r, weit)), _k(1, t="none")],
         dauer=700, easing="ease-out", vorbild="PowerPoint")
    _eff(f"hinausfliegen_{r}", "verschwinden", f"Hinausfliegen {nach}", f"Fly out {to}", [_k(0, t="none"), _k(1, t=_px(r, weit))],
         dauer=700, easing="ease-in", vorbild="PowerPoint")

# --- Hereinschieben (slideIn…/slideOut…: um die eigene Größe, ohne Blenden) ---
for r, (von, frm, nach, to) in RICHTUNG.items():
    _eff(f"hereinschieben_{r}", "erscheinen", f"Hereinschieben {von}", f"Slide in {frm}", [_k(0, t=_pz(r, 100)), _k(1, t="none")],
         vorbild="slideIn" + {"oben": "Down", "unten": "Up", "links": "Left", "rechts": "Right"}[r])
    _eff(f"hinausschieben_{r}", "verschwinden", f"Hinausschieben {nach}", f"Slide out {to}", [_k(0, t="none"), _k(1, t=_pz(r, 100))],
         vorbild="slideOut" + {"oben": "Up", "unten": "Down", "links": "Left", "rechts": "Right"}[r])

# --- Zoomen (zoomIn…/zoomOut…) ---
S3 = lambda s: f"scale3d({s}, {s}, {s})"
_eff("zoomen", "erscheinen", "Zoomen", "Zoom in", [_k(0, op=0, t=S3(0.3)), _k(0.5, op=1), _k(1, op=1, t="none")], vorbild="zoomIn")
_eff("wegzoomen", "verschwinden", "Wegzoomen", "Zoom out", [_k(0, op=1, t="none"), _k(0.5, op=0, t=S3(0.3)), _k(1, op=0, t=S3(0.3))], vorbild="zoomOut")
ZB1, ZB2 = "cubic-bezier(0.55, 0.055, 0.675, 0.19)", "cubic-bezier(0.175, 0.885, 0.32, 1)"
for r, (von, frm, nach, to) in RICHTUNG.items():
    zurueck = {"oben": 60, "unten": 60, "links": 10, "rechts": 10}[r]
    _eff(f"zoomen_{r}", "erscheinen", f"Zoomen {von}", f"Zoom in {frm}",
         [_k(0, op=0, t=f"{S3(0.1)} {_px(r, 1000)}", e=ZB1), _k(0.6, op=1, t=f"{S3(0.475)} {_px(r, -zurueck)}", e=ZB2),
          _k(1, op=1, t="none")], vorbild="zoomIn" + {"oben": "Down", "unten": "Up", "links": "Left", "rechts": "Right"}[r])
    gegen = {"oben": "unten", "unten": "oben", "links": "rechts", "rechts": "links"}[r]
    origin = {"oben": "center bottom", "unten": "center bottom", "links": "left center", "rechts": "right center"}[r]
    _eff(f"wegzoomen_{r}", "verschwinden", f"Wegzoomen {nach}", f"Zoom out {to}",
         [_k(0, op=1, t="none", origin=origin), _k(0.4, op=1, t=f"{S3(0.475)} {_px(gegen, 60 if r in ('oben', 'unten') else 42)}", e=ZB1),
          _k(1, op=0, t=f"{S3(0.1)} {_px(r, 2000)}", e=ZB2, origin=origin)],
         vorbild="zoomOut" + {"oben": "Up", "unten": "Down", "links": "Left", "rechts": "Right"}[r])

# --- Springen (bounceIn…/bounceOut…) ---
_eff("springen", "erscheinen", "Hineinspringen", "Bounce in",
     [_k(0, op=0, t=S3(0.3), e=BZ1), _k(0.2, t=S3(1.1), e=BZ1), _k(0.4, t=S3(0.9), e=BZ1), _k(0.6, op=1, t=S3(1.03), e=BZ1),
      _k(0.8, t=S3(0.97), e=BZ1), _k(1, op=1, t=S3(1))], dauer=750, easing="linear", vorbild="bounceIn")
_eff("wegspringen", "verschwinden", "Wegspringen", "Bounce out",
     [_k(0, op=1, t="none"), _k(0.2, t=S3(0.9)), _k(0.5, op=1, t=S3(1.1)), _k(0.55, op=1, t=S3(1.1)), _k(1, op=0, t=S3(0.3))],
     dauer=750, vorbild="bounceOut")
_SPRUNG_EIN = {   # Richtung: (Startverschiebung, Streckung, Zwischenschritte (px, Streckung))
    "oben": (-3000, "scaleY(3)", [(25, "scaleY(0.9)"), (-10, "scaleY(0.95)"), (5, "scaleY(0.985)")]),
    "unten": (3000, "scaleY(5)", [(-20, "scaleY(0.9)"), (10, "scaleY(0.95)"), (-5, "scaleY(0.985)")]),
    "links": (-3000, "scaleX(3)", [(25, "scaleX(1)"), (-10, "scaleX(0.98)"), (5, "scaleX(0.995)")]),
    "rechts": (3000, "scaleX(3)", [(-25, "scaleX(1)"), (10, "scaleX(0.98)"), (-5, "scaleX(0.995)")])}
for r, (start, streck, schritte) in _SPRUNG_EIN.items():
    von, frm = RICHTUNG[r][0], RICHTUNG[r][1]
    xy = (lambda n: _tr(f"{n}px", 0)) if r in ("links", "rechts") else (lambda n: _tr(0, f"{n}px"))
    kf = [_k(0, op=0, t=f"{xy(start)} {streck}", e=BZ1)]
    for off, (n, s) in zip((0.6, 0.75, 0.9), schritte):
        kf.append(_k(off, **({"op": 1} if off == 0.6 else {}), t=f"{xy(n)} {s}", e=BZ1))
    kf.append(_k(1, op=1, t="none"))
    _eff(f"springen_{r}", "erscheinen", f"Hineinspringen {von}", f"Bounce in {frm}", kf, easing="linear",
         vorbild="bounceIn" + {"oben": "Down", "unten": "Up", "links": "Left", "rechts": "Right"}[r])
for r in RICHTUNG:
    nach, to = RICHTUNG[r][2], RICHTUNG[r][3]
    if r in ("oben", "unten"):
        s = 1 if r == "unten" else -1
        kf = [_k(0, op=1, t="none"), _k(0.2, t=f"{_tr(0, f'{10 * s}px')} scaleY(0.985)"),
              _k(0.4, op=1, t=f"{_tr(0, f'{-20 * s}px')} scaleY(0.9)"), _k(0.45, op=1, t=f"{_tr(0, f'{-20 * s}px')} scaleY(0.9)"),
              _k(1, op=0, t=f"{_tr(0, f'{2000 * s}px')} scaleY(3)")]
    else:
        s = 1 if r == "rechts" else -1
        kf = [_k(0, op=1, t="none"), _k(0.2, op=1, t=f"{_tr(f'{-20 * s}px', 0)} scaleX(0.9)"),
              _k(1, op=0, t=f"{_tr(f'{2000 * s}px', 0)} scaleX(2)")]
    _eff(f"wegspringen_{r}", "verschwinden", f"Wegspringen {nach}", f"Bounce out {to}", kf,
         vorbild="bounceOut" + {"oben": "Up", "unten": "Down", "links": "Left", "rechts": "Right"}[r])

# --- Anfliegen (backIn…/backOut…: verkleinert heran, dann groß) ---
for r in RICHTUNG:
    von, frm, nach, to = RICHTUNG[r]
    weit = 2000 if r in ("links", "rechts") else 1200
    _eff(f"anfliegen_{r}", "erscheinen", f"Anfliegen {von}", f"Back in {frm}",
         [_k(0, op=0.7, t=f"{_px(r, weit)} scale(0.7)"), _k(0.8, op=0.7, t=f"{_tr(0, 0)} scale(0.7)"), _k(1, op=1, t="none")],
         vorbild="backIn" + {"oben": "Down", "unten": "Up", "links": "Left", "rechts": "Right"}[r])
    _eff(f"abfliegen_{r}", "verschwinden", f"Abfliegen {nach}", f"Back out {to}",
         [_k(0, op=1, t="none"), _k(0.2, op=0.7, t=f"{_tr(0, 0)} scale(0.7)"), _k(1, op=0, t=f"{_px(r, 2000 if r in ('links', 'rechts') else 700)} scale(0.7)")],
         vorbild="backOut" + {"oben": "Up", "unten": "Down", "links": "Left", "rechts": "Right"}[r])

# --- Drehen (rotateIn…/rotateOut…) ---
R3 = lambda g: f"rotate3d(0, 0, 1, {g}deg)"
_eff("hineindrehen", "erscheinen", "Hineindrehen", "Rotate in", [_k(0, op=0, t=R3(-200)), _k(1, op=1, t="none")], vorbild="rotateIn")
_eff("hinausdrehen", "verschwinden", "Hinausdrehen", "Rotate out", [_k(0, op=1, t="none"), _k(1, op=0, t=R3(200))], vorbild="rotateOut")
for kenn, de, en, origin, ein, aus, ani in (
        ("links_ab", "links abwärts", "down left", "left bottom", -45, 45, "DownLeft"),
        ("rechts_ab", "rechts abwärts", "down right", "right bottom", 45, -45, "DownRight"),
        ("links_auf", "links aufwärts", "up left", "left bottom", 45, -45, "UpLeft"),
        ("rechts_auf", "rechts aufwärts", "up right", "right bottom", -90, 90, "UpRight")):
    _eff(f"hineindrehen_{kenn}", "erscheinen", f"Hineindrehen {de}", f"Rotate in {en}",
         [_k(0, op=0, t=R3(ein), origin=origin), _k(1, op=1, t="none", origin=origin)], vorbild="rotateIn" + ani)
    _eff(f"hinausdrehen_{kenn}", "verschwinden", f"Hinausdrehen {de}", f"Rotate out {en}",
         [_k(0, op=1, t="none", origin=origin), _k(1, op=0, t=R3(aus), origin=origin)], vorbild="rotateOut" + ani)

# --- Lichtgeschwindigkeit, Kippen (3D), Rollen, Springteufel, Abstürzen ---
for r, s in (("rechts", 1), ("links", -1)):
    von, frm, nach, to = RICHTUNG[r]
    _eff(f"lichtgeschwindigkeit_{r}", "erscheinen", f"Lichtgeschwindigkeit {von}", f"Light speed {frm}",
         [_k(0, op=0, t=f"{_tr(f'{100 * s}%', 0)} skewX({-30 * s}deg)"), _k(0.6, op=1, t=f"skewX({20 * s}deg)"),
          _k(0.8, t=f"skewX({-5 * s}deg)"), _k(1, op=1, t="none")], easing="ease-out", vorbild="lightSpeedIn" + ("Right" if s > 0 else "Left"))
    _eff(f"lichtgeschwindigkeit_raus_{r}", "verschwinden", f"Lichtgeschwindigkeit {nach}", f"Light speed {to}",
         [_k(0, op=1, t="none"), _k(1, op=0, t=f"{_tr(f'{100 * s}%', 0)} skewX({30 * s}deg)")], easing="ease-in",
         vorbild="lightSpeedOut" + ("Right" if s > 0 else "Left"))
P = "perspective(400px)"
for achse, de, en, v, aus_g in (("waagrecht", "waagrechte Achse", "horizontal axis", "1, 0, 0", -20), ("senkrecht", "senkrechte Achse", "vertical axis", "0, 1, 0", -15)):
    rot = lambda g: f"{P} rotate3d({v}, {g}deg)"
    _eff(f"hereinkippen_{achse}", "erscheinen", f"Hereinkippen ({de})", f"Flip in ({en})",
         [_k(0, op=0, t=rot(90), e="ease-in"), _k(0.4, t=rot(-20), e="ease-in"), _k(0.6, op=1, t=rot(10)), _k(0.8, t=rot(-5)),
          _k(1, op=1, t=P)], vorbild="flipIn" + ("X" if achse == "waagrecht" else "Y"))
    _eff(f"wegkippen_{achse}", "verschwinden", f"Wegkippen ({de})", f"Flip out ({en})",
         [_k(0, op=1, t=P), _k(0.3, op=1, t=rot(aus_g)), _k(1, op=0, t=rot(90))], dauer=750,
         vorbild="flipOut" + ("X" if achse == "waagrecht" else "Y"))
_eff("hereinrollen", "erscheinen", "Hereinrollen", "Roll in", [_k(0, op=0, t=f"{_tr('-100%', 0)} {R3(-120)}"), _k(1, op=1, t="none")], vorbild="rollIn")
_eff("hinausrollen", "verschwinden", "Hinausrollen", "Roll out", [_k(0, op=1, t="none"), _k(1, op=0, t=f"{_tr('100%', 0)} {R3(120)}")], vorbild="rollOut")
_eff("springteufel", "erscheinen", "Springteufel", "Jack in the box",
     [_k(0, op=0, t="scale(0.1) rotate(30deg)", origin="center bottom"), _k(0.5, t="rotate(-10deg)"), _k(0.7, t="rotate(3deg)"),
      _k(1, op=1, t="scale(1)", origin="center bottom")], vorbild="jackInTheBox")
_eff("abstuerzen", "verschwinden", "Abstürzen (Scharnier)", "Hinge",
     [_k(0, op=1, t="none", origin="top left", e="ease-in-out"), _k(0.2, t=R3(80), e="ease-in-out"), _k(0.4, op=1, t=R3(60), e="ease-in-out"),
      _k(0.6, t=R3(80), e="ease-in-out"), _k(0.8, op=1, t=R3(60), e="ease-in-out"), _k(1, op=0, t=_tr(0, "700px"), origin="top left")],
     dauer=2000, vorbild="hinge")

# --- PowerPoint: Wischen, Teilen, Kreis (clip-path), Unscharf (filter) – aufwendig ---
WISCH = {"links": "inset(0% 100% 0% 0%)", "rechts": "inset(0% 0% 0% 100%)", "oben": "inset(0% 0% 100% 0%)", "unten": "inset(100% 0% 0% 0%)"}
GANZ = "inset(0% 0% 0% 0%)"
for r in RICHTUNG:
    von, frm, nach, to = RICHTUNG[r]
    gegen = {"links": "rechts", "rechts": "links", "oben": "unten", "unten": "oben"}[r]
    _eff(f"wischen_{r}", "erscheinen", f"Wischen {von}", f"Wipe {frm}", [_k(0, clip=WISCH[r]), _k(1, clip=GANZ)],
         dauer=800, easing="ease-in-out", vorbild="PowerPoint")
    _eff(f"wegwischen_{r}", "verschwinden", f"Wegwischen {nach}", f"Wipe out {to}", [_k(0, clip=GANZ), _k(1, clip=WISCH[gegen])],
         dauer=800, easing="ease-in-out", vorbild="PowerPoint")
for achse, de, en, zu in (("waagrecht", "waagrecht", "horizontal", "inset(50% 0% 50% 0%)"), ("senkrecht", "senkrecht", "vertical", "inset(0% 50% 0% 50%)")):
    _eff(f"teilen_{achse}", "erscheinen", f"Teilen {de}", f"Split {en}", [_k(0, clip=zu), _k(1, clip=GANZ)],
         dauer=800, easing="ease-out", vorbild="PowerPoint")
    _eff(f"teilen_{achse}_zu", "verschwinden", f"Teilen {de} (schließen)", f"Split {en} (close)", [_k(0, clip=GANZ), _k(1, clip=zu)],
         dauer=800, easing="ease-in", vorbild="PowerPoint")
_eff("kreis", "erscheinen", "Kreis", "Circle", [_k(0, clip="circle(0% at 50% 50%)"), _k(1, clip="circle(75% at 50% 50%)")],
     dauer=900, easing="ease-out", vorbild="PowerPoint")
_eff("kreis_zu", "verschwinden", "Kreis (schließen)", "Circle (close)", [_k(0, clip="circle(75% at 50% 50%)"), _k(1, clip="circle(0% at 50% 50%)")],
     dauer=900, easing="ease-in", vorbild="PowerPoint")
_eff("unscharf_einblenden", "erscheinen", "Unscharf einblenden", "Blur in", [_k(0, op=0, filter="blur(20px)"), _k(1, op=1, filter="blur(0px)")],
     dauer=900, easing="ease-out", vorbild="PowerPoint")
_eff("unscharf_ausblenden", "verschwinden", "Unscharf ausblenden", "Blur out", [_k(0, op=1, filter="blur(0px)"), _k(1, op=0, filter="blur(20px)")],
     dauer=900, easing="ease-in", vorbild="PowerPoint")

# --- Betonung (Animate.css „attention seekers“ und PowerPoint) ---
_eff("pulsieren", "betonung", "Pulsieren", "Pulse", [_k(0, t=S3(1)), _k(0.5, t=S3(1.05)), _k(1, t=S3(1))], easing="ease-in-out", vorbild="pulse")
_eff("herzschlag", "betonung", "Herzschlag", "Heartbeat",
     [_k(0, t="scale(1)"), _k(0.14, t="scale(1.3)"), _k(0.28, t="scale(1)"), _k(0.42, t="scale(1.3)"), _k(0.7, t="scale(1)"), _k(1, t="scale(1)")],
     dauer=1300, easing="ease-in-out", vorbild="heartBeat")
_eff("blinken", "betonung", "Blinken", "Flash",
     [_k(0, op=1), _k(0.25, op=0), _k(0.5, op=1), _k(0.75, op=0), _k(1, op=1)], vorbild="flash")
_eff("huepfen", "betonung", "Hüpfen", "Bounce",
     [_k(0, t=_tr(0, 0), e=BZ1, origin="center bottom"), _k(0.2, t=_tr(0, 0), e=BZ1), _k(0.4, t=f"{_tr(0, '-30px')} scaleY(1.1)", e=BZ2),
      _k(0.43, t=f"{_tr(0, '-30px')} scaleY(1.1)", e=BZ2), _k(0.53, t=_tr(0, 0), e=BZ1), _k(0.7, t=f"{_tr(0, '-15px')} scaleY(1.05)", e=BZ2),
      _k(0.8, t=f"{_tr(0, 0)} scaleY(0.95)", e=BZ1), _k(0.9, t=f"{_tr(0, '-4px')} scaleY(1.02)"), _k(1, t=_tr(0, 0), origin="center bottom")],
     easing="linear", vorbild="bounce")
_eff("gummiband", "betonung", "Gummiband", "Rubber band",
     [_k(0, t="scale3d(1, 1, 1)"), _k(0.3, t="scale3d(1.25, 0.75, 1)"), _k(0.4, t="scale3d(0.75, 1.25, 1)"), _k(0.5, t="scale3d(1.15, 0.85, 1)"),
      _k(0.65, t="scale3d(0.95, 1.05, 1)"), _k(0.75, t="scale3d(1.05, 0.95, 1)"), _k(1, t="scale3d(1, 1, 1)")], vorbild="rubberBand")
for achse, de, en, fn in (("", "Schütteln", "Shake", "X"), ("_senkrecht", "Schütteln senkrecht", "Shake vertically", "Y")):
    xy = (lambda n: _tr(f"{n}px", 0)) if fn == "X" else (lambda n: _tr(0, f"{n}px"))
    _eff(f"schuetteln{achse}", "betonung", de, en, [_k(0, t=xy(0))] + [_k(i / 10, t=xy(-10 if i % 2 else 10)) for i in range(1, 10)] + [_k(1, t=xy(0))],
         vorbild="shake" + fn)
_eff("kopfschuetteln", "betonung", "Kopfschütteln", "Head shake",
     [_k(0, t="translateX(0px)"), _k(0.065, t="translateX(-6px) rotateY(-9deg)"), _k(0.185, t="translateX(5px) rotateY(7deg)"),
      _k(0.315, t="translateX(-3px) rotateY(-5deg)"), _k(0.435, t="translateX(2px) rotateY(3deg)"), _k(0.5, t="translateX(0px)"),
      _k(1, t="translateX(0px)")], easing="ease-in-out", vorbild="headShake")
_eff("schaukeln", "betonung", "Schaukeln", "Swing",
     [_k(0, t=R3(0), origin="top center"), _k(0.2, t=R3(15)), _k(0.4, t=R3(-10)), _k(0.6, t=R3(5)), _k(0.8, t=R3(-5)),
      _k(1, t=R3(0), origin="top center")], vorbild="swing")
_eff("tada", "betonung", "Tada", "Tada",
     [_k(0, t=S3(1))] + [_k(0.1, t=f"{S3(0.9)} {R3(-3)}"), _k(0.2, t=f"{S3(0.9)} {R3(-3)}")]
     + [_k(i / 10, t=f"{S3(1.1)} {R3(3 if i % 2 else -3)}") for i in range(3, 10)] + [_k(1, t=S3(1))], vorbild="tada")
_eff("wackeln", "betonung", "Wackeln", "Wobble",
     [_k(0, t="none"), _k(0.15, t=f"{_tr('-25%', 0)} {R3(-5)}"), _k(0.3, t=f"{_tr('20%', 0)} {R3(3)}"), _k(0.45, t=f"{_tr('-15%', 0)} {R3(-3)}"),
      _k(0.6, t=f"{_tr('10%', 0)} {R3(2)}"), _k(0.75, t=f"{_tr('-5%', 0)} {R3(-1)}"), _k(1, t="none")], vorbild="wobble")
_eff("wabbeln", "betonung", "Wabbeln", "Jello",
     [_k(0, t="none", origin="center"), _k(0.111, t="none")]
     + [_k(round(0.222 + i * 0.111, 3), t=f"skewX({w}deg) skewY({w}deg)") for i, w in enumerate((-12.5, 6.25, -3.125, 1.5625, -0.78125, 0.390625, -0.1953125))]
     + [_k(1, t="none", origin="center")], vorbild="jello")
_eff("ueberschlag", "betonung", "Überschlag", "Flip",
     [_k(0, t=f"{P} {S3(1)} {_tr(0, 0)} rotate3d(0, 1, 0, -360deg)", e="ease-out"),
      _k(0.4, t=f"{P} {S3(1)} translate3d(0, 0, 150px) rotate3d(0, 1, 0, -190deg)", e="ease-out"),
      _k(0.5, t=f"{P} {S3(1)} translate3d(0, 0, 150px) rotate3d(0, 1, 0, -170deg)", e="ease-in"),
      _k(0.8, t=f"{P} {S3(0.95)} {_tr(0, 0)} rotate3d(0, 1, 0, 0deg)", e="ease-in"),
      _k(1, t=f"{P} {S3(1)} {_tr(0, 0)} rotate3d(0, 1, 0, 0deg)")], easing="linear", vorbild="flip")
_eff("drehen", "betonung", "Drehen", "Spin", [_k(0, t="rotate(0deg)"), _k(1, t="rotate(360deg)")], dauer=1500, easing="ease-in-out", vorbild="PowerPoint")
_eff("vergroessern", "betonung", "Vergrößern und zurück", "Grow and shrink",
     [_k(0, t="scale(1)"), _k(0.5, t="scale(1.2)"), _k(1, t="scale(1)")], dauer=1200, easing="ease-in-out", vorbild="PowerPoint")
_eff("transparenz", "betonung", "Transparenz", "Transparency", [_k(0, op=1), _k(0.5, op=0.35), _k(1, op=1)],
     dauer=1500, easing="ease-in-out", vorbild="PowerPoint")

# --- Magisch (seit 0.91, nur Verschwinden): CSS-Maske plus Teilchen aus www/partikel.js an der Kante. Das Element wird
# nicht abfotografiert. Die Maske braucht Chromium ≥ 120 – ältere Browser ignorieren sie, die Deckkraft blendet trotzdem aus.
RUND = "radial-gradient(circle at 50% 50%, black 0%, black 45%, transparent 70%)"
_eff("verzaubern", "verschwinden", "Verzaubern", "Enchant",
     [_k(0, op=1, t="none", maskImage=RUND, maskSize="300% 300%", maskPosition="50% 50%", maskRepeat="no-repeat"),
      _k(0.7, op=1, t="scale(0.6) rotate(8deg)", maskSize="120% 120%"),
      _k(1, op=0, t="scale(0.1) rotate(20deg)", maskSize="0% 0%")],
     dauer=1400, easing="ease-in", vorbild="eigen", gruppe="magisch", partikel={"art": "glitzer", "quelle": "flaeche", "menge": 90})
_eff("zu_staub", "verschwinden", "Zu Staub zerfallen", "Turn to dust",
     [_k(0, op=1, maskImage="linear-gradient(to right, transparent 0%, transparent 46%, black 54%, black 100%)",
         maskSize="300% 100%", maskPosition="100% 0%", maskRepeat="no-repeat"),
      _k(0.9, op=1), _k(1, op=0, maskPosition="0% 0%")],
     dauer=2200, easing="linear", vorbild="eigen", gruppe="magisch", partikel={"art": "staub", "quelle": "kante_links", "menge": 120})
_eff("rauchwolke", "verschwinden", "Rauchwolke", "Puff of smoke",
     [_k(0, op=1, t="none", maskImage=RUND, maskSize="300% 300%", maskPosition="50% 50%", maskRepeat="no-repeat"),
      _k(0.25, op=1, t="scale(1.08)"),
      _k(1, op=0, t="scale(1.2)", maskSize="60% 60%")],
     dauer=900, easing="ease-out", vorbild="eigen", gruppe="magisch", partikel={"art": "rauch", "quelle": "mitte", "menge": 25})
_eff("verbrennen", "verschwinden", "Verbrennen", "Burn away",
     [_k(0, op=1, maskImage="linear-gradient(to top, transparent 0%, transparent 49%, black 51%, black 100%)",
         maskSize="100% 300%", maskPosition="0% 0%", maskRepeat="no-repeat"),
      _k(0.9, op=1), _k(1, op=0, maskPosition="0% 100%")],
     dauer=2600, easing="linear", vorbild="eigen", gruppe="magisch", partikel={"art": "glut", "quelle": "kante_unten", "menge": 110})
GRUPPEN = ("magisch",)                   # Namen der Gruppen in der Verwaltung (animation.js, ANIM_TEXTE.gruppen)

# Die 8 gängigsten je Art – erste Ansicht im Designer (Kacheln), in dieser Reihenfolge
STANDARD = {
    "erscheinen": ["einblenden", "hineinschweben", "hereinfliegen_links", "hereinfliegen_unten", "wischen_links", "teilen_senkrecht", "zoomen", "springen"],
    "verschwinden": ["ausblenden", "hinausschweben", "hinausfliegen_links", "hinausfliegen_unten", "wegwischen_rechts", "teilen_senkrecht_zu", "wegzoomen", "wegspringen"],
    "betonung": ["pulsieren", "herzschlag", "blinken", "wackeln", "schuetteln", "tada", "huepfen", "drehen"],
}

EFFEKTE = {}
for _kenn, _typ, _de, _en, _kf, _dauer, _ez, _vorbild, _gruppe, _pt in _E:
    assert _kenn not in EFFEKTE, _kenn
    _kf = keyframes_pruefen(_kf)
    EFFEKTE[_kenn] = {"id": _kenn, "typ": _typ, "name": _de, "name_en": _en, "keyframes": _kf, "dauer_ms": _dauer,
                      "easing": _ez, "aufwendig": aufwendig(_kf, _pt), "vorbild": _vorbild, "gruppe": _gruppe}
    if _pt:                                   # nur Effekte mit Teilchen haben den Schlüssel
        EFFEKTE[_kenn]["partikel"] = pruefe_partikel(_pt, _typ)
del _E

# ---------- Leistung je Effekt (Abschnitt „Leistungshinweise“ im Auftrag) ----------
# Messwerte je Gerät: "pi3", "pi4" (fps auf der TV-Seite im Direktmodus, Full HD, ohne und mit laufendem Video) und
# "stream" (Serverlast: CPU je Kette in %, ohne und mit Video, gegen dieselbe Seite ohne Animation). Fehlt ein Gerät,
# gilt der Effekt dort als „noch nicht gemessen“ – dann gibt es keinen Hinweis. Werte trägt werkzeug/animationen_messen.py ein.
# Stream: Jede dauernd laufende Animation kostet in der Kette spürbar CPU (gemessen +8 … +98 Prozentpunkte eines Kerns,
# Median +47) – ein Hinweis an jedem Effekt sagte nichts. Entscheidung 2026-12-09: Hinweis am Effekt nur, wo er deutlich
# über allen anderen liegt (ohne Video, ab GRENZE_CPU_MEHR – Kreis und Kreis schließen ~+97, seit 0.91 die vier Effekte von
# „Magisch“ (Maske und Teilchen); nächster +80); für
# dauerhafte Last zeigt der Designer bei „endlos“ einen eigenen Hinweis. Mit Video schwankt die Grundlast zu stark.
GRENZE_FPS = 22                    # darunter ruckelt es
GRENZE_CPU_MEHR = 90.0             # Prozentpunkte CPU je Kette (ohne Video) mehr als ohne Animation = „erhöhte Serverlast“
GERAETE = ("pi3", "pi4", "stream")
from animationen_messung import MESSUNG   # noqa: E402  {effekt: {"stream": {"cpu_mehr", "cpu_mehr_video", "fps", "fps_video"}}}


def hinweise(kennung):
    """Hinweise für den Designer: [{"code": "pi3_ruckelt"}, {"code": "stream_last"}] – nur bei gemessenen Werten."""
    m, aus = MESSUNG.get(kennung) or {}, []
    for g in ("pi3", "pi4"):
        w = m.get(g)
        if w and min(w.get("fps", 99), w.get("fps_video", 99)) < GRENZE_FPS:
            aus.append({"code": f"{g}_ruckelt"})
    w = m.get("stream")
    if w and (w.get("cpu_mehr", 0) >= GRENZE_CPU_MEHR or min(w.get("fps", 99), w.get("fps_video", 99)) < GRENZE_FPS):
        aus.append({"code": "stream_last"})
    return aus


def liste():
    """Alle Effekte für Designer, API und MCP – mit Messstand je Gerät (gemessen / noch nicht gemessen) und Hinweisen."""
    return [dict(copy.deepcopy(e), standard=e["id"] in STANDARD[e["typ"]],
                 gemessen={g: g in (MESSUNG.get(e["id"]) or {}) for g in GERAETE}, messung=copy.deepcopy(MESSUNG.get(e["id"]) or {}),
                 hinweise=hinweise(e["id"])) for e in EFFEKTE.values()]


# ---------- Animationen eines Bausteins prüfen ----------


def pruefe_animation(a):
    """Eine Animation prüfen. Mit bekannter Effekt-Kennung und ohne Keyframes füllt der Effekt Keyframes, Dauer und Easing;
    mitgeschickte Keyframes werden geprüft und behalten (auch mit „eigen“ – für eine spätere Zeitleiste)."""
    if not isinstance(a, dict):
        raise Meldung("l_anim_typ", w="?")
    typ = a.get("typ")
    if typ not in TYPEN:
        raise Meldung("l_anim_typ", w=str(typ)[:30])
    effekt = str(a.get("effekt") or "").strip()
    vorlage = EFFEKTE.get(effekt)
    if not vorlage and effekt != "eigen":
        raise Meldung("l_anim_effekt", w=effekt[:40])
    if vorlage and vorlage["typ"] != typ:
        raise Meldung("l_anim_falsch", w=effekt, typ=vorlage["typ"])
    kf = a.get("keyframes")
    if kf in (None, []):
        if not vorlage:
            raise Meldung("l_anim_keyframes", n=MAX_KEYFRAMES)
        kf = copy.deepcopy(vorlage["keyframes"])
    else:
        kf = keyframes_pruefen(kf)
    std = vorlage or {"dauer_ms": 1000, "easing": "ease"}
    w = _ganz(a.get("wiederholung", 1), "wiederholung", *WIEDERHOLUNG)
    if w == 0 and typ != "betonung":
        raise Meldung("l_anim_endlos")
    aus = {"typ": typ, "effekt": effekt, "keyframes": kf,
           "dauer_ms": _ganz(a.get("dauer_ms", std["dauer_ms"]), "dauer_ms", *DAUER),
           "verzoegerung_ms": _ganz(a.get("verzoegerung_ms", 0), "verzoegerung_ms", *VERZOEGERUNG),
           "easing": _easing(a.get("easing") or std["easing"]), "wiederholung": w}
    # Teilchen (seit 0.91): mitgeschickt oder vom Effekt; ohne Teilchen fehlt der Schlüssel (alte Layouts bleiben gleich)
    pt = pruefe_partikel(a["partikel"], typ) if "partikel" in a else copy.deepcopy((vorlage or {}).get("partikel"))
    if pt:
        aus["partikel"] = pt
    return aus


def pruefe_liste(roh):
    """Liste der Animationen eines Bausteins (je Art höchstens eine). Fehler -> Meldung."""
    if roh in (None, []):
        return []
    if not isinstance(roh, list):
        raise Meldung("l_anim_typ", w="?")
    aus, arten = [], set()
    for a in roh[:len(TYPEN)]:
        n = pruefe_animation(a)
        if n["typ"] in arten:
            raise Meldung("l_anim_doppelt", typ=n["typ"])
        arten.add(n["typ"])
        aus.append(n)
    if len(roh) > len(TYPEN):
        raise Meldung("l_anim_doppelt", typ=str(roh[len(TYPEN)].get("typ") if isinstance(roh[len(TYPEN)], dict) else "?")[:30])
    return sorted(aus, key=lambda x: TYPEN.index(x["typ"]))


def import_liste(roh, name):
    """Fehlertolerant (Import, KI): ungültige Animationen weglassen und je einen Hinweis melden."""
    if not isinstance(roh, list):
        return ([], [Meldung("l_imp_animation", b=name, d="?")]) if roh not in (None, {}) else ([], [])
    aus, hinweise_, arten = [], [], set()
    if len(roh) > len(TYPEN):                          # je Art höchstens eine: der Rest wäre nur ein Hinweis je Eintrag
        hinweise_.append(Meldung("l_imp_animation", b=name, d=f"+{len(roh) - len(TYPEN)}"))
    for a in roh[:len(TYPEN)]:
        try:
            n = pruefe_animation(a)
        except (Meldung, ValueError, TypeError) as f:
            hinweise_.append(Meldung("l_imp_animation", b=name, d=str(f)[:120]))
            continue
        if n["typ"] in arten:
            hinweise_.append(Meldung("l_imp_animation", b=name, d=n["typ"]))
            continue
        arten.add(n["typ"])
        aus.append(n)
    return sorted(aus, key=lambda x: TYPEN.index(x["typ"])), hinweise_


def format_text():
    """Abschnitt für die Formatbeschreibung (Englisch, für Menschen und KI)."""
    z = ["## Animations (since 0.90)", "",
         "Every element may have `animationen`: a list with at most one entry per kind – `erscheinen` (entrance: plays when the "
         "element appears – layout start, condition or period becomes true), `verschwinden` (exit: plays before the element "
         "is hidden) and `betonung` (emphasis: plays after the entrance). Usually set only the effect id; its keyframes are filled in:",
         "", "```json", '"animationen": [{"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": 800, "verzoegerung_ms": 0},',
         '                {"typ": "betonung", "effekt": "pulsieren", "wiederholung": 0}]', "```", "",
         "| Field | Meaning | Default |", "|---|---|---|",
         "| `typ` | `erscheinen`, `verschwinden` or `betonung` | – |",
         "| `effekt` | effect id (see below; must match the kind) or `eigen` with own `keyframes` | – |",
         f"| `dauer_ms` | duration {DAUER[0]}–{DAUER[1]} ms | effect default |",
         f"| `verzoegerung_ms` | delay {VERZOEGERUNG[0]}–{VERZOEGERUNG[1]} ms | 0 |",
         "| `easing` | " + ", ".join(f"`{x}`" for x in EASINGS) + ", `cubic-bezier(a, b, c, d)` or `steps(n)` | effect default |",
         "| `wiederholung` | 1 = once, 2–100 = so many times, 0 = endless (only `betonung`) | 1 |",
         "| `keyframes` | Web Animations keyframes, filled from the effect; own ones only with `transform`, `opacity`, "
         "`transformOrigin`, `filter`, `clipPath`, `maskImage` (black/transparent gradients only), `maskSize`, `maskPosition`, "
         "`maskRepeat`, `offset`, `easing` | from the effect |",
         "| `partikel` | since 0.91, only `verschwinden`: particles drawn at the element – `{\"art\": \"glitzer|staub|rauch|glut\", "
         "\"quelle\": \"flaeche|mitte|kante_links|kante_rechts|kante_oben|kante_unten\", \"menge\": 10–150}` | from the effect |", "",
         "Effects marked *demanding* use filter, clip-path, mask, particles or 3D and need more power on small players. "
         "The group *magical* (`verzaubern`, `zu_staub`, `rauchwolke`, `verbrennen`) hides the element with a mask and particles; "
         "with reduced motion it is a plain fade.", ""]
    for typ in TYPEN:
        z.append(f"**{typ}:** " + ", ".join(f"`{e['id']}`" + (" *(demanding)*" if e["aufwendig"] else "")
                                           for e in EFFEKTE.values() if e["typ"] == typ))
        z.append("")
    return "\n".join(z)
