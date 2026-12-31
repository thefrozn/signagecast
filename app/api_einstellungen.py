# SignageCast – Datendienst, Ding „Einstellungen“: Konten & Zugang (KI, Pult, Webhook), Benachrichtigungen,
# Home Assistant, Fernstandorte.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import json, os, radio, re, socket, subprocess, threading, time
from streams import DATEN
import benachrichtigung as BN
import durchsage as DS
import einstellungen as E
import apitoken as AT
import datenbank as DB
import kizugang as KZ
import kompakt as KOMPAKT
import gruppen as GR
import jsondatei as JD
import konten as KO
import layouts as L
import meldung as M
import quellen as Q
import speicher as SP


# ---------- KI-Assistenten im Heimnetz (MCP über HTTP/HTTPS, seit 0.40) ----------
TLS_ORDNER = os.path.join(DATEN, "tls")
KI_DATEIEN = {}                                   # id -> (gültig bis, Dateiname, .mcpb) – zum Herunterladen (seit 0.40.1)
MCP_MAX = 16_000_000                              # ein Bild (10 MB) als base64 passt hinein


def tls_zertifikat():
    """Selbst erzeugtes Zertifikat für https auf dem Pult-Port (einmalig, 10 Jahre). Gibt (cert_pfad, key_pfad) oder None.
    Die Brücke für Claude Desktop vertraut genau diesem Zertifikat – neu erzeugt = Computer neu verbinden."""
    cert, key = os.path.join(TLS_ORDNER, "zertifikat.pem"), os.path.join(TLS_ORDNER, "schluessel.pem")
    if os.path.exists(cert) and os.path.exists(key):
        return cert, key
    try:
        os.makedirs(TLS_ORDNER, mode=0o700, exist_ok=True)
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                        "-days", "3650", "-subj", "/CN=SignageCast", "-addext", "subjectAltName=DNS:signagecast,DNS:signagecast.local",
                        "-keyout", key + ".tmp", "-out", cert + ".tmp"], check=True, capture_output=True, timeout=60)
        os.chmod(key + ".tmp", 0o600)
        os.replace(key + ".tmp", key)
        os.replace(cert + ".tmp", cert)
        print("TLS-Zertifikat für den Pult-Port erzeugt", flush=True)
        return cert, key
    except (OSError, subprocess.SubprocessError) as f:
        print(f"TLS-Zertifikat nicht erzeugt ({f}) – KI-Assistenten nur über http", flush=True)
        return None


_TLS_KENNUNG = {}


def tls_kennung():
    """Fingerabdruck (SHA-256 des Zertifikats, wie ihn Browser zeigen) und Pin des öffentlichen Schlüssels (für
    curl --pinnedpubkey) – seit 0.96 in der Verwaltung angezeigt. None ohne https (Docker ohne Zertifikat)."""
    if PultServer.tls is None:
        return None
    cert = os.path.join(TLS_ORDNER, "zertifikat.pem")
    try:
        stand = os.stat(cert).st_mtime
        if _TLS_KENNUNG.get("stand") != stand:
            import base64, hashlib, ssl
            with open(cert) as f:
                fp = hashlib.sha256(ssl.PEM_cert_to_DER_cert(f.read())).hexdigest().upper()
            pub = subprocess.run(["openssl", "x509", "-pubkey", "-noout", "-in", cert], capture_output=True, check=True, timeout=10).stdout
            der = subprocess.run(["openssl", "pkey", "-pubin", "-outform", "DER"], input=pub, capture_output=True, check=True, timeout=10).stdout
            _TLS_KENNUNG.update(stand=stand, sha256=":".join(fp[i:i + 2] for i in range(0, len(fp), 2)),
                                pin="sha256//" + base64.b64encode(hashlib.sha256(der).digest()).decode())
        return {"sha256": _TLS_KENNUNG["sha256"], "pin": _TLS_KENNUNG["pin"]}
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def https_info():
    """Für Pult, Webhook und MCP (seit 0.96): https möglich?, Kennung, Schalter „http sperren“, ?token= zuletzt benutzt."""
    k = tls_kennung()
    return {"an": k is not None, "kennung": k, "nur_https": bool(einst()["verschluesselung"]["nur_https"]) and k is not None,
            "token_in_adresse": Z.token_in_adresse.get("zuletzt")}


