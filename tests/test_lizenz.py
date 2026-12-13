# Lizenz seit v0.92.0: PolyForm Internal Use License 1.0.0 plus zusätzliche Erlaubnis für private Nutzung (LICENSING.md);
# v0.89.1–v0.91.0 Elastic License 2.0, bis v0.89.0 MIT. Prüft, dass LICENSE der unveränderte PolyForm-Text mit dem
# Required Notice ist, die Metadaten die Lizenz nennen und SignageCast selbst nirgends mehr als MIT, ELv2 oder
# Open Source bezeichnet wird (Fremdkomponenten behalten ihre Lizenz; alte Versionen werden nur als Historie genannt).
import hashlib, os, re, unittest

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPDX = "LicenseRef-PolyForm-Internal-Use-1.0.0"
HINWEIS = "Required Notice: Copyright (c) Tobias Schmidt (https://github.com/thefrozn)\n\n"


def lesen(*teile):
    return open(os.path.join(BASIS, *teile), encoding="utf-8").read()


def vorhanden(*teile):
    return os.path.exists(os.path.join(BASIS, *teile))


class Lizenz(unittest.TestCase):
    def test_license_ist_polyform_internal_use(self):
        text = lesen("LICENSE")
        self.assertTrue(text.startswith(HINWEIS + "# PolyForm Internal Use License 1.0.0\n"))
        for teil in ("## Internal Business Use", "## Patent License", "## No Liability",
                     "<https://polyformproject.org/licenses/internal-use/1.0.0>"):
            self.assertIn(teil, text)
        # unveränderter Text von https://polyformproject.org/licenses/internal-use/1.0.0.txt (ohne die Kopfzeilen)
        self.assertEqual(hashlib.sha256(text[len(HINWEIS):].encode()).hexdigest(), LICENSE_SHA256)

    def test_licensing_md(self):
        t = lesen("LICENSING.md")
        for teil in ("Source Available", "source available", "Zusätzliche Erlaubnis für private Nutzung",
                     "Additional permission for personal use", "v0.89.0", "v0.89.1 bis v0.91.0", "v0.89.1 to v0.91.0",
                     "v0.92.0", "[Contributor License Agreement](CLA.md)", "THIRD_PARTY_NOTICES.md"):
            self.assertIn(teil, t)
        self.assertNotIn("{{PROJEKT}}", t)
        self.assertTrue(vorhanden("CLA.md") and "SignageCast" in lesen("CLA.md") and "{{" not in lesen("CLA.md"))
        self.assertIn("CLA.md", lesen("CONTRIBUTING.md"))
        self.assertEqual(lesen(".github", "FUNDING.yml").strip(), "github: thefrozn")

    def test_maschinenlesbar(self):
        if vorhanden("Dockerfile"):
            self.assertIn(f'image.licenses="{SPDX}"', lesen("Dockerfile"))
            self.assertIn("LICENSING.md THIRD_PARTY_NOTICES.md", lesen("Dockerfile"))
        self.assertIn(f'"licenses": [{{"expression": "{SPDX}"}}]', lesen("werkzeug", "sbom.py"))
        self.assertIn(f'"license": "{SPDX}"', lesen("app", "api_einstellungen.py"))

    def test_lizenztexte_der_fremdteile_dabei(self):
        for p in (("www", "mdi", "LICENSE"), ("cockpit", "signagecast", "mdi", "LICENSE"), ("www", "hls", "LICENSE")):
            self.assertTrue(vorhanden(*p), p)

    def test_kein_mit_elv2_open_source_fuer_signagecast(self):
        dateien = ["README.md", "README.de.md", "THIRD_PARTY_NOTICES.md", "CONTRIBUTING.md", "LICENSING.md",
                   os.path.join("docs", "LEGAL.md"), os.path.join("docs", "LEGAL.de.md"),
                   os.path.join("docs", "FEATURES.md"), os.path.join("docs", "FEATURES.de.md")]
        for name in dateien:
            if not vorhanden(name):
                continue
            with self.subTest(datei=name):
                for zeile in lesen(name).splitlines():
                    # „Open Source“ nur verneint (LICENSING.md: „nicht Open Source im Sinne der OSI“)
                    if re.search(r"(?i)open[- ]?source|quelloffen", zeile):
                        self.assertRegex(zeile, r"(?i)\bnicht\b|\bnot\b|OSI", zeile)
                    # MIT nur für Fremdkomponenten (Tabellenzeilen) oder die alten Versionen bis v0.89.0
                    if re.search(r"\bMIT\b", zeile) and not zeile.startswith("|"):
                        self.assertRegex(zeile, r"v0\.89\.0", zeile)
                    # ELv2 nur als Historie (v0.89.1–v0.91.0)
                    if re.search(r"Elastic|ELv2", zeile):
                        self.assertRegex(zeile, r"v0\.89\.1|v0\.91\.0", zeile)

    def test_readme_nennt_lizenz(self):
        for name in ("README.md", "README.de.md"):
            t = lesen(name)
            self.assertIn("[PolyForm Internal Use 1.0.0](LICENSE)", t)
            self.assertIn("[LICENSING.md](LICENSING.md)", t)
            self.assertIn("license-PolyForm", t)


LICENSE_SHA256 = "120ae34213c742ce7e844ce534e383c42c900b688b1061e4b2c08e1840ceacf2"

if __name__ == "__main__":
    unittest.main()
