# Aufrufsystem (seit 0.83): Ablauf im Pult, Anzeige-Arten, Ziel auf Kanalgruppe, Mitternacht und Neustart leeren die
# Schlange, Rechte (Pult-Zugang, Verwaltung, MCP ohne Namen, API mit Namen) – und der Datenschutz-Test: nach Aufrufen mit
# einem Testnamen steht er in keiner Datei des Datenverzeichnisses, nicht in der Datenbank, nicht im Protokoll, nicht in
# einer frischen Sicherung und in keiner Ausgabe des Dienstes.
import contextlib, copy, io, json, os, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401  (lädt den Dienst samt Querverweisen)
import api_sicherung as AS       # noqa: E402
import api_v1 as API             # noqa: E402
import apitoken as AT            # noqa: E402
import aufruf as AR              # noqa: E402
import datenbank as DB           # noqa: E402
import durchsage as DS           # noqa: E402
import einstellungen as E        # noqa: E402
import gruppen as GR             # noqa: E402
import http_basis as HB          # noqa: E402
import kern                      # noqa: E402
import mcp as MCP                # noqa: E402
import rollen as R               # noqa: E402
import sicherung as S            # noqa: E402
import webhook as WH             # noqa: E402
from meldung import DE, Meldung  # noqa: E402

TESTNAME = "Xylophia Quendelmeyer"          # kommt sonst nirgends vor
KANAELE = ("empfang", "warte1", "warte2")


class Kopf(dict):
    def get(self, k, standard=None):
        return super().get(k, standard)


def daten_dienst(kopf=None):
    h = HB.Bearbeiter.__new__(HB.Bearbeiter)
    h.headers = Kopf(kopf or {})
    h.protokoll_detail = None
    h.antworten = []
    h.antwort = lambda code, daten, typ=None: h.antworten.append((code, daten)) or daten
    return h


def pult(command="GET"):
    h = WH.WebhookBearbeiter.__new__(WH.WebhookBearbeiter)
    h.command = command
    h.antworten = []
    h.antwort = lambda code, daten: h.antworten.append((code, daten)) or daten
    return h


class Grund(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.alt_pfad = DB._v["pfad"]
        DB.oeffnen(os.path.join(self.t.name, "signagecast.db"))
        DB.uebernehmen({})
        AR.leeren()
        self.alt_e = copy.deepcopy(kern.einst())
        e = copy.deepcopy(self.alt_e)
        tv = e["fernseher"][0]
        fs = [dict(copy.deepcopy(tv), id=k, name=k.title(), nr=i) for i, k in enumerate(KANAELE)]
        self.g = None
        kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(e, {"fernseher": fs}))
        self.g = GR.speichern("", "Wartezimmer", ["warte1", "warte2"], list(KANAELE))
        self.einstellen(an=True, ziele=[{"id": "raum2", "name": "Behandlungsraum 2", "fernseher": ["empfang"], "gruppen": [self.g["id"]]},
                                       {"id": "empf", "name": "Empfang", "fernseher": ["empfang"], "gruppen": []}])

    def tearDown(self):
        AR.leeren()
        kern.zustand["einstellungen"] = E.speichern(self.alt_e)
        D.fernseher_reste_entfernen({t["id"] for t in self.alt_e["fernseher"]})
        DB.schliessen()
        DB._v["pfad"] = self.alt_pfad
        self.t.cleanup()

    def einstellen(self, **aufruf):
        p = copy.deepcopy(kern.einst()["pult"])
        p["aufruf"].update(aufruf, vorlesen=False)          # ohne Piper im Test; Ton-Weg siehe test_ton_nur_im_speicher
        kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(kern.einst(), {"pult": p}))

    def zugang(self, **k):
        return dict({"id": "abcd1234", "name": "Rezeption", "fernseher": [], "aufruf": True}, **k)

    def pult_post(self, d, z=None):
        h = pult("POST")
        h.pult_aufruf(d, z or self.zugang(), {t["id"] for t in kern.einst()["fernseher"]})
        return h.antworten[-1][1]

    def pult_get(self, z=None, erlaubt=None):
        h = pult("GET")
        h.pult_aufruf({}, z or self.zugang(), erlaubt if erlaubt is not None else set(KANAELE))
        return h.antworten[-1][1]


