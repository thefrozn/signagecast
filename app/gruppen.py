# SignageCast – Kanalgruppen (seit 0.82): eine benannte Auswahl von Kanälen (z. B. „Wartezimmer“, „Standort Nord“). Ein
# Kanal kann in mehreren Gruppen sein. Gruppen VERERBEN NICHTS – sie dienen nur zu
#   1. Sammelaktionen: eine Einstellung (Layout, Zeitplan, Videoquelle/Playlist, Ton) wird in jeden Kanal der Gruppe
#      geschrieben; danach gilt wie bisher die Einstellung am einzelnen Kanal (api_gruppen.py),
#   2. Rechten: ein Zugang mit Rolle „Inhalte“ kann statt (oder neben) einzelnen Kanälen auf Gruppen beschränkt sein;
#      ausgerechnet wird bei jeder Anfrage, ein später hinzugefügter Kanal ist also gleich dabei (konten.beschraenkung),
#   3. Zielen: Durchsage, Laufschrift und Notfall-Vollbild können an Gruppen gehen (ziele()).
# Gespeichert in der Datenbank (Tabelle kanalgruppe, datenbank.py). Ohne Datenbank (Fehler beim Start) gibt es keine
# Gruppen: Listen sind leer, Ziele über Gruppen werden abgelehnt, und ein nur über Gruppen beschränkter Zugang darf an
# keinem Kanal etwas ändern – im Zweifel weniger Rechte, nie mehr.
import re, secrets, threading, time

import datenbank as DB
from meldung import Meldung

ID = re.compile(r"[0-9a-f]{8}")
KANAL = re.compile(r"[a-z][a-z0-9]{0,11}")
HOECHSTENS = 50                 # Gruppen je Installation
KANAELE_HOECHSTENS = 100        # Kanäle je Gruppe
_sperre = threading.Lock()


class Fehler(Meldung):
    """Meldung für die Verwaltung (meldung.py: gr_name, gr_doppelt, gr_viele, gr_unbekannt, gr_kanal, gr_leer, gr_db)."""


def liste():
    """Alle Gruppen (ohne Datenbank: keine)."""
    if not DB.aktiv():
        return []
    try:
        return DB.gruppen_lesen()
    except DB.FEHLER:
        return []


def gruppe(gid):
    return next((g for g in liste() if g["id"] == gid), None)


def kanaele_von(ids):
    """Kanäle der Gruppen mit diesen Kennungen (unbekannte Kennungen zählen nicht)."""
    ids = set(ids or [])
    aus = []
    for g in liste():
        if g.get("id") in ids:
            aus += [k for k in g.get("kanaele") or [] if k not in aus]
    return aus


def ids_gueltig(liste_, hoechstens=8):
    """Gruppen-Liste eines Zugangs bereinigen (höchstens 8 Kennungen, wie die Kanal-Liste)."""
    if not isinstance(liste_, list):
        return []
    aus = []
    for x in liste_[:hoechstens]:
        if isinstance(x, str) and ID.fullmatch(x) and x not in aus:
            aus.append(x)
    return aus


def _pruefen(name, kanaele, alle_kanaele, andere):
    name = (name or "").strip() if isinstance(name, str) else ""
    if not 1 <= len(name) <= 40 or any(ord(c) < 32 for c in name):
        raise Fehler("gr_name")
    if any(g["name"].lower() == name.lower() for g in andere):
        raise Fehler("gr_doppelt")
    if not isinstance(kanaele, list) or len(kanaele) > KANAELE_HOECHSTENS:
        raise Fehler("gr_kanal")
    aus = []
    for k in kanaele:
        if not isinstance(k, str) or not KANAL.fullmatch(k) or k not in alle_kanaele:
            raise Fehler("gr_kanal", k=str(k)[:20])
        if k not in aus:
            aus.append(k)
    return name, aus


