# SignageCast – Datendienst, Ding „System“: Zustand, Updates, Protokoll, Zu erledigen, Downloads.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import json, os, radio, re, secrets, signal, socket, threading, time, urllib.request, wache
from streams import DATEN
import einstellungen as E
import bewertungen as BW
import meldung as M
import player as PL
import datenbank as DB
import protokoll as PR
import quellen as Q
import speicher as SP
import kompakt as KOMPAKT
import usbspeicher as USBS
import jsondatei as JD


# ---------- Updates (LXC/nativ): Anfrage an das root-Skript werkzeug/aktualisieren.sh ----------
UPDATE_ANFRAGE = os.path.join(DATEN, "update-anfrage")
UPDATE_AKTIONEN = ("pruefen", "system", "sicherheit", "signagecast", "zurueck", "tailscale")
STAENDE_LISTE = os.path.join(DATEN, "staende.json")         # seit 0.85: Stände vor dem Update (schreibt root, nur Version/Zeit)
STAND_ANFRAGE = os.path.join(DATEN, ".stand-wiederherstellen")   # Container: beim nächsten Start wiederherstellen (start.sh)


def updates_moeglich():
    return not CONTAINER and os.path.exists("/etc/systemd/system/signagecast-aktualisieren.path")


def update_status(aktion=None):
    try:
        return json.load(open(os.path.join(DATEN, f"aktualisierung-{aktion}.json" if aktion else "aktualisierung.json")))
    except (OSError, ValueError):
        return None


def staende():
    """Stände vor dem Update (neuester zuerst): [{version, zeit}] – Pfade und Inhalte sieht die Verwaltung nie."""
    try:
        liste = json.load(open(STAENDE_LISTE))
    except (OSError, ValueError):
        return []
    return [{"version": str(x.get("version", ""))[:20], "zeit": int(x.get("zeit") or 0)} for x in liste
            if isinstance(x, dict)][:2]


def update_anfragen(aktion):
    if CONTAINER and aktion == "zurueck":
        # Docker/Podman: start.sh holt die Daten beim nächsten Start zurück; dafür endet der Dienst gleich (Neustart durch
        # restart: unless-stopped). Danach das vorige Image starten (die Verwaltung nennt es).
        if not staende():
            raise M.Meldung("upd_kein_stand")
        with open(STAND_ANFRAGE, "w") as f:
            f.write("1")
        threading.Timer(2, lambda: os.kill(os.getpid(), signal.SIGTERM)).start()
        return
    if not updates_moeglich():
        raise M.Meldung("upd_container")
    if aktion == "zurueck" and not staende():
        raise M.Meldung("upd_kein_stand")
    if aktion not in UPDATE_AKTIONEN and not (aktion == "kompakt" and KOMPAKT.aktiv()):
        raise M.Meldung("upd_aktion")
    st = update_status() or {}
    laeuft = st.get("phase") == "laeuft" and time.time() - os.path.getmtime(os.path.join(DATEN, "aktualisierung.json")) < 3600
    if laeuft or os.path.exists(UPDATE_ANFRAGE):
        raise M.Meldung("upd_laeuft")
    with open(UPDATE_ANFRAGE, "w") as f:
        f.write(aktion)


# ---------- Kompakt-Image (seit 0.86): Hostname und Streammodus ----------
STREAM_MARKE = os.path.join(DATEN, "stream-an")        # liest werkzeug/aktualisieren.sh (Aktion „kompakt“, startet MediaMTX)
HOSTNAME_WUNSCH = os.path.join(DATEN, "hostname-wunsch")


def kompakt_info():
    dr = KOMPAKT.drosselung() if KOMPAKT.aktiv() else None
    return {"kompakt": KOMPAKT.aktiv(), "hostname": KOMPAKT.hostname(), "streammodus": einst().get("streammodus", True),
            "uhr_abgeglichen": KOMPAKT.uhr_abgeglichen(), "drosselung": dr, "letzte": update_status("kompakt")}


def stream_marke_abgleichen():
    """Marke für MediaMTX passend zur Einstellung (auch nach Einspielen einer Sicherung). True, wenn sie sich änderte."""
    if not KOMPAKT.aktiv():
        return False
    soll, ist = bool(einst().get("streammodus")), os.path.exists(STREAM_MARKE)
    if soll == ist:
        return False
    if soll:
        JD.roh_schreiben(STREAM_MARKE, "1", 0o644)
    else:
        os.unlink(STREAM_MARKE)
    return True


def kompakt_setzen(d):
    """{"hostname": …, "streammodus": bool} – nur auf dem Kompakt-Image. Ausgeführt vom root-Werkzeug (Aktion „kompakt“)."""
    if not KOMPAKT.aktiv():
        raise M.Meldung("kompakt_nein")
    if not isinstance(d, dict) or not ({"hostname", "streammodus"} & set(d)):
        raise M.Meldung("kompakt_leer")
    anfrage = False
    if "hostname" in d:
        name = str(d["hostname"] or "").strip().lower()
        if not KOMPAKT.hostname_ok(name):
            raise M.Meldung("kompakt_hostname")
        if name != KOMPAKT.hostname():
            JD.roh_schreiben(HOSTNAME_WUNSCH, name, 0o644)
            anfrage = True
    if "streammodus" in d:
        if not isinstance(d["streammodus"], bool):
            raise M.Meldung("kompakt_stream")
        with einst_sperre:                              # Audit D1
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), {"streammodus": d["streammodus"]}))
        anfrage = stream_marke_abgleichen() or anfrage
    if anfrage:
        update_anfragen("kompakt")
    return kompakt_info()


