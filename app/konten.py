# SignageCast – Konten der Verwaltung (seit 0.75). Eine Datei verwaltung.json neben den Einstellungen (Rechte 600):
#   {"konten": [{"name": "tvadmin", "salz": "…", "hash": "…", "neu": 1764400000, "rolle": "verwalten", "start": "…"?}]}
# Passwörter nur als PBKDF2-SHA256 (200 000 Runden, eigenes Salz je Konto). "start" hält das Startpasswort lesbar,
# bis es geändert ist (Docker: steht bei jedem Start im Protokoll; LXC/nativ: wie /root/signagecast-startpasswort).
# Ältere Docker-Installationen (bis 0.74) hatten ein einzelnes Passwort {"salz", "hash", "start"?} – das wird beim
# Lesen zum Konto "admin" (die Datei bleibt, bis sich etwas ändert).
# Seit 0.77 hat jedes Konto eine Rolle (rollen.py: verwalten, inhalte, lesen); ohne Eintrag gilt „verwalten“ (wie bis
# 0.76). Es bleibt immer mindestens ein Konto mit „verwalten“. Seit 0.78 kann ein Konto mit „inhalte“ eine Kanal-Liste
# haben ("kanaele": ["tv", …], leer oder fehlt = alle Kanäle). Ohne Konto ist die eigene Verwaltung außerhalb von
# Docker aus – dann gilt nur Cockpit (bestehende Installationen ändern sich nicht).
# Seit 0.79 stehen die Konten in der Datenbank (datenbank.py, Tabelle konto), sobald die JSON-Dateien übernommen sind;
# verwaltung.json bleibt danach als verwaltung.json.vor-sqlite liegen. Form der Einträge unverändert.
import hashlib, hmac, json, os, re, secrets, threading, time

import datenbank as DB
import einstellungen as E
import jsondatei as JD
import rollen as R
from meldung import Meldung

PFAD = os.path.join(os.path.dirname(E.PFAD), "verwaltung.json")
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{1,31}")
RUNDEN = 200_000
MIN_LAENGE = 8
_sperre = threading.Lock()


class Fehler(Meldung):
    """Meldung für die Verwaltung (meldung.py: k_name, k_doppelt, k_kurz, k_unbekannt, k_letztes, k_rolle, k_verwalten, k_kanaele)."""


def _hash(pw, salz):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salz), RUNDEN).hex()