def speichern(gid, name, kanaele, alle_kanaele):
    """Gruppe anlegen (gid leer) oder ändern. alle_kanaele: Kennungen der vorhandenen Kanäle. -> die Gruppe."""
    if not DB.aktiv():
        raise Fehler("gr_db")
    with _sperre:
        gruppen = DB.gruppen_lesen()
        alt = next((g for g in gruppen if g["id"] == gid), None) if gid else None
        if gid and not alt:
            raise Fehler("gr_unbekannt")
        if not gid and len(gruppen) >= HOECHSTENS:
            raise Fehler("gr_viele", n=HOECHSTENS)
        name, kanaele = _pruefen(name, kanaele, set(alle_kanaele), [g for g in gruppen if g is not alt])
        neu = {"id": gid or secrets.token_hex(4), "name": name, "kanaele": kanaele, "geaendert": time.strftime("%Y-%m-%d %H:%M")}
        if alt:
            gruppen[gruppen.index(alt)] = neu
        else:
            gruppen.append(neu)
        DB.gruppen_schreiben(gruppen)
        return neu


def loeschen(gid):
    """Gruppe löschen – ihre Kanäle bleiben. Zugänge, die auf sie beschränkt waren, verlieren damit diese Kanäle
    (konten.beschraenkung rechnet bei jeder Anfrage neu)."""
    if not DB.aktiv():
        raise Fehler("gr_db")
    with _sperre:
        gruppen = DB.gruppen_lesen()
        g = next((g for g in gruppen if g["id"] == gid), None)
        if not g:
            raise Fehler("gr_unbekannt")
        DB.gruppen_schreiben([x for x in gruppen if x is not g])
        return g


def bereinigen(liste_):
    """Gruppen aus einer Sicherung: nur gültige Einträge (Kennung, Name, Kanal-Liste), höchstens HOECHSTENS."""
    aus, ids = [], set()
    for g in liste_ if isinstance(liste_, list) else []:
        if not isinstance(g, dict) or not isinstance(g.get("id"), str) or not ID.fullmatch(g["id"]) or g["id"] in ids:
            continue
        name = g.get("name") if isinstance(g.get("name"), str) and 1 <= len(g["name"].strip()) <= 40 \
            and not any(ord(c) < 32 for c in g["name"]) and g["name"].strip().lower() not in {x["name"].lower() for x in aus} else ""
        kan = [k for k in (g.get("kanaele") if isinstance(g.get("kanaele"), list) else []) if isinstance(k, str) and KANAL.fullmatch(k)]
        if name:
            ids.add(g["id"])
            aus.append({"id": g["id"], "name": name.strip(), "kanaele": list(dict.fromkeys(kan))[:KANAELE_HOECHSTENS],
                        "geaendert": str(g.get("geaendert") or "")[:16]})
    return aus[:HOECHSTENS]


def kanal_weg(kennungen):
    """Gelöschte oder umbenannte Kanäle aus allen Gruppen nehmen (kennungen: die noch vorhandenen Kanäle)."""
    if not DB.aktiv():
        return
    with _sperre:
        gruppen = DB.gruppen_lesen()
        neu = [dict(g, kanaele=[k for k in g["kanaele"] if k in kennungen]) for g in gruppen]
        if neu != gruppen:
            DB.gruppen_schreiben(neu)


def ziele(d, alle_kanaele):
    """Ziel einer Aktion (Durchsage, Laufschrift, Notfall-Vollbild): "fernseher" (Liste, leer = alle) und seit 0.82
    "gruppen" (Liste). Mit Gruppen: genau deren Kanäle plus die einzeln genannten – nie „alle“, wenn eine Gruppe leer
    ist. -> Liste der Kanal-Kennungen (Reihenfolge der Kanäle) oder None = alle (ohne Gruppen, ohne Kanäle)."""
    gr = d.get("gruppen") or []
    tvs = d.get("fernseher") or []
    if not isinstance(gr, list) or not isinstance(tvs, list):
        raise Fehler("gr_unbekannt")
    if not gr:
        if not tvs:
            return None
        aus = [k for k in alle_kanaele if k in {str(x) for x in tvs}]
        if not aus:                                   # nur gelöschte Kanäle – nie „alle“ daraus machen (Audit B1)
            raise Fehler("kanal_weg")
        return aus
    bekannt = {g["id"] for g in liste()}
    if any(not isinstance(x, str) or x not in bekannt for x in gr):
        raise Fehler("gr_unbekannt")
    gewaehlt = set(kanaele_von(gr)) | {str(x) for x in tvs}
    aus = [k for k in alle_kanaele if k in gewaehlt]
    if not aus:
        raise Fehler("gr_leer")
    return aus