class Ablauf(Grund):
    def test_ablauf_im_pult(self):
        r = self.pult_post({"aktion": "neu", "nummer": "17", "anrede": "frau", "name": TESTNAME, "ziel": "raum2"})
        self.assertTrue(r["ok"], r)
        x = r["eintraege"][0]
        self.assertEqual((x["nummer"], x["name"], x["anrede"], x["status"]), ("17", TESTNAME, "frau", "wartend"))   # Pult sieht den Namen
        self.assertIsNone(AR.fuer("warte1", D.aufruf_cfg()))                       # noch nicht aufgerufen
        r = self.pult_post({"aktion": "aufrufen", "id": x["id"]})
        self.assertEqual(r["eintraege"][0]["status"], "aufgerufen")
        for k in ("empfang", "warte1", "warte2"):                                    # Ziel: Kanal + Gruppe
            a = AR.fuer(k, D.aufruf_cfg())
            self.assertEqual((a["letzte"][0]["text"], a["letzte"][0]["ziel"]), ("Nummer 17", "Behandlungsraum 2"), k)
        r = self.pult_post({"aktion": "erneut", "id": x["id"]})
        self.assertEqual(r["eintraege"][0]["aufrufe"], 2)
        r = self.pult_post({"aktion": "erledigt", "id": x["id"]})
        self.assertEqual(r["eintraege"], [])                                         # Erledigt = sofort vergessen (Review 0.83)
        self.assertIsNone(AR.fuer("warte1", D.aufruf_cfg()))                       # vom Bildschirm genommen
        self.assertNotIn(TESTNAME, repr(AR._v))                                      # auch nicht mehr im Speicher
        r = self.pult_post({"aktion": "neu", "nummer": "18", "ziel": "raum2"})
        r = self.pult_post({"aktion": "loeschen", "id": r["eintraege"][0]["id"]})
        self.assertEqual(r["eintraege"], [])

    def test_sofort_und_fehler(self):
        r = self.pult_post({"aktion": "neu", "nummer": "5", "ziel": "empf", "sofort": True})
        self.assertEqual(r["eintraege"][0]["status"], "aufgerufen")
        for d, code in (({"aktion": "neu", "nummer": ""}, "ar_nummer"), ({"aktion": "neu", "nummer": "x" * 11}, "ar_nummer"),
                        ({"aktion": "neu", "nummer": "1", "name": "y" * 61}, "ar_name"), ({"aktion": "neu", "nummer": "1", "ziel": "gibtsnicht"}, "ar_ziel"),
                        ({"aktion": "aufrufen", "id": "00000000"}, "ar_unbekannt"), ({"aktion": "irgendwas", "id": "x"}, "ar_unbekannt")):
            r = self.pult_post(d)
            self.assertEqual((r["ok"], r["code"]), (False, code), d)
        self.einstellen(an=False)
        self.assertEqual(self.pult_post({"aktion": "neu", "nummer": "6"})["code"], "ar_aus")
        for k in ("ar_aus", "ar_nummer", "ar_name", "ar_ziel", "ar_unbekannt", "ar_viele", "ar_leer", "ar_kanal"):
            self.assertIn(k, DE)

    def test_ohne_ziel_erst_beim_aufrufen(self):
        r = self.pult_post({"aktion": "neu", "nummer": "8"})
        x = r["eintraege"][0]
        self.assertEqual(self.pult_post({"aktion": "aufrufen", "id": x["id"]})["code"], "ar_ziel")
        self.assertTrue(self.pult_post({"aktion": "aufrufen", "id": x["id"], "ziel": "empf"})["ok"])
        self.assertEqual(AR.fuer("empfang", D.aufruf_cfg())["letzte"][0]["ziel"], "Empfang")

    def test_vollbild_und_long_polling(self):
        self.einstellen(vollbild_s=5)
        stand = D.ds_warten("warte1", "", 0)["stand"]
        self.pult_post({"aktion": "neu", "nummer": "9", "ziel": "raum2", "sofort": True})
        r = D.ds_warten("warte1", stand, 0.2)
        self.assertNotEqual(r["stand"], stand)
        self.assertGreater(r["aufruf"]["neu"]["bis"], time.time())
        self.assertNotIn("aufruf", D.ds_warten("warte1", "", 0, aufrufe=False))     # Vorschaubilder: nie Aufrufe

    def test_beschraenkter_pult_zugang(self):
        """Ein Pult-Zugang nur für „empfang“ sieht nur das Ziel „Empfang“ (das andere zeigt auch die Wartezimmer)."""
        self.pult_post({"aktion": "neu", "nummer": "1", "ziel": "raum2"})
        z = self.zugang(fernseher=["empfang"])
        h = pult("GET")
        h.pult_aufruf({}, z, {"empfang"})
        d = h.antworten[-1][1]
        self.assertEqual(([x["id"] for x in d["ziele"]], d["eintraege"]), (["empf"], []))
        h = pult("POST")
        h.pult_aufruf({"aktion": "neu", "nummer": "2", "ziel": "raum2"}, z, {"empfang"})
        self.assertEqual(h.antworten[-1][1]["code"], "ar_ziel")


