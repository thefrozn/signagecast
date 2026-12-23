# Tests für SignageCast – KI-Assistenten: MCP (stdio und Heimnetz), Doku, verbundene Computer (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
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
from hilfen import _fremdes_zertifikat   # noqa: E402


class Mcp039(unittest.TestCase):
    """Seit 0.39: MCP-Server über stdio – Handshake, Werkzeuge, Aufrufe gegen einen nachgestellten Datendienst."""

    def setUp(self):
        import io, mcp
        self.mcp, self.io = mcp, io
        self.e = {"layouts": [L.standard(), L.vorlagen()[-1]], "medien": [], "quellen": [],
                  "fernseher": [{"id": "tv", "name": "Wohnzimmer", "layout": "standard", "zeitplan": [], "karussell": {}, "video": True}]}
        self.gesendet = []
        def anfrage(methode, pfad, daten=None, roh=False):
            self.gesendet.append((methode, pfad, daten))
            if pfad == "/api/einstellungen" and methode == "GET":
                return {"einstellungen": json.loads(json.dumps(self.e))}
            if pfad == "/api/einstellungen":
                self.e.update(daten); return {"ok": True}
            if pfad == "/api/layouts/pruefen":
                l, h = L.import_pruefen(daten.get("layout") or L.json_aus_text(daten["text"]),
                                        [x["id"] for x in self.e["layouts"] if x["id"] != daten.get("ersetzen")])
                typ = {x["id"]: x["typ"] for x in l["elemente"]}
                return {"layout": l, "hinweise": [M.als_dict(x) for x in h],
                        "geometrie": [dict(x, baustein=i, typ=typ[i]) for i, xs in L.hinweise_geometrie(l).items() for x in xs]}
            if pfad.startswith("/api/vorschau/bild"):
                return (b"\x89PNG\r\n\x1a\nxx", "image/png")
            if pfad.startswith("/api/vorschau/pruefen"):
                return {"ok": True, "bild": "iVBORw0K", "layout": "nacht", "gemessen": True,
                        "hinweise": [{"art": "klein", "px": 14, "baustein": "uhr1", "typ": "uhr"}, {"art": "kontrast", "wert": 1.8, "baustein": "t1", "typ": "text"}]}
            if pfad == "/api/meldung":
                return {"ok": True}
            raise mcp.Fehler("unerwartet " + pfad)
        self.alt = mcp.anfrage
        mcp.anfrage = anfrage

    def tearDown(self):
        self.mcp.anfrage = self.alt

    def rufen(self, *nachrichten):
        alt_ein, alt_aus = sys.stdin, sys.stdout
        sys.stdin = self.io.StringIO("".join(json.dumps(n) + "\n" for n in nachrichten))
        sys.stdout = aus = self.io.StringIO()
        try:
            self.mcp.main()
        finally:
            sys.stdin, sys.stdout = alt_ein, alt_aus
        return [json.loads(z) for z in aus.getvalue().splitlines()]

    def werkzeug(self, name, args):
        return self.rufen({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})[0]["result"]

    def test_handshake_und_liste(self):
        r = self.rufen({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}}},
                       {"jsonrpc": "2.0", "method": "notifications/initialized"},
                       {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                       {"jsonrpc": "2.0", "id": 3, "method": "gibtsnicht"})
        self.assertEqual(len(r), 3)                                   # keine Antwort auf die Benachrichtigung
        self.assertEqual(r[0]["result"]["protocolVersion"], "2025-06-18")
        namen = {w["name"] for w in r[1]["result"]["tools"]}
        self.assertTrue({"save_layout", "preview", "send_ticker", "get_layout_format"} <= namen)
        self.assertFalse(any(re.search(r"^(update|upgrade)s?$|backup|sicherung|terminal|player|passw|system", n) for n in namen - {"list_players"}))
        lp = next(w for w in r[1]["result"]["tools"] if w["name"] == "list_players")   # Player nur lesen (seit 0.44)
        self.assertTrue(lp["annotations"]["readOnlyHint"])
        self.assertEqual(r[2]["error"]["code"], -32601)
        for w in r[1]["result"]["tools"]:
            self.assertEqual(w["inputSchema"]["type"], "object")

    def test_layout_neu_und_ersetzen(self):
        r = self.werkzeug("save_layout", {"layout": {"name": "KI", "elemente": [{"typ": "uhr"}, {"typ": "quatsch"}]}})
        d = json.loads(r["content"][0]["text"])
        self.assertEqual(len(self.e["layouts"]), 3)
        self.assertEqual(len(d["hinweise"]), 1)
        r = self.werkzeug("save_layout", {"layout": {"name": "KI 2", "elemente": []}, "replace_id": d["id"]})
        self.assertEqual(len(self.e["layouts"]), 3)
        self.assertEqual(next(l for l in self.e["layouts"] if l["id"] == d["id"])["name"], "KI 2")
        r = self.werkzeug("delete_layout", {"id": "standard"})                       # in Gebrauch
        self.assertTrue(r["isError"])
        self.assertIn("tv", r["content"][0]["text"])

    def test_player_nur_lesen(self):
        """Seit 0.44: list_players ohne Schlüssel, WLAN, IP und Terminal; neueste Fernverwaltungs-Einträge zuerst."""
        alt = self.mcp.anfrage
        def anfrage(methode, pfad, daten=None, roh=False):
            if pfad == "/api/player":
                return {"jetzt": 1, "geraete": [{"id": "8a7ded51", "name": "Flur", "modell": "pi45", "tv": "tv", "online": True,
                        "zuletzt_vor": 7, "anzeige_modus": "direkt", "ip": "10.0.0.7", "wlan_offen": "netz", "link_pfad": None,
                        "terminal": {"sid": "x"}, "fernwartung_protokoll": [{"wer": "a"}],
                        "bericht": {"version": "1.9", "modus_ist": "direkt", "temperatur": 48.2, "ip": "10.0.0.7", "netze": [{"ssid": "netz"}]},
                        "hinweise": ["pi_warm"], "verlauf": [{"id": str(i), "art": "befehl", "was": "neustart", "wer": "admin",
                                                               "gesendet": 100 - i, "ok": True, "rev": 3} for i in range(8)]}]}
            return alt(methode, pfad, daten, roh)
        self.mcp.anfrage = anfrage
        r = self.werkzeug("list_players", {"limit": 3})
        self.assertFalse(r.get("isError"))
        text = r["content"][0]["text"]
        for geheim in ("10.0.0.7", "netz", "sid", "schluessel", "fernwartung_protokoll"):
            self.assertNotIn(geheim, text)
        d = json.loads(text)[0]
        self.assertEqual((d["letzte_meldung_vor_s"], d["anzeige_modus_soll"], d["bericht"]["modus_ist"]), (7, "direkt", "direkt"))
        self.assertEqual([e["gesendet"] for e in d["fernverwaltung"]], [100, 99, 98])
        self.mcp._lokal.nur_lesen = True                       # auch für Computer mit „nur lesen“
        try:
            self.assertFalse(self.werkzeug("list_players", {}).get("isError"))
        finally:
            self.mcp._lokal.nur_lesen = False

    def test_fernseher_und_fehler(self):
        self.werkzeug("set_tv_layout", {"tv": "tv", "layout": "nacht"})
        self.assertEqual(self.e["fernseher"][0]["layout"], "nacht")
        r = self.werkzeug("set_tv_layout", {"tv": "tv", "layout": "gibtsnicht"})
        self.assertTrue(r["isError"])
        r = self.werkzeug("send_ticker", {"text": "Hallo", "tvs": ["falsch"]})
        self.assertTrue(r["isError"])
        self.werkzeug("send_ticker", {"text": "Hallo"})
        self.assertEqual(self.gesendet[-1][2]["fernseher"], ["tv"])
        r = self.werkzeug("preview", {"layout": "nacht"})
        self.assertEqual(r["content"][0]["type"], "image")
        notes = json.loads(r["content"][1]["text"])["notes"]                      # seit 0.60: Lesbarkeits-Hinweise
        self.assertIn("14 px", notes[0]["note"]); self.assertIn("1.8:1", notes[1]["note"])
        r = self.werkzeug("preview", {"layout": "nacht", "notes": False})
        self.assertEqual(len(r["content"]), 1)
        r = self.werkzeug("save_layout", {})                                           # Pflichtangabe fehlt
        self.assertTrue(r["isError"])

    def test_bild_pruefung(self):
        with self.assertRaises(self.mcp.Fehler):
            self.mcp.bild_laden("", base64_text := __import__("base64").b64encode(b"GIF89a").decode())
        roh, typ = self.mcp.bild_laden("", "data:image/png;base64," + __import__("base64").b64encode(b"\x89PNG\r\n\x1a\n").decode())
        self.assertEqual(typ, "image/png")
        with self.assertRaises(self.mcp.Fehler):
            self.mcp.bild_laden("file:///etc/passwd", "")


