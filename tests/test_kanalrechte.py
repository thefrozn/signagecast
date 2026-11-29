# Rechte je Kanal (seit 0.78): Ein Zugang mit „inhalte“ und Kanal-Liste ändert nur seine Kanäle, nur Layouts und
# Einspieler, die ausschließlich dort laufen, und schickt Aktionen nur dorthin („an alle“ wird zu „an meine Kanäle“).
# Gemeinsame Inhalte bleiben erlaubt. Ohne Liste (Bestand) ändert sich nichts.
import copy, http.client, json, os, sys, tempfile, threading, time, unittest, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401  (lädt den Dienst samt Querverweisen)
import einstellungen as E        # noqa: E402
import http_basis as HB         # noqa: E402
import konten as K              # noqa: E402
import rollen as R              # noqa: E402
import verwaltung as VW         # noqa: E402
import zugang as ZG             # noqa: E402
from meldung import DE, Meldung  # noqa: E402


def stand():
    """Zwei Kanäle: empfang (Layout „nura“, im Zeitplan „gemeinsam“) und wartezimmer (Layout „nurb“, Karussell mit
    „gemeinsam“); „frei“ zeigt kein Kanal. Einspieler je Kanal und einer für alle."""
    e = E.laden()
    basis = e["layouts"][0]
    layouts = [dict(copy.deepcopy(basis), id=i, name=i) for i in ("nura", "nurb", "gemeinsam", "frei")]
    tv = e["fernseher"][0]
    a = dict(copy.deepcopy(tv), id="empfang", name="Empfang", nr=0, layout="nura",
             zeitplan=[{"von": "12:00", "bis": "13:00", "layout": "gemeinsam"}])
    b = dict(copy.deepcopy(tv), id="wartezimmer", name="Wartezimmer", nr=1, layout="nurb",
             karussell={"aktiv": True, "layouts": ["nurb", "gemeinsam"], "minuten": 5})
    ep = {"name": "x", "quelle": "video", "url": "https://example.org/a.mp4", "minuten": [0], "von": "06:00", "bis": "23:59",
          "ton": True, "aktiv": True}
    eins = [dict(ep, id="epaaaa", fernseher=["empfang"]), dict(ep, id="epbbbb", fernseher=["wartezimmer"]),
            dict(ep, id="epalle", fernseher=[])]
    return E.pruefen(E.zusammenfuehren(e, {"layouts": layouts, "fernseher": [a, b], "einspieler": eins}))


class Lage:
    def __init__(self, e=None, alarm=None):
        self.e, self.alarm = e or stand(), alarm

    def einst(self):
        return copy.deepcopy(self.e)

    def geraet_tv(self, gid):
        return {"0000000a": "empfang", "0000000b": "wartezimmer"}.get(gid)

    def alarm_tvs(self):
        return self.alarm


def pruefen(pfad, d, lage=None, kanaele=("empfang",)):
    return R.kanal_rechte(list(kanaele), pfad, json.dumps(d).encode(), lage or Lage())