class Review083(Grund):
    """Funde der unabhängigen Prüfung vor dem Release 0.83 – jeder mit einem Test, der vorher fehlschlug."""

    def test_grenze_nur_fuer_wartende(self):
        for i in range(AR.HOECHSTENS + 5):                                           # mehr als 200 an einem Tag
            r = self.pult_post({"aktion": "neu", "nummer": str(i), "ziel": "empf"})
            self.assertTrue(r["ok"], (i, r))
            self.pult_post({"aktion": "erledigt", "id": r["eintraege"][-1]["id"]})
        self.assertEqual(AR._v["eintraege"], [])

    def test_beschraenktes_pult_ziel_ohne_kanaele_und_ohne_ziel(self):
        self.einstellen(ziele=kern.einst()["pult"]["aufruf"]["ziele"] + [{"id": "leer1", "name": "Ohne Kanal", "fernseher": [], "gruppen": []}])
        self.pult_post({"aktion": "neu", "nummer": "1", "name": TESTNAME, "ziel": "leer1"})
        self.pult_post({"aktion": "neu", "nummer": "2", "name": TESTNAME})                 # ohne Ziel
        z = self.zugang(fernseher=["empfang"])
        h = pult("GET")
        h.pult_aufruf({}, z, {"empfang"})
        d = h.antworten[-1][1]
        self.assertEqual(([x["id"] for x in d["ziele"]], d["eintraege"]), (["empf"], []))
        self.assertNotIn("Quendelmeyer", json.dumps(d, ensure_ascii=False))
        for a in ({"aktion": "neu", "nummer": "3"}, {"aktion": "erledigt", "id": AR.liste()[0]["id"]}):
            h = pult("POST")
            h.pult_aufruf(a, z, {"empfang"})
            self.assertFalse(h.antworten[-1][1]["ok"], a)
        self.assertEqual(len(AR.liste()), 2)
        self.assertEqual(len(self.pult_get()["eintraege"]), 2)                        # unbeschränktes Pult sieht beide

    def test_verwaltung_beschraenkt_keine_fremden_eintraege(self):
        class Lage:
            def einst(self_):
                return copy.deepcopy(kern.einst())
        fremd = self.pult_post({"aktion": "neu", "nummer": "1", "ziel": "raum2"})["eintraege"][0]["id"]
        eigen = self.pult_post({"aktion": "neu", "nummer": "2", "ziel": "empf"})["eintraege"][-1]["id"]
        darf = lambda d: R.kanal_rechte({"empfang"}, "/api/aufruf", json.dumps(d).encode(), Lage())[0]   # noqa: E731
        for a in ("erledigt", "loeschen", "aufrufen", "erneut"):
            self.assertFalse(darf({"aktion": a, "id": fremd}), a)
            self.assertTrue(darf({"aktion": a, "id": eigen}), a)
        self.assertFalse(darf({"aktion": "aufrufen", "id": eigen, "ziel": "raum2"}))
        self.assertFalse(darf({"aktion": "neu", "nummer": "3"}))
        self.assertTrue(darf({"aktion": "neu", "nummer": "3", "ziel": "empf"}))
        self.assertFalse(darf({"aktion": "irgendwas"}))

    def test_sprache_blockiert_niemanden(self):
        import threading
        alt = (DS.bereit, DS.sprechen_speicher)
        DS.bereit = lambda s: True
        DS.sprechen_speicher = lambda *a, **k: time.sleep(2) or b"RIFF"
        try:
            self.einstellen(vorlesen=True)
            p = copy.deepcopy(kern.einst()["pult"]); p["aufruf"]["vorlesen"] = True
            kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(kern.einst(), {"pult": p}))
            eid = self.pult_post({"aktion": "neu", "nummer": "5", "ziel": "empf"})["eintraege"][0]["id"]
            t = threading.Thread(target=lambda: self.pult_post({"aktion": "aufrufen", "id": eid}))
            t.start()
            time.sleep(0.3)
            start = time.time()
            D.ds_warten("warte1", "", 0)
            AR.liste(True)
            self.assertLess(time.time() - start, 0.5)                                 # Bildschirme und Pult warten nicht auf Piper
            t.join()
        finally:
            DS.bereit, DS.sprechen_speicher = alt

    def test_ton_mit_namen_weg_nach_erledigt(self):
        """Go-Live 0.93.1: „Erledigt“ und „Entfernen“ vergessen auch den gesprochenen Aufruf (Ton mit dem Namen) sofort."""
        alt = (DS.bereit, DS.sprechen_speicher)
        DS.bereit = lambda s: True
        DS.sprechen_speicher = lambda *a, **k: b"RIFF-" + TESTNAME.encode()
        try:
            p = copy.deepcopy(kern.einst()["pult"]); p["aufruf"].update(vorlesen=True, gong=False)
            kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(kern.einst(), {"pult": p}))
            for aktion in ("erledigt", "loeschen"):
                eid = self.pult_post({"aktion": "neu", "nummer": "7", "ziel": "empf", "sofort": True})["eintraege"][0]["id"]
                self.pult_post({"aktion": "erneut", "id": eid})
                aids = [a["id"] for a in AR._v["aufrufe"] if a["eintrag"] == eid]
                self.assertTrue(aids and all(AR.audio(a) for a in aids))
                self.pult_post({"aktion": aktion, "id": eid})
                self.assertEqual([a for a in aids if AR.audio(a)], [], aktion)
        finally:
            DS.bereit, DS.sprechen_speicher = alt

    def test_zeitueberschreitung_ohne_ton_weiter(self):
        alt = (DS.bereit, DS.sprechen_speicher)
        DS.bereit = lambda s: True

        def zu_lange(*a, **k):
            raise subprocess.TimeoutExpired("piper", 60)
        DS.sprechen_speicher = zu_lange
        try:
            p = copy.deepcopy(kern.einst()["pult"]); p["aufruf"].update(vorlesen=True, gong=False)
            kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(kern.einst(), {"pult": p}))
            r = self.pult_post({"aktion": "neu", "nummer": "6", "ziel": "empf", "sofort": True})
            self.assertEqual(r["eintraege"][0]["status"], "aufgerufen")
        finally:
            DS.bereit, DS.sprechen_speicher = alt

    def test_anzeigeart_wirkt_sofort(self):
        self.einstellen(anzeige="voll")
        self.pult_post({"aktion": "neu", "nummer": "7", "name": TESTNAME, "anrede": "frau", "ziel": "empf", "sofort": True})
        self.assertIn("Quendelmeyer", json.dumps(D.ds_warten("empfang", "", 0), ensure_ascii=False))
        self.einstellen(anzeige="nummer")
        roh = json.dumps(D.ds_warten("empfang", "", 0), ensure_ascii=False)
        self.assertIn("Nummer 7", roh)
        self.assertNotIn("Quendelmeyer", roh)

    def test_sofort_gescheitert_laesst_nichts_stehen(self):
        self.einstellen(ziele=[{"id": "leer1", "name": "Ohne Kanal", "fernseher": [], "gruppen": []}])
        r = self.pult_post({"aktion": "neu", "nummer": "8", "name": TESTNAME, "ziel": "leer1", "sofort": True})
        self.assertEqual(r["code"], "ar_kanal")
        self.assertEqual(AR._v["eintraege"], [])
        with self.assertRaises(Meldung):
            daten_dienst().post_aufruf("/api/aufruf", {"aktion": "neu", "nummer": "9", "name": TESTNAME, "ziel": "leer1", "sofort": True})
        self.assertEqual(AR._v["eintraege"], [])

    def test_ziel_falscher_typ(self):
        eid = self.pult_post({"aktion": "neu", "nummer": "1", "ziel": "empf"})["eintraege"][0]["id"]
        for z in (["empf"], {"a": 1}, 5):
            self.assertEqual(self.pult_post({"aktion": "aufrufen", "id": eid, "ziel": z})["code"], "ar_ziel", z)
            with self.assertRaises(Meldung):
                daten_dienst().post_aufruf("/api/aufruf", {"aktion": "aufrufen", "id": eid, "ziel": z})

    def test_bildschirmfoto_nur_im_speicher(self):
        import player as PL
        vorher = {os.path.join(w, f) for w, _, fs in os.walk(os.environ["SC_DATEN"]) for f in fs}
        PL.bild_ablegen({"id": "0123abcd"}, b"\xff\xd8" + TESTNAME.encode())
        self.assertEqual(PL.bild("0123abcd")[2:], TESTNAME.encode())
        nachher = {os.path.join(w, f) for w, _, fs in os.walk(os.environ["SC_DATEN"]) for f in fs}
        self.assertEqual(nachher - vorher, set())
        os.makedirs(PL.ORDNER, exist_ok=True)
        alt = os.path.join(PL.ORDNER, "0123abcd.jpg")
        open(alt, "wb").write(b"alt")
        PL.bilder_alt()
        self.assertFalse(os.path.exists(alt))
        PL.bilder.pop("0123abcd", None)
        q = open(os.path.join(os.path.dirname(HB.__file__), "webhook.py"), encoding="utf-8").read()
        self.assertNotIn('datei_ablegen(g, ".jpg"', q)

    def test_bildschirmfotos_um_mitternacht_weg(self):
        import player as PL
        AR.beim_leeren(PL.bilder.clear)
        PL.bild_ablegen({"id": "0123abcd"}, b"\xff\xd8" + TESTNAME.encode())
        AR._v["tag"] = "2000-01-01"
        AR.liste()
        self.assertIsNone(PL.bild("0123abcd"))

    def test_stand_aendert_sich_bei_jeder_aenderung(self):
        """Älterer Aufruf erledigt oder Wechsel nachname ↔ nummer: die Bildschirme erfahren es sofort (Stand ändert sich)."""
        self.einstellen(anzeige="nachname")
        a = self.pult_post({"aktion": "neu", "nummer": "1", "name": TESTNAME, "ziel": "empf", "sofort": True})["eintraege"][0]["id"]
        self.pult_post({"aktion": "neu", "nummer": "2", "ziel": "empf", "sofort": True})
        s1 = D.ds_warten("empfang", "", 0)["stand"]
        self.pult_post({"aktion": "erledigt", "id": a})                              # der ältere
        s2 = D.ds_warten("empfang", "", 0)["stand"]
        self.assertNotEqual(s1, s2)
        self.einstellen(anzeige="nummer")
        self.assertNotEqual(D.ds_warten("empfang", "", 0)["stand"], s2)

    def test_keine_speicherabbilder(self):
        unit = open(os.path.join(os.path.dirname(HB.__file__), "..", "render", "signagecast.service"), encoding="utf-8").read()
        self.assertIn("\nLimitCORE=0\n", unit)


