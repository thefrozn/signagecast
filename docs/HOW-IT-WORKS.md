# SignageCast – how it works

[← README](../README.md) · [installation](INSTALL.md) · [hardware](HARDWARE.md) · [manual](MANUAL.md)

## Parts

| Part | Where | Task |
|---|---|---|
| Data service `signagecast` | `/opt/signagecast/app/`, only 127.0.0.1:8080 | TV page, Home Assistant values, stream list, search, quality watch, API for the admin |
| Render chain | `/opt/signagecast/render/tv-render.sh` | Xvfb + Chromium (capture size per TV, default Full HD) → ffmpeg → Intel GPU (scale, H.264/H.265) + AAC → MediaMTX |
| MediaMTX `signagecast-mediamtx` | `/opt/mediamtx`, port 8888 | HLS stream, starts rendering on demand |
| Admin | `/usr/share/cockpit/signagecast`, port 9090 | Cockpit extension (Docker/Podman: same page served by `app/verwaltung.py` with its own login) |
| Settings / data | `/etc/signagecast/`, `/var/lib/signagecast/` | backup and restore in the admin |

Only the Python standard library and Debian packages are used. Third-party components and picture sources:
see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Live demo (GitHub Pages)

Since 0.64 <https://thefrozn.github.io/signagecast/> shows the real TV page without a server. `werkzeug/demo_bauen.py`
builds it from the current code on every release (workflow *Live-Demo*): a copy of `www/` whose `index.html` loads
`demo/demo-netz.js` first – it answers `/daten.json`, `/durchsage.json` and `/meldung/…` from `demo-daten.json`
(templates from `layouts.vorlagen()`, element values from `quellen.baustein_werte()` with `demo/beispiel.json`) and
computes time, date and sun position in the browser. A Content-Security-Policy and the fetch replacement allow only
requests to the page's own server; no YouTube, radio, cameras, cookies, tracking or external fonts. The real TV page is
not changed. A test checks that every field `tv_daten()` delivers is also set by the demo.

## Good to know

- Only public YouTube pages and the **official embed player** are used; streams whose operators do not allow embedding
  are not shown. If YouTube reports too many requests, SignageCast pauses for an hour. Nothing is circumvented.
- **YouTube Data API (since 0.63, optional):** with your own key (Live videos → Automation) the nightly search uses
  `search.list` (live, embeddable; 100 units per term) and the checks `videos.list` (1 unit per 50 videos) instead of
  YouTube pages; channels are only searched again (100 units) when their known live video has ended. The API does not
  tell the offered resolution – the last known value is kept, otherwise the guard judges the picture while playing.
  Quota used up: no YouTube requests until midnight Pacific time. The key is shown as •••• and left out of backups
  without secrets. Without a key everything works as before.
- **YouTube in stream mode per channel (since 0.63):** *Show YouTube in stream mode too* (on by default). Off: the
  render chain loads the page with `kette=1` and gets own media only; TVs and players in direct mode and HDMI on the
  server keep YouTube.
