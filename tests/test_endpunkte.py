# Verhalten aller HTTP-Endpunkte festhalten (seit 0.72.1, Umbau ohne Funktionsänderung): je Endpunkt ein Test mit
# gültiger Anmeldung („Erfolg“: die Prüfung lässt durch, die Antwort ist die heutige) und – wo es eine Anmeldung gibt –
# einer ohne (Ablehnung). Liste: endpunkte_liste.py, Prüfstand: endpunkte_lauf.py (eigener, abgeschotteter Prozess),
# festgehaltenes Ergebnis: endpunkte_erwartet.json. Ändert ein Umbau eine Antwort, schlägt hier der passende Test fehl.
import glob, json, os, re, subprocess, sys, tempfile, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))   # wie test_kern
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import endpunkte_liste as LISTE   # noqa: E402

ERWARTET = json.load(open(os.path.join(HIER, "endpunkte_erwartet.json")))
_lauf = {}


def lauf():
    if not _lauf:
        with tempfile.TemporaryDirectory() as t:
            ziel = os.path.join(t, "ergebnis.json")
            r = subprocess.run([sys.executable, os.path.join(HIER, "endpunkte_lauf.py"), ziel], capture_output=True, text=True, timeout=600)
            if r.returncode != 0 or not os.path.exists(ziel):
                raise AssertionError("Prüfstand fehlgeschlagen:\n" + r.stderr[-3000:])
            _lauf.update(json.load(open(ziel)))
    return _lauf


class Endpunkte(unittest.TestCase):
    """Ein Test je Endpunkt und Fall (wird unten aus der Liste erzeugt)."""

    def test_liste_vollstaendig(self):
        """Jede Route im Quelltext steht in der Liste (neue Endpunkte brauchen hier eine Zeile)."""
        quelle = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(os.path.dirname(HIER), "app", "*.py")))
        routen = set(re.findall(r'\b(?:pfad|p) == "(/api/[a-z0-9/._-]+)"', quelle))
        routen |= {x for t in re.findall(r'\b(?:pfad|p) in \(("/api/[^)]*)\)', quelle) for x in re.findall(r'"(/api/[^"]+)"', t)}
        sys.path.insert(0, os.path.join(os.path.dirname(HIER), "app"))
        import http_basis                      # seit 0.72.2: Routentabelle der Verwaltungs-API
        routen |= {k for (_, k) in http_basis.ROUTER.exakt}
        self.assertGreater(len(routen), 100)
        bekannt = {pf.split("?")[0] for _, _, _, pf, _, _ in LISTE.ENDPUNKTE}
        self.assertEqual(sorted(routen - bekannt), [])
        # Jede Muster-Route hat mindestens einen Endpunkt in der Liste
        for methode, liste in http_basis.ROUTER.reihe.items():
            for _, art, muster, name in liste:
                with self.subTest(name):
                    self.assertTrue(any(m == methode and (muster.fullmatch(pf.split("?")[0]) if art == "regex" else pf.startswith(muster))
                                        for _, port, m, pf, _, _ in LISTE.ENDPUNKTE if port == "d"
                                        for pf in [pf.replace("{gid}", "0123abcd").replace("{gid2}", "0123abcd")]), name)

    def test_namen_eindeutig(self):
        namen = [r[0] for r in LISTE.ENDPUNKTE]
        self.assertEqual(len(namen), len(set(namen)))
        self.assertEqual(sorted(ERWARTET), sorted(namen + ["_bremsen"]))

    def test_bremsen(self):
        """Ab dem wievielten Aufruf je Minute und Adresse 429 kommt (Webhook, Pult, MCP, Kopplung)."""
        self.assertEqual(lauf()["_bremsen"], ERWARTET["_bremsen"])

    def test_ohne_anmeldung_abgelehnt(self):
        """Jeder Endpunkt mit Anmeldung lehnt ohne ab (401/403/404) – ausser den bewusst offenen (LISTE.OFFEN)."""
        for name, _, _, _, _, art in LISTE.ENDPUNKTE:
            if art in LISTE.OFFEN:
                continue
            with self.subTest(name):
                ohne = lauf()[name]["ohne"]
                if ohne.get("anmeldeseite"):          # Docker-Verwaltung: ohne Sitzung kommt die Anmeldeseite
                    continue
                self.assertIn(ohne["code"], (401, 403, 404), name)
                self.assertNotEqual(ohne.get("ok"), True, name)


def _test(name, fall):
    def t(self):
        self.assertEqual(lauf()[name][fall], ERWARTET[name][fall], f"{name} ({fall})")
    t.__doc__ = f"{name}: {fall} Anmeldung"
    return t


for _name, _, _, _, _, _art in LISTE.ENDPUNKTE:
    setattr(Endpunkte, f"test_{_name}_mit", _test(_name, "mit"))
    if _art not in LISTE.OFFEN:
        setattr(Endpunkte, f"test_{_name}_ohne", _test(_name, "ohne"))