class Anzeige(Grund):
    def test_anzeige_arten(self):
        x = {"nummer": "17", "name": "Erika Maria Mustermann", "anrede": "frau"}
        self.assertEqual(AR.anzeige_text(x, "nummer", "de"), "Nummer 17")
        self.assertEqual(AR.anzeige_text(x, "nachname", "de"), "Frau Mustermann")
        self.assertEqual(AR.anzeige_text(x, "voll", "de"), "Frau Erika Maria Mustermann")
        self.assertEqual(AR.anzeige_text(dict(x, anrede="herr"), "nachname", "en"), "Mr Mustermann")
        self.assertEqual(AR.anzeige_text(dict(x, anrede=""), "voll", "en"), "Erika Maria Mustermann")
        self.assertEqual(AR.anzeige_text({"nummer": "", "name": "Max Muster", "anrede": ""}, "nachname", "de"), "Muster")

    def test_nur_nummer_kein_name_am_bildschirm(self):
        self.pult_post({"aktion": "neu", "nummer": "3", "anrede": "herr", "name": TESTNAME, "ziel": "raum2", "sofort": True})
        roh = json.dumps(D.ds_warten("warte2", "", 0), ensure_ascii=False)
        self.assertIn("Nummer 3", roh)
        self.assertNotIn("Quendelmeyer", roh)
        self.einstellen(anzeige="nachname")
        self.pult_post({"aktion": "erneut", "id": AR.liste()[0]["id"]})
        self.assertIn("Herr Quendelmeyer", json.dumps(D.ds_warten("warte2", "", 0), ensure_ascii=False))
        self.einstellen(anzeige="nummer")
        self.assertEqual(self.pult_post({"aktion": "neu", "name": "Nur Name"})["code"], "ar_nummer")   # ohne Nummer nichts zu zeigen


