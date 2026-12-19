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

## 3. Endurance run (before 0.93.1, December 2026)

Once, before SignageCast went into real use in a waiting room: **12.5 hours** on a fresh test server (Proxmox LXC,
version 0.93.0), not a production system.

| Setup | |
|---|---|
| Server | fresh LXC container, practice template on the channel, calling system on (display “the number only”, destination with chime) |
| Screens | the released Pi image (agent 2.8) in the ARM64 emulator in **direct mode**, a browser device (headless Chromium) in **direct mode**, a client reading the **stream** of the channel the whole time |
| Load | a call every 2–5 minutes (224 calls, each with a made-up name so that leaks can be searched for) |
| Measured | every 30 minutes: memory, CPU, threads and open files of the data service, the stream chain, the player (agent with Chromium) and the browser device |
| Failures | after 4 h **power cut** (server container stopped hard, started again after 90 s); after 8 h **network out for 10 minutes** (server without network, calls made in the meantime) |

![Memory per component over 12.5 hours](img/tests/dauerlauf-0.93.svg)

| Component | Memory (RSS) start → end, min–max | Threads | Open files | CPU (mean) |
|---|---|---|---|---|
| Data service | 46 → 85 MB, 42–89 MB | 37 | 17–18 | 0.3 % |
| Stream chain (MediaMTX + render) | 1409 → 1399 MB, 1201–1460 MB | 170–181 | 476–518 | 22 % |
| Player: agent + Chromium (emulator) | 1354 → 1536 MB, 1354–1550 MB | 147–164 | 533–582 | 37 % (emulated CPU) |
| Browser device (Chromium) | 1036 → 1050 MB, 1036–1107 MB | 123–138 | 422–447 | 0.9 % |

**Result:**
- **No growth over time:** memory, threads and open files stay level. The data service settles at about 85 MB after
  the daily search for live videos (it ran after the restart) and stays there; the player grows once in the first
  hour (Chromium cache in memory) and then stays flat.
- **Power cut:** the server came back by itself; the next call was on the screens two minutes later; the player stayed
  online in direct mode with its full offline copy. The one call made while the server was off was refused, as expected.
- **Network out:** the screens kept showing (direct mode, offline copy). After the network came back, new calls
  showed again. **The 5 calls made during the outage were not shown full-screen afterwards** – the full-screen call is
  shown only at the moment of calling. The server still held them, and a screen loads the list of the last calls when
  it reconnects, which the element *Calling (waiting room)* shows – the practice template used here has no such element,
  so this was not seen on screen in this run. Advice for real use:
  add the element, and use *Call again* after a network failure – see [GO-LIVE.md](GO-LIVE.md).
- **Names:** after 224 calls with names, the made-up name was in **no** file on the server, not in the database, the
  journal or a fresh backup, and not on the player (files, journal, offline copy) or in the browser device's profile.
- Not covered: real Raspberry Pi hardware (the emulator has no video decoding, HDMI or Wi-Fi), a stream display that
  decodes the stream on its own hardware.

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
- **Dauerlauf vor 0.93.1 (Dezember 2026):** 12,5 Stunden auf einem frischen Test-Server (Proxmox-LXC, 0.93.0) mit
  Praxis-Vorlage und Aufrufsystem (nur Nummer), Pi-Image im Emulator und Browser-Gerät im Direktmodus, dazu ein
  Stream-Abruf; alle 2–5 Minuten ein Aufruf (224, mit erfundenem Namen), alle 30 Minuten Speicher, CPU, Threads und
  offene Dateien gemessen; nach 4 h Strom weg, nach 8 h 10 Minuten Netz weg. Ergebnis: kein Anstieg über die Zeit;
  nach dem Stromausfall kam alles von selbst wieder; ohne Netz zeigten die Bildschirme weiter. Die 5 Aufrufe während
  des Netzausfalls erschienen danach nicht im Vollbild (das gibt es nur im Moment des Aufrufs); der Server hatte sie
  noch, und der Baustein „Aufruf (Wartezimmer)“ zeigt die Liste der letzten Aufrufe – die verwendete Vorlage hat ihn
  nicht, am Bildschirm war das in diesem Lauf also nicht zu sehen. Für den Betrieb: Baustein ins Layout, nach einem
  Ausfall „Erneut aufrufen“. Der erfundene
  Name stand danach nirgends: nicht auf Platte, in Datenbank, Journal oder Sicherung des Servers, nicht auf dem Player
  und nicht im Profil des Browser-Geräts. Tabelle und Diagramm oben ([Abschnitt 3](#3-endurance-run-before-0931-december-2026)).
- Was nicht auf echter Hardware geprüft werden konnte, steht als *ungetestet* im CHANGELOG oder Handbuch.