# ---------- Netzwerk des Kompakt-Images (seit 0.98): Heimnetz oder eigenes WLAN (Inselbetrieb) ----------
NETZ_FEHLER = {"kein_wlan": "netz_kein_wlan", "kein_weg": "netz_kein_weg", "laeuft": "netz_laeuft", "eingabe": "netz_eingabe"}


def netz_info():
    """Modus, WLAN-Name und Uhrzeit-Status – das Passwort des Insel-WLANs steht nie darin. „vorschlag“ ist ein frisch
    gewürfeltes Passwort für die Umstellung; gespeichert wird es erst mit ihr."""
    n = KOMPAKT.netz()
    return {"kompakt": KOMPAKT.aktiv(), "modus": n["modus"], "ssid": n["ssid"], "wlan": n["wlan"], "fehler": n["fehler"],
            "ssid_vorschlag": "SignageCast-" + secrets.token_hex(2), "vorschlag": "".join(secrets.choice(KOMPAKT.PW_ZEICHEN) for _ in range(14)),
            "uhr": {"unbekannt": KOMPAKT.uhr_unbekannt(), "quelle": KOMPAKT.uhr_quelle() if KOMPAKT.insel() else "", "jetzt": time.time()}}


def netz_setzen(d):
    """{"modus": "insel", "ssid", "passwort"} oder {"modus": "heimnetz", "wlan", "wlan_passwort"} – ausgeführt vom
    root-Werkzeug (kompakt.py waechter), wenige Sekunden nach dieser Antwort."""
    if not KOMPAKT.aktiv():
        raise M.Meldung("kompakt_nein")
    if d.get("modus") not in ("insel", "heimnetz"):
        raise M.Meldung("netz_eingabe")
    if d["modus"] == "insel":
        ssid, pw = str(d.get("ssid") or "").strip(), str(d.get("passwort") or "")
        if not 1 <= len(ssid.encode()) <= 32 or not ssid.isprintable():
            raise M.Meldung("netz_ssid")
        if (pw or not KOMPAKT.insel()) and not (12 <= len(pw) <= 63 and pw == pw.strip() and all(" " <= c <= "~" for c in pw)):
            raise M.Meldung("netz_passwort")
        a = {"art": "netz", "modus": "insel", "ssid": ssid, "pw": pw}
    else:
        a = {"art": "netz", "modus": "heimnetz", "wlan": str(d.get("wlan") or "").strip(), "wlan_pw": str(d.get("wlan_passwort") or "")}
    antwort = KOMPAKT.bote(a, 40)
    if antwort is None:
        raise M.Meldung("netz_werkzeug")
    if not antwort.get("ok"):
        raise M.Meldung(NETZ_FEHLER.get(antwort.get("code"), "netz_eingabe"))
    return {}


def update_info():
    st = staende()
    return {"ok": True, "moeglich": updates_moeglich(), "betrieb": "container" if CONTAINER else "lxc", "version": VERSION,
            "neue_version": zustand.get("neue_version"), "vorher": st[0]["version"] if st else None, "staende": st,
            "letzte": update_status(),
            "pruefung": update_status("pruefen"), "anfrage_offen": os.path.exists(UPDATE_ANFRAGE)}


def update_auto_schleife():
    """Täglich prüfen; im Wartungsfenster, wenn niemand zuschaut, je nach Einstellung automatisch aktualisieren
    (SignageCast vor dem System, höchstens eine Aktion pro Durchlauf, jede Art einmal pro Tag)."""
    time.sleep(120)
    erledigt = {}
    while True:
        try:
            if updates_moeglich():
                u = einst()["updates"]
                p = update_status("pruefen") or {}
                alt = time.time() - os.path.getmtime(os.path.join(DATEN, "aktualisierung-pruefen.json")) if p else 1e9
                heute = time.strftime("%Y-%m-%d")
                jetzt = time.strftime("%H:%M")
                im_fenster = u["fenster_von"] <= jetzt < u["fenster_bis"] if u["fenster_von"] < u["fenster_bis"] \
                    else (jetzt >= u["fenster_von"] or jetzt < u["fenster_bis"])
                if alt > 20 * 3600:
                    update_anfragen("pruefen")
                elif im_fenster and zuschauer() == 0:
                    pakete = p.get("pakete") or []
                    if u["signagecast"] == "auto" and zustand.get("neue_version") and erledigt.get("signagecast") != heute:
                        erledigt["signagecast"] = heute
                        update_anfragen("signagecast")
                    elif u["system"] == "auto" and pakete and erledigt.get("system") != heute:
                        erledigt["system"] = heute
                        update_anfragen("system")
                    elif u["system"] == "sicherheit" and any(x.get("sicherheit") for x in pakete) and erledigt.get("system") != heute:
                        erledigt["system"] = heute
                        update_anfragen("sicherheit")
        except Exception:
            pass                                  # z. B. „läuft bereits“ – beim nächsten Durchlauf erneut
        time.sleep(60)


