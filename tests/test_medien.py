# Tests für SignageCast – Medien: Dateien und Mediathek, Speicher, Galerien, Speicherorte, Downloads (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import calendar, datetime, json, os, re, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # Test-Helfer dienst_ganz, oberflaeche (seit 0.72.2)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import einstellungen as E   # noqa: E402
import layouts as L         # noqa: E402
import meldung as M         # noqa: E402
import medien as MED        # noqa: E402
import quellen as Q         # noqa: E402
import sicherung as S       # noqa: E402
import streams as ST        # noqa: E402


class Medien(unittest.TestCase):
    def test_art_am_inhalt(self):
        self.assertEqual(MED.art_erkennen(b"\xff\xd8\xff\xe0" + b"0" * 12), ("bild", "jpg"))
        self.assertEqual(MED.art_erkennen(b"\x00\x00\x00\x20ftypisom" + b"0" * 4), ("video", "mp4"))
        with self.assertRaises(M.Meldung):
            MED.art_erkennen(b"#!/bin/sh\nrm -rf /")

    def test_hochladen_in_stuecken(self):
        h = MED.Hochladen(tempfile.mkdtemp())
        png = b"\x89PNG\r\n\x1a\n" + b"x" * 5000
        h.teil("abcd1234", 0, png[:2000])
        with self.assertRaises(M.Meldung):                    # Stück übersprungen
            h.teil("abcd1234", 2, png[2000:])
        h.teil("abcd1234", 0, png[:2000]); h.teil("abcd1234", 1, png[2000:])
        art, name, _ = h.fertig("abcd1234")
        self.assertEqual(art, "bild")
        self.assertRegex(name, r"^[0-9a-f]{16}\.png$")
        self.assertEqual(open(os.path.join(h.ordner, name), "rb").read(), png)


class Speicher045(unittest.TestCase):
    """Speicherwächter (seit 0.45): Reserve max(2 GB, 10 %), Stufen grün/gelb/rot, Uploads früh abgelehnt."""

    def _platte(self, gesamt_gb, frei_gb):
        import types
        from unittest import mock
        sv = types.SimpleNamespace(f_blocks=int(gesamt_gb * 1024), f_frsize=1024 ** 2, f_bavail=int(frei_gb * 1024))
        return mock.patch("os.statvfs", return_value=sv)

    def test_stufen_und_reserve(self):
        import speicher as SP
        with self._platte(100, 50):
            l = SP.lage("/x")
            self.assertEqual(l["reserve"], 10 * 1024 ** 3)            # 10 % von 100 GB
            self.assertEqual(l["stufe"], "gruen")
        with self._platte(10, 3):
            self.assertEqual(SP.lage("/x")["reserve"], 2 * 1024 ** 3)  # mindestens 2 GB
            self.assertEqual(SP.lage("/x")["stufe"], "gelb")
        with self._platte(10, 1.5):
            self.assertEqual(SP.lage("/x")["stufe"], "rot")

    def test_pruefen_lehnt_ab_bevor_die_reserve_angetastet_wird(self):
        import speicher as SP
        with self._platte(100, 12):
            SP.pruefen("/x", 1 * 1024 ** 3)                           # 12 - 1 = 11 GB > 10 GB Reserve
            with self.assertRaises(M.Meldung) as f:
                SP.pruefen("/x", 3 * 1024 ** 3)
            self.assertEqual(f.exception.code, "sp_voll")

    def test_hochladen_lehnt_angekuendigte_groesse_sofort_ab(self):
        import speicher as SP
        ordner = tempfile.mkdtemp()
        h = MED.Hochladen(ordner, platz=lambda n: SP.pruefen(ordner, n))
        with self._platte(100, 10.5):
            with self.assertRaises(M.Meldung) as f:
                h.teil("abcdefgh", 0, b"x" * 10, gesamt=900 * 1024 ** 2)
            self.assertEqual(f.exception.code, "sp_voll")
        self.assertEqual(os.listdir(ordner), [])                       # nichts angelegt
        with self.assertRaises(M.Meldung) as f:                         # Grenze je Datei (Galerie)
            h.teil("abcdefgh", 0, b"x" * 10, gesamt=60, max_bytes=50)
        self.assertEqual(f.exception.code, "gal_gross")

    def test_hochladen_bricht_ab_wenn_die_platte_sich_fuellt(self):
        import speicher as SP
        ordner = tempfile.mkdtemp()
        h = MED.Hochladen(ordner, platz=lambda n: SP.pruefen(ordner, n))
        with self._platte(100, 50):
            h.teil("abcdefgh", 0, b"x" * 10, gesamt=20)
        with self._platte(100, 10):
            with self.assertRaises(M.Meldung):
                h.teil("abcdefgh", 1, b"x" * 10)
        self.assertEqual(os.listdir(ordner), [])                       # Rest weg
        self.assertNotIn("abcdefgh", h.offen)