class Tabelle(unittest.TestCase):
    def test_stand_wie_gedacht(self):
        e = stand()
        self.assertEqual([t["id"] for t in e["fernseher"]], ["empfang", "wartezimmer"])
        self.assertEqual(R.layout_nutzer("gemeinsam", e), {"empfang", "wartezimmer"})
        self.assertEqual(R.layout_nutzer("nura", e), {"empfang"})
        self.assertEqual(R.layout_nutzer("frei", e), set())
        self.assertEqual([x["id"] for x in e["einspieler"]], ["epaaaa", "epbbbb", "epalle"])

    def test_kanaele_gueltig(self):
        self.assertEqual(R.kanaele_gueltig(["tv", "tv", "X", 3, "a" * 13, "b"]), ["tv", "b"])
        self.assertEqual(R.kanaele_gueltig("tv"), [])
        self.assertEqual(len(R.kanaele_gueltig([f"k{i}" for i in range(20)])), 8)

    def test_eigener_kanal(self):
        e = stand()
        t = copy.deepcopy(e["fernseher"])
        t[0]["lautstaerke"] = 20
        t[0]["layout"] = "gemeinsam"                  # ein gemeinsames Layout zeigen ist erlaubt (es ändert es nicht)
        self.assertTrue(pruefen("/api/einstellungen", {"fernseher": t})[0])

    def test_fremder_kanal(self):
        t = copy.deepcopy(stand()["fernseher"])
        t[1]["lautstaerke"] = 20
        self.assertFalse(pruefen("/api/einstellungen", {"fernseher": t})[0])

    def test_kanaele_anlegen_loeschen_umsortieren(self):
        t = copy.deepcopy(stand()["fernseher"])
        self.assertFalse(pruefen("/api/einstellungen", {"fernseher": t[:1]})[0])
        self.assertFalse(pruefen("/api/einstellungen", {"fernseher": t[::-1]})[0])
        self.assertFalse(pruefen("/api/einstellungen", {"fernseher": t + [dict(t[0], id="neu", nr=None)]})[0])

    def test_layouts(self):
        e = stand()

        def mit(lid, **neu):
            return [dict(l, **neu) if l["id"] == lid else l for l in copy.deepcopy(e["layouts"])]
        self.assertTrue(pruefen("/api/einstellungen", {"layouts": mit("nura", name="Neu")})[0])
        self.assertTrue(pruefen("/api/einstellungen", {"layouts": mit("frei", name="Neu")})[0])
        self.assertFalse(pruefen("/api/einstellungen", {"layouts": mit("gemeinsam", name="Neu")})[0])
        self.assertFalse(pruefen("/api/einstellungen", {"layouts": mit("nurb", name="Neu")})[0])
        ohne = [l for l in copy.deepcopy(e["layouts"]) if l["id"] != "nurb"]
        self.assertFalse(pruefen("/api/einstellungen", {"layouts": ohne})[0])            # löschen, was ein fremder zeigt
        ohne = [l for l in copy.deepcopy(e["layouts"]) if l["id"] != "frei"]
        self.assertTrue(pruefen("/api/einstellungen", {"layouts": ohne})[0])
        neu = copy.deepcopy(e["layouts"]) + [dict(copy.deepcopy(e["layouts"][0]), id="eigenes", name="Eigenes")]
        self.assertTrue(pruefen("/api/einstellungen", {"layouts": neu})[0])
        self.assertTrue(pruefen("/api/layouts/wiederherstellen", {"id": "nura", "nr": 0})[0])
        self.assertFalse(pruefen("/api/layouts/wiederherstellen", {"id": "gemeinsam", "nr": 0})[0])

    def test_einspieler(self):
        x = copy.deepcopy(stand()["einspieler"])

        def mit(xid, **neu):
            return [dict(a, **neu) if a["id"] == xid else a for a in copy.deepcopy(x)]
        self.assertTrue(pruefen("/api/einstellungen", {"einspieler": mit("epaaaa", name="neu")})[0])
        self.assertFalse(pruefen("/api/einstellungen", {"einspieler": mit("epbbbb", name="neu")})[0])
        self.assertFalse(pruefen("/api/einstellungen", {"einspieler": mit("epalle", name="neu")})[0])
        self.assertFalse(pruefen("/api/einstellungen", {"einspieler": mit("epaaaa", fernseher=[])})[0])    # auf alle ausweiten
        self.assertFalse(pruefen("/api/einstellungen", {"einspieler": [a for a in x if a["id"] != "epbbbb"]})[0])
        neu = x + [dict(x[0], id="epneu1", fernseher=["empfang"])]
        self.assertTrue(pruefen("/api/einstellungen", {"einspieler": neu})[0])
        self.assertTrue(pruefen("/api/einspieler/epaaaa/jetzt", {})[0])
        self.assertFalse(pruefen("/api/einspieler/epalle/jetzt", {})[0])

    def test_gemeinsames_und_ungueltiges(self):
        self.assertTrue(pruefen("/api/einstellungen", {"radio": {"anzeigen": False}, "sprache": "de"})[0])
        self.assertTrue(pruefen("/api/mediathek/loeschen", {"h": "x"})[0])
        # ungültige Eingabe: weiterreichen, der Datendienst meldet sie (gleiche Prüfung, nichts wird gespeichert)
        self.assertTrue(pruefen("/api/einstellungen", {"fernseher": [{"id": "empfang", "ton": "laut"}]})[0])
        self.assertFalse(R.kanal_rechte(["empfang"], "/api/durchsage", b"[1]", Lage())[0])

    def test_aktionen_an_alle_werden_meine(self):
        for p in ("/api/durchsage", "/api/meldung", "/api/layout-vorrang", "/api/alarm"):
            ok, roh = pruefen(p, {"text": "Hallo"})
            self.assertTrue(ok, p)
            self.assertEqual(json.loads(roh), {"text": "Hallo", "fernseher": ["empfang"]}, p)
            self.assertTrue(pruefen(p, {"text": "x", "fernseher": ["empfang"]})[0], p)
            self.assertFalse(pruefen(p, {"text": "x", "fernseher": ["empfang", "wartezimmer"]})[0], p)
        self.assertEqual(json.loads(pruefen("/api/meldung", {"aus": True})[1])["fernseher"], ["empfang"])

    def test_notfall_beenden(self):
        self.assertTrue(pruefen("/api/alarm", {"aus": True}, Lage(alarm=None))[0])
        self.assertTrue(pruefen("/api/alarm", {"aus": True}, Lage(alarm=["empfang"]))[0])
        self.assertFalse(pruefen("/api/alarm", {"aus": True}, Lage(alarm=[]))[0])           # läuft auf allen
        self.assertFalse(pruefen("/api/alarm", {"aus": True}, Lage(alarm=["wartezimmer"]))[0])
        self.assertTrue(pruefen("/api/alarm", {"aus": True}, Lage(alarm=[]), kanaele=("empfang", "wartezimmer"))[0])

    def test_einzelne_ziele(self):
        self.assertTrue(pruefen("/api/fernseher/schalten", {"tv": "empfang", "an": True})[0])
        self.assertFalse(pruefen("/api/fernseher/schalten", {"tv": "wartezimmer", "an": True})[0])
        self.assertFalse(pruefen("/api/fernseher/nach-einschalten", {})[0])
        self.assertTrue(pruefen("/api/aktion/seite-neu-laden", {"tv": "empfang"})[0])
        self.assertFalse(pruefen("/api/aktion/seite-neu-laden", {})[0])                     # ohne tv = alle Kanäle
        self.assertFalse(pruefen("/api/aktion/kette-neu-starten", {"tv": "wartezimmer"})[0])
        self.assertFalse(pruefen("/api/aktion/ton-neu", {})[0])
        self.assertTrue(pruefen("/api/aktion/ton-neu", {}, kanaele=("empfang", "wartezimmer"))[0])
        self.assertTrue(pruefen("/api/player/0000000a/befehl", {"art": "cec_aus"})[0])
        self.assertFalse(pruefen("/api/player/0000000b/befehl", {"art": "cec_aus"})[0])
        self.assertFalse(pruefen("/api/player/0000000c/befehl", {"art": "cec_aus"})[0])     # unbekanntes Gerät

    def test_meldungen(self):
        for c in ("k_kanaele", "z_kanal"):
            self.assertIn(c, DE)


