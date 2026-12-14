# SignageCast – Datendienst, Ding „Kanäle“: Meldung, Durchsage, Notfall, Layout-Vorrang, Fernseher schalten.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import json, os, secrets, threading, time, wache
from streams import DATEN
from ha import HAFehler
import aufruf as AR
import durchsage as DS
import gruppen as GR
import jsondatei as JD
import meldung as M


def meldung_fuer(tv_id):
    """Laufschrift-Meldung: vom Pult (seit 0.38, je Fernseher) vor der aus dem Webhook."""
    p = zustand.get("meldung_pult")
    if p and p["bis"] > time.time() and tv_id in p["tvs"]:
        return {"text": p["text"], "stil": p["stil"], "bis": p["bis"]}
    m = zustand.get("meldung_extern")
    if not m or m["bis"] < time.time() or (m.get("tv") and m["tv"] != tv_id):
        return None
    return {"text": m["text"], "stil": m["stil"], "bis": m["bis"]}


def meldung_setzen(tvs, text, dauer_s, stil, von):
    """Laufschrift-Meldung auf den Fernsehern tvs (Pult seit 0.38, Verwaltung/MCP seit 0.39)."""
    text = " ".join(str(text or "").split())[:200]
    alle = {t["id"] for t in einst()["fernseher"]}
    tvs = [x for x in tvs if x in alle]
    if not text or not tvs:
        raise M.Meldung("d_text_tv")
    zustand["meldung_pult"] = {"text": text, "bis": time.time() + max(60, min(12 * 3600, int(dauer_s or 3600))), "tvs": tvs,
                               "von": str(von)[:40], "stil": "warnung" if stil == "warnung" else "info"}


def meldung_beenden(tvs):
    mp = zustand.get("meldung_pult")
    if mp:
        mp["tvs"] = [x for x in mp["tvs"] if x not in tvs]


def vorrang_setzen(tvs, layout_id, minuten, von):
    """Layout vorübergehend zeigen (vor Zeitplan und Karussell); Pult seit 0.38, Verwaltung/MCP seit 0.39."""
    l = next((x for x in einst()["layouts"] if x["id"] == layout_id), None)
    alle = {t["id"] for t in einst()["fernseher"]}
    tvs = [x for x in tvs if x in alle]
    if not l or not tvs:
        raise M.Meldung("d_text_tv")
    minuten = max(5, min(12 * 60, int(minuten or 60)))
    for x in tvs:
        layout_vorrang[x] = {"layout": l["id"], "bis": time.time() + minuten * 60, "von": str(von)[:40]}
    schalten_neu.set()                            # war der Fernseher im Zeitplan „schwarz“: einschalten
    return l, minuten


def vorrang_beenden(tvs):
    for x in tvs:
        layout_vorrang.pop(x, None)
    schalten_neu.set()


def tv_namen(ids):
    return ", ".join(t["name"] for t in einst()["fernseher"] if t["id"] in ids)


# ---------- Durchsagen (seit 0.19) ----------
# Nur im Arbeitsspeicher: laufende Durchsagen und „Zuletzt“ (höchstens 10, 2 Stunden) – Namen werden nirgends gespeichert.
durchsagen = []                                   # [{id, text, tvs, bis, audio, zeit, von, t}]
pult_sitzungen = {}                               # token -> {zugang, bis}


def durchsagen_aktiv():
    jetzt = time.time()
    durchsagen[:] = [x for x in durchsagen if jetzt - x["t"] < 7200][:10]
    DS.aufraeumen({x["id"] for x in durchsagen if x["bis"] > jetzt})
    return [x for x in durchsagen if x["bis"] > jetzt]


def durchsage_senden(text, tvs, vorlesen, gong, dauer, von):
    text = " ".join(str(text).split())[:200]
    if not text or not tvs:
        raise M.Meldung("d_text_tv")
    p, did = einst()["pult"], secrets.token_hex(6)
    audio = []
    if vorlesen:
        if not DS.bereit(p["stimme"]):
            raise M.Meldung("d_stimme_fehlt")
        DS.sprechen(text, p["stimme"], did, mit_gong=gong); audio.append(f"/durchsage/{did}.wav")
    durchsagen.insert(0, {"id": did, "text": text, "tvs": list(tvs), "bis": time.time() + dauer, "audio": audio,
                          "zeit": time.strftime("%H:%M"), "von": von, "t": time.time()})
    durchsagen_aktiv()
    ds_melden()
    return did


