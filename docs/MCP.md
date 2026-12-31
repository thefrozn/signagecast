# SignageCast with Claude and other AI assistants (MCP)

[← README](../README.md) · [manual](MANUAL.md) · [layout format](LAYOUT-FORMAT.md) · [Deutsch](#deutsch-kurz)

SignageCast has an **MCP server** ([Model Context Protocol](https://modelcontextprotocol.io)). An assistant such as
Claude (Claude Desktop, Claude Code), Cursor or VS Code can then manage the content directly: build and change
layouts, look at a preview picture, put a layout on a TV, send a ticker message or an announcement, upload pictures,
manage streams and data sources – in plain language, e.g. *“Make a calm layout for the waiting room with our logo and
the opening hours as ticker, show me a preview, then put it on the TV in the waiting room from 8 to 18 o'clock.”*


> Since 0.80 the same tools are also a REST API for your own programs: [API.md](API.md) (`/api/v1` on port 19090, https,
> bearer token). / Seit 0.80 gibt es dieselben Werkzeuge auch als REST-API für eigene Programme.
## Connect a computer (since 0.40) – in the admin, home network only

**Settings → AI assistants → Connect a computer**: give the computer a name, choose the program and whether it may
change content or only read, click *Connect*.

| Program | What you get | Connection |
|---|---|---|
| **Claude Desktop** | A file `signagecast-<name>.mcpb` is downloaded – double-click it (or drag it into Settings → Extensions) and choose *Install*. Start it within one hour. | HTTPS; the file trusts only the certificate of *this* SignageCast. It holds a one-time code, no permanent key: on its first start it fetches its own key and keeps it in `~/.signagecast/` on that computer. |
| **Claude Code** | A command to copy: `claude mcp add --transport http signagecast http://<IP>:8890/mcp --header "Authorization: Bearer sc_…"` | HTTP in the home network with the computer's own key – **unencrypted**, the admin warns about it. These programs do not accept the own certificate, so they stay on http; encrypted alternatives: Claude Desktop or SSH (below). With **Block http** on (Accounts & access, since 0.96) they do not connect. |
| **Cursor** | A button *Open in Cursor* (install link) and the entry for `mcp.json` | as Claude Code |
| **VS Code** | A command `code --add-mcp '{…}'` and the entry for `mcp.json` (Windows PowerShell swallows quotes – use the entry there) | as Claude Code |

- **Every computer has its own access.** The list shows name, program, right and when it was last used.
  **Remove** cuts it off immediately – the assistant on that computer gets “not connected” from then on.
- No computer connected = the interface is off (`/mcp` answers 404).
- The key for Claude Code, Cursor and VS Code is shown **only once**; SignageCast keeps only a checksum of it. Lost it?
  Remove the computer and connect it again.
- It runs on the port of the announcement panel (8890), which understands http and https. Nothing is opened to the
  internet – do not forward this port on your router.
- Claude Code, Cursor and VS Code reject self-made certificates, so they talk plain HTTP in the home network (like the
  panel). In a network you do not trust, use Claude Desktop or SSH (below).
- The certificate is created once (10 years) in `/var/lib/signagecast/tls/`. Set up anew or restored on another
  machine? Connect the Claude Desktop computers again (the list of computers is not part of the backup on purpose).

## Alternative: over SSH (since 0.39)

The assistant starts the MCP server on the SignageCast machine over SSH: `ssh <user>@<host> signagecast-mcp`. No
port, no key in SignageCast – whoever may log in with SSH may use it.

1. Allow SSH login with a key for a user on the SignageCast machine, e.g. `tvadmin`
   (Proxmox/Debian: `ssh-copy-id tvadmin@<IP>` once from the computer the assistant runs on).
2. Check: `ssh tvadmin@<IP> signagecast-mcp` waits for input – end it with Ctrl+D.
3. Add the server to the assistant:

**Claude Code**

```bash
claude mcp add signagecast -- ssh -T tvadmin@<IP> signagecast-mcp
```

**Claude Desktop** (`claude_desktop_config.json`)

```json
{"mcpServers": {"signagecast": {"command": "ssh", "args": ["-T", "tvadmin@<IP>", "signagecast-mcp"]}}}
```

**Docker / Podman:** on the host of the container `docker exec -i signagecast signagecast-mcp`
(command `docker`, arguments `["exec", "-i", "signagecast", "signagecast-mcp"]`); from another computer via SSH to
the host: `ssh -T user@host docker exec -i signagecast signagecast-mcp`. Connecting a computer in the admin works in
the container too (port 8890 must be published, as for the panel).

## What the assistant can do

| Tool | What it does |
|---|---|
| `status` | Version, internet, every TV with its current layout, playback, picture check; open problems |
| `list_tvs`, `list_layouts`, `get_layout` | TVs with layout, schedule, carousel; layouts with element types and where they are used |
| `get_layout_format` | The [layout format](LAYOUT-FORMAT.md) – the assistant reads it before building |
| `save_layout` | Create a layout or replace one; invalid parts are repaired and listed, the old version is kept |
| `list_animation_effects`, `set_element_animation` | Since 0.90: animations of an element like in PowerPoint – entrance, exit, emphasis; effect id, duration, delay, easing, repeat; checked like in the editor, the old layout version is kept; since 0.91 the group *magisch* (four exit effects with a `partikel` field, filter `group`) |
| `delete_layout`, `list_layout_versions`, `restore_layout_version` | Delete unused layouts, undo changes, bring back deleted ones |
| `preview` | Picture (960 × 540) of a TV page – as it is now, or with any layout without changing anything (the video window is a placeholder). Since 0.60 with **readability notes** per element, measured on the rendered page with the same rules as the layout editor: main text under 18 px (1080p) or any text under 12 px, contrast below 3:1, content that does not fit, an element completely covered, more than one live video. `save_layout` reports covering and live videos right away |
| `list_templates`, `create_layout_from_template` | The 16 ready layouts for places (since 0.60) – a copy to start from |
| `set_tv_layout`, `set_tv_schedule`, `set_tv_carousel` | What a TV shows and when |
| `send_ticker`, `end_ticker` | Ticker message along the bottom (optionally red) |
| `show_layout_for_a_while`, `end_layout_for_a_while` | Another layout for N minutes, then back by itself |
| `announce` | Announcement in the middle of the screen, optionally read aloud |
| `upload_picture`, `list_media`, `set_media`, `delete_media` | Pictures for layouts (logo, background) and own media for the video window |
| `list_streams`, `add_stream`, `update_stream`, `remove_stream` | Live cams |
| `list_sources`, `get_source_data`, `add_source_from_curl` | Own data sources with state, last value and the layouts using them; their values |
| `get_google_status`, `set_google_key` | Since 0.89: Google reviews – whether a Google API key is saved (`key_set`, **never the key**), the sources of kind `google_reviews` and the most requests per month they can cause; set or remove the key (right *change* only). The key can be set but never read back – a deliberate exception, see [SECURITY.md](../SECURITY.md). Places are searched and reviews approved in the admin |
| `add_source`, `update_source`, `delete_source`, `fetch_source_now` | Since 0.60: a source from an address (JSON, text, RSS, picture, iCal, camera – tested first), change name/address/interval, pause, delete (asks when layouts use it), fetch now |
| `upload_file` | Since 0.60: a PDF for the PDF element, a picture or video for the video window, a picture/PDF into a gallery folder, or a JSON/text/RSS/iCal/CSV file as data source (CSV columns are recognised) – from an http(s) address or as Base64 |
| `list_gallery`, `create_gallery_folder`, `delete_gallery_folder`, `delete_gallery_items` | Since 0.60: gallery folders – since 0.73 **playlists** (names kept): fixed or automatic, entries with duration and times |
| `list_files`, `set_file` | Since 0.73: the media library – all pictures, videos and PDFs with tags, validity and where they are used; change name, tags and validity |
| `set_playlist`, `add_to_playlist`, `set_playlist_entry` | Since 0.73: create or set up a playlist (fixed or automatic by tag, default durations), add files (also videos), duration/weekdays/time/validity per entry |
| `list_topics`, `save_topic`, `delete_topic`, `set_tv_topics` | Since 0.60: live video topics with search terms and title words, on/off overall and per TV |
| `get_video_settings`, `update_video_settings`, `run_stream_search_now` | Since 0.60: rotation (minutes per stream, daytime only, minimum quality) and the automatic stream search |
| `list_clips`, `save_clip`, `delete_clip`, `play_clip_now` | Since 0.60: clips at fixed times (e.g. *tagesschau in 100 Sekunden*, own video, YouTube; since 0.74 a playlist that plays once) |
| `set_tv_video` | Since 0.74: video window of a TV – live, own media or mixed; own media from a playlist instead of all marked files |
| `list_radio`, `search_radio`, `add_radio_station`, `remove_radio_station`, `set_tv_sound` | Since 0.60: internet radio and the sound of every TV (off, radio, original sound of the cams), volume |
| `list_players` | Raspberry Pi/PC players, **read only** (since 0.44): online, seconds since the last report, display mode wanted/actual, temperature, hints and the newest remote management entries – no keys, Wi-Fi or IP addresses |
| `list_pending_devices` | Devices waiting to be accepted (since 0.70: Samsung displays/TVs, TV browsers, Pis with the pairing image) – model, platform, since when; **without the code** |
| `accept_device` | Accept a waiting device with the code from its screen (the assistant asks you for it), name and channel (since 0.70) |
| `get_log` | Change log |
| `get_playback_report` | Since 0.84: playback report – plays, total time and complete plays per file (playlist entries, files in the video window, clips) with filters period, channel, group, file, tag, kind. Read only |
| `list_calls`, `create_call`, `call_entry`, `finish_call`, `delete_call` | Since 0.83: calling system for practices – the queue **without names** (number, destination, status); add an entry **by number only** and call it, call again, done, remove. Names are never readable or accepted here (privacy, [CALLING.md](CALLING.md)) |
| `list_channel_groups`, `save_channel_group`, `delete_channel_group` | Since 0.82: channel groups – a named selection of channels (e.g. “Waiting room”). A group passes nothing on; deleting it keeps the channels |
| `get_server_settings`, `update_server_settings` | Since 0.86: hostname and stream mode of the server; on the compact image for the Raspberry Pi also clock synchronized and under-voltage/throttling, since 0.98 the network mode (`network_mode`, `own_wifi_name`) and `clock_status`. Changing works only on the compact image (hostname, stream mode on/off); network and clock are read-only here – they are changed in the admin |
| `list_usb_storage`, `add_usb_storage`, `delete_usb_storage` | Since 0.87: USB drives (installation ISO, compact image) – connected drives (uuid, label, file system, size, mounted) and those added as storage location; add one (read-only unless `write: true`) or remove it (unmounted, nothing on it deleted). USB drives have no credentials – storage locations with passwords stay unavailable |
| `apply_to_channel_group` | Since 0.82: bulk action – write a layout, schedule, video source/playlist or sound to every channel of a group (`preview: true` first lists the channels; afterwards each channel keeps its own value). `announce`, `send_ticker` and `end_ticker` also take `groups` as target |

**Field `problem` (since 0.88):** `list_sources`, `list_gallery` (playlists), `list_clips`, `list_players`, `list_topics`
and the locations of `list_usb_storage` carry `problem` per entry – `null`, or `{"text", "cause"}` with the admin
address of the actual cause (e.g. `speicherorte/nas` for a data source reading from a broken storage location), the same
as the ⚠ in the admin. It never contains keys or passwords.

A computer with the right **only read** sees only the reading tools (status, lists, layouts, preview, templates, topics,
clips, radio, playlists, files, log).

**Deliberately not possible:** the red emergency screen (a false alarm by an assistant would do too much harm – people use
the announcement panel), updates, backups and restore, commands and settings for players, their terminal, Home Assistant
connection, storage locations with their credentials, passwords, keys and tokens (one exception since 0.89: `set_google_key`
sets the Google key – it is never readable), notifications, connecting further computers. Secret headers of data sources are shown as
••••.

## Safety

- Every change appears in System → **Log** as “MCP *computer*” (or “MCP *user*” over SSH); every layout change keeps
  a version (undo with `restore_layout_version` or in the admin). Connecting and removing computers is logged too.
- The tools tell the assistant which ones only read and which ones change or delete something, so it can ask you first.
- Wrong keys or codes: one second delay each, more than 10 per minute from one address → blocked for a minute.
- Requests from web pages in a browser are refused (header `Origin`), so a web page cannot use your assistant's access.
- Content that the assistant reads (data sources, web pages, stream titles) can contain text that tries to give it
  instructions. Let it ask before changes, give computers that only need to look the right *only read*, and check the
  log now and then.
- Pictures are fetched only from http/https addresses, JPG/PNG up to 10 MB. Files for `upload_file` too: PDFs and
  gallery files up to 100 MB, media up to 500 MB, data source files up to 1 MB – sent in pieces like the admin does.
- The preview uses a short-lived headless browser at low priority, one picture at a time; it never loads YouTube.

## Deutsch (kurz)

SignageCast hat eine **MCP-Schnittstelle**: Claude, Cursor, VS Code oder ein anderer Assistent verwaltet die Inhalte
direkt – Layouts bauen und ändern, Vorschaubild ansehen, Layout einem Fernseher zuweisen (auch Zeitplan, Karussell),
Laufschrift, Layout auf Zeit, Durchsage, Bilder hochladen, Streams und Datenquellen. **Seit 0.60** außerdem: Vorlagen als
Startpunkt, **Lesbarkeits-Hinweise** zur Vorschau (dieselben Regeln wie im Designer: Schrift, Kontrast, Überlauf, verdeckt,
mehrere Live-Videos), Datenquellen komplett (per Adresse anlegen, ändern, pausieren, löschen, jetzt abrufen), Dateien
hochladen (PDF, Bilder/Videos, Galerie, Datei-Quellen inkl. CSV), Galerie-Ordner, Themen mit Suchbegriffen, Live-Video-Suche,
Einspieler und Radio mit Ton je Fernseher. **Seit 0.73**: Mediathek (`list_files`, `set_file`) und Playlists – fest oder
automatisch per Schlagwort, Videos, Dauer und Zeiten je Eintrag (`set_playlist`, `add_to_playlist`, `set_playlist_entry`).

**Seit 0.40 per Klick im Heimnetz:** Einstellungen → **KI-Assistenten** → *Computer verbinden*: Name, Programm und Recht
(*Inhalte ändern* oder *nur lesen*) wählen.
- **Claude Desktop:** Datei `.mcpb` wird heruntergeladen – doppelt anklicken, *Installieren*, innerhalb einer Stunde
  starten. Verschlüsselt (HTTPS), die Datei vertraut nur diesem SignageCast und enthält keinen dauerhaften Schlüssel.
- **Claude Code / Cursor / VS Code:** fertiger Befehl bzw. Link mit eigenem Schlüssel je Computer (nur einmal angezeigt),
  im Heimnetz **unverschlüsselt** über http (die Verwaltung warnt; diese Programme nehmen das eigene Zertifikat nicht an).
  Verschlüsselt: Claude Desktop oder SSH. Ist unter Konten & Zugang „http sperren“ an (seit 0.96), verbinden sie sich nicht.
- **Entfernen** in der Liste sperrt den Computer sofort. Ohne verbundenen Computer ist die Schnittstelle aus.
- Port 8890 (wie das Pult) – nicht ins Internet weiterleiten.

**Alternativ per SSH** ohne Schlüssel in SignageCast: `ssh tvadmin@<IP> signagecast-mcp` (vorher einmal
`ssh-copy-id tvadmin@<IP>`). Claude Code: `claude mcp add signagecast -- ssh -T tvadmin@<IP> signagecast-mcp`.
Docker: `docker exec -i signagecast signagecast-mcp`.

Seit 0.87 USB-Datenträger (`list_usb_storage`, `add_usb_storage`, `delete_usb_storage`): angeschlossene sehen, als
Speicherort eintragen (ohne `write` nur lesend) oder entfernen – sie haben keine Zugangsdaten. Speicherorte mit
Passwort bleiben ausgenommen.

Seit 0.86 Hostname und Streammodus (`get_server_settings`, `update_server_settings` – ändern nur auf dem Kompakt-Image
für den Raspberry Pi). Seit 0.98 zeigt `get_server_settings` auch Netzwerk-Modus und Uhrzeit-Status; umstellen und stellen geht
nur in der Verwaltung, damit sich niemand aussperrt.

Seit 0.84 Wiedergabeberichte lesen (`get_playback_report`: Anzahl, Gesamtdauer und vollständige Wiedergaben je Datei mit
Filtern Zeitraum, Kanal, Gruppe, Datei, Schlagwort, Art).

Seit 0.83 Aufrufsystem (`list_calls`, `create_call`, `call_entry`, `finish_call`, `delete_call`): Warteschlange **ohne Namen**,
anlegen **nur mit Nummer** – Namen kann ein Assistent weder lesen noch übergeben ([AUFRUF.md](AUFRUF.md)).

Seit 0.82 Kanalgruppen (`list_channel_groups`, `save_channel_group`, `delete_channel_group`) und die Sammelaktion
`apply_to_channel_group` (Layout, Zeitplan, Videoquelle oder Ton in jeden Kanal der Gruppe – erst mit `preview: true` die
betroffenen Kanäle zeigen lassen; vererbt wird nichts); Durchsage und Laufschrift auch an `groups`.

Seit 0.88 tragen `list_sources`, `list_gallery`, `list_clips`, `list_players`, `list_topics` und die Speicherorte von
`list_usb_storage` je Eintrag das Feld `problem` (`null` oder `{"text", "cause"}` mit der Adresse der Ursache in der
Verwaltung, wie das ⚠ dort) – nie mit Schlüsseln oder Passwörtern.

Seit 0.89 Google-Bewertungen: `get_google_status` sagt nur, **ob** ein Google-Schlüssel gespeichert ist (nie den Schlüssel),
welche Quellen der Art `google_reviews` es gibt und wie viele Abrufe im Monat sie höchstens kosten; `set_google_key` setzt
oder entfernt ihn (nur mit Recht *ändern*) – bewusste Ausnahme, lesen geht nie ([SECURITY.md](../SECURITY.md)). Ort suchen und
Bewertungen freigeben nur in der Verwaltung.

Player nur lesen (`list_players`, seit 0.44: letzte Meldung, Anzeigemodus, Fernverwaltung). Seit 0.70 wartende Geräte auflisten (`list_pending_devices`, ohne Code) und mit dem Code vom Bildschirm annehmen (`accept_device`). Nicht möglich: das rote
Notfall-Vollbild (bewusst – dafür gibt es das Durchsage-Pult), Speicherorte mit Zugangsdaten, Updates, Sicherungen, Befehle und Einstellungen für Player, Terminal, HA-Verbindung, Passwörter und Schlüssel (Ausnahme seit 0.89: den Google-Schlüssel setzen, nie lesen), weitere Computer
verbinden. Jede Änderung steht im Protokoll („MCP *Computer*“), jede Layout-Änderung hinterlässt eine Version.
