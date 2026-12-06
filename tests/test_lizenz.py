# Lizenz seit v0.89.1: Elastic License 2.0 (ELv2). Prüft, dass LICENSE der unveränderte ELv2-Text ist und
# SignageCast selbst nirgends mehr als MIT oder Open Source bezeichnet wird (Fremdkomponenten behalten ihre Lizenz).
import hashlib, os, re, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lesen(*teile):
    return open(os.path.join(BASIS, *teile), encoding="utf-8").read()


def vorhanden(*teile):
    return os.path.exists(os.path.join(BASIS, *teile))


class Lizenz(unittest.TestCase):
    def test_license_ist_elv2(self):
        text = lesen("LICENSE")
        self.assertTrue(text.startswith("Elastic License 2.0\n"))
        for teil in ("You may not provide the software to third parties as a hosted or managed",
                     "## Limitations", "## Patents", "## Notices", "## Termination", "## No Liability"):
            self.assertIn(teil, text)
        # unveränderter Text von elastic/elasticsearch licenses/ELASTIC-LICENSE-2.0.txt
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), LICENSE_SHA256)

    def test_maschinenlesbar(self):
        if vorhanden("Dockerfile"):
            self.assertIn('image.licenses="Elastic-2.0"', lesen("Dockerfile"))
        self.assertIn('{"license": {"id": "Elastic-2.0"}}', lesen("werkzeug", "sbom.py"))
        self.assertIn('"license": "Elastic-2.0"', lesen("app", "api_einstellungen.py"))

    def test_kein_mit_mehr_fuer_signagecast(self):
        dateien = ["README.md", "README.de.md", "NOTICE.md", "CONTRIBUTING.md",
                   os.path.join("docs", "LEGAL.md"), os.path.join("docs", "LEGAL.de.md"),
                   os.path.join("docs", "FEATURES.md"), os.path.join("docs", "FEATURES.de.md")]
        for name in dateien:
            if not vorhanden(name):
                continue
            text = lesen(name)
            with self.subTest(datei=name):
                self.assertNotRegex(text, r"(?i)open[- ]?source|quelloffen")
                for zeile in text.splitlines():
                    # MIT nur für Fremdkomponenten (Tabellenzeilen) oder für die alten Versionen bis v0.89.0
                    if re.search(r"\bMIT\b", zeile) and not zeile.startswith("|"):
                        self.assertRegex(zeile, r"v0\.89\.0|0\.89\.0|MIT-Lizenz erschienen|MIT License and stay", zeile)

    def test_readme_nennt_elv2(self):
        for name in ("README.md", "README.de.md"):
            self.assertIn("[Elastic License 2.0](LICENSE)", lesen(name))
            self.assertIn("license-ELv2", lesen(name))


LICENSE_SHA256 = "48255018b41fc0e965b1115af7e6779bc218bb8a6747d561da800d5022622aa2"

if __name__ == "__main__":
    unittest.main()
