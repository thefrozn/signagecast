# SignageCast – Clips des Bausteins „Stimmung“ (seit 0.91): Lagerfeuer, Kamin, Feuerschale, Kerzen; seit 0.93 drei weitere
# Feuer, Wasser, Natur und Himmel, dazu je Variante die Qualität „Standard“ (1080p, H.264) oder – wo das Original 4K hat –
# „Hoch“ (3840 × 2160, H.265, Datei <variante>-hoch.mp4).
# Die Videos liegen NICHT im Repo und nicht im Paket. Sie stehen als eigene Release-Assets (Vorabversionen „stimmung-1“ für
# die vier Feuer aus 0.91 und „stimmung-2“ für alles Neue, nie „latest“ – so sehen Update-Prüfung und Player-Images sie nicht)
# auf GitHub. Der Dienst lädt einen Clip beim ersten Gebrauch im Hintergrund, vergleicht die SHA-256 unten (Teil des
# signierten Pakets) und legt ihn erst dann ab. Bis dahin – und ohne Internet – zeigt die TV-Seite das ruhige Standbild aus
# www/bilder/stimmung/. Gebaut mit werkzeug/stimmung_clips.sh; Quelle und Lizenz je Clip in docs/LIZENZEN-STIMMUNG.md und
# THIRD_PARTY_NOTICES.md. Nur Python-Standardbibliothek.
import hashlib, os, re, threading, time, urllib.request

DATEN = os.environ.get("SC_DATEN", "/var/lib/signagecast")
ORDNER = os.path.join(DATEN, "stimmung")
QUELLE = "https://github.com/thefrozn/signagecast/releases/download/stimmung-1"
QUELLE2 = "https://github.com/thefrozn/signagecast/releases/download/stimmung-2"   # seit 0.93
# Gruppen der Kachelauswahl (seit 0.93), in dieser Reihenfolge; Funken gibt es nur bei Feuer
GRUPPEN = (("feuer", ("kamin", "lagerfeuer", "feuerschale", "kerzen", "feuerstelle", "feuerrost", "feuerring")),
           ("wasser", ("bachlauf", "regen", "brandung", "aquarium")),
           ("natur", ("wiese", "schneefall")),
           ("himmel", ("wolken", "polarlichter")))