class Leeren(Grund):
    def test_mitternacht(self):
        self.pult_post({"aktion": "neu", "nummer": "1", "name": TESTNAME, "ziel": "empf", "sofort": True})
        self.assertEqual(len(AR.liste()), 1)
        AR._v["tag"] = "2000-01-01"                           # gestern
        self.assertEqual((AR.liste(), AR.fuer("empfang", D.aufruf_cfg())), ([], None))
        self.assertEqual(AR._v["audio"], {})

    def test_neustart(self):
        """Die Schlange lebt nur im Speicher: ein neuer Prozess (Neustart des Dienstes) kennt keinen Eintrag."""
        app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
        prog = ("import sys; sys.path.insert(0, %r); import aufruf as AR; cfg = {'an': True, 'anzeige': 'nummer', 'ziele': [], 'vollbild_s': 0,"
                " 'gong': False, 'vorlesen': False, 'stimme': 'kerstin'}; print(len(AR.liste()));"
                " AR.neu({'nummer': '1', 'name': %r}, cfg); print(len(AR.liste()))") % (app, TESTNAME)
        umg = dict(os.environ, SC_DATEN=self.t.name)
        r1 = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=60, env=umg)
        r2 = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=60, env=umg)
        self.assertEqual((r1.stdout.split(), r2.stdout.split()), (["0", "1"], ["0", "1"]), r1.stderr + r2.stderr)
        self.assertNotIn(TESTNAME.encode(), b"".join(open(os.path.join(w, f), "rb").read() for w, _, fs in os.walk(self.t.name) for f in fs))


