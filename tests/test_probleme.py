# UI-Regel Punkt 21 „Seitenpanel“ (seit 0.88): /api/probleme liefert je Ding das Problem fürs Warnsymbol – mit der
# Adresse der eigentlichen Ursache (z. B. Datenquelle → kaputter Speicherort), ohne Schlüssel oder Passwörter.
# Dazu das Feld "problem" in den MCP-/API-Listen.
import copy, json, os, sys, tempfile, types, unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_system as AS          # noqa: E402
import mcp as MCP                # noqa: E402

SCHLUESSEL = "AIzaGeheimGeheimGeheimGeheimGeheim12345"


class Probleme(unittest.TestCase):
    def lauf(self, e, orte=(), zustand_orte=None, quell_status=None, einspieler=None, api=None, geraete=(), offline=(),
             eingebunden=True, abgleich=None):
        orte_obj = types.SimpleNamespace(orte=list(orte), zustand=zustand_orte or {})
        pl = types.SimpleNamespace(daten={"geraete": list(geraete)}, gesehen=lambda i: True, online=lambda i: i not in offline)
        z = dict(AS.zustand)
        z["einspieler"] = einspieler or {}
        with mock.patch.object(AS, "ORTE", orte_obj), mock.patch.object(AS, "PL", pl), \
                mock.patch.object(AS.USBS, "eingebunden", lambda a: eingebunden), \
                mock.patch.object(AS, "qn", types.SimpleNamespace(status=lambda: quell_status or {})), \
                mock.patch.object(AS, "streams", types.SimpleNamespace(status={"api": api or {}})), \
                mock.patch.object(AS, "abgleich_status", lambda i: (abgleich or {}).get(i)), \
                mock.patch.object(AS, "zustand", z):
            return AS.probleme(e)

    def einst(self):
        e = copy.deepcopy(AS.einst())
        e["quellen"], e["einspieler"], e["kategorien"] = [], [], []
        e["galerie"] = {"ordner": []}
        e["suche"] = dict(e["suche"], api_schluessel="")
        return e

    def test_ohne_probleme_leer(self):
        self.assertEqual(self.lauf(self.einst()), {})

    def test_quelle_zeigt_auf_kaputten_speicherort(self):
        e = self.einst()
        e["quellen"] = [{"id": "q1", "aktiv": True, "herkunft": "speicherort", "speicherort": {"ort": "nas"}},
                        {"id": "q2", "aktiv": True, "herkunft": "url"}, {"id": "q3", "aktiv": False}]
        p = self.lauf(e, orte=[{"id": "nas", "art": "smb", "adresse": "//x/y"}],
                      zustand_orte={"nas": {"ok": False, "fehler_m": {"code": "so_anmeldung"}}},
                      quell_status={"q1": {"fehler": "nicht lesbar"}, "q2": {"fehler": "HTTP 404"}, "q3": {"fehler": "aus"}})
        self.assertEqual(p["speicherort:nas"]["ursache"], "speicherorte/nas")
        self.assertEqual(p["quelle:q1"]["ursache"], "speicherorte/nas")      # Ursache, nicht die Quelle selbst
        self.assertEqual(p["quelle:q2"]["ursache"], "quellen/q2")
        self.assertNotIn("quelle:q3", p)                                     # ausgeschaltet: kein Problem

    def test_usb_abgezogen_und_galerie(self):
        e = self.einst()
        e["galerie"] = {"ordner": [{"id": "g1", "quelle": {"ort": "stick"}}, {"id": "g2", "quelle": {"ort": "nas"}}]}
        p = self.lauf(e, orte=[{"id": "stick", "art": "usb", "adresse": "uuid"}], eingebunden=False,
                      abgleich={"g2": {"fehler_m": {"code": "so_weg"}}})
        self.assertEqual(p["speicherort:stick"]["fehler_m"]["code"], "so_usb_fehlt")
        self.assertEqual(p["galerie:g1"]["ursache"], "speicherorte/stick")
        self.assertEqual(p["galerie:g2"]["ursache"], "galerie/g2")

    def test_einspieler_und_geraet(self):
        e = self.einst()
        e["einspieler"] = [{"id": "ts", "aktiv": True}]
        p = self.lauf(e, einspieler={"ts": {"fehler": "Abruf fehlgeschlagen"}}, geraete=[{"id": "pi1"}, {"id": "pi2"}], offline={"pi2"})
        self.assertEqual(p["einspieler:ts"]["ursache"], "einspieler/ts")
        self.assertEqual(p["geraet:pi2"]["fehler_m"]["code"], "pr_offline")
        self.assertNotIn("geraet:pi1", p)

    def test_youtube_schluessel_ohne_schluessel_im_text(self):
        e = self.einst()
        e["suche"]["api_schluessel"] = SCHLUESSEL
        e["kategorien"] = [{"id": "tiere", "begriffe": ["wildlife live"]}, {"id": "leer"}]
        p = self.lauf(e, api={"fehler": "accessNotConfigured"})
        self.assertEqual(p["schluessel:youtube"]["fehler_m"]["code"], "yt_nicht_aktiviert")
        self.assertEqual(p["schluessel:youtube"]["ursache"], "automatik")
        self.assertEqual(p["kategorie:tiere"]["ursache"], "automatik")
        self.assertNotIn("kategorie:leer", p)
        self.assertNotIn(SCHLUESSEL, json.dumps(p))
        # vorübergehende Fehler (zu viele Anfragen, Netz) sind kein Problem des Schlüssels
        self.assertEqual(self.lauf(e, api={"fehler": "rateLimitExceeded"}), {})
        # ohne Schlüssel keine Warnung, auch wenn ein alter Fehler im Zustand steht
        e["suche"]["api_schluessel"] = ""
        self.assertEqual(self.lauf(e, api={"fehler": "keyInvalid"}), {})


class ListenFeld(unittest.TestCase):
    def test_problem_feld(self):
        pr = {"quelle:q1": {"text": "kaputt", "fehler_m": None, "ursache": "speicherorte/nas"}}
        self.assertEqual(MCP.problem_von(pr, "quelle", "q1"), {"text": "kaputt", "cause": "speicherorte/nas"})
        self.assertIsNone(MCP.problem_von(pr, "quelle", "q2"))

    def test_listen_haben_problem(self):
        def get(pfad, **k):
            return {"/api/probleme": {"probleme": {"einspieler:ts": {"text": "x", "ursache": "einspieler/ts"},
                                                   "geraet:pi": {"text": "offline", "ursache": "player/pi"}}},
                    "/api/einspieler": {"einspieler": [{"id": "ts"}], "stand": {}},
                    "/api/player": {"geraete": [{"id": "pi", "name": "Pi"}]}}[pfad]
        with mock.patch.object(MCP, "get", get):
            self.assertEqual(MCP.w_list_clips({})[0]["problem"], {"text": "x", "cause": "einspieler/ts"})
            self.assertEqual(MCP.w_list_players({})[0]["problem"], {"text": "offline", "cause": "player/pi"})

    def test_ohne_dienst_kein_absturz(self):
        def get(pfad, **k):
            raise MCP.Fehler("weg")
        with mock.patch.object(MCP, "get", get):
            self.assertEqual(MCP.probleme_holen(), {})


if __name__ == "__main__":
    unittest.main()
