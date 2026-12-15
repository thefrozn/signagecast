# SignageCast – Datendienst: Sicherung (erstellen, einspielen, automatisch).
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import base64, json, os, re, time
from streams import DATEN, ID
import datenbank as DB
import einstellungen as E
import gruppen as GR
import jsondatei as JD
import meldung as M
import pdf as PDF
import player as PL
import quellen as Q
import sicherung as S
import speicher as SP
import speicherorte as SO


# ---------- Sicherung / Profil ----------
SICHERUNGEN = os.path.join(DATEN, "sicherungen")


def sicherung_ins_ziel(name, si):
    """Automatische Sicherung zusätzlich in einen Speicherort; dort bleiben die letzten „behalten“ automatischen."""
    z = si["ziel"]
    ORTE.ablegen(z["ort"], (z["pfad"] + "/" if z["pfad"] else "") + name, os.path.join(SICHERUNGEN, name))
    alt = sorted(x["name"] for x in ORTE.ordner(z["ort"], z["pfad"])["eintraege"]
                 if not x["ordner"] and x["name"].startswith("auto-") and S.NAME.fullmatch(x["name"]))
    for n in alt[:-si["behalten"]]:
        ORTE.entfernen(z["ort"], (z["pfad"] + "/" if z["pfad"] else "") + n)
MEDIEN_SICHERUNG_MAX = 200 * 1024 * 1024        # Videos nur in die Sicherung, solange alle Medien zusammen darunter bleiben


def sicherung(mit_geheimnissen=False):
    # Den Google-Schlüssel (seit 0.89) enthält keine Sicherung, auch nicht mit Zugangsdaten: MCP und API dürfen ihn setzen,
    # aber nie lesen (Sprint-5-Auftrag) – nach dem Einspielen auf einem neuen Server neu eintragen.
    e = dict(einst(), google=dict(einst()["google"], schluessel=""))
    if not mit_geheimnissen:              # Standard: ohne API-Schlüssel/Passwörter (Datei kann weitergegeben werden)
        e = dict(e, quellen=Q.ohne_geheimnisse(e["quellen"]), sicherung=dict(e["sicherung"], passwort=""),
                 webhook=dict(e["webhook"], token=""), benachrichtigung=bn_geheim(e["benachrichtigung"], lambda w: ""),
                 suche=dict(e["suche"], api_schluessel=""),
                 pult=dict(e["pult"], zugaenge=[dict(z, passwort="") for z in e["pult"]["zugaenge"]]))
    return dict({"art": "signagecast-sicherung", "version": 1, "erstellt": time.strftime("%Y-%m-%d %H:%M"),
                 "mit_geheimnissen": mit_geheimnissen, "einstellungen": e, "streams": streams.alle(), "strikes": streams.strikes()},
                **({"player": PL.daten} if mit_geheimnissen and PL.daten["geraete"] else {}))


