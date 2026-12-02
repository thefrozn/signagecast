# Kanalgruppen (seit 0.82): Sammelaktionen ohne Vererbung, Rechte über Gruppen (Oberfläche über 19090, API, MCP), ein
# neuer Kanal in der Gruppe ist gleich eingeschlossen, eine gelöschte Gruppe nimmt Rechte weg (nie „alle“), fremde Gruppen
# sind weder sichtbar noch nutzbar, Ziele über Gruppen, Rückbau für „Zurück auf vorige Version“.
import copy, http.client, json, os, sys, tempfile, threading, time, unittest, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401  (lädt den Dienst samt Querverweisen)
import api_v1 as API             # noqa: E402
import apitoken as AT            # noqa: E402
import datenbank as DB           # noqa: E402
import einstellungen as E        # noqa: E402
import gruppen as GR             # noqa: E402
import http_basis as HB          # noqa: E402
import konten as K               # noqa: E402
import kern                      # noqa: E402
import mcp as MCP                # noqa: E402
import rollen as R               # noqa: E402
import umzug                     # noqa: E402
import verwaltung as VW          # noqa: E402
import zugang as ZG              # noqa: E402
from meldung import DE, Meldung  # noqa: E402

KANAELE = ("empfang", "warte1", "warte2", "flur")


class Kopf(dict):
    def get(self, k, standard=None):
        return super().get(k, standard)


def bearbeiter(kopf=None):
    h = HB.Bearbeiter.__new__(HB.Bearbeiter)
    h.headers = Kopf(kopf or {})
    h.protokoll_detail = None
    h.antworten = []
    h.antwort = lambda code, daten, typ=None: h.antworten.append((code, daten)) or daten
    return h


