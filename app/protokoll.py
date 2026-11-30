# Änderungsprotokoll und Layout-Versionen (seit 0.38).
#
# Protokoll: wer hat wann was geändert – Verwaltung (Cockpit-Benutzer bzw. „Verwaltung“ im Container), Pult-Zugänge,
# Webhook und das System selbst (z. B. automatische Updates). Es werden nur Art und Bereich der Änderung
# festgehalten, nie Werte: keine Passwörter, Schlüssel oder Texte von Durchsagen (Namen von Patienten u. Ä.).
# Höchstens MAX Einträge (älteste fallen weg), Datei /var/lib/signagecast/protokoll.json.
#
# Layout-Versionen: Vor jeder Änderung eines Layouts wird die alte Fassung aufgehoben (je Layout höchstens
# VERSIONEN_MAX), auch beim Löschen – so lässt sich ein gelöschtes Layout zurückholen (höchstens GELOESCHT_MAX).
# Datei /var/lib/signagecast/layout-versionen.json. Beide Dateien sind Teil der Sicherung.
# Seit 0.79 liegen beide in der Datenbank (datenbank.py), sobald die JSON-Dateien übernommen sind; bis dahin wie oben.
import copy, json, os, re, threading, time
import datenbank as DB
import jsondatei as JD

MAX = 500
VERSIONEN_MAX = 10
GELOESCHT_MAX = 10
WER = re.compile(r"[\w.@ -]{1,40}")
DING = re.compile(r"(kanal|geraet|layout|quelle|galerie|einspieler|gruppe):[\w.-]{1,40}")   # gruppe seit 0.82


def _laden(pfad, standard):
    try:
        d = json.load(open(pfad))
        return d if isinstance(d, type(standard)) else standard
    except (OSError, ValueError):
        return standard


def _schreiben(pfad, d):
    JD.schreiben(pfad, d, 0o600, ensure_ascii=False, separators=(",", ":"))


def wer_pruefen(w, rueckfall="Verwaltung"):
    w = " ".join(str(w or "").split())[:40]
    return w if w and WER.fullmatch(w) else rueckfall


class Protokoll:
    def __init__(self, pfad):
        self.pfad, self.sperre = pfad, threading.Lock()
        self.laden()

    def laden(self):
        roh = DB.protokoll_lesen() if DB.aktiv() else _laden(self.pfad, {}).get("eintraege") or []
        with self.sperre:
            self.eintraege = [x for x in roh if isinstance(x, dict)][-MAX:]

    def eintragen(self, wer, quelle, aktion, detail="", laenge=200, dinge=None):
        """quelle: verwaltung | pult | webhook | system. aktion: Kennung (die Verwaltung übersetzt sie). detail: kurzer Text.
        dinge (seit 0.66): betroffene Dinge als "art:kennung" (kanal, geraet, layout, quelle, galerie, einspieler) – für den Verlauf je Ding."""
        x = {"zeit": time.strftime("%Y-%m-%d %H:%M:%S"), "wer": wer_pruefen(wer, "?"), "quelle": quelle,
             "aktion": str(aktion)[:60], "detail": " ".join(str(detail or "").split())[:laenge]}
        d = sorted({str(k) for k in (dinge or []) if DING.fullmatch(str(k))})[:20]
        if d:
            x["dinge"] = d
        with self.sperre:
            self.eintraege.append(x)
            del self.eintraege[:-MAX]
            try:
                if DB.aktiv():                   # seit 0.79: ein Eintrag statt der ganzen Datei
                    DB.protokoll_anhaengen(x, MAX)
                else:
                    _schreiben(self.pfad, {"eintraege": self.eintraege})
            except DB.FEHLER as f:     # Protokoll darf nie eine Änderung verhindern
                print("Protokoll:", f, flush=True)

    def liste(self, n=MAX, ding=None):
        """Neueste zuerst; mit ding nur die Einträge zu diesem Ding (Verlauf, seit 0.66)."""
        with self.sperre:
            l = list(reversed(self.eintraege))
        return [x for x in l if ding in (x.get("dinge") or [])][:n] if ding else l[:n]

    def zuletzt(self):
        """Zeit der letzten Änderung je Ding ({"kanal:tv": "2026-11-20 10:00:00"}) – für die Spalte „Letzte Änderung“."""
        z = {}
        with self.sperre:
            for x in self.eintraege:
                for k in x.get("dinge") or []:
                    z[k] = x["zeit"]
        return z

    def als_bytes(self):
        with self.sperre:
            return json.dumps({"eintraege": self.eintraege}, ensure_ascii=False).encode()

    def einspielen(self, roh):
        try:
            d = json.loads(roh)
        except ValueError:
            return
        if not isinstance(d, dict):
            return
        with self.sperre:
            alt = [x for x in (d.get("eintraege") or []) if isinstance(x, dict) and isinstance(x.get("zeit"), str)]
            self.eintraege = sorted(alt + self.eintraege, key=lambda x: x["zeit"])[-MAX:]
            if DB.aktiv():
                DB.protokoll_ersetzen(self.eintraege)
            else:
                _schreiben(self.pfad, {"eintraege": self.eintraege})


