# SignageCast Player – das Paket als eine Datei (seit 0.78.1): Der Agent liegt im Repo als Module in player/agent/, auf dem
# Pi aber als eine einzige Datei agent.pyz (zipapp, startet mit „python3 agent.pyz“). Eine Datei lässt sich auf der
# Boot-Partition (FAT) in einem Schritt austauschen – nach einem Stromausfall gibt es nie halb alte, halb neue Module.
# bauen() ist reproduzierbar (feste Zeitstempel und Reihenfolge, ohne Kompression): gleicher Code = gleiche Prüfsumme.
# Der Server baut damit, was er an /player/agent ausliefert, die Image-Skripte das eingebaute agent.pyz; der Agent prüft
# damit ein Update (pruefen), start.sh den Agenten auf der Boot-Partition (python3 agent.pyz --pruefen <datei>).
# Nur Standardbibliothek, keine relativen Importe: der Server lädt diese Datei einzeln.
import io, os, re, sys, zipfile

EINSTIEG = b"import agent.__main__  # noqa: F401  (startet den Agenten)\n"
NAME = re.compile(r"(agent/)?[a-z_]+\.py")


def _eintrag(name):
    i = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    i.compress_type, i.create_system, i.external_attr = zipfile.ZIP_STORED, 3, 0o100644 << 16
    return i


def bauen(ordner=None):
    """Alle Module aus ordner (Standard: der Ordner dieser Datei) als agent.pyz – Bytes."""
    ordner = ordner or os.path.dirname(os.path.abspath(__file__))
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        z.writestr(_eintrag("__main__.py"), EINSTIEG)
        for n in sorted(os.listdir(ordner)):
            if NAME.fullmatch(n):
                with open(os.path.join(ordner, n), "rb") as f:
                    z.writestr(_eintrag("agent/" + n), f.read())
    return puffer.getvalue()


def pruefen(roh):
    """Ist roh ein vollständiges agent.pyz? Einstieg und Paket vorhanden, nur Python-Module, jedes übersetzbar."""
    try:
        with zipfile.ZipFile(io.BytesIO(roh)) as z:
            namen = z.namelist()
            if len(set(namen)) != len(namen) or not {"__main__.py", "agent/__init__.py", "agent/__main__.py"} <= set(namen):
                return False
            for n in namen:
                if not NAME.fullmatch(n):
                    return False
                compile(z.read(n), n, "exec")
        return True
    except Exception:                       # alles, was keine brauchbare Datei ist – die Prüfung selbst darf nie abstürzen
        return False


if __name__ == "__main__":                  # Image bauen: python3 player/agent/paket.py <ziel.pyz>
    with open(sys.argv[1], "wb") as f:
        f.write(bauen())