class Galerie045(unittest.TestCase):
    def test_art_erkennen(self):
        import galerie as GAL
        self.assertEqual(GAL.art_erkennen(b"\xff\xd8\xff\xe0" + b"0" * 12), "bild")
        self.assertEqual(GAL.art_erkennen(b"RIFF\x00\x00\x00\x00WEBPVP8 "), "bild")
        self.assertEqual(GAL.art_erkennen(b"%PDF-1.7\n" + b"0" * 7), "pdf")
        for kopf, code in ((b"\x00\x00\x00\x18ftypheic\x00\x00", "gal_heic"), (b"PK\x03\x04" + b"0" * 12, "gal_art")):
            with self.assertRaises(M.Meldung) as f:
                GAL.art_erkennen(kopf)
            self.assertEqual(f.exception.code, code)

    @unittest.skipUnless(__import__("shutil").which("ffmpeg"), "ffmpeg fehlt")
    def test_hochladen_verkleinern_teilen_loeschen(self):
        import subprocess
        import galerie as GAL
        tmp = tempfile.mkdtemp()
        gross, klein = os.path.join(tmp, "gross.jpg"), os.path.join(tmp, "klein.png")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=5000x3000", "-frames:v", "1", "-y", gross], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red@0.5:s=64x48,format=rgba", "-frames:v", "1", "-y", klein], check=True)
        g = GAL.Galerie(os.path.join(tmp, "galerie"))
        a = g.hinzufuegen("fam", gross, "Urlaub 2.jpg", 10 ** 9)
        b = g.hinzufuegen("fam", klein, "Logo 10.png", 10 ** 9)
        self.assertEqual((a["art"], a["datei"][-4:], b["datei"][-4:]), ("bild", ".jpg", ".png"))   # Transparenz bleibt PNG
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            os.path.join(g.dateien, a["datei"])], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "3600,2160")                # auf höchstens 3840 x 2160
        self.assertTrue(os.path.exists(os.path.join(g.dateien, a["id"] + ".k.jpg")))
        self.assertTrue(a["hd"] and not b["hd"])                       # Full-HD-Fassung nur für große Bilder
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0",
                            os.path.join(g.dateien, a["id"] + ".hd.jpg")], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "1800,1080")
        self.assertEqual(g.folien("fam")[0]["h"], f"galerie/{a['id']}.hd.jpg")
        self.assertEqual(g.hinzufuegen("fam", gross, "nochmal", 10 ** 9)["name"], "Urlaub 2.jpg")   # schon im Ordner
        g.hinzufuegen("arbeit", gross, "x", 10 ** 9)                   # zweiter Ordner, dieselbe Datei
        self.assertEqual([f["u"] for f in g.folien("fam")], [f"galerie/{a['datei']}", f"galerie/{b['datei']}"])
        g.ordnen("fam", [b["id"], a["id"]])
        self.assertEqual([e["id"] for e in g.liste("fam")], [b["id"], a["id"]])
        st = g.stand("fam")
        g.loeschen("fam", [a["id"]])
        self.assertNotEqual(g.stand("fam"), st)
        self.assertTrue(os.path.exists(os.path.join(g.dateien, a["datei"])))   # „arbeit“ nutzt sie noch
        g.aufraeumen({"fam"}, alter_s=0)                                 # Ordner „arbeit“ gelöscht
        self.assertFalse(os.path.exists(os.path.join(g.dateien, a["datei"])))
        self.assertTrue(os.path.exists(os.path.join(g.dateien, b["datei"])))
        with self.assertRaises(M.Meldung) as f:                          # Grenze der Galerie
            g.hinzufuegen("fam", gross, "x", g.belegt() + 10)
        self.assertEqual(f.exception.code, "gal_voll")
        self.assertEqual(sorted(os.listdir(g.dateien)), sorted([b["datei"], b["id"] + ".k.jpg"]))   # nichts liegen geblieben
        self.assertEqual(GAL.Galerie(os.path.join(tmp, "galerie")).liste("fam")[0]["name"], "Logo 10.png")   # gespeichert

    def test_einstellungen_und_layout(self):
        e = E.pruefen({"galerie": {"grenze_gb": 3, "ordner": [{"id": "fam", "name": "Familie " * 10}, {"id": "fam", "name": "doppelt"}]}})
        self.assertEqual(e["galerie"]["grenze_gb"], 3)
        self.assertEqual([o["id"] for o in e["galerie"]["ordner"]], ["fam"])
        self.assertLessEqual(len(e["galerie"]["ordner"][0]["name"]), 40)
        with self.assertRaises(E.Fehler):
            E.pruefen({"galerie": {"ordner": [{"id": "X/../"}]}})
        l = L.pruefe_layout({"id": "gal", "hintergrund": {"art": "galerie", "galerie": "fam", "galerie_s": 2},
                             "elemente": [{"id": "g", "typ": "galerie", "x": 0, "y": 0, "w": 48, "h": 27, "optionen": {"ordner": "fam"}}]})
        self.assertEqual(l["hintergrund"]["galerie_s"], 5)                # mindestens 5 s
        self.assertEqual(l["elemente"][0]["optionen"], {"ordner": "fam", "sekunden": 10, "anpassung": "einpassen", "rand": "schwarz",
                                                        "reihenfolge": "eigene", "uebergang": "blenden"})
        neu, hinweise = L.import_pruefen({"elemente": [{"typ": "galerie", "optionen": {"ordner": "urlaub"}}],
                                          "hintergrund": {"art": "galerie", "galerie": "urlaub"}}, ordner={"fam"})
        self.assertEqual((neu["elemente"][0]["optionen"]["ordner"], neu["hintergrund"]["galerie"]), ("", ""))
        self.assertEqual([h.code for h in hinweise], ["l_imp_galerie", "l_imp_galerie"])
        self.assertIn("### `galerie`", L.format_beschreibung())