class Grund(unittest.TestCase):
    """Datenbank in einem eigenen Ordner, vier Kanäle, Konten in einer eigenen Datei."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.alt_pfad = DB._v["pfad"]
        DB.oeffnen(os.path.join(self.t.name, "signagecast.db"))
        DB.uebernehmen({})
        self.alt_konten = K.PFAD
        K.PFAD = os.path.join(self.t.name, "verwaltung.json")
        self.alt_e = copy.deepcopy(kern.einst())
        e = copy.deepcopy(self.alt_e)
        basis = e["layouts"][0]
        layouts = [basis] + [dict(copy.deepcopy(basis), id=i, name=i) for i in ("ruhig", "abend")]
        tv = e["fernseher"][0]
        fs = [dict(copy.deepcopy(tv), id=k, name=k.title(), nr=i, layout=basis["id"], ton="aus", lautstaerke=70, zeitplan=[])
              for i, k in enumerate(KANAELE)]
        kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(e, {"layouts": layouts, "fernseher": fs}))

    def tearDown(self):
        kern.zustand["einstellungen"] = E.speichern(self.alt_e)
        D.fernseher_reste_entfernen({t["id"] for t in self.alt_e["fernseher"]})   # Render-Dateien der Test-Kanäle weg
        K.PFAD = self.alt_konten
        DB.schliessen()
        DB._v["pfad"] = self.alt_pfad
        self.t.cleanup()

    def kanal(self, kid):
        return next(t for t in kern.einst()["fernseher"] if t["id"] == kid)

    def gruppe(self, name, kanaele):
        return bearbeiter().post_gruppen("/api/gruppen", {"aktion": "neu", "name": name, "kanaele": list(kanaele)})["gruppe"]


class Daten(Grund):
    def test_anlegen_pruefen_loeschen(self):
        g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        self.assertRegex(g["id"], r"^[0-9a-f]{8}$")
        self.assertEqual(GR.kanaele_von([g["id"]]), ["warte1", "warte2"])
        for name, kan, code in (("", ["warte1"], "gr_name"), ("x" * 41, [], "gr_name"), ("wartezimmer", [], "gr_doppelt"),
                                ("Neu", ["gibtsnicht"], "gr_kanal")):
            with self.assertRaises(Meldung) as f:
                self.gruppe(name, kan)
            self.assertEqual(f.exception.code, code)
        bearbeiter().post_gruppen("/api/gruppen", {"aktion": "loeschen", "id": g["id"]})
        self.assertEqual(GR.liste(), [])
        self.assertEqual([t["id"] for t in kern.einst()["fernseher"]], list(KANAELE))   # Kanäle bleiben

    def test_kanal_in_mehreren_gruppen(self):
        a, b = self.gruppe("A", ["warte1", "flur"]), self.gruppe("B", ["warte1"])
        self.assertEqual(GR.kanaele_von([a["id"], b["id"]]), ["warte1", "flur"])

    def test_geloeschter_kanal_verlaesst_gruppe(self):
        g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        bearbeiter().post_einstellungen("/api/einstellungen", {"fernseher": [t for t in kern.einst()["fernseher"] if t["id"] != "warte2"]})
        self.assertEqual(GR.gruppe(g["id"])["kanaele"], ["warte1"])

    def test_ohne_datenbank(self):
        DB.schliessen()
        DB._v["pfad"] = os.path.join(self.t.name, "fehlt", "x.db")
        self.assertEqual(GR.liste(), [])
        with self.assertRaises(Meldung) as f:
            GR.speichern("", "A", [], ["tv"])
        self.assertEqual(f.exception.code, "gr_db")

    def test_gruppen_aus_sicherung_geprueft(self):
        """Review 0.82: Gruppen aus einer Sicherung werden geprüft; kaputte Einträge führen nie zu Fehlern bei Rechten."""
        roh = [{"id": "0123abcd", "name": " Warte ", "kanaele": ["warte1", "X!", 3, "warte1"]}, {"id": "zz", "name": "x"},
               {"id": "0123abce"}, "kaputt", {"id": "0123abcd", "name": "doppelt", "kanaele": []}, {"id": "0123abcf", "name": "ohne"}]
        self.assertEqual(GR.bereinigen(roh), [{"id": "0123abcd", "name": "Warte", "kanaele": ["warte1"], "geaendert": ""},
                                              {"id": "0123abcf", "name": "ohne", "kanaele": [], "geaendert": ""}])
        self.assertEqual(GR.bereinigen(None), [])
        DB.gruppen_schreiben([{"id": "0123abcd"}])                      # selbst ein beschädigter Datensatz: kein Absturz
        self.assertEqual(GR.kanaele_von(["0123abcd"]), [])

    def test_alle_einspielwege_raeumen_kanaele_auf(self):
        """Review 0.82: jeder Weg, der Kanäle aus einer Sicherung setzt, nimmt gelöschte Kanäle aus den Gruppen."""
        q = open(os.path.join(os.path.dirname(HB.__file__), "api_sicherung.py"), encoding="utf-8").read()
        self.assertEqual(q.count("GR.kanal_weg("), 2)
        teil = q[q.index("def einspielen(d"):]
        self.assertLess(teil.index("E.speichern(E.zusammenfuehren(einst(), neu))"), teil.index("GR.kanal_weg("))
        zip_ = q[q.index("def sicherung_zip_einspielen"):q.index("def zugaenge_einspielen")]
        self.assertLess(zip_.index("GR.kanal_weg("), zip_.index('return json.loads(dateien["manifest.json"])'))

    def test_meldungen_vorhanden(self):
        for k in ("gr_name", "gr_doppelt", "gr_viele", "gr_unbekannt", "gr_kanal", "gr_leer", "gr_db", "gr_art", "gr_wert", "gr_nicht_hier"):
            self.assertIn(k, DE)


class Sammelaktion(Grund):
    def test_vorschau_aendert_nichts(self):
        g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        r = bearbeiter().post_gruppen_sammel("", {"gruppe": g["id"], "art": "layout", "layout": "ruhig", "vorschau": True})
        self.assertEqual((r["anzahl"], r["kanaele"]), (2, ["warte1", "warte2"]))
        self.assertNotEqual(self.kanal("warte1")["layout"], "ruhig")

    def test_schreibt_in_jeden_kanal_ohne_vererbung(self):
        g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        h = bearbeiter()
        r = h.post_gruppen_sammel("", {"gruppe": g["id"], "art": "layout", "layout": "ruhig"})
        self.assertEqual(r["anzahl"], 2)
        self.assertEqual([self.kanal(k)["layout"] for k in KANAELE], [self.alt_e["layouts"][0]["id"], "ruhig", "ruhig", self.alt_e["layouts"][0]["id"]])
        self.assertIn("gruppe:" + g["id"], h.protokoll_detail["dinge"])
        # danach gilt der Kanal: Änderung an einem Kanal betrifft nur ihn, die Gruppe merkt sich nichts
        fs = copy.deepcopy(kern.einst()["fernseher"])
        fs[1]["layout"] = "abend"
        bearbeiter().post_einstellungen("/api/einstellungen", {"fernseher": fs})
        self.assertEqual((self.kanal("warte1")["layout"], self.kanal("warte2")["layout"]), ("abend", "ruhig"))
        self.assertNotIn("layout", GR.gruppe(g["id"]))
        # ein Kanal, der später in die Gruppe kommt, bekommt nichts
        bearbeiter().post_gruppen("/api/gruppen", {"aktion": "aendern", "id": g["id"], "name": "Wartezimmer", "kanaele": ["warte1", "warte2", "flur"]})
        self.assertEqual(self.kanal("flur")["layout"], self.alt_e["layouts"][0]["id"])

    def test_zeitplan_video_ton(self):
        g = self.gruppe("Alle Warte", ["warte1", "warte2"])
        b = bearbeiter()
        b.post_gruppen_sammel("", {"gruppe": g["id"], "art": "zeitplan", "zeitplan": [{"von": "18:00", "bis": "22:00", "layout": "abend"}]})
        b.post_gruppen_sammel("", {"gruppe": g["id"], "art": "ton", "ton": "aus", "lautstaerke": 30})
        b.post_gruppen_sammel("", {"gruppe": g["id"], "art": "video", "video_quelle": "medien", "medien_playlist": ""})
        for k in ("warte1", "warte2"):
            t = self.kanal(k)
            self.assertEqual(t["zeitplan"], [{"von": "18:00", "bis": "22:00", "layout": "abend"}])
            self.assertEqual((t["ton"], t["lautstaerke"], t["video_quelle"]), ("aus", 30, "medien"))
        self.assertEqual(self.kanal("empfang")["lautstaerke"], 70)

    def test_nur_erlaubte_felder(self):
        g = self.gruppe("W", ["warte1"])
        r = bearbeiter().post_gruppen_sammel("", {"gruppe": g["id"], "art": "ton", "ton": "aus", "name": "Gekapert", "id": "neu"})
        self.assertEqual(r["anzahl"], 1)
        self.assertEqual((self.kanal("warte1")["name"], [t["id"] for t in kern.einst()["fernseher"]]), ("Warte1", list(KANAELE)))
        for d, code in (({"art": "nichts", "ton": "aus"}, "gr_art"), ({"art": "ton"}, "gr_art")):
            with self.assertRaises(Meldung) as f:
                bearbeiter().post_gruppen_sammel("", dict(d, gruppe=g["id"]))
            self.assertEqual(f.exception.code, code)
        leer = self.gruppe("Leer", [])
        with self.assertRaises(Meldung) as f:
            bearbeiter().post_gruppen_sammel("", {"gruppe": leer["id"], "art": "ton", "ton": "aus"})
        self.assertEqual(f.exception.code, "gr_leer")

    def test_falsche_typen_klare_meldung(self):
        """Review 0.82: Liste/Objekt statt Text oder true als Zahl → gr_wert statt Serverfehler."""
        g = self.gruppe("W", ["warte1"])
        for d in ({"art": "layout", "layout": ["ruhig"]}, {"art": "video", "medien_playlist": {}}, {"art": "ton", "lautstaerke": True},
                  {"art": "video", "medien_alle": False}, {"art": "zeitplan", "zeitplan": [["08:00", "09:00"]]}, {"art": "zeitplan", "zeitplan": "x"}):
            with self.assertRaises(Meldung) as f:
                bearbeiter().post_gruppen_sammel("", dict(d, gruppe=g["id"]))
            self.assertEqual(f.exception.code, "gr_wert", d)

    def test_ungueltiger_wert_aendert_nichts(self):
        g = self.gruppe("W", ["warte1", "warte2"])
        vorher = copy.deepcopy(kern.einst()["fernseher"])
        for d in ({"art": "layout", "layout": "gibtsnicht"}, {"art": "zeitplan", "zeitplan": [{"von": "8", "bis": "9", "layout": "ruhig"}]},
                  {"art": "zeitplan", "zeitplan": [{"von": "08:00", "bis": "09:00", "layout": "gibtsnicht"}]},
                  {"art": "video", "video_quelle": "irgendwas"}, {"art": "video", "medien_playlist": "gibtsnicht"},
                  {"art": "ton", "ton": "laut"}, {"art": "ton", "lautstaerke": 101}, {"art": "ton", "radio_sender": "gibtsnicht"}):
            with self.assertRaises(Meldung) as f:
                bearbeiter().post_gruppen_sammel("", dict(d, gruppe=g["id"]))
            self.assertEqual(f.exception.code, "gr_wert", d)
        self.assertEqual(kern.einst()["fernseher"], vorher)


class Ziele(Grund):
    def test_ziele(self):
        g = self.gruppe("Warte", ["warte2", "warte1"])
        alle = list(KANAELE)
        self.assertIsNone(GR.ziele({}, alle))
        self.assertEqual(GR.ziele({"fernseher": ["flur"]}, alle), ["flur"])
        self.assertEqual(GR.ziele({"gruppen": [g["id"]]}, alle), ["warte1", "warte2"])
        self.assertEqual(GR.ziele({"gruppen": [g["id"]], "fernseher": ["empfang"]}, alle), ["empfang", "warte1", "warte2"])
        leer = self.gruppe("Leer", [])
        for d, code in (({"gruppen": [leer["id"]]}, "gr_leer"), ({"gruppen": ["00000000"]}, "gr_unbekannt"), ({"gruppen": "x"}, "gr_unbekannt")):
            with self.assertRaises(Meldung) as f:
                GR.ziele(d, alle)
            self.assertEqual(f.exception.code, code)

    def test_durchsage_laufschrift_notfall_an_gruppe(self):
        g = self.gruppe("Warte", ["warte1", "warte2"])
        gesehen = {}
        import api_kanaele as AK
        alt = (AK.durchsage_senden, AK.meldung_setzen, AK.alarm_ausloesen)
        AK.durchsage_senden = lambda text, tvs, *a: gesehen.setdefault("durchsage", tvs) and "id"
        AK.meldung_setzen = lambda tvs, *a: gesehen.setdefault("meldung", tvs)
        AK.alarm_ausloesen = lambda text, tvs, *a: gesehen.setdefault("alarm", tvs)
        try:
            h = bearbeiter()
            h.post_durchsage("", {"text": "Hallo", "gruppen": [g["id"]]})
            h.post_meldung("", {"text": "Hallo", "gruppen": [g["id"]]})
            h.post_alarm("", {"text": "Feuer", "gruppen": [g["id"]]})
        finally:
            AK.durchsage_senden, AK.meldung_setzen, AK.alarm_ausloesen = alt
        self.assertEqual(gesehen, {"durchsage": ["warte1", "warte2"], "meldung": ["warte1", "warte2"], "alarm": ["warte1", "warte2"]})


class Rechte(Grund):
    """Zugang mit „Inhalte“, beschränkt auf eine Gruppe (Prüfung wie in der Verwaltung 19090)."""

    def setUp(self):
        super().setUp()
        K.anlegen("chef", "passwort1")
        K.anlegen("warte", "passwort2", rolle="inhalte")
        self.g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        self.fremd = self.gruppe("Empfang", ["empfang"])
        K.gruppen_setzen("warte", [self.g["id"]])

    def darf(self, pfad, d, name="warte"):
        rolle, kan, gr = K.beschraenkung(name)
        if not R.erlaubt(rolle, "POST", pfad, json.dumps(d).encode()):
            return False
        if kan is None:
            return True
        return R.kanal_rechte(kan, pfad, json.dumps(d).encode(), Lage(), gr)[0]

    def test_beschraenkung(self):
        self.assertEqual(K.beschraenkung("warte"), ("inhalte", {"warte1", "warte2"}, [self.g["id"]]))
        self.assertEqual(K.beschraenkung("chef")[1], None)
        self.assertEqual(K.liste()[1]["gruppen"], [self.g["id"]])

    def test_eigene_und_fremde_kanaele(self):
        fs = copy.deepcopy(kern.einst()["fernseher"])
        fs[1]["lautstaerke"] = 10
        self.assertTrue(self.darf("/api/einstellungen", {"fernseher": fs}))
        fs[0]["lautstaerke"] = 10
        self.assertFalse(self.darf("/api/einstellungen", {"fernseher": fs}))

    def test_neuer_kanal_in_gruppe_gleich_dabei(self):
        fs = copy.deepcopy(kern.einst()["fernseher"])
        fs[3]["lautstaerke"] = 10
        self.assertFalse(self.darf("/api/einstellungen", {"fernseher": fs}))
        bearbeiter().post_gruppen("/api/gruppen", {"aktion": "aendern", "id": self.g["id"], "name": "Wartezimmer", "kanaele": ["warte1", "warte2", "flur"]})
        self.assertTrue(self.darf("/api/einstellungen", {"fernseher": fs}))

    def test_geloeschte_gruppe_nimmt_rechte_nie_alle(self):
        bearbeiter().post_gruppen("/api/gruppen", {"aktion": "loeschen", "id": self.g["id"]})
        rolle, kan, gr = K.beschraenkung("warte")
        self.assertEqual((kan, gr), (set(), [self.g["id"]]))       # beschränkt auf nichts – nicht „alle“
        fs = copy.deepcopy(kern.einst()["fernseher"])
        fs[1]["lautstaerke"] = 10
        self.assertFalse(self.darf("/api/einstellungen", {"fernseher": fs}))
        self.assertFalse(self.darf("/api/durchsage", {"text": "x"}))   # „an alle“ = an keinen eigenen Kanal → abgelehnt

    def test_gruppen_verwalten_nur_rolle_verwalten(self):
        for a in ({"aktion": "neu", "name": "X", "kanaele": []}, {"aktion": "loeschen", "id": self.g["id"]}):
            self.assertFalse(self.darf("/api/gruppen", a))
            self.assertTrue(self.darf("/api/gruppen", a, "chef"))

    def test_sammelaktion_und_ziele_nur_eigene_gruppe(self):
        sam = {"art": "ton", "ton": "aus"}
        self.assertTrue(self.darf("/api/gruppen/sammel", dict(sam, gruppe=self.g["id"])))
        self.assertFalse(self.darf("/api/gruppen/sammel", dict(sam, gruppe=self.fremd["id"])))
        self.assertTrue(self.darf("/api/durchsage", {"text": "x", "gruppen": [self.g["id"]]}))
        self.assertFalse(self.darf("/api/durchsage", {"text": "x", "gruppen": [self.fremd["id"]]}))
        self.assertFalse(self.darf("/api/meldung", {"text": "x", "gruppen": [self.g["id"]], "fernseher": ["empfang"]}))
        self.assertFalse(self.darf("/api/alarm", {"text": "x", "gruppen": [self.g["id"], self.fremd["id"]]}))

    def test_layout_vorrang_nicht_ueber_gruppen(self):
        """Lücke aus dem Review 0.82: „Layout vorübergehend“ kennt keine Gruppen – mit gruppen darf daraus nie „alle“ werden."""
        for d in ({"layout": "ruhig", "minuten": 5, "gruppen": [self.g["id"]]}, {"aus": True, "gruppen": [self.g["id"]]},
                  {"layout": "ruhig", "gruppen": [self.g["id"]], "fernseher": []}):
            self.assertFalse(self.darf("/api/layout-vorrang", d), d)
        self.assertTrue(self.darf("/api/layout-vorrang", {"layout": "ruhig", "minuten": 5, "fernseher": ["warte1"]}))
        with self.assertRaises(Meldung) as f:                           # auch der Datendienst nimmt keine Gruppen an
            bearbeiter().post_layout_vorrang("", {"layout": "ruhig", "minuten": 5, "gruppen": [self.g["id"]]})
        self.assertEqual(f.exception.code, "gr_nicht_hier")

    def test_notfall_beenden_nicht_ueber_gruppen(self):
        """Lücke aus dem Review 0.82: Beenden prüft immer, ob der laufende Notfall nur eigene Kanäle betrifft."""
        lage = Lage()
        lage.alarm_tvs = lambda: ["empfang"]
        rolle, kan, gr = K.beschraenkung("warte")
        for d in ({"aus": True, "gruppen": [self.g["id"]]}, {"aus": True}, {"aus": True, "gruppen": [self.g["id"]], "fernseher": ["warte1"]}):
            self.assertFalse(R.kanal_rechte(kan, "/api/alarm", json.dumps(d).encode(), lage, gr)[0], d)
        lage.alarm_tvs = lambda: ["warte1"]
        self.assertTrue(R.kanal_rechte(kan, "/api/alarm", json.dumps({"aus": True, "gruppen": [self.g["id"]]}).encode(), lage, gr)[0])

    def test_zugangsliste_ohne_fremde_gruppen(self):
        """Review 0.82: ein beschränkter Zugang sieht in der Zugangsliste nur seine eigenen Gruppen."""
        K.anlegen("andere", "passwort3", rolle="inhalte")
        K.gruppen_setzen("andere", [self.fremd["id"]])
        h = bearbeiter({"X-SignageCast-Gruppen": self.g["id"], "X-SignageCast-Benutzer": "warte"})
        h.get_konten("/api/konten", {})
        k = {x["name"]: x for x in h.antworten[-1][1]["konten"]}
        self.assertEqual((k["warte"]["gruppen"], k["andere"]["gruppen"]), ([self.g["id"]], []))
        h = bearbeiter()
        h.get_konten("/api/konten", {})
        self.assertEqual({x["name"]: x for x in h.antworten[-1][1]["konten"]}["andere"]["gruppen"], [self.fremd["id"]])

    def test_fremde_gruppe_nicht_sichtbar(self):
        h = bearbeiter({"X-SignageCast-Gruppen": self.g["id"]})
        h.get_gruppen("/api/gruppen", {})
        d = h.antworten[-1][1]
        self.assertEqual(([g["id"] for g in d["gruppen"]], d["nur_eigene"]), ([self.g["id"]], True))
        self.assertNotIn("zugaenge", d["gruppen"][0])                  # Verwendung bei Zugängen nur für alle sichtbar
        h = bearbeiter({"X-SignageCast-Gruppen": "-"})
        h.get_gruppen("/api/gruppen", {})
        self.assertEqual(h.antworten[-1][1]["gruppen"], [])
        h = bearbeiter()
        h.get_gruppen("/api/gruppen", {})
        self.assertEqual(len(h.antworten[-1][1]["gruppen"]), 2)
        self.assertEqual(next(g for g in h.antworten[-1][1]["gruppen"] if g["id"] == self.g["id"])["zugaenge"], ["warte"])


class Lage:
    def einst(self):
        return copy.deepcopy(kern.einst())

    def geraet_tv(self, gid):
        return None

    def alarm_tvs(self):
        return None


class UeberPort(Grund):
    """Oberfläche: über einen echten Port der Verwaltung (19090) – was der Zugang nicht darf, kommt nie beim Datendienst
    an, und der Datendienst bekommt seine Gruppen mit."""

    def setUp(self):
        super().setUp()
        K.anlegen("chef", "passwort1")
        K.anlegen("warte", "passwort2", rolle="inhalte")
        self.g, self.fremd = self.gruppe("Wartezimmer", ["warte1", "warte2"]), self.gruppe("Empfang", ["empfang"])
        K.gruppen_setzen("warte", [self.g["id"]])
        self.srv = VW.Server(("127.0.0.1", 0), VW.Bearbeiter)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        gesehen = self.gesehen = []

        class Ziel(VW.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def antworten(self):
                n = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(n)
                gesehen.append((self.command, self.path, self.headers.get("X-SignageCast-Gruppen")))
                self.send_response(200)
                self.send_header("Content-Length", "12")
                self.end_headers()
                self.wfile.write(b'{"ok": true}')
            do_GET = do_POST = antworten
        self.ziel = VW.ThreadingHTTPServer(("127.0.0.1", 0), Ziel)
        threading.Thread(target=self.ziel.serve_forever, daemon=True).start()
        self.dienst, VW.DIENST = VW.DIENST, f"http://127.0.0.1:{self.ziel.server_address[1]}"
        ZG.verwaltung_versuche.clear()
        self._schlaf, VW.time.sleep = time.sleep, lambda s: None

    def tearDown(self):
        VW.time.sleep = self._schlaf
        VW.DIENST = self.dienst
        self.ziel.shutdown()
        self.srv.shutdown()
        super().tearDown()

    def keks(self, name, pw):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        c.request("POST", "/anmelden", urllib.parse.urlencode({"name": name, "passwort": pw}), {"Content-Type": "application/x-www-form-urlencoded"})
        r = c.getresponse()
        r.read()
        return r.getheader("Set-Cookie").split(";")[0]

    def anfrage(self, keks, methode, pfad, daten=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        c.request(methode, pfad, None if daten is None else json.dumps(daten), {"Cookie": keks, "X-SignageCast": "1", "Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, json.loads(r.read() or b"{}")

    def test_ueber_port(self):
        warte, chef = self.keks("warte", "passwort2"), self.keks("chef", "passwort1")
        self.gesehen.clear()
        self.assertEqual(self.anfrage(warte, "GET", "/dienst/api/gruppen")[0], 200)
        self.assertTrue(self.anfrage(warte, "POST", "/dienst/api/gruppen/sammel", {"gruppe": self.g["id"], "art": "ton", "ton": "aus"})[1]["ok"])
        self.assertTrue(self.anfrage(warte, "POST", "/dienst/api/durchsage", {"text": "x", "gruppen": [self.g["id"]]})[1]["ok"])
        self.assertEqual(self.anfrage(chef, "GET", "/dienst/api/gruppen")[0], 200)
        self.assertEqual(self.gesehen, [("GET", "/api/gruppen", self.g["id"]), ("POST", "/api/gruppen/sammel", self.g["id"]),
                                        ("POST", "/api/durchsage", self.g["id"]), ("GET", "/api/gruppen", None)])
        self.gesehen.clear()
        self.assertEqual(self.anfrage(warte, "POST", "/dienst/api/gruppen/sammel", {"gruppe": self.fremd["id"], "art": "ton", "ton": "aus"})[1]["code"], "z_kanal")
        self.assertEqual(self.anfrage(warte, "POST", "/dienst/api/durchsage", {"text": "x", "gruppen": [self.fremd["id"]]})[1]["code"], "z_kanal")
        self.assertEqual(self.anfrage(warte, "POST", "/dienst/api/gruppen", {"aktion": "loeschen", "id": self.g["id"]})[1]["code"], "z_rolle")
        self.assertEqual(self.gesehen, [])                               # nichts davon kam beim Datendienst an


class ApiUndMcp(Grund):
    """API v1 und MCP: dieselben Funktionen; ein Token/Computer „nur lesen“ ändert keine Gruppe."""

    def setUp(self):
        super().setUp()
        AT.schalten(True)
        self.schreiben, self.lesen = AT.neu("Haus", "aendern")[1], AT.neu("Tafel", "lesen")[1]
        API._anfragen.clear()
        API._fehlversuche.clear()
        self.alt_anfrage = MCP.anfrage

        def anfrage(methode, pfad, daten=None, roh=False):       # MCP spricht sonst HTTP mit dem Datendienst
            h = bearbeiter()
            p = pfad.split("?")[0]
            if methode == "GET" and p == "/api/einstellungen":
                return {"ok": True, "einstellungen": copy.deepcopy(kern.einst())}
            if methode == "GET":
                h.api_get(p, {})
                return h.antworten[-1][1]
            return dict(h.api_post(p, daten or {}) or {}, ok=True)
        MCP.anfrage = anfrage

    def tearDown(self):
        MCP.anfrage = self.alt_anfrage
        super().tearDown()

    def rufen(self, methode, pfad, token, koerper=None):
        return API.bearbeiten(methode, pfad, {"Authorization": "Bearer " + token}, json.dumps(koerper).encode() if koerper is not None else b"", True, "10.0.0.9")

    def test_api_anlegen_sammel_loeschen(self):
        s, d, _ = self.rufen("POST", "/api/v1/kanalgruppen", self.schreiben, {"name": "Wartezimmer", "tvs": ["warte1", "warte2"]})
        self.assertEqual(s, 200, d)
        gid = d["daten"]["id"]
        s, d, _ = self.rufen("GET", "/api/v1/kanalgruppen", self.lesen)
        self.assertEqual([g["tvs"] for g in d["daten"]], [["warte1", "warte2"]])
        s, d, _ = self.rufen("POST", f"/api/v1/kanalgruppen/{gid}/sammelaktion", self.schreiben, {"action": "sound", "volume": 25, "preview": True})
        self.assertEqual((d["daten"]["count"], self.kanal("warte1")["lautstaerke"]), (2, 70))
        s, d, _ = self.rufen("POST", f"/api/v1/kanalgruppen/{gid}/sammelaktion", self.schreiben, {"action": "sound", "volume": 25})
        self.assertEqual([self.kanal(k)["lautstaerke"] for k in KANAELE], [70, 25, 25, 70])
        s, d, _ = self.rufen("PATCH", f"/api/v1/kanalgruppen/{gid}", self.schreiben, {"tvs": ["flur"]})
        self.assertEqual((d["daten"]["name"], d["daten"]["tvs"]), ("Wartezimmer", ["flur"]))
        s, d, _ = self.rufen("DELETE", f"/api/v1/kanalgruppen/{gid}", self.schreiben)
        self.assertEqual((s, GR.liste()), (200, []))

    def test_nur_lesen_aendert_keine_gruppe(self):
        g = self.gruppe("Wartezimmer", ["warte1"])
        for m, p, k in (("POST", "/api/v1/kanalgruppen", {"name": "X"}), ("PATCH", f"/api/v1/kanalgruppen/{g['id']}", {"name": "Y"}),
                        ("DELETE", f"/api/v1/kanalgruppen/{g['id']}", None),
                        ("POST", f"/api/v1/kanalgruppen/{g['id']}/sammelaktion", {"action": "sound", "volume": 1})):
            s, d, _ = self.rufen(m, p, self.lesen, k)
            self.assertEqual((s, d["fehler"]["code"]), (403, "nur_lesen"), p)
        self.assertEqual([x["name"] for x in GR.liste()], ["Wartezimmer"])
        self.assertEqual(self.kanal("warte1")["lautstaerke"], 70)
        MCP._lokal.nur_lesen = True
        try:
            namen = {w["name"] for w in MCP.werkzeug_liste()}
            self.assertIn("list_channel_groups", namen)
            self.assertFalse({"save_channel_group", "delete_channel_group", "apply_to_channel_group"} & namen)
        finally:
            MCP._lokal.nur_lesen = False

    def test_mcp_ziel_gruppe(self):
        g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        gesendet = []
        alt = MCP.post
        MCP.post = lambda pfad, daten: gesendet.append((pfad, daten)) or {"id": "x"}
        try:
            MCP.WERKZEUGE["announce"][0]({"text": "Hallo", "groups": [g["id"]]})
            MCP.WERKZEUGE["send_ticker"][0]({"text": "Hallo", "groups": [g["id"]], "tvs": ["flur"]})
            MCP.WERKZEUGE["announce"][0]({"text": "Hallo"})
        finally:
            MCP.post = alt
        self.assertEqual([(p, d.get("gruppen"), d.get("fernseher")) for p, d in gesendet],
                         [("/api/durchsage", [g["id"]], []), ("/api/meldung", [g["id"]], ["flur"]), ("/api/durchsage", None, list(KANAELE))])

    def test_mcp_sammelaktion(self):
        g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        r = MCP.WERKZEUGE["apply_to_channel_group"][0]({"group": g["id"], "action": "layout", "layout": "ruhig"})
        self.assertEqual((r["count"], self.kanal("warte2")["layout"], self.kanal("flur")["layout"]), (2, "ruhig", self.alt_e["layouts"][0]["id"]))


class Rueckbau(Grund):
    """„Zurück auf vorige Version“: Zugänge über Gruppen bekommen Kanal-Listen (nie „alle“), danach Schema der alten Version."""

    def test_rueckbau_auf_081(self):
        K.anlegen("chef", "passwort1")
        K.anlegen("warte", "passwort2", rolle="inhalte")
        K.anlegen("leer", "passwort3", rolle="inhalte")
        K.anlegen("frei", "passwort4", rolle="inhalte")
        g = self.gruppe("Wartezimmer", ["warte1", "warte2"])
        leer = self.gruppe("Leer", [])
        K.kanaele_setzen("warte", ["empfang"])
        K.gruppen_setzen("warte", [g["id"]])
        K.gruppen_setzen("leer", [leer["id"]])
        self.assertEqual(umzug.rueckbau(2), DB.VERSION)                 # vom aktuellen Schema (0.82: 3, seit 0.84: 4) auf 2
        k = {x["name"]: x for x in DB.konten_lesen()}
        self.assertEqual(k["warte"]["kanaele"], ["empfang", "warte1", "warte2"])
        self.assertEqual(k["leer"]["kanaele"], ["gesperrt"])           # 0.81 läse leer als „alle“
        self.assertNotIn("kanaele", k["frei"])                           # ohne Beschränkung bleibt alles, wie es war
        self.assertEqual(DB._lesen("PRAGMA user_version")[0][0], 2)
        self.assertEqual(DB._lesen("SELECT count(*) FROM sqlite_master WHERE name = 'kanalgruppe'")[0][0], 0)
        # die alte Version sähe das Schema als ihres (keine Ablehnung „neuer als diese Version“); erneutes Update baut neu auf
        DB.schliessen()
        DB.oeffnen(os.path.join(self.t.name, "signagecast.db"))
        self.assertEqual(DB._lesen("PRAGMA user_version")[0][0], DB.VERSION)
        self.assertEqual(GR.liste(), [])

    def test_jeder_schritt_hat_rueckbau(self):
        self.assertEqual(sorted(DB.RUECKBAU), list(range(2, DB.VERSION + 1)))

    def test_werkzeug_liest_alte_version(self):
        alt = os.path.join(self.t.name, "alt", "app")
        os.makedirs(alt)
        with open(os.path.join(alt, "datenbank.py"), "w") as f:
            f.write('MIGRATIONEN = [\n    """a""",\n    """b""",\n]\n')
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(HB.__file__), "..", "werkzeug", "db_rueckbau.py"), os.path.dirname(alt)],
                           env=dict(os.environ, SC_DATEN=self.t.name), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"Schema {DB.VERSION} → 2", r.stdout)
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(HB.__file__), "..", "werkzeug", "db_rueckbau.py"), os.path.dirname(alt)],
                           env=dict(os.environ, SC_DATEN=self.t.name), capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, "passt" in r.stdout), (0, True))          # zweites Mal: nichts zu tun

    def test_werkzeug_gescheitert_heisst_3(self):
        """Datenbank neuer und Rückbau scheitert → 3 (Zurück bleibt aus); Programmdateien kaputt, Schema passt → 0."""
        import subprocess, shutil
        alt = os.path.join(self.t.name, "alt", "app")
        os.makedirs(alt)
        with open(os.path.join(alt, "datenbank.py"), "w") as f:
            f.write('MIGRATIONEN = ["a", "b"]\n')
        kopie = os.path.join(self.t.name, "neu")
        os.makedirs(os.path.join(kopie, "werkzeug"))
        os.makedirs(os.path.join(kopie, "app"))
        shutil.copy(os.path.join(os.path.dirname(HB.__file__), "..", "werkzeug", "db_rueckbau.py"), os.path.join(kopie, "werkzeug"))
        with open(os.path.join(kopie, "app", "datenbank.py"), "w") as f:
            f.write("raise RuntimeError('halb ersetzt')\n")              # wie nach einem gescheiterten Update
        lauf = lambda: subprocess.run([sys.executable, os.path.join(kopie, "werkzeug", "db_rueckbau.py"), os.path.dirname(alt)],   # noqa: E731
                                      env=dict(os.environ, SC_DATEN=self.t.name), capture_output=True, text=True, timeout=60)
        self.assertEqual(lauf().returncode, 3)                           # Schema 3 > 2, Rückbau unmöglich
        DB.rueckbau(2)
        self.assertEqual(lauf().returncode, 0)                           # Schema passt: zurückgehen wie bisher


if __name__ == "__main__":
    unittest.main()
