# Tests für SignageCast – öffentliche API /api/v1 (seit 0.80): jeder Endpunkt mit gültigem, fehlendem, abgelaufenem und
# nur-lesendem Token; alle Endpunkte aus der OpenAPI-Datei; Prüfstelle (https, Schalter, Begrenzung), Seiten, Fehlerform,
# Protokoll „API <Name>“; jedes MCP-Werkzeug hat eine Route; Token-Verwaltung (nur SHA-256, einmal sichtbar, Ablauf).
# Die Werkzeuge selbst sind hier Aufzeichner (sie sind in test_ki.py geprüft) – geprüft wird, dass jede Adresse über die
# Prüfstelle beim richtigen Werkzeug mit den richtigen Angaben ankommt.
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import json, os, re, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import api_v1 as API      # noqa: E402
import apitoken as AT     # noqa: E402
import datenbank as DB    # noqa: E402
import mcp as MCP         # noqa: E402


class Umgebung(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.alt_pfad = DB._v["pfad"]
        DB.oeffnen(os.path.join(self.t.name, "signagecast.db"))
        DB.uebernehmen({})
        AT.schalten(True)
        self.schreiben = AT.neu("Hausautomation", "aendern")[1]
        self.lesen = AT.neu("Anzeigetafel", "lesen")[1]
        e, self.alt_token = AT.neu("Alt", "aendern")
        alle = DB.api_tokens_lesen()
        for x in alle:
            if x["id"] == e["id"]:
                x["ablauf"] = "2020-01-01"
        DB.api_tokens_schreiben(alle)
        self.aufrufe = []
        self.alte_werkzeuge = dict(MCP.WERKZEUGE)
        for n, (f, b, sch, aend) in list(MCP.WERKZEUGE.items()):
            MCP.WERKZEUGE[n] = (self._aufzeichner(n), b, sch, aend)
        API._anfragen.clear()
        API._fehlversuche.clear()
        self.schlafen, API.time.sleep = API.time.sleep, lambda s: None

    def tearDown(self):
        MCP.WERKZEUGE.clear()
        MCP.WERKZEUGE.update(self.alte_werkzeuge)
        API.time.sleep = self.schlafen
        DB.schliessen()
        DB._v["pfad"] = self.alt_pfad
        self.t.cleanup()

    def _aufzeichner(self, name):
        def f(a):
            self.aufrufe.append((name, dict(a), MCP._lokal.wer))
            if name == "preview":
                return {"_bild": "QUJD", "_typ": "image/jpeg", "_text": {"hinweise": []}}
            return [{"nr": i} for i in range(120)] if name.startswith(("list_", "get_log", "search_")) else {"ok": True}
        return f

    def rufen(self, methode, pfad, token=None, koerper=None, tls=True, ip="10.0.0.5"):
        kopf = {"Authorization": "Bearer " + token} if token else {}
        roh = json.dumps(koerper).encode() if koerper is not None else b""
        return API.bearbeiten(methode, pfad, kopf, roh, tls, ip)


def beispiel(p):
    return re.sub(r"\{(\w+)\}", lambda m: "probe1", p)


class JederEndpunkt(Umgebung):
    def test_vier_faelle_je_endpunkt(self):
        for i, (m, p, w, liste) in enumerate(API.ROUTEN):
            ip = f"10.1.{i}.1"                    # eigene Adresse je Endpunkt (Fehlversuche werden je Adresse gebremst)
            with self.subTest(f"{m} {p}"):
                pfad = "/api/v1" + beispiel(p)
                self.aufrufe.clear()
                st, a, _ = self.rufen(m, pfad, self.schreiben)                        # gültig (lesen und schreiben)
                self.assertEqual(st, 200, a)
                self.assertEqual(self.aufrufe[0][0], w)
                self.assertEqual(self.aufrufe[0][2], "API Hausautomation")
                for n in re.findall(r"\{(\w+)\}", p):
                    self.assertEqual(self.aufrufe[0][1][n], "probe1")
                self.assertIn("daten", a)
                st, a, kopf = self.rufen(m, pfad, ip=ip)                              # fehlend
                self.assertEqual((st, a["fehler"]["code"]), (401, "token_fehlt"))
                self.assertIn("WWW-Authenticate", kopf)
                st, a, _ = self.rufen(m, pfad, self.alt_token, ip=ip)                 # abgelaufen
                self.assertEqual((st, a["fehler"]["code"]), (401, "token_abgelaufen"))
                self.aufrufe.clear()
                st, a, _ = self.rufen(m, pfad, self.lesen)                            # nur lesen
                if API.aendert(w):
                    self.assertEqual((st, a["fehler"]["code"]), (403, "nur_lesen"))
                    self.assertEqual(self.aufrufe, [])
                else:
                    self.assertEqual(st, 200, a)
                    self.assertEqual(self.aufrufe[0][0], w)

    def test_falscher_token(self):
        for t in ("sct_" + "A" * 43, "irgendwas", "Basic abc"):
            st, a, _ = self.rufen("GET", "/api/v1/status", t)
            self.assertEqual((st, a["fehler"]["code"]), (401, "token_ungueltig"))


class AusOpenAPI(Umgebung):
    def test_alle_endpunkte_der_openapi_datei(self):
        st, spec, _ = self.rufen("GET", "/api/v1/openapi.json")
        self.assertEqual(st, 200)
        self.assertEqual(spec["openapi"], "3.1.0")
        n = 0
        for pfad, ops in spec["paths"].items():
            for m, op in ops.items():
                self.aufrufe.clear()
                st, a, _ = self.rufen(m.upper(), beispiel(pfad), self.schreiben)
                self.assertEqual(st, 200, (m, pfad, a))
                self.assertEqual(self.aufrufe[0][0], op["x-mcp-tool"], (m, pfad))
                self.assertEqual(op["x-schreibt"], API.aendert(op["x-mcp-tool"]))
                n += 1
        self.assertEqual(n, len(API.ROUTEN))

    def test_jedes_mcp_werkzeug_erreichbar(self):
        self.assertEqual(set(self.alte_werkzeuge) - {w for _, _, w, _ in API.ROUTEN}, API.OHNE_ROUTE)

    def test_schemata_aus_mcp(self):
        spec = API.openapi()
        op = spec["paths"]["/api/v1/laufschrift"]["post"]
        self.assertEqual(op["requestBody"]["content"]["application/json"]["schema"]["required"], ["text"])
        self.assertIn("minutes", op["requestBody"]["content"]["application/json"]["schema"]["properties"])
        self.assertEqual([x["name"] for x in spec["paths"]["/api/v1/layouts/{id}"]["get"]["parameters"]], ["id"])


class Pruefstelle(Umgebung):
    def test_nur_https_und_nur_eingeschaltet(self):
        st, a, _ = self.rufen("GET", "/api/v1/status", self.schreiben, tls=False)        # Docker: 19090 spricht http
        self.assertEqual((st, a["fehler"]["code"]), (404, "api_aus"))
        self.assertEqual(self.rufen("GET", "/api/v1/openapi.json", tls=False)[0], 404)
        AT.schalten(False)
        st, a, _ = self.rufen("GET", "/api/v1/status", self.schreiben)
        self.assertEqual((st, a["fehler"]["code"]), (404, "api_aus"))
        self.assertEqual(self.aufrufe, [])

    def test_standard_aus(self):
        DB.oeffnen(os.path.join(self.t.name, "neu.db"))
        DB.uebernehmen({})
        self.assertFalse(AT.an())

    def test_begrenzung_je_token(self):
        for _ in range(API.GRENZE):
            self.assertEqual(self.rufen("GET", "/api/v1/status", self.lesen)[0], 200)
        st, a, kopf = self.rufen("GET", "/api/v1/status", self.lesen)
        self.assertEqual((st, a["fehler"]["code"], kopf.get("Retry-After")), (429, "zu_viele", "60"))
        self.assertEqual(self.rufen("GET", "/api/v1/status", self.schreiben)[0], 200)    # anderer Token: eigenes Kontingent

    def test_fehlversuche_je_adresse(self):
        for _ in range(API.FEHLVERSUCHE):
            self.assertEqual(self.rufen("GET", "/api/v1/status", "sct_" + "B" * 43)[0], 401)
        self.assertEqual(self.rufen("GET", "/api/v1/status", "sct_" + "B" * 43)[0], 429)
        self.assertEqual(self.rufen("GET", "/api/v1/status", "sct_" + "B" * 43, ip="10.0.0.6")[0], 401)

    def test_unbekannt_und_methode(self):
        st, a, _ = self.rufen("GET", "/api/v1/gibtsnicht", self.schreiben)
        self.assertEqual((st, a["fehler"]["code"]), (404, "unbekannt"))
        st, a, _ = self.rufen("PATCH", "/api/v1/status", self.schreiben)
        self.assertEqual((st, a["fehler"]["code"]), (405, "methode"))

    def test_nur_lesen_auch_im_werkzeug(self):
        """Doppelt gesichert: bei einem lesenden Token ist auch MCP selbst auf „nur lesen“ gestellt."""
        gesehen = []
        MCP.WERKZEUGE["status"] = (lambda a: gesehen.append(MCP.nur_lesen()) or {}, "", {"type": "object", "properties": {}}, False)
        self.rufen("GET", "/api/v1/status", self.lesen)
        self.rufen("GET", "/api/v1/status", self.schreiben)
        self.assertEqual(gesehen, [True, False])
        self.assertFalse(MCP.nur_lesen())


class Antworten(Umgebung):
    def test_seiten(self):
        st, a, _ = self.rufen("GET", "/api/v1/layouts?seite=2&pro_seite=50", self.lesen)
        self.assertEqual((a["seite"], a["pro_seite"], a["gesamt"], a["daten"][0]), (2, 50, 120, {"nr": 50}))
        st, a, _ = self.rufen("GET", "/api/v1/layouts", self.lesen)
        self.assertEqual((len(a["daten"]), a["pro_seite"]), (API.PRO_SEITE, API.PRO_SEITE))
        st, a, _ = self.rufen("GET", "/api/v1/layouts?pro_seite=9999", self.lesen)
        self.assertEqual(a["pro_seite"], API.PRO_SEITE_MAX)

    def test_argumente_und_typen(self):
        self.rufen("GET", "/api/v1/live-videos?limit=5&category=tiere", self.lesen)
        self.assertEqual(self.aufrufe[-1][1], {"limit": 5, "category": "tiere"})
        self.rufen("DELETE", "/api/v1/live-videos/ab12?reject=true", self.schreiben)
        self.assertEqual(self.aufrufe[-1][1], {"id": "ab12", "reject": True})
        self.rufen("PUT", "/api/v1/kanaele/tv/layout", self.schreiben, {"layout": "standard"})
        self.assertEqual(self.aufrufe[-1][:2], ("set_tv_layout", {"tv": "tv", "layout": "standard"}))
        st, a, _ = self.rufen("GET", "/api/v1/live-videos?gibtsnicht=1", self.lesen)
        self.assertEqual((st, a["fehler"]["code"]), (400, "ungueltig"))
        st, a, _ = self.rufen("GET", "/api/v1/live-videos?limit=viele", self.lesen)
        self.assertEqual(st, 400)

    def test_fehlerform(self):
        def f(a):
            raise MCP.Fehler("pi_unbekannt")
        MCP.WERKZEUGE["delete_layout"] = (f,) + self.alte_werkzeuge["delete_layout"][1:]
        st, a, _ = self.rufen("DELETE", "/api/v1/layouts/x1", self.schreiben)
        self.assertEqual((st, a), (400, {"fehler": {"code": "pi_unbekannt", "text": "pi_unbekannt"}}))
        st, a, _ = self.rufen("POST", "/api/v1/durchsagen", self.schreiben)
        self.assertEqual(st, 200)
        st, a, _ = API.bearbeiten("POST", "/api/v1/durchsagen", {"Authorization": "Bearer " + self.schreiben}, b"{kein json", True, "1.2.3.4")
        self.assertEqual((st, a["fehler"]["code"]), (400, "ungueltig"))

    def test_vorschau_bild(self):
        st, a, _ = self.rufen("GET", "/api/v1/kanaele/tv/vorschau", self.lesen)
        self.assertEqual(a["daten"], {"bild_base64": "QUJD", "typ": "image/jpeg", "hinweise": {"hinweise": []}})


class Tokens(Umgebung):
    def test_nur_hash_einmal_sichtbar(self):
        e, token = AT.neu("Neu", "lesen", time.strftime("%Y-%m-%d"))
        self.assertTrue(AT.TOKEN.fullmatch(token))
        roh = json.dumps(DB.api_tokens_lesen())
        self.assertNotIn(token, roh)
        self.assertIn(AT._hash(token), roh)
        self.assertNotIn("hash", json.dumps(AT.liste()))
        self.assertEqual(next(x for x in AT.liste() if x["id"] == e["id"])["anfang"], token[:8])
        self.assertEqual(AT.pruefen(token)["name"], "Neu")                 # gilt bis zum Ende des Ablauftags

    def test_widerrufen_sofort(self):
        e = next(x for x in AT.liste() if x["name"] == "Hausautomation")
        AT.entfernen(e["id"])
        st, a, _ = self.rufen("GET", "/api/v1/status", self.schreiben)
        self.assertEqual((st, a["fehler"]["code"]), (401, "token_ungueltig"))
        with self.assertRaises(AT.Fehler):
            AT.entfernen(e["id"])

    def test_pruefungen_beim_anlegen(self):
        for args, code in ((("", "lesen"), "at_name"), (("<b>", "lesen"), "at_name"), (("Ok", "admin"), "at_recht"),
                           (("Ok", "lesen", "2020-01-01"), "at_ablauf"), (("Ok", "lesen", "morgen"), "at_ablauf")):
            with self.assertRaises(AT.Fehler) as f:
                AT.neu(*args)
            self.assertEqual(str(f.exception), code)
        while len(AT.liste()) < AT.MAX:
            AT.neu("Viele", "lesen")
        with self.assertRaises(AT.Fehler):
            AT.neu("Zu viel", "lesen")

    def test_nicht_in_sicherung_ohne_zugangsdaten(self):
        self.assertEqual(len(DB.aus_sicherung(DB.sicherung_bytes(True))["konten"]), 0)
        import sqlite3
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "s.db")
            with open(p, "wb") as f:
                f.write(DB.sicherung_bytes(False))
            con = sqlite3.connect(p)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM api_token").fetchone()[0], 0)
            con.close()


if __name__ == "__main__":
    unittest.main()
