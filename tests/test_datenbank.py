# Tests für SignageCast – Datenbank (seit 0.79): WAL, Fremdschlüssel, Schema-Versionen und Migrationen, Abbruch mitten in
# einer Schreibtransaktion, beschädigte Datei, Sicherung (Backup-API), Übernahme in einer Transaktion, zwei Prozesse.
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import os, sqlite3, stat, subprocess, sys, tempfile, textwrap, unittest

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
sys.path.insert(0, APP)
import datenbank as DB   # noqa: E402


class Basis(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.p = os.path.join(self.t.name, "signagecast.db")
        DB.oeffnen(self.p)

    def tearDown(self):
        DB.schliessen()
        DB._v["pfad"] = None
        self.t.cleanup()


class Grundlagen(Basis):
    def test_wal_fremdschluessel_rechte_version(self):
        con = DB.verbindung()
        self.assertEqual(con.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        self.assertEqual(con.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], DB.VERSION)
        self.assertEqual(stat.S_IMODE(os.stat(self.p).st_mode), 0o600)
        self.assertEqual(DB.integritaet_pruefen(), "")
        self.assertFalse(DB.aktiv())

    def test_fremdschluessel_wirkt(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with DB.transaktion() as con:
                con.execute("INSERT INTO layout_version (layout_id, nr, daten) VALUES ('gibtsnicht', 0, '{}')")
        DB.versionen_schreiben({"a1": [{"zeit": 1, "layout": {"id": "a1"}}]}, {})
        DB.versionen_schreiben({}, {})                       # Layout weg → Versionen mit (ON DELETE CASCADE)
        self.assertEqual(DB._lesen("SELECT COUNT(*) FROM layout_version")[0][0], 0)

    def test_migration_schrittweise(self):
        DB.schliessen()
        alt = list(DB.MIGRATIONEN)
        try:
            DB.MIGRATIONEN.append("CREATE TABLE probe (x INTEGER); INSERT INTO probe VALUES (7)")
            DB.VERSION = len(DB.MIGRATIONEN)
            DB.oeffnen(self.p)
            self.assertEqual(DB._lesen("PRAGMA user_version")[0][0], len(alt) + 1)
            self.assertEqual(DB._lesen("SELECT x FROM probe")[0][0], 7)
            DB.oeffnen(self.p)                                # zweites Öffnen: nichts doppelt
            self.assertEqual(DB._lesen("SELECT COUNT(*) FROM probe")[0][0], 1)
        finally:
            DB.MIGRATIONEN[:] = alt
            DB.VERSION = len(alt)
            DB.schliessen()

    def test_kaputte_migration_bleibt_ganz(self):
        DB.schliessen()
        alt = list(DB.MIGRATIONEN)
        try:
            DB.MIGRATIONEN.append("CREATE TABLE halb (x INTEGER); GIBT ES NICHT")
            DB.VERSION = len(DB.MIGRATIONEN)
            with self.assertRaises(sqlite3.Error):
                DB.oeffnen(self.p)
            DB.schliessen()
            con = sqlite3.connect(self.p)
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], len(alt))
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'halb'").fetchone()[0], 0)
            con.close()
        finally:
            DB.MIGRATIONEN[:] = alt
            DB.VERSION = len(alt)

    def test_datenbank_aus_079_wird_nachgezogen(self):
        """Eine Datenbank mit Schema 1 (0.79.0) bekommt beim Öffnen die späteren Schritte; ihre Daten bleiben."""
        DB.schliessen()
        os.remove(self.p)
        for e in ("-wal", "-shm"):
            if os.path.exists(self.p + e):
                os.remove(self.p + e)
        con = sqlite3.connect(self.p)
        con.executescript(DB.MIGRATIONEN[0] + "; PRAGMA user_version=1;")
        con.execute("INSERT INTO konto (name, pos, daten) VALUES ('anna', 0, '{\"name\": \"anna\"}')")
        con.commit()
        con.close()
        DB.oeffnen(self.p)
        self.assertEqual(DB._lesen("PRAGMA user_version")[0][0], DB.VERSION)
        self.assertEqual(DB.konten_lesen(), [{"name": "anna"}])
        self.assertEqual(DB.api_tokens_lesen(), [])

    def test_neueres_schema_abgelehnt(self):
        DB.schliessen()
        con = sqlite3.connect(self.p)
        con.execute(f"PRAGMA user_version={DB.VERSION + 1}")
        con.close()
        with self.assertRaises(DB.Fehler):
            DB.oeffnen(self.p)
        self.assertNotEqual(DB.integritaet_pruefen(), "")