class Mcp060(unittest.TestCase):
    """Seit 0.60: MCP mit Vorlagen, Datenquellen, Dateien, Galerie, Themen, Automatik, Einspielern und Radio."""

    def setUp(self):
        Mcp039.setUp(self)
        innen = self.mcp.anfrage
        self.e.update(kategorien=[{"id": "meer", "eingebaut": True, "name": "", "gruppe": "tiere", "begriffe": [], "woerter": ["reef"], "ohne_tag": False}],
                      video={"kategorien_aus": [], "takt_min": 3, "nur_tag": True, "mindeststufe": "hd720", "aktiv": True},
                      suche={"aktiv": True, "uhrzeit": "04:30", "max": 40, "behalten_tage": 14, "begriffe": ["zoo live cam"], "ausschluss": []},
                      einspieler=[], radio={"sender": [{"id": "s1abc", "name": "Radio A", "url": "https://a.example/s"}], "anzeigen": True},
                      galerie={"ordner": [{"id": "g1", "name": "Aktionen"}]},
                      quellen=[{"id": "pegel", "name": "Pegel", "art": "json", "url": "https://x.example/p", "intervall_s": 300, "aktiv": True}])
        self.e["fernseher"][0].update(ton="aus", radio_sender="", lautstaerke=70, kategorien_aus=[])
        self.e["layouts"][0]["elemente"].append({"id": "w1", "typ": "apiwert", "x": 0, "y": 0, "w": 4, "h": 2, "sichtbar": True,
                                                 "optionen": {"quelle": "pegel", "pfad": "wert"}})
        self.teile = []

        def anfrage(methode, pfad, daten=None, roh=False):
            if pfad == "/api/vorlagen":
                return {"vorlagen": L.vorlagen("en")}
            if pfad == "/api/quellen/status":
                return {"status": {"pegel": {"abruf": 1, "fehler": None, "kurz": "wert = 151"}}}
            if pfad == "/api/quellen/test":
                return {"dauer_ms": 12, "daten": {"wert": 1}}
            if pfad in ("/api/quellen/jetzt", "/api/suche/starten", "/api/radio/sender/s1abc/entfernen") or pfad.startswith("/api/einspieler/"):
                self.gesendet.append((methode, pfad, daten)); return {"suche": {"neu": 2}}
            if pfad == "/api/streams":
                return {"streams": [{"id": "a", "kategorie": "meer"}, {"id": "b", "kategorie": "meer"}]}
            if pfad == "/api/einspieler":
                return {"einspieler": self.e["einspieler"], "stand": {}}
            if pfad == "/api/medien/teil":
                self.teile.append(daten)
                return {"pdf": "abc.pdf", "seiten": 3} if daten["fertig"] else {}
            if pfad == "/api/quellen/datei":
                return {"datei": {"hash": "0123456789abcdef", "name": daten["name"]}, "art": "csv"}
            if pfad == "/api/csv/analysieren":
                return {"optionen": {"trenner": ";", "anfuehrung": '"', "kodierung": "utf-8", "felder": []}, "spalten": [{"nr": 0, "name": "Gericht"}, {"nr": 1, "name": "Preis"}]}
            if pfad.startswith("/api/radio/suche"):
                return {"sender": [{"name": "Radio B", "url": "https://b.example/s", "land": "DE", "geheim": 1}]}
            return innen(methode, pfad, daten, roh)
        self.mcp.anfrage = anfrage

    def tearDown(self):
        Mcp039.tearDown(self)

    rufen = Mcp039.rufen
    werkzeug = Mcp039.werkzeug

    def json_von(self, r):
        self.assertFalse(r.get("isError"), r)
        return json.loads(r["content"][0]["text"])

    def test_vorlagen_und_geometrie(self):
        v = self.json_von(self.werkzeug("list_templates", {}))
        self.assertEqual(len(v), 17)                       # seit 0.95 mit „Feiertage“
        r = self.json_von(self.werkzeug("create_layout_from_template", {"template": "imbiss", "name": "Unser Imbiss"}))
        self.assertEqual(r["name"], "Unser Imbiss")
        self.assertTrue(any(l["name"] == "Unser Imbiss" for l in self.e["layouts"]))
        l = {"name": "Zwei Videos", "elemente": [{"id": "u1", "typ": "uhr", "x": 1, "y": 1, "w": 4, "h": 2}]       # Uhr hinten, Video davor
             + [{"id": f"v{i}", "typ": "video", "x": i * 10, "y": 0, "w": 10, "h": 6} for i in range(2)]}
        r = self.json_von(self.werkzeug("save_layout", {"layout": l}))
        texte = " ".join(n["note"] for n in r["notes"])
        self.assertIn("2 live videos", texte); self.assertIn("covered by element v0", texte)

    def test_datenquellen(self):
        q = self.json_von(self.werkzeug("list_sources", {}))[0]
        self.assertEqual((q["used_in"], q["last_value"]), (["Standard"], "wert = 151"))
        self.json_von(self.werkzeug("add_source", {"id": "news", "kind": "rss", "url": "https://n.example/rss"}))
        self.assertEqual(self.e["quellen"][-1]["art"], "rss")
        self.json_von(self.werkzeug("update_source", {"id": "news", "interval_s": 900, "active": False}))
        self.assertEqual((self.e["quellen"][-1]["intervall_s"], self.e["quellen"][-1]["aktiv"]), (900, False))
        r = self.werkzeug("delete_source", {"id": "pegel"})                      # benutzt -> erst nachfragen
        self.assertTrue(r["isError"]); self.assertIn("Standard", r["content"][0]["text"])
        self.json_von(self.werkzeug("delete_source", {"id": "pegel", "confirm_in_use": True}))
        self.assertEqual([x["id"] for x in self.e["quellen"]], ["news"])
        self.json_von(self.werkzeug("fetch_source_now", {"id": "news"}))

    def test_dateien_hochladen(self):
        import base64 as b64
        r = self.json_von(self.werkzeug("upload_file", {"target": "pdf", "data_base64": b64.b64encode(b"%PDF" + b"x" * (3 * 1024 * 1024 + 10)).decode(), "name": "karte.pdf"}))
        self.assertEqual(r["pdf"], "abc.pdf")
        self.assertEqual([t["nr"] for t in self.teile], [0, 1]); self.assertEqual([t["fertig"] for t in self.teile], [False, True])
        self.assertEqual(len({t["kennung"] for t in self.teile}), 1)
        r = self.json_von(self.werkzeug("upload_file", {"target": "source", "source_id": "karte", "data_base64": b64.b64encode(b"Gericht;Preis\nPommes;3").decode(), "name": "k.csv"}))
        q = self.e["quellen"][-1]
        self.assertEqual((q["herkunft"], q["art"], [f["name"] for f in q["csv"]["felder"]]), ("datei", "csv", ["Gericht", "Preis"]))
        self.assertTrue(self.werkzeug("upload_file", {"target": "gallery", "folder": "gibtsnicht", "data_base64": "eA=="})["isError"])
        self.assertTrue(self.werkzeug("upload_file", {"target": "pdf", "url": "file:///etc/passwd"})["isError"])

    def test_themen_automatik_einspieler_radio(self):
        t = self.json_von(self.werkzeug("list_topics", {}))[0]
        self.assertEqual((t["id"], t["streams"], t["active"]), ("meer", 2, True))
        t = self.json_von(self.werkzeug("save_topic", {"name": "Häfen der Welt", "search_terms": ["harbor live cam"], "active": False}))
        self.assertEqual((t["id"], t["group"], t["active"]), ("haefenderwel", "themes", False))
        self.json_von(self.werkzeug("set_tv_topics", {"tv": "tv", "off": ["meer"]}))
        self.assertEqual(self.e["fernseher"][0]["kategorien_aus"], ["meer"])
        self.assertTrue(self.werkzeug("set_tv_topics", {"tv": "tv", "off": ["quatsch"]})["isError"])
        v = self.json_von(self.werkzeug("update_video_settings", {"minutes_per_stream": 5, "search_terms": ["otter live cam"]}))
        self.assertEqual((v["minutes_per_stream"], v["search_terms"]), (5, ["otter live cam"]))
        self.json_von(self.werkzeug("run_stream_search_now", {}))
        c = self.json_von(self.werkzeug("save_clip", {"name": "Nachrichten", "minutes": [0, 30], "tvs": ["tv"]}))
        self.assertEqual((c["source"], c["minutes"]), ("tagesschau100", [0, 30]))
        self.json_von(self.werkzeug("play_clip_now", {"id": c["id"]}))
        self.json_von(self.werkzeug("delete_clip", {"id": c["id"]}))
        self.assertEqual(self.e["einspieler"], [])
        s = self.json_von(self.werkzeug("search_radio", {"name": "b"}))
        self.assertNotIn("geheim", s[0])
        r = self.json_von(self.werkzeug("set_tv_sound", {"tv": "tv", "sound": "radio", "station": "s1abc", "volume": 40}))
        self.assertEqual((r["sound"], self.e["fernseher"][0]["ton"], self.e["fernseher"][0]["lautstaerke"]), ("radio", "radio", 40))
        self.assertTrue(self.werkzeug("set_tv_sound", {"tv": "tv", "station": "gibtsnicht"})["isError"])

    def test_nur_lesen_sieht_keine_neuen_aenderungen(self):
        self.mcp._lokal.nur_lesen = True
        try:
            namen = {w["name"] for w in self.rufen({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})[0]["result"]["tools"]}
        finally:
            self.mcp._lokal.nur_lesen = False
        self.assertTrue({"list_templates", "list_topics", "list_clips", "list_radio", "list_gallery", "get_video_settings", "search_radio"} <= namen)
        self.assertFalse(namen & {"upload_file", "save_topic", "save_clip", "set_tv_sound", "delete_source", "run_stream_search_now"})
        self.assertNotIn("alarm", " ".join(self.mcp.WERKZEUGE))                  # Notfall-Vollbild bewusst nicht