def sicherung_zip(mit_geheimnissen, passwort=None, ziel=None):
    """Komplette Sicherung als ZIP: sicherung.json (wie bisher) + Bilder + Verlauf (+ Zugänge der Verwaltung, seit
    0.76 auf allen Installationsarten). Mit Zugangsdaten nur mit starkem Passwort (AES-256). Mit ziel (offene Datei)
    direkt dorthin, nach einer Prüfung des Platzes (ungepackte Größe – Bilder und Videos lassen sich kaum packen)."""
    if mit_geheimnissen and not passwort:
        raise M.Meldung("sich_geheim_ohne_pw")
    if passwort:
        S.passwort_pruefen(passwort)
    dateien = {"sicherung.json": json.dumps(sicherung(mit_geheimnissen), ensure_ascii=False, indent=1).encode()}
    try:
        for n in os.listdir(BILDER):
            if S.BILD.fullmatch(n):
                dateien[f"bilder/{n}"] = os.path.join(BILDER, n)        # Pfade: fließen stückweise ins ZIP (Audit B6)
    except OSError:
        pass
    for n in {x["optionen"]["datei"] for l in einst()["layouts"] for x in l["elemente"] if x["typ"] == "pdf" and x["optionen"]["datei"]}:
        for i in range(1, PDF.seiten(PDF_ORDNER, n) + 1):             # Seiten der PDFs in Layouts (seit 0.21)
            dateien[f"pdf/{n}/{i}.jpg"] = os.path.join(PDF_ORDNER, n, f"{i}.jpg")
    for q in einst()["quellen"]:                 # hochgeladene Dateien der Datenquellen (seit 0.26)
        if q.get("datei") and os.path.exists(os.path.join(Q.DATEIEN, q["datei"]["hash"])):
            dateien[f"quelldateien/{q['datei']['hash']}"] = os.path.join(Q.DATEIEN, q["datei"]["hash"])
    if qn.verlauf:
        with qn.verlauf.sperre:
            dateien["verlauf.json"] = json.dumps(qn.verlauf.reihen).encode()
    dateien["todo.json"] = TODO.als_bytes()      # ausgeblendete Einträge von „Zu erledigen“ (seit 0.35)
    dateien["protokoll.json"] = PROTOKOLL.als_bytes()            # seit 0.38
    dateien["layout-versionen.json"] = VERSIONEN.als_bytes()
    # eigene Medien: Bilder immer, Videos nur bis MEDIEN_SICHERUNG_MAX insgesamt (sonst wird die ZIP unhandlich)
    ausgelassen, summe = [], 0
    for m in sorted(einst()["medien"], key=lambda x: x["art"] != "bild"):
        p = os.path.join(MEDIEN, m["datei"])
        if not os.path.exists(p) or f"medien/{m['datei']}" in dateien:
            continue
        g = os.path.getsize(p)
        if m["art"] == "video" and summe + g > MEDIEN_SICHERUNG_MAX:
            ausgelassen.append(m["name"])
            continue
        summe += g
        dateien[f"medien/{m['datei']}"] = p
    if mit_geheimnissen:                         # seit 0.76 überall (bis 0.75 nur Docker): Zugänge, nur als Hash
        roh = open(KO.PFAD, "rb").read() if not DB.aktiv() and os.path.exists(KO.PFAD) else KO.als_bytes()
        if roh:
            dateien["verwaltung.json"] = roh
    if DB.aktiv():                               # seit 0.79: die Datenbank, kopiert über die Backup-API von sqlite3
        dateien["signagecast.db"] = DB.sicherung_bytes(mit_geheimnissen)
    dateien["manifest.json"] = json.dumps({"art": S.ART, "version": VERSION, "erstellt": time.strftime("%Y-%m-%d %H:%M"),
                                           "mit_geheimnissen": bool(mit_geheimnissen), "verschluesselt": bool(passwort),
                                           "medien_ausgelassen": ausgelassen,
                                           "dateien": sorted(dateien)}, indent=1).encode()
    if ziel is not None:                         # seit 0.45: nicht in die Reserve schreiben (Fehler wird gemeldet)
        SP.pruefen(DATEN, sum(len(x) if isinstance(x, bytes) else os.path.getsize(x) for x in dateien.values()))
    return S.erstellen(dateien, passwort, ziel)


def sicherung_ablegen(ordner, geheim, passwort, auto, behalten=None):
    """Sicherung direkt in eine Datei im Ordner, ohne sie ganz im Arbeitsspeicher zu halten (Audit B6) – Name zurück."""
    return S.ablegen(ordner, lambda f: sicherung_zip(geheim, passwort, f), auto, geheim, behalten)


