# SignageCast – Übernahme der JSON-Dateien in die Datenbank (seit 0.79), beim Start des Datendienstes.
#
# Umgezogen werden genau: Protokoll (protokoll.json), Layout-Versionen (layout-versionen.json), Zugänge der Verwaltung
# (verwaltung.json), KI-Zugänge (ki-zugaenge.json), Mediathek-Katalog und Playlists (einstellungen.json ›
# mediathek.dateien und galerie.ordner) und die Einträge der Playlists (galerie/eintraege.json). Alles andere bleibt JSON.
#
# Ablauf: alle Dateien lesen – ist eine vorhanden, aber unlesbar, wird NICHTS übernommen (Meldung in der Übersicht, die
# Module arbeiten weiter mit ihren Dateien). Sonst alles in EINER Transaktion in die Datenbank (datenbank.uebernehmen);
# erst danach bleiben die alten Dateien als <name>.vor-sqlite liegen (Sicherung, frühestens ein Release später
# entfernt). einstellungen.json bleibt die Datei der übrigen Einstellungen: ihre vollständige Fassung wird als
# einstellungen.json.vor-sqlite kopiert, danach steht sie ohne die beiden Teile da. Bricht es nach der Transaktion ab,
# gilt die Datenbank (die Module lesen dort, sobald die Marke gesetzt ist) – nichts geht verloren.
import json, os, shutil

import datenbank as DB
import einstellungen as E
import jsondatei as JD
import konten as KO

ENDUNG = ".vor-sqlite"


def pfade(daten):
    return {"protokoll": os.path.join(daten, "protokoll.json"), "versionen": os.path.join(daten, "layout-versionen.json"),
            "konten": KO.PFAD, "ki": os.path.join(daten, "ki-zugaenge.json"), "einstellungen": E.PFAD,
            "eintraege": os.path.join(daten, "galerie", "eintraege.json")}


class Unlesbar(Exception):
    pass


def _json(p, typ):
    """None = Datei fehlt; sonst Inhalt. Vorhanden, aber kein gültiges JSON der erwarteten Art → Unlesbar."""
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as f:
        raise Unlesbar(f"{os.path.basename(p)}: {f}") from None
    if not isinstance(d, typ):
        raise Unlesbar(f"{os.path.basename(p)}: unerwarteter Inhalt")
    return d


def lesen(p):
    """Alle Bereiche aus den JSON-Dateien (fehlende = leer), in der Form von datenbank.uebernehmen."""
    pr = _json(p["protokoll"], dict) or {}
    ve = _json(p["versionen"], dict) or {}
    ko = _json(p["konten"], dict)
    ki = _json(p["ki"], list) or []
    ei = _json(p["einstellungen"], dict) or {}
    eg = _json(p["eintraege"], dict) or {}
    return {"protokoll": [x for x in (pr.get("eintraege") or []) if isinstance(x, dict)],
            "layouts": {k: v for k, v in (ve.get("layouts") or {}).items() if isinstance(v, list)},
            "geloescht": {k: v for k, v in (ve.get("geloescht") or {}).items() if isinstance(v, (int, float))},
            "konten": KO._aus_daten(ko), "ki": [x for x in ki if isinstance(x, dict) and x.get("id")],
            "mediathek": dict((ei.get("mediathek") or {}).get("dateien") or {}),
            "playlists": [o for o in ((ei.get("galerie") or {}).get("ordner") or []) if isinstance(o, dict) and o.get("id")],
            "eintraege": {k: v for k, v in eg.items() if isinstance(v, list)}}


def _ablegen(p, einstellungen_neu):
    """Nach der Transaktion: alte Dateien als .vor-sqlite; einstellungen.json ohne die umgezogenen Teile."""
    for k, q in p.items():
        if not os.path.exists(q):
            continue
        if k == "einstellungen":
            shutil.copy2(q, q + ENDUNG)
            if einstellungen_neu is not None:
                JD.schreiben(q, einstellungen_neu, 0o600, ensure_ascii=False, indent=1)
        else:
            os.replace(q, q + ENDUNG)


def beim_start(daten):
    """Datenbank öffnen und prüfen, JSON übernehmen (einmal). Gibt True zurück, wenn diesmal übernommen wurde.
    Fehler landen in DB.zustand (Übersicht), nie als Absturz des Dienstes."""
    try:
        DB.verbindung()
    except DB.FEHLER as f:
        DB.zustand["integritaet"] = str(f)[:300] or type(f).__name__
        return False
    DB.integritaet_pruefen()
    if DB.aktiv():
        return False
    p = pfade(daten)
    try:
        d = lesen(p)
        roh = _json(p["einstellungen"], dict)
        neu = None if roh is None else dict(roh, mediathek=dict(roh.get("mediathek") or {}, dateien={}),
                                             galerie=dict(roh.get("galerie") or {}, ordner=[]))
        DB.uebernehmen(d)
    except (Unlesbar, KeyError, TypeError, ValueError, AttributeError) + DB.FEHLER as f:
        DB.zustand["uebernahme"] = str(f)[:300] or type(f).__name__
        print("Datenbank: Übernahme der JSON-Dateien gescheitert, alles bleibt wie bisher –", DB.zustand["uebernahme"], flush=True)
        return False
    try:
        _ablegen(p, neu)
    except OSError as f:                       # Datenbank gilt schon; die alten Dateien bleiben dann eben liegen
        print("Datenbank: alte Dateien nicht umbenannt –", f, flush=True)
    n = {k: len(v) for k, v in d.items()}
    print(f"Datenbank: JSON-Dateien übernommen {n}", flush=True)
    return True
