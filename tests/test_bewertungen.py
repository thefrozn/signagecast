# Google-Bewertungen (seit 0.89, Sprint 5 Teil C): nur die offizielle Places API (New), nur freigegebene Bewertungen,
# nur live und nur im Arbeitsspeicher (geholt nur, solange ein Bildschirm sie zeigt, höchstens einmal je Abstand, nie
# in daten.json, nie im Verlauf, nie beim Pi-Agenten), dauerhaft nur Place ID + Freigabe je Kennung. Den Schlüssel kann
# man über Verwaltung, MCP und API setzen, aber nie lesen; keine Sicherung enthält ihn.
import copy, io, json, os, re, sys, tempfile, time, types, unittest, urllib.error
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
BASIS = os.path.dirname(HIER)
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_quellen as AQ         # noqa: E402
import api_sicherung as ASI      # noqa: E402
import api_system as AS          # noqa: E402
import bewertungen as BW         # noqa: E402
import einstellungen as E        # noqa: E402
import kern as K                 # noqa: E402
import layouts as L              # noqa: E402
import mcp as MCP                # noqa: E402
import meldung as M              # noqa: E402
import quellen as Q              # noqa: E402
import rollen as R               # noqa: E402

SCHLUESSEL = "AIzaSyGeheimGeheimGeheimGeheimGeheim12"
PID = "ChIJ7cv00DwsDkcRAQEqoLrbDvU"
ANTWORT = {"id": PID, "displayName": {"text": "Bäckerei Nord", "languageCode": "de"}, "rating": 4.66, "userRatingCount": 128,
           "googleMapsUri": "https://maps.google.com/?cid=1",
           "reviews": [{"name": f"places/{PID}/reviews/Rev{i}AbC", "rating": 5 - i % 2, "relativePublishTimeDescription": "vor 2 Wochen",
                        "text": {"text": f"Übersetzt {i}", "languageCode": "de"}, "originalText": {"text": f"Sehr lecker {i}", "languageCode": "de"},
                        "authorAttribution": {"displayName": f"Kunde {i}", "uri": "https://www.google.com/maps/contrib/1",
                                              "photoUri": "https://lh3.googleusercontent.com/a/x"},
                        "publishTime": "2026-11-20T10:00:00Z", "googleMapsUri": "https://www.google.com/maps/reviews/x"} for i in range(5)]}
for i, r in enumerate(ANTWORT["reviews"]):
    if i == 4:
        r["visitDate"] = {"year": 2026, "month": 10}


class Antwort(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fehler(code, grund=None, text="", status=""):
    body = {"error": {"code": code, "message": text, "status": status,
                      "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": grund}] if grund else []}}
    return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(json.dumps(body).encode()))


def quelle(**k):
    return dict({"id": "bew", "name": "Bewertungen", "art": "google", "google": {"place_id": PID}, "intervall_s": 3600, "aktiv": True,
                 "freigabe": {"Rev0AbC": True, "Rev1AbC": False, "Rev2AbC": True}}, **k)