- **Private use (since 0.61 stated in the interface):** YouTube's terms allow private, non-commercial use only. In
  business or public places show own media (video window option `herkunft: "medien"`, set in the business templates,
  or per channel) – see [legal notes](LEGAL.md#youtube-and-commercial-use). In stream mode the server records the
  picture and passes it on; for YouTube content direct mode (official player on every TV) is the cleaner way.
- **Stream checks (since 0.31):** every 5 minutes up to 6 streams are checked on YouTube – first those where daylight
  starts within 30 minutes, then daytime streams not checked for 2 hours, then night streams not checked for 6 hours.
  Separately, each TV reports its next two streams; the data service checks them if their last check is older than
  20 minutes (at most 10 per 5 minutes). One page request gives live state and offered resolution.
- The small browser extension `render/h264-fluessig` tells YouTube that H.264 up to 1080p plays smoothly – Chromium in
  the container decodes without GPU and would otherwise report “not smooth”, and YouTube would deliver only 144p.
- The admin user `tvadmin` has no administrator rights in the container.
- **Data sources:** only http/https, response at most 1 MB (pictures 5 MB), 10 s timeout, interval 30 s to 24 h; on
  errors the next attempt waits longer (up to 1 h). Secret headers are shown as •••• and left out of backups unless you
  tick “include secrets”. The TV page only receives the finished values, never addresses or keys.
- **Cameras:** RTSP/HLS cameras are pulled by MediaMTX only while a TV shows them and can only be read inside the
  container (not on port 8888 from the network). The camera must deliver **H.264** (Chromium in the container cannot
  decode H.265). Rootless Podman with the default port forwarder may hide the client address – use host networking there.
- **Web pages** are embedded live only if the site allows it (X-Frame-Options / frame-ancestors). The *screenshot* mode
  loads the page in a short-lived headless Chromium inside the container (fresh profile each time, no cookies or
  logins kept) only while a TV shows it, one page at a time at low priority. Please respect the site's terms of use.
- **Internet check (since 0.38):** while a TV shows live videos, the data service opens one TCP connection to the
  YouTube embed host every minute (no HTTP, no data). Two failures in a row = offline: the TV page gets `offline` and
  shows own media or a local picture; strike reports are ignored meanwhile.
- **Picture check (since 0.38):** every 2 minutes per running TV one frame of the virtual screen (Xvfb, what is
  captured) is grabbed at 160 × 90 grey with `ffmpeg -f x11grab` at low priority – not from the stream, because a reader
  there would count as a viewer and keep the chain running. Black or (with a visible clock) unchanged three times in a
  row → reload the TV page; next time restart the chain and notify.
- **Change log and layout versions (since 0.38):** `/var/lib/signagecast/protokoll.json` (last 500 entries, kind and
  area only) and `layout-versionen.json` (10 per layout, 10 deleted layouts); both are in backups. The Cockpit user
  name is sent along for the log only – access is decided by Cockpit as before.
- **Database (since 0.79):** `/var/lib/signagecast/signagecast.db` (SQLite from the Python standard library, 600) holds
  the change log, layout versions, admin accounts (19090), connected AI computers, the media library catalogue,
  playlists and their entries – everything else stays JSON. Only `app/datenbank.py` speaks SQL; the other modules keep
  their data shapes, so no API answer changed. WAL mode, foreign keys on, schema version in `PRAGMA user_version` with
  step-by-step migrations, `integrity_check` at every start (a failure shows under *To do*). On the first start of 0.79
  `app/umzug.py` moves the JSON files in **one** transaction; the old files stay as `*.vor-sqlite` (removed one release
  later at the earliest). Since 0.81 the old files keep their name (copied, not renamed), and `einstellungen.json`
  and `galerie/eintraege.json` are written in full alongside the database (which stays authoritative), so “Back to
  previous version” to 0.78 finds them; 0.79/0.80 had renamed or shortened them, and 0.78 then deleted the playlist
  pictures while tidying up – 0.81 restores them at start. If a file cannot be read, nothing is moved and SignageCast keeps working with the files
  (message under *To do*). `verwaltung.json` stays as a small marker without secrets – deleting it and restarting still
  resets the accounts (forgotten password). Backups contain a copy made with SQLite's backup API (without accounts and
  AI computers unless “with credentials”); restoring prefers it over the JSON files next to it.
- **MCP server (since 0.39):** `/usr/local/bin/signagecast-mcp` → `app/mcp.py`, JSON-RPC over stdio, started by the
  assistant via SSH (or `docker exec -i`). It only calls the local admin API (127.0.0.1:8080) and offers content tools
  – no system functions. Preview pictures: `/api/vorschau/bild` runs a short-lived headless Chromium on
  `/?tv=…&layout=…&vorschau=1` (960 × 540, one at a time, low priority).
- **MCP in the home network (since 0.40):** the panel/webhook server (port 8890, `PultServer`) peeks at the first byte
  of each connection – `0x16` (TLS handshake) → https with a self-made certificate (`/var/lib/signagecast/tls/`, EC
  P-256, 10 years, `openssl` once), otherwise http as before. `POST /mcp` (Streamable HTTP, JSON answers, `202` for
  notifications, `GET` → 405) runs `mcp.verarbeiten()` in the service process with `Authorization: Bearer <key>`;
  `app/kizugang.py` keeps the connected computers in `ki-zugaenge.json` (since 0.79 in the database; 600, only SHA-256
  of keys and codes, not restored from backups). Claude Desktop gets an `.mcpb` (ZIP: `manifest.json`, `server/index.js` = `app/mcp_bruecke.js`,
  `server/verbindung.json` with URL, certificate and a one-time code); the bridge pins the certificate (`ca`), swaps
  the code at `POST /mcp/koppeln` for a key and keeps it in `~/.signagecast/mcp-<id>.json` (600). Wrong keys/codes:
  1 s delay, 10 per minute and address → 429. Requests with `Origin` → 403. Right *lesen* → only tools without
  changes, in the list and when called.
