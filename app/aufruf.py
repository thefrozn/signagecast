# SignageCast – Aufrufsystem für Praxen (seit 0.83): Warteschlange im Durchsage-Pult, Aufruf auf dem Bildschirm (Baustein
# „Aufruf“, optional einige Sekunden Vollbild) mit Gong und Sprachausgabe (Piper), Ziele (Räume/Schalter) mit ihren
# Kanälen oder Kanalgruppen.
#
# DATENSCHUTZ (nicht verhandelbar): Namen stehen NUR hier im Arbeitsspeicher dieses Prozesses – nie in Datenbank, Dateien,
# Protokoll, Verlauf, Sicherung, Wiedergabebericht, Benachrichtigungen oder Server-Logs. Auch die Nummern werden nicht
# gespeichert (einfacher und sicherer als „kurzzeitig“). Die Schlange leert sich um Mitternacht und bei jedem Neustart
# (sie lebt nur im Speicher). Ton der Aufrufe: im Speicher erzeugt und ausgeliefert (audio()), nie als Datei.
# Zu den Bildschirmen geht nur der fertige Anzeigetext in der Anzeige-Art der Installation (nur Nummer: kein Name) über
# /durchsage.json – den Weg speichern auch die Player nicht (Offline-Kopie). Ohne Server keine Aufrufe.
# Die Ziele und die Anzeige-Art sind Einstellungen (einstellungen.json › pult.aufruf, ohne Namen von Personen).
import re, secrets, threading, time

import durchsage as DS
import gruppen as GR
from meldung import Meldung

ANZEIGEN = ("nummer", "nachname", "voll")
ANREDEN = ("", "frau", "herr")
HOECHSTENS = 200                  # Einträge in der Schlange
LETZTE = 10                       # Aufrufe, die die Bildschirme kennen (Baustein zeigt davon „anzahl“)
AUDIO_S = 300                     # so lange bleibt der Ton eines Aufrufs abrufbar (im Speicher)
NUMMER = re.compile(r"[A-Za-z0-9][A-Za-z0-9 -]{0,9}")
TEXTE = {"de": {"nummer": "Nummer {n}", "frau": "Frau", "herr": "Herr", "satz": "{wer}, bitte zu {ziel}."},
         "en": {"nummer": "Number {n}", "frau": "Ms", "herr": "Mr", "satz": "{wer}, please go to {ziel}."}}

_sperre = threading.RLock()
_v = {"eintraege": [], "aufrufe": [], "audio": {}, "tag": time.strftime("%Y-%m-%d"), "stand": secrets.token_hex(4)}
_geaendert = []                   # Rückrufe bei jeder Änderung (weckt das Long-Polling der Bildschirme)
_mitternacht = []                 # Rückrufe beim Leeren (z. B. Bildschirmfotos der Geräte vergessen, player.py)


class Fehler(Meldung):
    """Meldung (meldung.py: ar_aus, ar_nummer, ar_name, ar_ziel, ar_unbekannt, ar_viele, ar_leer, ar_kanal)."""


def bei_aenderung(f):
    _geaendert.append(f)


def beim_leeren(f):
    _mitternacht.append(f)


def _gemeldet():
    _v["stand"] = secrets.token_hex(4)
    for f in _geaendert:
        try:
            f()
        except Exception:                          # noqa: BLE001 – ein Rückruf darf den Aufruf nie scheitern lassen
            pass


def leeren():
    """Alles vergessen (Mitternacht, Neustart ohnehin). Gibt zurück, ob etwas da war."""
    with _sperre:
        war = bool(_v["eintraege"] or _v["aufrufe"] or _v["audio"])
        _v["eintraege"], _v["aufrufe"], _v["audio"] = [], [], {}
        _v["tag"] = time.strftime("%Y-%m-%d")
    for f in _mitternacht:
        try:
            f()
        except Exception:                          # noqa: BLE001
            pass
    if war:
        _gemeldet()
    return war


def mitternacht_pruefen():
    """Neuer Tag → Schlange leer. Läuft in schleife() und vor jedem Zugriff (falls der Rechner geschlafen hat)."""
    if time.strftime("%Y-%m-%d") != _v["tag"]:
        leeren()


def schleife():
    while True:
        mitternacht_pruefen()
        with _sperre:                              # alten Ton wegwerfen
            jetzt = time.time()
            for k in [k for k, v in _v["audio"].items() if jetzt - v[0] > AUDIO_S]:
                _v["audio"].pop(k, None)
        time.sleep(20)


def _ziel(cfg, zid):
    return next((z for z in cfg["ziele"] if z["id"] == zid), None)