class McpDoku039(unittest.TestCase):
    def test_alle_werkzeuge_beschrieben(self):
        import mcp
        doku = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "MCP.md"), encoding="utf-8").read()
        for name in mcp.WERKZEUGE:
            self.assertIn(f"`{name}`", doku, name)


class Ki040(unittest.TestCase):
    """Seit 0.40: MCP im Heimnetz – verbundene Computer, http/https auf dem Pult-Port, Datei für Claude Desktop."""

    def setUp(self):
        import kizugang, mcp
        self.KZ, self.mcp = kizugang, mcp
        self.ordner = tempfile.mkdtemp()
        self.alt_anfrage = mcp.anfrage
        def anfrage(methode, pfad, daten=None, roh=False):
            self.wer = mcp._lokal.wer
            if pfad == "/api/einstellungen":
                return {"einstellungen": {"layouts": [L.standard()], "medien": [], "quellen": [], "fernseher": []}}
            if pfad == "/api/meldung":
                return {"ok": True}
            raise mcp.Fehler("unerwartet " + pfad)
        mcp.anfrage = anfrage

    def tearDown(self):
        self.mcp.anfrage = self.alt_anfrage

    def test_zugaenge(self):
        z = self.KZ.Zugaenge(os.path.join(self.ordner, "ki.json"))
        self.assertFalse(z.vorhanden())
        for falsch in ("", "a/b", "   ", "<script>"):
            with self.assertRaises(self.KZ.Fehler):
                z.neu(falsch, "code", "aendern")
        with self.assertRaises(self.KZ.Fehler):
            z.neu("Laptop", "telnet", "aendern")
        x, schluessel = z.neu("Laptop Büro", "code", "lesen")
        with self.assertRaises(self.KZ.Fehler):
            z.neu("laptop büro", "code", "lesen")                      # doppelt
        self.assertTrue(schluessel.startswith("sc_") and len(schluessel) > 40)
        self.assertNotIn(schluessel, open(os.path.join(self.ordner, "ki.json")).read())   # nur der Prüfwert
        self.assertEqual(oct(os.stat(os.path.join(self.ordner, "ki.json")).st_mode & 0o777), "0o600")
        self.assertEqual(z.pruefen(schluessel, "10.0.0.5")["name"], "Laptop Büro")
        self.assertIsNone(z.pruefen(schluessel + "x"))
        self.assertIsNone(z.pruefen(""))
        self.assertNotIn("token", json.dumps(z.liste()))
        # Claude Desktop: Einmal-Code, erst nach dem Einlösen ein Schlüssel
        d, code = z.neu("Mac", "desktop", "aendern")
        self.assertIsNone(z.pruefen(code))
        self.assertTrue(next(x for x in z.liste() if x["id"] == d["id"])["wartet"])
        e, s2 = z.einloesen(code, "10.0.0.6")
        self.assertEqual(e["id"], d["id"])
        self.assertEqual(z.einloesen(code), (None, None))               # nur einmal
        self.assertEqual(z.pruefen(s2)["recht"], "aendern")
        # abgelaufener Code
        f, code3 = z.neu("Alt", "desktop", "aendern")
        next(x for x in z.liste_ if x["id"] == f["id"])["code_bis"] = time.time() - 1
        self.assertEqual(z.einloesen(code3), (None, None))
        self.assertTrue(next(x for x in z.liste() if x["id"] == f["id"])["abgelaufen"])
        # Neu laden, entfernen = sofort ungültig
        z2 = self.KZ.Zugaenge(os.path.join(self.ordner, "ki.json"))
        self.assertEqual(z2.pruefen(schluessel)["id"], x["id"])
        z2.entfernen(x["id"])
        self.assertIsNone(z2.pruefen(schluessel))
        self.assertIsNone(self.KZ.Zugaenge(os.path.join(self.ordner, "ki.json")).pruefen(schluessel))

    def test_nur_lesen(self):
        m = self.mcp
        alle = m.verarbeiten({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, "MCP A")["result"]["tools"]
        lesen = m.verarbeiten({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, "MCP A", True)["result"]["tools"]
        self.assertGreater(len(alle), len(lesen))
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in lesen))
        a = m.verarbeiten({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "send_ticker", "arguments": {"text": "x"}}}, "MCP A", True)
        self.assertTrue(a["result"]["isError"])
        a = m.verarbeiten({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "send_ticker", "arguments": {"text": "x"}}}, "MCP Laptop")
        self.assertFalse(a["result"].get("isError"))
        self.assertEqual(self.wer, "MCP Laptop")
        self.assertEqual(getattr(m._lokal, "wer", m.WER), m.WER)                    # nach der Anfrage zurückgesetzt
        self.assertIsNone(m.verarbeiten({"jsonrpc": "2.0", "method": "notifications/initialized"}, "x"))
        stapel = m.verarbeiten([{"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"jsonrpc": "2.0", "method": "notifications/x"}], "x")
        self.assertEqual(len(stapel), 1)
        self.assertEqual(m.verarbeiten("quatsch", "x")["error"]["code"], -32600)

    def test_http_und_https(self):
        from dienst_ganz import D   # setzt ersetzte Namen in allen Teilen des Datendienstes
        import ssl, threading, urllib.request, urllib.error, zipfile, io, shutil, subprocess
        alt = (D.KI, D.TLS_ORDNER, D.PultServer.tls, D.WEBHOOK_PORT)
        D.KI = self.KZ.Zugaenge(os.path.join(self.ordner, "ki.json"))
        D.TLS_ORDNER = os.path.join(self.ordner, "tls")
        D.KI_FEHLVERSUCHE.clear()
        tls = D.tls_zertifikat()
        if not tls:
            self.skipTest("openssl fehlt")
        k = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); k.load_cert_chain(*tls)
        D.PultServer.tls = k
        srv = D.PultServer(("127.0.0.1", 0), D.WebhookBearbeiter)
        port = srv.server_address[1]
        D.WEBHOOK_PORT = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        kunde = ssl.create_default_context(cafile=tls[0]); kunde.check_hostname = False

        def post(pfad, daten, schluessel=None, https=False, kopf=None):
            h = {"Content-Type": "application/json", **(kopf or {})}
            if schluessel:
                h["Authorization"] = "Bearer " + schluessel
            r = urllib.request.Request(f"{'https' if https else 'http'}://127.0.0.1:{port}{pfad}", data=json.dumps(daten).encode(), headers=h)
            try:
                with urllib.request.urlopen(r, timeout=10, context=kunde if https else None) as a:
                    return a.status, a.read()
            except urllib.error.HTTPError as f:
                return f.code, f.read()
        try:
            init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}
            self.assertEqual(post("/mcp", init)[0], 404)                        # kein Computer verbunden = aus
            x, s = D.KI.neu("Laptop", "code", "aendern")
            self.assertEqual(post("/mcp", init)[0], 401)
            self.assertEqual(post("/mcp", init, "sc_falsch")[0], 401)
            st, roh = post("/mcp", init, s)
            self.assertEqual((st, json.loads(roh)["result"]["serverInfo"]["name"]), (200, "signagecast"))
            self.assertEqual(post("/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"}, s)[0], 202)
            self.assertEqual(post("/mcp", init, s, kopf={"Origin": "http://boese.example"})[0], 403)
            st, roh = post("/mcp", init, s, https=True)                          # dasselbe über https auf demselben Port
            self.assertEqual(st, 200)
            self.assertEqual(post("/meldung", {"text": "x"})[0], 403)            # Webhook weiter wie bisher (ohne Schlüssel)
            # Claude Desktop: Datei bauen, Code einlösen
            d, code = D.KI.neu("Mac", "desktop", "lesen")
            datei = zipfile.ZipFile(io.BytesIO(D.mcpb_bauen(d, code, "127.0.0.1")))
            man = json.loads(datei.read("manifest.json"))
            for feld in ("manifest_version", "name", "version", "description", "author", "server"):
                self.assertIn(feld, man)
            self.assertEqual(man["server"]["mcp_config"]["args"], ["${__dirname}/server/index.js"])
            v = json.loads(datei.read("server/verbindung.json"))
            self.assertEqual((v["url"], v["code"]), (f"https://127.0.0.1:{port}/mcp", code))
            self.assertIn("BEGIN CERTIFICATE", v["zertifikat"])
            self.assertNotIn("PRIVATE", json.dumps(v))
            node = os.environ.get("SC_TEST_NODE") or shutil.which("node")
            if node:                                                             # Brücke wirklich laufen lassen
                ziel = os.path.join(self.ordner, "ext"); datei.extractall(ziel)
                heim = os.path.join(self.ordner, "heim"); os.makedirs(heim)
                ein = "".join(json.dumps(n) + "\n" for n in (init, {"jsonrpc": "2.0", "method": "notifications/initialized"},
                                                              {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
                r = subprocess.run([node, os.path.join(ziel, "server", "index.js")], input=ein, capture_output=True, text=True,
                                   timeout=30, env={**os.environ, "HOME": heim, "USERPROFILE": heim})
                aus = [json.loads(z) for z in r.stdout.splitlines()]
                self.assertEqual([a["id"] for a in aus], [1, 2], r.stderr)
                self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in aus[1]["result"]["tools"]))   # Recht „lesen“
                with open(os.path.join(heim, ".signagecast", f"mcp-{d['id']}.json")) as f:
                    gespeichert = json.load(f)
                self.assertEqual(D.KI.pruefen(gespeichert["schluessel"])["name"], "Mac")
                self.assertEqual(oct(os.stat(os.path.join(heim, ".signagecast", f"mcp-{d['id']}.json")).st_mode & 0o777), "0o600")
                # entfernt → klare Meldung statt Absturz
                D.KI.entfernen(d["id"]); D.KI_FEHLVERSUCHE.clear()
                r = subprocess.run([node, os.path.join(ziel, "server", "index.js")], input=json.dumps(init) + "\n", capture_output=True,
                                   text=True, timeout=30, env={**os.environ, "HOME": heim, "USERPROFILE": heim})
                self.assertIn("nicht (mehr) verbunden", json.loads(r.stdout)["error"]["message"])
                # fremdes Zertifikat → keine Verbindung (kein Mitlesen)
                v["zertifikat"] = _fremdes_zertifikat(self.ordner)
                with open(os.path.join(ziel, "server", "verbindung.json"), "w") as f:
                    json.dump(v, f)
                shutil.rmtree(os.path.join(heim, ".signagecast"))
                r = subprocess.run([node, os.path.join(ziel, "server", "index.js")], input=json.dumps(init) + "\n", capture_output=True,
                                   text=True, timeout=30, env={**os.environ, "HOME": heim, "USERPROFILE": heim})
                self.assertIn("Zertifikat", json.loads(r.stdout)["error"]["message"])
            # Fehlversuche bremsen
            D.KI_FEHLVERSUCHE.clear()
            for _ in range(10):
                D.KI_FEHLVERSUCHE.setdefault("127.0.0.1", []).append(time.time())
            self.assertEqual(post("/mcp", init, s)[0], 429)
        finally:
            srv.shutdown(); srv.server_close()
            D.KI, D.TLS_ORDNER, D.PultServer.tls, D.WEBHOOK_PORT = alt
            D.KI_FEHLVERSUCHE.clear()


if __name__ == "__main__":
    unittest.main()
