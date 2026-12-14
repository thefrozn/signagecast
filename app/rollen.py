# SignageCast – Rollen der Zugänge an der eigenen Verwaltung (Port 19090, seit 0.77).
#   verwalten  alles (wie bis 0.76 jeder Zugang)
#   inhalte    Kanäle, Layouts, Playlists, Mediathek/Galerie, Einspieler, Datenquellen, Radio, Live-Videos, Durchsage,
#              Meldung, Notfall; Fernseher ein/aus und Seite neu laden – keine Einstellungen, Zugänge, Geräte, Sicherung
#   lesen      alles ansehen (auch die Live-Vorschau), nichts ändern – nur das eigene Passwort
# Seit 0.78 kann ein Zugang mit „inhalte“ auf einzelne Kanäle beschränkt sein (Kanal-Liste, leer = alle): Er ändert dann
# nur diese Kanäle, nur Layouts und Einspieler, die ausschließlich dort laufen, und schickt Aktionen nur dorthin.
# Gemeinsame Inhalte (Medien, Playlists, Datenquellen, Radio, Live-Videos) bleiben ihm erlaubt; fremde Kanäle sieht er.
# Seit 0.82 auch auf Kanalgruppen (gruppen.py): seine Kanäle = einzeln genannte plus die Kanäle seiner Gruppen, bei jeder
# Anfrage neu gerechnet (konten.beschraenkung). Fremde Gruppen sieht er nicht (die Verwaltung schickt seine Gruppen mit,
# der Datendienst filtert die Liste) und kann sie weder für Sammelaktionen noch als Ziel nutzen. Gruppen anlegen, ändern
# und löschen darf nur „verwalten“ – Gruppen bestimmen Rechte.
# Geprüft wird in der eigenen Verwaltung (verwaltung.py), bevor sie eine Anfrage an den Datendienst weiterreicht – sie
# kennt das Konto aus der Sitzung. Der Datendienst selbst (127.0.0.1:8080) bleibt nur lokal erreichbar; Cockpit (Anmeldung
# mit dem Systemkonto) ist der Rettungsweg und darf alles. Grundsatz: Was hier nicht ausdrücklich erlaubt ist, darf nur
# „verwalten“ – ein neuer Weg landet so nie aus Versehen bei einer schwächeren Rolle.
import json, re

import einstellungen as E

ROLLEN = ("verwalten", "inhalte", "lesen")
STANDARD = "verwalten"                      # Konten ohne Rolle (angelegt bis 0.76) – für sie ändert sich nichts

# Schreibende Wege (POST) für „inhalte“ – vollständige Muster
INHALTE = [re.compile(m) for m in (
    r"/api/aktion/(ton-neu|seite-neu-laden|kette-neu-starten)",
    r"/api/fernseher/(schalten|nach-einschalten)",
    r"/api/(alarm|meldung|durchsage|layout-vorrang)",
    r"/api/webseite/pruefen", r"/api/vorschau/entwurf", r"/api/layouts/(pruefen|wiederherstellen)",
    r"/api/kategorien/loeschen", r"/api/streams", r"/api/streams/([\w-]{11}|UC[\w-]{22})(/[a-z-]+)?",
    r"/api/abgelehnt/([\w-]{11}|UC[\w-]{22})/freigeben", r"/api/suche/starten", r"/api/liste/neu",
    r"/api/galerie/(eintrag|ordner|loeschen|ordnen|umbenennen|abgleichen)", r"/api/medien/(teil|loeschen)",
    r"/api/mediathek/(datei|loeschen|zur-galerie|umwandlung-verwerfen)", r"/api/bilder",
    r"/api/speicherorte/(lesen|holen)",
    r"/api/quellen/(datei|curl|test|jetzt|google-suche|bewertungen)", r"/api/csv/analysieren",   # Google (0.89): Ort suchen, freigeben
    r"/api/radio/(sender|playlist)", r"/api/radio/sender/[a-z0-9]{4,12}(/entfernen)?",
    r"/api/einspieler/[a-z0-9]{4,12}/jetzt",
    r"/api/gruppen/sammel",
    r"/api/aufruf",
)]
# Bereiche von POST /api/einstellungen, die „inhalte“ ändern darf (alle übrigen nur „verwalten“)
INHALTE_BEREICHE = {"fernseher", "layouts", "einspieler", "quellen", "kategorien", "galerie", "mediathek", "medien", "radio",
                    "hinweise_aus", "sprache"}