def ki_datei_merken(eintrag, roh):
    """Die .mcpb bis zum Einlösen (höchstens EINLOESEN_S) im Speicher halten, damit der Browser sie als echten Download
    holen kann – Safari lädt in der Cockpit-Verwaltung keine im Browser erzeugten Dateien (blob:) herunter (0.40.1)."""
    jetzt = time.time()
    for k in [k for k, (bis, _, _) in KI_DATEIEN.items() if bis < jetzt]:
        KI_DATEIEN.pop(k, None)
    name = re.sub(r"[^a-z0-9._-]+", "-", eintrag["name"].lower()).strip("-.") or "computer"
    KI_DATEIEN[eintrag["id"]] = (jetzt + KZ.EINLOESEN_S, f"signagecast-{name}.mcpb", roh)
    return KI_DATEIEN[eintrag["id"]][1]


def ki_datei(zid):
    x = KI_DATEIEN.get(zid)
    if x and x[0] < time.time():
        KI_DATEIEN.pop(zid, None)
        return None
    return x


def mcpb_bauen(eintrag, code, adresse):
    """Erweiterung für Claude Desktop (.mcpb = ZIP mit manifest.json, Brücke und Verbindung) – im Speicher."""
    import io, zipfile
    with open(os.path.join(TLS_ORDNER, "zertifikat.pem")) as f:
        cert = f.read()
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_bruecke.js")) as f:
        bruecke = f.read()
    url = f"https://{adresse}:{WEBHOOK_PORT}/mcp"
    version = re.sub(r"[^0-9.]", "", VERSION) or "0.0.0"
    manifest = {
        "manifest_version": "0.3", "name": "signagecast", "display_name": "SignageCast",
        "version": version if version.count(".") == 2 else "0.0.0",
        "description": "Manage the content of your SignageCast TVs (layouts, ticker, announcements, streams) – in your home network.",
        "author": {"name": "SignageCast", "url": f"https://github.com/{PROJEKT}"},
        "homepage": f"https://github.com/{PROJEKT}", "documentation": f"https://github.com/{PROJEKT}/blob/main/docs/MCP.md",
        "license": "LicenseRef-PolyForm-Internal-Use-1.0.0",
        "server": {"type": "node", "entry_point": "server/index.js",
                   "mcp_config": {"command": "node", "args": ["${__dirname}/server/index.js"]}},
        "tools_generated": True,
        "compatibility": {"platforms": ["darwin", "win32", "linux"], "runtimes": {"node": ">=16.0.0"}},
    }
    verbindung = {"url": url, "id": eintrag["id"], "name": eintrag["name"], "code": code, "zertifikat": cert}
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        z.writestr("server/index.js", bruecke)
        z.writestr("server/verbindung.json", json.dumps(verbindung, indent=1))
    return puffer.getvalue()


# ---------- Benachrichtigungen (seit 0.16) ----------
melder = BN.Melder(lambda: einst(), lambda pfad, daten: ha.post(pfad, daten))