# Seit 0.29 holt die TV-Seite Durchsagen und Notfall-Vollbild per Long-Polling: die Anfrage wartet, bis sich etwas
# ändert (höchstens 20 s) – statt alle 2 s zu fragen. Jede Änderung weckt die wartenden Anfragen.
ds_aenderung = threading.Condition()


def ds_melden():
    with ds_aenderung:
        ds_aenderung.notify_all()


def aufruf_cfg():
    """Einstellungen des Aufrufsystems (seit 0.83) samt Stimme des Pults."""
    p = einst()["pult"]
    return dict(p["aufruf"], stimme=p["stimme"], sprache=einst()["sprache"] or "de")


AR.bei_aenderung(lambda: ds_melden())


def ds_warten(tv_id, stand, max_s=20.0, aufrufe=True):
    """Antwort für /durchsage.json; mit `stand` (Kennung der letzten Antwort) wird gewartet, bis sie sich ändert.
    Seit 0.83 auch die Aufrufe des Kanals („aufruf“; nur Anzeigetext in der Anzeige-Art, nie gespeichert – auch die
    Player reichen diesen Weg nur durch). aufrufe=False: Vorschaubilder (dort sollen keine Namen in ein Bild geraten)."""
    ende = time.time() + max_s
    while True:
        d, a = durchsage_fuer(tv_id), alarm_fuer(tv_id)
        ar = AR.fuer(tv_id, aufruf_cfg()) if aufrufe else None
        jetzt = f"{d['id'] if d else '-'}.{a['id'] if a else '-'}" + (f".{ar['stand']}" if ar else "")
        rest = ende - time.time()
        if not stand or stand != jetzt or rest <= 0:
            return dict({"ok": True, "durchsage": d, "alarm": a, "stand": jetzt}, **({"aufruf": ar} if ar else {}))
        if d:                                     # rechtzeitig zum Ende der Durchsage antworten (Fenster ausblenden)
            rest = min(rest, max(0.2, d["bis"] - time.time() + 0.2))
        if ar and ar.get("neu") and ar["neu"]["bis"]:   # … und zum Ende des Aufruf-Vollbilds
            rest = min(rest, max(0.2, ar["neu"]["bis"] - time.time() + 0.2))
        with ds_aenderung:
            ds_aenderung.wait(rest)


def durchsage_fuer(tv_id):
    x = next((x for x in durchsagen if tv_id in x["tvs"] and x["bis"] > time.time()), None)
    return {"id": x["id"], "text": x["text"], "bis": x["bis"], "audio": x["audio"]} if x else None


# ---------- Notfall-Vollbild (seit 0.21) ----------
# Bleibt, bis jemand es beendet – auch über einen Neustart des Dienstes (Datei), damit eine Räumung nicht verschwindet.
ALARM = os.path.join(DATEN, "alarm.json")


def alarm_laden():
    try:
        a = json.load(open(ALARM))
        return a if isinstance(a, dict) and a.get("text") else None
    except (OSError, ValueError):
        return None


alarm = {"jetzt": alarm_laden()}


def alarm_ausloesen(text, tvs, von, quelle="pult"):
    """tvs leer = alle Fernseher."""
    text = " ".join(str(text or "").split())[:200]
    if not text:
        raise M.Meldung("al_text")
    alle = {t["id"] for t in einst()["fernseher"]}
    if tvs and not set(tvs) & alle:                  # nur gelöschte Kanäle: nie „alle“ daraus machen (Audit B1)
        raise M.Meldung("kanal_weg")
    a = {"id": secrets.token_hex(6), "text": text, "tvs": [x for x in (tvs or []) if x in alle], "von": str(von)[:40],
         "seit": int(time.time()), "zeit": time.strftime("%H:%M")}
    JD.schreiben(ALARM, a, ensure_ascii=False)
    alarm["jetzt"] = a
    ds_melden()
    schalten_neu.set()                           # ausgeschaltete Fernseher sofort einschalten
    print(f"Notfall-Vollbild ausgelöst von {a['von']}", flush=True)
    PROTOKOLL.eintragen(a["von"], quelle, "alarm_an", text, dinge=["kanal:" + x for x in (a["tvs"] or alle)])
    return a