# Befehle an Geräte, die „inhalte“ schicken darf: Bildschirm ein/aus, Bildschirmfoto
INHALTE_BEFEHLE = {"cec_an", "cec_aus", "bild"}
BEFEHL = re.compile(r"/api/player/[0-9a-f]{8}/befehl")
# Für alle Rollen: Datei zum Herunterladen ablegen (Export) – sie geht nur an den, der sie ablegt
ALLE_POST = {"/api/ablage", "/api/wiedergabe/csv"}   # seit 0.84: auch Export der Wiedergabeberichte (nur lesen)
# Lesende Wege, die nur „verwalten“ bekommt: Dateien mit Geheimnissen oder Zugriff auf ein Gerät.
# /api/sicherung seit 0.88.1: liefert mit ?geheim=1 alle Geheimnisse im Klartext (bis 0.88.0 für jede Rolle lesbar)
NUR_VERWALTEN_GET = [re.compile(m) for m in (
    r"/api/sicherung", r"/api/sicherung/datei", r"/api/ki/datei", r"/api/player/image", r"/api/player/[0-9a-f]{8}/terminal/.*",
)]


KANAL = re.compile(r"[a-z][a-z0-9]{0,11}")
ZIEL_LISTE = {"/api/meldung", "/api/layout-vorrang", "/api/durchsage", "/api/alarm"}   # "fernseher": [] = alle
# Seit 0.82: Wege, die Kanalgruppen als Ziel auswerten (Durchsage, Laufschrift, Notfall auslösen). Notfall BEENDEN prüft
# immer die Ziele des laufenden Notfalls; alle anderen Wege lehnen "gruppen" ab (sie würden daraus sonst „alle“ machen).
ZIEL_GRUPPEN = {"/api/meldung", "/api/durchsage", "/api/alarm"}
ZIEL_EINER = {"/api/fernseher/schalten", "/api/fernseher/nach-einschalten"}            # "tv": Pflicht
ZIEL_EINER_ODER_ALLE = {"/api/aktion/seite-neu-laden", "/api/aktion/kette-neu-starten"}  # "tv" leer = alle
NUR_ALLE = {"/api/aktion/ton-neu"}                                                       # wirkt immer auf alle
EINSPIELER_JETZT = re.compile(r"/api/einspieler/([a-z0-9]{4,12})/jetzt")
KANAL_BEREICHE = ("fernseher", "layouts", "einspieler")


def gueltig(rolle):
    return rolle in ROLLEN


def kanaele_gueltig(liste):
    """Kanal-Liste eines Zugangs bereinigen (höchstens 8 Kennungen, leer = alle)."""
    if not isinstance(liste, list):
        return []
    aus = []
    for x in liste[:8]:
        if isinstance(x, str) and KANAL.fullmatch(x) and x not in aus:
            aus.append(x)
    return aus


def layout_nutzer(lid, e):
    """Kanäle, die ein Layout zeigen (Grundlayout, Zeitplan oder Karussell)."""
    return {t["id"] for t in e["fernseher"] if t.get("layout") == lid or any(r.get("layout") == lid for r in t.get("zeitplan") or [])
            or lid in ((t.get("karussell") or {}).get("layouts") or [])}


def layout_frei(lid, e, eigen):
    """Darf ein auf Kanäle beschränkter Zugang dieses Layout ändern? Nur, wenn kein fremder Kanal es zeigt."""
    return not (layout_nutzer(lid, e) - eigen)


def _einspieler_frei(x, eigen):
    return bool(x.get("fernseher")) and set(x["fernseher"]) <= eigen


HA_FELDER = ("ha_schalten", "ha_quelle", "ha_oeffnen", "ha_dienst", "ha_daten")


