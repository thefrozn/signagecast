# Verwaltung „Stand vor dem Update“ (seit 0.85): Liste der Stände (nur Version und Zeit), „Wiederherstellen“ ohne Stand
# abgelehnt, im Container: Anfrage-Datei für start.sh und der Dienst endet (Neustart); nicht über MCP/API (wie Updates).
import json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_system as AS          # noqa: E402
import mcp as MCP                # noqa: E402
from meldung import Meldung      # noqa: E402


class Staende(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.p = mock.patch.multiple(AS, STAENDE_LISTE=os.path.join(self.t.name, "staende.json"),
                                     STAND_ANFRAGE=os.path.join(self.t.name, ".stand-wiederherstellen"),
                                     UPDATE_ANFRAGE=os.path.join(self.t.name, "update-anfrage"))
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.t.cleanup()

    def liste(self, eintraege):
        json.dump(eintraege, open(AS.STAENDE_LISTE, "w"))

    def test_nur_version_und_zeit(self):
        self.liste([{"name": "0.84.0-x", "version": "0.84.0", "zeit": 100, "programm": True, "pfad": "/geheim"},
                    {"name": "0.83.0-x", "version": "0.83.0", "zeit": 50, "programm": True}, {"version": "0.82.0", "zeit": 1}])
        self.assertEqual(AS.staende(), [{"version": "0.84.0", "zeit": 100}, {"version": "0.83.0", "zeit": 50}])
        info = AS.update_info()
        self.assertEqual((info["vorher"], len(info["staende"])), ("0.84.0", 2))

    def test_ohne_liste(self):
        self.assertEqual(AS.staende(), [])
        self.assertIsNone(AS.update_info()["vorher"])

    def test_ohne_stand_abgelehnt(self):
        with mock.patch.object(AS, "updates_moeglich", return_value=True), self.assertRaises(Meldung) as f:
            AS.update_anfragen("zurueck")
        self.assertEqual(f.exception.code, "upd_kein_stand")
        self.assertFalse(os.path.exists(AS.UPDATE_ANFRAGE))

    def test_lxc_legt_anfrage_ab(self):
        self.liste([{"version": "0.84.0", "zeit": 100}])
        with mock.patch.object(AS, "updates_moeglich", return_value=True), mock.patch.object(AS, "update_status", return_value={}):
            AS.update_anfragen("zurueck")
        self.assertEqual(open(AS.UPDATE_ANFRAGE).read(), "zurueck")

    def test_container_anfrage_und_neustart(self):
        self.liste([{"version": "vor 0.85", "zeit": 100}])
        with mock.patch.object(AS, "CONTAINER", True), mock.patch.object(AS.threading, "Timer") as timer:
            AS.update_anfragen("zurueck")
        self.assertTrue(os.path.exists(AS.STAND_ANFRAGE))
        self.assertEqual(timer.call_args[0][0], 2)                      # Dienst endet nach der Antwort (Neustart durch Docker)
        timer.return_value.start.assert_called_once()
        os.unlink(AS.STAND_ANFRAGE)
        self.liste([])
        with mock.patch.object(AS, "CONTAINER", True), self.assertRaises(Meldung):
            AS.update_anfragen("zurueck")
        self.assertFalse(os.path.exists(AS.STAND_ANFRAGE))

    def test_container_andere_aktionen_weiter_abgelehnt(self):
        with mock.patch.object(AS, "CONTAINER", True), self.assertRaises(Meldung) as f:
            AS.update_anfragen("signagecast")
        self.assertEqual(f.exception.code, "upd_container")

    def test_nicht_ueber_mcp(self):
        """Wie Updates und Sicherungen: kein MCP-Werkzeug, das Updates anfragt oder einen Stand wiederherstellt."""
        import api_v1 as API
        for name in MCP.WERKZEUGE:
            self.assertFalse(any(w in name for w in ("software_update", "updates", "rollback", "state_before", "downgrade")), name)
        self.assertNotIn("/api/updates", open(MCP.__file__, encoding="utf-8").read())
        self.assertFalse([r for r in API.ROUTEN if r[1].startswith(("/updates", "/aktualis", "/stand"))])


class Werkzeug(unittest.TestCase):
    def test_docker_image_hat_jedes_werkzeug_von_start_sh(self):
        """Release-Test 0.85: start.sh rief werkzeug/stand.py auf, das Image enthielt es nicht – der Container startete nicht."""
        import re
        wurzel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        start = open(os.path.join(wurzel, "docker", "start.sh"), encoding="utf-8").read()
        docker = open(os.path.join(wurzel, "Dockerfile"), encoding="utf-8").read()
        kopiert = re.findall(r"^COPY (\S+(?: \S+)*) /opt/signagecast/?(\S*)$", docker, re.M)
        ziele = {z if z else q for *qs, z in kopiert for q in qs[0].split()}
        for pfad in sorted(set(re.findall(r"/opt/signagecast/([\w/.-]+\.(?:py|sh))", start))):
            self.assertTrue(any(pfad == z or pfad.startswith(z.rstrip("/") + "/") for z in ziele if z), pfad)


if __name__ == "__main__":
    unittest.main()