class PlacesApi(unittest.TestCase):
    def test_nur_offizielle_schnittstelle_und_feldmaske(self):
        gesehen = []

        def urlopen(anf, timeout=0):
            gesehen.append(anf)
            return Antwort(json.dumps(ANTWORT).encode())
        with mock.patch.object(BW.urllib.request, "urlopen", urlopen):
            d = BW.details(SCHLUESSEL, PID, "de")
        a = gesehen[0]
        self.assertTrue(a.full_url.startswith(f"https://places.googleapis.com/v1/places/{PID}?"))
        self.assertEqual(a.get_header("X-goog-fieldmask"), "id,displayName,rating,userRatingCount,googleMapsUri,reviews")
        self.assertEqual(a.get_header("X-goog-api-key"), SCHLUESSEL)          # Schlüssel im Kopf, nie in der Adresse
        self.assertNotIn(SCHLUESSEL, a.full_url)
        self.assertEqual((d["ort"], d["bewertung"], d["anzahl"]), ("Bäckerei Nord", 4.7, 128))
        b = d["bewertungen"]
        self.assertEqual(len(b), 5)
        self.assertEqual(b[0]["id"], "Rev0AbC")                               # nur die Kennung aus places/…/reviews/<kennung>
        self.assertEqual(b[0]["text"], "Sehr lecker 0")                       # Original, keine Übersetzung
        self.assertEqual((b[0]["autor"], b[0]["wann"], b[4]["besuch"]), ("Kunde 0", "vor 2 Wochen", "2026-10"))

    def test_suche_liefert_place_id(self):
        def urlopen(anf, timeout=0):
            self.assertEqual(json.loads(anf.data)["textQuery"], "Bäckerei Nord Köln")
            self.assertEqual(anf.get_header("X-goog-fieldmask"), "places.id,places.displayName,places.formattedAddress")
            return Antwort(json.dumps({"places": [{"id": PID, "displayName": {"text": "Bäckerei Nord"}, "formattedAddress": "Köln"},
                                                  {"id": "x y"}]}).encode())
        with mock.patch.object(BW.urllib.request, "urlopen", urlopen):
            t = BW.suchen(SCHLUESSEL, "Bäckerei Nord Köln")
        self.assertEqual(t, [{"place_id": PID, "name": "Bäckerei Nord", "adresse": "Köln"}])
        with self.assertRaises(BW.Fehler) as f:
            BW.suchen(SCHLUESSEL, "ab")
        self.assertEqual(f.exception.code, "g_suche_kurz")

    def test_fehler_konkret(self):
        for ausnahme, code in ((fehler(400, "API_KEY_INVALID", "API key not valid."), "g_ungueltig"),
                               (fehler(403, "SERVICE_DISABLED", "Places API (New) has not been used in project 1"), "g_nicht_aktiviert"),
                               (fehler(403, "API_KEY_SERVICE_BLOCKED"), "g_gesperrt"), (fehler(403, "API_KEY_HTTP_REFERRER_BLOCKED"), "g_gesperrt"),
                               (fehler(403, "BILLING_DISABLED", "This API method requires billing to be enabled."), "g_abrechnung"),
                               (fehler(429, status="RESOURCE_EXHAUSTED"), "g_kontingent"), (fehler(404, status="NOT_FOUND"), "g_ort_weg"),
                               (fehler(500, status="INTERNAL"), "g_fehler"), (urllib.error.URLError("dns"), "g_netz")):
            with mock.patch.object(BW.urllib.request, "urlopen", side_effect=ausnahme):
                with self.assertRaises(BW.Fehler) as f:
                    BW.details(SCHLUESSEL, PID)
            self.assertEqual(f.exception.code, code)
            self.assertIn(code, M.DE)
            self.assertIn(code + ":", open(os.path.join(BASIS, "cockpit", "signagecast", "texte-en.js"), encoding="utf-8").read())
            self.assertNotIn(SCHLUESSEL, str(f.exception))
        for k, code in (("", "g_ohne_schluessel"), ("kurz", "g_format")):
            with self.assertRaises(BW.Fehler) as f:
                BW.details(k, PID)
            self.assertEqual(f.exception.code, code)

    def test_testweiche_nur_lokal(self):
        import importlib
        for wert, erwartet in (("http://127.0.0.1:18999", "http://127.0.0.1:18999/v1"), ("http://boese.example:80", BW.BASIS),
                               ("https://127.0.0.1:18999", BW.BASIS), ("http://127.0.0.1:18999/x", BW.BASIS), ("", BW.BASIS)):
            with mock.patch.dict(os.environ, {"SC_GOOGLE_TEST": wert}):
                self.assertEqual(importlib.reload(BW).BASIS, erwartet, wert)
        importlib.reload(BW)
        self.assertEqual(BW.BASIS, "https://places.googleapis.com/v1")

    def test_kostenlos_bleiben(self):
        alt_zaehler = BW.ZAEHLER
        BW.ZAEHLER = os.path.join(tempfile.mkdtemp(), "google-abrufe.json")
        try:
            gesehen = []

            def urlopen(anf, timeout=0):
                gesehen.append(anf)
                return Antwort(json.dumps(ANTWORT).encode())
            with mock.patch.object(BW.urllib.request, "urlopen", urlopen):
                for _ in range(3):
                    BW.details(SCHLUESSEL, PID, grenze=3)
                with self.assertRaises(BW.Fehler) as f:                   # Grenze erreicht: Google wird gar nicht gefragt
                    BW.details(SCHLUESSEL, PID, grenze=3)
                self.assertEqual(f.exception.code, "g_frei_aufgebraucht")
                self.assertEqual(f.exception.p["bis"], BW.naechster_monat())
                self.assertEqual(len(gesehen), 3)
                BW.details(SCHLUESSEL, PID, grenze=None)                    # ohne „kostenlos bleiben“: weiter
                self.assertEqual(len(gesehen), 4)
            st = json.load(open(BW.ZAEHLER))
            self.assertEqual((st["details"], st["suche"]), (4, 0))
            self.assertEqual(set(st), {"monat", "details", "suche"})        # nur Zahlen, nie Inhalte
            # neuer Google-Monat (pazifische Zeit): wieder bei 0
            spaeter = BW.datetime.datetime(2099, 1, 1, 0, 30, tzinfo=BW.GOOGLE_ZEIT)
            self.assertEqual(BW.stand(spaeter)["details"], 0)
            self.assertEqual(BW.naechster_monat(BW.datetime.datetime(2026, 12, 31, 23, 0, tzinfo=BW.GOOGLE_ZEIT)), "2027-01-01")
            self.assertEqual(BW.grenzen({"kostenlos": True, "grenze": 500}), (500, BW.FREI_SUCHE))
            self.assertEqual(BW.grenzen({"kostenlos": False, "grenze": 500}), (None, None))
            self.assertIn("g_frei_aufgebraucht", BW.SCHLUESSEL_FEHLER)        # Warnsymbol zeigt auf die Karte „Google“
        finally:
            BW.ZAEHLER = alt_zaehler

    def test_foto_nur_von_google(self):
        with mock.patch.object(BW.urllib.request, "urlopen") as u:
            self.assertIsNone(BW.foto("https://boese.example/x.jpg"))
            self.assertIsNone(BW.foto("http://lh3.googleusercontent.com/a"))
            u.assert_not_called()

    def test_abrufe_im_monat(self):
        self.assertEqual(BW.abrufe_im_monat(3600), 744)             # 60 min: ein Ort passt ins Gratis-Kontingent (1.000)
        self.assertGreater(BW.abrufe_im_monat(1800), BW.FREI_JE_MONAT)