class Speicherorte048(unittest.TestCase):
    """Seit 0.48: Speicherorte (Server-Ordner, WebDAV, SMB) für Dateidialoge, Abgleich und Sicherungsziel."""

    def setUp(self):
        import speicherorte as SO
        self.SO = SO
        self.wurzel = os.path.realpath(tempfile.mkdtemp())
        self.alt_wurzeln, SO.LOKAL_WURZELN = SO.LOKAL_WURZELN, (self.wurzel,)
        os.makedirs(os.path.join(self.wurzel, "nas", "bilder", "unter"))
        with open(os.path.join(self.wurzel, "nas", "bilder", "a.jpg"), "wb") as f:
            f.write(b"\xff\xd8\xff" + b"x" * 100)
        self.orte = SO.Speicherorte(os.path.join(tempfile.mkdtemp(), "speicherorte.json"))

    def tearDown(self):
        self.SO.LOKAL_WURZELN = self.alt_wurzeln

    def test_pfade(self):
        SO = self.SO
        self.assertEqual(SO.rel_pfad("/a//b/./c/"), "a/b/c")
        self.assertEqual(SO.rel_pfad("a\\b"), "a/b")
        self.assertEqual(SO.rel_pfad(None), "")
        for p in ("../x", "a/../../b", "a/\x00b", "a/\nb"):
            with self.assertRaises(M.Meldung, msg=p) as f:
                SO.rel_pfad(p)
            self.assertEqual(f.exception.code, "so_pfad")

    def test_speichern_maskiert_und_rechte(self):
        o = self.orte
        o.speichern([{"name": "Cloud", "art": "webdav", "adresse": "https://cloud.example.org/remote.php/dav/files/x/",
                      "benutzer": "x", "passwort": "geheim123"},
                     {"art": "lokal", "adresse": os.path.join(self.wurzel, "nas"), "benutzer": "egal", "passwort": "egal"}])
        self.assertEqual(oct(os.stat(o.pfad).st_mode & 0o777), "0o600")
        a = o.aussen()
        self.assertEqual(a[0]["passwort"], "••••")
        self.assertNotIn("geheim123", json.dumps(a))
        self.assertEqual((a[1]["benutzer"], a[1]["passwort"], a[1]["name"]), ("", "", "nas"))   # lokal ohne Zugangsdaten
        self.assertFalse(a[0]["schreiben"])                                                    # Standard: nur lesen
        o.speichern([dict(a[0], name="Neu"), a[1]])                                            # •••• = Passwort bleibt
        self.assertEqual(o.orte[0]["passwort"], "geheim123")
        self.assertEqual(self.SO.Speicherorte(o.pfad).orte[0]["name"], "Neu")                 # wieder einlesbar
        self.assertTrue(o.speichern([dict(a[0], adresse="http://nas.local/dav/")]) is None and o.aussen()[0]["unverschluesselt"])

    def test_ungueltige_adressen(self):
        for d, code in (({"art": "webdav", "adresse": "ftp://x/"}, "so_adresse"),
                        ({"art": "webdav", "adresse": "https://nutzer:pw@x/"}, "so_adresse"),
                        ({"art": "smb", "adresse": "smb://nas"}, "so_adresse_smb"),
                        ({"art": "lokal", "adresse": "/etc"}, "so_lokal"),
                        ({"art": "lokal", "adresse": os.path.join(self.wurzel, "nas", "..", "..")}, "so_lokal"),
                        ({"art": "nfs", "adresse": "x"}, "so_art"),
                        ({"art": "webdav", "adresse": "https://x/", "passwort": "a\nb"}, "so_zugang")):
            with self.assertRaises(M.Meldung, msg=str(d)) as f:
                self.orte.speichern([d])
            self.assertEqual(f.exception.code, code, d)
        self.orte.speichern([{"art": "smb", "adresse": "smb://nas/freigabe/ordner"}])
        self.assertEqual(self.orte.orte[0]["name"], "nas")

    def test_lokal_lesen_schreiben_und_kein_ausbruch(self):
        o, SO = self.orte, self.SO
        o.speichern([{"id": "nas", "art": "lokal", "adresse": os.path.join(self.wurzel, "nas")}])
        l = o.ordner("nas", "bilder")["eintraege"]
        self.assertEqual([(x["name"], x["ordner"]) for x in l], [("unter", True), ("a.jpg", False)])   # Ordner zuerst
        ziel = os.path.join(tempfile.mkdtemp(), "kopie")
        self.assertEqual(o.kopieren("nas", "bilder/a.jpg", ziel, 1000), 103)
        with self.assertRaises(M.Meldung) as f:
            o.kopieren("nas", "bilder/a.jpg", ziel, 50)
        self.assertEqual(f.exception.code, "so_gross")
        self.assertFalse(os.path.exists(ziel))                                                 # Rest gelöscht
        os.symlink("/etc", os.path.join(self.wurzel, "nas", "raus"))
        with self.assertRaises(M.Meldung) as f:
            o.ordner("nas", "raus")
        self.assertEqual(f.exception.code, "so_pfad")
        with self.assertRaises(M.Meldung) as f:
            o.ablegen("nas", "x.txt", ziel)
        self.assertEqual(f.exception.code, "so_nur_lesen")                                     # ohne Schreibrecht nie
        with self.assertRaises(M.Meldung) as f:
            o.ordner("nas", "fehlt")
        self.assertEqual(f.exception.code, "so_fehlt")
        self.assertFalse(o.zustand["nas"]["ok"])
        o.speichern([{"id": "nas", "art": "lokal", "adresse": os.path.join(self.wurzel, "nas"), "schreiben": True}])
        quelle = os.path.join(self.wurzel, "nas", "bilder", "a.jpg")
        o.ablegen("nas", "kopie.jpg", quelle)
        self.assertTrue(os.path.exists(os.path.join(self.wurzel, "nas", "kopie.jpg")))
        p = o.pruefen("nas")
        self.assertTrue(p["schreiben"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.wurzel, "nas"))), ["bilder", "kopie.jpg", "raus"])   # Testdatei wieder weg
        o.entfernen("nas", "kopie.jpg")
        self.assertTrue(o.zustand["nas"]["ok"])
        self.assertEqual(SO.Lokal({"adresse": os.path.join(self.wurzel, "nas")}).wurzel, os.path.join(self.wurzel, "nas"))

    def test_webdav(self):
        import base64, http.server, threading
        dateien = {"/dav/bilder/a b.jpg": b"\xff\xd8\xffBILD"}
        aufrufe = []

        class Dav(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _ok(self):
                aufrufe.append((self.command, self.path, self.headers.get("Authorization")))
                if self.path.startswith("/weg"):
                    self.send_response(301); self.send_header("Location", "http://example.org/"); self.end_headers(); return False
                if self.headers.get("Authorization") != "Basic " + base64.b64encode(b"nutzer:pw").decode():
                    self.send_response(401); self.end_headers(); return False
                return True

            def do_PROPFIND(self):
                if not self._ok():
                    return
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                x = ('<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">'
                     '<d:response><d:href>/dav/bilder/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>'
                     '<d:response><d:href>/dav/bilder/a%20b.jpg</d:href><d:propstat><d:prop><d:resourcetype/><d:getcontentlength>7</d:getcontentlength>'
                     '<d:getlastmodified>Wed, 11 Nov 2026 10:00:00 GMT</d:getlastmodified></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>'
                     '<d:response><d:href>/dav/bilder/Urlaub/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>'
                     '</d:multistatus>').encode()
                self.send_response(207); self.send_header("Content-Length", str(len(x))); self.end_headers(); self.wfile.write(x)

            def do_GET(self):
                if not self._ok():
                    return
                import urllib.parse
                b = dateien.get(urllib.parse.unquote(self.path))
                if b is None:
                    self.send_response(404); self.end_headers(); return
                self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

            def do_PUT(self):
                if self._ok():
                    import urllib.parse
                    dateien[urllib.parse.unquote(self.path)] = self.rfile.read(int(self.headers["Content-Length"]))
                    self.send_response(201); self.end_headers()

        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Dav)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            basis = f"http://127.0.0.1:{s.server_address[1]}"
            o = self.orte
            o.speichern([{"id": "dav", "art": "webdav", "adresse": basis + "/dav", "benutzer": "nutzer", "passwort": "pw", "schreiben": True},
                         {"id": "falsch", "art": "webdav", "adresse": basis + "/dav", "benutzer": "nutzer", "passwort": "nein"},
                         {"id": "weg", "art": "webdav", "adresse": basis + "/weg"}])
            l = o.ordner("dav", "bilder")["eintraege"]
            self.assertEqual([(x["name"], x["ordner"], x["groesse"]) for x in l], [("Urlaub", True, 0), ("a b.jpg", False, 7)])
            self.assertEqual(l[1]["zeit"], 1794391200)
            ziel = os.path.join(tempfile.mkdtemp(), "x")
            self.assertEqual(o.kopieren("dav", "bilder/a b.jpg", ziel, 100), 7)
            self.assertEqual(o.info("dav", "bilder/a b.jpg")["groesse"], 7)
            o.ablegen("dav", "sich/auto.zip", ziel)
            self.assertEqual(dateien["/dav/sich/auto.zip"], b"\xff\xd8\xffBILD")
            for oid, code in (("falsch", "so_anmeldung"), ("weg", "so_umleitung")):
                with self.assertRaises(M.Meldung) as f:
                    o.ordner(oid, "")
                self.assertEqual(f.exception.code, code)
            self.assertNotIn("example.org", json.dumps(aufrufe))                               # Umleitung nie gefolgt
        finally:
            s.shutdown()

    def test_einstellungen_quellen_todo(self):
        import todo as TD
        self.assertEqual(TD.art("speicherort:ab12"), "warn")
        s = E.pruefen({"galerie": {"ordner": [{"id": "fam", "name": "Familie",
                                                                    "quelle": {"ort": "nas", "pfad": "/bilder/2026/", "intervall_min": 30}}]},
                                           "sicherung": {"ziel": {"ort": "nas", "pfad": "sicherungen"}}})
        self.assertEqual(s["galerie"]["ordner"][0]["quelle"], {"ort": "nas", "pfad": "bilder/2026", "loeschen": True, "unterordner": False,
                                                              "intervall_min": 30})
        self.assertEqual(s["sicherung"]["ziel"], {"ort": "nas", "pfad": "sicherungen"})
        with self.assertRaises(M.Meldung):
            E.pruefen({"galerie": {"ordner": [{"id": "fam", "quelle": {"ort": "nas", "pfad": "../x"}}]}})
        q = Q.pruefen([{"id": "abfuhr", "art": "csv", "herkunft": "speicherort", "speicherort": {"ort": "nas", "pfad": "/listen/abfuhr.csv"},
                        "csv": {"felder": [{"name": "Datum", "spalte": 0}]}}])[0]
        self.assertEqual((q["herkunft"], q["speicherort"], q["url"]), ("speicherort", {"ort": "nas", "pfad": "listen/abfuhr.csv"}, ""))
        with self.assertRaises(Q.Fehler):
            Q.pruefen([{"id": "x", "art": "bild", "herkunft": "speicherort", "speicherort": {"ort": "nas", "pfad": "a.png"}}])

    @unittest.skipUnless(__import__("shutil").which("ffmpeg"), "ffmpeg fehlt")
    def test_galerie_abgleich(self):
        import subprocess
        from dienst_ganz import D   # setzt ersetzte Namen in allen Teilen des Datendienstes
        nas = os.path.join(self.wurzel, "nas", "fotos")
        os.makedirs(nas)
        for n, farbe in (("1.jpg", "red"), ("2.jpg", "blue")):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c={farbe}:s=64x48", "-frames:v", "1", "-y", os.path.join(nas, n)], check=True)
        alt_orte, D.ORTE = D.ORTE, self.orte
        try:
            self.orte.speichern([{"id": "nas", "art": "lokal", "adresse": os.path.join(self.wurzel, "nas")}])
            o = {"id": "abgl", "name": "Abgleich", "quelle": {"ort": "nas", "pfad": "fotos", "loeschen": True, "unterordner": False, "intervall_min": 15}}
            D.galerie_abgleichen(o)
            st = D.abgleich_status("abgl")
            self.assertEqual((st["neu"], st["weg"], st["anzahl"], st["fehler_m"]), (2, 0, 2, None))
            self.assertEqual([e["name"] for e in D.GALERIE.liste("abgl")], ["1.jpg", "2.jpg"])
            D.galerie_abgleichen(o)                                                            # nichts geändert
            self.assertEqual(D.abgleich_status("abgl")["neu"], 0)
            os.remove(os.path.join(nas, "1.jpg"))
            with open(os.path.join(nas, "kaputt.jpg"), "wb") as f:
                f.write(b"\xff\xd8\xffkein Bild")
            D.galerie_abgleichen(o)
            st = D.abgleich_status("abgl")
            self.assertEqual((st["weg"], st["unbrauchbar"]), (1, 1))
            self.assertEqual([e["name"] for e in D.GALERIE.liste("abgl")], ["2.jpg"])
            D.galerie_abgleichen(o)                                                            # Unbrauchbares nicht jedes Mal neu
            self.assertEqual(D.abgleich_status("abgl")["neu"], 0)
            os.rename(os.path.join(self.wurzel, "nas"), os.path.join(self.wurzel, "nas-weg"))  # Speicherort weg: nichts löschen
            D.galerie_abgleichen(o)
            st = D.abgleich_status("abgl")
            self.assertEqual(st["fehler_m"]["code"], "so_fehlt")
            self.assertEqual(len(D.GALERIE.liste("abgl")), 1)
        finally:
            D.ORTE = alt_orte
            D.GALERIE.loeschen("abgl", [e["id"] for e in D.GALERIE.liste("abgl")])