def ha_frei(roh, e):
    """Seit 0.92.1 (Audit S5, Nutzer-Entscheidung): die Home-Assistant-Felder eines Kanals ändert nur „Verwalten“ –
    über Schalten und den eigenen HA-Dienst ließe sich sonst jedes Gerät in Home Assistant steuern."""
    d = _json(roh)
    if not isinstance(d, dict) or "fernseher" not in d:
        return True
    try:
        neu = E.pruefen(E.zusammenfuehren(e, {"fernseher": d["fernseher"]}))
    except E.Meldung:
        return True                                     # ungültig – der Datendienst lehnt es mit der passenden Meldung ab
    except Exception:
        return False
    alt = {t["id"]: t for t in e["fernseher"]}
    return all(t.get(k) == alt[t["id"]].get(k) for t in neu["fernseher"] if t["id"] in alt for k in HA_FELDER) and \
        not any(t.get(k) for t in neu["fernseher"] if t["id"] not in alt for k in HA_FELDER)     # neuer Kanal: leer


def kanal_rechte(kanaele, pfad, roh, lage, gruppen=()):
    """Zusätzliche Prüfung für „inhalte“ mit Kanal-Liste (nur POST, nachdem erlaubt() schon ja gesagt hat).
    kanaele: erlaubte Kanäle (seit 0.82 samt denen der Gruppen; leer = keiner), gruppen: die Gruppen des Zugangs.
    lage: einst() -> geprüfte Einstellungen, geraet_tv(gid) -> Kanal eines Geräts, alarm_tvs() -> Ziele des laufenden
    Notfall-Vollbilds (None = keins, [] = alle). Ergebnis (erlaubt, koerper) – „an alle“ wird zu „an meine Kanäle“."""
    eigen = set(kanaele)
    d = _json(roh)
    if not isinstance(d, dict):
        return False, roh
    if pfad == "/api/gruppen/sammel":                   # seit 0.82: nur eigene Gruppen
        return str(d.get("gruppe", "")) in set(gruppen), roh
    if pfad == "/api/aufruf":                          # seit 0.83: nur eigene Ziele und deren Einträge
        import aufruf as AR
        import gruppen as GR
        ziele = {z["id"]: z for z in lage.einst()["pult"]["aufruf"]["ziele"]}

        def eigenes(zid):                               # Ziel mit Kanälen, die alle bei ihm liegen
            z = ziele.get(zid) if isinstance(zid, str) else None
            kan = set(z.get("fernseher") or []) | set(GR.kanaele_von(z.get("gruppen") or [])) if z else set()
            return bool(kan) and kan <= eigen
        a = d.get("aktion")
        if a == "neu":
            return eigenes(d.get("ziel")), roh          # beschränkt: nur mit eigenem Ziel
        if a in ("aufrufen", "erneut", "erledigt", "loeschen"):
            zid = AR.ziel_von(str(d.get("id") or ""))
            if zid is None:
                return False, roh                       # unbekannter Eintrag: lieber ablehnen
            ok = eigenes(zid)
            if a in ("aufrufen", "erneut") and d.get("ziel"):
                ok = ok and eigenes(d["ziel"])
            return ok, roh
        return False, roh
    if pfad not in ZIEL_GRUPPEN and "gruppen" in d and d["gruppen"]:
        return False, roh                               # Gruppen als Ziel nur dort, wo der Datendienst sie auswertet
    gr = d.get("gruppen") if pfad in ZIEL_GRUPPEN and not (pfad == "/api/alarm" and d.get("aus")) else None
    if gr:                                              # seit 0.82: Ziel Gruppen – nur eigene, dazu nur eigene Kanäle
        if not isinstance(gr, list) or not {str(x) for x in gr} <= set(gruppen):
            return False, roh
        ziel = d.get("fernseher") or []
        return isinstance(ziel, list) and {str(x) for x in ziel} <= eigen, roh
    e = lage.einst()
    alle = [t["id"] for t in e["fernseher"]]
    alle_eigen = set(alle) <= eigen
    if pfad == "/api/einstellungen":
        return _einstellungen_frei(d, e, eigen), roh
    if pfad in ZIEL_LISTE:
        if pfad == "/api/alarm" and d.get("aus"):
            tvs = lage.alarm_tvs()
            return tvs is None or alle_eigen or (bool(tvs) and set(tvs) <= eigen), roh
        ziel = d.get("fernseher") or []
        if not isinstance(ziel, list):
            return False, roh
        if ziel:
            return {str(x) for x in ziel} <= eigen, roh
        d["fernseher"] = [x for x in alle if x in eigen]
        return bool(d["fernseher"]), json.dumps(d, ensure_ascii=False).encode()
    if pfad in ZIEL_EINER:
        return str(d.get("tv", "")) in eigen, roh
    if pfad in ZIEL_EINER_ODER_ALLE:
        return (str(d["tv"]) in eigen) if d.get("tv") else alle_eigen, roh
    if pfad in NUR_ALLE:
        return alle_eigen, roh
    if BEFEHL.fullmatch(pfad):
        return lage.geraet_tv(pfad.split("/")[3]) in eigen, roh
    m = EINSPIELER_JETZT.fullmatch(pfad)
    if m:
        x = next((x for x in e.get("einspieler") or [] if x["id"] == m.group(1)), None)
        return x is None or _einspieler_frei(x, eigen), roh
    if pfad == "/api/layouts/wiederherstellen":
        return layout_frei(str(d.get("id", "")), e, eigen), roh
    return True, roh                                    # gemeinsame Inhalte