def alarm_beenden(von, quelle="pult"):
    if alarm["jetzt"]:
        print(f"Notfall-Vollbild beendet von {str(von)[:40]}", flush=True)
        PROTOKOLL.eintragen(von, quelle, "alarm_aus", dinge=["kanal:" + x for x in (alarm["jetzt"].get("tvs") or [t["id"] for t in einst()["fernseher"]])])
    alarm["jetzt"] = None
    ds_melden()
    try:
        os.remove(ALARM)
    except OSError:
        pass
    schalten_neu.set()


def alarm_fuer(tv_id):
    a = alarm["jetzt"]
    if not a or (a["tvs"] and tv_id not in a["tvs"]):
        return None
    return {"id": a["id"], "text": a["text"], "ton": einst()["alarm"]["ton"]}


# ---------- Fernseher über HA schalten (seit 0.21) ----------
# Beginnt im Zeitplan „schwarz“, wird der Fernseher ausgeschaltet; endet es (oder kommt ein Notfall-Vollbild), wird er
# eingeschaltet. Nur beim Wechsel – wer nachts von Hand einschaltet, wird nicht gleich wieder ausgeschaltet.
schalten_neu = threading.Event()
schalten_stand = {}                               # tv -> {"soll", "zeit", "fehler", "versuche"}


def schalten_soll(t):
    lay = layout_fuer(t)
    return "an" if alarm_fuer(t["id"]) or not lay.get("schwarz") else "aus"


def tv_schalten(t, an):
    ent = t["ha_schalten"]
    try:
        ha.post(f"/api/services/{ent.split('.')[0]}/turn_{'on' if an else 'off'}", {"entity_id": ent})
    except HAFehler as f:
        if f.detail.startswith("400 "):            # HA: Entität bietet turn_on/turn_off nicht an (z. B. Samsung ohne WoL)
            raise M.Meldung("sch_an_nicht" if an else "sch_aus_nicht", e=ent) from None
        raise
    if an and (t.get("ha_quelle") and ent.startswith("media_player.") or t.get("ha_oeffnen")):
        threading.Thread(target=nach_einschalten, args=(t,), daemon=True).start()


QUELLE_WARTEN_S = 90                               # so lange darauf warten, dass der Fernseher nach dem Einschalten bereit ist
AUS_ZUSTAENDE = ("off", "standby")
WEG_ZUSTAENDE = ("unavailable", "unknown")


def tv_adresse(t):
    ip = eigene_ip()
    if not ip:
        raise M.Meldung("sch_keine_ip")
    return f"http://{ip}:{HLS_PORT}/{t['id']}"


def oeffnen_aufruf(t):
    """(Dienst, Daten), mit denen HA die TV-Seite auf dem Fernseher öffnet (seit 0.37)."""
    ent, url = t["ha_schalten"], tv_adresse(t)
    if t["ha_oeffnen"] == "lg":                   # LG webOS: Browser mit Adresse
        return "webostv.command", {"entity_id": ent, "command": "system.launcher/open", "payload": {"target": url}}
    if t["ha_oeffnen"] == "android":              # Android TV / Google TV / Fire TV (Integration androidtv, ADB)
        return "androidtv.adb_command", {"entity_id": ent, "command": f"am start -a android.intent.action.VIEW -d {url}"}
    if t["ha_oeffnen"] == "eigen" and t["ha_dienst"]:
        daten = json.loads(json.dumps(json.loads(t["ha_daten"] or "{}")).replace("{url}", url).replace("{entity}", ent))
        daten.setdefault("entity_id", ent)
        return t["ha_dienst"], daten
    return None