class Abbruch(Basis):
    def test_abbruch_mitten_in_der_transaktion(self):
        """Ein zweiter Prozess schreibt in einer Transaktion und wird hart beendet (os._exit, wie Strom weg für das
        Programm): nichts davon ist danach da, die Datei ist heil, weiter beschreibbar."""
        DB.konten_schreiben([{"name": "alt", "salz": "s", "hash": "h"}])
        DB.schliessen()
        skript = textwrap.dedent(f"""
            import os, sys
            sys.path.insert(0, {APP!r})
            import datenbank as DB
            DB.oeffnen({self.p!r})
            con = DB.verbindung()
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM konto")
            for i in range(500):
                con.execute("INSERT INTO protokoll (zeit, daten) VALUES ('x', '{{}}')")
            print("mitten drin", flush=True)
            os._exit(9)
        """)
        r = subprocess.run([sys.executable, "-c", skript], capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stdout.strip()), (9, "mitten drin"), r.stderr)
        DB.oeffnen(self.p)
        self.assertEqual(DB.integritaet_pruefen(), "")
        self.assertEqual([k["name"] for k in DB.konten_lesen()], ["alt"])
        self.assertEqual(DB.protokoll_lesen(), [])
        DB.protokoll_anhaengen({"zeit": "2026-11-30 10:00:00", "aktion": "x"}, 500)
        self.assertEqual(len(DB.protokoll_lesen()), 1)

    def test_fehler_in_der_transaktion_rollt_zurueck(self):
        DB.konten_schreiben([{"name": "a", "salz": "s", "hash": "h"}])
        with self.assertRaises(KeyError):                    # Eintrag ohne Namen: mitten im Schreiben ein Fehler
            DB.konten_schreiben([{"name": "b", "salz": "s", "hash": "h"}, {"salz": "s"}])
        self.assertEqual([k["name"] for k in DB.konten_lesen()], ["a"])


