# UI-Regel Punkt 20 „Fremde Schlüssel“ (seit 0.88): direkter Link aus der zentralen Liste (cockpit/signagecast/anbieter.js),
# Testen mit Vorschau, Fehler konkret benannt – für YouTube, Telegram, Tailscale und Headscale.
import io, json, os, re, sys, tempfile, unittest, urllib.error
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
BASIS = os.path.dirname(HIER)
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_live as AL            # noqa: E402
import benachrichtigung as BN    # noqa: E402
import fernnetz as FN            # noqa: E402
import meldung as M              # noqa: E402

UI = os.path.join(BASIS, "cockpit", "signagecast")
# Anbieter, deren Adressen nur aus der zentralen Liste kommen dürfen
ANBIETER_HOSTS = ("console.cloud.google.com", "cloud.google.com", "developers.google.com", "t.me", "telegram.org",
                  "core.telegram.org", "tailscale.com", "login.tailscale.com", "headscale.net")


def lesen(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return f.read()


def anbieter():
    s = lesen(UI, "anbieter.js")
    return dict(re.findall(r'^\s+(\w+): "(https://[^"]+)",', s, flags=re.M))


class ZentraleListe(unittest.TestCase):
    def test_nur_offizielle_https_adressen(self):
        a = anbieter()
        self.assertGreaterEqual(len(a), 7)
        for k, u in a.items():
            host = re.match(r"https://([^/]+)/", u).group(1)
            self.assertIn(host, ANBIETER_HOSTS, f"{k}: {host} ist keine offizielle Adresse eines Anbieters")
            self.assertNotRegex(u, r"https://[^/]+/?$", f"{k}: Startseite statt der genauen Stelle")

    def test_kein_anbieter_link_vorbei_an_der_liste(self):
        erlaubt = set(anbieter().values())
        for n in os.listdir(UI):
            if not n.endswith((".js", ".html")) or n == "anbieter.js":
                continue
            for u in re.findall(r"https?://[^\s\"'`<>)]+", lesen(UI, n)):
                host = re.match(r"https?://([^/:]+)", u).group(1)
                if any(host == h or host.endswith("." + h) for h in ANBIETER_HOSTS):
                    self.assertIn(u, erlaubt, f"{n}: {u} steht nicht in anbieter.js")

    def test_jedes_schluesselfeld_hat_link_und_testen(self):
        live, einst, quellen = lesen(UI, "live.js"), lesen(UI, "einstellungen.js"), lesen(UI, "quellen.js")
        for datei, s, links, testen in (("live.js", live, ("youtube_api", "google_schluessel"), "/api/suche/api-testen"),
                                        ("quellen.js", quellen, ("places_api", "google_schluessel", "google_preise"), "/api/google/testen"),
                                        ("einstellungen.js", einst, ("telegram_botfather",), "/api/benachrichtigung/testen"),
                                        ("einstellungen.js", einst, ("tailscale_oauth", "headscale_apikey"), "/api/fernnetz/pruefen")):
            for k in links:
                self.assertIn(f'anbieterLink("{k}"', s, f"{datei}: Link {k} fehlt")
            self.assertIn(testen, s, f"{datei}: Testen fehlt")


class KonkreteFehler(unittest.TestCase):
    def test_youtube_fehler_benannt(self):
        for grund, code in (("keyInvalid", "yt_ungueltig"), ("accessNotConfigured", "yt_nicht_aktiviert"),
                            ("quotaExceeded", "yt_kontingent"), ("ipRefererBlocked", "yt_gesperrt"), ("netz", "yt_netz")):
            self.assertEqual(AL.YT_FEHLER[grund], code)
            self.assertIn(code, M.DE)
            self.assertIn(code + ":", lesen(UI, "texte-en.js"))
        self.assertIn("nicht aktiviert", M.DE["yt_nicht_aktiviert"])
        self.assertIn("Tageskontingent", M.DE["yt_kontingent"])

    def test_youtube_testen_zeigt_echte_treffer(self):
        with mock.patch.object(AL.ST, "api_suche", return_value=[("abc123def45", "Live: Tiere am Wasserloch"), ("x" * 11, "Zweites")]), \
                mock.patch.object(AL.ST, "abruf_merken"):
            r = AL.LiveRouten.post_suche_api_testen(None, "/api/suche/api-testen", {"schluessel": "A" * 39})
        self.assertEqual(r["treffer"][0], {"titel": "Live: Tiere am Wasserloch", "url": "https://www.youtube.com/watch?v=abc123def45"})
        self.assertEqual(r["einheiten"], 100)
        with mock.patch.object(AL.ST, "api_suche", side_effect=AL.ST.ApiFehler("accessNotConfigured")), mock.patch.object(AL.ST, "abruf_merken"):
            with self.assertRaises(M.Meldung) as f:
                AL.LiveRouten.post_suche_api_testen(None, "", {"schluessel": "A" * 39})
        self.assertEqual(f.exception.code, "yt_nicht_aktiviert")
        with mock.patch.object(AL.ST, "api_suche", return_value=[]), mock.patch.object(AL.ST, "abruf_merken"):
            with self.assertRaises(M.Meldung) as f:
                AL.LiveRouten.post_suche_api_testen(None, "", {"schluessel": "A" * 39})
        self.assertEqual(f.exception.code, "yt_keine")
        with self.assertRaises(M.Meldung) as f:
            AL.LiveRouten.post_suche_api_testen(None, "", {"schluessel": "zu kurz"})
        self.assertEqual(f.exception.code, "yt_format")

    def test_telegram_fehler_benannt(self):
        token = "123456789:" + "A" * 35

        def antwort(code, beschr):
            return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(json.dumps({"ok": False, "description": beschr}).encode()))
        for code, beschr, erwartet in ((401, "Unauthorized", "tg_token"), (400, "Bad Request: chat not found", "tg_chat"),
                                       (403, "Forbidden: bot was blocked by the user", "tg_blockiert")):
            with mock.patch.object(BN.urllib.request, "urlopen", side_effect=antwort(code, beschr)):
                with self.assertRaises(BN.TelegramFehler) as f:
                    BN.telegram_testen(token, "42", "Betreff", "Text")
            self.assertEqual(f.exception.code, erwartet)
            self.assertIn(erwartet, M.DE)
        with self.assertRaises(BN.TelegramFehler) as f:
            BN.telegram_testen("kein-token", "42", "B", "T")
        self.assertEqual(f.exception.code, "tg_token")

        antworten = iter([{"result": {"username": "praxis_bot", "first_name": "Praxis"}}, {"result": {"title": "Empfang", "type": "group"}},
                          {"result": {"message_id": 1}}])

        class A(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        with mock.patch.object(BN.urllib.request, "urlopen", side_effect=lambda *a, **k: A(json.dumps(next(antworten)).encode())):
            r = BN.telegram_testen(token, "-1001", "B", "T")
        self.assertEqual((r["bot"], r["chat"]), ("@praxis_bot", "Empfang"))
        self.assertNotIn(token, json.dumps(r))                 # der Token geht nie zurück

    def test_fernstandorte_fehler_benannt(self):
        f = FN.Fernnetz.__new__(FN.Fernnetz)
        for code, erwartet in ((401, "fn_ungueltig"), (403, "fn_rechte"), (500, "fn_api")):
            with mock.patch.object(FN.urllib.request, "urlopen",
                                   side_effect=urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b'{"message": "nein"}'))):
                with self.assertRaises(FN.Fehler) as e:
                    f._anfrage("GET", "https://api.tailscale.com/api/v2/x")
            self.assertEqual(e.exception.code, erwartet)
            self.assertIn(erwartet, M.DE)


if __name__ == "__main__":
    unittest.main()