class Mediathek072(unittest.TestCase):
    """Seit 0.72: Katalog über der Prüfsumme, Gültigkeit an der Datei, Videoumwandlung."""

    def test_pruefen_tags_und_zeitraum(self):
        e = E.pruefen({"mediathek": {"umwandeln": False, "dateien": {
            "0123456789abcdef": {"name": " Aktion\x01 ", "tags": "#Angebote, team; TEAM, ungültig!", "ab": "2026-12-01", "bis": "2026-12-24 18:00"},
            "fedcba9876543210": {"tags": []},               # leer -> nicht gespeichert
            "kein-hash": {"name": "x"}}}})
        m = e["mediathek"]
        self.assertFalse(m["umwandeln"])
        self.assertEqual(list(m["dateien"]), ["0123456789abcdef"])
        self.assertEqual(m["dateien"]["0123456789abcdef"], {"name": "Aktion", "tags": ["angebote", "team"], "ab": "2026-12-01", "bis": "2026-12-24T18:00"})
        self.assertTrue(E.pruefen({})["mediathek"]["umwandeln"])          # Standard: an
        with self.assertRaises(M.Meldung) as f:
            E.pruefen({"mediathek": {"dateien": {"0123456789abcdef": {"ab": "2026-12-05", "bis": "2026-12-01"}}}})
        self.assertEqual(f.exception.code, "mt_zeitraum")

    def test_gueltig_und_status(self):
        import mediathek as MT
        meta = {"0123456789abcdef": {"ab": "2026-12-01", "bis": "2026-12-10"}}
        h = "0123456789abcdef"
        self.assertFalse(MT.gueltig(meta, h, "2026-11-30T23:59"))
        self.assertTrue(MT.gueltig(meta, h, "2026-12-01T00:00"))
        self.assertTrue(MT.gueltig(meta, h, "2026-12-10T23:59"))         # reines Datum gilt bis Tagesende
        self.assertFalse(MT.gueltig(meta, h, "2026-12-11T00:00"))
        self.assertTrue(MT.gueltig(meta, "ffffffffffffffff", "2030-01-01T00:00"))   # ohne Eintrag: immer
        self.assertEqual(MT.status(meta[h], "2026-11-30T10:00"), ("ab", "2026-12-01"))
        self.assertEqual(MT.status(meta[h], "2026-12-02T10:00"), ("laeuft", ""))
        self.assertEqual(MT.status(meta[h], "2026-12-08T10:00"), ("bald", "2026-12-10"))
        self.assertEqual(MT.status(meta[h], "2026-12-11T00:00"), ("abgelaufen", "2026-12-10"))
        self.assertEqual(MT.status({}, "2026-12-11T00:00"), ("laeuft", ""))

    def test_braucht_umwandlung(self):
        import mediathek as MT
        i = lambda codec, b=1920, h=1080, marke="isom": {"codec": codec, "breite": b, "hoehe": h, "marke": marke}
        self.assertFalse(MT.braucht_umwandlung(i("h264"), "mp4"))
        self.assertFalse(MT.braucht_umwandlung(i("h264", 1080, 1920), "mp4"))     # Hochkant Full HD
        self.assertFalse(MT.braucht_umwandlung(i("vp9"), "webm"))
        self.assertTrue(MT.braucht_umwandlung(i("hevc"), "mp4"))
        self.assertTrue(MT.braucht_umwandlung(i("h264", marke="qt"), "mp4"))     # QuickTime-Hülle
        self.assertTrue(MT.braucht_umwandlung(i("h264"), "webm"))                # H.264 in MKV
        self.assertTrue(MT.braucht_umwandlung(i("mpeg4"), "avi"))
        self.assertTrue(MT.braucht_umwandlung(i("h264", 3840, 2160), "mp4"))     # 4K: Pi dekodiert H.264 nur bis Full HD

    def test_art_erkennen_mov_avi(self):
        self.assertEqual(MED.art_erkennen(b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00"), ("video", "mov"))
        self.assertEqual(MED.art_erkennen(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00"), ("video", "mp4"))
        self.assertEqual(MED.art_erkennen(b"RIFF\x10\x00\x00\x00AVI LIST"), ("video", "avi"))

    def test_galerie_filter_und_verknuepfen(self):
        import galerie as GAL
        tmp = tempfile.mkdtemp()
        g = GAL.Galerie(os.path.join(tmp, "galerie"))
        e1 = {"id": "1111111111111111", "name": "A", "art": "bild", "datei": "1111111111111111.jpg", "seiten": 1, "zeit": 1, "bytes": 5, "hd": False}
        e2 = dict(e1, id="2222222222222222", name="B", datei="2222222222222222.jpg")
        g.daten = {"fam": [e1, e2]}
        st = g.stand("fam")
        ok = lambda h: h != e2["id"]
        self.assertEqual([f["n"] for f in g.folien("fam", ok)], ["A"])
        self.assertNotEqual(g.stand("fam", ok), st)                         # Ablauf ändert den Stand -> TV lädt neu
        self.assertEqual(g.verknuepfen("arbeit", e2["id"])["name"], "B")     # Datei liegt nur einmal da
        self.assertEqual(sorted(g.eintraege_von(e2["id"])), ["arbeit", "fam"])
        self.assertIsNone(g.verknuepfen("arbeit", "3333333333333333"))
        self.assertEqual(len(g.liste("arbeit")), 1)
        g.verknuepfen("arbeit", e2["id"])                                    # doppelt -> kein zweiter Eintrag
        self.assertEqual(len(g.liste("arbeit")), 1)

    @unittest.skipUnless(__import__("shutil").which("ffmpeg"), "ffmpeg fehlt")
    def test_umwandeln_hevc(self):
        import subprocess, mediathek as MT
        tmp = tempfile.mkdtemp()
        fertig = []
        u = MT.Umwandler(tmp, lambda a, p: fertig.append(MT.video_info(p)))   # zuerst: räumt beim Start alte .roh-* weg
        roh = os.path.join(tmp, ".roh-test.mov")
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=2560x1440:rate=25", "-t", "2", "-c:v", "libx265",
                            "-x265-params", "log-level=none", "-tag:v", "hvc1", "-y", roh], capture_output=True)
        if r.returncode:
            self.skipTest("ffmpeg ohne libx265")
        i = MT.video_info(roh)
        self.assertEqual((i["codec"], i["marke"]), ("hevc", "qt"))
        u.anstellen({"id": "t1", "name": "Test", "roh": roh, "dauer": i["dauer"]})
        grenze = time.time() + 120
        while not fertig and time.time() < grenze:
            time.sleep(0.2)
        self.assertTrue(fertig, u.liste())
        self.assertEqual((fertig[0]["codec"], fertig[0]["breite"], fertig[0]["hoehe"]), ("h264", 1920, 1080))
        self.assertFalse(os.path.exists(roh))                               # Original weg
        self.assertEqual(u.liste(), [])


class Download0401(unittest.TestCase):
    """Seit 0.40.1: Downloads der Verwaltung als echte Dateien vom Datendienst (Safari lädt in Cockpit keine blob:-Dateien)."""

    def setUp(self):
        from dienst_ganz import D   # setzt ersetzte Namen in allen Teilen des Datendienstes
        import kizugang, threading
        self.D = D
        self.ordner = tempfile.mkdtemp()
        self.alt = (D.KI, D.TLS_ORDNER, D.PultServer.tls, D.SICHERUNGEN)
        D.KI = kizugang.Zugaenge(os.path.join(self.ordner, "ki.json"))
        D.TLS_ORDNER = os.path.join(self.ordner, "tls")
        D.SICHERUNGEN = os.path.join(self.ordner, "sicherungen")
        D.KI_DATEIEN.clear(); D.ABLAGE.clear()
        self.srv = D.Server(("127.0.0.1", 0), D.Bearbeiter)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.basis = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        import shutil
        self.srv.shutdown(); self.srv.server_close()
        D = self.D
        D.KI, D.TLS_ORDNER, D.PultServer.tls, D.SICHERUNGEN = self.alt
        D.KI_DATEIEN.clear(); D.ABLAGE.clear()
        shutil.rmtree(self.ordner, ignore_errors=True)

    def holen(self, pfad, daten=None, kopf=True):
        import urllib.request, urllib.error
        r = urllib.request.Request(self.basis + pfad, data=json.dumps(daten).encode() if daten is not None else None,
                                   headers={"X-SignageCast": "1", "Content-Type": "application/json"} if kopf else {})
        try:
            with urllib.request.urlopen(r, timeout=10) as a:
                return a.status, a.headers, a.read()
        except urllib.error.HTTPError as f:
            return f.code, f.headers, f.read()

    def test_ablage_einmal(self):
        st, _, roh = self.holen("/api/ablage", {"name": "signagecast-layout-Lobby.json", "typ": "application/json", "inhalt": '{"ä": 1}'})
        aid = json.loads(roh)["id"]
        st, k, roh = self.holen("/api/ablage?id=" + aid, kopf=False)
        self.assertEqual(st, 403)                                         # nur mit dem Kopf der Verwaltung
        st, k, roh = self.holen("/api/ablage?id=" + aid)
        self.assertEqual((st, roh.decode()), (200, '{"ä": 1}'))
        self.assertEqual(k["Content-Disposition"], 'attachment; filename="signagecast-layout-Lobby.json"')
        self.assertEqual(self.holen("/api/ablage?id=" + aid)[0], 404)    # nur einmal
        for falsch in ({"name": "../x.json", "typ": "application/json", "inhalt": "x"},
                       {"name": 'a".json', "typ": "application/json", "inhalt": "x"},
                       {"name": "x.html", "typ": "text/html", "inhalt": "<script>"}):
            self.assertFalse(json.loads(self.holen("/api/ablage", falsch)[2])["ok"])
        for i in range(5):
            self.holen("/api/ablage", {"name": f"a{i}.md", "typ": "text/markdown", "inhalt": "x"})
        self.assertLessEqual(len(self.D.ABLAGE), self.D.ABLAGE_MAX)

    def test_ki_datei(self):
        import ssl, zipfile, io
        D = self.D
        if not D.tls_zertifikat():
            self.skipTest("openssl fehlt")
        D.PultServer.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        a = json.loads(self.holen("/api/ki/neu", {"name": "Mac Book", "art": "desktop", "recht": "aendern", "adresse": "signagecast.local"})[2])
        self.assertTrue(a["ok"])
        self.assertEqual(a["datei"], "signagecast-mac-book.mcpb")
        st, k, roh = self.holen("/api/ki/datei?id=" + a["id"])
        self.assertEqual(st, 200)
        self.assertEqual(k["Content-Type"], "application/octet-stream")
        self.assertIn('filename="signagecast-mac-book.mcpb"', k["Content-Disposition"])
        z = zipfile.ZipFile(io.BytesIO(roh))
        self.assertEqual(json.loads(z.read("server/verbindung.json"))["id"], a["id"])
        self.assertEqual(self.holen("/api/ki/datei?id=" + a["id"])[0], 200)          # „nochmal herunterladen“
        D.KI_DATEIEN[a["id"]] = (time.time() - 1,) + D.KI_DATEIEN[a["id"]][1:]       # abgelaufen
        self.assertEqual(self.holen("/api/ki/datei?id=" + a["id"])[0], 404)
        b = json.loads(self.holen("/api/ki/neu", {"name": "Zwei", "art": "desktop", "recht": "lesen", "adresse": "signagecast.local"})[2])
        self.holen("/api/ki/entfernen", {"id": b["id"]})
        self.assertEqual(self.holen("/api/ki/datei?id=" + b["id"])[0], 404)          # entfernt = weg
        c = json.loads(self.holen("/api/ki/neu", {"name": "Drei", "art": "code", "recht": "lesen", "adresse": "signagecast.local"})[2])
        self.assertNotIn("datei", c)
        self.assertNotIn(c["id"], D.KI_DATEIEN)

    def test_sicherung_und_docker(self):
        import verwaltung as V
        os.makedirs(self.D.SICHERUNGEN)
        with open(os.path.join(self.D.SICHERUNGEN, "manuell-2026-01-02_0304.zip"), "wb") as f:
            f.write(b"PK\x05\x06" + b"\0" * 18)
        st, k, roh = self.holen("/api/sicherung/datei?name=manuell-2026-01-02_0304.zip")
        self.assertEqual((st, len(roh)), (200, 22))
        self.assertEqual(k["Content-Disposition"], 'attachment; filename="signagecast-manuell-2026-01-02_0304.zip"')
        self.assertEqual(set(V.LADEN.values()), {"/api/player/image", "/api/ki/datei", "/api/sicherung/datei", "/api/ablage"})
        def lesen(f):
            with open(os.path.join(os.path.dirname(__file__), "..", "cockpit", "signagecast", f), encoding="utf-8") as d:
                return d.read()
        tv = __import__("oberflaeche").tv_js()
        for laden, api in V.LADEN.items():
            self.assertIn(f'"{api}": "{laden}"', tv)                     # Cockpit und Docker kennen dieselben Wege
        for f in ("tv.js", "layout.js"):
            js = __import__("oberflaeche").lesen(f)
            self.assertNotIn(".download =", js.replace("a.download = datei", ""))   # keine blob:-Downloads mehr


if __name__ == "__main__":
    unittest.main()