class Rechte(Grund):
    def test_verwaltung_beschraenkter_zugang(self):
        class Lage:
            def einst(self_):
                return copy.deepcopy(kern.einst())
        roh = lambda d: json.dumps(d).encode()                # noqa: E731
        self.assertTrue(R.erlaubt("inhalte", "POST", "/api/aufruf", b"{}"))
        self.assertFalse(R.erlaubt("lesen", "POST", "/api/aufruf", b"{}"))
        eigen = {"empfang"}
        x = self.pult_post({"aktion": "neu", "nummer": "1", "ziel": "empf"})["eintraege"][0]["id"]   # eigener Eintrag
        self.assertTrue(R.kanal_rechte(eigen, "/api/aufruf", roh({"aktion": "aufrufen", "id": x, "ziel": "empf"}), Lage())[0])
        self.assertTrue(R.kanal_rechte(eigen, "/api/aufruf", roh({"aktion": "aufrufen", "id": x}), Lage())[0])
        self.assertFalse(R.kanal_rechte(eigen, "/api/aufruf", roh({"aktion": "aufrufen", "id": x, "ziel": "raum2"}), Lage())[0])
        # seit dem Review 0.83 strenger: unbekannter Eintrag und Anlegen ohne eigenes Ziel → abgelehnt
        self.assertFalse(R.kanal_rechte(eigen, "/api/aufruf", roh({"aktion": "aufrufen", "id": "gibtsnicht", "ziel": "empf"}), Lage())[0])
        self.assertFalse(R.kanal_rechte(eigen, "/api/aufruf", roh({"aktion": "neu", "nummer": "1", "sofort": True}), Lage())[0])
        self.assertFalse(R.kanal_rechte(eigen, "/api/aufruf", roh({"aktion": "neu", "nummer": "1"}), Lage())[0])
        self.assertTrue(R.kanal_rechte(eigen, "/api/aufruf", roh({"aktion": "neu", "nummer": "1", "ziel": "empf", "sofort": True}), Lage())[0])

    def test_verwaltungs_liste_ohne_namen(self):
        self.pult_post({"aktion": "neu", "nummer": "4", "name": TESTNAME, "anrede": "frau", "ziel": "empf"})
        h = daten_dienst()
        h.get_aufruf("/api/aufruf", {})
        roh = json.dumps(h.antworten[-1][1], ensure_ascii=False)
        self.assertNotIn("Quendelmeyer", roh)
        self.assertIn('"mit_name": true', roh)
        r = daten_dienst().post_aufruf("/api/aufruf", {"aktion": "aufrufen", "id": AR.liste()[0]["id"]})
        self.assertNotIn("Quendelmeyer", json.dumps(r, ensure_ascii=False))

    def test_mcp_ohne_namen(self):
        alt = MCP.anfrage
        MCP.anfrage = lambda m, p, daten=None, roh=False: (daten_dienst().get_aufruf(p, {}) if m == "GET" else
                                                           dict(daten_dienst().post_aufruf(p, daten), ok=True))
        try:
            sch = next(w for w in MCP.werkzeug_liste() if w["name"] == "create_call")["inputSchema"]["properties"]
            self.assertEqual(set(sch), {"number", "target", "call_now"})                  # name/salutation fehlen
            r = MCP.aufrufen("create_call", {"number": "12", "name": TESTNAME})
            self.assertTrue(r["isError"])
            self.assertEqual(AR.liste(), [])
            r = MCP.aufrufen("create_call", {"number": "12", "target": "empf", "call_now": True})
            self.assertFalse(r.get("isError"), r)
            self.pult_post({"aktion": "neu", "nummer": "13", "name": TESTNAME})
            text = MCP.aufrufen("list_calls", {})["content"][0]["text"]
            self.assertIn('"has_name": true', text)
            self.assertNotIn("Quendelmeyer", text)
            self.assertFalse(any("name" in str(v.get("description", "")).lower() and k != "name"
                                 for k, v in MCP.WERKZEUGE["list_calls"][2].get("properties", {}).items()))
        finally:
            MCP.anfrage = alt

    def test_api_mit_namen_anlegen_liste_ohne(self):
        AT.schalten(True)
        token = AT.neu("Praxissoftware", "aendern")[1]
        alt = MCP.anfrage
        MCP.anfrage = lambda m, p, daten=None, roh=False: (daten_dienst().get_aufruf(p, {}) if m == "GET" else
                                                           dict(daten_dienst().post_aufruf(p, daten), ok=True))
        rufen = lambda m, p, k=None: API.bearbeiten(m, p, {"Authorization": "Bearer " + token}, json.dumps(k).encode() if k is not None else b"", True, "10.1.1.1")   # noqa: E731
        try:
            s, d, _ = rufen("POST", "/api/v1/aufrufe", {"number": "21", "name": TESTNAME, "salutation": "ms", "target": "raum2", "call_now": True})
            self.assertEqual(s, 200, d)
            self.assertNotIn("Quendelmeyer", json.dumps(d, ensure_ascii=False))
            self.assertEqual(AR.liste(True)[0]["name"], TESTNAME)                   # angekommen (nur im Speicher)
            s, d, _ = rufen("GET", "/api/v1/aufrufe")
            self.assertNotIn("Quendelmeyer", json.dumps(d, ensure_ascii=False))
            eid = d["daten"]["queue"][0]["id"]
            self.assertEqual(rufen("POST", f"/api/v1/aufrufe/{eid}/aufruf", {"again": True})[1]["daten"]["times_called"], 2)
            self.assertEqual(rufen("POST", f"/api/v1/aufrufe/{eid}/erledigt")[1]["daten"]["status"], "erledigt")
            self.assertEqual(rufen("GET", "/api/v1/aufrufe")[1]["daten"]["queue"], [])     # erledigt = vergessen (Review 0.83)
            eid = rufen("POST", "/api/v1/aufrufe", {"number": "22"})[1]["daten"]["id"]
            self.assertEqual(rufen("DELETE", f"/api/v1/aufrufe/{eid}")[0], 200)
        finally:
            MCP.anfrage = alt