- **Offline copy (since 0.51):** players in direct mode with an image from 0.51 on report `offline` in
  `/player/melden`; the answer carries a fingerprint of everything their channel needs. When it changes, the player
  asks `/player/offline` (signed like all player answers) for the list – path, size, SHA-256 and rank (0 page, 1 layout
  pictures, 2 gallery/PDF, 3 own media; `app/offline.py`) – and fetches the files through its display access
  (`/anzeige` cookie, only its own channel). On the player (`player/agent/offline.py`, class `Offline`): partition `SCCACHE`
  (ext4, mounted `noexec`), files stored under their checksum, a local service on `127.0.0.1:8891` that serves the
  copy, passes live data through and, when the server does not answer, returns the last `daten.json` with `offline`
  and `player_offline` set and without streams, clips, radio, announcement, alarm and message. The limit
  (`offline_mb`, default 512, 0 = off) is in `player.json`. Details and limits: [PLAYER.md](PLAYER.md#offline-copy-since-051).

## Updates and backups

**Updates tab** (LXC and native installations): available Debian updates (security updates marked) and the latest
SignageCast release, with buttons to check, install all, install security updates only, update SignageCast and restore
the state before the update. Optionally automatic – system (all or security only) and SignageCast separately – but only
within a maintenance window and only while nobody is watching. Default: notify only.

- **Signed releases:** from v0.13.0 every release is signed with [minisign](https://jedisct1.github.io/minisign/).
  The in-app update and `install.sh` only install a package whose signature matches the public key built into
  SignageCast – a checksum alone would not help if the GitHub account were taken over.
  Public key: `RWS+1ozfjYuftY7DYt4RjDJLsJKenGkFL7prSxRjeDuk3c+++cclZqgD`
  (check manually: `minisign -Vm signagecast-vX.Y.Z.tar.gz -P <key>`).
- **Software bill of materials (SBOM, from v0.30.0):** every release carries `signagecast-vX.Y.Z.cdx.json`
  (CycloneDX 1.5: the bundled third-party components with checksums, MediaMTX and the Debian packages the
  installation adds), listed in `SHA256SUMS` and signed like the package. The Raspberry Pi image has its own SBOM with
  every package and version (`signagecast-player-vX.Y.Z.cdx.json`; its checksum is part of the signed image
  description). The container image on GHCR carries an SPDX SBOM and provenance as build attestations
  (`docker buildx imagetools inspect ghcr.io/thefrozn/signagecast:X.Y.Z --format "{{ json .SBOM }}"`). Feed them to
  a scanner such as Grype or Trivy, e.g. `grype sbom:signagecast-player-vX.Y.Z.cdx.json`.
- **Safe update (since 0.85: state before the update):** before anything changes, `installieren.sh` stops the service
  and saves program and data completely with `werkzeug/stand.py` (database as a consistent SQLite copy, small files
  copied, media files as hard links – they are only ever replaced by new files, never written in place; checked again
  before restoring). The last two states are kept (root only). If SignageCast does not run within a minute after the
  update, the state before the update comes back automatically. *Restore state before the update* brings it back by hand.
  There are no backward database migrations: going back to an older version means exactly its own data from before the
  update. Docker/Podman: `docker/start.sh` saves the data before the first start of a new image and restores them on
  request (then the previous image has to be started).
- **How it works:** the admin page runs without root rights. It only drops a request file with one word (`pruefen`,
  `system`, `sicherheit`, `signagecast`, `zurueck`); a systemd path unit starts the fixed root script
  `werkzeug/aktualisieren.sh`, which accepts only these actions – no sudo, no polkit.
- **Docker / Podman:** updates come with the image (`docker pull …`, `podman auto-update`); the tab shows the commands.
- **Compact image (Raspberry Pi, since 0.86):** the running system is read-only, so every update (SignageCast, system,
  security) goes into the free system partition: `kompakt/kompakt.py` copies the running system there, installs inside
  it (`installieren.sh` with `SC_CHROOT=1`, nothing starts), saves the state of the data, and restarts once into it
  (`reboot "0 tryboot"`, `autoboot.txt` with `tryboot_a_b=1`). After the trial start it waits until the data service
  (and the HDMI display) run, then writes the new side into `autoboot.txt`. If that does not happen, the Pi bootloader
  starts the old side next time and the data are restored before SignageCast starts. *Restore state before the update*
  switches `autoboot.txt` to the other side and restores the data the same way.

**Backup tab:** ZIP with settings, stream list, pictures and history; credentials only
in an AES-256 encrypted ZIP with a strong password; automatic backups; restore in the admin or when installing
(`SC_SICHERUNG=… SC_SICHERUNG_PASSWORT=…`).

**USB drives (since 0.87):** on the ISO and the compact image a USB drive can be a storage location. The data service
only writes a wish list (`usb-auftrag.json`: UUID, writing yes/no); `signagecast-usb.path` starts the root helper
`werkzeug/usb.py`, which also runs when a drive is plugged in or out (udev rule) and every 5 minutes. It mounts only
listed drives under `/media/signagecast/<UUID>` (`nosuid,nodev,noexec,nosymfollow`, read-only without writing) and
unmounts removed ones; its state (connected drives, errors) is `/run/signagecast-usb/zustand.json`. The data service
touches the folder only while something is really mounted there – an unplugged drive is an error (“not connected”),
never an empty folder, so nothing is deleted and backups do not land on the system disk.

---

## Deutsch (kurz)

**Aufbau:** Datendienst (`app/`, nur 127.0.0.1:8080) liefert TV-Seite und Werte; je Fernseher Xvfb + Chromium (Full HD)
→ ffmpeg → Intel-Grafik (Hochskalieren, H.265) → MediaMTX (HLS auf Port 8888, rendert nur, solange jemand zuschaut);
Verwaltung als Cockpit-Erweiterung (Docker/NAS: eigene Anmeldung auf 19090). Nur Python-Standardbibliothek und
Debian-Pakete.

**Gut zu wissen:** Nur öffentliche YouTube-Seiten und der offizielle Einbett-Player, nichts wird umgangen. YouTube
erlaubt nur private, nicht-gewerbliche Nutzung – an gewerblichen/öffentlichen Orten eigene Medien zeigen (seit 0.61
in den Geschäftsvorlagen voreingestellt), für YouTube besser Direktmodus statt Stream-Modus. Datenquellen
nur http/https mit Größen- und Zeitgrenzen; geheime Kopfzeilen bleiben im Container. Kameras liest nur MediaMTX im
Container (H.264 nötig). Webseiten live nur, wo die Seite das Einbetten erlaubt, sonst als Bildschirmfoto.
Seit 0.38: **Internet-Prüfung** (je Minute eine TCP-Verbindung zum YouTube-Player, nur wenn Live-Videos laufen; offline
→ eigene Medien bzw. lokales Bild, keine Strikes), **Bildprüfung** (alle 2 min ein Graustufenbild 160 × 90 vom
virtuellen Bildschirm, nicht vom Stream – schwarz oder mit Uhr stehend → neu laden, dann Kette neu starten und melden),
**Protokoll** und **Layout-Versionen** in `/var/lib/signagecast/` (Teil der Sicherung).

**Offline-Kopie (seit 0.51):** Player im Direktmodus (Image ab 0.51, Partition `SCCACHE`) halten Seite, Bilder, eigene
Medien und den letzten Datenstand lokal; Chromium zeigt `127.0.0.1:8891` (Dienst im Agenten). Der Server nennt die
Dateien in einer signierten Liste mit SHA-256 (`/player/offline`, `app/offline.py`); ohne Server liefert der Player den
letzten Stand ohne Livestreams, Durchsage und Alarm. Mehr: [PLAYER.md](PLAYER.md#offline-kopie-seit-051).

**Updates & Sicherung:** Reiter „Updates“ (System- und SignageCast-Updates per Knopf oder automatisch im Wartungsfenster,
nur wenn niemand zuschaut; Rückkehr zur vorigen Version, automatisch bei Fehlern) und „Sicherung“ (ZIP, mit Zugangsdaten
nur AES-256 mit starkem Passwort). Ab v0.13.0 sind alle Releases mit minisign **signiert**; Updates installieren nur
Pakete mit gültiger Signatur (öffentlicher Schlüssel `RWS+1ozfjYuftY7DYt4RjDJLsJKenGkFL7prSxRjeDuk3c+++cclZqgD`).
Ab v0.30.0 hat jedes Release eine signierte **SBOM** (CycloneDX) fürs Paket und fürs Pi-Image (alle Pakete mit
Version); das Container-Image trägt eine SPDX-SBOM als Attestierung.
Docker/NAS: Update über ein neues Image.
**USB-Datenträger (seit 0.87):** Auf ISO und Kompakt-Image schreibt der Datendienst nur eine Wunschliste
(`usb-auftrag.json`: UUID, Schreiben ja/nein); der root-Helfer `werkzeug/usb.py` (Path-Unit, udev beim An-/Abstecken,
alle 5 Minuten) bindet nur diese unter `/media/signagecast/<UUID>` ein (`nosuid,nodev,noexec,nosymfollow`) und hängt
abgezogene aus. Zugegriffen wird nur, solange wirklich etwas eingebunden ist – abgezogen gibt es eine Meldung, nie einen
leeren Ordner: Es wird nichts gelöscht, und keine Sicherung landet auf der Systemplatte.