def sicherung_zip_einspielen(roh, passwort=None, mit_strikes=True):
    dateien = S.lesen(roh, passwort)
    d = json.loads(dateien["sicherung.json"])

    def auspacken(name, pfad):                     # stückweise, nie an Ort und Stelle (Stand vor dem Update)
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with dateien.oeffnen(name) as f:
            JD.roh_schreiben(pfad, f)
    for name in dateien:                           # Dateien vor den Einstellungen (Audit B6)
        m = re.fullmatch(r"pdf/([0-9a-f]{16})/(\d{1,3})\.jpg", name)
        if name.startswith("bilder/") and S.BILD.fullmatch(name[7:]):
            auspacken(name, os.path.join(BILDER, name[7:]))
        elif name.startswith("medien/") and re.fullmatch(r"[0-9a-f]{16}\.(jpg|png|mp4|webm)", name[7:]):
            auspacken(name, os.path.join(MEDIEN, name[7:]))
        elif m:
            auspacken(name, os.path.join(PDF_ORDNER, m.group(1), m.group(2) + ".jpg"))
        elif name.startswith("quelldateien/") and Q.DATEI_NAME.fullmatch(name[13:]):
            auspacken(name, os.path.join(Q.DATEIEN, name[13:]))
    einspielen(d, mit_strikes=mit_strikes)        # vor Gruppen und Zugängen: die räumen gegen die neuen Kanäle auf
    if "verlauf.json" in dateien and qn.verlauf:
        reihen = json.loads(dateien["verlauf.json"])
        with qn.verlauf.sperre:
            qn.verlauf.reihen = {k: v for k, v in reihen.items() if isinstance(v, list)}
        qn.verlauf.speichern()
    if "todo.json" in dateien:
        TODO.einspielen(dateien["todo.json"])
    teile = None
    if "signagecast.db" in dateien:                # seit 0.79: Protokoll, Versionen und Zugänge aus der Datenbank der Sicherung
        try:
            teile = DB.aus_sicherung(dateien["signagecast.db"])
        except DB.Fehler as f:                     # dann die JSON-Fassungen daneben (stehen in jeder Sicherung)
            print("Sicherung:", f, flush=True)
    if teile is not None:
        PROTOKOLL.einspielen(json.dumps({"eintraege": teile["protokoll"]}).encode())
        VERSIONEN.einspielen(json.dumps({"layouts": teile["layouts"], "geloescht": teile["geloescht"]}).encode())
        if teile["konten"]:
            zugaenge_einspielen(json.dumps({"konten": teile["konten"]}).encode())
        GALERIE.einspielen(teile.get("eintraege"), MEDIEN)  # seit 0.92.2 (Audit D2): Einträge der Playlists
        try:                                       # seit 0.82: Kanalgruppen (ältere Sicherungen: keine), geprüft
            DB.gruppen_schreiben(GR.bereinigen(teile.get("gruppen")))
        except DB.FEHLER as f:
            print("Sicherung: Gruppen nicht eingespielt –", f, flush=True)
    else:
        if "protokoll.json" in dateien:            # seit 0.38: Einträge der Sicherung und eigene zusammen
            PROTOKOLL.einspielen(dateien["protokoll.json"])
        if "layout-versionen.json" in dateien:
            VERSIONEN.einspielen(dateien["layout-versionen.json"])
        if "verwaltung.json" in dateien:
            zugaenge_einspielen(dateien["verwaltung.json"])
    try:                                           # seit 0.82: auf jedem Weg (auch ohne signagecast.db)
        GR.kanal_weg({t["id"] for t in einst()["fernseher"]})
    except DB.FEHLER as f:
        print("Sicherung: Gruppen nicht aufgeräumt –", f, flush=True)
    return json.loads(dateien["manifest.json"])


def zugaenge_einspielen(roh):
    """Zugänge der eigenen Verwaltung aus einer Sicherung (seit 0.76 auf allen Installationsarten). Eine Sitzung bleibt nur,
    wenn ihr Zugang vorher und nachher mit demselben Passwort besteht; außerhalb von Docker startet 19090, falls nötig.
    Eine Datei ohne brauchbares Konto bleibt liegen (sonst wäre die Verwaltung danach zu)."""
    if not KO.gueltig(roh):
        return
    vorher = KO.abdruck()
    KO.einspielen_roh(roh)
    nachher = KO.abdruck()
    for name in set(vorher) | {n for _, n in list(VW.sitzungen.values())}:
        if name not in vorher or nachher.get(name) != vorher[name]:
            VW.abmelden_konto(name)
    if not CONTAINER:
        VW.einschalten(PultServer.tls)


