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
        name, _, fd = ST.anlegen(self.basis, version, self.prog if programm else None, self.daten, self.etc)
        os.close(fd)
        return name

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
        with mock.patch.object(ST, "RESERVE", 10 ** 18), self.assertRaises(ST.Abbruch) as f:
            self.anlegen()
        self.assertIn("zu wenig Platz", str(f.exception))
        self.assertEqual(os.listdir(self.basis), [])                         # nichts Halbes bleibt

    def test_ohne_stand(self):
        with self.assertRaises(ST.Abbruch) as f:
            self.zurueck()
        self.assertIn("kein Stand", str(f.exception))

    def test_veraenderter_hardlink_wird_erkannt(self):
        self.anlegen()
        with open(os.path.join(self.daten, "galerie/a1/1111111111111111.jpg"), "r+b") as f:   # an Ort und Stelle beschrieben
            f.write(b"XXXX")
        os.utime(os.path.join(self.daten, "galerie/a1/1111111111111111.jpg"), ns=(1, 1))
        with self.assertRaises(ST.Abbruch) as f:
            self.zurueck()
        self.assertIn("nicht mehr vollständig", str(f.exception))
        self.assertEqual(len(ST._staende(self.basis)), 1)                     # nichts verändert, Stand bleibt

    def test_liste_fuer_die_verwaltung(self):
        self.anlegen()
        ziel = os.path.join(self.daten, "staende.json")
        ST.liste_ablegen(self.basis, ziel)                                    # (auch mit festem Pfad /proc/self/fd/N)
        liste = json.load(open(ziel))
        self.assertEqual([(x["version"], x["programm"]) for x in liste], [("0.84.0", True)])
        self.assertNotIn("dateien", liste[0])
        self.assertEqual(oct(os.stat(ziel).st_mode & 0o777), "0o644")

    def test_einhaengepunkt_tauscht_den_inhalt(self):
        """Docker: /data ist das Volume selbst (kein Umbenennen möglich) und /etc/signagecast liegt darin."""
        etc = os.path.join(self.daten, "config")
        os.makedirs(etc)
        open(os.path.join(etc, "einstellungen.json"), "w").write('{"v": 1}')
        n, _, fd = ST.anlegen(self.basis, "0.84.0", None, self.daten, etc)
        os.close(fd)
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