def update_schleife():
    """Einmal am Tag nachsehen, ob es auf GitHub eine neuere Version gibt (nur Hinweis, installiert nichts)."""
    import urllib.request
    while True:
        try:
            req = urllib.request.Request(f"https://api.github.com/repos/{PROJEKT}/releases/latest",
                                         headers={"User-Agent": radio.UA["User-Agent"], "Accept": "application/vnd.github+json"})
            tag = json.load(urllib.request.urlopen(req, timeout=15)).get("tag_name", "")
            zahlen = lambda v: tuple(int(x) for x in re.findall(r"\d+", v)[:3])
            zustand["neue_version"] = tag if tag and zahlen(tag) > zahlen(VERSION) else None
        except Exception:
            pass
        time.sleep(86400)


ABLAGE = {}                                       # id -> (gültig bis, Dateiname, Typ, Inhalt) – Downloads aus dem Browser
ABLAGE_S, ABLAGE_MAX = 300, 3
ABLAGE_TYPEN = ("application/json", "text/markdown", "text/csv")   # text/csv seit 0.84 (Wiedergabeberichte)


def ablegen(name, typ, inhalt):
    """Datei, die die Verwaltung erzeugt (Layout-Export, KI-Anleitung), kurz ablegen und einmal als echten Download
    ausliefern – Safari lädt in der Cockpit-Verwaltung keine im Browser erzeugten Dateien (blob:) herunter (0.40.1)."""
    name = str(name or "")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,120}", name) or typ not in ABLAGE_TYPEN or not isinstance(inhalt, str):
        raise E.Fehler("ungültige Datei")
    jetzt = time.time()
    for k in [k for k, x in ABLAGE.items() if x[0] < jetzt] + sorted(ABLAGE, key=lambda k: ABLAGE[k][0])[:max(0, len(ABLAGE) - ABLAGE_MAX + 1)]:
        ABLAGE.pop(k, None)
    aid = secrets.token_urlsafe(16)
    ABLAGE[aid] = (jetzt + ABLAGE_S, name, typ, inhalt.encode())
    return aid


# ---------- Änderungsprotokoll (seit 0.38) ----------
def verwaltung_wer(handler):
    """Wer in der Verwaltung angemeldet ist: Cockpit schickt den Benutzernamen mit (nur zur Anzeige – zugreifen darf
    ohnehin nur die angemeldete Verwaltung), im Container gibt es nur einen Zugang."""
    return PR.wer_pruefen(handler.headers.get("X-SignageCast-Benutzer"))


PROTOKOLL_PFADE = {                                # Pfad -> Kennung der Aktion (die Verwaltung übersetzt sie)
    "/api/fernnetz": "fernnetz",
    "/api/einstellungen": "einstellungen", "/api/medien/teil": "medien_neu", "/api/webhook/neu": "webhook_neu", "/api/medien/loeschen": "medien_loeschen",
    "/api/fernseher/schalten": "schalten", "/api/fernseher/nach-einschalten": "nach_einschalten",
    "/api/updates/anfrage": "update", "/api/sicherung/erstellen": "sicherung_erstellen", "/api/sicherung/loeschen": "sicherung_loeschen",
    "/api/sicherung/zip": "sicherung_einspielen", "/api/sicherung": "sicherung_einspielen", "/api/quellen/datei": "quelle_datei",
    "/api/kategorien/loeschen": "kategorie_loeschen", "/api/streams": "stream_neu", "/api/suche/starten": "suche",
    "/api/radio/sender": "radio_neu", "/api/aktion/seite-neu-laden": "seite_neu_laden", "/api/aktion/kette-neu-starten": "kette_neu",
    "/api/aktion/ton-neu": "ton_neu", "/api/layouts/wiederherstellen": "layout_wiederherstellen", "/api/pult/stimme-laden": "stimme_laden",
    "/api/pult/probe": "probedurchsage", "/api/player/neu": "player_neu", "/api/player/koppeln": "player_koppeln", "/api/player/ablehnen": "player_ablehnen",
    "/api/player/einstellungen": "player_einstellungen", "/api/player/wlan-vergessen": "player_wlan", "/api/player/sammel-image": "player_image",
    "/api/meldung": "meldung", "/api/layout-vorrang": "layout", "/api/durchsage": "durchsage",
    "/api/ki/neu": "ki_neu", "/api/ki/entfernen": "ki_entfernen", "/api/konten": "konten",
    "/api/galerie/ordner": "galerie_ordner", "/api/galerie/loeschen": "galerie_loeschen", "/api/galerie/ordnen": "galerie_ordnen",
    "/api/galerie/umbenennen": "galerie_umbenennen",
    "/api/speicherorte": "speicherorte", "/api/speicherorte/holen": "medien_neu", "/api/galerie/abgleichen": "galerie_abgleichen",
    "/api/mediathek/datei": "mt_datei", "/api/mediathek/loeschen": "mt_loeschen", "/api/mediathek/zur-galerie": "mt_galerie",
    "/api/gruppen": "gruppe", "/api/gruppen/sammel": "gruppe_sammel",
}
PROTOKOLL_MUSTER = [                               # (Muster, Kennung) – Kennung mit {0} = erste Gruppe
    (re.compile(r"/api/streams/([\w-]{11}|UC[\w-]{22})(?:/([a-z-]+))?"), "stream_{1}"),
    (re.compile(r"/api/abgelehnt/([\w-]{11}|UC[\w-]{22})/freigeben"), "stream_freigeben"),
    (re.compile(r"/api/radio/sender/([a-z0-9]{4,12})(?:/(entfernen))?"), "radio_{1}"),
    (re.compile(r"/api/einspieler/([a-z0-9]{4,12})/jetzt"), "einspieler_jetzt"),
    (re.compile(r"/api/player/([0-9a-f]{8})/terminal/(start|ende)"), "terminal_{1}"),       # nie die Eingaben („ein“)
    (re.compile(r"/api/player/([0-9a-f]{8})/(aendern|entfernen|befehl|wlan|image|link-neu)"), "player_{1}"),
    (re.compile(r"/api/player/([0-9a-f]{8})/(samsung)"), "player_{1}"),
]
EINST_BEREICHE_STILL = {"assistent_fertig"}        # zählt nicht als Änderung


