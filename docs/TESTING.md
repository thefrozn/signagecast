# How SignageCast is tested

What is checked before a version is published, and where you can see the results. *Deutsch: siehe unten.*

## 1. Automatic tests – on every push (public)

- `sh werkzeug/tests.sh` runs all Python tests in [`tests/`](../tests) (since 0.89.0: 1150 tests), compiles every module
  and checks the shell scripts with shellcheck. Run it yourself in a checkout; it needs only `python3` (plus
  `python3-pyzipper` for the backup tests).
- [`tests/endpunkte_erwartet.json`](../tests/endpunkte_erwartet.json) records the answer of **every API endpoint**
  with and without sign-in (status, fields, type). If a change alters an answer, a test fails – changes to the API
  are always visible in the diff.
- The same runs on GitHub Actions for every push and pull request
  ([workflow `tests.yml`](../.github/workflows/tests.yml), logs public:
  [Actions](https://github.com/thefrozn/signagecast/actions/workflows/tests.yml)). The workflow also builds the
  container image and starts it once (service, admin, start list).

## 2. Before every release – on real installations

These run by hand on fresh test instances (not on a production system) and are summarised in the
[CHANGELOG](../CHANGELOG.md) under **Tested:** for each version (since 0.77).

| Check | How |
|---|---|
| **Update from the previous version** | Proxmox LXC: previous version installed, then updated to the new one. Docker: previous image started, then the new image on the same data volume. Settings, accounts and passwords must survive. |
| **Browser test** | Headless Chromium opens the admin pages of the changed area (and for 0.77 each role); no JavaScript errors, screenshots are checked. Since 0.88 also the side panel: warning sign at an element with a broken source, open and close in the layout editor without losing unsaved changes, role *Content* with a channel restriction sees a foreign layout as view only, and the panel inside Cockpit (frame in a frame). Since 0.89 Google reviews against a Google stand-in on 127.0.0.1 (`SC_GOOGLE_TEST`): key never readable, place search, approval, only approved reviews on screen and never in `daten.json`, at most one request while showing, old player agents get nothing, *stay free* stops at the limit, nothing on disk. |
| **Feature test** | The new feature over the real API/ports, including what must be refused (e.g. a role that may not change something). Test accounts use random passwords and are deleted afterwards. |
| **Consumption** | [`werkzeug/leistung_messen.py`](../werkzeug/leistung_messen.py) measures CPU and memory of the render chain and lost frames, in **stream** and **direct** mode, against the previous version on the same machine. If it is worse (more than 10 % CPU/memory, new lost frames, lower frame rate), the version is **not** published. |
| **Pi image in an emulator** (since 0.78.1) | When the player changes: the released Pi image runs in an ARM64 virtual machine (QEMU) against a test server – first start, agent update, power cut, direct mode, offline copy with the server stopped. No Pi hardware there (HDMI, CEC, Wi-Fi, video decoding), so it does not replace a real Pi. |
| **Compact image in the emulator** (since 0.86) | Every release: the compact image of the new state in the same ARM64 emulator with 4 GB; the emulator follows the Pi bootloader (`autoboot.txt`, `tryboot` exactly once, a faked Pi 3). First start with start screen and its own start password, admin 19090, HDMI device, stream mode off, pairing a second device, the display keeps changing during a video conversion, update A→B confirmed, restore (a playlist made after the update is gone), a broken update rolls back by itself, power cut during the trial start and while copying, Pi 3 message. Not on real hardware: bootloader/EEPROM, stutter under 50 ms, Pi 4 hardware encoder, under-voltage, Wi-Fi hotspot. |
| **Installation ISO and PC player** (since 0.81.1) | The ISO of the new version is installed in a VM with Secure Boot like a user would (language, password, erase disk, HDMI); afterwards from outside: login on 19090 with the installer password, version, HDMI device, only the expected ports open. The PC player image of the new version boots in a VM with Secure Boot against a test server: pairing, direct mode, offline copy, power cut. Not a replacement for real hardware (graphics/decoding, HDMI sound, Wi-Fi). |
| **Signed release** | `release.sh` builds the package and SBOM, signs them with minisign, and afterwards downloads them again from GitHub and verifies the signature. |

Things that could not be tested on real hardware are marked as *untested* in the CHANGELOG or manual.

## Deutsch

- **Automatisch bei jedem Push (öffentlich):** `sh werkzeug/tests.sh` – alle Python-Tests in `tests/` (seit 0.89.0:
  1150), Übersetzbarkeit, shellcheck; dazu `tests/endpunkte_erwartet.json` mit der Antwort jedes API-Wegs. Läuft auf
  GitHub Actions samt Probestart des Container-Images; die Protokolle sind öffentlich.
- **Vor jedem Release auf frischen Test-Instanzen:** Update von der Vorversion (Proxmox-LXC und Docker auf demselben
  Datenträger), Browser-Test ohne JavaScript-Fehler (seit 0.88 auch das Seitenpanel: Warnsymbol, Öffnen/Schließen im
  Layout-Editor ohne Verlust, Rolle *Inhalte* sieht fremdes Layout nur zum Ansehen, Panel in Cockpit; seit 0.89 Google-Bewertungen gegen ein nachgebautes Google auf 127.0.0.1: Schlüssel nie lesbar, Ortssuche, Freigabe, nur freigegebene am Bildschirm, nie in `daten.json`, alter Agent bekommt nichts, „kostenlos bleiben“ stoppt an der Grenze, nichts auf Platte), Test der neuen Funktion über die echten Ports (auch was abgelehnt
  werden muss), Messung von Stream- und Direktmodus gegen die Vorversion – ist sie schlechter, wird nicht
  veröffentlicht –, bei Änderungen am Player das Pi-Image in einem ARM64-Emulator (ersetzt keinen echten Pi), seit 0.81.1 das
  Installations-ISO (Installation wie ein Nutzer in einer VM mit Secure Boot) und das PC-Player-Image in einer VM, signiertes
  Release mit Gegenprobe. Ergebnis je Version im CHANGELOG unter **Tested:**.
- Was nicht auf echter Hardware geprüft werden konnte, steht als *ungetestet* im CHANGELOG oder Handbuch.
