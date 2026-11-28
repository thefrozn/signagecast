# Tests für SignageCast – Kanäle: nach dem Einschalten, Reste gelöschter Fernseher, Bildprüfung (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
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


class NachEinschalten037(unittest.TestCase):
    """Seit 0.37: nach dem Einschalten über HA Quelle wählen und/oder die TV-Seite öffnen; Zustand an/aus anzeigen."""

    def tv(self, **k):
        return E.pruefen({"fernseher": [dict({"id": "tv", "ha_schalten": "media_player.tv"}, **k)]})["fernseher"][0]

    def mit_ha(self, zustaende, fn):
        from dienst_ganz import D   # setzt ersetzte Namen in allen Teilen des Datendienstes
        gesendet, it = [], iter(zustaende)
        class HA:
            def get(self, pfad): return next(it)
            def post(self, pfad, d): gesendet.append((pfad, d))
        alt, alt_ip = D.ha, D.eigene_ip
        try:
            D.ha, D.eigene_ip = HA(), lambda: "10.0.0.5"
            return fn(D), gesendet
        finally:
            D.ha, D.eigene_ip = alt, alt_ip

    def test_einstellung(self):
        t = self.tv(ha_quelle="HDMI 2", ha_oeffnen="eigen", ha_dienst="script.turn_on", ha_daten='{"variables": {"u": "{url}"}}')
        self.assertEqual((t["ha_quelle"], t["ha_oeffnen"], t["ha_dienst"]), ("HDMI 2", "eigen", "script.turn_on"))
        self.assertEqual(self.tv()["ha_oeffnen"], "")
        with self.assertRaises(E.Fehler):
            self.tv(ha_daten="[1, 2]")
        with self.assertRaises(E.Fehler):
            self.tv(ha_dienst="kein dienst")

    def test_wartet_quelle_dann_lg(self):
        t = self.tv(ha_quelle="HDMI 2", ha_oeffnen="lg")
        fehler, gesendet = self.mit_ha([{"state": "off", "attributes": {}},
                                        {"state": "on", "attributes": {"source_list": ["HDMI 1", "HDMI 2"], "source": "HDMI 1"}}],
                                       lambda D: D.nach_einschalten(t, warten=5, takt=0))
        self.assertIsNone(fehler)
        self.assertEqual(gesendet, [
            ("/api/services/media_player/select_source", {"entity_id": "media_player.tv", "source": "HDMI 2"}),
            ("/api/services/webostv/command", {"entity_id": "media_player.tv", "command": "system.launcher/open",
                                               "payload": {"target": "http://10.0.0.5:8888/tv"}})])

    def test_android_und_eigen(self):
        t = self.tv(ha_oeffnen="android")
        _, g = self.mit_ha([{"state": "on", "attributes": {}}], lambda D: D.nach_einschalten(t, warten=0))
        self.assertEqual(g, [("/api/services/androidtv/adb_command", {"entity_id": "media_player.tv",
                              "command": "am start -a android.intent.action.VIEW -d http://10.0.0.5:8888/tv"})])
        t = self.tv(ha_oeffnen="eigen", ha_dienst="script.turn_on", ha_daten='{"variables": {"adresse": "{url}", "tv": "{entity}"}}')
        _, g = self.mit_ha([{"state": "on", "attributes": {}}], lambda D: D.nach_einschalten(t, warten=0))
        self.assertEqual(g, [("/api/services/script/turn_on", {"variables": {"adresse": "http://10.0.0.5:8888/tv", "tv": "media_player.tv"},
                                                              "entity_id": "media_player.tv"})])

    def test_unbekannte_quelle_und_aus(self):
        t = self.tv(ha_quelle="HDMI 3")
        fehler, g = self.mit_ha([{"state": "on", "attributes": {"source_list": ["HDMI 1"]}}] * 3,
                                lambda D: D.nach_einschalten(t, warten=0))
        self.assertEqual((fehler, g), ("unbekannte Quelle", []))
        fehler, g = self.mit_ha([{"state": "off", "attributes": {}}], lambda D: D.nach_einschalten(self.tv(ha_quelle="HDMI 1"), warten=0))
        self.assertEqual((fehler, g), ("nicht bereit", []))

    def test_zustand(self):
        from dienst_ganz import D
        D.zustand["einstellungen"] = E.pruefen({"ha": {"url": "http://ha.local:8123"},
                                                "fernseher": [{"id": "tv", "ha_schalten": "media_player.tv"}]})
        D.schalten_stand["tv"] = {"soll": "an"}
        for roh, erwartet in (("on", "an"), ("standby", "aus"), ("unavailable", "weg")):
            self.mit_ha([{"state": roh, "attributes": {"source": "HDMI 2"}}], lambda D: D.zustand_abfragen())
            self.assertEqual(D.schalten_stand["tv"]["ha"]["zustand"], erwartet)