def ziel_kanaele(z, alle_kanaele):
    """Kanäle eines Ziels: seine Kanäle plus die seiner Gruppen (unbekannte zählen nicht), Reihenfolge der Kanäle."""
    gewaehlt = set(z.get("fernseher") or []) | set(GR.kanaele_von(z.get("gruppen") or []))
    return [k for k in alle_kanaele if k in gewaehlt]


def anzeige_text(x, art, sprache):
    """Was Bildschirm und Sprachausgabe sagen – je Anzeige-Art: nur Nummer, Nachname mit Anrede, voller Name."""
    t = TEXTE.get(sprache, TEXTE["de"])
    if art == "nummer" or not x.get("name"):
        return t["nummer"].format(n=x["nummer"]) if x.get("nummer") else ""
    anrede = t.get(x.get("anrede") or "", "")
    name = x["name"].split()[-1] if art == "nachname" else x["name"]
    return f"{anrede} {name}".strip()


def _pruefen_neu(d, cfg):
    nummer = " ".join(str(d.get("nummer") or "").split())
    name = " ".join(str(d.get("name") or "").split())
    anrede = d.get("anrede") or ""
    if nummer and not NUMMER.fullmatch(nummer):
        raise Fehler("ar_nummer")
    if len(name) > 60 or any(ord(c) < 32 for c in name):
        raise Fehler("ar_name")
    if anrede not in ANREDEN:
        raise Fehler("ar_name")
    if cfg["anzeige"] == "nummer" and not nummer:
        raise Fehler("ar_nummer")                  # nur Nummer: ohne Nummer gäbe es nichts zu zeigen
    if not nummer and not name:
        raise Fehler("ar_leer")
    zid = str(d.get("ziel") or "")
    if zid and not _ziel(cfg, zid):
        raise Fehler("ar_ziel")
    return {"nummer": nummer, "name": name, "anrede": anrede, "ziel": zid}


def ansicht(x, mit_namen):
    """Eintrag für Pult (mit Namen) oder für API/MCP/Verwaltung (ohne Namen – nie)."""
    a = {"id": x["id"], "nummer": x["nummer"], "ziel": x["ziel"], "status": x["status"], "neu": x["neu"],
         "aufgerufen": x.get("aufgerufen"), "aufrufe": x.get("aufrufe", 0)}
    if mit_namen:
        a.update(name=x["name"], anrede=x["anrede"])
    else:
        a["mit_name"] = bool(x["name"])
    return a


def liste(mit_namen=False, ziele=None, ohne_ziel=True):
    """Schlange. ziele: nur Einträge dieser Ziele (None = alle); ohne_ziel: auch Einträge ohne Ziel (nur für Zugänge, die
    nicht auf Fernseher beschränkt sind – ein Eintrag ohne Ziel gehört keinem Standort)."""
    mitternacht_pruefen()
    with _sperre:
        return [ansicht(x, mit_namen) for x in _v["eintraege"]
                if (ziele is None or x["ziel"] in ziele) and (x["ziel"] or ohne_ziel)]


def ziel_von(eid):
    """Ziel eines Eintrags ("" = keins) oder None, wenn es den Eintrag nicht gibt – für die Rechte (rollen.py)."""
    with _sperre:
        x = next((x for x in _v["eintraege"] if x["id"] == eid), None)
        return x["ziel"] if x else None


def neu(d, cfg):
    """Eintrag anlegen (Nummer oder Name, Anrede, Ziel). -> Eintrag (ohne Namen)."""
    mitternacht_pruefen()
    if not cfg["an"]:
        raise Fehler("ar_aus")
    x = _pruefen_neu(d, cfg)
    with _sperre:
        if len(_v["eintraege"]) >= HOECHSTENS:
            raise Fehler("ar_viele", n=HOECHSTENS)
        x.update(id=secrets.token_hex(4), status="wartend", neu=time.strftime("%H:%M"))
        _v["eintraege"].append(x)
    _gemeldet()
    return ansicht(x, False)


def _eintrag(eid):
    x = next((x for x in _v["eintraege"] if x["id"] == eid), None)
    if not x:
        raise Fehler("ar_unbekannt")
    return x