class Konten(unittest.TestCase):
    def setUp(self):
        self.alt = K.PFAD
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")

    def tearDown(self):
        K.PFAD = self.alt

    def test_kanaele(self):
        K.anlegen("chef", "passwort1")
        K.anlegen("red", "passwort2", rolle="inhalte")
        self.assertEqual(K.rechte("red"), ("inhalte", []))           # neu und Bestand: alle Kanäle
        self.assertEqual(K.rechte("niemand"), (None, []))
        a1 = K.abdruck()
        K.kanaele_setzen("red", ["empfang", "X!"])
        self.assertEqual(K.rechte("red"), ("inhalte", ["empfang"]))
        self.assertNotEqual(a1["red"], K.abdruck()["red"])          # Sicherung mit anderer Liste beendet Sitzungen
        self.assertEqual(next(k for k in K.liste() if k["name"] == "red")["kanaele"], ["empfang"])
        K.passwort("red", "neuesPasswort")                          # neues Passwort behält die Liste
        self.assertEqual(K.rechte("red")[1], ["empfang"])
        with self.assertRaises(Meldung) as f:
            K.kanaele_setzen("chef", ["empfang"])
        self.assertEqual(f.exception.code, "k_kanaele")
        K.rolle_setzen("red", "lesen")                              # die Liste gilt nur für „inhalte“
        self.assertEqual(K.rechte("red"), ("lesen", []))
        K.rolle_setzen("red", "inhalte")
        self.assertEqual(K.rechte("red")[1], ["empfang"])
        with self.assertRaises(Meldung):
            K.kanaele_setzen("niemand", [])