VARIANTEN = tuple(v for _, vs in GRUPPEN for v in vs)
FEUER = GRUPPEN[0][1]
QUALITAETEN = ("standard", "hoch")
# Datei -> Summe, Größe und Asset (1 = stimmung-1, unverändert seit 0.91; 2 = stimmung-2)
CLIPS = {
    "lagerfeuer": {"sha256": "5c0e646f2345a3695bd87475b9329db1380d834dee58d8b89c1c4e32e6b1717a", "bytes": 9446417, "asset": 1},
    "kamin": {"sha256": "f8f21c792a8c3e6cd0c78bd1b395cc2f5406d377de58398ce803464c20c38339", "bytes": 9563016, "asset": 1},
    "feuerschale": {"sha256": "c31b96a6053912edc7e2394063a01fcc731b3066f62bb6ea249dcb0b77375c57", "bytes": 8541723, "asset": 1},
    "kerzen": {"sha256": "6cd797c410ca68bfe9625a979f3c1fdc7d235012b0179d8d278bf0995634e717", "bytes": 1648541, "asset": 1},
    "feuerstelle": {"sha256": "0cdd2f07cb99a934a09c8c62b5d0fb30c418dffc6401760d9ec85a067eb9d645", "bytes": 7862200, "asset": 2},
    "feuerrost": {"sha256": "e445cd8ca536badb051a73d060c0123f4179f8263120815cae64fdc69fa4b99e", "bytes": 10755667, "asset": 2},
    "feuerring": {"sha256": "91b9478ac0cd2e11d2148daad3795f26b6f4a9b5173c7946fac103ac16959219", "bytes": 10997189, "asset": 2},
    "bachlauf": {"sha256": "e30d2cefd20861e322cc362725d26ca9e50e20a000e10b08f21ce3fd5f241654", "bytes": 10675049, "asset": 2},
    "regen": {"sha256": "457025a46167bd81ab91b02b5831c858f6aa5a988c4166e7f994eac74750071e", "bytes": 7415131, "asset": 2},
    "brandung": {"sha256": "31c1c3554c0c88781909f9ffa64d00ade390619c5f94a136f2a72892d231a4c2", "bytes": 10789604, "asset": 2},
    "aquarium": {"sha256": "7a40a17d653d29542e8d46dd15f8373b21db978a425c4d59ce5e99a3586f78af", "bytes": 11001899, "asset": 2},
    "wiese": {"sha256": "3dacd8add852a48aecb27ce4cbfa4350075263893161b25909fd606af8804d5e", "bytes": 11045279, "asset": 2},
    "schneefall": {"sha256": "7b40fd186d0bc28d65e1c1189420d0e003d36f3ddf1fc312360fe4b988cad514", "bytes": 11048469, "asset": 2},
    "wolken": {"sha256": "50cad0642302938b995f9302c8851e02eff636c9f5c9686207c681e6267f0b9a", "bytes": 2523568, "asset": 2},
    "polarlichter": {"sha256": "f2120e994b064710e68a7dcf5074a045f89cd38dafde54eb76bf3887fc50c56d", "bytes": 8822488, "asset": 2},
    "kamin-hoch": {"sha256": "939b6591061be8f441dd768cf7cdac0fd2a39e3eba61d4ec2be803f9b5805e2f", "bytes": 23194062, "asset": 2},
    "kerzen-hoch": {"sha256": "18d5397d5008a7dd4dfea4502369df433273f234e3268584f09bba4573812adb", "bytes": 1612046, "asset": 2},
    "feuerstelle-hoch": {"sha256": "dcf68b030a770380678e786ea333e2260590d67a515d77bace8789c2505186ab", "bytes": 15993641, "asset": 2},
    "feuerrost-hoch": {"sha256": "577a26f1883aaf9edf2482ac3b602b310f1036f7f9a262a0fbf76574a348244b", "bytes": 22348978, "asset": 2},
    "feuerring-hoch": {"sha256": "f35d8456a44196debfd21f94aa9ad17271c9b39ccea75da196fbd41cc8ef045d", "bytes": 26941397, "asset": 2},
    "bachlauf-hoch": {"sha256": "7c74da0b64de37d30d8e580f0c334558ef546f3c54c5907a5fb3a0bf204cff0d", "bytes": 26945804, "asset": 2},
    "regen-hoch": {"sha256": "54af4edeb9293036756c418d6758e8b3fc23ee56438140352608f6bb45aaf50f", "bytes": 13143497, "asset": 2},
    "brandung-hoch": {"sha256": "d601bb362d26d41686f451be751a0b7aaef7bb85a139f5e356166caf8c698832", "bytes": 26904548, "asset": 2},
    "aquarium-hoch": {"sha256": "e1abcc2b71285008dbb76d62dde4a1269ecbb2d1afa4d18aee7e204200d3e162", "bytes": 26948915, "asset": 2},
    "wiese-hoch": {"sha256": "f231556748ecb8705c1fe6c57cf7fae4fa0f4445ceaffab07bc24df6967c5c3d", "bytes": 26953526, "asset": 2},
    "schneefall-hoch": {"sha256": "bfc6a3229e0a6e9d6fb3aefef95e06145403412eac5e67805c3a3004199377b8", "bytes": 23936089, "asset": 2},
    "wolken-hoch": {"sha256": "ab13701eda6e14e8233be0e8d097f034f92028b19c6b25efab1afddafb764500", "bytes": 2540940, "asset": 2},
    "polarlichter-hoch": {"sha256": "e1d8b684b52deab639643b3dccd4cb408c7f90c854be013924c210f405e33023", "bytes": 12785194, "asset": 2},
}
HOCH = tuple(v for v in VARIANTEN if v + "-hoch" in CLIPS)        # Varianten mit 4K-Fassung (lagerfeuer, feuerschale: keine)
PFAD = re.compile(r"/stimmung/(" + "|".join(sorted(CLIPS, key=len, reverse=True)) + r")\.mp4")
NEU_VERSUCH_S = 600                        # nach einem Fehler (kein Internet) frühestens wieder nach 10 Minuten
_sperre = threading.Lock()
_laeuft, _fehler, _geprueft = set(), {}, {}   # Variante -> Fehlertext/Zeit; geprüft: (mtime, Größe) der geprüften Datei