class Beschaedigt(Basis):
    def test_kaputte_datei_gemeldet(self):
        DB.protokoll_ersetzen([{"zeit": "z", "aktion": str(i) * 200} for i in range(300)])
        DB.schliessen()
        con = sqlite3.connect(self.p)
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        seiten = con.execute("PRAGMA page_count").fetchone()[0]
        con.close()
        with open(self.p, "r+b") as f:                       # mitten in die Daten schreiben
            f.seek(4096 * (seiten // 2) + 100)
            f.write(b"\xff" * 2000)
        try:
            DB.oeffnen(self.p)
            text = DB.integritaet_pruefen()
        except sqlite3.DatabaseError as f:
            text = str(f)
        self.assertNotEqual(text, "")


class Bereiche(Basis):
    def test_protokoll_hoechstens(self):
        for i in range(12):
            DB.protokoll_anhaengen({"zeit": f"2026-11-30 10:00:{i:02d}", "aktion": f"a{i}"}, 10)
        self.assertEqual([x["aktion"] for x in DB.protokoll_lesen()], [f"a{i}" for i in range(2, 12)])

    def test_reihenfolge_und_formen_bleiben(self):
        konten = [{"name": "zeta", "salz": "1", "hash": "2", "rolle": "inhalte", "kanaele": ["tv"]}, {"name": "alpha", "salz": "3", "hash": "4"}]
        DB.konten_schreiben(konten)
        self.assertEqual(DB.konten_lesen(), konten)
        ordner = [{"id": "b2", "name": "B", "art": "fest"}, {"id": "a1", "name": "A", "art": "auto", "schlagwort": "ä"}]
        DB.einstellungen_schreiben({"ff00ff00ff00ff00": {"name": "x", "tags": ["a"], "ab": "", "bis": ""}}, ordner)
        self.assertEqual(DB.einstellungen_lesen(), ({"ff00ff00ff00ff00": {"name": "x", "tags": ["a"], "ab": "", "bis": ""}}, ordner))
        e = {"b2": [{"id": "h1", "art": "bild"}, {"id": "h2", "art": "pdf"}], "zz": [{"id": "h3"}]}
        DB.eintraege_schreiben(e)
        self.assertEqual(DB.eintraege_lesen(), e)


class Uebernahme(Basis):
    D = {"protokoll": [{"zeit": "2026-11-29 10:00:00", "wer": "a", "aktion": "x"}],
         "layouts": {"l1": [{"zeit": 1, "wer": "a", "layout": {"id": "l1", "name": "L"}}]}, "geloescht": {"l1": 5},
         "konten": [{"name": "admin", "salz": "s", "hash": "h"}], "ki": [{"id": "k1", "name": "PC"}],
         "mediathek": {"0123456789abcdef": {"name": "n"}}, "playlists": [{"id": "p1", "name": "P"}],
         "eintraege": {"p1": [{"id": "0123456789abcdef"}]}}

    def test_alles_in_einer_transaktion(self):
        self.assertTrue(DB.uebernehmen(self.D))
        self.assertTrue(DB.aktiv())
        self.assertEqual(DB.versionen_lesen(), (self.D["layouts"], self.D["geloescht"]))
        self.assertEqual((DB.ki_lesen(), DB.eintraege_lesen()), (self.D["ki"], self.D["eintraege"]))
        self.assertFalse(DB.uebernehmen(self.D))             # zweites Mal: nichts

    def test_fehler_laesst_nichts_zurueck(self):
        kaputt = dict(self.D, playlists=[{"id": "p1"}, {"name": "ohne id"}])
        with self.assertRaises(KeyError):
            DB.uebernehmen(kaputt)
        self.assertFalse(DB.aktiv())
        for tab in ("protokoll", "layout", "konto", "ki_zugang", "mediathek_datei", "playlist", "playlist_eintrag", "meta"):
            self.assertEqual(DB._lesen(f"SELECT COUNT(*) FROM {tab}")[0][0], 0, tab)


class Sicherung(Basis):
    def test_backup_api_mit_und_ohne_geheimnisse(self):
        DB.uebernehmen(Uebernahme.D)
        mit, ohne = DB.aus_sicherung(DB.sicherung_bytes(True)), DB.aus_sicherung(DB.sicherung_bytes(False))
        self.assertEqual(mit["konten"], Uebernahme.D["konten"])
        self.assertEqual((ohne["konten"], ohne["ki"]), ([], []))
        self.assertEqual(ohne["protokoll"], Uebernahme.D["protokoll"])
        self.assertEqual(ohne["playlists"], Uebernahme.D["playlists"])
        self.assertEqual(DB.konten_lesen(), Uebernahme.D["konten"])       # die laufende Datenbank bleibt, wie sie ist

    def test_kaputte_oder_neuere_sicherung(self):
        with self.assertRaises(DB.Fehler):
            DB.aus_sicherung(b"keine datenbank" * 100)
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "x.db")
            con = sqlite3.connect(p)
            con.execute(f"PRAGMA user_version={DB.VERSION + 1}")
            con.close()
            with open(p, "rb") as d, self.assertRaises(DB.Fehler):
                DB.aus_sicherung(d.read())


class ZweiProzesse(Basis):
    def test_gleichzeitig_schreiben(self):
        """Datendienst und Verwaltung (19090) schreiben gleichzeitig: busy_timeout wartet, nichts geht verloren."""
        DB.schliessen()
        skript = textwrap.dedent(f"""
            import sys
            sys.path.insert(0, {APP!r})
            import datenbank as DB
            DB.oeffnen({self.p!r})
            for i in range(200):
                DB.protokoll_anhaengen({{"zeit": "z", "aktion": sys.argv[1] + str(i)}}, 10000)
        """)
        ps = [subprocess.Popen([sys.executable, "-c", skript, n]) for n in ("a", "b")]
        for p in ps:
            self.assertEqual(p.wait(60), 0)
        DB.oeffnen(self.p)
        self.assertEqual(len(DB.protokoll_lesen()), 400)


if __name__ == "__main__":
    unittest.main()