def nach_einschalten(t, warten=QUELLE_WARTEN_S, takt=3):
    """Seit 0.37: nach dem Einschalten Quelle wählen (z. B. „HDMI 2“) und/oder die TV-Seite öffnen. Wartet, bis HA den
    Fernseher als eingeschaltet meldet (und die Quelle anbietet). Ergebnis in schalten_stand[tv]["nach"]."""
    ent, quelle = t["ha_schalten"], t.get("ha_quelle") if t["ha_schalten"].startswith("media_player.") else ""
    ende, fehler, schritte = time.time() + warten, "nicht bereit", []
    while True:
        try:
            s = ha.get(f"/api/states/{ent}")
            a = s.get("attributes") or {}
            liste = a.get("source_list") or []
            if quelle and liste and quelle not in liste:
                fehler = "unbekannte Quelle"
            elif s.get("state") not in AUS_ZUSTAENDE + WEG_ZUSTAENDE:
                if warten:
                    time.sleep(takt)              # frisch eingeschaltete Fernseher nehmen Befehle erst kurz danach an
                if quelle and a.get("source") != quelle:
                    ha.post("/api/services/media_player/select_source", {"entity_id": ent, "source": quelle})
                    schritte.append("quelle")
                aufruf = oeffnen_aufruf(t) if t.get("ha_oeffnen") else None
                if aufruf:
                    if quelle:
                        time.sleep(takt)
                    ha.post("/api/services/" + aufruf[0].replace(".", "/", 1), aufruf[1])
                    schritte.append("oeffnen")
                fehler = None
                break
        except M.Meldung as ex:
            fehler = M.als_dict(ex)["text"]
            break
        except Exception as ex:
            fehler = str(ex)[:200]
        if time.time() >= ende:
            break
        time.sleep(takt)
    st = schalten_stand.setdefault(t["id"], {"soll": "an", "entity": ent, "zeit": None, "fehler": None, "versuche": 0})
    st["nach"] = {"zeit": time.strftime("%H:%M"), "fehler": fehler, "schritte": schritte, "quelle": quelle, "oeffnen": t.get("ha_oeffnen", "")}
    if fehler:
        print(f"Fernseher {t['id']}: nach dem Einschalten nicht ausgeführt:", fehler, flush=True)
    return fehler


def zustand_abfragen():
    """Seit 0.37: Zustand der Fernseher laut HA (an / aus / weg) – einmal je Minute, nur mit eingetragener Entität."""
    if not einst()["ha"]["url"]:
        return
    for t in einst()["fernseher"]:
        if not t["ha_schalten"]:
            continue
        st = schalten_stand.get(t["id"])
        if st is None:
            continue
        try:
            s = ha.get(f"/api/states/{t['ha_schalten']}")
            roh = str(s.get("state", ""))
            st["ha"] = {"zustand": "aus" if roh in AUS_ZUSTAENDE else "weg" if roh in WEG_ZUSTAENDE else "an", "roh": roh[:30],
                        "quelle": str((s.get("attributes") or {}).get("source") or "")[:60], "zeit": int(time.time())}
        except Exception as ex:
            st["ha"] = {"zustand": "fehler", "roh": str(ex)[:120], "quelle": "", "zeit": int(time.time())}


def schalten_einmal(erster=False):
    for t in einst()["fernseher"]:
        if not t["ha_schalten"] or not einst()["ha"]["url"]:
            schalten_stand.pop(t["id"], None)
            continue
        soll, st = schalten_soll(t), schalten_stand.get(t["id"])
        if erster or not st or st.get("entity") != t["ha_schalten"]:     # beim Start nur merken, nichts schalten
            schalten_stand[t["id"]] = {"soll": soll, "entity": t["ha_schalten"], "zeit": None, "fehler": None, "versuche": 0}
            continue
        if soll == st["soll"] and not (st["fehler"] and st["versuche"] < 5):
            continue
        try:
            tv_schalten(t, soll == "an")
            st.update(soll=soll, zeit=time.strftime("%H:%M"), fehler=None, versuche=0)
        except Exception as ex:
            st.update(soll=soll, zeit=time.strftime("%H:%M"), fehler=str(ex)[:200], versuche=st["versuche"] + 1)
            print(f"Fernseher {t['id']} {soll}schalten:", ex, flush=True)


