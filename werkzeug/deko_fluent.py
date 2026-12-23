#!/usr/bin/env python3
"""Tannenbäume der Saison-Deko (seit 0.95.1) aus Microsoft Fluent Emoji (MIT-Lizenz) erzeugen.

Lädt die Dateien von einem festen Stand des Repos github.com/microsoft/fluentui-emoji, prüft die Prüfsummen und
passt sie an die Saison-Deko an: ohne width/height (Größe bestimmt der Baustein), Kennungen nur aus a-z0-9 (die
TV-Seite macht sie je Einsatz eindeutig), bei „flach“ nehmen die roten Kugeln die Farbe der Deko an (--deko).
Lizenztext: www/deko/LICENSE-fluentui-emoji. Aufruf: python3 werkzeug/deko_fluent.py
"""
import hashlib
import os
import re
import urllib.request

STAND = "1ffb34c752ecf5d402f04cfb4b392c77f57c54bc"
QUELLE = f"https://raw.githubusercontent.com/microsoft/fluentui-emoji/{STAND}/"
ZIEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "www", "deko")
DATEIEN = {   # Ziel: (Pfad im Repo, sha256)
    "tannenbaum": ("assets/Christmas%20tree/Color/christmas_tree_color.svg",
                   "4094ca7a267e3236bc88e3d0816bd8e7adb0b521f2adb50a2935ee04a7d62042"),
    "tannenbaum-flach": ("assets/Christmas%20tree/Flat/christmas_tree_flat.svg",
                         "6225e2abfbeb584a77689519654d5a9da6de64f981542e3dff3dd7d9595978e8"),
}
LIZENZ = ("LICENSE", "c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383")


def laden(pfad, summe):
    daten = urllib.request.urlopen(QUELLE + pfad, timeout=30).read()
    if hashlib.sha256(daten).hexdigest() != summe:
        raise SystemExit(f"Prüfsumme stimmt nicht: {pfad}")
    return daten.decode("utf-8")


def anpassen(name, t):
    t = t.replace('<svg width="32" height="32" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">',
                  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none">', 1)
    kennungen = {}
    for alt in re.findall(r'id="([^"]+)"', t):
        kennungen[alt] = "f" + str(len(kennungen))
    t = re.sub(r'id="([^"]+)"', lambda m: f'id="{kennungen[m.group(1)]}"', t)
    t = re.sub(r"url\(#([^)]+)\)", lambda m: f"url(#{kennungen[m.group(1)]})", t)
    if name == "tannenbaum-flach":
        t = t.replace('fill="#F8312F"', 'fill="var(--deko,#F8312F)"')
    return "\n".join(z.strip() for z in t.strip().splitlines()) + "\n"


def main():
    for name, (pfad, summe) in DATEIEN.items():
        with open(os.path.join(ZIEL, name + ".svg"), "w", encoding="utf-8") as f:
            f.write(anpassen(name, laden(pfad, summe)))
    with open(os.path.join(ZIEL, "LICENSE-fluentui-emoji"), "w", encoding="utf-8") as f:
        f.write("\n".join(z.strip() for z in laden(*LIZENZ).strip().splitlines()) + "\n")


if __name__ == "__main__":
    main()
