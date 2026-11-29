# SignageCast – Konten der Verwaltung (seit 0.75). Eine Datei verwaltung.json neben den Einstellungen (Rechte 600):
#   {"konten": [{"name": "tvadmin", "salz": "…", "hash": "…", "neu": 1764400000, "start": "…"?}]}
# Passwörter nur als PBKDF2-SHA256 (200 000 Runden, eigenes Salz je Konto). "start" hält das Startpasswort lesbar,
# bis es geändert ist (Docker: steht bei jedem Start im Protokoll; LXC/nativ: wie /root/signagecast-startpasswort).
# Ältere Docker-Installationen (bis 0.74) hatten ein einzelnes Passwort {"salz", "hash", "start"?} – das wird beim
# Lesen zum Konto "admin" (die Datei bleibt, bis sich etwas ändert).
# Alle Konten sind gleichberechtigt (Rollen kommen später). Ohne Konto ist die eigene Verwaltung außerhalb von
# Docker aus – dann gilt nur Cockpit (bestehende Installationen ändern sich nicht).
import hashlib, hmac, json, os, re, secrets, threading, time

import einstellungen as E
import jsondatei as JD
from meldung import Meldung

PFAD = os.path.join(os.path.dirname(E.PFAD), "verwaltung.json")
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{1,31}")
RUNDEN = 200_000
MIN_LAENGE = 8
_sperre = threading.Lock()


class Fehler(Meldung):
    """Meldung für die Verwaltung (meldung.py: k_name, k_doppelt, k_kurz, k_unbekannt, k_letztes)."""


def _hash(pw, salz):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salz), RUNDEN).hex()


def _lesen():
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
    JD.schreiben(PFAD, {"konten": konten}, 0o600)


def _konto(pw, name, start=False):
    salz = secrets.token_hex(16)
    k = {"name": name, "salz": salz, "hash": _hash(pw, salz), "neu": int(time.time())}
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
    return [{"name": k["name"], "neu": k.get("neu", 0), "startpasswort": bool(k.get("start"))} for k in _lesen()]


def gueltig(roh):
    """Enthält eine verwaltung.json (z. B. aus einer Sicherung) mindestens ein brauchbares Konto?"""
    try:
        return bool(_aus_daten(json.loads(roh)))
    except ValueError:
        return False


def abdruck():
    """Name -> Hash aller Konten (zum Vergleich vor/nach dem Einspielen einer Sicherung)."""
    return {k["name"]: k["hash"] for k in _lesen()}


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


def anlegen(name, pw, start=False):
    name = (name or "").strip().lower()
    if not NAME.fullmatch(name):
        raise Fehler("k_name")
    _pruefen_pw(pw)
    with _sperre:
        konten = _lesen()
        if any(k["name"] == name for k in konten):
            raise Fehler("k_doppelt")
        _schreiben(konten + [_konto(pw, name, start)])
    return name


def passwort(name, pw):
    _pruefen_pw(pw)
    with _sperre:
        konten = _lesen()
        i = next((i for i, k in enumerate(konten) if k["name"] == name), None)
        if i is None:
            raise Fehler("k_unbekannt")
        neu = _konto(pw, name)
        neu["neu"] = konten[i].get("neu", 0)
        konten[i] = neu
        _schreiben(konten)


def loeschen(name):
    with _sperre:
        konten = _lesen()
        if not any(k["name"] == name for k in konten):
            raise Fehler("k_unbekannt")
        if len(konten) == 1:
            raise Fehler("k_letztes")                     # das letzte Konto bleibt (sonst wäre die Verwaltung zu)
        _schreiben([k for k in konten if k["name"] != name])


def einrichten_container():
    """Docker/Podman: ohne Konto eines anlegen – SC_PASSWORT oder zufällig (dann im Protokoll, bis geändert)."""
    with _sperre:
        if not _lesen():                                  # SC_PASSWORT ohne Mindestlänge wie bis 0.74 (vorgegeben)
            pw = os.environ.get("SC_PASSWORT") or secrets.token_urlsafe(9)
            _schreiben([_konto(pw, "admin", start=not os.environ.get("SC_PASSWORT"))])