def _einstellungen_frei(d, e, eigen):
    teil = {k: d[k] for k in KANAL_BEREICHE if k in d}
    if not teil:
        return True
    try:
        neu = E.pruefen(E.zusammenfuehren(e, teil))
    except E.Meldung:
        return True                                     # ungültig – der Datendienst lehnt es mit der passenden Meldung ab
    except Exception:
        return False
    # Kanäle: keine neuen, keine gelöschten, keine andere Reihenfolge; fremde unverändert
    if [t["id"] for t in e["fernseher"]] != [t["id"] for t in neu["fernseher"]]:
        return False
    alt_t = {t["id"]: t for t in e["fernseher"]}
    if any(t != alt_t[t["id"]] for t in neu["fernseher"] if t["id"] not in eigen):
        return False
    # Layouts: ein vorhandenes ändern oder löschen nur, wenn kein fremder Kanal es zeigt (vorher wie nachher)
    alt_l, neu_l = {l["id"]: l for l in e["layouts"]}, {l["id"]: l for l in neu["layouts"]}
    for lid, l in alt_l.items():
        if neu_l.get(lid) != l and not (layout_frei(lid, e, eigen) and layout_frei(lid, neu, eigen)):
            return False
    # Einspieler: neue, geänderte und gelöschte nur mit ausschließlich eigenen Kanälen
    alt_x, neu_x = {x["id"]: x for x in e["einspieler"]}, {x["id"]: x for x in neu["einspieler"]}
    for xid in alt_x.keys() | neu_x.keys():
        a, n = alt_x.get(xid), neu_x.get(xid)
        if a != n and not ((a is None or _einspieler_frei(a, eigen)) and (n is None or _einspieler_frei(n, eigen))):
            return False
    return True


def erlaubt(rolle, methode, pfad, koerper=b""):
    """Darf ein Zugang mit dieser Rolle die Anfrage stellen? pfad ohne /dienst und ohne ?…; koerper roh (nur POST)."""
    if rolle == "verwalten":
        return True
    if rolle not in ROLLEN:
        return False
    if methode in ("GET", "HEAD"):
        return not any(m.fullmatch(pfad) for m in NUR_VERWALTEN_GET)
    if methode != "POST":
        return False
    if pfad in ALLE_POST:
        return True
    if rolle != "inhalte":
        return False
    if pfad == "/api/einstellungen":
        d = _json(koerper)
        return isinstance(d, dict) and bool(d) and set(d) <= INHALTE_BEREICHE
    if BEFEHL.fullmatch(pfad):
        d = _json(koerper)
        return isinstance(d, dict) and d.get("art") in INHALTE_BEFEHLE
    return any(m.fullmatch(pfad) for m in INHALTE)


def _json(roh):
    try:
        return json.loads(roh or b"{}")
    except (ValueError, UnicodeDecodeError):
        return None