class Datenquelle(unittest.TestCase):
    def test_pruefen(self):
        q = Q.pruefen([dict(quelle(), intervall_s=60, url="https://x", kopf=[{"name": "X", "wert": "y"}],
                            freigabe={"Rev0AbC": True, "böse id!": True, "Rev1AbC": 0})])[0]
        self.assertEqual(q["intervall_s"], Q.GOOGLE_MIN_S)               # mindestens 15 min
        self.assertEqual((q["url"], q["kopf"], q["google"]), ("", [], {"place_id": PID}))
        self.assertEqual(q["freigabe"], {"Rev0AbC": True, "Rev1AbC": False})
        self.assertEqual(Q.pruefen([{"id": "neu", "art": "google", "google": {"place_id": PID}}])[0]["intervall_s"], 3600)
        with self.assertRaises(Q.Fehler) as f:
            Q.pruefen([dict(quelle(), google={})])
        self.assertEqual(f.exception.code, "q_google_ort")
        # dauerhaft nur Place ID und Freigabe – nichts von Google sonst (Name, Adresse, Texte)
        self.assertEqual(set(q) - {"id", "name", "art", "url", "methode", "kopf", "inhalt", "intervall_s", "aktiv", "format", "herkunft"},
                         {"google", "freigabe"})

    def lauf(self, q, e_extra=None, abruf=None):
        e = {"quellen": [q], "google": {"schluessel": SCHLUESSEL}, "sprache": "de", "layouts": []}
        e.update(e_extra or {})
        verlauf = os.path.join(tempfile.mkdtemp(), "verlauf.json")
        qn = Q.Quellen(lambda: e, verlauf_datei=verlauf)
        aufrufe = []

        def holen(*a, **k):
            aufrufe.append(a)
            if abruf:
                return abruf()
            return BW.zerlegen(ANTWORT)
        return qn, aufrufe, holen, e, verlauf

    def schritt(self, qn):
        """Eine Runde der Abruf-Schleife (ohne Warten)."""
        warten = qn.neu.wait
        qn.neu.wait = mock.Mock(side_effect=StopIteration)
        try:
            qn._runde()                     # seit 0.92.2 eine Runde für sich – schleife() fängt Fehler ab (Audit B5)
        except StopIteration:
            pass
        finally:
            qn.neu.wait = warten

    def test_nur_wenn_gezeigt_und_hoechstens_einmal_je_abstand(self):
        q = Q.pruefen([quelle()])[0]
        qn, aufrufe, holen, e, verlauf = self.lauf(q)
        with mock.patch.object(BW, "details", holen):
            self.schritt(qn)
            self.assertEqual(aufrufe, [])                               # niemand zeigt sie: kein Abruf
            qn.zeigt("bew")
            self.schritt(qn)
            self.assertEqual(len(aufrufe), 1)
            for _ in range(3):
                qn.zeigt("bew")
                self.schritt(qn)
            self.assertEqual(len(aufrufe), 1)                           # höchstens einmal je Abstand
            self.assertEqual([b["id"] for b in qn.daten("bew")["bewertungen"]], ["Rev0AbC", "Rev2AbC"])   # nur freigegebene
            self.assertEqual(len(qn.roh("bew")["bewertungen"]), 5)      # die Freigabe sieht alle
            # Karussell: kurz nicht gezeigt, wieder gezeigt – kein zusätzlicher Abruf
            qn.gezeigt["bew"] = time.time() - 600
            self.schritt(qn)
            qn.zeigt("bew")
            self.schritt(qn)
            self.assertEqual(len(aufrufe), 1)
            # älter als der Abstand: aus dem Arbeitsspeicher; gezeigt: neu holen
            qn.stand["bew"]["abruf"] -= 3601
            qn.stand["bew"]["naechster"] -= 3601
            qn.gezeigt["bew"] = time.time() - 600
            self.schritt(qn)
            self.assertIsNone(qn.roh("bew"))
            qn.zeigt("bew")
            self.schritt(qn)
            self.assertEqual(len(aufrufe), 2)
            # Freigabe ändern kostet keinen Abruf
            e["quellen"] = [dict(q, freigabe={"Rev3AbC": True})]
            self.schritt(qn)
            self.assertEqual(len(aufrufe), 2)
            self.assertEqual([b["id"] for b in qn.daten("bew")["bewertungen"]], ["Rev3AbC"])
            # Schlüssel entfernt: sofort weg
            e["google"] = {"schluessel": ""}
            self.schritt(qn)
            self.assertIsNone(qn.roh("bew"))
        self.assertFalse(os.path.exists(verlauf) and "bew" in open(verlauf).read())     # nie im Verlauf

    def test_einmal_taeglich_bleibt_im_arbeitsspeicher(self):
        q = Q.pruefen([quelle(intervall_s=86400)])[0]
        self.assertEqual(q["intervall_s"], 86400)
        qn, aufrufe, holen, e, _ = self.lauf(q)
        with mock.patch.object(BW, "details", holen):
            qn.zeigt("bew")
            self.schritt(qn)
            qn.stand["bew"]["abruf"] -= 6 * 3600                          # 6 h später, niemand zeigt sie
            qn.gezeigt["bew"] = time.time() - 6 * 3600
            self.schritt(qn)
            self.assertIsNotNone(qn.roh("bew"))                           # bleibt im Arbeitsspeicher bis zum nächsten Abruf
            qn.zeigt("bew")
            self.schritt(qn)
            self.assertEqual(len(aufrufe), 1)                             # einmal am Tag
            qn.stand["bew"]["abruf"] -= 18 * 3600 + 1                     # nach 24 h verworfen
            self.schritt(qn)
            self.assertIsNone(qn.roh("bew"))

    def test_fehler_ohne_alte_daten(self):
        q = Q.pruefen([quelle()])[0]
        antworten = [lambda: BW.zerlegen(ANTWORT), lambda: (_ for _ in ()).throw(BW.Fehler("g_netz", d="weg"))]
        qn, aufrufe, holen, e, _ = self.lauf(q, abruf=lambda: antworten[len(aufrufe) - 1]())
        with mock.patch.object(BW, "details", holen):
            qn.zeigt("bew")
            self.schritt(qn)
            self.assertIsNotNone(qn.daten("bew"))
            qn.stand["bew"]["naechster"] = 0
            qn.zeigt("bew")
            self.schritt(qn)
        self.assertIsNone(qn.roh("bew"))                                # ohne Internet nichts zeigen (keine alte Kopie)
        self.assertEqual(qn.status()["bew"]["fehler_m"]["code"], "g_netz")

    def test_status_ohne_texte(self):
        q = Q.pruefen([quelle()])[0]
        qn, aufrufe, holen, e, _ = self.lauf(q)
        with mock.patch.object(BW, "details", holen):
            qn.zeigt("bew")
            self.schritt(qn)
        st = qn.status()["bew"]
        self.assertIsNone(st["kurz"])
        self.assertEqual(st["google"], {"gezeigt": True, "n": 5, "frei": 2, "offen": 2, "bewertung": 4.7, "anzahl": 128, "freigaben": 2})
        self.assertNotIn("Sehr lecker", json.dumps(st))