def protokoll_verwaltung(handler, p, d, antwort):
    """Erfolgreiche Änderung aus der Verwaltung ins Protokoll – nur Art und Bereich, nie Werte (keine Geheimnisse)."""
    aktion, detail = PROTOKOLL_PFADE.get(p), ""
    if not aktion:
        for muster, k in PROTOKOLL_MUSTER:
            m = muster.fullmatch(p)
            if m:
                aktion = k.format(*m.groups()).replace("_None", "_aendern")
                break
    if not aktion:
        return
    if p == "/api/medien/teil" and not d.get("fertig"):
        return
    extra = handler.protokoll_detail or {}
    aktion = extra.get("aktion") or aktion
    dinge = list(extra.get("dinge") or [])          # seit 0.66: betroffene Dinge für den Verlauf
    if d.get("tv") and fernseher(str(d["tv"])):
        dinge.append("kanal:" + str(d["tv"]))
    m = re.search(r"/api/player/([0-9a-f]{8})", p)
    if m:
        dinge.append("geraet:" + m.group(1))
    if isinstance(antwort, dict) and re.fullmatch(r"[0-9a-f]{8}", str(antwort.get("geraet") or "")):
        dinge.append("geraet:" + antwort["geraet"])    # neu angelegt oder gekoppelt
    if aktion.startswith("galerie"):
        gid = d.get("ordner") or d.get("id") or (antwort.get("id") if isinstance(antwort, dict) else "")
        if gid:
            dinge.append("galerie:" + str(gid))
    m = re.fullmatch(r"/api/einspieler/([a-z0-9]{4,12})/jetzt", p)
    if m:
        dinge.append("einspieler:" + m.group(1))
    if aktion == "einstellungen":
        teile = sorted(k for k in d if k not in EINST_BEREICHE_STILL and k != "layouts")
        detail = ", ".join(teile)
        lay = extra.get("layouts") or {}
        for k in ("neu", "geaendert", "geloescht"):
            if lay.get(k):
                detail += ("; " if detail else "") + f"layouts.{k}: " + ", ".join(lay[k])
        if not detail:
            return                                 # nichts geändert (z. B. Layouts unverändert gespeichert)
    elif extra.get("text"):
        detail = extra["text"]
    elif d.get("tv") and fernseher(str(d["tv"])):
        detail = fernseher(str(d["tv"]))["name"] + (" – an" if d.get("an") is True else " – aus" if d.get("an") is False else "")
    elif aktion.startswith("stream"):
        sid = re.sub(r"^/api/(streams|abgelehnt)/?", "", p).split("/")[0] or ""
        x = streams.alle()["streams"].get(sid) if sid else None
        detail = (x or {}).get("name") or (antwort.get("stream") or {}).get("name") or sid
    elif aktion == "update":
        detail = str(d.get("aktion", ""))[:30]
    elif aktion.startswith(("player_", "terminal_")):
        m = re.search(r"/api/player/([0-9a-f]{8})", p)
        g = next((g for g in PL.daten["geraete"] if m and g["id"] == m.group(1)), None)
        detail = g["name"] if g else ""
    PROTOKOLL.eintragen(verwaltung_wer(handler), "verwaltung", aktion, detail, dinge=dinge)


def geaenderte_dinge(art, alt, neu):
    """Kennungen der Dinge, die neu, geändert oder gelöscht sind (Listen von dicts mit "id") -> ["art:id", …]."""
    a, n = {x["id"]: x for x in alt}, {x["id"]: x for x in neu}
    return [f"{art}:{k}" for k in sorted(set(a) | set(n)) if a.get(k) != n.get(k)]


# ---------- System ----------
def cpu_schleife():
    def lese():
        w = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        return sum(w), w[3] + w[4]
    a = lese()
    while True:
        time.sleep(5)
        b = lese()
        ges, leer = b[0] - a[0], b[1] - a[1]
        zustand["cpu"] = round(100 * (ges - leer) / ges, 1) if ges else None
        a = b


