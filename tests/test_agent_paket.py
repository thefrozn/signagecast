# Tests für SignageCast – Player-Agent als eine Datei agent.pyz (seit 0.78.1): reproduzierbar gebaut, vom Server
# ausgeliefert, vom Agenten und von start.sh geprüft, startbar, Module nicht über ~800 Zeilen.
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import ast, builtins, hashlib, io, os, shutil, subprocess, sys, tempfile, unittest, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from agent_hilfe import PLAYER, ersetzt, lade   # noqa: E402

A = lade()
ORDNER = os.path.join(PLAYER, "agent")


def umbauen(roh, weg=(), dazu=None):
    """Kopie eines agent.pyz ohne die Einträge in weg, mit zusätzlichen Einträgen {name: bytes}."""
    puffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(roh)) as alt, zipfile.ZipFile(puffer, "w") as neu:
        for n in alt.namelist():
            if n not in weg:
                neu.writestr(n, alt.read(n))
        for n, inhalt in (dazu or {}).items():
            neu.writestr(n, inhalt)
    return puffer.getvalue()


class Paket(unittest.TestCase):
    def test_reproduzierbar(self):
        roh = A.paket.bauen()
        self.assertEqual(roh, A.paket.bauen())
        with tempfile.TemporaryDirectory() as t:          # andere Zeitstempel, anderer Ort: dieselben Bytes
            kopie = os.path.join(t, "agent")
            shutil.copytree(ORDNER, kopie, ignore=shutil.ignore_patterns("__pycache__"))
            for n in os.listdir(kopie):
                os.utime(os.path.join(kopie, n), (1, 1))
            self.assertEqual(A.paket.bauen(kopie), roh)

    def test_inhalt(self):
        with zipfile.ZipFile(io.BytesIO(A.paket.bauen())) as z:
            namen = z.namelist()
            self.assertEqual(namen[0], "__main__.py")
            module = sorted(n for n in os.listdir(ORDNER) if n.endswith(".py"))
            self.assertEqual(namen[1:], ["agent/" + n for n in module])
            self.assertTrue(all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist()))

    def test_module_nicht_zu_lang(self):
        for n in os.listdir(ORDNER):
            if n.endswith(".py"):
                with open(os.path.join(ORDNER, n)) as f:
                    self.assertLessEqual(len(f.read().splitlines()), 800, n)
        self.assertFalse(os.path.exists(os.path.join(PLAYER, "agent.py")))

    def test_jeder_name_definiert(self):
        """Jeder Name, den ein Modul liest, ist dort definiert, importiert, eingebaut oder lokal (seit 0.78.1: bei der
        Aufteilung fehlten FW_LEER_S/FW_MAX_S in fernwartung.py – erst der Emulator fand es)."""
        for n in sorted(os.listdir(ORDNER)):
            if not n.endswith(".py") or n == "__init__.py":
                continue
            baum = ast.parse(open(os.path.join(ORDNER, n)).read())
            bekannt = set(dir(builtins)) | {"__file__", "__name__", "__loader__"}
            for k in ast.walk(baum):
                if isinstance(k, ast.Name) and isinstance(k.ctx, (ast.Store, ast.Del)):
                    bekannt.add(k.id)
                elif isinstance(k, ast.arg):
                    bekannt.add(k.arg)
                elif isinstance(k, (ast.Import, ast.ImportFrom)):
                    bekannt |= {(a.asname or a.name).split(".")[0] for a in k.names}
                elif isinstance(k, ast.ExceptHandler) and k.name:
                    bekannt.add(k.name)
                elif isinstance(k, (ast.FunctionDef, ast.ClassDef)):
                    bekannt.add(k.name)
            gelesen = {k.id for k in ast.walk(baum) if isinstance(k, ast.Name) and isinstance(k.ctx, ast.Load)}
            self.assertEqual(sorted(gelesen - bekannt), [], n)

    def test_pruefen(self):
        roh = A.paket.bauen()
        self.assertTrue(A.paket.pruefen(roh))
        for kaputt in (b"", b"print(1)\n", roh[:len(roh) // 2], umbauen(roh, weg=("__main__.py",)),
                       umbauen(roh, weg=("agent/__init__.py",)), umbauen(roh, weg=("agent/__main__.py",)),
                       umbauen(roh, dazu={"agent/neu.py": b"def (:\n"}), umbauen(roh, dazu={"agent/bild.png": b"x"}),
                       umbauen(roh, dazu={"../ausserhalb.py": b"x = 1\n"}), umbauen(roh, dazu={"agent/basis.py": b"x = 1\n"})):
            self.assertFalse(A.paket.pruefen(kaputt))

    def test_start_und_eigene_datei(self):
        """Das gebaute agent.pyz lässt sich laden, kennt seinen eigenen Pfad und prüft per --pruefen wie start.sh."""
        with tempfile.TemporaryDirectory() as t:
            pyz, boot = os.path.join(t, "agent.pyz"), os.path.join(t, "boot.pyz")
            with open(pyz, "wb") as f:
                f.write(A.paket.bauen())
            r = subprocess.run([sys.executable, "-I", "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import agent; "
                                "print(agent.EIGENE_DATEI == sys.argv[1], agent.datei_hash(agent.EIGENE_DATEI))", pyz],
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.stdout.split(), ["True", hashlib.sha256(open(pyz, "rb").read()).hexdigest()], r.stderr)
            for inhalt, rc in ((A.paket.bauen(), 0), (b"print(1)\n", 1), (None, 1)):
                if inhalt is None:
                    os.remove(boot)
                else:
                    with open(boot, "wb") as f:
                        f.write(inhalt)
                r = subprocess.run([sys.executable, "-I", "-B", pyz, "--pruefen", boot], capture_output=True, timeout=30)
                self.assertEqual(r.returncode, rc, r.stderr)

    def test_start_sh(self):
        s = open(os.path.join(PLAYER, "start.sh")).read()
        self.assertIn('python3 -B "$E" --pruefen "$B"', s)
        self.assertIn("B=/boot/firmware/signagecast/agent.pyz", s)
        self.assertTrue(s.rstrip().endswith('exec python3 -B "$E"'))
        self.assertTrue(A.AGENT_BOOT.endswith("/signagecast/agent.pyz"))
        for bau in ("bauen.sh", os.path.join("pc", "bauen.sh")):
            self.assertIn('agent/paket.py" "$A/agent.pyz"', open(os.path.join(PLAYER, bau)).read())


class Server(unittest.TestCase):
    def test_server_liefert_dasselbe(self):
        import player as PL
        roh, h = PL.agent_paket()
        self.assertEqual(roh, A.paket.bauen())
        self.assertEqual((h, PL.agent_hash()), (hashlib.sha256(roh).hexdigest(),) * 2)

    def test_neu_nur_bei_aenderung(self):
        import player as PL
        with tempfile.TemporaryDirectory() as t:
            kopie = os.path.join(t, "agent")
            shutil.copytree(ORDNER, kopie, ignore=shutil.ignore_patterns("__pycache__"))
            alt = PL.AGENT_ORDNER
            PL.AGENT_ORDNER = kopie
            try:
                h1 = PL.agent_hash()
                gebaut = []
                bauen = PL._agent["paket"].bauen
                PL._agent["paket"].bauen = lambda o: (gebaut.append(o), bauen(o))[1]
                try:
                    self.assertEqual(PL.agent_hash(), h1)
                    self.assertEqual(gebaut, [])
                    with open(os.path.join(kopie, "basis.py"), "a") as f:
                        f.write("# geändert\n")
                    self.assertNotEqual(PL.agent_hash(), h1)
                    self.assertEqual(gebaut, [kopie])
                finally:
                    PL._agent["paket"].bauen = bauen
                shutil.rmtree(kopie)
                self.assertEqual(PL.agent_paket(), (b"", ""))
            finally:
                PL.AGENT_ORDNER = alt
                PL._agent["zeichen"] = None

    def test_update_nur_fuer_neue_agenten(self):
        """Agenten vor 2.1 (eine agent.py) bekommen kein agent.pyz angeboten – sie würden es bei jeder Meldung verwerfen."""
        import player as PL
        for v, ja in (("2.1", True), ("2.10", True), ("3.0", True), (A.VERSION, True), ("2.0", False), ("1.9", False),
                      ("", False), (None, False), ("x", False), (2.1, True)):
            self.assertEqual(PL.agent_pyz(v), ja, v)

    def test_update_kommt_an(self):
        """Ein Player mit altem Agenten bekommt vom Server das neue agent.pyz und schreibt es auf die Boot-Partition."""
        import player as PL
        roh, h = PL.agent_paket()
        import test_agent_verhalten as V
        p = V.spieler()
        p.server.rueck["anfrage"] = (200, roh)
        geschrieben = []
        with ersetzt(schreiben_sicher=lambda pfad, inhalt: geschrieben.append((pfad, inhalt)), datei_hash=lambda pfad: "alt"):
            p.soll = {"agent": h}
            with self.assertRaises(SystemExit):
                with ersetzt(konfig_speichern=lambda k: None):
                    p.einstellungen_anwenden()
        self.assertEqual(geschrieben, [(A.AGENT_BOOT, roh)])


if __name__ == "__main__":
    unittest.main()