class Nachpruefung085(Grund):
    """Funde der unabhängigen Prüfung vor 0.85 – je ein Test, der vorher fehlschlug."""

    def test_getauschter_ordner_beim_wiederherstellen(self):
        """Ein Ordner im neuen Baum wird während des Laufs gegen einen Link getauscht: nichts landet woanders."""
        self.anlegen()
        draussen = os.path.join(self.t.name, "draussen")
        os.makedirs(draussen)
        echt = ST._unter
        getauscht = []

        def unter(fd, rel, anlegen=False, modus=0o700):
            if rel == "galerie/a1" and not getauscht:
                p = f"/proc/self/fd/{fd}/galerie"
                os.rename(os.path.join(p, "a1"), os.path.join(p, "a1-weg"))
                os.symlink(draussen, os.path.join(p, "a1"))
                getauscht.append(1)
            return echt(fd, rel, anlegen, modus)
        with mock.patch.object(ST, "_unter", side_effect=unter), self.assertRaises(OSError):
            self.zurueck()
        self.assertEqual(getauscht, [1])
        self.assertEqual(os.listdir(draussen), [])                           # root hat nicht durch den Link geschrieben
        self.assertEqual(len(ST._staende(self.basis)), 1)                    # Stand bleibt, Daten unverändert
        self.assertTrue(os.path.exists(os.path.join(self.daten, "galerie/a1/1111111111111111.jpg")))

    def test_getauschter_ordner_beim_anlegen(self):
        """Ein Unterordner des Datenordners ist ein Link auf fremde Dateien: nie hinein."""
        fremd = os.path.join(self.t.name, "fremd")
        os.makedirs(fremd)
        open(os.path.join(fremd, "geheim"), "w").write("x")
        os.rename(os.path.join(self.daten, "galerie"), os.path.join(self.daten, "galerie-x"))
        os.symlink(fremd, os.path.join(self.daten, "galerie"))
        n = self.anlegen()
        self.assertTrue(os.path.islink(os.path.join(self.basis, n, "daten/galerie")))   # als Link gesichert
        self.assertFalse(os.path.exists(os.path.join(self.basis, n, "daten/galerie-x/../galerie/geheim"))
                         and not os.path.islink(os.path.join(self.basis, n, "daten/galerie")))

    def test_basis_fremd_lesbar_abgelehnt(self):
        os.makedirs(self.basis)
        os.chmod(self.basis, 0o755)
        with self.assertRaises(ST.Abbruch):
            self.anlegen()

    def test_basis_link_abgelehnt(self):
        ziel = os.path.join(self.t.name, "anderswo")
        os.makedirs(ziel, mode=0o700)
        os.symlink(ziel, self.basis)
        with self.assertRaises(ST.Abbruch):
            self.anlegen()

    def test_pfad_mit_punkten_abgelehnt(self):
        n = self.anlegen()
        p = os.path.join(self.basis, n, "stand.json")
        m = json.load(open(p))
        m["dateien"]["daten"]["../../ausserhalb"] = [1, 0, "k"]
        json.dump(m, open(p, "w"))
        with self.assertRaises(ST.Abbruch) as f:
            self.zurueck()
        self.assertIn("ungültiger Pfad", str(f.exception))
        for rel in ("/abs", "a/../b", "a//b", ".", "a/./b"):
            self.assertFalse(ST._rel_ok(rel), rel)
        self.assertTrue(ST._rel_ok("galerie/a1/x.jpg"))

    def test_halber_stand_zaehlt_nicht(self):
        self.anlegen()
        os.makedirs(os.path.join(self.basis, "0.85.0-99999999-999999.neu"))  # hart abgebrochenes Anlegen
        self.assertEqual([s["version"] for s in ST._staende(self.basis)], ["0.84.0"])
        a = open(os.path.join(HIER, "..", "werkzeug", "aktualisieren.sh"), encoding="utf-8").read()
        self.assertNotIn('ls -t "$STAENDE"', a)                               # nur vollständige Stände vergleichen
        self.assertIn("neuester_stand", a)

    def test_liste_ueber_dateisystemgrenzen(self):
        if not os.path.isdir("/dev/shm"):
            self.skipTest("kein /dev/shm")
        anders = tempfile.mkdtemp(dir="/dev/shm")
        try:
            os.chmod(anders, 0o700)
            basis = os.path.join(anders, "staende")
            with mock.patch.object(ST, "RESERVE", 0), mock.patch.object(ST, "platz_pruefen"):   # /dev/shm ist z. B. in CI
                n, bpfad, fd = ST.anlegen(basis, "0.84.0", None, self.daten, self.etc)        # nur 64 MB (Platz: eigener Test)
            try:
                ST.liste_ablegen(bpfad, os.path.join(self.daten, "staende.json"))
            finally:
                os.close(fd)
            self.assertEqual(json.load(open(os.path.join(self.daten, "staende.json")))[0]["version"], "0.84.0")
        finally:
            import shutil
            shutil.rmtree(anders, ignore_errors=True)

    def test_anderes_dateisystem_zaehlt_medien(self):
        fd = os.open(self.daten, os.O_RDONLY | os.O_DIRECTORY)
        try:
            ohne = ST._bedarf(fd, "", ST._ausgelassen, False, ST._uids())
            mit = ST._bedarf(fd, "", ST._ausgelassen, True, ST._uids())
        finally:
            os.close(fd)
        self.assertEqual(mit - ohne, 4000)                                    # das Galeriebild

    def test_stromausfall_beim_tausch(self):
        """Nach dem Umbenennen des alten Ordners, vor dem Einsetzen des neuen: der nächste Start bringt es zu Ende."""
        self.anlegen()
        self.schreiben("streams.json", b"neu")
        echt = ST.os.rename
        zaehler = []

        def rename(a, b, *k, **kw):
            if isinstance(a, str) and a.endswith(".stand") and not kw:
                zaehler.append(1)
                raise KeyboardInterrupt("Strom weg")                       # nach rename(alt, weg)
            return echt(a, b, *k, **kw)
        with mock.patch.object(ST.os, "rename", side_effect=rename), self.assertRaises(KeyboardInterrupt):
            self.zurueck()
        self.assertFalse(os.path.exists(self.daten))                          # genau der gefährliche Moment
        self.assertTrue(os.path.exists(os.path.join(self.basis, "tausch.json")))
        fd, bpfad = ST._basis(self.basis, False)
        try:
            self.assertTrue(ST.reparieren_pfad(bpfad))
        finally:
            os.close(fd)
        self.assertEqual(open(os.path.join(self.daten, "streams.json"), "rb").read(), b'{"a": 1}')
        self.assertFalse(os.path.exists(os.path.join(self.basis, "tausch.json")))
        self.assertFalse([n for n in os.listdir(self.t.name) if n.endswith((".stand", ".fehlgeschlagen"))])

    def test_stromausfall_im_einhaengepunkt(self):
        etc = os.path.join(self.daten, "config")
        os.makedirs(etc)
        open(os.path.join(etc, "einstellungen.json"), "w").write('{"v": 1}')
        n, _, fd = ST.anlegen(self.basis, "0.84.0", None, self.daten, etc)
        os.close(fd)
        self.schreiben("streams.json", b"neu")
        echt_ism, echt_ren = os.path.ismount, ST.os.rename
        zahl = []

        def rename(a, b, *k, **kw):
            if kw.get("src_dir_fd") is not None and a == "streams.json" and len(zahl) == 0:
                zahl.append(1)
                if any("stand-neu" in os.readlink(f"/proc/self/fd/{kw['src_dir_fd']}") for _ in [0]):
                    raise KeyboardInterrupt("Strom weg")
            return echt_ren(a, b, *k, **kw)
        with mock.patch.object(ST.os.path, "ismount", side_effect=lambda p: p == self.daten or echt_ism(p)):
            with mock.patch.object(ST.os, "rename", side_effect=rename):
                try:
                    ST.wiederherstellen(self.basis, None, None, self.daten, etc)
                except KeyboardInterrupt:
                    pass
            fd, bpfad = ST._basis(self.basis, False)
            try:
                ST.reparieren_pfad(bpfad)
            finally:
                os.close(fd)
        self.assertEqual(open(os.path.join(self.daten, "streams.json"), "rb").read(), b'{"a": 1}')
        self.assertEqual(json.load(open(os.path.join(etc, "einstellungen.json"))), {"v": 1})
        self.assertFalse([x for x in os.listdir(self.daten) if x.startswith(".stand")])

    def test_medien_nie_an_ort_und_stelle(self):
        """Erneuter Upload und Einspielen einer Sicherung ersetzen Dateien – der Stand (Hardlink) bleibt unverändert."""
        wurzel = os.path.join(HIER, "..", "app")
        for datei in ("api_medien.py", "api_sicherung.py"):
            q = open(os.path.join(wurzel, datei), encoding="utf-8").read()
            for ordner in ("BILDER", "MEDIEN", "PDF_ORDNER", "Q.DATEIEN"):
                self.assertNotRegex(q, r"open\(os\.path\.join\(" + ordner.replace(".", r"\.") + r"[^\n]*\"wb\"", (datei, ordner))

    def test_wal_aenderungen_im_stand(self):
        """Nachprüfung 0.85: der Dienst endet ohne Checkpoint – die letzten Änderungen stehen nur in -wal. Sie müssen im
        Stand sein (vorher: Kopie ohne sie, nach dem Wiederherstellen fehlten Zugänge/Playlists der letzten Zeit)."""
        con = sqlite3.connect(os.path.join(self.daten, "signagecast.db"))
        con.execute("PRAGMA wal_autocheckpoint=0")
        con.execute("INSERT INTO playlist VALUES ('p9', 'nur im WAL')")
        con.execute("CREATE TABLE spaet (x)")
        con.commit()                                                   # Verbindung bleibt offen: wie os._exit
        self.assertGreater(os.path.getsize(os.path.join(self.daten, "signagecast.db-wal")), 0)
        n = self.anlegen()
        con.close()
        self.assertFalse(os.path.exists(os.path.join(self.basis, n, "daten/signagecast.db-wal")))   # eingearbeitet
        self.schreiben("streams.json", b"neu")
        self.zurueck()
        c = sqlite3.connect(os.path.join(self.daten, "signagecast.db"))
        self.assertEqual(c.execute("SELECT name FROM playlist ORDER BY id").fetchall(), [("Frühling",), ("nur im WAL",)])
        self.assertEqual(c.execute("SELECT count(*) FROM sqlite_master WHERE name = 'spaet'").fetchone()[0], 1)
        c.close()

    def test_dienst_schliesst_datenbank_beim_beenden(self):
        d = open(os.path.join(HIER, "..", "app", "dienst.py"), encoding="utf-8").read()
        beenden = d[d.index("def beenden("):d.index("os._exit(0)", d.index("def beenden("))]
        self.assertIn("DB.schliessen()", beenden)

    def test_getauschter_neuer_ordner_beim_tausch(self):
        """Einhängepunkt: .stand-neu wird zwischen Bauen und Tausch gegen einen anderen Ordner getauscht -> Abbruch."""
        self.anlegen()
        echt_ism, echt_t = os.path.ismount, ST._tauschen

        def tauschen(bpfad, protokoll):
            neu = os.path.join(self.daten, ".stand-neu")
            os.rename(neu, neu + "-weg")
            os.mkdir(neu, 0o700)
            open(os.path.join(neu, "fremd"), "w").write("x")
            return echt_t(bpfad, protokoll)
        with mock.patch.object(ST.os.path, "ismount", side_effect=lambda p: p == self.daten or echt_ism(p)), \
             mock.patch.object(ST, "_tauschen", side_effect=tauschen), self.assertRaises(ST.Abbruch):
            self.zurueck(programm=False)
        self.assertFalse(os.path.exists(os.path.join(self.daten, "fremd")))


if __name__ == "__main__":
    unittest.main()