def todo_warnungen(e):
    """Warnungen für „Zu erledigen“ (seit 0.35 hier statt in der Verwaltung): Kennung + Werte für den Text. Die Kennung
    braucht die Prüfschleife, um ausgeblendete Warnungen wieder freizugeben, sobald das Problem weg war."""
    w = []
    if e["ha"]["url"] and zustand["ha_fehler"] is not None:
        w.append({"key": "ha"})
    w += [{"key": "bildrate:" + t["id"], "name": t["name"]} for t in bildrate_niedrig(e)]
    a = streams.allgemein_aktiv()
    if a:
        w.append({"key": "allgemein", "grund": a["grund"], "seit": a["seit"]})
    w += [{"key": "doppelt:" + t["id"], "name": t["name"]} for t in doppelt_hoch(e)]
    w += [{"key": "player:" + g["id"], "name": g["name"]} for g in PL.daten["geraete"] if PL.gesehen(g["id"]) and not PL.online(g["id"])]
    from api_geraete import stimmung_hinweise              # seit 0.93: Clip der Stimmung nicht abspielbar (Gerät zeigt Standbild)
    w += [{"key": "stimmung:" + g["id"], "name": g["name"]} for g in PL.daten["geraete"] if "sti_fehler" in stimmung_hinweise(g)]
    wartet = PL.wartend()                                  # seit 0.70: Gerät zeigt einen Code und wartet aufs Annehmen
    if wartet:
        w.append({"key": "geraet_wartet", "anzahl": len(wartet), "modell": wartet[-1]["modell"]})
    if DB.zustand["integritaet"]:                          # seit 0.79: Prüfung der Datenbank beim Start
        w.append({"key": "datenbank", "grund": DB.zustand["integritaet"]})
    if DB.zustand["uebernahme"]:                           # seit 0.79: JSON-Dateien nicht übernommen (alles bleibt wie bisher)
        w.append({"key": "datenbank_umzug", "grund": DB.zustand["uebernahme"]})
    if (zustand.get("sicherung_auto") or {}).get("fehler") or (zustand.get("sicherung_auto") or {}).get("ziel_ok") is False:
        w.append({"key": "sicherung_fehler"})
    if any(any((x.get("ergebnis") or {}).values()) for x in melder.letzte or []):
        w.append({"key": "bn_fehler"})
    if e["anzeige"]["wetter_quelle"] == "met" and met.fehler:
        w.append({"key": "wetter"})
    if NETZ.offline and not KOMPAKT.insel():               # seit 0.38; im Inselbetrieb (0.98) ist „kein Internet“ gewollt
        w.append({"key": "internet", "seit": time.strftime("%H:%M", time.localtime(NETZ.offline_seit))})
    w += [{"key": "bild:" + t["id"], "name": t["name"], "befund": ausgabe_massnahme[t["id"]]["befund"]}
          for t in e["fernseher"] if ausgabe_massnahme.get(t["id"])]
    for art in ("pi", "pc"):                               # seit 0.47: Grundimage älter als SignageCast → neu laden
        alt = PL.basis_veraltet(VERSION, art)
        if alt:
            w.append({"key": f"player_basis:{art}:{VERSION}", "art": art, "alt": alt, "neu": VERSION})
    for o in ORTE.orte:                                    # seit 0.48: Speicherort beim letzten Zugriff nicht erreichbar
        z = ORTE.zustand.get(o["id"])
        if o["art"] == "usb" and not USBS.eingebunden(o["adresse"]):
            # seit 0.87: USB-Datenträger abgezogen (oder nicht einzubinden) – nichts wird gelöscht, Medien laufen weiter
            w.append({"key": "usb:" + o["id"], "name": o["name"], "fehler": (USBS.geraet(o["adresse"]) or {}).get("fehler") or ""})
            continue
        if z and not z["ok"]:
            w.append({"key": "speicherort:" + o["id"], "name": o["name"], "fehler_m": z["fehler_m"]})
    if not KOMPAKT.insel() and not KOMPAKT.uhr_abgeglichen():   # Inselbetrieb: eigener Hinweis oben; sonst seit 0.86 (Kompakt-Image ohne Echtzeituhr)
        w.append({"key": "uhrzeit", "plan": KOMPAKT.plan_uhrzeit()})
    dr = KOMPAKT.drosselung() if KOMPAKT.aktiv() else None
    if dr and (dr["jetzt"] or dr["seit_start"]):           # seit 0.86: jetzt oder seit dem Start (dann ruckelte es vielleicht)
        w.append({"key": "pi_strom", "jetzt": dr["jetzt"], "seit_start": dr["seit_start"]})
    sp = SP.lage(DATEN)                                    # seit 0.45: gelb = Hinweis, rot = Uploads gesperrt
    if sp["stufe"] != "gruen":
        w.append({"key": "speicher", "stufe": sp["stufe"], "frei": SP.gb(sp["frei"]), "reserve": SP.gb(sp["reserve"])})
    return w