def _gleich(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


class Versionen:
    def __init__(self, pfad):
        self.pfad, self.sperre = pfad, threading.Lock()
        self.laden()

    def laden(self):
        if DB.aktiv():
            layouts, geloescht = DB.versionen_lesen()
        else:
            d = _laden(self.pfad, {})
            layouts, geloescht = d.get("layouts") or {}, d.get("geloescht") or {}
        with self.sperre:
            self.layouts = {k: v for k, v in layouts.items() if isinstance(v, list)}
            self.geloescht = {k: v for k, v in geloescht.items() if isinstance(v, (int, float))}

    def _speichern(self):
        if DB.aktiv():
            DB.versionen_schreiben(self.layouts, self.geloescht)
        else:
            _schreiben(self.pfad, {"layouts": self.layouts, "geloescht": self.geloescht})

    def merken(self, alt, neu, wer):
        """alt/neu: Listen geprüfter Layouts. Geänderte und gelöschte Layouts: alte Fassung aufheben.
        Gibt (geändert, gelöscht, neu) als Namenslisten zurück – für das Protokoll."""
        neu_ids = {l["id"]: l for l in neu}
        alt_ids = {l["id"] for l in alt}
        geaendert, weg = [], []
        jetzt = int(time.time())
        with self.sperre:
            for l in alt:
                n = neu_ids.get(l["id"])
                if n is not None and _gleich(n, l):
                    continue
                v = self.layouts.setdefault(l["id"], [])
                v.insert(0, {"zeit": jetzt, "wer": wer_pruefen(wer, "?"), "layout": copy.deepcopy(l)})
                del v[VERSIONEN_MAX:]
                (geaendert if n is not None else weg).append(n["name"] if n is not None else l["name"])
                if n is None:
                    self.geloescht[l["id"]] = jetzt
            for lid in list(self.geloescht):
                if lid in neu_ids:                   # wiederhergestellt
                    self.geloescht.pop(lid)
            zu_viel = max(0, len(self.geloescht) - GELOESCHT_MAX)       # älteste gelöschte Layouts vergessen
            for lid in sorted(self.geloescht, key=self.geloescht.get)[:zu_viel]:
                self.geloescht.pop(lid)
                self.layouts.pop(lid, None)
            for lid in list(self.layouts):           # Versionen zu Layouts, die es weder gibt noch als gelöscht gibt
                if lid not in neu_ids and lid not in self.geloescht:
                    self.layouts.pop(lid)
            if geaendert or weg:
                try:
                    self._speichern()
                except DB.FEHLER as f:
                    print("Layout-Versionen:", f, flush=True)
        return geaendert, weg, [l["name"] for l in neu if l["id"] not in alt_ids]

    def liste(self, lid):
        with self.sperre:
            return [{"nr": i, "zeit": v["zeit"], "wer": v.get("wer", "?"), "name": v["layout"].get("name", lid),
                     "bausteine": len(v["layout"].get("elemente") or [])} for i, v in enumerate(self.layouts.get(lid, []))]

    def holen(self, lid, nr):
        with self.sperre:
            v = self.layouts.get(lid) or []
            if not isinstance(nr, int) or not 0 <= nr < len(v):
                raise KeyError(f"{lid}/{nr}")
            return copy.deepcopy(v[nr]["layout"])

    def geloeschte(self):
        with self.sperre:
            return [{"id": lid, "zeit": z, "name": (self.layouts.get(lid) or [{"layout": {"name": lid}}])[0]["layout"].get("name", lid),
                     "versionen": len(self.layouts.get(lid) or [])}
                    for lid, z in sorted(self.geloescht.items(), key=lambda x: -x[1]) if self.layouts.get(lid)]

    def als_bytes(self):
        with self.sperre:
            return json.dumps({"layouts": self.layouts, "geloescht": self.geloescht}, ensure_ascii=False).encode()

    def einspielen(self, roh):
        try:
            d = json.loads(roh)
        except ValueError:
            return
        if not isinstance(d, dict):
            return
        with self.sperre:
            self.layouts = {k: v[:VERSIONEN_MAX] for k, v in (d.get("layouts") or {}).items()
                            if isinstance(v, list) and all(isinstance(x, dict) and isinstance(x.get("layout"), dict) for x in v)}
            self.geloescht = {k: v for k, v in (d.get("geloescht") or {}).items() if isinstance(v, (int, float))}
            self._speichern()
