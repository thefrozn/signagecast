#!/bin/sh
# SignageCast – alle Tests mit einem Befehl (seit 0.72.3), im Projektordner oder von überall:
#   sh werkzeug/tests.sh [-v]
# Python-Tests (tests/test_*.py), Übersetzbarkeit des Datendienstes und – wenn shellcheck installiert ist – die
# Shell-Skripte. Dasselbe läuft bei jedem Push auf GitHub (.github/workflows/tests.yml). Rückgabe ≠ 0 bei einem Fehler.
set -eu
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests "$@"
python3 -m py_compile app/*.py player/agent/*.py
if command -v shellcheck >/dev/null 2>&1; then
  shellcheck -S warning install.sh installieren.sh werkzeug/aktualisieren.sh werkzeug/tests.sh render/tv-render.sh docker/start.sh \
    proxmox/ct.sh iso/bauen.sh iso/spaet.sh iso/ersteinrichtung.sh
else
  echo "Hinweis: shellcheck fehlt – Shell-Skripte nicht geprüft" >&2
fi
