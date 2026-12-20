# SignageCast Player – Start: nicht eingerichteter Pi, main().
import os, time
from .basis import LAUF, STANDARD_ANZEIGE, TEXTE, VERSION, konfig_laden, log, modell
from .anzeige import Anzeige
from .player import Player

def unkonfiguriert():
    a = Anzeige()
    t = TEXTE["de"]
    while True:
        if not a.laeuft():
            a.starten(STANDARD_ANZEIGE)
            a.text = None
        a.zeigen([t["leer"], t["leer2"], "", TEXTE["en"]["leer"], TEXTE["en"]["leer2"]], art="einrichtung")
        time.sleep(10)


def main():
    os.makedirs(LAUF, exist_ok=True)
    k = konfig_laden()
    log(f"SignageCast Player {VERSION} auf {modell()}" + (f" – „{k.get('name')}“, Server {k.get('server')}" if k else " – nicht eingerichtet"))
    if not k:
        unkonfiguriert()
    Player(k).laufen()
