# Wiedergabeberichte (seit 0.84): Meldungen prüfen (Kanal/Gerät setzt der Server, nur Playlist/Videofenster/Einspieler),
# gebündelt schreiben, Auswertung mit Filtern (Zeitraum, Kanal, Gruppe, Datei, Schlagwort, Art), CSV, „lief N-mal“,
# Aufbewahrung, abschaltbar, nicht in der Sicherung; Agent 2.3 puffert auf der Datenpartition (auch offline) und
# liefert nach; Lasttest: 1 Million Einträge, Auswertung unter 2 Sekunden.
import copy, json, os, sys, tempfile, time, types, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_v1 as API             # noqa: E402
import apitoken as AT            # noqa: E402
import datenbank as DB           # noqa: E402
import einstellungen as E        # noqa: E402
import gruppen as GR             # noqa: E402
import http_basis as HB          # noqa: E402
import kern                      # noqa: E402
import mcp as MCP                # noqa: E402
import rollen as R               # noqa: E402
import umzug                     # noqa: E402
import wiedergabe as WG          # noqa: E402
from agent_hilfe import agent    # noqa: E402

H1, H2, H3 = "1111111111111111", "2222222222222222", "3333333333333333"
KANAELE = ("empfang", "warte1", "warte2")


class Kopf(dict):
    def get(self, k, standard=None):
        return super().get(k, standard)


def dienst():
    h = HB.Bearbeiter.__new__(HB.Bearbeiter)
    h.headers = Kopf()
    h.protokoll_detail = None
    h.antworten = []
    h.antwort = lambda code, daten, typ=None: h.antworten.append((code, daten)) or daten
    return h


def eintrag(d=H1, a="playlist", s=None, t=8.0, v=True, n="Bild"):
    return {"d": d, "a": a, "s": int(s if s is not None else time.time() - 100), "t": t, "v": v, "n": n}