class Bildschirm(unittest.TestCase):
    LAYOUT = {"id": "l1", "elemente": [
        {"id": "b1", "typ": "bewertungen", "optionen": {"quelle": "bew", "anzahl": 5}},
        {"id": "t1", "typ": "text", "optionen": {"text": "Note {bew:bewertung} · {bew:bewertungen.0.text}"}},
        {"id": "l1", "typ": "apiliste", "optionen": {"quelle": "bew", "pfad": "bewertungen", "zeile": "{text}", "anzahl": 5}}]}

    def qn(self):
        q = Q.pruefen([quelle()])[0]
        qn = Q.Quellen(lambda: {"quellen": [q], "google": {"schluessel": SCHLUESSEL}, "layouts": [self.LAYOUT]})
        qn.stand["bew"] = {"daten": BW.zerlegen(ANTWORT), "abruf": time.time(), "google": True}
        return qn, q

    def test_nie_in_daten_json(self):
        qn, q = self.qn()
        api, _ = Q.baustein_werte(self.LAYOUT, qn, "de", [q])
        roh = json.dumps(api, ensure_ascii=False)
        self.assertEqual(api["b1"], {"quelle": "bew"})                  # nur die Quelle, die Seite holt live
        self.assertNotIn("lecker", roh)
        self.assertNotIn("Kunde", roh)
        self.assertNotIn("4.7", roh)                                     # auch Platzhalter und andere Bausteine sehen nichts
        self.assertEqual(api["l1"]["zeilen"], [])

    def test_live_nur_freigegebene_und_nie_fuer_alte_agenten(self):
        qn, q = self.qn()
        code, d = Q.bewertungen_fuer_bildschirm(qn, "bew", [q], [self.LAYOUT], "Mozilla/5.0 Chrome")
        self.assertEqual(code, 200)
        self.assertEqual([b["id"] for b in d["bewertungen"]], ["Rev0AbC", "Rev2AbC"])
        self.assertEqual(d["bewertungen"][0]["foto"], "/bewertungen/bew/Rev0AbC.bild")
        self.assertEqual(Q.bewertungen_fuer_bildschirm(qn, "bew", [q], [self.LAYOUT], "SignageCast-Player/2.4")[0], 200)
        for ua in ("SignageCast-Player/2.3", "SignageCast-Player/2.0"):     # heben kleine Antworten auf der Karte auf
            self.assertEqual(Q.bewertungen_fuer_bildschirm(qn, "bew", [q], [self.LAYOUT], ua)[0], 404)
        self.assertEqual(Q.bewertungen_fuer_bildschirm(qn, "bew", [q], [], "")[0], 404)   # kein Layout zeigt sie
        self.assertEqual(Q.bewertungen_fuer_bildschirm(qn, "bew", [dict(q, aktiv=False)], [self.LAYOUT], "")[0], 404)
        q2 = dict(q, freigabe={})                                           # nichts freigegeben: nichts zeigen
        qn.einst = lambda: {"quellen": [q2], "google": {"schluessel": SCHLUESSEL}}
        self.assertEqual(Q.bewertungen_fuer_bildschirm(qn, "bew", [q2], [self.LAYOUT], ""), (200, {"ok": True, "da": False}))

    def test_agent_hebt_bewertungen_nie_auf(self):
        from agent_hilfe import agent
        A = agent()                                          # Agent-Paket wie auf dem Gerät (OFFLINE_LIVE, VERSION)
        OFF = AB = A
        self.assertTrue(OFF.OFFLINE_LIVE.match("/bewertungen/bew.json"))
        self.assertTrue(OFF.OFFLINE_LIVE.match("/bewertungen/bew/Rev0AbC.bild"))
        self.assertGreaterEqual(tuple(int(x) for x in AB.VERSION.split(".")), (2, 4))
        self.assertFalse(Q.agent_speichert(f"SignageCast-Player/{AB.VERSION}"))

    def test_baustein_im_layout_format(self):
        self.assertEqual(L.TYPEN["bewertungen"]["anzahl"][1], 5)
        l, _ = L.import_pruefen({"name": "B", "elemente": [{"typ": "bewertungen", "x": 1, "y": 1, "w": 12, "h": 6,
                                                            "optionen": {"quelle": "bew", "anzahl": 9, "wechsel_s": 1}}]}, (), quellen=["bew"])
        o = l["elemente"][0]["optionen"]
        self.assertEqual((o["quelle"], o["qr"]), ("bew", True))
        self.assertLessEqual(o["anzahl"], 5)                                 # Google liefert höchstens 5
        self.assertTrue(5 <= o["wechsel_s"] <= 120)