def schalten_schleife():
    erster, zuletzt = True, 0
    while True:
        schalten_einmal(erster)
        erster = False
        if time.time() - zuletzt >= 60:
            zuletzt = time.time()
            try:
                zustand_abfragen()
            except Exception as ex:
                print("Zustand der Fernseher:", ex, flush=True)
        schalten_neu.wait(30)
        schalten_neu.clear()


class KanaeleRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_alarm(self, pfad, q):
        return self.antwort(200, {"ok": True, "jetzt": alarm["jetzt"], "port": WEBHOOK_PORT, "eigene_ip": eigene_ip(),
                                  "schalten": schalten_stand})

    def post_aktion_ton_neu(self, p, d):
        return {"erledigt": ton_neu_starten()}

    def post_alarm(self, p, d):
        # Notfall-Vollbild aus der Verwaltung
        if d.get("aus"):
            alarm_beenden(verwaltung_wer(self), "verwaltung")
            return {"jetzt": None}
        ziel = GR.ziele(d, [t["id"] for t in einst()["fernseher"]])       # seit 0.82 auch Gruppen (None = alle)
        return {"jetzt": alarm_ausloesen(d.get("text", ""), ziel or [], verwaltung_wer(self), "verwaltung")}

    def post_fernseher_schalten(self, p, d):
        # Ein-/Ausschalten über HA ausprobieren
        t = fernseher(str(d.get("tv", "")))
        if not t or not t["ha_schalten"]:
            raise M.Meldung("sch_entitaet")
        tv_schalten(t, bool(d.get("an")))
        threading.Timer(8, zustand_abfragen).start()   # Zustand kurz danach neu abfragen (Anzeige in der Karte)
        return {}

    def post_fernseher_nach_einschalten(self, p, d):
        # Quelle/Seite öffnen jetzt ausprobieren (seit 0.37), Fernseher muss an sein
        t = fernseher(str(d.get("tv", "")))
        if not t or not t["ha_schalten"]:
            raise M.Meldung("sch_entitaet")
        if not t["ha_oeffnen"] and not (t["ha_quelle"] and t["ha_schalten"].startswith("media_player.")):
            raise M.Meldung("sch_nichts")
        fehler = nach_einschalten(t, warten=0)
        return {"fehler": fehler, "nach": schalten_stand[t["id"]]["nach"]}

    def post_meldung(self, p, d):
        # Laufschrift (seit 0.39, wie am Pult) – leer = alle Fernseher; seit 0.82 auch an Gruppen
        alle = [t["id"] for t in einst()["fernseher"]]
        tvs = GR.ziele(d, alle) if d.get("gruppen") else [str(x) for x in (d.get("fernseher") or alle)]
        if d.get("aus"):
            meldung_beenden(tvs)
            self.protokoll_detail = {"text": tv_namen(tvs), "aktion": "meldung_aus"}
            return {}
        meldung_setzen(tvs, d.get("text", ""), d.get("dauer_s"), d.get("stil"), verwaltung_wer(self))
        self.protokoll_detail = {"text": tv_namen(tvs)}
        return {}

    def post_layout_vorrang(self, p, d):
        # Layout vorübergehend (seit 0.39, wie am Pult) – Gruppen gibt es hier nicht (sonst würde daraus „alle“)
        if d.get("gruppen"):
            raise M.Meldung("gr_nicht_hier")
        tvs = [str(x) for x in (d.get("fernseher") or [t["id"] for t in einst()["fernseher"]])]
        if d.get("aus"):
            vorrang_beenden(tvs)
            self.protokoll_detail = {"text": tv_namen(tvs), "aktion": "layout_aus"}
            return {}
        l, minuten = vorrang_setzen(tvs, d.get("layout"), d.get("minuten"), verwaltung_wer(self))
        self.protokoll_detail = {"text": f"{l['name']} → {tv_namen(tvs)} ({minuten} min)"}
        return {}

    def post_durchsage(self, p, d):
        # Durchsage (seit 0.39, wie am Pult; Text nicht ins Protokoll); seit 0.82 auch an Gruppen
        alle = [t["id"] for t in einst()["fernseher"]]
        tvs = GR.ziele(d, alle) if d.get("gruppen") else [t for t in alle if not d.get("fernseher") or t in d["fernseher"]]
        pu = einst()["pult"]
        did = durchsage_senden(d.get("text", ""), tvs, bool(d.get("vorlesen")) and pu["vorlesen"], pu["gong"],
                               max(10, min(3600, int(d.get("dauer_s") or pu["dauer_s"]))), verwaltung_wer(self))
        self.protokoll_detail = {"text": tv_namen(tvs)}
        return {"id": did}

    # ---------- Aufrufsystem (seit 0.83): für API v1 und MCP – Listen NIE mit Namen ----------
    def get_aufruf(self, p, q):
        cfg = aufruf_cfg()
        return self.antwort(200, {"ok": True, "an": cfg["an"], "anzeige": cfg["anzeige"],
                                  "ziele": [{"id": z["id"], "name": z["name"]} for z in cfg["ziele"]], "eintraege": AR.liste(False)})

    def post_aufruf(self, p, d):
        # Anlegen (Nummer und/oder Name), aufrufen, erneut aufrufen, erledigt, löschen. Kein Protokoll (Namen!); die Antwort
        # nennt den Eintrag ohne Namen.
        a, cfg, alle = d.get("aktion"), aufruf_cfg(), [t["id"] for t in einst()["fernseher"]]
        if a == "neu":
            x = AR.neu(d, cfg)
            if d.get("sofort"):
                try:
                    x = AR.aufrufen(x["id"], cfg, alle, einst()["sprache"] or "de")
                except M.Meldung:
                    AR.loeschen(x["id"])              # gescheitert: nichts (keinen Namen) in der Schlange lassen
                    raise
            return {"eintrag": x}
        eid = str(d.get("id") or "")
        if a in ("aufrufen", "erneut"):
            ziel = d.get("ziel") or None
            if ziel is not None and not isinstance(ziel, str):
                raise M.Meldung("ar_ziel")
            return {"eintrag": AR.aufrufen(eid, cfg, alle, einst()["sprache"] or "de", ziel=ziel)}
        if a == "erledigt":
            return {"eintrag": AR.erledigt(eid)}
        if a == "loeschen":
            return AR.loeschen(eid)
        raise M.Meldung("ar_unbekannt")

    def post_aktion_seite_neu_laden(self, p, d):
        ziele = [t for t in einst()["fernseher"] if not d.get("tv") or t["id"] == d.get("tv")]
        if p.endswith("seite-neu-laden"):
            erg = []
            for t in ziele:
                try:
                    erg.append(wache.seite_neu_laden(wache.BASIS_PORT + t["nr"]))
                except Exception:
                    erg.append(False)
            return {"erledigt": any(erg)}
        return {"erledigt": any([kette_neu_starten(t["id"]) for t in ziele])}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/alarm'], 17, 'get_alarm'),
    ('POST', 'exakt', ['/api/aktion/ton-neu'], 8, 'post_aktion_ton_neu'),
    ('POST', 'exakt', ['/api/alarm'], 26, 'post_alarm'),
    ('POST', 'exakt', ['/api/fernseher/schalten'], 27, 'post_fernseher_schalten'),
    ('POST', 'exakt', ['/api/fernseher/nach-einschalten'], 28, 'post_fernseher_nach_einschalten'),
    ('POST', 'exakt', ['/api/meldung'], 48, 'post_meldung'),
    ('POST', 'exakt', ['/api/layout-vorrang'], 49, 'post_layout_vorrang'),
    ('POST', 'exakt', ['/api/durchsage'], 50, 'post_durchsage'),
    ('GET', 'exakt', ['/api/aufruf'], 0, 'get_aufruf'),
    ('POST', 'exakt', ['/api/aufruf'], 0, 'post_aufruf'),
    ('POST', 'exakt', ['/api/aktion/seite-neu-laden', '/api/aktion/kette-neu-starten'], 64, 'post_aktion_seite_neu_laden'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_system import eigene_ip, verwaltung_wer   # noqa: E402
from kern import HLS_PORT, PROTOKOLL, einst, fernseher, ha, layout_fuer, layout_vorrang, zustand   # noqa: E402
from kette import kette_neu_starten, ton_neu_starten   # noqa: E402
from webhook import WEBHOOK_PORT   # noqa: E402