def datei(v):
    return os.path.join(ORDNER, v + ".mp4")


def clip(variante, qualitaet="standard"):
    """Name der Datei (ohne .mp4) für Variante und Qualität: „Hoch“ nur, wo es die 4K-Fassung gibt – sonst ist die Wahl
    ungültig (layouts.py lässt sie nicht zu), nie ein stilles Umschalten auf eine andere Datei."""
    return variante + "-hoch" if qualitaet == "hoch" else variante


def clip_von(e):
    """Datei eines Bausteins „Stimmung“ (Optionen wie gespeichert; fehlt qualitaet, gilt Standard)."""
    o = e.get("optionen") or {}
    return clip(o.get("variante"), o.get("qualitaet"))


def vorhanden(v):
    """Liegt die Variante geprüft im Ordner? Die Summe wird einmal je Datei-Stand gerechnet (danach gemerkt)."""
    if v not in CLIPS:
        return False
    try:
        st = os.stat(datei(v))
    except OSError:
        return False
    marke = (st.st_mtime_ns, st.st_size)
    if _geprueft.get(v) == marke:
        return True
    if st.st_size != CLIPS[v]["bytes"] or _summe(datei(v)) != CLIPS[v]["sha256"]:
        try:
            os.remove(datei(v))                # verändert oder kaputt: weg damit, wird neu geladen
        except OSError:
            pass
        return False
    _geprueft[v] = marke
    return True


