# Tests „Stand vor dem Update“ (seit 0.85, werkzeug/stand.py): anlegen, wiederherstellen – Daten exakt wie vorher –,
# zwei Stände, Platzprüfung, Hardlinks, Links im Datenordner, Ordner als Einhängepunkt (Docker-Volume).
import json, os, sqlite3, sys, tempfile, unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "werkzeug"))
import stand as ST  # noqa: E402


def schnappschuss(ordner, ohne=()):
    """Alle Dateien (Inhalt) und Links unter ordner -> dict; die Datenbank als Tabelleninhalt."""
    aus = {}
    for wurzel, ordner_, dateien in os.walk(ordner, followlinks=False):
        rel = os.path.relpath(wurzel, ordner)
        ordner_[:] = [o for o in ordner_ if os.path.join(rel, o).lstrip("./") not in ohne and not os.path.islink(os.path.join(wurzel, o))]
        for d in dateien + [o for o in os.listdir(wurzel) if os.path.islink(os.path.join(wurzel, o)) and os.path.isdir(os.path.join(wurzel, o))]:
            p = os.path.join(wurzel, d)
            r = os.path.normpath(os.path.join(rel, d))
            if r in ohne or d.endswith(("-wal", "-shm")):
                continue
            if os.path.islink(p):
                aus[r] = "-> " + os.readlink(p)
            elif d.endswith(".db"):
                con = sqlite3.connect(p)
                aus[r] = {t: con.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
                          for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY 1")}
                con.close()
            else:
                aus[r] = open(p, "rb").read()
    return aus


class Grund(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        w = self.t.name
        self.daten, self.etc, self.prog, self.basis = (os.path.join(w, n) for n in ("daten", "etc", "prog", "staende"))
        for o in (self.daten, self.etc, self.prog):
            os.makedirs(o)
        os.makedirs(os.path.join(self.daten, "galerie", "a1"))
        os.makedirs(os.path.join(self.daten, "chromium", "Default"))
        os.makedirs(os.path.join(self.daten, "run"))
        self.schreiben("galerie/a1/1111111111111111.jpg", b"BILD" * 1000)
        self.schreiben("streams.json", b'{"a": 1}')
        self.schreiben("chromium/Default/Cookies", b"cache-alt")
        self.schreiben("aktualisierung.json", b'{"phase": "ok"}')
        os.symlink("/etc/passwd", os.path.join(self.daten, "link"))
        con = sqlite3.connect(os.path.join(self.daten, "signagecast.db"))
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("CREATE TABLE playlist (id TEXT PRIMARY KEY, name TEXT)")
        con.execute("INSERT INTO playlist VALUES ('p1', 'Frühling')")
        con.commit()
        con.close()
        open(os.path.join(self.etc, "einstellungen.json"), "w").write('{"sprache": "de"}')
        open(os.path.join(self.prog, "VERSION"), "w").write("0.84.0")

    def tearDown(self):
        self.t.cleanup()

    def schreiben(self, rel, roh):
        p = os.path.join(self.daten, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(roh)

    def anlegen(self, version="0.84.0", programm=True):
        return ST.anlegen(self.basis, version, self.prog if programm else None, self.daten, self.etc)

    def zurueck(self, name=None, programm=True):
        return ST.wiederherstellen(self.basis, name, self.prog if programm else None, self.daten, self.etc)


class Anlegen(Grund):
    def test_exakt_wie_vor_dem_update(self):
        vorher = (schnappschuss(self.daten, ("chromium", "run", "aktualisierung.json")), schnappschuss(self.etc), schnappschuss(self.prog))
        self.anlegen()
        # „Update“: neue Version ändert alles – neue Playlist, Migration, neue/gelöschte Dateien, Einstellungen, Programm
        con = sqlite3.connect(os.path.join(self.daten, "signagecast.db"))
        con.execute("INSERT INTO playlist VALUES ('p2', 'Sommer')")
        con.execute("CREATE TABLE neu (x)")
        con.commit()
        con.close()
        os.unlink(os.path.join(self.daten, "galerie/a1/1111111111111111.jpg"))
        self.schreiben("galerie/a1/2222222222222222.jpg", b"NEU")
        self.schreiben("streams.json", b'{"a": 2}')
        self.schreiben("chromium/Default/Cookies", b"cache-neu")
        open(os.path.join(self.etc, "einstellungen.json"), "w").write('{"sprache": "en"}')
        open(os.path.join(self.prog, "VERSION"), "w").write("0.85.0")
        m = self.zurueck()
        self.assertEqual(m["version"], "0.84.0")
        nachher = (schnappschuss(self.daten, ("chromium", "run", "aktualisierung.json")), schnappschuss(self.etc), schnappschuss(self.prog))
        self.assertEqual(nachher, vorher)                                     # Daten, Einstellungen, Programm exakt
        self.assertEqual(nachher[0]["signagecast.db"]["playlist"], [("p1", "Frühling")])   # „Sommer“ ist weg (gewollt)
        # Caches und laufende Status-Dateien bleiben die aktuellen
        self.assertEqual(open(os.path.join(self.daten, "chromium/Default/Cookies"), "rb").read(), b"cache-neu")
        self.assertTrue(os.path.exists(os.path.join(self.daten, "aktualisierung.json")))
        self.assertEqual(ST._staende(self.basis), [])                         # verbraucht
        self.assertFalse([n for n in os.listdir(self.t.name) if n.endswith((".stand", ".fehlgeschlagen"))])

    def test_medien_als_hardlink_ohne_platz(self):
        n = self.anlegen()
        q = os.path.join(self.daten, "galerie/a1/1111111111111111.jpg")
        z = os.path.join(self.basis, n, "daten/galerie/a1/1111111111111111.jpg")
        self.assertEqual(os.stat(q).st_ino, os.stat(z).st_ino)
        self.assertNotEqual(os.stat(os.path.join(self.daten, "streams.json")).st_ino,
                            os.stat(os.path.join(self.basis, n, "daten/streams.json")).st_ino)   # kleine Dateien: Kopie

    def test_caches_nicht_im_stand(self):
        n = self.anlegen()
        self.assertFalse(os.path.exists(os.path.join(self.basis, n, "daten/chromium")))
        self.assertFalse(os.path.exists(os.path.join(self.basis, n, "daten/aktualisierung.json")))

    def test_link_bleibt_link(self):
        n = self.anlegen()
        self.assertEqual(os.readlink(os.path.join(self.basis, n, "daten/link")), "/etc/passwd")   # nie gefolgt

    def test_zwei_staende_und_aeltere_weg(self):
        for v in ("0.82.0", "0.83.0", "0.84.0"):
            with mock.patch.object(ST.time, "time", return_value=1_800_000_000 + int(v[2:4])), \
                 mock.patch.object(ST.time, "strftime", return_value=v):
                self.anlegen(v)
        self.assertEqual([s["version"] for s in ST._staende(self.basis)], ["0.84.0", "0.83.0"])
        self.assertEqual(sorted(os.listdir(self.basis)), ["0.83.0-0.83.0", "0.84.0-0.84.0"])
        # Wiederherstellen verbraucht den neuesten – der nächste führt zum älteren
        self.assertEqual(self.zurueck()["version"], "0.84.0")
        self.assertEqual([s["version"] for s in ST._staende(self.basis)], ["0.83.0"])

    def test_zu_wenig_platz(self):
        with mock.patch.object(ST, "RESERVE", 10 ** 18), self.assertRaises(SystemExit) as f:
            self.anlegen()
        self.assertIn("zu wenig Platz", str(f.exception))
        self.assertEqual(os.listdir(self.basis), [])                         # nichts Halbes bleibt

    def test_ohne_stand(self):
        with self.assertRaises(SystemExit) as f:
            self.zurueck()
        self.assertIn("kein Stand", str(f.exception))

    def test_veraenderter_hardlink_wird_erkannt(self):
        self.anlegen()
        with open(os.path.join(self.daten, "galerie/a1/1111111111111111.jpg"), "r+b") as f:   # an Ort und Stelle beschrieben
            f.write(b"XXXX")
        os.utime(os.path.join(self.daten, "galerie/a1/1111111111111111.jpg"), ns=(1, 1))
        with self.assertRaises(SystemExit) as f:
            self.zurueck()
        self.assertIn("nicht mehr vollständig", str(f.exception))
        self.assertEqual(len(ST._staende(self.basis)), 1)                     # nichts verändert, Stand bleibt

    def test_liste_fuer_die_verwaltung(self):
        self.anlegen()
        ziel = os.path.join(self.daten, "staende.json")
        ST.liste_ablegen(self.basis, ziel)
        liste = json.load(open(ziel))
        self.assertEqual([(x["version"], x["programm"]) for x in liste], [("0.84.0", True)])
        self.assertNotIn("dateien", liste[0])
        self.assertEqual(oct(os.stat(ziel).st_mode & 0o777), "0o644")

    def test_einhaengepunkt_tauscht_den_inhalt(self):
        """Docker: /data ist das Volume selbst (kein Umbenennen möglich) und /etc/signagecast liegt darin."""
        etc = os.path.join(self.daten, "config")
        os.makedirs(etc)
        open(os.path.join(etc, "einstellungen.json"), "w").write('{"v": 1}')
        n = ST.anlegen(self.basis, "0.84.0", None, self.daten, etc)
        self.assertFalse(os.path.exists(os.path.join(self.basis, n, "daten/config")))   # Einstellungen nur einmal, unter etc
        open(os.path.join(etc, "einstellungen.json"), "w").write('{"v": 2}')
        self.schreiben("streams.json", b"neu")
        echt = os.path.ismount
        with mock.patch.object(ST.os.path, "ismount", side_effect=lambda p: p == self.daten or echt(p)):
            ST.wiederherstellen(self.basis, None, None, self.daten, etc)
        self.assertEqual(json.load(open(os.path.join(etc, "einstellungen.json"))), {"v": 1})
        self.assertEqual(open(os.path.join(self.daten, "streams.json"), "rb").read(), b'{"a": 1}')
        self.assertFalse([x for x in os.listdir(self.daten) if x.startswith(".stand")])

    def test_kein_rueckbau_mehr(self):
        """Seit 0.85 gibt es keine Rückwärts-Migrationen: Downgrades nur über den Stand vor dem Update."""
        wurzel = os.path.join(HIER, "..")
        self.assertFalse(os.path.exists(os.path.join(wurzel, "werkzeug", "db_rueckbau.py")))
        for n in ("app/datenbank.py", "app/umzug.py", "werkzeug/aktualisieren.sh"):
            q = open(os.path.join(wurzel, n), encoding="utf-8").read()
            self.assertNotIn("RUECKBAU", q, n)
            self.assertNotIn("def rueckbau", q, n)
            self.assertNotIn("db_rueckbau", q, n)


if __name__ == "__main__":
    unittest.main()
