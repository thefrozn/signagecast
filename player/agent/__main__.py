# SignageCast Player – Einstieg: „python3 agent.pyz“ (auf dem Pi) oder „python3 -m agent“ (aus dem Quelltext).
# „--pruefen <datei>“ (seit 0.78.1, für start.sh): Rückgabe 0, wenn die Datei ein brauchbares agent.pyz ist.
import sys

if len(sys.argv) == 3 and sys.argv[1] == "--pruefen":
    from .paket import pruefen
    try:
        with open(sys.argv[2], "rb") as f:
            sys.exit(0 if pruefen(f.read()) else 1)
    except OSError:
        sys.exit(1)

from .start import main   # noqa: E402

main()