def _summe(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for teil in iter(lambda: f.read(1 << 20), b""):
            h.update(teil)
    return h.hexdigest()


def _holen(v, oeffnen=urllib.request.urlopen):
    """Eine Variante laden: erst in eine .teil-Datei, Größe und Summe prüfen, dann an ihren Platz."""
    c = CLIPS[v]
    os.makedirs(ORDNER, exist_ok=True)
    tmp, h, n = datei(v) + ".teil", hashlib.sha256(), 0
    try:
        with oeffnen(urllib.request.Request(f"{QUELLE if c.get('asset', 1) == 1 else QUELLE2}/{v}.mp4", headers={"User-Agent": "SignageCast"}), timeout=60) as a, \
                open(tmp, "wb") as f:
            for block in iter(lambda: a.read(1 << 20), b""):
                n += len(block)
                if n > c["bytes"]:
                    raise RuntimeError("zu groß")
                h.update(block)
                f.write(block)
        if n != c["bytes"] or h.hexdigest() != c["sha256"]:
            raise RuntimeError("Prüfsumme falsch")
        os.replace(tmp, datei(v))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def anstossen(v, oeffnen=urllib.request.urlopen, warten=False):
    """Fehlt die Variante, im Hintergrund laden (höchstens ein Ladevorgang je Variante; nach Fehler Pause)."""
    if v not in CLIPS or vorhanden(v):
        return
    with _sperre:
        f = _fehler.get(v)
        if v in _laeuft or (f and time.time() - f[1] < NEU_VERSUCH_S):
            return
        _laeuft.add(v)

    def lauf():
        try:
            _holen(v, oeffnen)
            _fehler.pop(v, None)
        except Exception as x:
            _fehler[v] = (str(x)[:120], time.time())
        finally:
            with _sperre:
                _laeuft.discard(v)
    t = threading.Thread(target=lauf, daemon=True, name="stimmung-" + v)
    t.start()
    if warten:
        t.join()


def benutzt(layouts):
    """Clips (Variante, bei „Hoch“ mit -hoch), die in diesen Layouts vorkommen (sortiert) – nur die gewählte Stufe."""
    return sorted({clip_von(e) for l in layouts for e in l.get("elemente", [])
                   if e.get("typ") == "stimmung" and clip_von(e) in CLIPS})


def hoch_benutzt(layouts):
    """Kommt in diesen Layouts ein Baustein „Stimmung“ mit Qualität „Hoch“ vor? (für die Hinweise am Gerät)"""
    return any(c.endswith("-hoch") for c in benutzt(layouts))


def zustand(layouts=()):
    """Je Clip (Datei): geladen / lädt / Fehler, dazu ob er benutzt wird."""
    b = set(benutzt(layouts))
    return {v: {"geladen": vorhanden(v), "laedt": v in _laeuft, "fehler": (_fehler.get(v) or ("",))[0], "benutzt": v in b,
                "bytes": CLIPS[v]["bytes"]} for v in CLIPS}


# ---------- Was die Geräte melden (seit 0.93) ----------
# Die TV-Seite hängt an daten.json h265=1|0 (kann der Browser 4K/H.265 abspielen – Medienfähigkeiten) und sti_fehler=<Clip,…>
# (Clips, die sie trotz vorhandener Datei nicht abspielen konnte; sie zeigt dann das Standbild). Gemerkt nur im Speicher,
# je Gerät (Direktmodus, über den Zugang in webhook.py) bzw. „kette:<Kanal>“ (Stream: der Browser des Servers rechnet).
# Daraus werden nur Hinweise – die Wahl des Nutzers ändert sich nie von selbst.
FEHLER_GILT_S = 600
_gemeldet = {}


def melden(wer, h265="", fehler=""):
    if wer not in _gemeldet and len(_gemeldet) >= 1000:
        return
    alt = _gemeldet.get(wer) or {}
    _gemeldet[wer] = {"h265": {"1": True, "0": False}.get(str(h265), alt.get("h265")),
                      "fehler": sorted({c for c in str(fehler)[:600].split(",") if c in CLIPS}), "zeit": time.time()}


def gemeldet(wer):
    """{"h265": True/False/None (unbekannt), "fehler": [Clips]} – Fehler nur, solange das Gerät sie noch meldet."""
    m = _gemeldet.get(wer) or {}
    return {"h265": m.get("h265"), "fehler": m.get("fehler", []) if time.time() - m.get("zeit", 0) < FEHLER_GILT_S else []}


def hinweise(layouts, modus, wer, aufloesung):
    """Hinweise am Gerät (Kennungen für Verwaltung, MCP und API) – nie eine Sperre, nie ein Umschalten:
    sti_h265          Direktmodus: das Gerät kann 4K/H.265 vermutlich nicht, ein Layout des Kanals nutzt „Hoch“
    sti_h265_server   Stream: der Browser des Servers kann es vermutlich nicht
    sti_herunter      Stream mit Ausgabe unter 4K: der Server rechnet 4K herunter (mehr Last, kein sichtbarer Gewinn)
    sti_fehler        ein Clip ließ sich nicht abspielen – das Gerät zeigt das Standbild"""
    h, m = [], gemeldet(wer)
    if hoch_benutzt(layouts):
        if modus == "stream" and aufloesung < 2160:
            h.append("sti_herunter")
        if m["h265"] is False:
            h.append("sti_h265" if modus == "direkt" else "sti_h265_server")
    if set(m["fehler"]) & set(benutzt(layouts)):
        h.append("sti_fehler")
    return h