class Grund(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.alt_pfad = DB._v["pfad"]
        DB.oeffnen(os.path.join(self.t.name, "signagecast.db"))
        DB.uebernehmen({})
        WG._puffer.clear()
        WG._minute.clear()
        WG._frueher.clear()
        self.alt_e = copy.deepcopy(kern.einst())
        e = copy.deepcopy(self.alt_e)
        tv = e["fernseher"][0]
        fs = [dict(copy.deepcopy(tv), id=k, name=k.title(), nr=i) for i, k in enumerate(KANAELE)]
        mt = dict(e["mediathek"], dateien={H1: {"name": "Sommerangebot", "tags": ["werbung"], "ab": "", "bis": ""},
                                           H2: {"name": "Hausordnung", "tags": ["info"], "ab": "", "bis": ""}})
        kern.zustand["einstellungen"] = E.speichern(E.zusammenfuehren(e, {"fernseher": fs, "mediathek": mt}))

    def tearDown(self):
        WG._puffer.clear()
        kern.zustand["einstellungen"] = E.speichern(self.alt_e)
        D.fernseher_reste_entfernen({t["id"] for t in self.alt_e["fernseher"]})
        DB.schliessen()
        DB._v["pfad"] = self.alt_pfad
        self.t.cleanup()

    def zeilen_db(self):
        return DB._lesen("SELECT COUNT(*) FROM wiedergabe")[0][0]


class Aufnehmen(Grund):
    def test_nur_gueltige_und_nur_erlaubte_arten(self):
        jetzt = time.time()
        liste = [eintrag(), eintrag(a="video", d=H2), eintrag(a="einspieler", d="einspieler:tagesschau", n="tagesschau"),
                 eintrag(a="live"), eintrag(a="radio"), eintrag(a="durchsage"), eintrag(a="aufruf"),        # nie erfasst
                 eintrag(d="../etc"), eintrag(s=jetzt + 3600), eintrag(s=jetzt - 50 * 86400), eintrag(t=-1), "kaputt", {}]
        self.assertEqual(WG.aufnehmen(liste, "warte1", "0123abcd"), 3)
        self.assertEqual([(z[1], z[2], z[3], z[5]) for z in WG._puffer],
                         [("warte1", "0123abcd", H1, "playlist"), ("warte1", "0123abcd", H2, "video"),
                          ("warte1", "0123abcd", "einspieler:tagesschau", "einspieler")])

    def test_gebuendelt_geschrieben(self):
        WG.aufnehmen([eintrag() for _ in range(50)], "empfang", WG.VIDEOSTREAM)
        self.assertEqual(self.zeilen_db(), 0)                       # die Wiedergabe wartet nie auf die Datenbank
        self.assertEqual(WG.schreiben(), 50)
        self.assertEqual((self.zeilen_db(), WG._puffer), (50, []))

    def test_aus_nimmt_nichts(self):
        self.assertEqual(WG.aufnehmen([eintrag()], "empfang", "x", an=False), 0)
        self.assertEqual(WG._puffer, [])

    def test_puffer_begrenzt(self):
        alt = WG.PUFFER_HOECHSTENS
        WG.PUFFER_HOECHSTENS = 10
        try:
            self.assertEqual(WG.aufnehmen([eintrag() for _ in range(15)], "empfang", "x"), 10)
        finally:
            WG.PUFFER_HOECHSTENS = alt

    def test_wege_setzen_kanal_und_geraet(self):
        """Render-Kette (127.0.0.1): Kanal aus der Meldung, Gerät „Videostream“; unbekannter Kanal: nichts."""
        q = open(os.path.join(os.path.dirname(HB.__file__), "http_basis.py"), encoding="utf-8").read()
        self.assertIn('WG.aufnehmen(d.get("eintraege"), t["id"], WG.VIDEOSTREAM, wg["an"], wg["tage"], sofort=True)', q)
        self.assertIn('if not self.zugelassen("seite"):', q)                               # nie über die Verwaltung (Review 0.84)
        w = open(os.path.join(os.path.dirname(HB.__file__), "webhook.py"), encoding="utf-8").read()
        self.assertIn('t["id"], g["id"], wg["an"], wg["tage"],', w)                       # Browser-Gerät: Gerät aus dem Schlüssel
        self.assertIn('g.get("tv") or "", g["id"], wg["an"], wg["tage"],', w)             # Player: aus der signierten Anfrage


class SofortNurBeiErfolg(Grund):
    """Audit D6: „sofort“ bestätigte auch, wenn die Datenbank nicht schrieb (z. B. Platte voll) – das Gerät löschte
    seine Kopie, die Einträge lagen nur noch im Arbeitsspeicher. Jetzt: wie gebremst (None) – das Gerät behält alles."""
    def test_schreibfehler_nicht_bestaetigt(self):
        alt = DB.wiedergabe_schreiben
        DB.wiedergabe_schreiben = lambda zeilen: (_ for _ in ()).throw(DB.Fehler("voll"))
        try:
            self.assertIsNone(WG.aufnehmen([eintrag(), eintrag()], "empfang", "0123abcd", sofort=True))
        finally:
            DB.wiedergabe_schreiben = alt
        self.assertEqual(WG._puffer, [])                       # nicht doppelt: das Gerät schickt sie später noch einmal
        self.assertEqual(WG.aufnehmen([eintrag(), eintrag()], "empfang", "0123abcd", sofort=True), 2)   # nicht gebremst
        self.assertEqual(WG._puffer, [])


class Review084(Grund):
    """Funde der unabhängigen Prüfung vor dem Release 0.84 – je ein Test, der vorher fehlschlug."""

    def test_bremse_je_geraet(self):
        self.assertEqual(WG.aufnehmen([eintrag() for _ in range(500)], "warte1", "0123abcd"), 200)   # höchstens 200 je Meldung
        self.assertIsNone(WG.aufnehmen([eintrag()], "warte1", "0123abcd"))           # über 200 je Minute: nichts, später
        self.assertEqual(WG.aufnehmen([eintrag()], "warte1", "0123abce"), 1)           # anderes Gerät nicht betroffen
        self.assertEqual(len(WG._puffer), 201)

    def test_nicht_aelter_als_aufbewahrung(self):
        alt = eintrag(s=time.time() - 10 * 86400)
        self.assertEqual(WG.aufnehmen([alt], "warte1", "a", tage=5), 0)
        self.assertEqual(WG.aufnehmen([alt], "warte1", "b", tage=90), 1)

    def test_kanal_zur_zeit_der_wiedergabe(self):
        WG.aufnehmen([dict(eintrag(), k="warte2")], "empfang", "g", kanaele=set(KANAELE))   # Gerät hatte „empfang“
        WG._puffer.clear()
        WG.aufnehmen([dict(eintrag(), k="empfang"), dict(eintrag(), k="gibtsnicht"), eintrag()], "warte1", "g", kanaele=set(KANAELE))
        self.assertEqual([z[1] for z in WG._puffer], ["empfang", "warte1", "warte1"])

    def test_kein_fremder_kanal(self):
        """Nachprüfung 0.84: ein Gerät kann keinem Kanal etwas zuschreiben, den es nie hatte."""
        WG.aufnehmen([dict(eintrag(), k="warte2")], "warte1", "g", kanaele=set(KANAELE))
        self.assertEqual([z[1] for z in WG._puffer], ["warte1"])

    def test_csv_ohne_formeln_neueste_zeilen(self):
        import api_wiedergabe as AW, api_system
        jetzt = time.time()
        WG.aufnehmen([dict(eintrag(d="einspieler:abcd", a="einspieler", s=jetzt - 50), n="=HYPERLINK(\"x\")"),
                      dict(eintrag(s=jetzt - 3000), n="alt")] + [eintrag(s=jetzt - 100 - i) for i in range(3)], "warte1", "g")
        alt = AW.CSV_HOECHSTENS
        AW.CSV_HOECHSTENS = 3
        try:
            r = dienst().post_wiedergabe_csv("", {})
        finally:
            AW.CSV_HOECHSTENS = alt
        roh = api_system.ABLAGE[r["id"]][3].decode()
        self.assertEqual((r["zeilen"], r["gekuerzt"]), (3, True))
        self.assertIn("'=HYPERLINK", roh)
        self.assertNotIn(";=HYPERLINK", roh)
        self.assertNotIn(';"=HYPERLINK', roh)
        self.assertNotIn(";alt;", roh)                                          # die ältesten fallen weg, nicht die neuesten
        self.assertEqual(AW.csv_wert("-1"), "'-1")
        self.assertEqual(AW.csv_wert("Sommer"), "Sommer")


    def test_viele_dateien_nicht_gekuerzt(self):
        """Nachprüfung 0.84: mehr Dateien als in eine Abfrage passen – in Teilen abgefragt, nichts fehlt (Tabelle und CSV)."""
        jetzt = int(time.time())
        DB.wiedergabe_schreiben([(jetzt - i, "warte1", "g", f"{i:016x}", "n", "playlist", 8.0, 1) for i in range(1, 8)]
                                + [(jetzt - 1, "warte1", "g", f"{1:016x}", "n", "playlist", 8.0, 1)])
        alt = DB.WG_IN_HOECHSTENS
        DB.WG_IN_HOECHSTENS = 3
        try:
            alle = [f"{i:016x}" for i in range(1, 8)]
            s = DB.wiedergabe_summen(0, jetzt + 1, dateien=alle)
            self.assertEqual(len(s), 7)
            self.assertEqual((s[0][0], s[0][3]), (f"{1:016x}", 2))                    # meistgespielt zuerst, über Teile hinweg
            z = DB.wiedergabe_zeilen(0, jetzt + 1, dateien=alle, hoechstens=5)
            self.assertEqual(len(z), 5)
            zeiten = [x[DB.WG_SPALTEN.index("zeit")] for x in z]
            self.assertEqual(zeiten, sorted(zeiten))
            self.assertEqual(min(zeiten), jetzt - 4)                                  # die neuesten fünf
        finally:
            DB.WG_IN_HOECHSTENS = alt

    def test_csv_hinweis_eigenes_feld(self):
        s = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cockpit", "signagecast", "wiedergabe.js"), encoding="utf-8").read()
        self.assertIn('$("#wgCsvHinweis").innerHTML = r.gekuerzt', s)                # überschreibt nie „ausgeschaltet“ in #wgAus

    def test_filter_falscher_typ(self):
        from meldung import Meldung
        for d in ({"datei": [1]}, {"kanal": {"a": 1}}, {"von": 5}):
            with self.assertRaises(Meldung) as f:
                dienst().post_wiedergabe_csv("", d)
            self.assertEqual(f.exception.code, "wg_filter", d)

    def test_sicherung_kopiert_berichte_nicht(self):
        DB.wiedergabe_schreiben([(int(time.time()), "warte1", "g", H1, "x" * 80, "playlist", 8.0, 1)] * 20000)
        roh = DB.sicherung_bytes(True)
        self.assertLess(len(roh), 400_000)                                       # 20 000 Zeilen wären mehrere MB
        import sqlite3
        p = os.path.join(self.t.name, "k.db")
        open(p, "wb").write(roh)
        con = sqlite3.connect(p)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM wiedergabe").fetchone()[0], 0)
        self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], DB.VERSION)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM meta").fetchone()[0], DB._lesen("SELECT COUNT(*) FROM meta")[0][0])
        self.assertEqual(DB.aus_sicherung(roh)["playlists"], DB._liste_lesen("playlist"))

    def test_auswertung_haelt_niemanden_auf(self):
        """Eine lange Auswertung (eigene Leseverbindung) blockiert die übrigen Zugriffe nicht."""
        import threading
        DB.wiedergabe_schreiben([(int(time.time()) - i, KANAELE[i % 3], "g", f"{i % 300:016x}", "n", "playlist", 8.0, 1) for i in range(300000)])
        fertig = threading.Event()
        threading.Thread(target=lambda: ([DB.wiedergabe_summen(0, time.time() + 1) for _ in range(5)], fertig.set())).start()
        time.sleep(0.05)
        start = time.time()
        DB.konten_lesen(); DB.protokoll_lesen()
        self.assertLess(time.time() - start, 0.2)
        fertig.wait(30)

    def test_loeschen_in_stuecken(self):
        DB.wiedergabe_schreiben([(int(time.time()) - 100 * 86400, "warte1", "g", H1, "n", "playlist", 8.0, 1)] * 25000)
        self.assertEqual(DB.wiedergabe_loeschen_vor(time.time() - 90 * 86400, stueck=10000), 25000)
        self.assertEqual(self.zeilen_db(), 0)

    def test_geraete_sofort_und_beim_beenden(self):
        """Release-Test 0.84 (Emulator): Server-Neustart kurz nach einer Lieferung verlor die Berichte – Geräte hatten ihre
        Kopie schon gelöscht. Jetzt: Geräte-Meldungen sofort in die Datenbank, der Rest beim Beenden."""
        self.assertEqual(WG.aufnehmen([eintrag()], "warte1", "g1", sofort=True), 1)
        self.assertEqual((len(WG._puffer), self.zeilen_db()), (0, 1))                  # schon in der Datenbank
        WG.aufnehmen([eintrag()], "warte1", "g2")
        self.assertEqual((len(WG._puffer), self.zeilen_db()), (1, 1))                  # ohne sofort: gebündelt im Puffer
        app = os.path.dirname(HB.__file__)
        w = open(os.path.join(app, "webhook.py"), encoding="utf-8").read()
        self.assertEqual(w.count('{x["id"] for x in einst()["fernseher"]}, sofort=True)'), 2)   # Browser-Gerät und Player
        d = open(os.path.join(app, "dienst.py"), encoding="utf-8").read()
        beenden = d[d.index("def beenden("):d.index("os._exit(0)", d.index("def beenden("))]
        self.assertIn("WG.schreiben()", beenden)

    def test_gleichzeitig_schreiben_ohne_doppelte_und_verlust(self):
        """Nachprüfung 0.84: viele Geräte melden gleichzeitig (sofort) und die Schleife schreibt – jede Zeile genau einmal."""
        import threading
        alt = DB.wiedergabe_schreiben

        def langsam(z):                                      # das Fenster zwischen Kopieren und Löschen weit öffnen
            time.sleep(0.02)
            alt(z)
        DB.wiedergabe_schreiben = langsam
        vorher = WG.zustand["geschrieben"]
        try:
            def geraet(i):
                for j in range(5):
                    WG.aufnehmen([eintrag(s=time.time() - i * 10 - j)], "warte1", f"g{i}", sofort=True)
            th = [threading.Thread(target=geraet, args=(i,)) for i in range(20)] + [threading.Thread(target=WG.schreiben) for _ in range(5)]
            [t.start() for t in th]
            [t.join(30) for t in th]
            WG.schreiben()
        finally:
            DB.wiedergabe_schreiben = alt
        self.assertEqual((self.zeilen_db(), len(WG._puffer)), (100, 0))
        self.assertEqual(WG.zustand["geschrieben"] - vorher, 100)                       # Zählung stimmt auch

    def test_seite_sendet_einzeln_und_voll_nur_am_ende(self):
        s = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "www", "seite.js"), encoding="utf-8").read()
        self.assertIn("if (!liste.length || sendet) return;", s)
        self.assertIn("signal: frist(30000)", s)                             # 30 s Zeitlimit, auch ohne AbortController (Sprint 7)
        self.assertIn("x.soll ? t >= x.soll - 1.5 : false", s)                  # unterbrochen ohne Solldauer: nicht vollständig
        self.assertIn('/\\/pdf\\//.test(a.f.u)', s)                              # nur PDF-Seiten setzen fort
        self.assertIn("k: TV,", s)


