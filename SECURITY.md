# Security

SignageCast runs in your home or company network and controls what your screens show. Please report security problems
privately so they can be fixed before others learn about them. *Deutsch weiter unten.*

## Reporting a vulnerability

- Use **[Report a vulnerability](https://github.com/thefrozn/signagecast/security/advisories/new)** (GitHub private
  vulnerability reporting). Only the maintainers see the report.
- Please do **not** open a public issue, discussion or pull request for a security problem.
- Helpful: version (`/opt/signagecast/VERSION` or the admin's *Settings › System › Updates*), how SignageCast runs
  (Proxmox/LXC, Docker/Podman, server ISO, player image), the steps to reproduce and what an attacker could do.
- A fix comes as a new release.

## Supported versions

Only the **latest release** gets security fixes. Installations update with one click (or automatically) under
*Settings › System › Updates*; signed player images and the server ISO are published with every release. Please update
before reporting – the problem may already be fixed.

## Ports and who may reach them

| Port | Service | Reachable from | Sign-in |
|---|---|---|---|
| 8080 | Data service (TV page, admin API) | **127.0.0.1 only** | admin API: header `X-SignageCast: 1` (sent only by Cockpit and the Docker admin); TV page and its files open |
| 9090 | Cockpit (admin, LXC/server) | home network | Cockpit sign-in (Linux account) |
| 19090 | Own admin (`app/verwaltung.py`): **Docker/Podman: http, unencrypted**; since 0.75 LXC/VM/ISO: https (only once an account exists) | home network | named accounts (PBKDF2) with roles and – for *Content* – limits to channels and channel groups (checked here before a request reaches the service; since 0.82 a limited account sees only its own groups), session cookie (HttpOnly, SameSite=Strict, Secure on https); Docker start password in the container log until changed; 20 login attempts per minute and address; since 0.80 the REST API `/api/v1` (https only, off by default, bearer tokens stored as SHA-256, read-only or read-and-write, optional expiry, 120 requests per minute per token, wrong tokens slowed per address; same scope as MCP) |
| 8890 | Devices, webhook, announcement panel, MCP | home network (remote sites via Tailscale/Headscale) | per path, see below. **Unencrypted (http)** for the devices; panel, webhook and MCP also answer on **https** at the same port (since 0.96, own certificate as on 19090; fingerprint under Accounts & access), and http for these three can be blocked there (switch off by default; Docker without a certificate: http only). What travels in plain text when http is used: panel password at sign-in and the panel session, the webhook key, keys of AI computers (MCP – Claude Code, Cursor and VS Code stay on http, Claude Desktop uses https), the display key of browser devices, and everything the screens and the panel show – including calls (numbers, and names if the display shows them). Device keys are **not** sent at pairing: device and server agree on them by a Diffie-Hellman exchange |
| 8888 | MediaMTX: video stream for the TVs | home network | **none** – anyone who reaches the port sees and hears everything the screens of a channel show, including calls |
| 9222 + n | Chromium DevTools of the render chain | **127.0.0.1 only** | none |
| 8891 / 80 | Player (Pi/PC): offline copy / setup hotspot | 127.0.0.1 on the player / only in the player's own setup Wi-Fi | none |

**Recommended network:** put the screens and the server in a network or VLAN of their own, apart from guest Wi-Fi and
other devices; reach the admin only from your admin network; access from outside only through Tailscale/Headscale or a
reverse proxy with TLS – never by opening ports to the internet. Checklist for real use: [docs/GO-LIVE.md](docs/GO-LIVE.md).

Port 8890 checks every request in one place (`app/zugang.py`, since 0.72.5) before any endpoint sees it:

| Path | Sign-in |
|---|---|
| `/meldung`, `/alarm` | webhook key (`Authorization: Bearer …` or `?token=…`; since 0.96 the admin shows a hint after `?token=` – only the time is kept, in memory) |
| `/pult/…` | panel session (cookie) plus header `X-Pult: 1` for changes; each action needs the access's right (message, layout, switch TV, emergency; since 0.83 calling – also for reading the queue, it may contain names) |
| `/mcp` | key of a connected AI computer; no browsers (`Origin`), locked after 10 wrong keys per minute |
| `/player/…` | request signed with the device key, time ± 5 min |
| `/anzeige/<key>` and the direct-mode cookie | device's display key; only its own channel, only files of the TV page and its cameras, never the admin API; since 0.84 `POST /wiedergabe` (playback reports – channel and device come from the key, never from the report) |
| open on purpose | pairing pages (`/tv`, `/samsung`, `/tv/koppeln…`, `/player/koppeln…`), the player performance test (`/test…`), the panel page and its sign-in, `/mcp/koppeln` (one-time code) |

Wrong keys and passwords are slowed down (1 s) and limited per address (20 requests per minute, 120 for signed-in
panels). The list of all endpoints with their sign-in is in [`tests/endpunkte_liste.py`](tests/endpunkte_liste.py); a test
calls each of them without a valid sign-in and expects a refusal (`tests/test_endpunkte.py`, `tests/test_zugang.py`).

## Names in the calling system (since 0.83)

Names of people in the calling queue are kept **in memory only** – never in the database, files, log, history, backups,
notifications or server logs; the queue is empty at midnight and after a restart. The REST API accepts names but never
returns them, MCP neither accepts nor returns them. A test searches the data folder, database, log and a fresh backup for a
test name after calls. Details: [docs/CALLING.md](docs/CALLING.md#privacy-to-hand-to-your-data-protection-officer).

Which data SignageCast stores and which connections it makes to the internet: [docs/PRIVACY.md](docs/PRIVACY.md).

## Stored secrets (since 0.79)

Account passwords (PBKDF2-SHA256) and the keys of connected AI computers (SHA-256 only) are kept in the database
`/var/lib/signagecast/signagecast.db` (Docker: `/data/signagecast.db`), file mode 600, owner `signagecast` – like the JSON
files before. Backups contain them only *with credentials* (password-protected ZIP); a backup without credentials has
empty account tables. After the move the old files stay as `*.vor-sqlite` (600) for one release.

## Root tool and the service user's folders (since 0.86)

The update tool `werkzeug/aktualisieren.sh` runs as root, the admin runs as the service user `signagecast`. Up to 0.85
the tool read two files meant for tests – `update-quelle` (another download address) and `update-tag` (a fixed
version) – from `/etc/signagecast`, which belongs to the service user. Whoever had taken over the service user could
have made root install an older (genuinely signed) version, or – with a link to a root-only file – make root send that
file's content to an address of their choice. Since 0.86 these files are read only from a folder that belongs to root
(`/var/lib/signagecast-aktualisierung`, on the compact image `/var/lib/signagecast/.system`), only as plain files of root
(no link) and only in a fixed form (`vX.Y.Z`, `http(s)://…`) – `werkzeug/testquelle.py`. Found during the work on 0.86.
Likewise `installieren.sh` wrote and `chown`ed files in `/etc/signagecast` following links (a link `mediamtx.yml →
/etc/passwd` gave root with the next update); since 0.86 it writes there only through `werkzeug/sicher_schreiben.py`
(directory handle, `O_NOFOLLOW`, new file then rename, the folder must belong to the service user).

## Compact image (since 0.86)

The start password is created on the device at its first start (never in the image) and shown on its HDMI output until
it is changed. The system partitions are read-only; root-only state (A/B, the password file, Wi-Fi, hostname) lives in
`.system` on the data partition and is only accessed through directory handles. The Wi-Fi setup page exists only while
the hotspot is on (no network) and is not reachable from the home network.

**Island mode (since 0.98):** the Pi's own Wi-Fi uses WPA2 with a random password per device (14 characters; at least 12 when
changed) – there is no default password. It is stored root-only in `.system`, never returned by the admin or the API, and
shown on the TV only during setup, for 10 minutes after a change of the network and for 10 minutes after three short
starts (so physical access to the plug is access to the Wi-Fi, not to the admin). Packets are not forwarded between the own
Wi-Fi and the wired network. Port 80 on `10.42.0.1` only serves a start page; the admin stays on https. The data service
asks a root helper over a local socket (sender checked by the kernel) to change the network or set the clock. The clock is
set only after a successful login with *Manage* or *Content*, never by devices, and neither can be done over MCP or the API.

## USB drives (since 0.87)

Only on an installation directly on a computer (ISO, compact image). The admin never mounts anything itself: it writes a
wish list (UUID and “writing allowed”) to `/var/lib/signagecast/usb-auftrag.json`; a root helper with fixed steps
(`werkzeug/usb.py`) reads it without following links (plain file, one link, at most 16 KB, every UUID in a fixed form),
considers only disks on the USB bus that hold nothing mounted elsewhere (never the system disk, also when starting from a
USB SSD), only vfat/exfat/ntfs/ext4 with an explicit type, never two drives with the same UUID, and mounts them under
`/media/signagecast/<UUID>` (root-owned folders, no link; the mount point itself 700, so an unmounted drive is never
an empty folder to the service) with `nosuid,nodev,noexec,nosymfollow` – read-only unless writing is allowed (ext4
read-only also with `noload`: not even its journal is replayed). After mounting it checks the UUID again (`findmnt`)
and unmounts if another drive got the device name in between; if `lsblk` fails, nothing is unmounted. Labels and models coming from the drive are shortened and stripped of control characters.
Mounting a file system means the kernel parses data from the drive; this is the same exposure as any desktop
automount and needs physical access to plug the drive in – SignageCast only mounts drives an admin added. Access goes
through the existing storage location checks (relative paths, no escape) and only while the drive is really mounted.

## Side panel and framing (since 0.88)

The side panel (UI rule 21) shows the normal admin page of a referenced thing in a frame of the same admin. For this the
admin on 19090 sends `Content-Security-Policy: … frame-src 'self'; frame-ancestors 'self'` and
`X-Frame-Options: SAMEORIGIN` (before: `frame-ancestors 'none'` / `DENY`). Only a page from the **same address**
(scheme, host and port) may frame the admin – a foreign page still cannot (no clickjacking), and the admin itself may
only frame its own pages. The frame carries the same session cookie, so every request in the panel goes through the
same rights check as the page itself (role, channel restriction); there is no second, reduced detail page with its own
checks. `tests/test_layouts.py` fails if either value becomes wider than `'self'`.

**Problems per thing (`/api/probleme`, field `problem` in MCP/API lists):** only states the service already has
(storage locations, data sources, playlists, clips, devices, the YouTube key's last error code) – never a key,
password or token, and nothing is fetched for it.

## Google key and Google reviews (since 0.89)

**The Google key can be set but never read – a deliberate exception.** The admin (role *Manage*), MCP (`set_google_key`,
right *change*) and the REST API (`PUT /api/v1/google/schluessel`, token *read and write*) may set or remove the key for
the Places API (New); every reading path returns only whether one is saved (`/api/einstellungen` → `google.gesetzt`,
`get_google_status`, `GET /api/v1/google`) – not even masked. No backup contains it, not even *with credentials*;
restoring keeps the key of the running installation. It is sent only to `places.googleapis.com` in the header
`X-Goog-Api-Key`, never in an address. Tests: `tests/test_bewertungen.py`.

**Reviews only live, only in memory** (Google allows storing only the Place ID): fetched only while a screen shows the
element, at most once per interval (up to once a day), kept in memory until the next fetch and dropped after one
interval, on an error and when the key is removed; never in
`daten.json` (a player agent keeps that on its card for offline use), never in chart history, never in a backup. The TV
page gets them from `/bewertungen/<source>.json` (no-store) – only for a source that a *Google reviews* element in a layout
uses, only approved reviews. Player agent 2.4 passes this path through without keeping it; older agents (they keep small
answers on the card) get a 404 there. Author pictures come only from `*.googleusercontent.com`, at most 300 KB, only in
memory. The MCP preview picture (`vorschau-mcp.png`) is deleted right after reading. *Stay free* keeps only numbers on
disk – the requests of the current Google month (`google-abrufe.json`: month, details, search). Residual grey area: see
[LEGAL.md](docs/LEGAL.md#google-reviews-since-089).

## Mood clips (since 0.91)

The clips of the element *Mood* come from the fixed release assets `stimmung-1` and (since 0.93) `stimmung-2` on GitHub, not from an address someone
could set. Size and SHA-256 of each clip are fixed in `app/stimmung.py` (part of the signed package); a download is
written to a temporary file, cut off when it gets larger than expected and only kept when the checksum matches. A clip on
disk is checked again before it is served whenever its size or time changed; a changed file is deleted. The open TV path `/stimmung/<variant>.mp4` accepts
only the fixed names from `app/stimmung.py` (no paths, no own files). Downloads start only when a layout uses the element, one at a time,
and wait 10 minutes after a failure. Since 0.93 the TV page reports whether it can play 4K/H.265 and which clips failed
(`h265`, `sti_fehler` on `daten.json`): only known clip names are kept, in memory only, for at most 1000 devices; they
only produce hints and never change a layout.

## Backup with credentials only for *Manage* (fixed in 0.88.1)

From 0.77 to 0.88.0 an account with the role *Content* or *Read only* could fetch `GET /api/sicherung?geheim=1` on
19090 – the backup as JSON **with all credentials in plain text** (Home Assistant token, YouTube key, Telegram,
webhook key, backup password, secret headers of data sources, device data of the players). The role check let every
read request through except a short list, and `/api/sicherung` was missing from it (only `/api/sicherung/datei` was
listed). Only installations with such accounts were affected; the admin itself never used this request. Since 0.88.1 the
whole request is *Manage* only (`app/rollen.py`, `tests/test_rollen.py`). **If you had accounts with *Content* or *Read
only*: renew the credentials listed above.** Found during the work on 0.89.

---

# Sicherheit (Deutsch)

**Lücke melden:** bitte vertraulich über **[Report a vulnerability](https://github.com/thefrozn/signagecast/security/advisories/new)**
(private Meldung bei GitHub), nicht als öffentliches Issue. Hilfreich sind Version, Betriebsart, Schritte zum Nachstellen
und was ein Angreifer tun könnte. Die Behebung kommt als neue Version.

**Datenschutz:** welche Daten SignageCast speichert und welche Verbindungen es nach außen aufbaut, steht in
[docs/PRIVACY.de.md](docs/PRIVACY.de.md).

**Gespeicherte Geheimnisse (seit 0.79):** Passwörter der Zugänge (PBKDF2-SHA256) und Schlüssel der KI-Computer (nur
SHA-256) stehen in der Datenbank `/var/lib/signagecast/signagecast.db` (Docker: `/data/signagecast.db`, Rechte 600, wie
vorher die JSON-Dateien). In Sicherungen nur *mit Zugangsdaten*; die alten Dateien bleiben ein Release lang als
`*.vor-sqlite` (600) liegen.

**Root-Werkzeug (seit 0.86):** Die Testdateien `update-quelle` und `update-tag` liest `aktualisieren.sh` (root) nur noch
aus einem Ordner von root, nur als echte Datei von root und nur in fester Form. Bis 0.85 lagen sie in `/etc/signagecast`
(gehört dem Dienst-Benutzer) – wer ihn übernommen hatte, konnte root eine ältere signierte Version installieren lassen
oder per Link root-Dateien nach außen schicken. Ebenso schrieb `installieren.sh` bei jedem Update als root in
`/etc/signagecast` und änderte Besitzer, wobei es Links folgte (Link `mediamtx.yml → /etc/passwd` = root beim nächsten
Update); seit 0.86 nur noch über `werkzeug/sicher_schreiben.py`. **Kompakt-Image:** Startpasswort entsteht erst am Gerät und steht nur
bis zur Änderung am HDMI; Systempartitionen schreibgeschützt; Einrichtungsseite nur, solange der Hotspot läuft.
**Inselbetrieb (seit 0.98):** eigenes WLAN mit WPA2 und zufälligem Passwort je Gerät (14 Zeichen, bei Änderung mindestens
12), kein Standardpasswort; nur für root gespeichert, nie über Verwaltung oder API lesbar. Am Fernseher steht es nur bei der
Einrichtung, 10 Minuten nach einem Netzwerkwechsel und 10 Minuten nach drei kurzen Starts – wer an den Stecker kommt, kommt
also ins WLAN, nicht in die Verwaltung. Kein Durchgang zwischen eigenem WLAN und Kabelnetz; Port 80 zeigt nur eine
Startseite, die Verwaltung bleibt https. Die Uhr stellt nur eine erfolgreiche Anmeldung mit *Verwalten* oder *Inhalte*, nie
ein Gerät; Netzwerk und Uhr lassen sich nicht über MCP oder API ändern.

**USB-Datenträger (seit 0.87):** Die Verwaltung bindet nichts selbst ein, sie schreibt nur eine Wunschliste (UUID,
Schreiben ja/nein). Ein root-Helfer mit festem Ablauf liest sie ohne Link-Verfolgung, nimmt nur Platten am USB ohne
Systemteile (nie die Systemplatte, auch nicht beim Start von USB-SSD), nur vfat/exfat/ntfs/ext4 mit festem Typ, nie
zwei mit gleicher UUID, und bindet unter `/media/signagecast/<UUID>` (Punkt 700) mit
`nosuid,nodev,noexec,nosymfollow` ein, ohne Schreibrecht nur lesend (ext4 dann ohne Journal); danach prüft er die UUID
noch einmal. Zugriff nur, solange der Datenträger wirklich eingebunden ist.

**Seitenpanel (seit 0.88):** Das Panel zeigt die normale Detailseite eines verwiesenen Dings in einem Rahmen derselben
Verwaltung. Dafür sendet 19090 `frame-src 'self'; frame-ancestors 'self'` und `X-Frame-Options: SAMEORIGIN` (vorher
`'none'`/`DENY`): Einbetten darf nur eine Seite derselben Adresse (Schema, Host, Port), fremde Seiten weiterhin nicht
(kein Clickjacking). Im Rahmen gilt dieselbe Sitzung und dieselbe Rechteprüfung (Rolle, Kanal-Beschränkung).
`/api/probleme` und das Feld `problem` in MCP/API enthalten nur vorhandene Zustände, nie Schlüssel oder Passwörter.

**Google-Schlüssel und Google-Bewertungen (seit 0.89):** Der Schlüssel lässt sich setzen, aber nie lesen – **bewusste
Ausnahme**: Verwaltung (Rolle *Verwalten*), MCP (`set_google_key`, Recht *ändern*) und REST-API (`PUT
/api/v1/google/schluessel`, Token *lesen und schreiben*) setzen oder entfernen ihn; jeder lesende Weg sagt nur, ob einer
gespeichert ist (`google.gesetzt`, `get_google_status`, `GET /api/v1/google`) – nicht einmal maskiert. Keine Sicherung
enthält ihn, auch nicht *mit Zugangsdaten*; beim Einspielen bleibt der laufende. Er geht nur an `places.googleapis.com`
im Kopf `X-Goog-Api-Key`, nie in einer Adresse. Bewertungen nur live und nur im Arbeitsspeicher (Google erlaubt nur die
Place ID): geholt nur, solange ein Bildschirm den Baustein zeigt, höchstens einmal je Abstand (bis einmal täglich), bis
zum nächsten Abruf im Arbeitsspeicher, nach einem Abstand, bei einem Fehler und ohne Schlüssel verworfen; nie in `daten.json` (die hebt der Player-Agent offline auf), nie im Verlauf,
nie in einer Sicherung. Die TV-Seite holt sie über `/bewertungen/<quelle>.json` (no-store), nur für Quellen eines
Bausteins *Google-Bewertungen*, nur freigegebene; Agent 2.4 reicht den Weg nur durch, ältere Agenten bekommen dort 404.
Autorenbilder nur von `*.googleusercontent.com`, höchstens 300 KB, nur im Arbeitsspeicher. Das MCP-Vorschaubild wird gleich
nach dem Lesen gelöscht. *Kostenlos bleiben* legt nur Zahlen ab (`google-abrufe.json`: Monat, Abrufe, Suchen). Restrisiko Grauzone: [LEGAL.de.md](docs/LEGAL.de.md#google-bewertungen-seit-089).

**Stimmungs-Clips (seit 0.91):** Die Clips des Bausteins *Stimmung* kommen von den festen Release-Assets `stimmung-1` und (seit 0.93)
`stimmung-2` auf GitHub, nicht von einer einstellbaren Adresse. Größe und SHA-256 stehen fest in `app/stimmung.py` (Teil des signierten
Pakets); ein Download wird abgebrochen, sobald er größer wird als erwartet, und nur bei passender Prüfsumme behalten. Vor
dem Ausliefern wird erneut geprüft, sobald sich Größe oder Zeit der Datei geändert haben; eine veränderte Datei wird gelöscht. Der offene Weg `/stimmung/<variante>.mp4` nimmt nur
die festen Namen aus `app/stimmung.py` an. Seit 0.93 meldet die TV-Seite, ob sie 4K/H.265 abspielen kann und welche Clips
scheiterten – nur bekannte Namen, nur im Arbeitsspeicher, höchstens 1000 Geräte; daraus werden nur Hinweise, nie eine
Änderung am Layout.

**Sicherung mit Zugangsdaten nur für *Verwalten* (behoben in 0.88.1):** Von 0.77 bis 0.88.0 konnte ein Zugang mit
*Inhalte* oder *Nur lesen* auf 19090 `GET /api/sicherung?geheim=1` abrufen – die Sicherung als JSON **mit allen
Geheimnissen im Klartext** (Home-Assistant-Token, YouTube-Schlüssel, Telegram, Webhook-Schlüssel, Sicherungspasswort,
geheime Kopfzeilen der Datenquellen, Gerätedaten der Player). Die Rollenprüfung ließ jede lesende Anfrage durch außer
einer kurzen Liste, und dort fehlte `/api/sicherung` (nur `/api/sicherung/datei` stand darin). Betroffen waren nur
Installationen mit solchen Zugängen; die Verwaltung selbst nutzte die Anfrage nie. Seit 0.88.1 nur noch *Verwalten*
(`app/rollen.py`, `tests/test_rollen.py`). **Gab es Zugänge mit *Inhalte* oder *Nur lesen*: die genannten Zugangsdaten
erneuern.** Gefunden bei der Arbeit an 0.89.

**Unterstützte Versionen:** nur die **neueste Version**. Aktualisieren unter *Einstellungen › System › Updates* (ein Klick
oder automatisch).

**Ports:** Datendienst 8080 und die DevTools der Render-Kette nur an 127.0.0.1; Cockpit 9090 und die eigene Verwaltung
19090 (Docker per http, sonst seit 0.75 per https und erst, wenn es einen Zugang gibt) mit eigener Anmeldung, Rollen und für *Inhalte* Beschränkung auf Kanäle und Kanalgruppen (geprüft in 19090, bevor eine Anfrage den Dienst erreicht) – dort seit 0.80 auch die REST-API `/api/v1` (nur https, Standard aus, Tokens nur als SHA-256, 120 Anfragen je Minute und Token, Umfang wie MCP); 8890 für Geräte, Webhook, Durchsage-Pult und MCP – jede Anfrage prüft eine Stelle
(`app/zugang.py`) je Pfad (Schlüssel, Sitzung mit Rechten, signierte Anfragen); 8888 ist der Videostream für die
Fernseher. Die Tabellen oben gelten genauso.

**Unverschlüsselt:** 8890 läuft für die Geräte per **http, unverschlüsselt**. Pult, Webhook und MCP antworten am selben
Port auch per **https** (seit 0.96, eigenes Zertifikat wie für 19090, Fingerabdruck unter Konten & Zugang); dort lässt
sich http für diese drei sperren (Schalter, Voreinstellung aus; Docker ohne Zertifikat: nur http). Im Klartext gehen bei
http: Pult-Passwort bei der Anmeldung und die Pult-Sitzung, der Webhook-Schlüssel, Schlüssel der KI-Computer (MCP –
Claude Code, Cursor und VS Code bleiben auf http, Claude Desktop nutzt https), der Anzeige-Schlüssel der Browser-Geräte
und alles, was Bildschirme und Pult zeigen – auch Aufrufe (Nummern, und Namen, wenn die Anzeige sie zeigt).
Geräteschlüssel gehen beim Koppeln **nicht** über die Leitung: Gerät und Server vereinbaren sie per Diffie-Hellman. 19090 ist unter Docker/Podman **http,
unverschlüsselt**. 8888 hat **keine Anmeldung**: Wer den Port erreicht, sieht und hört alles, was die Bildschirme eines
Kanals zeigen, auch Aufrufe.

**Empfohlenes Netz:** Bildschirme und Server in ein eigenes Netz oder VLAN, getrennt von Gäste-WLAN und anderen Geräten;
die Verwaltung nur aus dem Admin-Netz; Zugriff von außen nur über Tailscale/Headscale oder einen Reverse-Proxy mit TLS –
nie Ports ins Internet öffnen. Checkliste für den Echtbetrieb: [docs/GO-LIVE.md](docs/GO-LIVE.md#deutsch).
