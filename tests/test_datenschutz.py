# Datenschutz-Seite (seit 0.94.1): docs/PRIVACY.md und PRIVACY.de.md müssen zum Code passen.
# Schlägt fehl, wenn
#  - der ausgelieferte Code eine Internet-Adresse enthält, deren Domain auf einer der beiden Seiten fehlt,
#  - die Datenbank eine Tabelle hat, die dort nicht beschrieben ist,
#  - der Dienst eine neue Hintergrund-Schleife startet (könnte von selbst nach außen verbinden).
# Dann: PRIVACY.md und PRIVACY.de.md nachziehen (gleicher Inhalt), erst danach die Liste hier ergänzen.
# Grenze: Adressen, die erst zur Laufzeit zusammengesetzt werden oder ohne https:// im Code stehen (z. B. die Server
# von radio-browser.info), findet der Test nicht – die stehen von Hand auf der Seite.
import os, re, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEILE = ("app", "www", "cockpit/signagecast", "player", "kompakt", "iso", "render", "docker", "proxmox",
         "installieren.sh", "install.sh")
FREMD = ("www/mdi/", "www/hls/", "www/qrcode.js", "cockpit/signagecast/xterm/", "cockpit/signagecast/mdi/")
ENDUNGEN = (".py", ".js", ".html", ".sh", ".json", ".cfg", ".service", ".conf", ".css", ".txt")
NUR_BEISPIEL = re.compile(r"(^|\.)(example\.(org|com|net)|local|localhost)$")
KOMMENTAR = ("#", "//", "/*", "* ")       # Adressen nur in Kommentaren (Herkunft, Lizenz) zählen nicht
ADRESSE = re.compile(r"https?://([a-z0-9.-]+\.[a-z]{2,})", re.I)

# Hintergrund-Schleifen in app/dienst.py, die für die Datenschutz-Seite geprüft sind (Stand 0.94.1).
SCHLEIFEN = {
    "ha_schleife", "streams_schleife", "vorab_schleife", "suche_schleife", "cpu_schleife", "kalender_schleife",
    "einspieler_schleife", "update_schleife", "wetter_schleife", "zeit_schleife", "qn.schleife", "verlauf_ha_schleife",
    "sicherung_schleife", "update_auto_schleife", "unwetter_schleife", "benachrichtigung_schleife", "fotograf.schleife",
    "pdf_schleife", "schalten_schleife", "player_schleife", "todo_schleife", "samsung_schleife", "NETZ.schleife",
    "ausgabe_schleife", "abgleich_schleife", "AR.schleife", "WG.schleife",
}


def lesen(pfad):
    return open(os.path.join(BASIS, pfad), encoding="utf-8", errors="ignore").read()


def dateien():
    for teil in TEILE:
        p = os.path.join(BASIS, teil)
        if os.path.isfile(p):
            yield teil
            continue
        for wurzel, _, namen in os.walk(p):
            for n in namen:
                rel = os.path.relpath(os.path.join(wurzel, n), BASIS)
                if rel.endswith(ENDUNGEN) and not rel.startswith(FREMD) and "__pycache__" not in rel:
                    yield rel


def domain(host):
    return ".".join(host.lower().split(".")[-2:])


class Datenschutz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seiten = {"PRIVACY.md": lesen("docs/PRIVACY.md"), "PRIVACY.de.md": lesen("docs/PRIVACY.de.md")}

    def test_jede_adresse_steht_auf_der_seite(self):
        fehlt = {}
        for rel in dateien():
            code = "\n".join(z for z in lesen(rel).splitlines() if not z.lstrip().startswith(KOMMENTAR))
            for host in ADRESSE.findall(code):
                if NUR_BEISPIEL.search(host.lower()):
                    continue
                for name, text in self.seiten.items():
                    if domain(host) not in text:
                        fehlt.setdefault(f"{domain(host)} ({name})", rel)
        self.assertEqual(fehlt, {}, "Adressen im Code, die auf der Datenschutz-Seite fehlen (Domain: erste Datei)")

    def test_jede_tabelle_steht_auf_der_seite(self):
        tabellen = set(re.findall(r"CREATE TABLE(?: IF NOT EXISTS)? (\w+)", lesen("app/datenbank.py")))
        self.assertGreater(len(tabellen), 5)
        for name, text in self.seiten.items():
            self.assertEqual({t for t in tabellen if f"`{t}`" not in text}, set(), f"Tabellen fehlen in {name}")

    def test_hintergrund_schleifen_geprueft(self):
        d = lesen("app/dienst.py")
        block = re.search(r"for ziel in \((.*?)\):\s*(#[^\n]*)?\n\s*threading\.Thread", d, re.S).group(1)
        block = re.sub(r"#[^\n]*", "", block)
        gestartet = {n for n in re.findall(r"[\w.]+schleife", block)}
        self.assertEqual(gestartet - SCHLEIFEN, set(),
                         "Neue Hintergrund-Schleife: prüfen, ob sie von selbst nach außen verbindet, PRIVACY.md und "
                         "PRIVACY.de.md nachziehen, dann in SCHLEIFEN eintragen")

    def test_beide_sprachen_gleich_aufgebaut(self):
        en, de = (re.findall(r"^\|", t, re.M) for t in self.seiten.values())
        self.assertEqual(len(en), len(de), "Tabellenzeilen in PRIVACY.md und PRIVACY.de.md unterschiedlich")
        en, de = (re.findall(r"^#+ ", t, re.M) for t in self.seiten.values())
        self.assertEqual(len(en), len(de), "Überschriften in PRIVACY.md und PRIVACY.de.md unterschiedlich")

    def test_verlinkt(self):
        self.assertIn("PRIVACY.md", lesen("docs/README.md"))
        self.assertIn("PRIVACY.de.md", lesen("docs/README.md"))
        self.assertIn("PRIVACY", lesen("SECURITY.md"))
        self.assertIn("PRIVACY", lesen("docs/GO-LIVE.md"))


if __name__ == "__main__":
    unittest.main()
