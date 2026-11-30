# SignageCast – Übernahme der JSON-Dateien in die Datenbank (seit 0.79), beim Start des Datendienstes.
#
# Umgezogen werden genau: Protokoll (protokoll.json), Layout-Versionen (layout-versionen.json), Zugänge der Verwaltung
# (verwaltung.json), KI-Zugänge (ki-zugaenge.json), Mediathek-Katalog und Playlists (einstellungen.json ›
# mediathek.dateien und galerie.ordner) und die Einträge der Playlists (galerie/eintraege.json). Alles andere bleibt JSON.
#
# Ablauf: alle Dateien lesen – ist eine vorhanden, aber unlesbar, wird NICHTS übernommen (Meldung in der Übersicht, die
# Module arbeiten weiter mit ihren Dateien). Sonst alles in EINER Transaktion in die Datenbank (datenbank.uebernehmen);
# erst danach bleiben die alten Dateien als <name>.vor-sqlite liegen (Sicherung, frühestens ein Release später
# entfernt). einstellungen.json bekommt eine Sicherung einstellungen.json.vor-sqlite; seit 0.81 bleibt sie vollständig
# (0.79/0.80 hatten Playlists und Mediathek dort herausgenommen). Bricht es nach der Transaktion ab,
# gilt die Datenbank (die Module lesen dort, sobald die Marke gesetzt ist) – nichts geht verloren.
#
# Rückweg auf 0.78 (seit 0.81): Die Dateien unter DATEN (Protokoll, Layout-Versionen, KI-Zugänge, Einträge der Playlists)
# bleiben unter ihrem alten Namen stehen – kopiert, nicht umbenannt. Ein „Zurück auf vorige Version“ auf 0.78 findet sie
# so mit dem Stand der Übernahme (= Stand des Updates, wie die Einstellungen, die das Zurück wiederherstellt). 0.79/0.80
# hatten umbenannt; 0.78 sah dann keine Einträge und löschte beim Aufräumen alle Bilddateien der Playlists. Fehlt eine
# solche Datei, kopiert beim_start() sie aus der .vor-sqlite-Sicherung zurück. Die Module lesen sie nicht mehr.
import json, os, shutil

import datenbank as DB
import einstellungen as E
import jsondatei as JD
import konten as KO

ENDUNG = ".vor-sqlite"
# verwaltung.json bleibt als Merkdatei ohne Geheimnisse stehen: Der dokumentierte Notweg „verwaltung.json löschen und
# neu starten“ (Passwort vergessen; INSTALL.md, MANUAL.md) setzt die Zugänge weiter zurück – fehlt die Datei beim Start,
# leert beim_start() die Zugänge in der Datenbank (Docker legt danach wie bisher „admin“ mit neuem Startpasswort an).
MERKDATEI = {"zugaenge": "datenbank", "hinweis": "Seit SignageCast 0.79 stehen die Zugänge in signagecast.db. Diese Datei "
             "löschen und SignageCast neu starten setzt alle Zugänge zurück (wie bisher). / Since 0.79 the accounts are in "
             "signagecast.db. Deleting this file and restarting resets all accounts (as before)."}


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


def _ablegen(p):
    """Nach der Transaktion: alte Dateien als .vor-sqlite; einstellungen.json ohne die umgezogenen Teile."""
    for k, q in p.items():
        if not os.path.exists(q):
            continue
        if k == "einstellungen":               # seit 0.81 bleibt sie vollständig (Rückweg auf 0.78)
            shutil.copy2(q, q + ENDUNG)
        elif k == "konten":                    # nie ohne Datei (sonst hielte der nächste Start sie für gelöscht)
            shutil.copy2(q, q + ENDUNG)
            JD.schreiben(q, MERKDATEI, 0o600, ensure_ascii=False, indent=1)
        else:                                  # kopieren, nicht umbenennen (Rückweg auf 0.78, seit 0.81)
            shutil.copy2(q, q + ENDUNG)


RUECKWEG = ("protokoll", "versionen", "ki", "eintraege")