def probleme(e):
    """Seit 0.88 (UI-Regel Punkt 21): Problem je Ding für das Warnsymbol an jedem Verweis. Schlüssel "<art>:<kennung>",
    Wert {"text", "fehler_m" (zum Übersetzen), "ursache": Adresse in der Verwaltung, die direkt zur Ursache führt}.
    Nur aus vorhandenen Zuständen – nichts wird dafür neu abgefragt."""
    p = {}

    def neu(schluessel, text, ursache, fehler_m=None):
        p[schluessel] = {"text": str(text)[:200], "fehler_m": fehler_m, "ursache": ursache}

    def meldung(schluessel, code, ursache, **w):
        m = M.Meldung(code, **w)
        neu(schluessel, str(m), ursache, M.als_dict(m))
    orte_kaputt = {}
    for o in ORTE.orte:
        z = ORTE.zustand.get(o["id"])
        if o["art"] == "usb" and not USBS.eingebunden(o["adresse"]):
            meldung("speicherort:" + o["id"], "so_usb_fehlt", "speicherorte/" + o["id"])
        elif z and not z["ok"]:
            neu("speicherort:" + o["id"], (z.get("fehler_m") or {}).get("code") or "Fehler", "speicherorte/" + o["id"], z.get("fehler_m"))
        if "speicherort:" + o["id"] in p:
            orte_kaputt[o["id"]] = p["speicherort:" + o["id"]]
    st = qn.status() if qn else {}
    for q in e["quellen"]:
        s = st.get(q["id"]) or {}
        if q.get("aktiv") and s.get("fehler"):
            ort = (q.get("speicherort") or {}).get("ort") if q.get("herkunft") == "speicherort" else None
            if ort in orte_kaputt:                  # die eigentliche Ursache ist der Speicherort
                p["quelle:" + q["id"]] = dict(orte_kaputt[ort])
            else:
                neu("quelle:" + q["id"], s["fehler"], "quellen/" + q["id"], s.get("fehler_m"))
    # Google-Bewertungen (seit 0.89): fehlt der Schlüssel oder stimmt er nicht, ist er die Ursache (Karte „Google“ unter
    # Datenquellen) – nicht die einzelne Quelle
    google = [q for q in e["quellen"] if q.get("art") == "google" and q.get("aktiv")]
    if google:
        code = "g_ohne_schluessel" if not (e.get("google") or {}).get("schluessel") else next(
            (c for q in google if (c := ((st.get(q["id"]) or {}).get("fehler_m") or {}).get("code")) in BW.SCHLUESSEL_FEHLER), None)
        if code:
            meldung("schluessel:google", code, "quellen")
            for q in google:
                p["quelle:" + q["id"]] = dict(p["schluessel:google"])
    for o in e["galerie"]["ordner"]:
        if o.get("quelle"):
            a = abgleich_status(o["id"]) or {}
            if o["quelle"].get("ort") in orte_kaputt:
                p["galerie:" + o["id"]] = dict(orte_kaputt[o["quelle"]["ort"]])
            elif a.get("fehler_m"):
                neu("galerie:" + o["id"], a["fehler_m"].get("code") or "Fehler", "galerie/" + o["id"], a["fehler_m"])
    for x in e["einspieler"]:
        f = (zustand.get("einspieler") or {}).get(x["id"], {})
        if x.get("aktiv") and f.get("fehler"):
            neu("einspieler:" + x["id"], f["fehler"], "einspieler/" + x["id"], f.get("fehler_m"))
    for g in PL.daten["geraete"]:
        if PL.gesehen(g["id"]) and not PL.online(g["id"]):
            meldung("geraet:" + g["id"], "pr_offline", "player/" + g["id"])
    api = (getattr(streams, "status", None) or {}).get("api") or {}
    if e["suche"].get("api_schluessel") and api.get("fehler") in YT_FEHLER and YT_FEHLER[api["fehler"]] in (
            "yt_ungueltig", "yt_nicht_aktiviert", "yt_kontingent", "yt_gesperrt"):
        code = YT_FEHLER[api["fehler"]]
        meldung("schluessel:youtube", code, "automatik", grund=api["fehler"])
        for k in e["kategorien"]:                   # Themen mit Suchbegriffen hängen am Schlüssel
            if k.get("begriffe"):
                p["kategorie:" + k["id"]] = dict(p["schluessel:youtube"])
    return p


def todo_schleife():
    """Ausgeblendete Warnungen freigeben, sobald das Problem weg war. Erst 5 min nach dem Start: vorher sind HA, Wetter
    und Player noch nicht geprüft und sähen „in Ordnung“ aus."""
    time.sleep(300)
    while True:
        try:
            weg = TODO.pruefen({x["key"] for x in todo_warnungen(einst())}, zustand.get("neue_version"))
            if weg:
                print("Zu erledigen: wieder eingeblendet:", ", ".join(weg), flush=True)
        except Exception as f:                  # nie die Schleife verlieren
            print("Zu erledigen:", repr(f), flush=True)
        time.sleep(60)


