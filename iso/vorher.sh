#!/bin/sh
# SignageCast – Schritt im Debian-Installer kurz vor dem Anlegen der Benutzer (finish-install.d/05signagecast, seit
# 0.81.1; preseed/early_command legt ihn ab). Debian löscht das Passwort für tvadmin in 06user-setup aus seiner
# Datenbank – hier ist es noch da. Es bleibt nur im RAM des Installers (/tmp); spaet.sh macht daraus den Hash für den
# Zugang auf 19090 und löscht die Datei. Kürzer als 8 Zeichen (Mindestlänge der Zugänge, der Installer selbst prüft
# keine Länge): einmal neu fragen – das neue Passwort gilt dann auch für die Anmeldung am Rechner.
set -e
# shellcheck source=/dev/null
. /usr/share/debconf/confmodule
debconf-loadtemplate signagecast /cdrom/signagecast/vorlagen
db_get passwd/user-password
PW=$RET
while [ ${#PW} -lt 8 ]; do
  db_fset signagecast/passwort seen false
  db_set signagecast/passwort ""
  db_set signagecast/passwort-nochmal ""
  db_input critical signagecast/passwort || true
  db_input critical signagecast/passwort-nochmal || true
  db_go || true
  db_get signagecast/passwort; A=$RET
  db_get signagecast/passwort-nochmal; B=$RET
  db_set signagecast/passwort ""
  db_set signagecast/passwort-nochmal ""
  if [ "$A" = "$B" ] && [ ${#A} -ge 8 ]; then
    PW=$A
    db_set passwd/user-password "$PW"
    db_set passwd/user-password-again "$PW"
  fi
done
( umask 077; printf '%s' "$PW" > /tmp/signagecast-passwort )
