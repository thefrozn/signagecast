# Test-Helfer (seit 0.72.2): Die Verwaltung (cockpit/signagecast) besteht aus klassischen Skripten in der Reihenfolge von
# index.html. tv.js war bis 0.72.1 eine Datei mit allen Seiten; seit dem Umbau stehen diese in Teilen je Ding
# (texte-de.js … medien.js, Start in tv.js). Tests, die „tv.js“ lesen, meinen diesen ganzen Teil der Verwaltung.
import os, re

ORDNER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cockpit", "signagecast")
_index = open(os.path.join(ORDNER, "index.html"), encoding="utf-8").read()
DATEIEN = [s for s in re.findall(r'<script src="([^"]+)"', _index) if not s.startswith("../")]   # ohne cockpit.js
TV_TEILE = DATEIEN[DATEIEN.index("texte-de.js"):DATEIEN.index("tv.js") + 1]


LAYOUT_TEILE = ["layout-daten.js", "layout.js", "animation.js"]     # seit 0.72.2: Texte und Tabellen getrennt; seit 0.90 Animation


def lesen(name):
    if name == "tv.js":
        return tv_js()
    if name == "layout.js":
        return layout_js()
    return open(os.path.join(ORDNER, name), encoding="utf-8").read()


def layout_js():
    return "\n".join(open(os.path.join(ORDNER, f), encoding="utf-8").read() for f in LAYOUT_TEILE)


def tv_js():
    return "\n".join(open(os.path.join(ORDNER, f), encoding="utf-8").read() for f in TV_TEILE)