def benachrichtigung_schleife():
    """Jede Minute: Fernseher-Ausfall (2 Prüfungen in Folge), neue Update-/Sicherungsfehler, HA länger als 5 min getrennt."""
    DS.aufraeumen(set())                         # nach einem Neustart: keine alten Sprachdateien liegen lassen
    gesehen_update = (update_status() or {}).get("ts")
    gesehen_sicherung = None
    kaputt, ha_weg = {}, None
    while True:
        time.sleep(60)
        try:
            for t in einst()["fernseher"]:
                if kette_pids(t["id"]) and not kette_laeuft(t["id"]):
                    kaputt[t["id"]] = kaputt.get(t["id"], 0) + 1
                    if kaputt[t["id"]] == 2:
                        melder.melden("ausfall-" + t["id"], "ausfall", "ausfall", tv=t["name"])
                else:
                    kaputt.pop(t["id"], None)
                    melder.vorbei("ausfall-" + t["id"], "ausfall_vorbei", tv=t["name"])
            u = update_status() or {}
            if u.get("ts") != gesehen_update:
                gesehen_update = u.get("ts")
                if u.get("meldung"):                       # seit 0.38: Ergebnis jedes Updates ins Protokoll
                    PROTOKOLL.eintragen("SignageCast", "system", "update_ergebnis", f"{u.get('aktion') or ''}: {u.get('meldung')}")
                if u.get("phase") == "fehler" or (u.get("phase") == "zurueck" and u.get("aktion") != "zurueck"):
                    melder.melden(f"update-{u.get('ts')}", "update", "update", aktion=u.get("aktion"), meldung=u.get("meldung"),
                                  zeit=u.get("zeit"))
            sa = zustand.get("sicherung_auto") or {}
            if sa.get("fehler") and sa.get("zeit") != gesehen_sicherung:
                gesehen_sicherung = sa["zeit"]
                melder.melden(f"sicherung-{sa['zeit']}", "sicherung", "sicherung", zeit=sa["zeit"], fehler=sa["fehler"])
            durchsagen_aktiv()                     # abgelaufene Durchsagen und ihre Sprachdateien entfernen (Datenschutz)
            # Doppelte Bilder der Aufnahme (seit 0.18): mehr als 3 je Sekunde, 3 Minuten in Folge -> melden. Beobachtet am
            # 2026-10-31 mit Echtzeit-Ton; behoben durch Neustart von PulseAudio (Knopf im Leistungstest)
            for t in einst()["fernseher"]:
                f = ff_fortschritt(t["id"]) if kette_laeuft(t["id"]) else {}
                alt = dup_stand.get(t["id"])
                try:
                    neu = (int(f["frame"]), int(f["dup_frames"]))
                except (KeyError, ValueError):
                    dup_stand.pop(t["id"], None); dup_hoch.pop(t["id"], None)
                    continue
                dup_stand[t["id"]] = neu
                if alt and neu[0] > alt[0]:
                    dup_hoch[t["id"]] = dup_hoch.get(t["id"], 0) + 1 if (neu[1] - alt[1]) / 60 > 3 else 0
                    if dup_hoch[t["id"]] == 3:
                        melder.melden("doppelt-" + t["id"], "leistung", "doppelt", tv=t["name"])
                    elif dup_hoch[t["id"]] == 0:
                        melder.vorbei("doppelt-" + t["id"], "doppelt_vorbei", tv=t["name"])
            # Bildrate der TV-Seite: 5 Minuten im Schnitt unter 20 Bildern/s -> melden (seit 0.18)
            for t in einst()["fernseher"]:
                br = [x for x in (zustand.get("bildrate") or {}).get(t["id"], []) if time.time() - x["t"] < 330]
                schnitt = sum(x["fps"] for x in br) / len(br) if len(br) >= 25 else None
                if schnitt is not None and schnitt < 20:
                    melder.melden("leistung-" + t["id"], "leistung", "leistung", tv=t["name"], fps=f"{schnitt:.0f}")
                elif schnitt is not None and schnitt >= 22 or not kette_laeuft(t["id"]):
                    melder.vorbei("leistung-" + t["id"], "leistung_vorbei", tv=t["name"])
            # Internet weg (seit 0.38): Telegram/E-Mail kommen dann meist nicht an (HA schon) – die Entwarnung nennt
            # deshalb den Zeitraum. Je Ausfall ein Eintrag im Protokoll.
            if not KOMPAKT.insel() and NETZ.offline_seit and time.time() - NETZ.offline_seit > 300 and not zustand.get("internet_weg"):
                zustand["internet_weg"] = time.strftime("%H:%M", time.localtime(NETZ.offline_seit))
                melder.melden("internet", "internet", "internet", seit=zustand["internet_weg"])
                PROTOKOLL.eintragen("SignageCast", "system", "internet_weg", zustand["internet_weg"])
            elif not NETZ.offline and zustand.get("internet_weg"):
                melder.vorbei("internet", "internet_vorbei", seit=zustand["internet_weg"], bis=time.strftime("%H:%M"))
                PROTOKOLL.eintragen("SignageCast", "system", "internet_wieder", f"{zustand['internet_weg']}–{time.strftime('%H:%M')}")
                zustand["internet_weg"] = None
            sp = SP.lage(DATEN)                    # Speicher (seit 0.45): bei gelb und noch einmal bei rot melden
            if sp["stufe"] != "gruen":
                melder.melden("speicher-" + sp["stufe"], "speicher", "speicher_" + sp["stufe"], frei=SP.gb(sp["frei"]),
                              reserve=SP.gb(sp["reserve"]))
            elif sp["frei"] > 2.2 * sp["reserve"]:  # etwas Abstand, damit es an der Grenze nicht hin und her meldet
                melder.vorbei("speicher-rot", "speicher_vorbei", frei=SP.gb(sp["frei"]))
                melder.vorbei("speicher-gelb", "speicher_vorbei", frei=SP.gb(sp["frei"]))
            KOMPAKT.plan_merken()                  # seit 0.86 (Kompakt-Image): Uhrzeit für die Zeitpläne merken
            if stream_marke_abgleichen():           # Streammodus geändert (auch per Sicherung): MediaMTX starten/anhalten
                try:
                    update_anfragen("kompakt")
                except M.Meldung:
                    pass                           # läuft gerade ein Update: beim nächsten Durchlauf
            dr = KOMPAKT.drosselung() if KOMPAKT.aktiv() else None   # Unterspannung/Überhitzung laut Firmware
            if dr and dr["jetzt"]:
                melder.melden("pi_strom", "hardware", "pi_strom", was=", ".join(BN.texte_drossel(melder.sprache(), dr["jetzt"])))
            elif dr is not None:
                melder.vorbei("pi_strom", "pi_strom_vorbei")
            if einst()["ha"]["url"] and zustand["ha_fehler"]:
                ha_weg = ha_weg or time.time()
                if time.time() - ha_weg > 300:
                    code, detail = zustand.get("ha_fehler_code") or ("", "")
                    grund = zustand["ha_fehler"] if melder.sprache() == "de" or code not in BN.HA_GRUND_EN else \
                        BN.HA_GRUND_EN[code] + (f" ({detail})" if detail else "")
                    melder.melden("ha", "ha", "ha", seit=time.strftime("%H:%M", time.localtime(ha_weg)), grund=grund)
            else:
                ha_weg = None
                melder.vorbei("ha", "ha_vorbei")
        except Exception as ex:
            print("Benachrichtigung:", ex, flush=True)


class EinstellungenRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_einstellungen(self, pfad, q):
        ks = einst()["kategorien"]
        return self.antwort(200, {"einstellungen": einst_aussen(), "kategorien": [k["id"] for k in ks],
                                  "kategorien_themen": [k["id"] for k in ks if k["gruppe"] == "themen"],
                                  "kategorien_standard": E.kategorien_standard(), "kategorien_max": E.KAT_MAX,
                                  "kategorien_begriffe_max": E.KAT_BEGRIFFE_MAX, "stufen": E.STUFEN,
                                  "bausteine": {t: {k: std for k, (_, std) in o.items()} for t, o in L.TYPEN.items()},
                                  "schriften": L.SCHRIFTEN, "operatoren": L.OPERATOREN, "raster": [L.SPALTEN, L.ZEILEN],
                                  "ausrichtungen": L.AUSRICHTUNGEN, "stile": L.STILE, "tageszeiten": L.TAGESZEITEN,
                                  "wechsel": L.WECHSEL})

    def get_ki(self, pfad, q):
        # verbundene Computer für KI-Assistenten (seit 0.40)
        return self.antwort(200, {"ok": True, "computer": KI.liste(), "port": WEBHOOK_PORT, "eigene_ip": eigene_ip(),
                                  "https": PultServer.tls is not None, "tls": https_info()})

    def get_fernnetz(self, pfad, q):
        # Fernstandorte (seit 0.41) – Geheimnisse nur als ••••
        h = tailscale_hier()
        return self.antwort(200, {"ok": True, "fernnetz": FERN.aussen(), "regel": FERN.regel(WEBHOOK_PORT, HLS_PORT),
                                  "tailnet_ip": (h or {}).get("ip", ""), "userspace": bool(h and not h["tun"]),
                                  "hier": h, "einrichtung": update_status("tailscale"), "tun": os.path.exists("/dev/net/tun"),
                                  "einrichten_moeglich": updates_moeglich(), "port": WEBHOOK_PORT, "stream_port": HLS_PORT})

    def get_ki_datei(self, pfad, q):
        # .mcpb als Download (seit 0.40.1), bis zum Einlösen, höchstens 1 h
        x = ki_datei((q.get("id") or [""])[0])
        if not x:
            return self.antwort(404, {"ok": False})
        return self.herunterladen(x[2], x[1], "application/octet-stream")

    def get_pult(self, pfad, q):
        return self.antwort(200, {"ok": True, "stimmen": {k: dict(v, bereit=DS.bereit(k)) for k, v in DS.STIMMEN.items()},
                                  "laden": DS.stand, "port": WEBHOOK_PORT, "eigene_ip": eigene_ip(),
                                  "aktiv": [dict(x, text="…") for x in durchsagen_aktiv()], "tls": https_info()})

    def get_ha_test(self, pfad, q):
        return self.antwort(200, dict(ha.testen(), eigene_ip=eigene_ip()))

    def get_ha_einrichtung(self, pfad, q):
        return self.antwort(200, {"eigene_ip": eigene_ip(), "url": einst()["ha"]["url"], "stream_port": HLS_PORT,
                                  "port": WEBHOOK_PORT, "tls": https_info()})

    def get_ha_quellen(self, pfad, q):
        # Quellen eines Fernsehers in HA (source_list), seit 0.37
        ent = (q.get("entity") or [""])[0]
        if not re.fullmatch(r"media_player\.[a-z0-9_]+", ent):
            return self.antwort(200, {"ok": False, "fehler": "media_player"})
        try:
            a = ha.get(f"/api/states/{ent}").get("attributes") or {}
            return self.antwort(200, {"ok": True, "quellen": a.get("source_list") or [], "aktuell": a.get("source")})
        except Exception as ex:
            return self.antwort(200, {"ok": False, "fehler": str(ex)})

    def get_ha_entitaeten(self, pfad, q):
        try:
            liste = [{"id": s["entity_id"], "name": s.get("attributes", {}).get("friendly_name", ""),
                      "einheit": s.get("attributes", {}).get("unit_of_measurement", ""), "wert": s.get("state")}
                     for s in ha.get("/api/states")]
            return self.antwort(200, {"ok": True, "entitaeten": sorted(liste, key=lambda x: x["id"])})
        except Exception as ex:
            return self.antwort(200, {"ok": False, "fehler": str(ex)})

    def get_ort_suche(self, pfad, q):
        try:
            return self.antwort(200, {"ok": True, "orte": radio.ort_suchen((q.get("q") or [""])[0], einst()["sprache"])})
        except Exception as ex:
            return self.antwort(200, {"ok": False, "fehler": str(ex)})

    def post_einstellungen(self, p, d):
        if p == "/api/einstellungen" and isinstance(d.get("quellen"), list):
            Q.demaskieren(d["quellen"], einst()["quellen"])
        if p == "/api/einstellungen" and isinstance(d.get("webhook"), dict) and d["webhook"].get("token") == Q.MASKE:
            d["webhook"]["token"] = einst()["webhook"]["token"]
        if p == "/api/einstellungen" and isinstance(d.get("suche"), dict) and d["suche"].get("api_schluessel") == Q.MASKE:
            d["suche"]["api_schluessel"] = einst()["suche"]["api_schluessel"]
        bn_behalten(d)
        pult_behalten(d)
        if p == "/api/einstellungen" and isinstance(d.get("sicherung"), dict) and d["sicherung"].get("passwort") == Q.MASKE:
            d["sicherung"]["passwort"] = einst()["sicherung"]["passwort"]
        stand = self.headers.get("X-SignageCast-Stand") if p == "/api/einstellungen" else None
        with einst_sperre:                              # Audit D1
            # MCP schickt den Abdruck dessen, was es gelesen hat (Audit D1b): inzwischen anders → nichts überschreiben
            if stand and stand != JD.abdruck(json.loads(json.dumps(einst_aussen()))):
                raise M.Meldung("einst_geaendert")
            alt = {k: einst()[k] for k in ("layouts", "fernseher", "einspieler", "quellen")}
            alt_layouts = alt["layouts"]
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), d))
        if "pult" in d:                              # seit 0.83: Anzeige-Art des Aufrufs gilt sofort auf den Bildschirmen
            ds_melden()
        if "fernseher" in d:                         # seit 0.82: gelöschte Kanäle aus den Gruppen nehmen – eine später
            GR.kanal_weg({t["id"] for t in einst()["fernseher"]})   # gleich benannte Kanal-Kennung erbt so keine Rechte
        self.protokoll_detail = {"dinge": [x for k, art in (("fernseher", "kanal"), ("layouts", "layout"), ("einspieler", "einspieler"), ("quellen", "quelle"))
                                           for x in geaenderte_dinge(art, alt[k], einst()[k])]}
        if "layouts" in d:                           # seit 0.38: alte Fassungen aufheben (Versionen)
            g, w, n = VERSIONEN.merken(alt_layouts, einst()["layouts"], verwaltung_wer(self))
            self.protokoll_detail["layouts"] = {"geaendert": g, "geloescht": w, "neu": n}
        if "kategorien" in d:                        # Wörter geändert: gefundene Streams neu einsortieren
            streams.einsortieren()
        for tv_id in render_schreiben(einst()):          # neue Kodierung: laufende Kette neu (kurz schwarz)
            kette_neu_starten(tv_id)
        neu_liste.set()
        einspieler_neu.set()
        fotograf.neu.set()
        if "zeit" in d or "standort" in d:         # Audit P5: die Zeitmessung fragt NTP (4 Abfragen) – nur bei passender Änderung
            zeit_neu.set()
        wetter_neu.set()
        qn.neu.set()
        return {"einstellungen": einst_aussen()}

    def post_pult_stimme_laden(self, p, d):
        st = d.get("stimme") or einst()["pult"]["stimme"]
        threading.Thread(target=lambda: DS.laden(st), daemon=True).start()
        return {}

    def post_pult_probe(self, p, d):
        ziel = [t["id"] for t in einst()["fernseher"] if not d.get("tv") or t["id"] == d.get("tv")]
        return {"id": durchsage_senden("Dies ist eine Probedurchsage.", ziel, True, einst()["pult"]["gong"], 20, "Verwaltung")}

    def post_benachrichtigung_test(self, p, d):
        # Testnachricht über einen Kanal (gespeicherte Einstellungen)
        kanal = d.get("kanal")
        if kanal not in ("telegram", "email", "ha"):
            raise M.Meldung("bn_kanal")
        f = BN.senden(einst()["benachrichtigung"], ha.post,
                      *BN.texte(melder.sprache(), "test", version=VERSION, host=socket.gethostname()), nur=kanal)[kanal]
        if f:
            raise ValueError(f)
        return {}

    def post_benachrichtigung_testen(self, p, d):
        # seit 0.88 (UI-Regel Punkt 20): Telegram testen – Bot und Chat als Vorschau, dann die Testnachricht. Eingegebene
        # Werte (noch nicht gespeichert) oder die gespeicherten (Maske = gespeichert); der Token geht nie zurück.
        k = einst()["benachrichtigung"]["telegram"]
        token = str(d.get("token") or "")
        token = k["token"] if not token or token == Q.MASKE else token
        chat = str(d.get("chat_id") or k["chat_id"] or "").strip()
        if not chat:
            raise M.Meldung("tg_chat_leer")
        try:
            r = BN.telegram_testen(token, chat, *BN.texte(melder.sprache(), "test", version=VERSION, host=socket.gethostname()))
        except BN.TelegramFehler as f:
            raise M.Meldung(f.code, d=f.detail) from None
        return {"telegram": r}

    def post_webhook_neu(self, p, d):
        # neuen Schlüssel erzeugen – nur in dieser Antwort im Klartext
        import secrets
        token = secrets.token_urlsafe(24)
        with einst_sperre:                              # Audit D1
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), {"webhook": {"token": token, "aktiv": True}}))
        return {"token": token, "port": WEBHOOK_PORT, "einstellungen": einst_aussen()}

    def post_fernnetz(self, p, d):
        # Fernstandorte speichern (seit 0.41)
        if str(d.get("art", "aus")) != "aus":
            fern_sicher()
        if d.get("art") == "link":               # seit 0.42: Adresse = die eigene im Tailnet
            h = tailscale_hier()
            if not h or not h["laeuft"]:
                raise M.Meldung("fn_nicht_verbunden")
            d = dict(d, server=h["ip"])
        fern(FERN.speichern, d)
        self.protokoll_detail = {"text": FERN.k["art"]}
        return {"fernnetz": FERN.aussen(), "regel": FERN.regel(WEBHOOK_PORT, HLS_PORT)}

    def post_fernnetz_pruefen(self, p, d):
        fern_sicher()
        if FERN.k["art"] == "link":                # ohne API: der Server selbst ist verbunden
            h = tailscale_hier()
            if not h or not h["laeuft"] or h["ip"] != FERN.k["server"]:
                raise M.Meldung("fn_server_fehlt", d=FERN.k["server"])
            return {"pruefung": {"geraete": None, "server_name": h["name"], "server_online": True}}
        return {"pruefung": fern(FERN.pruefen)}

    def post_fernnetz_anmelden(self, p, d):
        # seit 0.42: Server per Link ins Tailnet
        return {"hier": tailscale_anmelden()}

    def post_ki_neu(self, p, d):
        # Computer für einen KI-Assistenten verbinden (seit 0.40)
        adresse = str(d.get("adresse") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}|\[[0-9A-Fa-f:]{2,45}\]", adresse):
            raise M.Meldung("ki_adresse")
        art = str(d.get("art", ""))
        if art == "desktop" and PultServer.tls is None:
            art = ""                                 # ohne Zertifikat keine Datei für Claude Desktop
        try:
            x, geheim = KI.neu(d.get("name"), art, str(d.get("recht", "")))
        except KZ.Fehler as f:
            raise M.Meldung(str(f), n=KZ.MAX) from None
        self.protokoll_detail = {"text": x["name"]}
        a = {"computer": KI.liste(), "id": x["id"], "url": f"http://{adresse}:{WEBHOOK_PORT}/mcp"}
        if art == "desktop":
            a["datei"] = ki_datei_merken(x, mcpb_bauen(x, geheim, adresse))   # Name; laden über GET /api/ki/datei
        else:
            a["schluessel"] = geheim               # nur dieses eine Mal – gespeichert ist nur der Prüfwert
        return a

    def get_konten(self, p, q):
        # seit 0.75: Konten der eigenen Verwaltung (Port 19090) – Namen, nie Hash oder Passwort
        konten = KO.liste()
        if self.headers.get("X-SignageCast-Gruppen") is not None:   # seit 0.82: beschränkt – keine fremden Gruppen
            benutzer = self.headers.get("X-SignageCast-Benutzer")
            konten = [k if k["name"] == benutzer else dict(k, gruppen=[]) for k in konten]
        return self.antwort(200, {"ok": True, "konten": konten, "port": VW.PORT, "https": not VW.CONTAINER,
                                  "aktiv": VW.server is not None, "eigene_ip": eigene_ip()})

    def get_api_zugang(self, p, q):
        # seit 0.80: öffentliche API /api/v1 – Schalter und Tokens (nur Verwalten, rollen.py). Docker: nur http → keine API.
        return self.antwort(200, {"ok": True, "an": AT.an(), "tokens": AT.liste(), "verfuegbar": not VW.CONTAINER and DB.aktiv(),
                                  "port": VW.PORT, "eigene_ip": eigene_ip(), "rechte": list(AT.RECHTE)})

    def post_api_zugang(self, p, d):
        try:
            return self._api_zugang(d)
        except AT.Fehler as f:
            raise M.Meldung(str(f), n=AT.MAX) from None

    def _api_zugang(self, d):
        a, erg = d.get("aktion"), {}
        if VW.CONTAINER:
            raise M.Meldung("at_https")
        if a == "an":
            AT.schalten(bool(d.get("wert")))
            if AT.an():
                VW.einschalten(PultServer.tls)
            self.protokoll_detail = {"text": "an" if AT.an() else "aus"}
        elif a == "neu":
            t, token = AT.neu(d.get("name"), d.get("recht"), d.get("ablauf"))
            erg = {"neu": t, "token": token}                  # nur dieses eine Mal
            self.protokoll_detail = {"text": f"neu {t['name']} {t['recht']}"}
        elif a == "entfernen":
            n = next((t["name"] for t in AT.liste() if t["id"] == d.get("id")), "")
            AT.entfernen(str(d.get("id", "")))
            self.protokoll_detail = {"text": f"entfernt {n}"}
        else:
            raise E.Fehler("unbekannte Aktion")
        return dict(erg, an=AT.an(), tokens=AT.liste())

    def post_konten(self, p, d):
        # seit 0.75: anlegen, Passwort setzen, löschen; seit 0.77 Rolle setzen (rollen.py), seit 0.78 Kanäle. Sitzungen eines Kontos enden,
        # wenn sein Passwort neu gesetzt, seine Rolle geändert oder es gelöscht wird. Das erste Konto schaltet 19090 ein.
        a, name = d.get("aktion"), str(d.get("name", "")).strip().lower()
        if a == "neu":
            KO.anlegen(name, str(d.get("passwort", "")), rolle=str(d.get("rolle") or "verwalten"))
            if not VW.CONTAINER:
                VW.einschalten(PultServer.tls)
        elif a == "passwort":
            KO.passwort(name, str(d.get("passwort", "")))
            VW.abmelden_konto(name)
        elif a == "loeschen":
            KO.loeschen(name)
            VW.abmelden_konto(name)
        elif a == "rolle":
            KO.rolle_setzen(name, str(d.get("rolle", "")))
            VW.abmelden_konto(name)
        elif a == "kanaele":                         # seit 0.78: Kanal-Liste für „inhalte“ (leer = alle)
            KO.kanaele_setzen(name, d.get("kanaele") or [])
            if "gruppen" in d:                       # seit 0.82: dazu Gruppen (Kanäle und Gruppen leer = alle)
                KO.gruppen_setzen(name, d.get("gruppen") or [])
            VW.abmelden_konto(name)
        else:
            raise E.Fehler("unbekannte Aktion")
        self.protokoll_detail = {"text": f"{a} {name}" + (f" {d.get('rolle')}" if a in ("neu", "rolle") and d.get("rolle") else "")
                                 + (" " + (",".join(KO.rechte(name)[1] + [GR.gruppe(g)["name"] for g in
                                                                           next((k["gruppen"] for k in KO.liste() if k["name"] == name), [])
                                                                           if GR.gruppe(g)]) or "alle") if a == "kanaele" else "")}
        return {"konten": KO.liste(), "aktiv": VW.server is not None or (not VW.CONTAINER and KO.vorhanden())}

    def post_ki_entfernen(self, p, d):
        x = KI.entfernen(str(d.get("id", "")))
        KI_DATEIEN.pop(str(d.get("id", "")), None)
        self.protokoll_detail = {"text": x["name"] if x else "?"}
        return {"computer": KI.liste()}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/einstellungen'], 1, 'get_einstellungen'),
    ('GET', 'exakt', ['/api/ki'], 2, 'get_ki'),
    ('GET', 'exakt', ['/api/fernnetz'], 3, 'get_fernnetz'),
    ('GET', 'exakt', ['/api/ki/datei'], 4, 'get_ki_datei'),
    ('GET', 'exakt', ['/api/pult'], 16, 'get_pult'),
    ('GET', 'exakt', ['/api/ha/test'], 29, 'get_ha_test'),
    ('GET', 'exakt', ['/api/ha/einrichtung'], 30, 'get_ha_einrichtung'),
    ('GET', 'exakt', ['/api/ha/quellen'], 31, 'get_ha_quellen'),
    ('GET', 'exakt', ['/api/ha/entitaeten'], 32, 'get_ha_entitaeten'),
    ('GET', 'exakt', ['/api/ort/suche'], 35, 'get_ort_suche'),
    ('POST', 'exakt', ['/api/einstellungen'], 0, 'post_einstellungen'),
    ('POST', 'exakt', ['/api/pult/stimme-laden'], 5, 'post_pult_stimme_laden'),
    ('POST', 'exakt', ['/api/pult/probe'], 6, 'post_pult_probe'),
    ('POST', 'exakt', ['/api/benachrichtigung/test'], 10, 'post_benachrichtigung_test'),
    ('POST', 'exakt', ['/api/benachrichtigung/testen'], 10, 'post_benachrichtigung_testen'),
    ('POST', 'exakt', ['/api/webhook/neu'], 11, 'post_webhook_neu'),
    ('POST', 'exakt', ['/api/fernnetz'], 42, 'post_fernnetz'),
    ('POST', 'exakt', ['/api/fernnetz/pruefen'], 43, 'post_fernnetz_pruefen'),
    ('POST', 'exakt', ['/api/fernnetz/anmelden'], 44, 'post_fernnetz_anmelden'),
    ('POST', 'exakt', ['/api/ki/neu'], 46, 'post_ki_neu'),
    ('POST', 'exakt', ['/api/ki/entfernen'], 47, 'post_ki_entfernen'),
    ('GET', 'exakt', ['/api/konten'], 0, 'get_konten'),          # seit 0.75
    ('GET', 'exakt', ['/api/api-zugang'], 0, 'get_api_zugang'),  # seit 0.80
    ('POST', 'exakt', ['/api/api-zugang'], 0, 'post_api_zugang'),
    ('POST', 'exakt', ['/api/konten'], 0, 'post_konten'),        # seit 0.75
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_kanaele import ds_melden, durchsage_senden, durchsagen_aktiv   # noqa: E402
from api_layouts import fotograf   # noqa: E402
from api_system import eigene_ip, geaenderte_dinge, stream_marke_abgleichen, update_anfragen, update_status, updates_moeglich, verwaltung_wer   # noqa: E402
from kern import einst_sperre, FERN, HLS_PORT, KI, NETZ, PROJEKT, PROTOKOLL, PultServer, VERSION, VERSIONEN, bn_behalten, einspieler_neu, einst, einst_aussen, fern, fern_sicher, ha, neu_liste, pult_behalten, qn, streams, tailscale_anmelden, tailscale_hier, wetter_neu, zeit_neu, zustand   # noqa: E402
from kette import dup_hoch, dup_stand, ff_fortschritt, kette_laeuft, kette_neu_starten, kette_pids, render_schreiben   # noqa: E402
from webhook import WEBHOOK_PORT   # noqa: E402
import verwaltung as VW   # noqa: E402
import zugang as Z   # noqa: E402