class Auswertung(Grund):
    def setUp(self):
        super().setUp()
        jetzt = time.time()
        WG.aufnehmen([eintrag(H1, s=jetzt - 100), eintrag(H1, s=jetzt - 200, v=False, t=3), eintrag(H2, a="video", s=jetzt - 300, t=20)],
                     "warte1", "0123abcd")
        WG.aufnehmen([eintrag(H1, s=jetzt - 400), eintrag(H3, s=jetzt - 40 * 86400 + 600)], "empfang", WG.VIDEOSTREAM)
        WG.aufnehmen([eintrag(H2, a="video", s=jetzt - 10 * 86400)], "warte2", "0123abce")

    def summen(self, **q):
        h = dienst()
        h.get_wiedergabe("/api/wiedergabe", {k: [v] for k, v in q.items()})
        return h.antworten[-1][1]

    def test_summen_je_datei(self):
        d = self.summen()
        self.assertEqual([(x["datei"], x["anzahl"], x["vollstaendig"]) for x in d["summen"]], [(H1, 3, 2), (H2, 2, 2)])
        self.assertEqual(next(x for x in d["summen"] if x["datei"] == H1)["name"], "Sommerangebot")   # Name aus der Mediathek
        self.assertEqual(next(x for x in d["summen"] if x["datei"] == H2)["dauer_s"], 28.0)

    def test_filter(self):
        g = GR.speichern("", "Wartezimmer", ["warte1", "warte2"], list(KANAELE))
        heute = time.strftime("%Y-%m-%d")
        vor5 = time.strftime("%Y-%m-%d", time.localtime(time.time() - 5 * 86400))
        self.assertEqual([x["anzahl"] for x in self.summen(kanal="empfang")["summen"]], [1])
        self.assertEqual({x["datei"]: x["anzahl"] for x in self.summen(gruppe=g["id"])["summen"]}, {H1: 2, H2: 2})
        self.assertEqual([x["datei"] for x in self.summen(schlagwort="info")["summen"]], [H2])
        self.assertEqual([x["datei"] for x in self.summen(datei="sommer")["summen"]], [H1])
        self.assertEqual([x["datei"] for x in self.summen(datei=H2)["summen"]], [H2])
        self.assertEqual([x["datei"] for x in self.summen(art="video")["summen"]], [H2])
        self.assertEqual({x["datei"]: x["anzahl"] for x in self.summen(von=vor5, bis=heute)["summen"]}, {H1: 3, H2: 1})
        self.assertEqual([x["datei"] for x in self.summen(von="2000-01-01", bis=heute)["summen"]][-1], H3)
        with self.assertRaises(Exception):
            self.summen(von="gestern")

    def test_csv_und_anzahl(self):
        r = dienst().post_wiedergabe_csv("", {"kanal": "warte1"})
        import api_system
        roh = api_system.ABLAGE[r["id"]][3].decode()
        zeilen = roh.strip().splitlines()
        self.assertEqual(zeilen[0], "start;kanal;geraet;datei;name;art;dauer_s;vollstaendig")
        self.assertEqual(len(zeilen), 4)
        self.assertIn(";Warte1;", zeilen[1])
        h = dienst()
        h.get_wiedergabe_datei("/api/wiedergabe/datei", {"h": [H1]})
        self.assertEqual(h.antworten[-1][1]["anzahl_30_tage"], 3)

    def test_aufbewahrung(self):
        WG.schreiben()
        self.assertEqual(WG.aufraeumen(30), 1)                        # nur der Eintrag älter als 30 Tage
        self.assertEqual(self.zeilen_db(), 5)

    def test_nicht_in_der_sicherung(self):
        WG.schreiben()
        import sqlite3
        p = os.path.join(self.t.name, "kopie.db")
        open(p, "wb").write(DB.sicherung_bytes(True))
        self.assertEqual(sqlite3.connect(p).execute("SELECT COUNT(*) FROM wiedergabe").fetchone()[0], 0)
        self.assertEqual(self.zeilen_db(), 6)

    def test_rechte(self):
        self.assertTrue(R.erlaubt("lesen", "GET", "/api/wiedergabe"))
        self.assertTrue(R.erlaubt("lesen", "POST", "/api/wiedergabe/csv", b"{}"))       # Export für jede Rolle
        self.assertFalse(R.erlaubt("inhalte", "POST", "/api/einstellungen", json.dumps({"wiedergabe": {"an": False}}).encode()))

    def test_api_und_mcp_nur_lesen(self):
        AT.schalten(True)
        token = AT.neu("Auswertung", "lesen")[1]
        alt = MCP.anfrage
        MCP.anfrage = lambda m, p, daten=None, roh=False: (lambda h: (h.get_wiedergabe(p.split("?")[0], __import__("urllib.parse").parse.parse_qs(p.partition("?")[2])),
                                                                          h.antworten[-1][1])[1])(dienst())
        try:
            s, d, _ = API.bearbeiten("GET", "/api/v1/wiedergabe?tv=warte1", {"Authorization": "Bearer " + token}, b"", True, "10.2.2.2")
            self.assertEqual(s, 200, d)
            self.assertEqual({x["file"]: x["plays"] for x in d["daten"]["files"]}, {H1: 2, H2: 1})
            self.assertFalse(MCP.WERKZEUGE["get_playback_report"][3])                     # liest nur
        finally:
            MCP.anfrage = alt


