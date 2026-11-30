# SignageCast – Tokens der öffentlichen API /api/v1 (seit 0.80). Verwaltet unter Einstellungen › Konten & Zugang, als
# eigener Zugangstyp neben den KI-Assistenten.
#
# Je Token: Name, Recht "lesen" (nur lesende Endpunkte) oder "aendern" (lesen und schreiben), Ablauf optional (Datum,
# gilt bis zum Ende dieses Tages, Ortszeit), erstellt, zuletzt benutzt. Gespeichert wird nur der SHA-256 des Tokens –
# der Token selbst wird beim Anlegen EINMAL angezeigt. Entfernen widerruft sofort. Daten in der Datenbank (Tabelle
# api_token, nicht in Sicherungen ohne Zugangsdaten und beim Einspielen nicht übernommen – wie die KI-Zugänge).
# Die API ist bei neuen und bestehenden Installationen AUS (meta "api_an"); einschalten unter Konten & Zugang.
import hashlib, hmac, re, secrets, threading, time

import datenbank as DB

MAX = 20
RECHTE = ("lesen", "aendern")
PRAEFIX = "sct_"
TOKEN = re.compile(r"sct_[A-Za-z0-9_-]{43}")
DATUM = re.compile(r"\d{4}-\d{2}-\d{2}")
ZULETZT_SPEICHERN_S = 300            # „zuletzt benutzt“ nicht bei jeder Anfrage schreiben
_sperre = threading.Lock()
_zuletzt = {}                        # id -> Zeit (im Speicher, gespeichert höchstens alle 5 min)


class Fehler(ValueError):
    """Kennung einer Meldung (meldung.py): at_name, at_recht, at_ablauf, at_viele, at_unbekannt, at_db."""


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _lesen():
    return DB.api_tokens_lesen() if DB.aktiv() else []


def an():
    return DB.aktiv() and DB.meta_lesen("api_an", "0") == "1"


def schalten(wert):
    if not DB.aktiv():
        raise Fehler("at_db")
    DB.meta_schreiben("api_an", "1" if wert else "0")


def _abgelaufen(t, jetzt=None):
    if not t.get("ablauf"):
        return False
    return time.strftime("%Y-%m-%d", time.localtime(jetzt or time.time())) > t["ablauf"]


def liste():
    """Ohne Prüfwerte – für die Verwaltung."""
    return [{"id": t["id"], "name": t["name"], "recht": t["recht"], "ablauf": t.get("ablauf") or "", "erstellt": t["erstellt"],
             "anfang": t["anfang"], "zuletzt": _zeit(_zuletzt.get(t["id"]) or t.get("zuletzt")), "abgelaufen": _abgelaufen(t)}
            for t in _lesen()]


def _zeit(z):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(z)) if z else ""


def neu(name, recht, ablauf=""):
    """-> (Eintrag ohne Prüfwert, Token im Klartext – nur dieses eine Mal)."""
    if not DB.aktiv():
        raise Fehler("at_db")
    name = " ".join(str(name or "").split())[:30]
    if not re.fullmatch(r"[\w.@ -]{1,30}", name):             # steht im Protokoll als „API <name>“
        raise Fehler("at_name")
    if recht not in RECHTE:
        raise Fehler("at_recht")
    ablauf = str(ablauf or "").strip()
    if ablauf and (not DATUM.fullmatch(ablauf) or ablauf < time.strftime("%Y-%m-%d")):
        raise Fehler("at_ablauf")
    with _sperre:
        alle = _lesen()
        if len(alle) >= MAX:
            raise Fehler("at_viele")
        token = PRAEFIX + secrets.token_urlsafe(32)
        t = {"id": secrets.token_hex(6), "name": name, "recht": recht, "ablauf": ablauf, "hash": _hash(token),
             "anfang": token[:8], "erstellt": time.strftime("%Y-%m-%d %H:%M"), "zuletzt": 0}
        DB.api_tokens_schreiben(alle + [t])
    return {k: v for k, v in t.items() if k != "hash"}, token


def entfernen(tid):
    with _sperre:
        alle = _lesen()
        rest = [t for t in alle if t["id"] != tid]
        if len(rest) == len(alle):
            raise Fehler("at_unbekannt")
        DB.api_tokens_schreiben(rest)
        _zuletzt.pop(tid, None)


def pruefen(token):
    """Kopfzeile „Authorization: Bearer <token>“ → Eintrag; sonst Fehler mit Kennung token_fehlt / token_ungueltig /
    token_abgelaufen. Vergleich in konstanter Zeit über alle Einträge."""
    if not token:
        raise Fehler("token_fehlt")
    if not TOKEN.fullmatch(token):
        raise Fehler("token_ungueltig")
    h, treffer = _hash(token), None
    for t in _lesen():
        if hmac.compare_digest(t["hash"], h):
            treffer = t
    if treffer is None:
        raise Fehler("token_ungueltig")
    if _abgelaufen(treffer):
        raise Fehler("token_abgelaufen")
    jetzt = time.time()
    _zuletzt[treffer["id"]] = jetzt
    if jetzt - (treffer.get("zuletzt") or 0) > ZULETZT_SPEICHERN_S:
        with _sperre:
            alle = _lesen()
            for t in alle:
                if t["id"] == treffer["id"]:
                    t["zuletzt"] = int(jetzt)
            DB.api_tokens_schreiben(alle)
    return {k: v for k, v in treffer.items() if k != "hash"}
