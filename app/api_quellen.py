# SignageCast – Datendienst, Ding „Datenquellen“: CSV-Import und die Routen der Datenquellen.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import base64, os, time
from streams import DATEN
import bewertungen as BW
import csvimport as CSV
import meldung as M
import quellen as Q
import speicher as SP
import speicherorte as SO


# ---------- CSV-Import (seit 0.26) ----------
def csv_roh(d):
    """Rohdaten für den CSV-Import: {"daten": base64} | {"datei": hash} | {"speicherort": {ort, pfad}} | {"quelle": {...}}."""
    if d.get("daten"):
        roh = base64.b64decode(str(d["daten"]).split(",")[-1], validate=False)
        if len(roh) > Q.MAX_DATEI:
            raise Q.Fehler("zu_gross", mb=Q.MAX_DATEI // 1_000_000)
        return roh
    if d.get("datei"):
        return Q.datei_lesen(str(d["datei"]))
    if isinstance(d.get("speicherort"), dict):       # seit 0.48: Datei in einem Speicherort
        return ORTE.lesen(str(d["speicherort"].get("ort", "")), SO.rel_pfad(d["speicherort"].get("pfad")), Q.MAX_DATEI, DATEN)
    if isinstance(d.get("quelle"), dict):
        roh = [dict(d["quelle"], art="text", herkunft="url")]
        Q.demaskieren(roh, einst()["quellen"])
        return Q.holen(Q.pruefen(roh)[0])[0]
    raise M.Meldung("csv_leer")


def csv_analysieren(d):
    return CSV.analysieren(csv_roh(d), d.get("optionen") if isinstance(d.get("optionen"), dict) else None)


class QuellenRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_quellen_status(self, pfad, q):
        return self.antwort(200, {"ok": True, "status": qn.status()})

    def get_google_stand(self, pfad, q):
        # seit 0.89: Google-Abrufe dieses Monats (nur Zahlen) für „kostenlos bleiben“ – nie der Schlüssel
        g = einst()["google"]
        return self.antwort(200, {"ok": True, "stand": dict(BW.stand(), grenze=BW.grenzen(g)[0], kostenlos=g["kostenlos"],
                                                            bis=BW.naechster_monat())})

    def get_quellen_daten(self, pfad, q):
        qid = (q.get("id") or [""])[0]
        d = qn.daten(qid)
        if isinstance(d, dict) and "bild" in d and isinstance(d.get("bild"), bytes):
            d = {"bild": f"{d['typ']}, {d['groesse'] // 1024} KB"}
        st_ = qn.stand.get(qid) or {}
        return self.antwort(200, {"ok": d is not None, "daten": Q.gekuerzt(d), "fehler": st_.get("fehler"), "fehler_m": st_.get("fehler_m")})

    def post_quellen_datei(self, p, d):
        # Datei für eine Datenquelle hochladen (seit 0.26), höchstens 1 MB
        roh = base64.b64decode(str(d.get("daten", "")).split(",")[-1], validate=False)
        name = os.path.basename(str(d.get("name", "")))[:80]
        SP.pruefen(DATEN, len(roh))
        return {"datei": {"hash": Q.datei_ablegen(roh), "name": name or "datei", "groesse": len(roh)}, "art": Q.datei_art(roh, name)}

    def post_csv_analysieren(self, p, d):
        # CSV-Import, allgemein (seit 0.26): Inhalt, hochgeladene Datei oder Datenquelle
        return csv_analysieren(d)

    def post_quellen_curl(self, p, d):
        try:
            return Q.aus_curl(d.get("befehl", ""))
        except Q.Fehler:
            raise                             # Meldung mit Kennung bleibt erhalten

    def post_quellen_test(self, p, d):
        try:
            roh = [d.get("quelle") or {}]
            Q.demaskieren(roh, einst()["quellen"])
            q = Q.pruefen(roh)[0]
            if q["art"] == "video":
                t0 = time.time()
                v = video_pruefen(q)
                return {"dauer_ms": round((time.time() - t0) * 1000), "daten": v}
            daten, ms = qn.abrufen(q)
        except Q.Fehler:
            raise                             # Meldung mit Kennung bleibt erhalten
        if q["art"] == "bild":
            return {"ok": True, "dauer_ms": ms, "daten": {"bild": f"{daten['typ']}, {daten['groesse'] // 1024} KB"},
                    "bild": f"data:{daten['typ']};base64,{base64.b64encode(daten['bild']).decode()}" if daten["groesse"] < 1_500_000 else None}
        return {"ok": True, "dauer_ms": ms, "daten": Q.gekuerzt(daten)}

    # ---------- Google-Bewertungen (seit 0.89) ----------
    def post_quellen_google_suche(self, p, d):
        # Ort suchen (Text Search, SKU „Text Search Pro“): Treffer mit Place ID – gespeichert wird später nur die Place ID
        e = einst()
        return {"treffer": BW.suchen(e["google"]["schluessel"], d.get("text"), e["sprache"] or "de", grenze=BW.grenzen(e["google"])[1])}

    def post_quellen_bewertungen(self, p, d):
        # Bewertungen einer Google-Quelle zum Freigeben: aus dem Arbeitsspeicher, wenn ein Bildschirm sie gerade zeigt,
        # sonst ein frischer Abruf – der nirgends bleibt (nur in dieser Antwort)
        qid = str(d.get("id") or "")
        q = next((x for x in einst()["quellen"] if x["id"] == qid and x["art"] == "google"), None)
        if not q:
            raise M.Meldung("q_google_ort", id=qid)
        roh, st_ = qn.roh(qid), qn.stand.get(qid) or {}
        frisch = roh is None or bool(d.get("neu"))
        if frisch:
            roh, _ = qn.abrufen(q)
        fr = q.get("freigabe") or {}
        return {"ort": roh["ort"], "bewertung": roh["bewertung"], "anzahl": roh["anzahl"], "maps": roh["maps"],
                "abruf": int(time.time()) if frisch else int(st_.get("abruf") or 0), "frisch": frisch,
                "bewertungen": [dict(b, freigabe=fr.get(b["id"])) for b in roh["bewertungen"]]}

    def post_google_testen(self, p, d):
        # UI-Regel Punkt 20: Schlüssel testen mit genau den Daten, die später erscheinen – Bewertungen des ersten Orts
        # (oder, ohne Google-Quelle, eines bekannten Orts), konkrete Fehler. Der Schlüssel geht nie zurück.
        e = einst()
        k = str(d.get("schluessel") or "").strip() or e["google"]["schluessel"]
        sprache = e["sprache"] or "de"
        q = next((x for x in e["quellen"] if x["art"] == "google"), None)
        abrufe, pid = 1, q["google"]["place_id"] if q else ""
        if not pid:
            treffer = BW.suchen(k, BW.TESTORT.get(sprache, BW.TESTORT["de"]), sprache, grenze=BW.grenzen(e["google"])[1])
            if not treffer:
                raise M.Meldung("g_keine")
            pid, abrufe = treffer[0]["place_id"], 2
        r = BW.details(k, pid, sprache, grenze=BW.grenzen(e["google"])[0])
        if not r["bewertungen"]:
            raise M.Meldung("g_keine")
        return {"ort": r["ort"], "bewertung": r["bewertung"], "anzahl": r["anzahl"], "abrufe": abrufe, "eigener_ort": bool(q),
                "bewertungen": [{k2: b[k2] for k2 in ("sterne", "autor", "wann")} | {"text": b["text"][:160]} for b in r["bewertungen"][:3]]}

    def post_quellen_jetzt(self, p, d):
        s = qn.stand.get(str(d.get("id", "")))
        if s:
            s["naechster"] = 0
            qn.neu.set()
        return {}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/quellen/status'], 43, 'get_quellen_status'),
    ('GET', 'exakt', ['/api/quellen/daten'], 44, 'get_quellen_daten'),
    ('GET', 'exakt', ['/api/google/stand'], 44, 'get_google_stand'),
    ('POST', 'exakt', ['/api/quellen/datei'], 33, 'post_quellen_datei'),
    ('POST', 'exakt', ['/api/csv/analysieren'], 34, 'post_csv_analysieren'),
    ('POST', 'exakt', ['/api/quellen/curl'], 35, 'post_quellen_curl'),
    ('POST', 'exakt', ['/api/quellen/test'], 36, 'post_quellen_test'),
    ('POST', 'exakt', ['/api/quellen/jetzt'], 38, 'post_quellen_jetzt'),
    ('POST', 'exakt', ['/api/quellen/google-suche'], 38, 'post_quellen_google_suche'),
    ('POST', 'exakt', ['/api/quellen/bewertungen'], 38, 'post_quellen_bewertungen'),
    ('POST', 'exakt', ['/api/google/testen'], 38, 'post_google_testen'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_live import video_pruefen   # noqa: E402
from kern import ORTE, einst, qn   # noqa: E402