def status():
    m = {}
    for z in open("/proc/meminfo"):
        k, w = z.split(":")
        m[k] = int(w.split()[0])
    sv = os.statvfs(DATEN if os.path.isdir(DATEN) else "/")   # seit 0.45 das Datenverzeichnis (Docker: das Volume)
    e = einst()
    return {"schalten": schalten_stand, "speicher": SP.lage(DATEN),
        "version": VERSION, "zeit": time.strftime("%Y-%m-%d %H:%M:%S"),
        "neue_version": zustand.get("neue_version"), "projekt": f"https://github.com/{PROJEKT}",
        "wetter": {"quelle": e["anzeige"]["wetter_quelle"], "abruf": met.abruf, "fehler": met.fehler, "fehler_m": met.fehler_m,
                   "jetzt": met.aktuell() if e["anzeige"]["wetter_quelle"] == "met" else None},
        "zeit_quelle": dict(zustand.get("zeit") or {}, zeitzone=wirksame_zeitzone(), system_zeitzone=system_zeitzone()),
        "cpu_prozent": zustand["cpu"], "last": os.getloadavg(), "kerne": os.cpu_count(),
        "ram_mb": {"gesamt": m["MemTotal"] // 1024, "frei": m["MemAvailable"] // 1024},
        "platte_gb": {"gesamt": round(sv.f_blocks * sv.f_frsize / 1e9, 1), "frei": round(sv.f_bavail * sv.f_frsize / 1e9, 1)},
        "laufzeit_s": int(time.time() - START) if CONTAINER else int(float(open("/proc/uptime").read().split()[0])),
        "betrieb": "container" if CONTAINER else "lxc", "kodierung": zustand.get("kodierung"),
        "stream": {"zuschauer": zuschauer(), "adresse_port": HLS_PORT},
        "benachrichtigung": melder.letzte,
        "sicherung_auto": zustand.get("sicherung_auto"),
        "allgemein": streams.allgemein_aktiv(),
        "doppelt_hoch": [t["name"] for t in doppelt_hoch(e)],
        "bildrate_niedrig": [t["name"] for t in bildrate_niedrig(e)],
        "todo_warn": todo_warnungen(e), "todo_aus": TODO.liste(),
        "netz": NETZ.stand(),                                       # seit 0.38
        "fernseher": [fernseher_status(t) for t in e["fernseher"]],
        "player": [{"id": g["id"], "name": g["name"], "online": PL.online(g["id"]), "gesehen": PL.gesehen(g["id"])}
                   for g in PL.daten["geraete"]],
        "ha": {"ok": zustand["ha_fehler"] is None, "fehler": zustand["ha_fehler"], "url": e["ha"]["url"],
               "code": (zustand.get("ha_fehler_code") or (None, None))[0], "detail": (zustand.get("ha_fehler_code") or (None, None))[1]},
        "liste": streams.status, "anzahl_in_rotation": len(streams.liste),
        # Zeiten als Zahlen – den Text setzt die Verwaltung in ihrer Sprache
        "aufgaben": [{"name": "streamliste", "alle_s": 300},
                     {"name": "suche", "wann": e["suche"]["uhrzeit"] if e["suche"]["aktiv"] else None,
                      "zuletzt": streams.status.get("suche")},
                     {"name": "wache", "alle_s": 10, "nur_stream": True}],
    }


def fernseher_status(t):
    w = zustand["wache"].get(t["id"])
    sender = next((x["name"] for x in einst()["radio"]["sender"] if x["id"] == t["radio_sender"]), None)
    return {"id": t["id"], "name": t["name"], "laeuft": kette_laeuft(t["id"]), "wache": w,
            "aktuell": {"video_id": w["id"], "name": next((x["name"] for x in streams.liste if x["video_id"] == w["id"]), w["id"])}
            if w else None, "ton": t["ton"], "sender": sender if t["ton"] == "radio" else None, "video": t["video"],
            "layout": layout_fuer(t)["name"],
            "radio_neu_verbunden": zustand.get("radio_neu", {}).get(t["id"], 0),
            "encoder": encoder_fuer(t), "kodier_fehler": zustand["kodier_fehler"].get(t["id"]),
            "bild": AUSGABE.befund(t["id"]) if kette_laeuft(t["id"]) else "",                  # seit 0.38: Bildprüfung
            "pult_layout": (lambda v: {"name": layout_fuer(t)["name"], "bis": int(v["bis"]), "von": v["von"]}
                            if v and v["bis"] > time.time() else None)(layout_vorrang.get(t["id"]))}


def eigene_ip():
    """IP, mit der der Container HA erreicht – die muss HA als vertrauenswürdig kennen. Im Docker-Container sieht HA
    die IP des Hosts (NAT): die steht in SC_HOST_IP; ohne sie nimmt die Verwaltung die Adresse aus dem Browser."""
    if os.environ.get("SC_HOST_IP"):
        return os.environ["SC_HOST_IP"]
    if CONTAINER and not os.environ.get("SC_HOST_NETZ"):
        return None
    try:
        host = urllib.parse.urlparse(einst()["ha"]["url"]).hostname
        port = urllib.parse.urlparse(einst()["ha"]["url"]).port or 8123
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((socket.gethostbyname(host), port))
            return s.getsockname()[0]
    except Exception:
        return None


def speicher_bericht():
    """Einstellungen → System → Speicher (seit 0.45): Lage des Datenverzeichnisses und Belegung je Bereich (höchstens einmal je Minute gezählt)."""
    bereiche = {"galerie": os.path.join(DATEN, "galerie"), "medien": MEDIEN, "pdf": PDF_ORDNER, "bilder": BILDER,
                "sicherungen": SICHERUNGEN, "einspieler": EINSPIELER, "quelldateien": Q.DATEIEN,
                "player": PL.ORDNER, "protokolle": [os.path.join(DATEN, "wache"), os.path.join(DATEN, "protokoll.json")] + [os.path.join(DATEN, "signagecast.db" + e) for e in ("", "-wal")]}
    return {"lage": SP.lage(DATEN), "bereiche": SP.belegung(bereiche), "pfad": DATEN}


class SystemRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_status(self, pfad, q):
        return self.antwort(200, status())

    def get_ablage(self, pfad, q):
        # einmal abholen (seit 0.40.1)
        x = ABLAGE.pop((q.get("id") or [""])[0], None)
        if not x or x[0] < time.time():
            return self.antwort(404, {"ok": False})
        return self.herunterladen(x[3], x[1], x[2] + "; charset=utf-8")

    def get_speicher(self, pfad, q):
        # seit 0.45: Einstellungen → System → Speicher
        return self.antwort(200, dict(speicher_bericht(), ok=True))

    def get_protokoll(self, pfad, q):
        # seit 0.38; seit 0.66 ?ding=kanal:tv für den Verlauf eines Dings
        ding = (q.get("ding") or [""])[0]
        if ding and not PR.DING.fullmatch(ding):
            return self.antwort(400, {"ok": False})
        return self.antwort(200, {"ok": True, "eintraege": PROTOKOLL.liste(ding=ding or None), "zuletzt": PROTOKOLL.zuletzt()})

    def get_leistung(self, pfad, q):
        return self.antwort(200, {"ok": True, "letzte": zustand.get("leistung"), "geraete": zustand.get("leistung_geraete", []),
                                  "port": WEBHOOK_PORT, "eigene_ip": eigene_ip()})

    def get_zeitzonen(self, pfad, q):
        import zoneinfo
        return self.antwort(200, {"zeitzonen": sorted(zoneinfo.available_timezones()), "system": auto_zeitzone()})

    def get_updates(self, pfad, q):
        return self.antwort(200, update_info())

    def get_wache(self, pfad, q):
        n = min(int((q.get("n") or ["60"])[0]), 2000)
        datei = os.path.join(wache.ORDNER, time.strftime("%Y-%m-%d") + ".jsonl")
        try:
            zeilen = open(datei).readlines()[-n:]
        except OSError:
            zeilen = []
        return self.antwort(200, [json.loads(z) for z in zeilen])

    def get_unbekannt(self, pfad, q):
        return self.antwort(404, {"ok": False})

    def post_todo_aus(self, p, d):
        # „Zu erledigen“: Eintrag aus-/wieder einblenden (seit 0.35)
        if not (TODO.ausblenden if p.endswith("/aus") else TODO.einblenden)(d.get("key")):
            raise M.Meldung("todo_unbekannt")
        return {"todo_aus": TODO.liste()}

    def post_leistung_test(self, p, d):
        # ca. 10 s messen (läuft im eigenen Anfrage-Thread)
        return {"ergebnis": leistung_test()}

    def get_probleme(self, pfad, q):
        # seit 0.88: Probleme je Ding (Warnsymbole an Verweisen, Seitenpanel)
        return self.antwort(200, {"ok": True, "probleme": probleme(einst())})

    def get_kompakt(self, pfad, q):
        return self.antwort(200, kompakt_info())

    def post_kompakt(self, p, d):
        return kompakt_setzen(d)

    def get_kompakt_netzwerk(self, pfad, q):
        return self.antwort(200, netz_info())

    def post_kompakt_netzwerk(self, p, d):
        return netz_setzen(d)

    def post_updates_anfrage(self, p, d):
        update_anfragen(str(d.get("aktion", "")))
        return {}

    def post_ablage(self, p, d):
        # Datei der Verwaltung zum Herunterladen ablegen (seit 0.40.1)
        return {"id": ablegen(d.get("name"), d.get("typ"), d.get("inhalt"))}

    def post_unbekannt(self, p, d):
        raise KeyError(p)


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/status'], 0, 'get_status'),
    ('GET', 'exakt', ['/api/ablage'], 5, 'get_ablage'),
    ('GET', 'exakt', ['/api/speicher'], 11, 'get_speicher'),
    ('GET', 'exakt', ['/api/protokoll'], 12, 'get_protokoll'),
    ('GET', 'exakt', ['/api/leistung'], 18, 'get_leistung'),
    ('GET', 'exakt', ['/api/zeitzonen'], 24, 'get_zeitzonen'),
    ('GET', 'exakt', ['/api/updates'], 40, 'get_updates'),
    ('GET', 'exakt', ['/api/wache'], 45, 'get_wache'),
    ('GET', 'exakt', ['/api/kompakt'], 45, 'get_kompakt'),
    ('GET', 'exakt', ['/api/kompakt/netzwerk'], 45, 'get_kompakt_netzwerk'),
    ('GET', 'exakt', ['/api/probleme'], 45, 'get_probleme'),
    ('GET', 'rest', [], 46, 'get_unbekannt'),
    ('POST', 'exakt', ['/api/todo/aus', '/api/todo/ein'], 7, 'post_todo_aus'),
    ('POST', 'exakt', ['/api/leistung/test'], 9, 'post_leistung_test'),
    ('POST', 'exakt', ['/api/updates/anfrage'], 29, 'post_updates_anfrage'),
    ('POST', 'exakt', ['/api/ablage'], 45, 'post_ablage'),
    ('POST', 'exakt', ['/api/kompakt'], 45, 'post_kompakt'),
    ('POST', 'exakt', ['/api/kompakt/netzwerk'], 45, 'post_kompakt_netzwerk'),
    ('POST', 'rest', [], 67, 'post_unbekannt'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_einstellungen import melder   # noqa: E402
from api_kanaele import schalten_stand   # noqa: E402
from api_medien import EINSPIELER, MEDIEN, PDF_ORDNER   # noqa: E402
from api_sicherung import SICHERUNGEN   # noqa: E402
from kern import einst_sperre, BILDER, CONTAINER, HLS_PORT, NETZ, ORTE, PROJEKT, PROTOKOLL, START, TODO, VERSION, einst, fernseher, layout_fuer, layout_vorrang, met, qn, streams, zustand   # noqa: E402
from api_live import YT_FEHLER   # noqa: E402
from api_speicherorte import abgleich_status   # noqa: E402
from kette import AUSGABE, ausgabe_massnahme, bildrate_niedrig, doppelt_hoch, encoder_fuer, kette_laeuft, leistung_test, zuschauer   # noqa: E402
from tvseite import auto_zeitzone, system_zeitzone, wirksame_zeitzone   # noqa: E402
from webhook import WEBHOOK_PORT   # noqa: E402