def rueckweg_sichern(p):
    """Seit 0.81: Dateien, die 0.79/0.80 umbenannt hatten, aus der .vor-sqlite-Sicherung zurückkopieren (für ein Zurück
    auf 0.78); Einträge der Playlists und die vollständigen Einstellungen aus der Datenbank schreiben (0.79/0.80 hatten
    die Einstellungen ohne Playlists und Mediathek gespeichert). -> Liste der zurückgeholten Namen."""
    zurueck = []
    try:
        roh = _json(p["einstellungen"], dict)
        if roh is not None and not (roh.get("galerie") or {}).get("ordner") and DB.einstellungen_lesen()[1]:
            E.speichern(E.laden())                 # schreibt sie vollständig (Datenbank bleibt maßgeblich)
            zurueck.append(os.path.basename(p["einstellungen"]))
        if not os.path.exists(p["eintraege"]) or _json(p["eintraege"], dict) != DB.eintraege_lesen():
            os.makedirs(os.path.dirname(p["eintraege"]), exist_ok=True)
            JD.schreiben(p["eintraege"], DB.eintraege_lesen(), ensure_ascii=False)
            zurueck.append(os.path.basename(p["eintraege"]))
    except (Unlesbar, OSError, E.Fehler) + DB.FEHLER as f:
        print("Datenbank: Rückweg-Dateien nicht geschrieben –", f, flush=True)
    for k in RUECKWEG:
        if k == "eintraege":
            continue
        q = p[k]
        if not os.path.exists(q) and os.path.exists(q + ENDUNG):
            try:
                shutil.copy2(q + ENDUNG, q)
                zurueck.append(os.path.basename(q))
            except OSError as f:
                print("Datenbank: Rückweg-Datei nicht angelegt –", f, flush=True)
    if zurueck:
        print("Datenbank: für ein Zurück auf 0.78 wieder angelegt:", ", ".join(zurueck), flush=True)
    return zurueck


def merkdatei_pruefen():
    """Fehlt verwaltung.json (gelöscht, um die Zugänge zurückzusetzen), die Zugänge in der Datenbank leeren; danach die
    Merkdatei wieder anlegen."""
    if not DB.aktiv() or os.path.exists(KO.PFAD):
        return False
    weg = bool(DB.konten_lesen())
    if weg:
        DB.konten_schreiben([])
        print("Verwaltung: verwaltung.json fehlte – Zugänge zurückgesetzt", flush=True)
    JD.schreiben(KO.PFAD, MERKDATEI, 0o600, ensure_ascii=False, indent=1)
    return weg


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
        merkdatei_pruefen()
        rueckweg_sichern(pfade(daten))
        return False
    p = pfade(daten)
    try:
        d = lesen(p)
        DB.uebernehmen(d)
    except (Unlesbar, KeyError, TypeError, ValueError, AttributeError) + DB.FEHLER as f:
        DB.zustand["uebernahme"] = str(f)[:300] or type(f).__name__
        print("Datenbank: Übernahme der JSON-Dateien gescheitert, alles bleibt wie bisher –", DB.zustand["uebernahme"], flush=True)
        return False
    try:
        _ablegen(p)
    except OSError as f:                       # Datenbank gilt schon; die alten Dateien bleiben dann eben liegen
        print("Datenbank: alte Dateien nicht umbenannt –", f, flush=True)
    if not os.path.exists(KO.PFAD):            # ohne Zugänge vor der Übernahme: Merkdatei gleich anlegen
        try:
            JD.schreiben(KO.PFAD, MERKDATEI, 0o600, ensure_ascii=False, indent=1)
        except OSError:
            pass
    n = {k: len(v) for k, v in d.items()}
    print(f"Datenbank: JSON-Dateien übernommen {n}", flush=True)
    return True


def rueckbau(ziel):
    """„Zurück auf vorige Version“ mit älterem Datenbank-Schema (seit 0.82; aufgerufen von werkzeug/db_rueckbau.py,
    Dienst angehalten). Vorher: Zugänge, die über Kanalgruppen beschränkt sind, bekommen die Kanäle ihrer Gruppen als
    Kanal-Liste – die ältere Version kennt keine Gruppen und läse sonst „keine Liste = alle Kanäle“. Ohne Kanal die
    Kennung „gesperrt“ (kein Kanal heißt so): weniger Rechte, nie mehr. Dann die neueren Tabellen weg (datenbank.rueckbau)."""
    import gruppen as GR
    if ziel < 3 and DB.aktiv():
        konten = DB.konten_lesen()
        for k in konten:
            if k.get("rolle") == "inhalte" and k.get("gruppen"):
                kan = list(dict.fromkeys(list(k.get("kanaele") or []) + GR.kanaele_von(k["gruppen"])))
                k["kanaele"] = kan[:8] or ["gesperrt"]    # mehr als 8: die ältere Version nimmt nur 8 – weniger, nie mehr
        DB.konten_schreiben(konten)
    return DB.rueckbau(ziel)