def sicherung_schleife():
    """Automatische Sicherung nach Plan (täglich/wöchentlich zur Uhrzeit), abgelegt im Container, die letzten N bleiben."""
    erledigt = None
    while True:
        si = einst()["sicherung"]
        jetzt = time.localtime()
        heute = time.strftime("%Y-%m-%d", jetzt)
        faellig = si["plan"] != "aus" and time.strftime("%H:%M", jetzt) == si["uhrzeit"] and erledigt != heute \
            and (si["plan"] == "taeglich" or jetzt.tm_wday == si["wochentag"])
        if faellig:
            erledigt = heute
            try:
                geheim = si["mit_geheimnissen"]
                zustand["sicherung_auto"] = {"zeit": time.strftime("%Y-%m-%d %H:%M"), "fehler_m": None,
                                             "name": sicherung_ablegen(SICHERUNGEN, geheim, si["passwort"] if geheim else None,
                                                                       True, si["behalten"])}
                if si["ziel"]["ort"]:                # seit 0.48: Kopie in einen Speicherort
                    try:
                        sicherung_ins_ziel(zustand["sicherung_auto"]["name"], si)
                        zustand["sicherung_auto"]["ziel_ok"] = True
                    except Exception as ex:
                        zustand["sicherung_auto"].update(ziel_ok=False, ziel_fehler_m=M.als_dict(ex))
            except Exception as ex:
                zustand["sicherung_auto"] = {"zeit": time.strftime("%Y-%m-%d %H:%M"), "fehler": str(ex)[:200], "fehler_m": M.als_dict(ex)}
        time.sleep(20)


def einspielen(d, mit_strikes=True):
    if not isinstance(d, dict) or d.get("art") not in ("signagecast-sicherung", "signagecast-profil",
                                                         "tv-stream-sicherung", "tv-stream-profil"):   # alte Namen (bis 0.4.1)
        raise E.Fehler("e_einspielen")
    if "einstellungen" in d:
        neu = d["einstellungen"]
        if isinstance(neu, dict) and isinstance(neu.get("webhook"), dict) and not neu["webhook"].get("token"):
            neu["webhook"]["token"] = einst()["webhook"]["token"]
        if isinstance(neu, dict):
            neu["google"] = dict(neu.get("google") if isinstance(neu.get("google"), dict) else {},   # nie aus der Sicherung
                                 schluessel=einst()["google"]["schluessel"])                    # (seit 0.89): vorhandenen behalten
        if isinstance(neu, dict) and isinstance(neu.get("suche"), dict) and not neu["suche"].get("api_schluessel"):
            neu["suche"]["api_schluessel"] = einst()["suche"]["api_schluessel"]     # ohne Geheimnisse: vorhandenen behalten
        bn_behalten(neu, auch_leer=True)
        pult_behalten(neu)
        if isinstance(neu, dict) and isinstance(neu.get("sicherung"), dict) and not neu["sicherung"].get("passwort"):
            neu["sicherung"]["passwort"] = einst()["sicherung"]["passwort"]     # ohne Geheimnisse: vorhandenes behalten
        if isinstance(neu, dict) and isinstance(neu.get("quellen"), list):
            # Sicherung ohne Geheimnisse: leere geheime Werte aus der laufenden Einrichtung übernehmen
            for q in neu["quellen"]:
                for k in q.get("kopf") or []:
                    if k.get("geheim") and not k.get("wert"):
                        k["wert"] = Q.MASKE
            Q.demaskieren(neu["quellen"], einst()["quellen"])
        with einst_sperre:                              # Audit D1
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), neu))
        try:                                       # seit 0.82: gelöschte Kanäle aus den Gruppen
            GR.kanal_weg({t["id"] for t in einst()["fernseher"]})
        except DB.FEHLER as f:
            print("Sicherung: Gruppen nicht aufgeräumt –", f, flush=True)
        render_schreiben(einst())
    if "streams" in d:
        s = d["streams"]
        if not isinstance(s.get("streams"), dict):
            raise E.Fehler("e_streamliste")
        for sid, x in s["streams"].items():
            if not (ID.fullmatch(sid) or re.fullmatch(r"UC[\w-]{22}", sid)):
                raise E.Fehler("e_stream_id", id=repr(sid))
        streams._speichern({"streams": s["streams"], "abgelehnt": [a for a in s.get("abgelehnt", []) if isinstance(a, str)]})
    if isinstance(d.get("player"), dict) and isinstance(d["player"].get("geraete"), list):   # Pis behalten ihre Schlüssel
        with PL.sperre:
            PL.daten.clear()
            PL.daten.update(dict(PL._leer(), **d["player"]))
            PL.speichern(PL.daten)
    if mit_strikes and isinstance(d.get("strikes"), dict):
        from streams import STRIKES, schreib
        schreib(STRIKES, d["strikes"])
    streams.einsortieren()                       # Streams unbekannter Kategorien nach „neu“ (seit 0.37)
    neu_liste.set()


class SicherungRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_sicherung(self, pfad, q):
        return self.antwort(200, sicherung((q.get("geheim") or ["0"])[0] == "1"))

    def get_sicherungen(self, pfad, q):
        return self.antwort(200, {"ok": True, "liste": S.liste(SICHERUNGEN), "auto": zustand.get("sicherung_auto"),
                                  "aes": S.pyzipper is not None})

    def get_sicherung_datei(self, pfad, q):
        name = (q.get("name") or [""])[0]
        if not S.NAME.fullmatch(name) or not os.path.exists(os.path.join(SICHERUNGEN, name)):
            return self.antwort(404, {"ok": False})
        with open(os.path.join(SICHERUNGEN, name), "rb") as f:
            return self.herunterladen(f.read(), "signagecast-" + name, "application/zip")

    def post_sicherung_erstellen(self, p, d):
        geheim = bool(d.get("mit_geheimnissen"))
        return {"name": sicherung_ablegen(SICHERUNGEN, geheim, str(d.get("passwort") or "") or None, False)}

    def post_sicherung_loeschen(self, p, d):
        name = str(d.get("name", ""))
        if not S.NAME.fullmatch(name):
            raise M.Meldung("sich_name")
        os.remove(os.path.join(SICHERUNGEN, name))
        return {}

    def post_sicherung_zip(self, p, d):
        if d.get("ort"):                      # seit 0.48: direkt aus einem Speicherort
            roh = ORTE.lesen(str(d["ort"]), SO.rel_pfad(d.get("pfad")), 400 * 2 ** 20, DATEN)
        else:
            roh = base64.b64decode(str(d.get("daten", "")).split(",")[-1], validate=False)
        SP.pruefen(DATEN, len(roh) * 2)      # Bilder/Medien der Sicherung werden ausgepackt
        return {"manifest": sicherung_zip_einspielen(roh, str(d.get("passwort") or "") or None, bool(d.get("strikes")))}

    def post_sicherung(self, p, d):
        einspielen(d, mit_strikes=bool(d.get("strikes")))
        return {}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/sicherung'], 39, 'get_sicherung'),
    ('GET', 'exakt', ['/api/sicherungen'], 41, 'get_sicherungen'),
    ('GET', 'exakt', ['/api/sicherung/datei'], 42, 'get_sicherung_datei'),
    ('POST', 'exakt', ['/api/sicherung/erstellen'], 30, 'post_sicherung_erstellen'),
    ('POST', 'exakt', ['/api/sicherung/loeschen'], 31, 'post_sicherung_loeschen'),
    ('POST', 'exakt', ['/api/sicherung/zip'], 32, 'post_sicherung_zip'),
    ('POST', 'exakt', ['/api/sicherung'], 65, 'post_sicherung'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_medien import GALERIE, MEDIEN, PDF_ORDNER   # noqa: E402
import konten as KO   # noqa: E402
import verwaltung as VW   # noqa: E402
from kern import einst_sperre, BILDER, CONTAINER, ORTE, PultServer, PROTOKOLL, TODO, VERSION, VERSIONEN, bn_behalten, bn_geheim, einst, neu_liste, pult_behalten, qn, streams, zustand   # noqa: E402
from kette import render_schreiben   # noqa: E402