class Ton(Grund):
    def test_ton_nur_im_speicher(self):
        """Mit Sprachausgabe: der Ton entsteht im Speicher (Piper schreibt nach stdout) und wird aus dem Speicher
        ausgeliefert – keine Datei. Piper ist im Test ersetzt; geprüft wird der Weg."""
        alt = (DS.bereit, DS.sprechen_speicher)
        gesehen = []
        DS.bereit = lambda s: True
        DS.sprechen_speicher = lambda text, stimme, mit_gong=False: gesehen.append(text) or b"RIFF-test"
        try:
            p = copy.deepcopy(kern.einst()["pult"])
            p["aufruf"].update(vorlesen=True, anzeige="voll")
            kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(kern.einst(), {"pult": p}))
            vorher = {os.path.join(w, f) for w, _, fs in os.walk(os.environ["SC_DATEN"]) for f in fs}
            self.pult_post({"aktion": "neu", "nummer": "7", "name": TESTNAME, "anrede": "frau", "ziel": "empf", "sofort": True})
            a = AR.fuer("empfang", D.aufruf_cfg())["neu"]["audio"][0]
            self.assertEqual(gesehen, ["Frau Xylophia Quendelmeyer, bitte zu Empfang."])
            self.assertRegex(a, r"^/durchsage/[0-9a-f]{12}\.wav$")
            self.assertEqual(AR.audio(a.split("/")[-1][:-4]), b"RIFF-test")
            nachher = {os.path.join(w, f) for w, _, fs in os.walk(os.environ["SC_DATEN"]) for f in fs}
            self.assertEqual(nachher - vorher, set())                                  # keine neue Datei
        finally:
            DS.bereit, DS.sprechen_speicher = alt

    def test_sprechen_speicher_ohne_datei(self):
        """sprechen_speicher ruft Piper mit --output_raw (stdout) und Text über stdin – nie mit einer Datei."""
        aufrufe = []
        alt = DS.subprocess.run

        class Ergebnis:
            returncode, stdout, stderr = 0, b"\0\0" * 100, b""
        DS.subprocess.run = lambda args, **k: aufrufe.append((args, k)) or Ergebnis()
        ordner = tempfile.mkdtemp()
        alt_ordner, DS.ORDNER = DS.ORDNER, ordner
        try:
            with open(os.path.join(ordner, "kerstin.onnx.json"), "w") as f:
                json.dump({"audio": {"sample_rate": 22050}}, f)
            w = DS.sprechen_speicher("Nummer 1, bitte zu Empfang.", "kerstin", mit_gong=True)
        finally:
            DS.subprocess.run, DS.ORDNER = alt, alt_ordner
        self.assertEqual(w[:4], b"RIFF")
        args, k = aufrufe[0]
        self.assertIn("--output_raw", args)
        self.assertNotIn("--output_file", args)
        self.assertEqual(k["input"], "Nummer 1, bitte zu Empfang.".encode())
        self.assertEqual(os.listdir(ordner), ["kerstin.onnx.json"])