class Verwaltung(unittest.TestCase):
    """Über einen echten Port: Fremdes kommt nie beim Datendienst an, „an alle“ kommt als „an meine Kanäle“ an."""

    @classmethod
    def setUpClass(cls):
        cls.alt, cls.alt_lage = K.PFAD, VW.Lage
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")
        K.anlegen("chef", "passwort1")
        K.anlegen("red", "passwort2", rolle="inhalte")
        K.kanaele_setzen("red", ["empfang"])
        K.anlegen("alle", "passwort3", rolle="inhalte")
        VW.Lage = Lage
        cls.srv = VW.Server(("127.0.0.1", 0), VW.Bearbeiter)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]
        cls.gesehen = gesehen = []

        class Ziel(VW.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def antworten(self):
                n = int(self.headers.get("Content-Length") or 0)
                gesehen.append((self.command, self.path, self.rfile.read(n)))
                self.send_response(200)
                self.send_header("Content-Length", "11")
                self.end_headers()
                self.wfile.write(b'{"ok": true}'[:11])
            do_GET = do_POST = antworten
        cls.ziel = VW.ThreadingHTTPServer(("127.0.0.1", 0), Ziel)
        threading.Thread(target=cls.ziel.serve_forever, daemon=True).start()
        cls.dienst = VW.DIENST
        VW.DIENST = f"http://127.0.0.1:{cls.ziel.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        VW.DIENST, VW.Lage = cls.dienst, cls.alt_lage
        cls.ziel.shutdown()
        cls.srv.shutdown()
        K.PFAD = cls.alt

    def setUp(self):
        ZG.verwaltung_versuche.clear()
        self._schlaf = time.sleep
        VW.time.sleep = lambda s: None

    def tearDown(self):
        VW.time.sleep = self._schlaf

    def keks(self, name, pw):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("POST", "/anmelden", urllib.parse.urlencode({"name": name, "passwort": pw}),
                  {"Content-Type": "application/x-www-form-urlencoded"})
        r = c.getresponse()
        r.read()
        return r.getheader("Set-Cookie").split(";")[0]

    def anfrage(self, keks, methode, pfad, daten=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(methode, pfad, None if daten is None else json.dumps(daten),
                  {"Cookie": keks, "X-SignageCast": "1", "Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, r.read()

    def test_ueber_port(self):
        chef, red, alle = self.keks("chef", "passwort1"), self.keks("red", "passwort2"), self.keks("alle", "passwort3")
        self.gesehen.clear()
        self.anfrage(red, "POST", "/dienst/api/durchsage", {"text": "Hallo"})
        self.anfrage(alle, "POST", "/dienst/api/durchsage", {"text": "Hallo"})     # ohne Liste: unverändert
        self.anfrage(chef, "POST", "/dienst/api/aktion/ton-neu", {})
        self.anfrage(red, "GET", "/dienst/api/einstellungen")                          # fremde Kanäle sehen: ja
        self.assertEqual([(m, p, json.loads(d) if d else None) for m, p, d in self.gesehen],
                         [("POST", "/api/durchsage", {"text": "Hallo", "fernseher": ["empfang"]}),
                          ("POST", "/api/durchsage", {"text": "Hallo"}), ("POST", "/api/aktion/ton-neu", {}),
                          ("GET", "/api/einstellungen", None)])
        self.gesehen.clear()
        s, roh = self.anfrage(red, "POST", "/dienst/api/fernseher/schalten", {"tv": "wartezimmer", "an": False})
        self.assertEqual((s, json.loads(roh)["code"]), (200, "z_kanal"))
        self.assertEqual(json.loads(self.anfrage(red, "POST", "/dienst/api/aktion/ton-neu", {})[1])["code"], "z_kanal")
        self.assertEqual(json.loads(self.anfrage(red, "POST", "/dienst/api/konten", {})[1])["code"], "z_rolle")
        self.assertEqual(self.gesehen, [])

    def test_info(self):
        red = self.keks("red", "passwort2")
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/verwaltung/info", headers={"Cookie": red})
        i = json.loads(c.getresponse().read())
        self.assertEqual((i["rolle"], i["kanaele"]), ("inhalte", ["empfang"]))

    def test_liste_aendern_beendet_sitzung(self):
        K.anlegen("wechsel", "passwort4", rolle="inhalte")
        keks = self.keks("wechsel", "passwort4")
        h = HB.Bearbeiter.__new__(HB.Bearbeiter)
        h.post_konten("/api/konten", {"aktion": "kanaele", "name": "wechsel", "kanaele": ["empfang"]})
        self.assertEqual(K.rechte("wechsel"), ("inhalte", ["empfang"]))
        self.assertEqual(self.anfrage(keks, "GET", "/dienst/api/status")[0], 401)
        K.loeschen("wechsel")


if __name__ == "__main__":
    unittest.main()