class Lasttest(Grund):
    def test_eine_million_unter_2_sekunden(self):
        jetzt = int(time.time())
        dateien = [f"{i:016x}" for i in range(400)]
        zeilen = [(jetzt - (i * 7) % (89 * 86400), KANAELE[i % 3], "0123abcd" if i % 2 else WG.VIDEOSTREAM, dateien[i % 400],
                   f"Datei {i % 400}", ("playlist", "video", "einspieler")[i % 3], 8.0, i % 5 != 0) for i in range(1_000_000)]
        for i in range(0, len(zeilen), 100_000):
            DB.wiedergabe_schreiben(zeilen[i:i + 100_000])
        for q in ({}, {"kanal": ["warte1"]}, {"von": [time.strftime("%Y-%m-%d", time.localtime(jetzt - 89 * 86400))]},
                  {"datei": ["Datei 7"]}, {"art": ["video"]}):
            h = dienst()
            start = time.time()
            h.get_wiedergabe("/api/wiedergabe", q)
            dauer = time.time() - start
            self.assertLess(dauer, 2.0, (q, dauer))
            self.assertGreater(h.antworten[-1][1]["anzahl"], 0, q)


class Agent(unittest.TestCase):
    """Agent 2.3: puffert die Berichte der Seite auf der Datenpartition (übersteht Neustart und Offline-Zeit) und liefert
    sie gebündelt nach; Gelieferte verschwinden, ein Fehler behält alles."""

    def setUp(self):
        self.A = agent()
        self.t = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.t.cleanup()

    def offline(self, gesendet, code=200):
        def anfrage(pfad, daten=None, roh=None, zeit=20):
            if code is None:
                raise OSError("Server weg")
            gesendet.append((pfad, daten))
            return code, b'{"ok": true}'
        o = self.A.Offline(types.SimpleNamespace(server=types.SimpleNamespace(anfrage=anfrage), kontakt=time.time(), soll={}))
        o.wurzel = self.t.name
        return o

    def test_puffern_und_nachliefern(self):
        # ab Agent 2.3 (seit 0.89 Agent 2.4 – Entscheidung des Nutzers 2026-12-05: „ab 2.3“ statt genau 2.3)
        self.assertGreaterEqual(tuple(int(x) for x in self.A.VERSION.split(".")), (2, 3))
        gesendet = []
        o = self.offline(gesendet, code=None)                        # Server weg
        for n in (200, 200, 100):                                      # die Seite schickt höchstens 200 je Meldung
            self.assertTrue(o.wg_aufnehmen(json.dumps({"eintraege": [eintrag() for _ in range(n)]}).encode()))
        o.wg_nachliefern()
        self.assertEqual(len(open(os.path.join(self.t.name, "wiedergabe.jsonl")).read().splitlines()), 500)   # nichts verloren
        o2 = self.offline(gesendet)                                    # Neustart des Agenten, Server wieder da
        o2.wg_nachliefern()
        self.assertEqual([(p, len(d["eintraege"])) for p, d in gesendet], [("/player/wiedergabe", 200)] * 2 + [("/player/wiedergabe", 100)])
        self.assertFalse(os.path.exists(os.path.join(self.t.name, "wiedergabe.jsonl")))

    def test_alter_server_behaelt_alles(self):
        gesendet = []
        o = self.offline(gesendet, code=404)
        o.wg_aufnehmen(json.dumps({"eintraege": [eintrag()]}).encode())
        o.wg_nachliefern()
        self.assertEqual(len(open(os.path.join(self.t.name, "wiedergabe.jsonl")).read().splitlines()), 1)

    def test_nur_ein_durchgang_und_genau_gezaehlt(self):
        gesendet = []
        o = self.offline(gesendet)
        o.wg_aufnehmen(json.dumps({"eintraege": [eintrag() for _ in range(3)]}).encode())
        o.wg_laeuft = True                                             # ein Durchgang läuft schon
        o.wg_nachliefern()
        self.assertEqual(gesendet, [])
        o.wg_laeuft = False
        with open(os.path.join(self.t.name, "wiedergabe.jsonl"), "a") as f:
            f.write('{"kaputt": ')                                    # Stromausfall mitten in einer Zeile
        o.wg_aufnehmen(json.dumps({"eintraege": [eintrag(d=H2)]}).encode())
        self.assertEqual(len(open(os.path.join(self.t.name, "wiedergabe.jsonl")).read().splitlines()), 5)   # neue Zeile heil
        o.wg_nachliefern()
        self.assertEqual([len(d["eintraege"]) for _, d in gesendet], [4])         # die kaputte fällt weg, die übrigen kommen an
        self.assertFalse(os.path.exists(os.path.join(self.t.name, "wiedergabe.jsonl")))

    def test_gebremst_haelt_an(self):
        gesendet = []

        def anfrage(pfad, daten=None, roh=None, zeit=20):
            gesendet.append(len(daten["eintraege"]))
            return 200, json.dumps({"ok": len(gesendet) < 2, "gebremst": len(gesendet) >= 2}).encode()
        o = self.A.Offline(types.SimpleNamespace(server=types.SimpleNamespace(anfrage=anfrage), kontakt=time.time(), soll={}))
        o.wurzel = self.t.name
        for _ in range(3):
            o.wg_aufnehmen(json.dumps({"eintraege": [eintrag() for _ in range(500)]}).encode())
        o.wg_nachliefern()
        self.assertEqual(gesendet, [200, 200])                                          # Teile zu 200 (Bremse des Servers)
        self.assertEqual(len(open(os.path.join(self.t.name, "wiedergabe.jsonl")).read().splitlines()), 400)    # nur der erste Teil raus

    def test_unicode_zeilentrenner(self):
        """Nachprüfung 0.84: U+2028 im Namen zerreißt keine Zeile."""
        gesendet = []
        o = self.offline(gesendet)
        o.wg_aufnehmen(json.dumps({"eintraege": [dict(eintrag(), n="Plakat\u2028Herbst\x85")]}).encode())
        o.wg_nachliefern()
        self.assertEqual([d["eintraege"][0]["n"] for _, d in gesendet], ["Plakat\u2028Herbst\x85"])

    def test_grenze_und_unsinn(self):
        o = self.offline([])
        o.WG_MAX = 100
        self.assertTrue(o.wg_aufnehmen(json.dumps({"eintraege": [eintrag() for _ in range(5)]}).encode()))
        self.assertFalse(o.wg_aufnehmen(json.dumps({"eintraege": [eintrag()]}).encode()))    # voll: die Seite behält ihre
        self.assertFalse(o.wg_aufnehmen(b"kein json"))
        o.wurzel = ""
        self.assertFalse(o.wg_aufnehmen(json.dumps({"eintraege": [eintrag()]}).encode()))    # ohne Datenpartition


class Seite(unittest.TestCase):
    """TV-Seite: meldet nur Playlist, Videofenster und Einspieler – nie in Vorschau oder Entwurf."""

    def test_nur_erlaubte_stellen(self):
        www = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "www")
        s, p = open(os.path.join(www, "seite.js"), encoding="utf-8").read(), open(os.path.join(www, "player.js"), encoding="utf-8").read()
        self.assertIn("const aktiv = !SCV && !VORSCHAU && !VORSCHAU_LAYOUT && !ENTWURF", s)
        import re
        moeglich = {"playlist", "video", "einspieler", "live", "youtube", "radio", "durchsage", "aufruf"}
        zeilen = [z for z in (s + p).splitlines() if "WG.start(" in z or "wgStart(" in z]
        arten = {w for z in zeilen for w in re.findall(r'"([a-z]+)"', z) if w in moeglich}
        self.assertEqual(arten, {"playlist", "video", "einspieler"})
        for nie in ("durchsage", "aufruf", "radio", "live"):
            self.assertNotIn(f'"{nie}", soll', s + p)


if __name__ == "__main__":
    unittest.main()