def aufrufen(eid, cfg, alle_kanaele, sprache, ziel=None, erlaubt=None):
    """Aufrufen oder erneut aufrufen: an die Kanäle des Ziels, mit Gong/Sprache. erlaubt: Kanäle, die der Aufrufer bedienen
    darf (Pult-Zugang) – das Ziel muss ganz darin liegen. Die Sprache entsteht AUSSERHALB der Sperre (Piper braucht
    Sekunden; Bildschirme und Pulte warten sonst). -> Eintrag (ohne Namen)."""
    mitternacht_pruefen()
    if not cfg["an"]:
        raise Fehler("ar_aus")
    if ziel is not None and not isinstance(ziel, str):
        raise Fehler("ar_ziel")
    with _sperre:
        x = _eintrag(eid)
        zid = ziel if ziel is not None else x["ziel"]
        z = _ziel(cfg, zid)
        if not z:
            raise Fehler("ar_ziel")
        tvs = ziel_kanaele(z, alle_kanaele)
        if not tvs or (erlaubt is not None and not set(tvs) <= set(erlaubt)):
            raise Fehler("ar_kanal")
        satz = TEXTE.get(sprache, TEXTE["de"])["satz"].format(wer=anzeige_text(x, cfg["anzeige"], sprache), ziel=z["name"])
    ton = None
    if cfg["vorlesen"] and DS.bereit(cfg["stimme"]):
        try:
            ton = DS.sprechen_speicher(satz, cfg["stimme"], mit_gong=cfg["gong"])
        except Exception:                          # noqa: BLE001 – auch Zeitüberschreitung: ohne Ton weiter, der Bildschirm zählt
            ton = None
    if ton is None and cfg["gong"]:
        ton = DS.gong_speicher()
    with _sperre:
        x = _eintrag(eid)                          # inzwischen erledigt oder gelöscht? Dann kein Aufruf
        aid = secrets.token_hex(6)
        if ton:
            _v["audio"][aid] = (time.time(), ton, x["id"])
        x.update(ziel=zid, status="aufgerufen", aufgerufen=time.strftime("%H:%M"), aufrufe=x.get("aufrufe", 0) + 1)
        _v["aufrufe"].insert(0, {"id": aid, "eintrag": x["id"], "ziel": z["name"], "tvs": tvs, "t": time.time(),
                                 "audio": [f"/durchsage/{aid}.wav"] if ton else []})
        del _v["aufrufe"][LETZTE:]
    _gemeldet()
    return ansicht(x, False)


def _vergessen(x):
    """Eintrag samt Aufrufen und gesprochenem Ton (enthält den Namen) aus dem Speicher nehmen (unter _sperre)."""
    _v["eintraege"].remove(x)
    _v["aufrufe"] = [a for a in _v["aufrufe"] if a["eintrag"] != x["id"]]
    for k in [k for k, v in _v["audio"].items() if v[2] == x["id"]]:
        _v["audio"].pop(k, None)


def erledigt(eid):
    """Erledigt = sofort vergessen (auch der Name) und vom Bildschirm genommen."""
    with _sperre:
        x = _eintrag(eid)
        _vergessen(x)
    _gemeldet()
    return dict(ansicht(x, False), status="erledigt")


def loeschen(eid):
    with _sperre:
        x = _eintrag(eid)
        _vergessen(x)
    _gemeldet()
    return {"id": eid, "geloescht": True}


def fuer(tv_id, cfg):
    """Für /durchsage.json eines Kanals: die letzten Aufrufe (Text, Ziel) und – falls eingestellt – das Vollbild. Der Text
    entsteht hier aus dem Eintrag und der Anzeige-Art JETZT (ein Wechsel auf „nur Nummer“ wirkt sofort)."""
    mitternacht_pruefen()
    if not cfg["an"]:
        return None
    sprache = cfg.get("sprache") or "de"
    with _sperre:
        eintraege = {x["id"]: x for x in _v["eintraege"]}
        meine = [a for a in _v["aufrufe"] if tv_id in a["tvs"] and a["eintrag"] in eintraege]
        letzte = [{"id": a["id"], "text": anzeige_text(eintraege[a["eintrag"]], cfg["anzeige"], sprache), "ziel": a["ziel"]} for a in meine]
        letzte = [a for a in letzte if a["text"]]
        if not letzte:
            return None
        jetzt = time.time()
        neuester = meine[0]
        voll = cfg["vollbild_s"] and jetzt - neuester["t"] < cfg["vollbild_s"]
        # Stand ändert sich bei JEDER Änderung der Schlange und mit der Anzeige-Art – die Bildschirme holen sofort neu
        return {"stand": _v["stand"] + cfg["anzeige"] + ("v" if voll else ""), "letzte": letzte,
                "neu": {"id": neuester["id"], "audio": neuester["audio"], "bis": neuester["t"] + (cfg["vollbild_s"] or 0) if voll else 0}
                if jetzt - neuester["t"] < 60 else None}


def audio(aid):
    """Ton eines Aufrufs aus dem Speicher (WAV) oder None."""
    with _sperre:
        x = _v["audio"].get(aid)
        return x[1] if x else None
