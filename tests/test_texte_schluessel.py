# Texte der Verwaltung (seit 0.90.2): Ein Schlüssel darf in einem Objekt nur einmal stehen – in JavaScript gewinnt
# sonst still der letzte. So hat von 0.73.0 bis 0.90.1 der Block „pl“ der Playlists die Gerätetexte „pl“ ersetzt,
# und die Geräteliste brach mit „T.pl.sa is undefined“ ab. Außerdem muss jeder Text T.a.b, den die Verwaltung liest,
# in beiden Sprachen vorhanden sein.
import os, re, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from oberflaeche import DATEIEN, ORDNER, lesen

TEXT_DATEIEN = ["texte-de.js", "texte-en.js"]


def _ueberspringen(s, i):
    """Index hinter dem String, Template-Literal oder Kommentar, der bei s[i] beginnt (sonst i)."""
    c = s[i]
    if c in "\"'":
        i += 1
        while s[i] != c:
            i += 2 if s[i] == "\\" else 1
        return i + 1
    if c == "`":
        i += 1
        while s[i] != "`":
            if s[i] == "\\":
                i += 2
            elif s.startswith("${", i):
                i = _klammer_ende(s, i + 2, "}")
            else:
                i += 1
        return i + 1
    if s.startswith("//", i):
        return s.index("\n", i)
    if s.startswith("/*", i):
        return s.index("*/", i) + 2
    return i


def _klammer_ende(s, i, zu):
    """Index hinter der schließenden Klammer zu „zu“, ab i (Inhalt nach der öffnenden Klammer)."""
    tiefe = 1
    while True:
        j = _ueberspringen(s, i)
        if j != i:
            i = j
            continue
        if s[i] in "{([":
            tiefe += 1
        elif s[i] in "})]":
            tiefe -= 1
            if tiefe == 0:
                return i + 1
        i += 1


def baum(s, i):
    """Objektliteral ab s[i] == "{" lesen: (Baum, Doppelte, Ende). Baum: Schlüssel → Unterbaum oder None (Wert)."""
    assert s[i] == "{"
    i += 1
    knoten, doppelt = {}, []
    while True:
        while s[i] in " \t\r\n,":
            i += 1
        if s.startswith(("//", "/*"), i):                # Kommentar (Strings sind hier Schlüssel)
            i = _ueberspringen(s, i)
            continue
        if s[i] == "}":
            return knoten, doppelt, i + 1
        m = re.compile(r"""([A-Za-z_$][\w$]*|\d+|"[^"]*"|'[^']*')\s*:\s*""").match(s, i)
        assert m, f"Schlüssel erwartet bei …{s[i:i + 60]!r}"
        name = m.group(1).strip("\"'")
        if name in knoten:
            doppelt.append((name, s.count("\n", 0, i) + 1))
        i = m.end()
        if s[i] == "{":
            kind, d2, i = baum(s, i)
            knoten[name] = kind
            doppelt += [(f"{name}.{n}", z) for n, z in d2]
        else:                                             # Wert bis zum nächsten Komma oder } auf dieser Ebene
            knoten[name] = None
            while s[i] not in ",}":
                j = _ueberspringen(s, i)
                if j != i:
                    i = j
                elif s[i] in "{([":
                    i = _klammer_ende(s, i + 1, s[i])
                else:
                    i += 1


def texte(datei):
    s = lesen(datei)
    m = re.search(r"\b(?:de|en):\s*\{", s)
    return baum(s, m.end() - 1)


class TexteSchluessel(unittest.TestCase):
    def test_keine_doppelten_schluessel(self):
        for datei in TEXT_DATEIEN:
            _, doppelt, _ = texte(datei)
            self.assertEqual(doppelt, [], f"{datei}: doppelte Schlüssel (Zeile) – der letzte ersetzt still den ersten")

    def test_gelesene_texte_vorhanden(self):
        de, en = texte("texte-de.js")[0], texte("texte-en.js")[0]
        fehlen = set()
        for datei in DATEIEN:
            if datei in TEXT_DATEIEN:
                continue
            for a, b in re.findall(r"\bT\.(\w+)\.(\w+)\b", lesen(datei)):
                for sprache, t in (("de", de), ("en", en)):
                    if a not in t or (isinstance(t[a], dict) and b not in t[a]):   # Wert: Methode (z. B. .map)
                        fehlen.add(f"{datei}: T.{a}.{b} ({sprache})")
        self.assertEqual(sorted(fehlen), [])

    def test_jeder_text_wird_gelesen(self):
        """Audit V2: Ein Text oberster Ebene, dessen Name in keinem anderen Teil der Verwaltung vorkommt, ist tot.
        (Unterobjekte werden auch per T.x[code] gelesen – die prüft dieser Test nicht.)"""
        rest = "\n".join(open(os.path.join(ORDNER, d), encoding="utf-8").read() for d in DATEIEN if d not in TEXT_DATEIEN)
        for datei in TEXT_DATEIEN:
            tot = sorted(k for k in texte(datei)[0] if not re.search(r"\b" + re.escape(k) + r"\b", rest))
            self.assertEqual(tot, [], f"{datei}: ungenutzte Texte")

    def test_geraete_und_playlists_getrennt(self):
        de = texte("texte-de.js")[0]
        self.assertIn("sa", de["pl"])                    # Gerätetexte (Samsung „per Code“)
        self.assertIn("art", de["plist"])                # Playlist-Texte


if __name__ == "__main__":
    unittest.main()