class Datenschutz(Grund):
    """Nach Aufrufen mit einem Testnamen (Pult und API, alle Anzeige-Arten) steht der Name nirgends: in keiner Datei
    des Datenverzeichnisses, nicht in den Einstellungen, nicht in der Datenbank (samt WAL), nicht im Protokoll, nicht in
    einer frischen Sicherung (mit und ohne Zugangsdaten) und in keiner Ausgabe des Dienstes."""

    def test_name_nirgends_gespeichert(self):
        ausgabe = io.StringIO()
        teile = TESTNAME.split()
        with contextlib.redirect_stdout(ausgabe), contextlib.redirect_stderr(ausgabe):
            for art in ("voll", "nachname", "nummer"):
                self.einstellen(anzeige=art)
                r = self.pult_post({"aktion": "neu", "nummer": "30", "anrede": "frau", "name": TESTNAME, "ziel": "raum2", "sofort": True})
                eid = r["eintraege"][-1]["id"]
                self.pult_post({"aktion": "erneut", "id": eid})
                D.ds_warten("warte1", "", 0)
                daten_dienst().post_aufruf("/api/aufruf", {"aktion": "neu", "nummer": "31", "name": TESTNAME, "anrede": "herr", "ziel": "empf", "sofort": True})
                self.pult_post({"aktion": "erledigt", "id": eid})
            # gewöhnliche Arbeit dazwischen, die speichert: Einstellungen, Protokoll, Datenbank
            daten_dienst().post_einstellungen("/api/einstellungen", {"pult": copy.deepcopy(kern.einst()["pult"])})
            kern.PROTOKOLL.eintragen("Rezeption", "pult", "durchsage", "Empfang")
            sicherungen = [AS.sicherung_zip(False), AS.sicherung_zip(True, "Sicher-Passwort-1234")]
        self.assertTrue(AR.liste(True))                                               # im Speicher ist er (das darf er)
        fundorte = []

        def suchen(wo, roh):
            for t in [TESTNAME] + teile:
                for kod in ("utf-8", "utf-16-le", "utf-16-be"):
                    if t.encode(kod) in roh:
                        fundorte.append(f"{wo}: {t} ({kod})")
        for w, _, fs in os.walk(os.environ["SC_DATEN"]):
            for f in fs:
                p = os.path.join(w, f)
                try:
                    suchen(p, open(p, "rb").read())
                except OSError:
                    pass
        for w, _, fs in os.walk(self.t.name):                                         # Datenbank samt -wal/-shm
            for f in fs:
                suchen(os.path.join(w, f), open(os.path.join(w, f), "rb").read())
        suchen("einstellungen.json", open(os.environ["SC_EINSTELLUNGEN"], "rb").read())
        suchen("Protokoll", kern.PROTOKOLL.als_bytes())
        suchen("Protokoll in der Datenbank", json.dumps(DB.protokoll_lesen(), ensure_ascii=False).encode())
        suchen("Datenbank (Kopie)", DB.sicherung_bytes(True))
        for i, roh in enumerate(sicherungen):
            for n, inhalt in S.lesen(roh, "Sicher-Passwort-1234" if i else None).items():
                suchen(f"Sicherung {i}: {n}", inhalt)
        suchen("Ausgabe des Dienstes", ausgabe.getvalue().encode())
        self.assertEqual(fundorte, [])


if __name__ == "__main__":
    unittest.main()