class FernseherReste0321(unittest.TestCase):
    def test_reste_geloeschter_fernseher(self):
        from dienst_ganz import D
        alt = set(os.listdir(D.DATEN))
        for n in ("render-tv.env", "render-weg.env", "render-laeuft.env", "kette-laeuft.pids"):
            open(os.path.join(D.DATEN, n), "w").close()
        for n in ("chromium-tv", "chromium-weg", "chromium-laeuft", "chromium-tv.alt-20261107"):
            os.makedirs(os.path.join(D.DATEN, n, "Default"), exist_ok=True)
        self.assertEqual(sorted(D.fernseher_reste_entfernen({"tv"})), ["chromium-weg", "render-weg.env"])
        self.assertEqual(sorted(set(os.listdir(D.DATEN)) - alt),
                         ["chromium-laeuft", "chromium-tv", "chromium-tv.alt-20261107", "kette-laeuft.pids",
                          "render-laeuft.env", "render-tv.env"])


    def test_abgebrochene_verbindung_ohne_traceback(self):
        import contextlib, io
        from http.server import BaseHTTPRequestHandler
        from dienst_ganz import D
        srv = D.Server(("127.0.0.1", 0), BaseHTTPRequestHandler)
        try:
            for fehler, gemeldet in ((BrokenPipeError(32, "Broken pipe"), False), (ConnectionResetError(104, "reset"), False),
                                     (ValueError("echt"), True)):
                aus = io.StringIO()
                with contextlib.redirect_stderr(aus):
                    try:
                        raise fehler
                    except Exception:
                        srv.handle_error(None, ("127.0.0.1", 1))
                self.assertEqual("Traceback" in aus.getvalue(), gemeldet, type(fehler).__name__)
        finally:
            srv.server_close()


class Ausgabe038(unittest.TestCase):
    """Seit 0.38: Bildprüfung – schwarz oder stehend (nur mit sichtbarer Uhr), jeweils erst nach 3 Prüfungen."""
    N = 160 * 90

    def test_schwarz_und_bewegt(self):
        import ausgabe as AG
        self.assertTrue(AG.schwarz(bytes(self.N)))
        self.assertTrue(AG.schwarz(bytes([200] * 20) + bytes(self.N - 20)))      # einzelne Punkte zählen nicht
        self.assertFalse(AG.schwarz(bytes([85] * 500) + bytes(self.N - 500)))    # gedimmte Uhr auf Schwarz
        a = bytes([100] * self.N)
        self.assertFalse(AG.bewegt(a, bytes([110] * self.N)))                   # Kodier-Rauschen
        self.assertTrue(AG.bewegt(a, bytes([200] * 10) + a[10:]))

    def test_befunde(self):
        import ausgabe as AG
        p, sw, bild = AG.Pruefer(), bytes(self.N), bytes([90] * 3000) + bytes(self.N - 3000)
        self.assertEqual([p.pruefen("tv", sw, False, False, 0) for _ in range(3)], ["", "", "schwarz"])
        self.assertEqual(p.pruefen("tv", bild, False, False, 0), "ok")
        self.assertEqual([p.pruefen("tv", sw, True, False, 0) for _ in range(4)][-1], "ok")       # Zeitplan „schwarz“
        q = AG.Pruefer()
        self.assertEqual([q.pruefen("tv", bild, False, True, 0) for _ in range(4)], ["ok", "ok", "ok", "steht"])
        r = AG.Pruefer()
        self.assertEqual([r.pruefen("tv", bild, False, False, 0) for _ in range(5)][-1], "ok")    # ohne Uhr darf es stehen
        self.assertEqual(r.pruefen("tv", None, False, False, 0), "ok")                             # kein Bild: Befund bleibt


if __name__ == "__main__":
    unittest.main()
