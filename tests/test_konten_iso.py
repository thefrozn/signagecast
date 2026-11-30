# Installations-ISO (seit 0.81.1): der Installer legt nur Salz und Hash des tvadmin-Passworts ab (iso/zugang-hash.py),
# installieren.sh legt daraus den ersten Zugang an (konten.anlegen_mit_hash). Hash und Runden müssen zu konten.py passen.
import json, os, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import konten as K              # noqa: E402
from meldung import Meldung     # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HASH = os.path.join(WURZEL, "iso", "zugang-hash.py")


def iso_zugang(pw):
    r = subprocess.run([sys.executable, "-I", HASH], input=pw, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


class IsoZugang(unittest.TestCase):
    def setUp(self):
        self.alt = K.PFAD
        K.PFAD = os.path.join(tempfile.mkdtemp(), "verwaltung.json")
        self.vorher = K._lesen()
        K._schreiben([])

    def tearDown(self):
        K._schreiben(self.vorher)
        K.PFAD = self.alt

    def test_installer_passwort_gilt_auf_19090(self):
        z = iso_zugang("Mein-Passwort-9")
        self.assertNotIn("Mein-Passwort-9", json.dumps(z))           # kein Klartext in der Datei
        self.assertEqual(z["runden"], K.RUNDEN)
        self.assertEqual(K.anlegen_mit_hash(z), "tvadmin")
        self.assertEqual(K.pruefen("tvadmin", "Mein-Passwort-9"), "tvadmin")
        self.assertIsNone(K.pruefen("tvadmin", "falsch-falsch"))
        self.assertEqual(K.liste()[0]["rolle"], K.R.STANDARD)
        self.assertFalse(K.liste()[0]["startpasswort"])

    def test_nur_ohne_vorhandene_zugaenge(self):
        K.anlegen("anna", "AnnasPasswort1")
        with self.assertRaises(Meldung):
            K.anlegen_mit_hash(iso_zugang("Mein-Passwort-9"))
        self.assertIsNone(K.pruefen("tvadmin", "Mein-Passwort-9"))

    def test_kaputte_daten_abgewiesen(self):
        z = iso_zugang("Mein-Passwort-9")
        for falsch in ({**z, "runden": 1000}, {**z, "salz": "xyz"}, {**z, "hash": "00"}, {**z, "name": "Böse Name"}, {}):
            with self.assertRaises(Meldung):
                K.anlegen_mit_hash(falsch)
        self.assertFalse(K.vorhanden())


if __name__ == "__main__":
    unittest.main()