class Schluessel(unittest.TestCase):
    def test_nie_lesbar(self):
        e = copy.deepcopy(K.einst())
        e["google"] = {"schluessel": SCHLUESSEL, "kostenlos": True, "grenze": 1000}
        with mock.patch.object(K, "einst", lambda: e), mock.patch.object(ASI, "einst", lambda: e):
            self.assertEqual(K.einst_aussen()["google"]["gesetzt"], True)
            self.assertNotIn("schluessel", K.einst_aussen()["google"])
            for geheim in (False, True):                                 # auch nicht in der Sicherung mit Zugangsdaten
                self.assertNotIn(SCHLUESSEL, json.dumps(ASI.sicherung(geheim)))
        self.assertEqual(E.pruefen(dict(copy.deepcopy(K.einst()), google={"schluessel": SCHLUESSEL}))["google"]["schluessel"], SCHLUESSEL)
        with self.assertRaises(E.Fehler):
            E.pruefen(dict(copy.deepcopy(K.einst()), google={"schluessel": "nicht gültig!"}))
        g = E.pruefen(copy.deepcopy(K.einst()))["google"]
        self.assertEqual((g["kostenlos"], g["grenze"]), (True, 1000))                  # Standard: kostenlos bleiben
        with self.assertRaises(E.Fehler):
            E.pruefen(dict(copy.deepcopy(K.einst()), google={"grenze": 1001}))       # nie über dem Gratis-Kontingent
        self.assertEqual(E.pruefen(dict(copy.deepcopy(K.einst()), google={"kostenlos": False, "grenze": 200}))["google"]["kostenlos"], False)

    def test_einspielen_behaelt_schluessel(self):
        alt = copy.deepcopy(K.einst())
        alt["google"] = {"schluessel": SCHLUESSEL, "kostenlos": True, "grenze": 1000}
        neu = copy.deepcopy(alt)
        neu["google"] = {"schluessel": "", "kostenlos": False, "grenze": 300}
        d = {"art": "signagecast-sicherung", "einstellungen": neu}
        gespeichert = {}
        with mock.patch.object(ASI, "einst", lambda: alt), \
                mock.patch.object(ASI.E, "speichern", lambda x: gespeichert.update(x) or x), \
                mock.patch.object(ASI, "zustand", {}), mock.patch.object(ASI, "streams", mock.Mock()), \
                mock.patch.object(ASI, "neu_liste", mock.Mock()), mock.patch.object(ASI, "schreib", mock.Mock(), create=True):
            try:
                ASI.einspielen(d, mit_strikes=False)
            except Exception:
                pass
        self.assertEqual(d["einstellungen"]["google"], {"schluessel": SCHLUESSEL, "kostenlos": False, "grenze": 300})

    def test_mcp_setzt_nur(self):
        gesendet = []
        with mock.patch.object(MCP, "post", lambda p, d: gesendet.append((p, d)) or {"einstellungen": {"google": {"gesetzt": True}}}):
            r = MCP.w_set_google_key({"key": SCHLUESSEL})
        self.assertEqual(r, {"key_set": True})
        self.assertEqual(gesendet, [("/api/einstellungen", {"google": {"schluessel": SCHLUESSEL}})])
        e = {"google": {"gesetzt": True}, "quellen": [dict(quelle(), intervall_s=1800)]}
        with mock.patch.object(MCP, "einst", lambda: e), \
                mock.patch.object(MCP, "get", lambda p, **k: {"stand": {"details": 12, "bis": "2027-01-01"}}):
            st = MCP.w_get_google_status({})
        self.assertEqual((st["stay_free"], st["monthly_limit"], st["requests_this_month"]), (True, 1000, 12))
        self.assertTrue(st["key_set"])
        self.assertEqual((st["max_requests_per_month"], st["free_requests_per_month"]), (1488, 1000))
        self.assertNotIn(SCHLUESSEL, json.dumps(st))
        self.assertTrue(MCP.WERKZEUGE["set_google_key"][3])              # ändert: nur mit Recht „ändern“
        self.assertFalse(MCP.WERKZEUGE["get_google_status"][3])
        self.assertNotIn("schluessel", json.dumps(MCP.WERKZEUGE["get_google_status"][2]))

    def test_rechte(self):
        for rolle in ("inhalte",):
            self.assertTrue(R.erlaubt(rolle, "POST", "/api/quellen/google-suche", b"{}"))
            self.assertTrue(R.erlaubt(rolle, "POST", "/api/quellen/bewertungen", b"{}"))
        for rolle in ("inhalte", "lesen"):
            self.assertFalse(R.erlaubt(rolle, "POST", "/api/google/testen", b"{}"))
            self.assertFalse(R.erlaubt(rolle, "POST", "/api/einstellungen", json.dumps({"google": {"schluessel": SCHLUESSEL}}).encode()))
        self.assertFalse(R.erlaubt("lesen", "POST", "/api/quellen/google-suche", b"{}"))

    def test_problem_zeigt_auf_karte(self):
        e = copy.deepcopy(AS.einst())
        e["quellen"], e["einspieler"], e["kategorien"], e["galerie"] = [Q.pruefen([quelle()])[0]], [], [], {"ordner": []}
        e["google"] = {"schluessel": ""}
        with mock.patch.object(AS, "ORTE", types.SimpleNamespace(orte=[], zustand={})), \
                mock.patch.object(AS, "PL", types.SimpleNamespace(daten={"geraete": []})), \
                mock.patch.object(AS, "qn", types.SimpleNamespace(status=lambda: {})), \
                mock.patch.object(AS, "streams", types.SimpleNamespace(status={})):
            p = AS.probleme(e)
            self.assertEqual(p["schluessel:google"]["fehler_m"]["code"], "g_ohne_schluessel")
            self.assertEqual(p["quelle:bew"]["ursache"], "quellen")
            e["google"] = {"schluessel": SCHLUESSEL}
            self.assertEqual(AS.probleme(e), {})


class NichtsAufPlatte(unittest.TestCase):
    def test_vorschau_bild_wird_geloescht(self):
        s = open(os.path.join(BASIS, "app", "api_layouts.py"), encoding="utf-8").read()
        self.assertRegex(s, r'bild = open\(ziel, "rb"\)\.read\(\)\s+try:[^\n]*\n\s+os\.remove\(ziel\)')

    def test_bewertungen_nicht_in_qbild(self):
        s = open(os.path.join(BASIS, "app", "http_basis.py"), encoding="utf-8").read()
        self.assertIn('x["art"] != "google"', s)


if __name__ == "__main__":
    unittest.main()