def _lesen():
    if DB.aktiv():
        return _aus_daten({"konten": DB.konten_lesen()})
    try:
        with open(PFAD, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = None
    return _aus_daten(d)


def _aus_daten(d):
    if not isinstance(d, dict):
        return []
    if "konten" in d:
        return [k for k in d["konten"] if isinstance(k, dict) and k.get("name") and k.get("salz") and k.get("hash")]
    if d.get("salz") and d.get("hash"):                   # Fassung bis 0.74 (Docker): ein Passwort
        k = {"name": "admin", "salz": d["salz"], "hash": d["hash"], "neu": 0}
        if d.get("start"):
            k["start"] = d["start"]
        return [k]
    return []


def _schreiben(konten):
    if DB.aktiv():
        DB.konten_schreiben(konten)
    else:
        JD.schreiben(PFAD, {"konten": konten}, 0o600)


def einspielen_roh(roh):
    """Konten aus einer Sicherung (Inhalt wie verwaltung.json) übernehmen – seit 0.79 in die Datenbank, sonst in die Datei
    wie bisher (unverändert, Byte für Byte)."""
    if DB.aktiv():
        with _sperre:
            _schreiben(_aus_daten(json.loads(roh)))
    else:
        JD.roh_schreiben(PFAD, roh, 0o600)


def als_bytes():
    """Die Konten wie früher die Datei verwaltung.json (für die Sicherung „mit Zugangsdaten“); b"" ohne Konten."""
    konten = _lesen()
    return json.dumps({"konten": konten}).encode() if konten else b""


def _konto(pw, name, start=False, rolle=R.STANDARD):
    salz = secrets.token_hex(16)
    k = {"name": name, "salz": salz, "hash": _hash(pw, salz), "neu": int(time.time()), "rolle": rolle}
    if start:
        k["start"] = pw
    return k


def _pruefen_pw(pw):
    if len(pw) < MIN_LAENGE or len(pw) > 200:
        raise Fehler("k_kurz")


def vorhanden():
    return bool(_lesen())


def liste():
    """Für die Verwaltung: Namen ohne Hash/Salz."""
    return [{"name": k["name"], "neu": k.get("neu", 0), "startpasswort": bool(k.get("start")), "rolle": _rolle_von(k),
             "kanaele": _kanaele_von(k), "gruppen": _gruppen_von(k)} for k in _lesen()]


def _kanaele_von(k):
    return R.kanaele_gueltig(k.get("kanaele")) if _rolle_von(k) == "inhalte" else []


def _gruppen_von(k):
    import gruppen as GR
    return GR.ids_gueltig(k.get("gruppen")) if _rolle_von(k) == "inhalte" else []


def rechte(name):
    """(Rolle, Kanal-Liste) eines Kontos – (None, []) ohne Konto; die Liste gilt nur für „inhalte“ (leer = alle).
    Nur die einzeln genannten Kanäle – für die Rechte selbst gilt beschraenkung() (seit 0.82 mit Gruppen)."""
    k = next((k for k in _lesen() if k["name"] == name), None)
    return (_rolle_von(k), _kanaele_von(k)) if k else (None, [])


def beschraenkung(name):
    """(Rolle, Kanäle, Gruppen) eines Kontos für die Rechte (seit 0.82). Kanäle = None: nicht beschränkt (alle);
    sonst die Menge aus den einzeln genannten Kanälen und den Kanälen seiner Gruppen – bei jeder Anfrage neu gerechnet,
    ein später in eine Gruppe aufgenommener Kanal gehört also gleich dazu. Eine leere Menge heißt: kein Kanal (nie alle).
    Ohne Konto: (None, None, [])."""
    import gruppen as GR
    k = next((k for k in _lesen() if k["name"] == name), None)
    if not k:
        return None, None, []
    kan, gr = _kanaele_von(k), _gruppen_von(k)
    if not kan and not gr:
        return _rolle_von(k), None, []
    return _rolle_von(k), set(kan) | set(GR.kanaele_von(gr)), gr


def _rolle_von(k):
    return k.get("rolle") if R.gueltig(k.get("rolle")) else R.STANDARD


def rolle(name):
    """Rolle eines Kontos (None, wenn es das Konto nicht gibt)."""
    k = next((k for k in _lesen() if k["name"] == name), None)
    return _rolle_von(k) if k else None


def _verwalter(konten):
    return sum(1 for k in konten if _rolle_von(k) == "verwalten")


def gueltig(roh):
    """Enthält eine verwaltung.json (z. B. aus einer Sicherung) mindestens ein brauchbares Konto mit „verwalten“?"""
    try:
        return _verwalter(_aus_daten(json.loads(roh))) > 0
    except ValueError:
        return False


def abdruck():
    """Name -> Hash und Rolle aller Konten (zum Vergleich vor/nach dem Einspielen einer Sicherung)."""
    return {k["name"]: k["hash"] + ":" + _rolle_von(k) + ":" + ",".join(_kanaele_von(k)) for k in _lesen()}


def startpasswort():
    """Startpasswort, solange es nicht geändert ist (sonst None)."""
    return next((k["start"] for k in _lesen() if k.get("start")), None)


def pruefen(name, pw):
    """Anmeldung prüfen -> Kontoname oder None. Ohne Namen geht es nur, wenn es genau ein Konto gibt (Docker bis 0.74
    kannte nur ein Passwort – so bleibt die Anmeldung dort wie gewohnt)."""
    konten = _lesen()
    name = (name or "").strip().lower()
    if not name and len(konten) == 1:
        name = konten[0]["name"]
    k = next((k for k in konten if k["name"] == name), None)
    if not k or not pw:
        _hash(pw or "x", "00" * 16)                       # gleiche Rechenzeit, ob es das Konto gibt oder nicht
        return None
    return k["name"] if hmac.compare_digest(_hash(pw, k["salz"]), k["hash"]) else None


def anlegen(name, pw, start=False, rolle=R.STANDARD):
    name = (name or "").strip().lower()
    if not NAME.fullmatch(name):
        raise Fehler("k_name")
    if not R.gueltig(rolle):
        raise Fehler("k_rolle")
    _pruefen_pw(pw)
    with _sperre:
        konten = _lesen()
        if any(k["name"] == name for k in konten):
            raise Fehler("k_doppelt")
        neu = konten + [_konto(pw, name, start, rolle)]
        if not _verwalter(neu):
            raise Fehler("k_verwalten")                   # der erste Zugang muss alles dürfen
        _schreiben(neu)
    return name


def anlegen_mit_hash(daten):
    """Ersten Zugang aus dem Installations-ISO anlegen (seit 0.81.1): der Installer kennt das Passwort, speichert aber
    nur Salz und Hash (iso/zugang-hash.py, gleiche Runden). Nur wenn es noch keinen Zugang gibt; Rolle Verwalten."""
    name = (daten.get("name") or "").strip().lower()
    salz, h = str(daten.get("salz") or ""), str(daten.get("hash") or "")
    if not NAME.fullmatch(name):
        raise Fehler("k_name")
    if daten.get("runden") != RUNDEN or not re.fullmatch(r"[0-9a-f]{32}", salz) or not re.fullmatch(r"[0-9a-f]{64}", h):
        raise Fehler("k_kurz")
    with _sperre:
        if _lesen():
            raise Fehler("k_doppelt")
        _schreiben([{"name": name, "salz": salz, "hash": h, "neu": int(time.time()), "rolle": R.STANDARD}])
    return name


def passwort(name, pw):
    _pruefen_pw(pw)
    with _sperre:
        konten = _lesen()
        i = next((i for i, k in enumerate(konten) if k["name"] == name), None)
        if i is None:
            raise Fehler("k_unbekannt")
        neu = _konto(pw, name, rolle=_rolle_von(konten[i]))
        neu["neu"] = konten[i].get("neu", 0)
        if konten[i].get("kanaele"):
            neu["kanaele"] = konten[i]["kanaele"]
        konten[i] = neu
        _schreiben(konten)


def loeschen(name):
    with _sperre:
        konten = _lesen()
        if not any(k["name"] == name for k in konten):
            raise Fehler("k_unbekannt")
        if len(konten) == 1:
            raise Fehler("k_letztes")                     # das letzte Konto bleibt (sonst wäre die Verwaltung zu)
        rest = [k for k in konten if k["name"] != name]
        if not _verwalter(rest):
            raise Fehler("k_verwalten")                   # einer muss alles dürfen (sonst kommt niemand mehr an die Zugänge)
        _schreiben(rest)


def rolle_setzen(name, rolle):
    if not R.gueltig(rolle):
        raise Fehler("k_rolle")
    with _sperre:
        konten = _lesen()
        k = next((k for k in konten if k["name"] == name), None)
        if k is None:
            raise Fehler("k_unbekannt")
        k["rolle"] = rolle
        if not _verwalter(konten):
            raise Fehler("k_verwalten")
        _schreiben(konten)


def kanaele_setzen(name, liste):
    """Kanal-Liste eines Kontos mit „inhalte“ (leer = alle). Bei anderen Rollen gibt es keine Liste."""
    with _sperre:
        konten = _lesen()
        k = next((k for k in konten if k["name"] == name), None)
        if k is None:
            raise Fehler("k_unbekannt")
        if _rolle_von(k) != "inhalte":
            raise Fehler("k_kanaele")
        k["kanaele"] = R.kanaele_gueltig(liste)
        _schreiben(konten)


def gruppen_setzen(name, liste):
    """Gruppen-Liste eines Kontos mit „inhalte“ (seit 0.82; höchstens 8). Kanäle und Gruppen zusammen bilden die
    Beschränkung; beide leer = alle Kanäle. Bei anderen Rollen gibt es keine Liste."""
    import gruppen as GR
    with _sperre:
        konten = _lesen()
        k = next((k for k in konten if k["name"] == name), None)
        if k is None:
            raise Fehler("k_unbekannt")
        if _rolle_von(k) != "inhalte":
            raise Fehler("k_kanaele")
        k["gruppen"] = GR.ids_gueltig(liste)
        _schreiben(konten)


def gruppe_verwendet(gid):
    """Namen der Zugänge, die auf diese Gruppe beschränkt sind (Hinweis beim Löschen, Spalte „Verwendung“)."""
    return [k["name"] for k in _lesen() if gid in _gruppen_von(k)]


def einrichten_container():
    """Docker/Podman: ohne Konto eines anlegen – SC_PASSWORT oder zufällig (dann im Protokoll, bis geändert)."""
    with _sperre:
        if not _lesen():                                  # SC_PASSWORT ohne Mindestlänge wie bis 0.74 (vorgegeben)
            pw = os.environ.get("SC_PASSWORT") or secrets.token_urlsafe(9)
            _schreiben([_konto(pw, "admin", start=not os.environ.get("SC_PASSWORT"))])
