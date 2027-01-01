# Changelog

## v0.98.0 (2027-01-01)

The compact image for the Raspberry Pi can now run without a router and without internet. Everything else – LXC, ISO,
Docker, players, and a compact image in the home network – works as before.

- **Running without a router (island mode), compact image only.** For a food truck, a market stall or a fair: the Pi permanently
  opens a Wi-Fi of its own (WPA2, random password per device). Choose it in the setup hotspot (*Run without a router*) or
  later under the new tile **Settings › Network**. The TV shows two QR codes during setup – join the Wi-Fi, open the
  admin – and no credentials in normal operation. Switching back never locks you out: if the home network cannot be reached, the
  own Wi-Fi returns by itself. A network cable keeps working; there is no way from the own Wi-Fi into the wired network.
  Guide: [Raspberry Pi](docs/install/RASPBERRY-PI.md#running-without-a-router-island-mode-since-098).
  - *Deutsch:* Inselbetrieb nur auf dem Kompakt-Image: eigenes WLAN ohne Router und Internet (WPA2, zufälliges Passwort je
    Gerät), wählbar im Einrichtungs-Hotspot oder unter *Einstellungen › Netzwerk*; QR-Codes am Fernseher nur bei der
    Einrichtung; Umschalten ohne Aussperren; kein Durchgang ins Kabelnetz.
- **Forgot the Wi-Fi password?** Unplug the Pi three times shortly after switching it on; the next start shows the QR codes
  for 10 minutes. The admin password does not change.
  - *Deutsch:* WLAN-Passwort vergessen: dreimal kurz nach dem Einschalten vom Strom trennen, dann stehen die QR-Codes 10
    Minuten am Fernseher; das Passwort der Verwaltung bleibt.
- **Clock without internet:** in island mode the Pi takes time and time zone from the browser when someone with *Manage* or
  *Content* logs in to the admin or the announcement panel – never from devices, *Read only* accounts or over MCP. A
  reliable time (internet, real-time clock, earlier login) is not overwritten; if it differs by more than two minutes, the
  admin offers a button. While the time is unknown, schedules and time ranges pause and clock, date and countdown are hidden.
  - *Deutsch:* Uhrzeit ohne Internet: im Inselbetrieb übernimmt der Pi sie bei der Anmeldung (*Verwalten*, *Inhalte*) vom
    Browser; verlässliche Zeit wird nicht überschrieben; bei unbekannter Uhrzeit ruhen Zeitpläne, Uhren sind ausgeblendet.
- MCP and API: `get_server_settings` / `GET /server` also show network mode and clock status (read-only).
  - *Deutsch:* MCP und API zeigen Netzwerk-Modus und Uhrzeit-Status, nur lesend.
- Setup hotspot of the compact image: WPA2 only, 14 instead of 10 characters, and phones open the setup page by themselves.
  - *Deutsch:* Einrichtungs-Hotspot des Kompakt-Images: nur WPA2, Passwort mit 14 Zeichen, die Seite öffnet sich am Handy
    von selbst.
- Privacy: in island mode the compact image stores name and password of its own Wi-Fi (readable by root only), the number of
  short starts and the browser's time zone. No new connections to the internet.
  - *Deutsch:* Datenschutz: Im Inselbetrieb speichert das Kompakt-Image Name und Passwort des eigenen WLANs (nur für root
    lesbar), die Zahl der kurzen Starts und die Zeitzone des Browsers. Keine neuen Verbindungen nach außen.
- Tested: 1490 tests and all eleven release checks (updates, browser, ISO, PC player, compact image, emulator); the whole way
  (setup, joining, clock, switching, power cuts) with the built image in the ARM emulator with **simulated** Wi-Fi. Compared with
  0.97: stream 105.8 % CPU (105.2 %), direct mode 66.3 % (67.3 %), no lost frames. **Untested on a real Pi** and with real
  phones. *Ungetestet auf echtem Pi und mit echten Handys.*

## v0.97.0 (2026-12-30)

The ticker in the stream now runs smoothly. Existing layouts, devices and the direct mode work as before.

- **Smooth ticker in the stream.** The TV page moves 60 times a second, the capture takes 25 pictures a second – so the
  text jumped alternately 4 and 6 px. The page now knows when the capture takes its pictures and moves the ticker by
  exactly the same step per picture. Resolution, quality and 25 frames per second stay the same. The speed differs by
  about 5 % from before, because every step has to be whole pixels. With snowfall it runs freely as before. Direct mode
  keeps its ticker.
  - *Deutsch:* Laufschrift im Stream ruckelfrei: je gefilmtem Bild genau ein gleich großer Schritt, gleiche Auflösung und
    Qualität, weiter 25 Bilder/s; rund 5 % anderes Tempo. Bei Schneefall läuft sie frei wie bisher.
- **Fixed: one minute of stutter after every page load.** With “darker in the evening/at night” the background faded its brightness over 60
  seconds – after every load and at every change of the time of day – and the browser redrew the whole screen for each
  picture (one core fully busy, about 25 instead of 60 pictures a second). It now changes within 3 seconds, like the
  background picture itself. Stream and direct mode.
  - *Deutsch:* Behoben: Mit „abends/nachts dunkler“ ruckelte nach jedem Laden der Seite und bei jedem Wechsel der Tageszeit eine
    Minute lang alles Bewegte; die Helligkeit wechselt jetzt in 3 Sekunden. Stream und Direktmodus.
- **Less computing power for snow and particles in the stream:** they are drawn once per captured picture instead of 60
  times a second (measured at 4K from 1440p: template “Holidays” 179 → 153 % of one core, with dense snow 261 → 238 %).
  - *Deutsch:* Schnee und Teilchen werden im Stream nur noch einmal je gefilmtem Bild gezeichnet und brauchen weniger CPU.
- Snowfall: while light or dense is chosen, the editor shows the extra CPU load (moderate, up to about one core in the
  stream).
  - *Deutsch:* Schneefall: Der Editor zeigt die Mehrlast an (mäßig, im Stream bis zu etwa ein Prozessorkern).
- Privacy: no change – only the start time of the capture is kept, in memory, while a stream runs.
  - *Deutsch:* Datenschutz: keine Änderung (nur der Startzeitpunkt der Aufnahme, im Arbeitsspeicher).
- Tested: 1446 tests; the ticker measured on a test server (4K from 1440p, photo background, three starts of 4 minutes each:
  even steps from the first second, 3 of 18,000 pictures shown twice). Not tested on a real Pi.

## v0.96.0 (2026-12-28)

Encryption (https) for panel, webhook and MCP, and new seasonal decoration. Existing layouts keep their
content; devices and TV pages work as before.

- **https for panel, webhook and MCP** on port 8890 (same port, the server's own certificate as for the admin on 19090).
  Accounts & access → *Encryption (https)* shows the certificate's fingerprint and a switch **Block http for panel,
  webhook and MCP** (off by default). Devices, pairing and TV pages always stay on http. The panel opened over http offers
  a button to the encrypted address; its cookie is marked *Secure* over https. The webhook example uses https with a
  pinned key (`curl --pinnedpubkey`); a key sent in the address (`?token=`) still works, but the admin shows a hint.
  Claude Desktop connects encrypted as before; Claude Code, Cursor and VS Code stay on http with a warning (they do not
  accept the own certificate). Without a certificate (Docker) everything stays on http.
  - *Deutsch:* https für Pult, Webhook und MCP auf 8890 mit Fingerabdruck und Schalter „http sperren“ (aus); Geräte und
    TV-Seiten bleiben http; Hinweis bei `?token=`, Secure-Cookie, Webhook-Beispiel mit festem Schlüssel.
- **Seasonal decoration as finished pictures.** All objects except the Christmas trees are now AI-generated pictures
  (gpt-image-2 through 1min.AI, background removed with recraft; origin, prompt and checksum of each file in
  `docs/LIZENZEN-DEKO.md`): string of lights, round glass baubles, star, presents, candy cane, snowflake, fireworks,
  champagne glasses, streamers and gold foil for the number of the new year. New in *Christmas*: **fir branch** for a top
  corner and **fir garland** with baubles and lights as top border. Two sizes per picture, the TV page loads the one that
  is enough; borders repeat across the width and are never stretched. Motion only through CSS (swing, shimmer, turn –
  never faster than three changes a second, still with “reduce motion”); the fireworks are now a picture with a slow
  shimmer instead of particles. Pictures are not recoloured: the editor hides *Colour* for them (only the flat Christmas
  tree takes a colour). Existing layouts show the new pictures, object names stay the same.
  - *Deutsch:* Saison-Deko als KI-Bilder (Herkunft je Datei in `docs/LIZENZEN-DEKO.md`), neu Tannenzweig und
    Tannengirlande; Ränder wiederholt statt gestreckt, „Farbe“ für Bilder ausgeblendet, Feuerwerk als Bild.
- **Template “Holidays”:** fir garland along the top and a fir branch in the top right corner instead of the string of
  lights.
  - *Deutsch:* Vorlage „Feiertage“ mit Tannengirlande oben und Tannenzweig oben rechts.
- Raspberry Pi agent: browser error lines in the device log no longer contain the display key.
  - *Deutsch:* Pi-Agent: Fehlerzeilen des Browsers im Geräteprotokoll ohne Anzeigeschlüssel.
- SECURITY.md: device keys are not sent at pairing (Diffie-Hellman) – the earlier text said they were.
  - *Deutsch:* SECURITY.md korrigiert: Geräteschlüssel gehen beim Koppeln nicht über die Leitung.
- Privacy: only the time a webhook key was last sent in the address (`?token=`) is kept, in memory, for the hint in the
  admin – never the key or the sender. No new connection; the decoration pictures come from the server itself.
  - *Deutsch:* Datenschutz: nur der Zeitpunkt der letzten Übergabe per `?token=`, im Arbeitsspeicher.
- Ticker in the stream: unchanged, the capture stays at 25 frames per second (the text moves alternately 4 and 6 px).
  30 frames per second was tried for an even step, but at 4K from 1440p with a photo background the capture managed
  only 28.5 frames per second with many duplicates – worse than 25. A smooth ticker in the stream follows separately.
  - *Deutsch:* Laufschrift im Stream unverändert (25 Bilder/s); 30 wurde versucht, schaffte bei 4K mit Foto-Hintergrund
    nur 28,5 Bilder/s mit vielen doppelten Bildern und kommt deshalb nicht.
- Tested: 1440 tests. Release test v0.95.1 → 0.96.0: updates LXC/Docker, browser (all admin pages, seasonal decoration
  in the editor and on the TV page), Pi emulator, compact image, installer ISO, PC player, README, privacy – all OK; the
  release test found and we fixed an editor error with decoration pictures. Measured A/B against 0.95.1 on a test server
  (4K stream from 1440p): stream 105.5 % / 1043 MB (105.1 % / 1042 MB), direct mode 65.7 % / 598 MB (65.2 % / 597 MB),
  25 / 60 frames per second, 0 lost, 0 stutters. Ticker A/B: stream 9 and 0 duplicate frames (0.95.1: 10 and 19),
  direct mode 1 of ~1880 frames over 50 ms (0.95.1: 2). Template *Holidays* with dense snow: chain 190 % / 192 %.
  https: switch, pinned key, `?token=` hint and http fallback for MCP on a test server.
- *Not tested on a real Raspberry Pi* (Pi level only approximated: x86 throttled to Pi 4 level and the Pi emulator).
  - *Deutsch:* Nicht auf einem echten Raspberry Pi getestet (nur angenähert: gedrosseltes x86 und Emulator).

## v0.95.1 (2026-12-24)

- **Christmas tree** for the seasonal decoration (group *Christmas*), in two styles: *Christmas tree* (soft, with
  gradients) and *Christmas tree, flat* (its baubles take the decoration colour). The pictures come from
  [Microsoft Fluent Emoji](https://github.com/microsoft/fluentui-emoji) under the MIT License – the first decoration
  pictures not drawn by SignageCast itself; licence text in `www/deko/LICENSE-fluentui-emoji`, entry in
  `THIRD_PARTY_NOTICES.md` and the SBOM. `werkzeug/deko_fluent.py` fetches them from a fixed commit, checks the
  checksums and adapts them (no fixed size, IDs the TV page can make unique). Existing layouts and the template
  “Holidays” stay unchanged.
- Privacy: no change.
- Tested: release test 2026-12-24 (v0.95.0 → 0.95.1), all 10 checks OK, the browser check also shows both trees on the TV page
  with unique IDs; measurement not worse: stream 85.7 % CPU / 882 MB (before 86.3 % / 878 MB), direct mode 67.5 % / 596 MB
  (67.1 % / 594 MB), 0 lost frames, 0 stutters. Real Raspberry Pi not tested (emulator only).

## v0.95.0 (2026-12-23)

Snow, seasonal decoration and a template for the holidays. Existing layouts stay exactly as they are.

- **Snowfall** (layout setting, side tab *Layout*): *off* (default), *light* or *dense*. White to slightly bluish flakes in
  three depths fall slowly and sway gently – small and sharp at the back, larger, softer and faster at the front; no
  glow. Over all elements, never over an announcement, a call or an alert. *Only when it snows outside* uses the weather
  at the location; without weather data no snow falls. At most 60 (light) / 120 (dense) flakes on a Raspberry Pi and
  120 / 250 otherwise; the overall particle limit (150 / 400) still applies. With “reduce motion” on the device: no snow.
  Snow costs about a fifth more computing power in the stream (server without graphics card; light and dense cost the
  same – the full-screen layer is what costs); the editor says so next to the setting.
- **Seasonal decoration** (new element, elements bar › *Text & picture*): own drawings in one flat style with a soft
  gradient (SVG in `www/deko/`, drawn by `werkzeug/deko_zeichnen.py`; no clipart, no AI pictures). Group **Christmas**:
  string of lights as top border (lamps glimmer gently), hanging baubles (swing slightly), star, presents, candy cane,
  snowflake. Group **New Year**: fireworks (a round burst that opens slowly and fades, as particles with the
  limits of light snow), champagne glasses, streamers, the number of the new year (from the date). Group and object from
  tiles with a picture; colour = the layout's accent or your own; motion on/off; mirror. Motion
  only through CSS or the particle engine, never faster than three changes a second; still with “reduce motion”.
- **Every year** (tab *When*, any element): only day and month count, the period may run over New Year (e.g.
  27 Dec – 6 Jan); a countdown then counts to the next date. A new seasonal decoration starts with the period of its
  group, every year: Christmas 1–26 Dec, New Year 27 Dec – 6 Jan.
- **Template “Holidays”** (`docs/templates/feiertage.md`): dark winter blue with light snow and a fireplace; until
  26 Dec string of lights, presents, “Merry Christmas” and a countdown to Christmas Eve, from 27 Dec fireworks, the new
  year's number, champagne glasses and “Happy New Year's Eve” with a countdown to midnight, from 1 Jan “Happy New Year”;
  opening hours over the holidays as a list. Texts are examples for any business.
- MCP and API: new element type `saisondeko`, layout field `schneefall`, element field `jaehrlich` through the existing
  tools and paths; template `feiertage` through `list_templates` / `create_layout_from_template`. No new names.
- Pasted or imported layouts (AI, file, MCP): an invalid snowfall is switched off and a decoration object that does not
  fit its group is replaced – each with a note, as for other repairs.
- Fixed: a Raspberry Pi was never recognised as a small device for particles (since 0.91), because Chromium reports
  “x86_64” in its user agent there. The Pi is now recognised by its offline copy (127.0.0.1:8891), so the particle
  limits for small devices (150 overall, snow 60 / 120) apply on it.
- Privacy: no change (the drawings come from the server itself; no new data, no new connection).
- Tested: CT 104 stream / direct mode, template “Holidays” Christmas without snow 118 % / 92–106 % CPU, with dense snow
  143 % / 135 % (light snow the same), New Year without / with dense snow 152 % / 131 % and 157 % / 143 %; no lost
  frames, no stutters over 50 ms. Pi emulator: limits for small devices active (120 flakes at dense), emulator already
  at full load without snow (no meaningful comparison). Browser test of snow, decoration and template: OK.
- *Not tested on a real Raspberry Pi* (emulator only).

## v0.94.1 (2026-12-22)

Privacy page. Nothing changes in the software.

- **Privacy** (`docs/PRIVACY.md`, German `docs/PRIVACY.de.md`): which data SignageCast stores, where and for how long;
  which connections it makes to the internet – what happens by itself with the default settings (update notice from
  GitHub once a day, weather from MET Norway, nightly YouTube search) and what only when you set up a feature; a template
  of technical and organisational measures for the operator's records; notes for operators. Linked from the
  documentation index, SECURITY.md and the going-live checklist.
- New test `tests/test_datenschutz.py`: fails when the code contains an internet address, the database a table or the
  service a background loop that the privacy page does not cover – so the page stays current.
- Privacy: no change in behaviour; documented only. The update notice and MET Norway weather can at the moment only be
  blocked with a firewall (noted on the page).
- Tested: 1381 tests (1376 before). Release test v0.94.0 → 0.94.1: all OK (updates LXC/Docker, browser, Pi emulator,
  compact image, ISO, PC player, README, new privacy check); measurement not worse: stream 88.5 % CPU / 880 MB (before
  89.7 % / 872 MB), 0 frames lost; direct 68.8 % / 597 MB (67.0 % / 596 MB), 0 stutter.
- *Not tested on a real Raspberry Pi* (emulator only).

## v0.94.0 (2026-12-21)

Polished logo and a start picture on the players. Nothing changes while content runs.

- **Logo**: a polished version of the logo – same shape, same colours, with soft light, gloss and shadow
  (`docs/logo/*-poliert-*`, original SVGs unchanged). README and live demo show it animated (still picture with "reduce
  motion"); new social preview.
- **Start picture**: Raspberry Pi, PC player, compact image and server ISO show the logo with a slowly moving light from
  switching on until the first real picture – no boot messages (Plymouth, started by the system, not from the initramfs,
  so the start time stays the same). When the browser takes over, the screen is black for a moment (about 1–2 s on a
  PC) until the page draws its first picture. While it waits for the server, reloads or has no connection, the logo stays with a small status line.
  Setup screens (pairing code, hotspot, Wi-Fi QR code, start password) keep their full text; the logo is only added small
  at the top. If the player software does not start within 3 minutes, one sentence and the admin address appear instead.
  Esc still shows the boot messages; no hint on screen. Needs a new image (0.94); older images keep their start.
- **TV page**: the logo shows while the page loads and disappears with the first real picture (never in previews).
- The Raspberry Pi agent is now 2.9 (logo instead of black status screens where the image has the logo videos, hand-over
  from the start picture, heartbeat for the 3-minute limit).
- The polished logo uses one blurred studio-light map as material for reflections, derived from a picture made with
  1min.AI (FLUX 1.1 [pro] Ultra); no AI picture contains the logo shape. Details in `docs/logo/README.md` and
  `THIRD_PARTY_NOTICES.md`.
- Tested: 1376 tests (1357 before). Release test v0.93.1 → 0.94: all OK (updates LXC/Docker, browser, Pi emulator with
  agent 2.8 → 2.9, compact image, ISO, PC player, README – the Pi emulator check ran a second time alone after the cold
  start without server was still black at 150 s under the load of the parallel checks; alone, 0.94 and 0.93.1 both
  showed content at 150 s); measurement not worse: stream 97.7 % CPU / 892 MB (before 101.5 % / 884 MB), 0 frames
  lost; direct 72.7 % / 611 MB (71.8 % / 614 MB), 0 stutter. Time from power on to the first real picture (median of
  3): PC player 16.6 s (before 17.0 s, black until then), logo from 12.4 s; Pi emulator 77 s (before 81 s), logo
  from about 27 s.
- *Not tested on a real Raspberry Pi* (emulator only).
  - *Deutsch:* Logo in wertiger Fassung (gleiche Form und Farben, mit Licht, Glanz und Schatten), animiert in README
    und Live-Demo, neue Social Preview. Startbild auf Pi, PC-Player, Kompakt-Image und Server-ISO: Logo vom
    Einschalten bis zum ersten echten Bild (Startzeit nicht länger), beim Wechsel zum Browser kurz schwarz, beim Warten auf den Server Logo mit kleiner
    Statuszeile, Einrichtungsbildschirme unverändert lesbar, nach 3 Minuten ohne Start ein Satz mit der Adresse der
    Verwaltung; Esc zeigt weiter die Startmeldungen. TV-Seite mit Logo beim Laden. Agent 2.9. Neues Image nötig.
    Auf einem echten Pi ungetestet.

## v0.93.1 (2026-12-19)

Bug and security fix release before use in a medical practice. No new functions, no renames, nothing visible changes in
normal operation. Details on the security fixes: see the security advisories.

- **Calling system**: the live preview of the administration no longer passes on calls and announcements (it never
  needed them). *Done* and *Remove* now also forget the spoken call at once (it held the name for up to five minutes).
  Answers to the desk page are marked "do not store".
- **Stream chain**: no memory dumps after a crash (the chain shows calls; the data service already had this).
- **Layouts**: importing or previewing a layout with a huge number of invalid animations or options no longer uses a
  lot of memory; an infinite number in an animation gives an error message instead of a request without answer.
- **Devices**: a device with a faulty report no longer breaks the device list for everyone; a device in direct mode no
  longer changes the hints that belong to the stream of its channel.
- **Mood**: a short network error while loading a clip no longer leaves the still picture and a false warning "cannot
  play this clip" until the page reloads – it tries again after a minute; the warning goes away as soon as the clip plays.
- The Raspberry Pi agent stays 2.8 (unchanged, no update for the devices).
- Release test of 0.93.0 (missing in its entry): v0.92.4 → 0.93.0 all OK (updates LXC/Docker, browser, Pi emulator,
  compact image, ISO, PC player, README); measurement not worse: stream 76.2 % CPU / 866 MB (before 75.7 % / 870 MB),
  0 frames lost; direct 54.1 % / 594 MB (before 56.9 % / 590 MB), 0 stutter.
  - *Deutsch:* Fehler- und Sicherheitskorrekturen vor dem Einsatz in einer Arztpraxis, keine neuen Funktionen:
    Live-Vorschau ohne Aufrufe/Durchsagen, „Erledigt“ vergisst auch den gesprochenen Aufruf sofort, Pult-Antworten
    nicht zwischenspeichern, Stream-Kette ohne Speicherabbilder, Layout-Import mit begrenztem Speicher, Geräteliste
    robust gegen fehlerhafte Berichte, Direkt-Geräte ändern keine Stream-Hinweise, Stimmung nach kurzem Netzfehler
    neu versuchen. Agent bleibt 2.8. Ergebnis des Release-Tests 0.93.0 nachgetragen.
- Tested: 1357 tests (1346 before; 11 new, each red before its fix). Release test v0.93.0 → 0.93.1: all OK (updates
  LXC/Docker, browser, Pi emulator with agent 2.8 unchanged, compact image, ISO, PC player – the PC player check ran a
  second time after the download of its image broke off, README); measurement not worse: stream 85.2 % CPU / 865 MB
  (before 86.2 % / 869 MB), 0 frames lost; direct 62.9 % / 582 MB (66.0 % / 578 MB), 0 stutter. Endurance run of
  12.5 h with calls, power cut and network failure: [docs/TESTING.md](docs/TESTING.md#3-endurance-run-before-0931-december-2026).

## v0.93.0 (2026-12-17)

- **Mood: eight new scenes and three more fires** – the element *Mood* now has four groups: **Fire** (fireplace,
  campfire, fire bowl, candles, plus new *hearth*, *log grate* and *fire ring*), **Water** (*brook*, *rain on the window*,
  *surf*, *aquarium*), **Nature** (*meadow*, *snowfall*) and **Sky** (*clouds*, *northern lights*). Real footage, no
  people, no brands, no upscaling: eight clips under the Pexels License, three under the Pixabay Content License; sources
  and authors in `docs/LIZENZEN-STIMMUNG.md`. The new clips come from the release asset `stimmung-2` (Standard 2–11 MB,
  together 103 MB), the four old fire clips stay in `stimmung-1` unchanged. Same rules as before: downloaded on first use,
  checked against size and SHA-256 fixed in the code, still picture until then. *Sparks* only for the fire scenes.
  - *Deutsch:* Stimmung mit vier Gruppen (Feuer, Wasser, Natur, Himmel): acht neue Szenen und drei weitere Feuer,
    echte Aufnahmen, Pexels- bzw. Pixabay-Lizenz, Nachladen aus `stimmung-2`; die alten Feuer-Clips bleiben unverändert.
- **Quality Standard or High** – *High* is a 4K version in H.265 (13 clips up to 27 MB, together 250 MB; not for
  campfire and fire bowl, there is no 4K footage). Standard stays the default; layouts with Standard stay byte for byte
  the same. SignageCast **does not switch on its own** (new rule 9 in `docs/UI-RULES.md`: *the user decides, SignageCast
  gives hints*): the designer and the device card say when a device reported that it cannot play H.265, when the
  stream server cannot, or when a stream channel runs below 2160p, with a button *Set to Standard* that only acts on
  click. A device that cannot play the clip shows the still picture and reports it (overview *To do*), never an error.
  Honest state: H.265 works in TV browsers and on PCs with Chrome/Edge that decode it; **not** in stream mode and not on
  own Debian players (Debian's Chromium has no H.265). A real Raspberry Pi with *High* is **untested**.
  - *Deutsch:* Qualität Standard oder Hoch (4K/H.265); kein automatisches Umschalten, sondern Hinweise mit Knopf „Auf
    Standard stellen“; Geräte ohne H.265 zeigen das Standbild und melden es. Stream und eigene Debian-Player können kein
    H.265; echter Pi mit „Hoch“ ungetestet.
- **MCP and API**: one new field `qualitaet` (`standard`/`hoch`) at the element, the player list has `h265`. No new tool
  names.
- **Hero image** for the README: a living room (photo Unsplash, Caroline Badran) with northern lights. The hero tool now
  keeps every loop within 6–8 s (long effects with particles gave 8.1 s) and compares the control shots without the
  video of the animated element (a paused video in Chromium showed an old picture after a long jump).
- Measured (1080p, server CT 104, CPU of the whole chain in % of one core, element full screen): empty page stream
  22.2 % / 685 MB, direct 3.7 % / 469 MB. **Standard** (surf / rain): stream 83.5 % / 843 MB and 66.1 % / 854 MB,
  direct 56.2 % / 427 MB and 41.3 % / 420 MB, 0 frames lost, no stutter over 50 ms. **High** on this server: no H.265 in
  Chromium – still picture (stream 22.5 % / 768 MB, direct 4.8 % / 351 MB) and the hint appears as intended.
- Tested: 1346 tests (1316 before; new: variants, clip check for both assets, quality and hints, device report,
  offline copy, loop length of the hero tool – red before its fix).

## v0.92.4 (2026-12-16)

Simplification patch from the December audit (see the security advisories; block D). No new functions.

- **Announcement and ticker**: the target is computed like the emergency message. Choosing only a deleted channel now
  says "The chosen channel does not exist (any more)" instead of "Text and at least one channel required".
- **Administration**: 33 unused texts removed (German and English); a new test keeps every text in use.
- **MCP**: the mapping live/own/mixed exists once instead of three times (same answers and error texts).
- **Sources**: a try/except without effect removed.
- The Raspberry Pi agent stays 2.8 (unchanged, no update for the devices).
  - *Deutsch:* Vereinfachungs-Patch aus dem Audit (Block D): Durchsage und Laufschrift rechnen ihr Ziel wie das
    Notfall-Vollbild (gelöschter Kanal → klare Meldung), 33 ungenutzte Texte der Verwaltung entfernt, MCP-Zuordnung
    einmal statt dreimal, wirkungsloses try/except entfernt. Agent bleibt 2.8.
- Tested: 1316 tests (1313 before; new tests for V1, V2, V4, the V4 one red before its fix). Release test v0.92.3 →
  0.92.4: all OK (updates LXC/Docker, browser, Pi emulator with agent 2.8 unchanged, compact image, ISO, PC player,
  README; ISO and PC rerun after a GitHub container outage); not slower: stream 101.5 % CPU / 866 MB (99.2 % / 872 MB
  before, within the noise of single runs), direct 77.9 % / 587 MB (78.8 % / 591 MB), 0 frames lost, no stutter.

## v0.92.3 (2026-12-16)

Performance patch from the December audit (see the security advisories; block C). No new functions.

- **Home Assistant**: when no element, condition or weather uses an HA entity, the server only checks that HA answers
  instead of fetching all states every 15 s (1–3 MB on a big HA).
- **Live videos**: YouTube is only asked while a channel shows live videos (fewer requests, less risk of a 429 pause).
- **Saving settings** wakes the time measurement (4 NTP requests) only when time or location changed.
- **Playlists**: the slides of a playlist are computed once per request (before: twice).
- **TV page**: forecast, calendar and diagram are only redrawn when their content, size or language changed (before:
  every 15 s); the play report is written to the browser storage at once while it is small and batched (every 5 s
  and when the page is left) only with a big offline backlog; sending play reports no longer fails on browsers
  without AbortController (Chromium < 66), it keeps its 30 s time limit.
- **HDMI picture (compact image, server ISO)**: the browser cache is kept in RAM (up to 64 MB, as before) instead of on
  the SD card or disk. *Not measured on a real Pi.*
- **Installation ISO**: 77 MB smaller – it no longer contains the pictures of the documentation (never installed).
- **Raspberry Pi player (agent 2.8)**: asks for the network type (nmcli) at most every 15 s instead of every 3 s, and
  fresh right before it would open its hotspot.
  - *Deutsch:* Performance-Patch aus dem Audit (Block C): HA nur bei gebrauchten Entitäten ganz abfragen, YouTube nur
    bei Live-Videos, NTP nur bei geänderter Zeit/Standort, Playlist-Folien einmal berechnen, TV-Seite zeichnet nur
    Geändertes, Wiedergabebericht auch auf alten Browsern; HDMI-Cache im RAM; ISO 77 MB kleiner; Agent 2.8 (nmcli
    höchstens alle 15 s).
- Tested: 1313 tests (1295 before; new: one test per finding, each red before its fix). Release test v0.92.2 → 0.92.3:
  all OK (updates LXC/Docker, browser, Pi emulator with agent 2.7 → 2.8, compact image, ISO, PC player, README); not
  slower: stream 85.6 % CPU / 882 MB (86.1 % / 869 MB before), direct 67.7 % / 592 MB (68.0 % / 591 MB), 0 frames
  lost, no stutter.

## v0.92.2 (2026-12-15)

Stability patch from the December audit (see the security advisories; block B). No new functions.

- **Settings are never lost by two writers at once**: every change of the settings is read, changed and saved under one
  lock (admin, MCP, finished video conversion, radio check …). An AI assistant (MCP) or the API v1 no longer overwrites
  what was saved in the admin in between: it sends a fingerprint of what it read, the service refuses if that is no
  longer current, and the tool runs again (up to three times) – only then it reports “settings were changed in the meantime”.
- **Backups**: created and restored without holding all files in memory (before: up to three times, a 16 MB picture
  took 64 MB to restore); written with fsync; the settings are restored after the files. Playlists that a restored
  backup does not know are kept 7 days instead of being deleted with their photos within the hour, and the entries
  of the playlists come back from the backup database where their file is still there. A file deleted while a backup
  is packed is left out instead of failing the backup; leftovers of interrupted backups are removed after a day.
- **Database**: a failed COMMIT never leaves the transaction open; the integrity check runs in the background after
  the start (measured 11.7 s for 5 million play log rows on a fast server – the TVs got no data in that time).
  “Play now” (pult) is only confirmed when the play log was really written.
- **Emergency and webhook with a deleted channel** no longer go to all channels – they are refused.
- **TV page**: requests have a time limit (where the browser knows AbortController), no older answer overwrites a
  newer one; a layout change during a playlist insert no longer leaves the radio muted; the old player of a layout
  no longer stays in memory; a camera restarts only once after several errors.
- **Admin**: “Reload” after an update fetches all files of the admin (before: only some, then a TypeError); the devices
  page no longer asks every second when the server fails; the group action “schedule” refuses more than 12 entries
  instead of cutting them silently; the preview checks readability on the layout really shown.
- **Background jobs**: the data sources loop and the hourly cleanup never die silently; a failed location lookup is
  remembered for 10 minutes, not until the restart (time zone stayed UTC); the nightly stream search also runs at
  exactly 00:00; iCal repetitions with an unknown time zone (Outlook) keep their time after the clock change;
  leftovers of interrupted uploads are removed at the start.
- **Install**: an aborted installer never leaves the service stopped.
- **Raspberry Pi player (agent 2.7)**: a crashed agent is not reloaded again and again; the offline copy first loads
  the new files, then deletes the old ones (and keeps the old copy if space is short); the configuration survives a
  power cut while it is written; answers of mpv nobody waits for no longer pile up.
- **Compact image on WLAN only**: after a router restart the Pi waits 120 s before it opens its hotspot and tries the
  saved WLAN again every 5 minutes without guests (the hotspot keeps its password). *Not tested on a real Pi* – the
  emulator has no WLAN; only the decision is covered by tests.
  - *Deutsch:* Stabilitäts-Patch aus dem Audit (Block B): Einstellungen unter einer Sperre, MCP/API v1 überschreiben
    nichts inzwischen Geändertes; Sicherung ohne alles im Speicher, mit fsync, Playlists 7 Tage Schonfrist und
    Einträge aus der Sicherung; Datenbank-Prüfung im Hintergrund; Notfall/Webhook mit gelöschtem Kanal abgelehnt;
    TV-Seite mit Zeitlimit; Agent 2.7 (Update-Schleife, Offline-Kopie, Stromausfall, mpv); Kompakt-Pi im WLAN nach
    Router-Neustart (auf echtem Pi ungetestet).
- Tested: 1295 tests (1243 before; new: one test per finding, each red before its fix). Release test as a follow-up
  check after publishing (v0.92.1 → v0.92.2): all OK (updates LXC/Docker, browser, Pi emulator with agent 2.6 → 2.7,
  compact image, ISO, PC player, README); not slower: stream 92.0 % CPU / 874 MB (92.5 % / 880 MB before), direct
  72.1 % / 599 MB (73.9 % / 596 MB), 0 frames lost, no stutter.

## v0.92.1 (2026-12-14)

Security patch from the December audit (see the security advisories; block A). No new functions;
the only visible change is the one in the first point.

- **A channel's Home Assistant fields** (switch via HA, source, open page, own HA service) can only be changed by an
  account with *Manage* now. With *Content* they show as view only – before, *Content* could make SignageCast call any
  Home Assistant service. On/off and “test after switching on” stay, they use the saved values.
- **Data sources never query the server itself** (127.0.0.1/localhost, also after a redirect) – before, an account with
  *Content* could reach the internal admin API through a data source. Header lines of a source (keys) only go to its
  own origin (scheme, host, port), no longer to picture addresses or redirects elsewhere or over plain http.
- **TV page and admin escape more values**: text values such as a Home Assistant state on the TV page, the result of
  a performance test and the model of a waiting device in the admin, the device name on the pairing page.
- **Browser devices see only the cameras of their own channel** (camera picture and MJPEG, like the camera stream).
- **Pictures from data sources** (e.g. SVG) never run as a page with script when opened directly.
- The data service (127.0.0.1:8080) accepts its admin API only under its own name (no DNS rebinding); a negative
  `Content-Length` no longer reads until the connection ends; “check web page” only takes http/https addresses;
  the pult login is also braked across all addresses (30 logins a minute).
- The Chromium of the render chain and of “web page as screenshot” runs **with sandbox** where it works (LXC with nesting, VM, ISO) and as before where it
  does not (Docker, LXC without nesting).
- New Pi images: the boot partition (device key, Tailscale state) is readable by root only. Player agent 2.6.
  - *Deutsch:* Sicherheits-Patch aus dem Audit (Block A): HA-Felder eines Kanals nur noch mit „Verwalten“; Datenquellen
    nie an den Server selbst, Schlüssel nur an den eigenen Host; mehr Werte maskiert; Browser-Geräte nur eigene Kameras;
    Bilder aus Quellen nie als Seite; Host-Prüfung auf 8080; Pult-Bremse global; Render-Chromium mit Sandbox;
    Boot-Partition neuer Pi-Images nur für root.
- Tested: 1243 tests (1219 before; new: one test per finding, each red before its fix). Render chain with sandbox on
  the LXC test server (YouTube 1080p in the stream). Release test all OK (updates LXC/Docker, browser, Pi emulator
  with agent 2.5 → 2.6, compact image, ISO, PC player, README); not slower: stream 86.8 % CPU (87.6 % before), direct
  68.3 % (68.8 %), 0 frames lost.

## v0.92.0 (2026-12-13)

- **New license: PolyForm Internal Use License 1.0.0 plus a permission for personal use** – SignageCast stays
  *source available* (not open source). Free for yourself: privately, or within your own company for its internal
  operations, on as many machines and sites as you like, and you may run and adapt it yourself. A commercial license
  is needed to sell or pass it on, to run it as a hosted service for others, to ship it with hardware, for paid
  installation or maintenance for customers, or to build it into a commercial product. What is allowed, with examples:
  [LICENSING.md](LICENSING.md). Earlier versions keep their license: up to v0.89.0 MIT, v0.89.1 to v0.91.0 Elastic
  License 2.0.
  - *Deutsch:* Neue Lizenz: PolyForm Internal Use 1.0.0 plus Erlaubnis für private Nutzung – kostenlos privat und im
    eigenen Unternehmen, für Weitergabe, Verkauf, gehosteten Dienst, Hardware-Bündel oder bezahlte Einrichtung eine
    kommerzielle Lizenz. Alte Versionen behalten ihre Lizenz.
- `NOTICE.md` is now `THIRD_PARTY_NOTICES.md`; the license text of the Material Design Icons is included next to them.
  Contributions need the [Contributor License Agreement](CLA.md) (see `CONTRIBUTING.md`). Machine-readable license:
  `LicenseRef-PolyForm-Internal-Use-1.0.0` (container label, SBOM, MCP bundle).
- No change to the program; the README picture is the one of v0.91.

## v0.91.0 (2026-12-13)

- **Element “Mood”** (elements bar › *Media*): a calm, seamless Full HD loop – fireplace, campfire, fire bowl or candles,
  picked from tiles with a picture. Real footage under the Pexels License (campfire also CC0), no people, no brands;
  sources and authors in `docs/LIZENZEN-STIMMUNG.md`. The clips are **not** in the repository or the package: the server
  downloads a clip from the release asset `stimmung-1` the first time a layout uses it (2–10 MB), checks size and SHA-256
  against the values fixed in the code and only then keeps it. Until then – or without internet – the still picture shows,
  never an error. Players keep the clip in their offline copy. Option **Sparks** (off by default) lets sparks rise from
  the fire, also beyond the element.
  - *Deutsch:* Baustein „Stimmung“: Kamin, Lagerfeuer, Feuerschale oder Kerzen als ruhiger Clip in Dauerschleife; lädt
    beim ersten Gebrauch geprüft nach, ohne Internet ein Standbild; wahlweise Funken.
- **Group “Magical”** for exits: *Enchant*, *Turn to dust*, *Puff of smoke*, *Burn away* – a CSS mask hides the element
  step by step while particles fly from the edge (the element is not copied as a picture). In the tile picker under the
  common effects, in *Show all*, in the search, with hover preview, and via MCP/API (`list_animation_effects`, new filter
  `group`; `set_element_animation`). Data model: an optional field `partikel` next to the keyframes, only for exits;
  masks only as `linear-`/`radial-gradient` in black/transparent. All four count as *demanding* and show “Higher server
  load in stream mode”.
  - *Deutsch:* Gruppe „Magisch“ beim Verschwinden: Verzaubern, Zu Staub zerfallen, Rauchwolke, Verbrennen – Maske plus
    Teilchen von der Kante; alle vier „aufwendig“ mit Hinweis auf Serverlast im Stream.
- **Particles** (`www/partikel.js`, Canvas 2D, no library): one canvas over the screen exists only while particles fly –
  no drawing loop afterwards. Fixed cap per screen: 150 on ARM devices (Raspberry Pi, TVs), 400 otherwise. Same pictures
  in stream and direct mode (fixed random seed). With *reduce motion* on the device: no particles, a plain fade.
  - *Deutsch:* Teilchen ohne Bibliothek, Obergrenze 150 (Pi) / 400, keine Zeichenschleife danach, bei „Bewegung
    reduzieren“ nur schlichtes Ausblenden.
- Layouts without the new features stay byte for byte the same.
- Measured (1080p, server CT 104, CPU of the whole chain in % of one core): **without the new features not worse** than
  0.90.2 – stream 95.5 % / 870 MB (0.90.2: 94.9 % / 865 MB), direct mode 78.6 % / 596 MB (80.6 % / 590 MB), 25 / 60
  frames per second, 0 lost, 0 jank. **Fireplace with sparks:** stream 120.3 % / 921 MB (24 % for the empty page),
  direct mode 89.4 % / 462 MB, 60 fps, 0 lost, 0 jank over 50 ms. **Magical exits:** as an endless loop (worst case,
  exit and back again without a pause) +82 … +97 points in stream mode, about as much as *Circle (close)* (+63 … +66) –
  hence the notice; direct mode 0–3 jank per 20 s in the loop. Realistic case (an exit with a live video next to it,
  20 times with a pause, direct mode): *Puff of smoke* 0 jank, *Burn away* 0–2, *Enchant* 2, *Turn to dust* 3
  (longest 67 ms) – *Circle (close)* 4 (67 ms) and *Blur out* 1 in the same test. *Puff of smoke* now draws without
  blur and with fewer, smaller particles (with blur it stuttered). **Raspberry Pi:** the ARM64 emulator cannot measure
  jank (0.8 frames per second already for the empty page – software emulation without a GPU); everything ran there
  without errors (clips through the offline copy, particle cap 150). A real Pi 3/Pi 4 is **not measured yet**.
- Tested: 1217 tests (1186 before; new: particle engine, Mood element and clip check, group Magical via MCP and API,
  open TV path only for the four clip names). Release test v0.90.2 → 0.91.0 all OK: LXC and Docker update, Pi image in
  the emulator, compact image, installation ISO, PC player, README, browser (every admin page plus a new check: Mood in
  the designer, Magical tiles, particle cap, MCP), measurement not worse.
  - *Deutsch:* Ohne die neuen Funktionen nicht schlechter; Kamin mit Funken und magische Effekte ohne Bildverlust, im
    echten Fall 0–3 Ruckler über 20 Durchläufe (Kreis schließen: 4); Pi im Emulator nicht messbar, echter Pi offen.

## v0.90.2 (2026-12-13)

- **Device list works again:** since 0.73.0 the playlist texts of the admin had the same internal name as the device
  texts and replaced them. The **Devices** page then showed empty labels, and with a Samsung display or TV browser in
  the list it stopped with “undefined is not an object (evaluating 'T.pl.sa.perCode')”. The playlist texts have their
  own name now. A new test fails as soon as a text key appears twice or a text the admin reads is missing in a language.
  - *Deutsch:* Die Geräteliste geht wieder: Seit 0.73.0 überschrieben die Playlist-Texte die Gerätetexte (gleicher
    interner Name) – leere Beschriftungen, mit Samsung-Gerät brach die Seite ab.
- Tested: 1186 tests (new: no duplicate text keys, every text the admin reads exists in both languages). The browser
  release test now opens every admin page the admin itself lists (30) plus the details of a Pi, a Samsung display and a
  playlist, and fails on error cards too – before, it used page names that did not exist and silently landed on the
  overview, so it never saw the device list. Against 0.90.1 it fails on Devices, Set up, Updates and both device
  details; against 0.90.2 all 66 page views are clean. Release test (v0.90.1 → 0.90.2): LXC and Docker update with
  restore, browser, Pi image in the emulator (with watchdog), compact image, installation ISO, PC player, README – all
  OK. Consumption not worse: stream 87.5 % CPU / 891 MB (before 88.5 % / 888 MB), direct 66.2 % / 597 MB
  (66.9 % / 602 MB), no lost frames, no stutter.

## v0.90.1 (2026-12-10)

- **Pi in direct mode no longer stays white after a hang without server:** after a cold start without server the
  emulator once showed a white picture for good – Chromium was running but never drew the page. The Pi only noticed a
  page that does not load through the server, so without server nothing happened. Now the TV page reports that it draws
  (one `requestAnimationFrame` per data fetch, every 15 s, to the local service of the offline copy); if that is missing
  for 90 s, the agent restarts the browser – with or without server. Only with offline copy and a connected screen;
  three problems in 10 minutes still mean one hour of stream. Agent 2.5, comes to every Pi with the normal update.
  - *Deutsch:* Ein Pi im Direktmodus bleibt nach einem Hänger ohne Server nicht mehr weiß: Die Seite meldet, dass sie
    zeichnet; fehlt das 90 s, startet der Pi den Browser neu – auch ohne Server (Agent 2.5).
- Tested: 1183 tests; cold start without server reproduced in the emulator (10 runs: 9 fine, 1 white for good, logs
  saved); the new check in the emulator: cold start without server 8 min without false alarm, page renderer stopped
  with the server off → browser restarted after about 90 s, picture back. Release test (v0.90.0 → 0.90.1): LXC and
  Docker update with restore, browser, Pi image in the emulator (now also checks the new watchdog), compact image,
  installation ISO, PC player, README – all OK; browser, emulator, PC player and compact image repeated after
  fixing two test races (reading a page before it reloaded, reading the data partition without its journal) and one
  missing run. Consumption measured alone (a first run next to other VMs scattered too much): not worse – stream
  92.4 % CPU / 874 MB (before 99.0 % / 873 MB), direct 70.8 % / 595 MB (74.0 % / 589 MB), no lost frames, no stutter.

## v0.90.0 (2026-12-09)

- **Animations in the layout designer**, like in PowerPoint: every element can have an **entrance**, an **exit** and an
  **emphasis**, each with duration and delay. Played with the browser's Web Animations API – no library, identical in
  direct mode and stream mode.
  - New tab **Animation** in the element settings: the 8 common effects per kind as tiles that play the effect when
    you hover them, *Recently used* above them, **Show all** with all 126 effects grouped by kind and a search field.
    *Advanced*: easing and repeat (off, a count, endless – endless only for emphasis). **Play** shows it on the canvas;
    the live preview plays it too. Effect names in German and English.
  - When it plays: entrance when the element appears (layout start, condition or period applies, data arrives),
    emphasis right after it, exit before the element is hidden by its condition, period or missing data. A layout
    change still switches at once. Preview pictures (MCP `preview`, readability notes) show the end state.
  - 126 effects: own keyframes modelled on Animate.css (MIT, noted in NOTICE.md) and PowerPoint (wipe, split, circle,
    fly in, float). Mostly only `transform` and `opacity`; effects with blur, clipping or 3D are marked *demanding*.
  - Data model: each animation is stored on the element as keyframes plus parameters (`animationen`: kind, effect id,
    keyframes, duration, delay, easing, repeat); an effect is only a template that fills the keyframes – ready for a
    timeline later. Layouts without animations stay unchanged byte for byte.
  - API and MCP: `GET /api/v1/animationen`, `PUT`/`DELETE /api/v1/layouts/{layout}/elemente/{element}/animationen/{kind}`,
    MCP `list_animation_effects` and `set_element_animation`, animations in `save_layout` and the
    [layout format](docs/LAYOUT-FORMAT.md) – all checked (only harmless keyframe values, ranges, kind matches effect).
  - **Performance notes measured per effect** (stream mode, test environment, effect looping as worst case, without and
    with live video): all effects smooth (page 60 fps, no lost frames); every running animation costs the render chain
    extra CPU (+8 to +98 percentage points of a core, median +47). A note “Higher server load in stream mode” appears on
    *Circle* and *Circle (close)*, which stand out (~+97); *endless* repeat shows a note of its own. Raspberry Pi 3 and
    Pi 4: not measured yet (no device) – no note until then.
  - *Deutsch:* Animationen im Layout-Designer wie in PowerPoint – Erscheinen, Verschwinden, Betonung mit Dauer und
    Verzögerung, 126 Effekte (8 gängige als Kacheln mit Vorschau, „Alle anzeigen“ mit Suche), gleich im Direkt- und
    Stream-Modus; über API und MCP setzbar; Leistungshinweise aus Messungen.
- Tested: 1180 tests (24 new in `tests/test_animationen.py`: data model, effect list, checks via layout API, import and
  MCP, measured values and notes, unchanged layouts without animations); release test (v0.89.1 → 0.90.0): LXC and
  Docker update with restore, browser incl. animations (TV page: entrance, emphasis, exit, still preview; designer tab,
  tiles, hover preview, all effects with search, notes, saving; MCP), Pi image in the emulator (cold start without
  server repeated alone after a black first picture), compact image, installation ISO, PC player, README – all OK.
  Consumption not worse: stream 98.5 % CPU / 868 MB (before 99.3 % / 872 MB), direct 74.5 % / 590 MB (73.9 % / 591 MB),
  no lost frames, no stutter.

## v0.89.1 (2026-12-06)

- **New license: Elastic License 2.0 (ELv2)** instead of MIT. You may still use, change and pass on SignageCast free of
  charge – at home, in a company, and as a service provider installing and running it for customers on their own
  devices. New: you may not offer SignageCast (or a substantial part of its features) to others as a **hosted or
  managed service**, and you may not remove licensing or copyright notices. SignageCast is now *source available*, no
  longer *open source* in the OSI sense. Versions up to and including **v0.89.0 stay under MIT**. Details:
  [LICENSE](LICENSE), [NOTICE.md](NOTICE.md).
  - Changed along: README badge and license line, NOTICE, LEGAL (disclaimer), FEATURES, CONTRIBUTING (contributions
    are licensed under ELv2), `org.opencontainers.image.licenses` in the Docker image, SBOM and the MCP extension
    manifest (`Elastic-2.0`). New test `tests/test_lizenz.py`.
  - No change to functions or data.
  - *Deutsch:* Neue Lizenz Elastic License 2.0 statt MIT. Nutzen, Ändern und Weitergeben bleibt kostenlos erlaubt –
    zu Hause, in Firmen und für Dienstleister beim Kunden vor Ort. Neu verboten: SignageCast als gehosteten oder
    verwalteten Dienst für andere anzubieten. Bis einschließlich v0.89.0 bleibt es MIT.
- Tested: 1154 tests (4 new in `tests/test_lizenz.py`: LICENSE is the unchanged ELv2 text, machine-readable
  `Elastic-2.0`, no MIT or open source for SignageCast itself); release test (v0.89.0 → 0.89.1): LXC and Docker update
  with restore, browser incl. Google reviews, Pi image in the emulator (repeated alone after the test's observer
  started too slowly), compact image, installation ISO, PC player, README – all OK. Consumption not worse: stream
  97.0 % CPU / 875 MB (before 96.3 % / 872 MB), direct 74.8 % / 590 MB (74.8 % / 588 MB), no lost frames, no stutter.

## v0.89.0 (2026-12-05)

- **Google reviews** (UI rule 22): show reviews of your place from Google Maps – only the ones you approve.
  - *Data sources* has a card **Google** for the key of the official **Places API (New)**: links straight to enabling
    the API, creating the key and Google's pricing; **Test** shows real reviews or names the problem (“Places API (New)
    not enabled”, “no billing set up”, “key blocked for this API”, …); the most requests per month your sources can
    cause (1,000 per month are free at Google) and **Stay free** (on by default): SignageCast counts its requests per
    Google month and stops asking Google at the limit until the next month. The key can be **set but never read** – not in the admin, not via MCP
    (`set_google_key`, `get_google_status` says only whether one is saved) or the API (`PUT /api/v1/google/schluessel`,
    `GET /api/v1/google`), and no backup contains it (deliberate exception, see [SECURITY.md](SECURITY.md)).
  - New data source type **Google reviews**: search name and town, pick your place – only Google's Place ID is stored.
    The detail page has **Approve reviews**: Google returns up to 5 (chosen by relevance); mark each *show* / *don't
    show*. New reviews never appear before you decide.
  - New element **Google reviews** (group *Data*): one approved review after another with stars, text, author, time,
    the average and count, “Google Maps” and “Selected reviews”, optionally a QR code to the place.
  - **Only live, only in memory** (Google's terms allow storing only the Place ID): fetched only while a screen shows the
    element, at most once per interval (every 15 minutes up to **once a day**, default every hour), kept in memory until the
    next fetch and dropped after one interval, on errors and without
    key; never on disk, in `daten.json`, backups or chart history. Without internet the element hides itself. Player
    agent **2.4** passes reviews through without keeping them; Pis with an image before 0.78.1 (agent 2.0, no
    self-update) show the element empty. Remaining grey area: [LEGAL.md](docs/LEGAL.md#google-reviews-since-089).
- The MCP preview picture is deleted right after it has been read.
- README: new main picture (restaurant counter, mockup) with the new element.
- Tested: 1150 tests; release test (v0.88.1 → 0.89.0): LXC and Docker update with restore, browser incl. Google reviews
  against a Google stand-in on 127.0.0.1 (key never readable, place search, approval, only approved reviews on screen
  and never in `daten.json`, at most one request while showing, agent 2.3 gets nothing / 2.4 does, *stay free* stops at
  the limit, nothing on disk), Pi image in the emulator (agent 2.3 → 2.4 by update), compact image, installation ISO,
  PC player (agent 2.4), README – all OK (browser, PC player and compact image repeated alone after a too short wait in
  the Google helper and a timing-dependent read of the start password). Consumption not worse: stream 100.5 % CPU /
  874 MB (before 98.7 % / 874 MB), direct 75.0 % / 593 MB (72.0 % / 594 MB), no lost frames, no stutter.

## v0.88.1 (2026-12-05)

- **Security fix – backup with credentials readable by every role:** from 0.77 to 0.88.0 an account with the role
  *Content* or *Read only* could fetch the backup as JSON with all credentials in plain text (`GET /api/sicherung?geheim=1`
  on 19090: Home Assistant token, YouTube key, Telegram, webhook key, backup password, secret headers of data sources,
  device data). Now *Manage* only, covered by a test. Only installations with such accounts were affected – there,
  renew these credentials. Details in [SECURITY.md](SECURITY.md).
- Tested: 1117 tests; release test (v0.88.0 → 0.88.1): LXC and Docker update with restore, browser (all pages, API live,
  calling, side panel, plus *Content* gets 403 for the backup with credentials on the real 19090), Pi image in the
  emulator (cold start without server repeated alone after one white-screen outlier), compact image, installation ISO,
  PC player, README – all OK. Consumption not worse: stream 98.6 % CPU / 876 MB (before 100.5 % / 868 MB), direct
  77.3 % / 592 MB (76.1 % / 590 MB), no lost frames, no stutter.

## v0.88.0 (2026-12-05)

- **Side panel** (UI rule 21): wherever one thing refers to another, a click opens it on the right above the current
  page – its **normal detail page** with the rights of your role, in a frame of the same admin. ✕, Esc or a click
  beside it closes it; you are back where you were and unsaved changes below stay (unsaved changes in the panel ask
  first). **Open fully** switches to the page; Ctrl/⌘-click as well.
  - References: channels of a group and of a layout, devices of a channel, layout/schedule layout, playlist and radio
    station of a channel, channel of a device, playlist of a clip, playlists of a file, where a playlist is used.
  - **Layout editor:** data source, playlist and PDF of an element have **Open**; *Live video* and *Radio station*
    refer to the channels showing the layout (they show what the channel sets).
  - **⚠ at a reference** when the thing has a problem; a click opens the **cause** – e.g. the broken storage location
    instead of the data source reading from it, or the invalid YouTube key in the settings. Also on the canvas and in the
    layers of the editor. *To do* opens entries about one device or storage location the same way.
  - Every thing has its own address, e.g. `#fernseher/tv1`, `#layout/<id>`, `#quellen/<id>`.
  - New `GET /api/probleme`; MCP/API lists (`list_sources`, `list_gallery`, `list_clips`, `list_players`,
    `list_topics`, USB locations) carry a field `problem` (`null` or text + address of the cause) – never keys.
- **Keys of other services** (UI rule 20): YouTube API key, Telegram bot, Tailscale OAuth client and Headscale API key
  each link to exactly the page where you create them (one central list, `cockpit/signagecast/anbieter.js`), with one
  sentence of guidance. **Test** fetches real data and shows it: three live videos for the first search term, the bot
  and chat (then the test message), the tailnet. Errors are specific, e.g. “key valid, but the YouTube Data API v3 is
  not enabled in this Google project”, “daily quota used up”, “the bot does not know this chat ID”, “credentials valid
  but without the required permissions”.
- Home Assistant in the list of stored secrets no longer says “access token” – SignageCast stores no key for it.
- **Security:** the admin on 19090 may now be framed by **itself** (`frame-ancestors 'self'`, `X-Frame-Options:
  SAMEORIGIN`, before `'none'`/`DENY`) for the side panel; foreign pages still cannot frame it. See
  [SECURITY.md](SECURITY.md).
- README: new main picture (office, company template); the tool no longer lets the original screen content of a real
  room photo shine through, simulates the sun with the time zone and waits for the ticker text.
- **Tested:** 1117 automatic tests (21 new): central provider list (no provider link past it, only official addresses),
  every key field has link and Test, specific errors for YouTube/Telegram/Tailscale/Headscale (the token never comes
  back), problems per thing with the right cause (data source → storage location, topic → YouTube key), no key in
  `/api/probleme`, field `problem` in MCP/API, CSP stays exactly `'self'`. Release test (v0.87.0 → 0.88.0, all OK): LXC and Docker update with restore, browser incl.
  side panel (warning sign, open/close in the layout editor without losing changes, role *Content* sees a foreign layout
  as view only, panel inside Cockpit), Pi image in the emulator, compact image, installation ISO, PC player, README.
  Consumption not worse: stream 98.8 % CPU / 886 MB (before 100.0 % / 889 MB), direct 76.7 % / 616 MB (73.3 % /
  614 MB), no lost frames.
## v0.87.0 (2026-12-03)

- **USB drives as storage location** (installation ISO, compact image for the Raspberry Pi, Debian without container):
  plug in a stick or disk, *Settings › Storage locations › New storage location*, type **USB drive**, pick it from the
  connected drives (FAT, exFAT, NTFS, ext4) – never a free path.
  - Mounted by a root helper with fixed steps (`werkzeug/usb.py`, `signagecast-usb.service/.path/.timer`, udev rule)
    by UUID under `/media/signagecast/<UUID>` with `nosuid,nodev,noexec,nosymfollow`; **read-only** unless *Allow
    writing* is ticked. Never the system disk (also when starting from a USB SSD), never two drives with the same UUID.
    ext4 with writing: a folder `SignageCast` is created for the service; ext4 read-only does not even replay its
    journal. The service checks “really mounted” on every access, also in the middle of a sync.
  - **Media** like SMB/WebDAV: the server takes copies (file dialogs, linked playlists, data sources).
  - **Backup target:** in *Settings › System › Backup* (daily or weekly, time, number kept) – **no longer experimental**
    for a USB drive.
  - **Unplugged:** an entry under *To do*, nothing is deleted (a linked playlist keeps its pictures, the sync reports
    “not connected”), playback goes on from the copies on the server and the devices' offline copy, backups keep
    landing on the server. Plugged in again, it is mounted by itself.
  - Admin, `/api/v1` (`GET`/`POST /speicherorte/usb`, `DELETE /speicherorte/usb/{id}`) and MCP (`list_usb_storage`,
    `add_usb_storage`, `delete_usb_storage`) with the same rights; USB drives have no credentials.
  - **LXC and Docker:** no USB type – mount the drive on the host and pass it through as *folder on the server*;
    [INSTALL](docs/INSTALL.md#usb-drives-since-087) shows how, and why a subfolder must be used there.
- **Raspberry Pi server guide:** short step-by-step [RASPBERRY-PI.md](docs/install/RASPBERRY-PI.md) (DE/EN), linked from
  both READMEs (quick start and table), INSTALL, the live demo and every release text (“Which file?”).
- API docs: `GET`/`PATCH /server` (since 0.86) was missing in [API.md](docs/API.md) – added.
- **Tested:** 1090 automatic tests (33 new): the root helper (only USB disks without system parts, strict wish list
  without links, fixed mount options, mount point 700, UUID checked again after mounting, no unmounting when `lsblk`
  fails, a new drive is found without a storage location, each request gets its own state), the storage type “USB”
  (only connected drives, usable only while really mounted – also in the middle of a sync, nothing in the empty mount
  point), the gallery sync deletes nothing when unplugged, *To do*, MCP/API. Two independent reviews found two data-loss
  windows when unplugging during a sync, ext4 write switching and two helper gaps – all fixed, each with a test that
  fails with the old code. **Release test:** a real USB stick plugged in and out via the QEMU monitor – in the
  installation ISO VM (ext4: read-only, playlist, then writing with folder `SignageCast` and the automatic backup in
  it, unplugged: reported, nothing deleted, plugged in again: mounted by itself) and in the Pi emulator on the compact
  image (FAT: the same plus Media); LXC and Docker offer no USB type; everything from 0.86 again. Measured against
  0.86.0: direct mode equal (69.4 % / 598 MB vs 69.5 % / 597 MB, 60 fps, no stutter); stream mode about 3 points more
  CPU in two measurements (97.8 % vs 95.0 % and 89.8 % vs 86.2 %; RAM, 25 fps and no lost frames unchanged) although
  nothing in the stream chain changed – probably the measuring order (the new version always second); released after
  the maintainer's decision as marginal. **Not testable without real hardware:** USB on a real Pi and mini PC (exFAT/NTFS
  only on the real kernel), hot-plugging with real udev timings.

## v0.86.0 (2026-12-03)

- **Compact image for Raspberry Pi 4 and 5** (`signagecast-kompakt-vX.Y.Z.img.xz`, signed, with checksum and SBOM): one
  Pi with **at least 4 GB** is the server **and** shows a channel on its own HDMI output – the device *This computer
  (HDMI)*, the same solution as the installation ISO. More screens are paired with a code as usual. USB SSD
  recommended, otherwise an SD card A2 or “High Endurance” ([HARDWARE](docs/HARDWARE.md), [INSTALL](docs/INSTALL.md)).
  - **Two read-only system partitions (A/B) and a data partition.** Updates (SignageCast and system) are installed
    into the free side while the display keeps running, the Pi starts it once on trial (`tryboot`) and keeps it only
    when server and display run; otherwise it returns by itself and gets the data back. Server and display part are
    always updated and rolled back together. *Restore state before the update* starts the other side and restores
    the data exactly.
  - **First start:** the TV shows the admin address, `signagecast.local`, the hostname and a **random start password
    created on this Pi** (never in the image); it disappears once changed. Without a network a Wi-Fi hotspot with a
    setup page starts and switches itself off afterwards.
  - **Direct mode only by default.** Stream mode is off (MediaMTX is in the image but does not run) and can be switched on
    under *Settings › System › Health › Compact image* – high load, at most one channel in Full HD, may stutter.
  - **The display goes first:** video conversion on exactly one core, lowest priority for CPU and disk (`nice`,
    `ionice`), x264 with one thread, memory limit; the data service with its background work has a memory limit and
    less weight than the display. The Pi 4 hardware encoder is **not used** (untested, no Pi available).
  - **Hostname** `signagecast` (DHCP and mDNS), changeable on the same card. **Clock** without a real-time clock: a hint
    in the overview until it is synchronised, schedules stay at the last valid state. **Under-voltage and throttling**
    in the overview and as a notification (new event).
  - **Pi 3 and smaller (or less than 4 GB):** no server, a clear message on HDMI. That is why the card uses MBR (a Pi 3
    cannot read GPT): p1 SCBOOT with `autoboot.txt`, p2/p3 boot A/B, p5/p6 system A/B (5 GB each), p7 data.
  - Piper as ARM64 build with a fixed checksum. Admin, `/api/v1` (`GET/PATCH /server`) and MCP
    (`get_server_settings`, `update_server_settings`) for hostname and stream mode, with the same rights.
  - **Untested on real hardware** (the author has no Pi at the moment; everything ran in the Pi emulator): Pi
    bootloader/`tryboot`, stutter under 50 ms during a conversion, the Pi 4 hardware encoder, under-voltage, the Wi-Fi
    hotspot, USB SSD boot.
- **Security:** the update tool (root) read its test files `update-quelle` and `update-tag` from `/etc/signagecast`,
  which belongs to the service user – whoever had taken over the service user could have made root install an older
  signed version or send a root-only file (via a link) to an address of their choice. Now only from a root-owned folder,
  only as plain root files, only in a fixed form ([SECURITY](SECURITY.md)). Found during this release; a test fails
  with the old code.
- **Security:** on every update `installieren.sh` (root) wrote `umgebung`, `mediamtx.yml` and `hdmi` in `/etc/signagecast`
  and changed their owner – following links there. Whoever had taken over the service user could have turned e.g.
  `mediamtx.yml` into a link to `/etc/passwd` and become root with the next update. Now through
  `werkzeug/sicher_schreiben.py` (directory handle, no links, new file then rename). Found by the independent review
  before this release; a test fails with the old code.
- `installieren.sh` also runs on arm64 and inside a system that is not running (`SC_CHROOT=1`, used for the image and
  for updates of the compact image).

- **Tested:** 1057 automatic tests (57 new): compact image detection, stream mode only there, hostname, clock hint and frozen schedules, throttling, display priority for conversion, A/B tool (autoboot.txt, model check, root-only folders without links, status files never through links, data back after a failed trial, safe first fill, one-step partitioning, the same start password after an interrupted first start, p1 always on the fixed side, staged reboot), safe test files for updates, safe writes in `/etc/signagecast`. Independent reviews before the release found two ways from the service user to root (fixed, see Security) and stability gaps; the follow-up review found two problems in the fixes – all closed and covered by tests that fail with the old code. The release test found five more bugs in the emulator (chown of the root folders, an ignored failed reboot, an emptied `cmdline.txt` of the new side, p1 left on the other side, the test file location) – all fixed. **Release test:** the compact image in the Pi emulator (4 GB; the emulator follows the Pi bootloader: `autoboot.txt`, tryboot once, a faked Pi 3): first start with start screen and its own password, admin 19090, HDMI device, stream mode off, a second device paired, the HDMI picture keeps changing during a video conversion, update A→B (trial, confirmed, fixed after a restart), restore exact (playlist made after the update gone), a broken update rolls back by itself, power cut before the confirmation and while copying without consequences, Pi 3 shows its message; LXC/Docker/browser/Pi player/ISO/PC player as before. Measured against 0.85.0, not worse: stream 103.3 % CPU / 878 MB (103.5 % / 881 MB), 25 fps, nothing lost; direct mode 82.5 % / 599 MB (83.5 % / 600 MB), 60 fps, no stutter. **Not testable without a real Pi:** bootloader/EEPROM and tryboot on a Pi, stutter under 50 ms during a conversion, the Pi 4 hardware encoder (not used), under-voltage, Wi-Fi hotspot, USB SSD boot.

## v0.85.0 (2026-12-02)

- **State before the update – the only way back to an older version** (replaces “back to the previous version”):
  before every update SignageCast saves program and data completely (`werkzeug/stand.py`: database as a consistent
  SQLite copy, small files copied, media files as hard links – no extra space; checked before restoring). *Settings ›
  System › Updates › Restore state before the update* brings exactly this state back – everything changed after the
  update is gone afterwards. The last two states are kept; after restoring, the next one is the older. Not enough room
  for the state above the storage reserve: no update. **Downgrades only work this way**: the backward database
  migrations of 0.82–0.84 (`db_rueckbau.py`, converting channel groups back into channel lists) are removed.
- **Failed updates still roll back by themselves** – now to the complete state before the update. If the installation
  fails before the state is saved, nothing changes and the previous version keeps running.
- **Proxmox:** SignageCast cannot take a Proxmox snapshot from inside the container (it would need rights on the host);
  INSTALL.md shows how to take one on the host in addition.
- **Docker/Podman:** before the first start of a new image the container saves the data (`/data/.staende`, root only).
  *Restore state before the update* restarts the container, which restores the data and then waits for the previous
  image (the log names it). Data from 0.84 and older are labelled “vor 0.85” (those versions did not record their
  version).
- **Safe as root:** the data folder belongs to the service user, so the tool never follows a link there – it works only
  through directory handles (`O_NOFOLLOW`, `*at` calls); the folder of the states must belong to root (700, no link,
  also in Docker); every path in a state is checked; a restored folder belongs to root until it is complete, then gets
  its owners from the bottom up. A power cut in the middle of the swap is finished at the next start of the service.
  Re-uploading a picture or restoring a backup now replaces files instead of writing them in place (so a state stays
  exact). Found by an independent review before the release, each covered by a test.
- Docs: INSTALL (EN/DE) explains that downgrades only work through the state before the update; MANUAL, HOW-IT-WORKS,
  GLOSSARY (“state before the update”).

- **Tested:** 1000 automatic tests (33 new, 5 removed with the backward migrations they tested – with the user's
  consent): state exactly as before the update (database including the changes still in its WAL file, settings,
  program), a playlist made after the update gone after restoring, two states kept, no update without room, media as
  hard links, a medium written in place detected, a folder swapped for a link while creating or restoring (nothing is
  read or written elsewhere), a forged path with `..`, the states folder readable by others or a link, a power cut in
  every phase of the swap, Docker volume, nothing via MCP/API, every tool `docker/start.sh` calls is in the image.
  Independent reviews before the release found gaps (root following links in the service user's folder, states folder
  inside the Docker volume, the wrong state after an aborted run, the database copy missing its WAL changes) – all
  closed and covered by tests; the release test found the Docker image missing the tool. Proxmox LXC 0.84.0 → this
  version, state before the update restored exactly (new playlist gone), updated again, then a deliberately broken
  update (signed with a key that only exists on the throwaway container) rolled back by itself with the data exact;
  Docker 0.84.0 → this version, restored, image 0.84.0 started with exactly the data from before; admin pages, live
  API, calling, Pi image 0.84.0 in the ARM64 emulator, installation ISO and PC player image in VMs with Secure Boot: all
  as before. Measured against 0.84.0: stream 85.7 % CPU / 858 MB (before 88.1 % / 856 MB), 25 fps, nothing lost;
  direct mode 68.0 % / 594 MB (66.6 % / 583 MB), 60 fps, no stutter – not worse.

## v0.84.0 (2026-12-02)
- **Playback reports:** Media › **Playback** shows what played how often and for how long – playlist entries, files in
  the video window and clips (never live videos, radio, announcements or calls): filter by period, channel, channel group,
  file, tag and kind, sums per file, download as CSV; the opened row of a file under Media › Files says “played N times in
  the last 30 days”. In stream mode the server records (device “Video stream”); in direct mode every device – Raspberry Pi
  and PC through **agent 2.3** (comes from the server by itself; buffers on the data partition, also while the server is
  unreachable, and delivers later), browser devices keep reports in the browser until delivered. Channel and device always
  come from the sign-in, never from the report. Written in bundles every 30 s, the playback never waits. On by default;
  switch off and set how long to keep them (default 90 days, deleted at night) under Settings › System › Log. Not part of
  the backup (size). Read through the API (`GET /api/v1/wiedergabe`) and MCP (`get_playback_report`).
- Limits and safety of the reports: at most 200 reports per device and minute (devices keep the rest and deliver later),
  never older than the keep time; reports from devices are stored before the server confirms them, the rest
  when the service stops (nothing lost on an update or restart); reports go into the database in bundles, are evaluated on their own read connection and
  deleted in small steps, so nothing else waits; the backup is built table by table without them; values starting with
  `= + - @` get a `'` in the CSV (no formulas in spreadsheets). Details in the manual.

- **Tested:** 972 automatic tests (46 new: recording rules, filters and sums, CSV without formulas and with the newest
  rows, rights, settings, the agent's file on the data partition with power cuts and broken lines, one delivery at a
  time, the server's limit per device and minute, the channel of the time of playing, many devices reporting at once,
  reports kept when the service stops, a backup without the reports – and a load test: one million rows, every
  evaluation under 2 seconds). Independent reviews before the release found gaps (no limit per device, formulas in the
  CSV, the backup copying all reports, long queries holding the database, double or lost deliveries, reports lost when
  the service stopped shortly after a delivery – found by the emulator test) – all closed and covered by tests.
  Proxmox LXC 0.83.0 → this version and back and update again, Docker update and backups, admin pages at 1280/390 px,
  the live API and calling end to end, Pi image 0.83.0 in the ARM64 emulator (agent update to 2.3, reports from the
  time without server delivered later), installation ISO and PC player image of this version in VMs with Secure Boot:
  all as before. Measured against 0.83.0: stream 107.0 % CPU / 860 MB (before 107.2 % / 853 MB), 25 fps, nothing
  lost; direct mode 85.5 % / 590 MB (86.5 % / 587 MB), 60 fps, no stutter – not worse.

## v0.83.0 (2026-12-02)
- **Calling system for practices:** a **queue** in the announcement panel (number and/or name with title, destination;
  *Call*, *Call again*, *Done*, *Remove*; keyboard: Alt+N, Enter, Shift+Enter, Tab – and large buttons for tablets). A call
  appears on the screens of the destination's channels or channel groups – element **“Calling (waiting room)”** with the
  last calls, optionally a few seconds full screen – with chime and speech (Piper, the panel's voice). **Display** per
  installation: number only (default), surname with title, full name – also for speech. Set up under Settings ›
  Announcement panel › *Calling* (off until switched on); panel accounts need the new right **“may use calling”** (off for
  existing accounts). Practice software adds and calls entries through the REST API (`/api/v1/aufrufe…`, example in
  API.md and CALLING.md); MCP tools `list_calls`, `create_call` (number only), `call_entry`, `finish_call`, `delete_call`.
- **Privacy:** names are kept **in memory only** – never in the database, files, log, history, backup, notifications or
  server logs; the spoken call is made and played from memory (Piper writes to stdout); the queue is empty at midnight
  and after a restart; lists over API and MCP never contain names, MCP cannot pass names. Calls reach the screens only
  through the live announcement channel that players never store; the admin's preview pictures never show calls. No
  calls without the server. Privacy section for data protection officers: [AUFRUF.md](docs/AUFRUF.md) /
  [CALLING.md](docs/CALLING.md).
- **Device screenshots in memory only:** the picture of a device (Devices › picture) can show a call, so it is no longer
  saved as a file – after a restart of the service the last picture is gone; old picture files are removed at start. The
  service also writes no core dump (`LimitCORE=0`).
- **Tested:** 926 automatic tests (36 new: queue in the panel, displays, destination by channel group, midnight and
  restart empty the queue, rights of panel, admin, API and MCP, speech in memory and never blocking the screens – and a
  privacy test: after calls with a test name in every display mode, through panel and API, the name is in no file of the
  data folder, not in the settings, the database, the log, two fresh backups or the service's output). An independent
  review before the release found gaps (device screenshots saved as files, done entries kept until midnight, limited
  accounts reaching other destinations, speech holding all screens) – all closed and covered by tests. In a real browser:
  panel login, *Call now*, the TV page shows “Number 17 → room” full screen without the name and without JavaScript errors.
  Proxmox LXC 0.82.0 → this version and back and update again, Docker update and backups, admin pages at 1280/390 px and
  the live API, Pi image 0.82.0 in the ARM64 emulator, installation ISO and PC player image of this version in VMs with
  Secure Boot: all as before.
  Measured against 0.82.0 on the same machine, alternating, four runs each (one run of the regular two-run measurement was
  an outlier, 87 % in direct mode; repeated with four runs as agreed): stream 93.2 % CPU / 861 MB (0.82.0: 92.5 % /
  866 MB), 25 fps, no lost frames; direct mode 69.2 % / 588 MB (70.0 % / 588 MB), 60 fps, no stutter over 50 ms.

## v0.82.0 (2026-12-01)
- **Channel groups:** under Channels › **Groups** a named selection of channels (e.g. “Waiting room”, “North site”); a
  channel can be in several groups. Groups pass nothing on. They are for **bulk actions** (layout, schedule, video
  source/playlist or sound written to every channel of the group after a preview “affects N channels” and a
  confirmation – afterwards each channel keeps its own value), for **limiting accounts** with the role *Content* to
  groups as well as channels (a channel added to the group later is included right away; deleting a group takes its
  channels away and never means “all channels”; a limited account sees only its own groups and cannot use others), and
  as a **target** for announcement, ticker and emergency screen. Only *Manage* creates, changes and deletes groups;
  deleting keeps the channels and names the accounts still limited to the group. Also in the REST API
  (`/api/v1/kanalgruppen`, bulk action `…/{group}/sammelaktion`, `groups` for ticker and announcement) and MCP
  (`list_channel_groups`, `save_channel_group`, `delete_channel_group`, `apply_to_channel_group`; `groups` for
  `announce`, `send_ticker`, `end_ticker`) with their usual rights (read only / read and write).
- Groups are stored in the database (schema step 3) and are part of the backup. *Back to previous version* now first
  builds the database back to the schema of that version (an older version refuses a newer schema); accounts limited by
  groups get the channels of their groups as channel list (or the marker `gesperrt` = no channel) so the older version
  never gives them all channels. If the database cannot be built back, the step back is refused and this version keeps
  running. (Only if someone then names a channel exactly `gesperrt` in the older version would such an account get it.)
- **Tested:** 890 automatic tests (40 new: groups, bulk actions without inheritance, limits by group over the admin port,
  API and MCP, a channel added to a group later, a deleted group never meaning all channels, foreign groups neither
  visible nor usable, targets by group, building the database back for an older version). An independent review of the
  change found two gaps before the release – a limited account could show a layout for a while on all TVs or end an
  emergency screen on other channels by naming its own group – both closed and covered by tests. Proxmox LXC 0.81.1 → this
  version and *Back to previous version* (database built back) and update again, Docker update and backups, admin pages
  at 1280/390 px including *Groups* and the live API, Pi image 0.81.1 in the ARM64 emulator, installation ISO and PC
  player image of this version in VMs with Secure Boot: all as before.
  Measured against 0.81.1 on the same machine, alternating, two runs each: stream 92.0 % CPU / 884 MB (0.81.1: 95.4 % /
  868 MB), 25 fps, no lost frames; direct mode 73.5 % / 592 MB (73.2 % / 592 MB), 60 fps, no stutter over 50 ms.

## v0.81.1 (2026-11-30)
- **Fix – installation ISO without the own admin on 19090:** since 0.75 a computer set up from the installation ISO got
  no account on 19090 – the installer had already created the user `tvadmin`, so the setup treated it like an existing
  installation, and the admin was only reachable through Cockpit (9090); the login screen also pointed there. Now the
  password chosen in the installer is also the account `tvadmin` on 19090, which runs right away; login screen and the
  “ready” message show 19090. The installer keeps only the hash of the password for this (as the accounts store it),
  never the password itself on the disk, and removes it after the first start. Passwords shorter than 8 characters
  (the minimum for accounts; the Debian installer accepts any length) are asked again once – the new one also applies
  to the login on the computer. Already installed ISO computers: nothing changes; add an account under *Accounts &
  access* as before.
- **Tested:** 850 automatic tests (3 new: the installer's hash gives the account with the same password, only when there
  is no account yet, damaged data refused). Installation ISO of this version in a VM with Secure Boot, installed like a
  user (German, password, erase disk, HDMI yes): the first start set up SignageCast, the account `tvadmin` logs in on
  19090 with the installer password (a wrong one is refused), the HDMI device exists, only ports 8888/8890/9090/19090
  are open. PC player image of this version in a VM with Secure Boot: paired, direct mode, offline copy complete, power
  cut survived. Proxmox LXC 0.81.0 → this version and back, Docker update and backups, admin pages at 1280/390 px and the
  live API, Pi image 0.81.0 in the ARM64 emulator against this version: all as before.
  Measured against 0.81.0 on the same machine, alternating, two runs each: stream 98.7 % CPU / 868 MB (0.81.0: 100.5 % /
  865 MB), 25 fps, no lost frames; direct mode 79.2 % / 586 MB (81.2 % / 580 MB), 60 fps, no stutter over 50 ms.

## v0.81.0 (2026-11-30)
- **Clips from playlists also run offline:** on a player showing its offline copy (server gone) and on the server
  when the internet is gone, a clip whose source is a **playlist** still starts at its minutes – its files are local
  (on the player in the offline copy since 0.74). A clip that is due comes before the next own medium, as online.
  Clips from the net (tagesschau, YouTube, video address) still do not start offline. Nothing to set up. On players
  this needs agent 2.2 (comes from the server by itself).
- **Fix – going back to 0.78 after 0.79/0.80:** the move to the database in 0.79 renamed the old files (log, layout
  versions, AI computers, playlist entries) to `*.vor-sqlite`. *Settings → System → Updates → Back to previous version*
  (or an automatic step back after a failed update) to 0.78 then found no playlist entries, and 0.78 **deleted the
  pictures of all playlists** while tidying up at start (also when 0.79/0.80 had saved the settings without playlists).
  Since 0.81 the old files keep their name (copied, not renamed), `einstellungen.json` and the playlist entries are
  written in full alongside the database (the database stays authoritative), and the first start of 0.81 restores what
  0.79/0.80 had renamed or shortened. Only installations that went from 0.78 straight to 0.79 or 0.80 and then back
  to 0.78 were affected; after updating to 0.81 the way back is safe.
- **Tested:** 847 automatic tests (9 new: the places in the TV page, playlist clips in the agent's offline data, the
  way back to 0.78 – with and without the update's settings backup, with a playlist added after the update – keeps
  playlist pictures, files and settings from 0.79/0.80 restored). TV page in Chromium with “internet gone”: the
  YouTube clip did not start, the playlist clip ran with its bar and then the own media went on, no JavaScript errors.
  Real Pi image in the ARM64 emulator with its offline copy and the server stopped: the playlist clip started at its
  minute after the running medium (needed agent 2.2 – the agent had dropped all clips from its offline data, found
  there). Proxmox LXC: fresh 0.78.1 with a playlist, update to this version without settings backup, a new playlist,
  then *Back to previous version* to 0.78.1 – both playlists, their entries and pictures kept.
  Measured against 0.80.0 on the same machine, alternating, two runs each: stream 91.8 % CPU / 860 MB (0.80.0: 92.4 % /
  863 MB), 25 fps, no lost frames; direct mode 70.2 % / 589 MB (72.4 % / 595 MB), 60 fps, no stutter over 50 ms.

## v0.80.0 (2026-11-30)
- **REST API for your own programs** (`/api/v1` on the admin port 19090, **https only**): the same scope as the MCP
  server – channels, layouts and versions, templates, ticker, layout override, announcements, media library, own media,
  playlists, data sources, live videos and topics, clips, radio, players (read only), accepting devices, change log.
  Same exceptions as MCP: no emergency screen, updates, backups, player commands, accounts, credentials or secrets.
  Every endpoint calls the same function as the MCP tool – no second set of rules. Guide with three examples:
  [docs/API.md](docs/API.md).
- Uniform: resources as nouns, JSON, answers `{"daten": …}`, lists in pages (`?seite=&pro_seite=`), errors always
  `{"fehler": {"code", "text"}}` with a fitting HTTP status. Description generated from the code:
  `/api/v1/openapi.json` (OpenAPI 3.1).
- **API tokens** under Settings → Accounts & access, as their own kind of access next to the AI assistants: name,
  *read only* or *read and write*, optional expiry, revocable at once, stored only as SHA-256, shown once. Every request
  passes one checkpoint (https, API switched on, token valid and not expired, right, at most 120 requests per minute per
  token, wrong tokens slowed per address); the change log shows “API &lt;token name&gt;”.
- The API is **off** on new and existing installations; switch it on under Accounts & access. Not in the Docker
  container (19090 speaks http there; the switch says so). Tokens are kept in the database (schema step 2, added on
  the first start) and are not part of backups without credentials.
- **Tested:** 838 automatic tests (24 new: every endpoint with a valid, missing, expired and read-only token; every
  endpoint from the OpenAPI file; checkpoint, pages, error form, tokens; schema step from a 0.79 database). Live on a
  Proxmox LXC over https with the real service: off → 404, tokens, read/write/read-only/expired, ticker sent and ended,
  layout set, “API &lt;name&gt;” in the log, all 18 reading endpoints of the OpenAPI file 200, preview picture, revoke;
  admin page: switch, token shown once, revoke, no JavaScript errors. Docker: 0.79.0 image → new image on the same
  volume (playlists kept, schema step 2), API not offered (404, switch refused). Measured against 0.79.0 on the same
  machine, alternating, four runs each (the first two looked 5 % higher, the next two did not – spread 95–111 %):
  stream 105.7 % CPU / 871 MB (0.79.0: 102.7 % / 862 MB), 25 fps, no lost frames; direct mode 72.5 % (82.8 %), 60 fps,
  no stutter over 50 ms.

## v0.79.0 (2026-11-30)
- **Database (SQLite) for selected data:** the change log, layout versions, admin accounts (19090), connected AI
  computers, the media library catalogue, playlists and their entries now live in one file
  `/var/lib/signagecast/signagecast.db` (Docker: `/data/signagecast.db`, mode 600) instead of separate JSON files.
  Everything else stays JSON. Nothing changes in the admin or the API – same data, same answers.
- Writing is all-or-nothing (transactions, WAL): a power cut or crash in the middle of a change leaves the previous
  state, never half a file. The log adds one entry instead of rewriting 500. At every start the database is checked
  (`integrity_check`); a problem shows under *To do*. Schema with a version number and step-by-step migrations for
  later releases. Only one module (`app/datenbank.py`) speaks SQL.
- **Update without intervention:** the first start moves the JSON files in one transaction; the old files stay as
  `*.vor-sqlite` (removed one release later at the earliest). If a file cannot be read, nothing is moved and
  SignageCast keeps working with the files as before (message under *To do*). `verwaltung.json` stays as a small marker
  without secrets, so the documented way for a forgotten password still works: delete it and restart.
- **Backups** contain the database, copied with SQLite's backup API (never the running file); without credentials the
  accounts and AI computers are left out. Restoring takes the database from the backup; backups from 0.78 and earlier
  (JSON) restore as before.
- **Tested:** 814 automatic tests (25 new: database, transaction broken off by a killed process, damaged file,
  migrations, move all-or-nothing, backups both ways, password reset, no SQL outside `datenbank.py`). Move with copies of
  real data from two installations: every area identical before and after (0.01 s). Proxmox LXC: fresh 0.78.1 → this
  version, `tvadmin` signs in before and after, second update moves nothing again, deleting `verwaltung.json` resets the
  accounts; existing test system with accounts (role and channel list kept, 19090 sign-in). Docker: 0.78.1 image → new
  image on the same volume; backup from 0.78.1 and from this version each restored on a fresh container (accounts sign
  in, playlists, layouts, log). Real Pi image in the ARM64 emulator against this server: offline copy complete
  (playlists now from the database), server stopped, cold start – picture and video keep alternating, back online
  without restart. Admin pages over 19090 without JavaScript errors. Measured against 0.78.1 on the same
  machine, alternating, two runs each: stream 89.9 % CPU / 872 MB (0.78.1: 88.7 % / 852 MB), 25 fps, no lost frames;
  direct mode 70.9 % / 593 MB (72.1 % / 592 MB), 60 fps, no stutter over 50 ms.

## v0.78.1 (2026-11-30)
- **Player agent split into modules** (no new function): `player/agent.py` (2383 lines) is now the package
  `player/agent/` – basis, display, connection, remote maintenance, remote site, hotspot, offline copy, player, start
  (none over 620 lines). On the device the agent is **one file `agent.pyz`** (Python zipapp, standard library): the
  server builds it reproducibly from the modules (same code = same checksum), the images contain the same file.
- Agent update: the Pi checks the checksum and that every module in the file compiles, then writes it in one step –
  after a power cut there are never half old, half new modules. `start.sh` lets the built-in agent check the updated
  one (`--pruefen`); after three failed starts it uses the built-in agent as before. Agent version 2.1.
- **Images before 0.78.1** expect a single `agent.py`; the server no longer offers them the new agent (it would be
  downloaded and rejected every 15 s). Write a new image once.
- Documented: clips do not start while a player shows its offline copy – also not clips from a playlist whose files
  are in the copy (unchanged behaviour, so far not written down).
- **Tested:** 789 automatic tests (42 new: 30 for the agent's behaviour, written before the split, 12 for `agent.pyz`,
  the remote terminal and that every agent module only reads defined names). Fresh Proxmox LXC, 0.78.0 updated to this
  version; simulated Pi with the real `agent.pyz` and `start.sh` (update, restart, fallback with a broken file and after
  three failed starts, no offer to agent 2.0 – 15 of 15). **Real Pi image in an ARM64 emulator** (QEMU, Debian arm64
  kernel – no Pi firmware, HDMI, CEC or Wi-Fi): first start with write protection, agent update from the server and
  after a power cut the updated agent, direct mode with a playlist (picture and video) in the video window and as a
  clip, server stopped → page keeps running, cold start without server → page from the offline copy, server back →
  online without restart; the emulator found an error from the split (remote terminal stopped with `NameError`),
  fixed before release. Docker: 0.78.0 image, then the new image on the same volume – `admin` keeps its password, no
  errors in the log, the agent is offered to 2.1 only and served as `agent.pyz`. Test build of the Pi and PC images. Measured against 0.78.0 on the same machine,
  alternating, two runs each: stream 92.6 % CPU / 870 MB (0.78.0: 91.3 % / 865 MB), 25 fps, no lost frames; direct
  mode 69.9 % / 596 MB (68.3 % / 589 MB), 60 fps, no stutter over 50 ms. *Not yet on a real Pi (none available).*

## v0.78.0 (2026-11-29)
- **Channels per account:** an account with the role *Content* can be limited to channels – tick them in its row
  under Settings → Accounts & access (only shown with more than one channel). None ticked = all channels, so nothing
  changes for existing accounts.
- A limited account changes only its channels (it cannot add, delete or reorder channels), only layouts no other
  channel shows (as layout, in the schedule or carousel) and only clips that run only on its channels. Announcement,
  message, layout override, emergency, TV on/off, reload and device commands go only to its channels – “all channels”
  becomes *its* channels. Media, playlists, data sources, radio and live videos are shared by all channels and stay
  allowed. Other channels, locked layouts and clips stay visible with the note *View only*.
- Checked on 19090 before a request reaches the service (like the roles in 0.77); a refused request gets a clear
  message. A new channel list ends that account's sessions, also when a backup with another list is restored.
  Cockpit and *Manage* accounts may do everything.
- **Tested:** 746 automatic tests (16 new for channel limits). Fresh Proxmox LXC: a *Content* account limited to
  one of two channels over https on 19090 – own channel, reload and announcements allowed (“all” arrives as its
  channel), other channel, shared layout, adding a channel and “restart sound” refused; other channel unchanged; admin
  pages for *Manage* and the limited account without JavaScript errors (*View only* on the other channel and layout).
  Docker: 0.77.0 image, then the new image on the same volume – `admin` keeps *Manage* without a channel list, login
  without a name still works, the limit works over http. Measured against 0.77.0 on the same machine, alternating, two
  runs each: stream 100.1 % CPU / 869 MB (0.77: 99.5 % / 868 MB), 25 fps, no lost frames; direct mode 70.6 % / 593 MB
  (71.3 % / 589 MB), 60 fps, no stutter over 50 ms.

## v0.77.0 (2026-11-29)
- **Roles for admin accounts:** each account on port 19090 has a role – *Manage* (everything), *Content* (channels,
  layouts, playlists, media, clips, data sources, radio, live videos, announcement, message, emergency; TVs on/off)
  or *Read only* (view everything, change only the own password). Choose it when adding an account or change it in
  its row under Settings → Accounts & access. Accounts from 0.75/0.76 get *Manage* – nothing changes for them.
- The role is checked on 19090 before a request reaches the service; anything not explicitly allowed for *Content*
  is *Manage* only, so new endpoints never end up in a weaker role by accident. Downloads with secrets (backup file,
  AI file, player image) and the remote terminal are *Manage* only. At least one account always keeps *Manage*;
  a new role ends that account's sessions (also when a backup with another role is restored).
- Accounts with *Content* or *Read only* see a note with their role; *Read only* has no announcement/emergency
  buttons, other roles no *+ New device*. Cockpit (system login) stays the rescue way with full rights.
- New page [docs/TESTING.md](docs/TESTING.md): what is tested automatically and before every release.
- **Tested:** 730 automatic tests (16 new for roles). Fresh Proxmox LXC: API and admin pages with all three roles
  over https on 19090 (allowed and refused requests, no JavaScript errors). Docker: 0.76.0 image, then the new image
  on the same volume – the existing account `admin` gets *Manage*, login without a name still works, the only
  *Manage* account cannot be downgraded. Measured against 0.76.0 on the same machine: stream 82.0 % CPU / 843 MB
  (0.76: 89.9 % / 869 MB), 25 fps, no lost frames; direct mode 64.5 % / 576 MB (68.8 % / 588 MB), 60 fps, no
  stutter over 50 ms.

## v0.76.0 (2026-11-29)
- **Cockpit points to the own admin:** as soon as there is an account and port 19090 runs, the Cockpit menu entry
  “SignageCast” only shows the address with the button *Open admin* and the card *Admin accounts* (the way to set a
  new password if one is forgotten). Everything else is used on 19090. Without an account – existing installations
  that never added one – nothing changes. Installer messages now name 19090 first.
- **Backups contain the accounts on every installation type:** a backup *with credentials* now includes the admin
  accounts (hashes only) on Proxmox LXC, VM and ISO as well, not only on Docker. Restoring brings them back and starts
  19090; sessions of accounts that are gone or have another password end. A file without a usable account is ignored.
- English term aligned with the glossary: **account** instead of “access” for logins (panel, AI assistants, admin).
- Measured against 0.75.0 on the test container: stream and direct mode unchanged within noise (CPU 89.9 vs 97.8 %,
  direct 68.8 vs 72.0 %, no lost frames); service memory 42–54 MB on both versions.
- Code: the flag of the admin page for “runs on 19090” is now called `EIGEN` instead of `CONTAINER` (it was true on
  LXC with accounts too, not only in Docker).

## v0.75.0 (2026-11-29)
- **Own admin on all installation types (port 19090):** the admin that Docker/Podman already had now also runs on
  Proxmox LXC, VM and ISO – with **https** (self-signed certificate of port 8890; http is redirected). It starts once
  an account exists. **Existing installations do not change**: you keep logging in through Cockpit; add the first
  account under Settings → Accounts & access when you want it. New installations get the account `tvadmin` with the
  initial password. Cockpit keeps working in parallel.
- **Named admin accounts:** add, set a password, delete (the last one stays). Each account logs in with name and
  password; the history shows which account changed what (taken from the session, not from the browser). A new
  password ends that account's sessions. Docker: the former single password becomes the account `admin` – logging in
  without a name still works while it is the only account.
- Logins on 19090 are limited to 20 per minute and address (and slowed by 1.5 s after a wrong password).
- New endpoints `GET/POST /api/konten` (admin only; no MCP tool on purpose – an AI assistant cannot add admin accounts).
- Installation ISO: the password from the installer is only stored as a Linux hash, so ISO installations behave like
  existing ones – add the first account in Cockpit.
- German manual and install guide: full section on admin accounts (where, rules, what changes per installation type,
  forgotten password).
- Measured against 0.74.0 (template *Snack bar*, no account so 19090 off): stream 97.3 → 97.8 % CPU, 870 → 853 MB, 25 fps,
  0 dropped; direct mode 74.0 → 72.0 % CPU, 608 → 603 MB, 60 fps, 0 frames over 50 ms – unchanged within measuring noise.

## v0.74.0 (2026-11-29)
- **Video window from a playlist:** Channels → Video → *Own media from* – a playlist instead of all files marked for the
  video window, with its durations and time rules (for “own media” and “mixed”).
- **Clips from a playlist:** new clip source *Playlist* – at the set minutes the playlist plays once (pictures for their
  duration, videos whole), then the rotation continues. E.g. a short info block at :00 and :30.
- **Offline copy:** players without the server now also have the videos of their playlists (element, video window,
  clips, fallback); if space is short they drop out first. *Not yet tested on a real Pi without the server.*
- **Fallback playlist:** *When nothing plays* names a playlist for times without any valid entry – otherwise the element
  is hidden as before.
- **Timeline:** new tab on a playlist – the next 14 days per half hour, gaps light.
- A playlist used by a channel, a clip or as a fallback cannot be deleted (like one shown by a layout).
- **MCP:** `save_clip` with source `playlist`; new `set_tv_video` (video source and playlist of a TV).
- Measured against 0.73.0 (template *Snack bar*): stream 96.3 → 97.3 % CPU, 869 → 870 MB, 25 fps, 0 dropped; direct mode
  74.0 → 74.4 % CPU, 594 → 593 MB, 60 fps, 0 stutters. 694 → 701 tests.

## v0.73.0 (2026-11-29)
- **Media › Playlists – galleries become playlists.** Existing galleries are fixed playlists now, nothing to do; layouts,
  backgrounds and linked storage-location folders keep working.
- **Fixed playlists:** your own entries in your own order – pictures, PDFs and now **videos** from Media › Files. Click
  an entry to set its **duration**, **valid from/until**, **weekdays** and **time from–to** (also across midnight). An
  entry plays only if its file is valid as well.
- **Automatic playlists:** every valid file with a **tag** (e.g. `#menu`), by name, newest first or random – new files
  with the tag appear by themselves.
- **Durations:** per entry, per playlist (pictures / PDF pages) or the element's seconds; videos play their own length,
  muted and in step on all TVs.
- The layout element is called **Playlist** (pictures, PDFs, videos); as a layout background a playlist shows its pictures.
- **MCP:** `list_files`, `set_file`, `set_playlist`, `add_to_playlist`, `set_playlist_entry`; `list_gallery` & co. keep
  their names and show the new settings.
- Offline copy on players: pictures and PDFs of playlists as before; videos in playlists follow in 0.74.
- Measured against 0.72.5 (template *Snack bar*): stream 99.3 → 96.3 % CPU, 837 → 869 MB, 25 fps, 0 dropped; direct
  mode 75.2 → 74.0 % CPU, 589 → 594 MB, 60 fps, 0 stutters. 683 → 694 tests.

## v0.72.5 (2026-11-28)
- **Umbau ohne Funktionsänderung (Sprint 0, step 5 of 5): security in one place.** Nothing changes for users – same
  sign-ins, same answers, same limits.
- Sign-in and rights of the data service are checked in exactly one place, `app/zugang.py`, which every request to the
  data service (port 8080) and to the device/webhook/panel port (8890) passes before an endpoint sees it: admin API
  header, webhook key, panel session with the right of each action, AI computer key, signed player requests, display
  key and direct-mode cookie (own channel, TV-page files and its cameras only), plus the per-address limits. No endpoint
  checks on its own any more – only the sign-ins themselves (panel password, one-time AI code, pairing) stay where they are.
- New `SECURITY.md`: how to report a vulnerability privately, supported versions (latest only), all ports and who may
  reach them. New tests: every endpoint without valid sign-in is refused except a fixed, named list of public ones; no
  module checks sign-in itself; panel rights also for accesses with few rights. 676 → 683 tests.
- Measured against 0.72.0: stream 94.9 → 99.3 % CPU, 876 → 837 MB, 25 fps, 0 dropped; direct mode 74.9 → 75.2 % CPU,
  587 → 589 MB, 60 fps, 0 stutters; data service 0.1 % CPU.

## v0.72.4 (2026-11-28)
- **Umbau ohne Funktionsänderung (Sprint 0, step 4 of 5): performance checks for both modes.** Nothing changes for users.
- `werkzeug/leistung_messen.py --direkt [--tv tv]` measures direct mode as well – its own Xvfb and Chromium show a
  channel's TV page like a player in direct mode; CPU, memory (PSS), frames per second and stutters over 50 ms. With
  `--vergleich` it returns 1 if CPU or memory get worse by more than 10 % (and at least 5 points / 50 MB), the frame rate
  drops by more than 5 % or there are more stutters – the same check as for the stream, now for both modes. Standard
  library only; software rendering on x86, so a comparison between versions, not a value for a Pi.
- Measured against 0.72.0: stream 94.9 → 97.5 % CPU, 876 → 862 MB, 25 fps, 0 dropped; direct mode 74.9 → 72.8 % CPU,
  587 → 569 MB with the new tool (76.7 % / 597 MB with the old script in the same run), 60 fps, 0 stutters. 671 → 676 tests.

## v0.72.3 (2026-11-28)
- **Umbau ohne Funktionsänderung (Sprint 0, step 3 of 5): tests split by thing.** Nothing changes for users.
- `tests/test_kern.py` (4960 lines, 68 classes) moved class by class, unchanged, into `test_einstellungen`, `test_system`,
  `test_quellen`, `test_layouts`, `test_geraete`, `test_geraete_fern`, `test_fernnetz`, `test_live`, `test_kanaele`,
  `test_medien` and `test_ki` (145–678 lines each); every file also passes on its own. A new test makes sure the number
  of tests never drops (670 → 671).
- One command runs everything: `sh werkzeug/tests.sh` (Python tests, compile check, shellcheck). The GitHub workflow
  calls it on every push to every branch and stops on the first failure.
- Measured against 0.72.0 (four runs; the first right after installing was high – stream 109.5 % CPU / 983 MB, Chromium
  still loading the page – the three repeats were not): stream 99.3–101.6 % CPU, 866–867 MB, 25 fps, 0 dropped;
  direct mode 74.3–75.1 % CPU, 584–601 MB, 60 fps, 0 stutters.

## v0.72.2 (2026-11-28)
- **Umbau ohne Funktionsänderung (Sprint 0, step 2 of 5): core and admin split by thing.** Nothing changes for users –
  same admin in Cockpit and Docker, addresses, data, settings and MCP tools.
- Data service: `app/dienst.py` (4730 lines) is now only the entry point (89 lines). The service lives in `kern.py`,
  `tvseite.py`, `kette.py`, `webhook.py`, `http_basis.py` and one module per thing of the UI rules (`api_kanaele.py`,
  `api_geraete.py`, `api_layouts.py`, `api_quellen.py`, `api_medien.py`, `api_live.py`, `api_radio.py`,
  `api_einstellungen.py`, `api_speicherorte.py`, `api_sicherung.py`, `api_system.py`), each at most 745 lines. Copied
  mechanically – no function body changed; the admin API is a route table (`http_basis.Router`) instead of an if-chain.
- Admin: `tv.js` (4275 lines) split by thing (`kanaele.js`, `geraete.js`, `medien.js`, `einstellungen.js`, `system.js`,
  `radio.js`, texts in `texte-de.js`/`texte-en.js`, start in `tv.js`); the layout editor's texts in `layout-daten.js`.
  New `bausteine.js` – list row, detail tabs, “Advanced” and tiles as shared building blocks, so new pages follow the
  UI rules by themselves (UI-RULES section 2).
- Checked on the test instance: all 222 frozen endpoints unchanged; every admin page, detail page and tab in Cockpit
  (German, English, phone width) and the Docker admin compared before/after (DOM and screenshot) – identical except
  live values. 664 → 670 tests.
- Measured against 0.72.0: stream 94.9 → 97.4 % CPU, 876 → 874 MB, 25 fps, 0 dropped; direct mode 74.9 → 73.3 % CPU,
  587 → 601 MB, 60 fps, 0 stutters (within noise); data service 0.1 % CPU.

## v0.72.1 (2026-11-28)
- **Umbau ohne Funktionsänderung (Sprint 0, step 1 of 5): freeze behaviour, protect data.** Nothing changes for users –
  same admin, addresses, data, settings and MCP tools.
- All server modules now write JSON files through one helper (`app/jsondatei.py`): temporary file, `fsync`,
  `os.replace`, directory sync, one lock per file. An interrupted write (crash, full disk, power loss) leaves the old
  file intact; two threads saving the same file at once can no longer overwrite each other's temporary file.
- New tests freeze the behaviour of all 222 HTTP endpoints (data service, announcement/webhook port, Docker admin) with
  and without valid sign-in, plus the rate limits – run isolated, without network or external programs. 254 → 664 tests.
- Measured on the test instance (4 cores, one TV, template *Snack bar*), against 0.72.0: stream 94.9 → 101.8 % CPU,
  876 → 881 MB, 25 fps, 0 dropped; direct mode 74.9 → 74.2 % CPU, 587 → 609 MB, 60 fps, 0 stutters (within noise).

## v0.72.0 (2026-11-28)
- **Media › Files – one media library for everything.** *Pictures & videos* becomes **Files**: all pictures, videos and
  PDFs (also those in galleries and PDF elements) in one table with preview, type, state, where used and date; filter by
  search, type, state and tags. Nothing moves on disk – addresses, offline copies and players stay as they are.
- **Upload once, play where you want:** *+ Upload* asks *Where should it play?* (video window, galleries) and *How long?*
  (always, until Sunday, 1 week, 1 month, until a date), optionally a start date and tags.
- **Validity per file:** outside *valid from/until* no TV shows the file – video window, galleries and the PDF element
  leave it out and bring it back when the period starts. States: *playing*, *until …*, *expires …*, *from …*, *expired*.
- **Video conversion:** phone videos (H.265/MOV), MKV, AVI and 4K are converted to H.264 (at most Full HD, AAC sound) in
  the background – `nice 19`, limited threads (about two cores), one at a time; progress in the list, original deleted afterwards. Settings ›
  System › Health › *Convert videos* (on by default; off = H.265 is rejected as before).
- **Galleries: *From files*** adds pictures and PDFs from the library without uploading them again.
- Coming next: playlists (0.73) built from these files.

## v0.71.0 (2026-11-28)
- **Samsung TVs: remote control over the network – no app needed.** In the device's overview: *Open / reload page*
  restarts the TV's browser with its start page (set the pairing page as start page once; no pairing needed). After
  *Pair remote control* (the TV asks once “Allow?”): volume down/up, mute, switch off and switch on (Wake-on-LAN – over Wi-Fi
  many TVs do not react, e.g. the AU8000; reliable with a network cable or HDMI-CEC from a Pi).
  Uses the network interface that remote control apps and Home Assistant use (ports 8001/8002); no developer mode, no
  certificates, no Samsung files. The token stays on the server.
- **Open automatically when the TV is on** (opt-in, for screens that show only SignageCast): if the TV is on but the
  page shows nothing for over a minute, SignageCast opens it – replaces the autostart of an app. The admin shows whether
  the TV is on, off (standby) or not reachable; the IP address follows the TV (DHCP).
- Why no app: Samsung binds app certificates to each TV's device ID, so a ready-made app for everyone is not possible.

## v0.70.1 (2026-11-27)
- **Admin notices updates:** an open admin keeps running the old code after an update (the browser caches the files).
  It now checks the version every 2 minutes and shows “SignageCast was updated to … – Reload”; the button fetches the
  files past the cache and reloads. No automatic reload, so nothing you are typing gets lost. Helps from the next update
  on – after updating to 0.70.1 reload the admin once by hand.

## v0.70.0 (2026-11-27)
- **Samsung displays and TV browsers – pairing by code:** open `http://<server>:8890/samsung` (or `/tv`) on the screen;
  it shows a 6-digit code and appears under **Devices** as **New device waiting** (also in *To do*). Compare the code,
  pick name and channel, **Accept** – the screen switches to the channel within seconds and remembers the pairing.
  Samsung signage displays start it by themselves via the **URL Launcher**; on TVs set it as the browser's start page.
  Works in any TV browser (detected: Samsung/Tizen, LG/webOS, Fire TV, Android …). **Decline** discards a request;
  after removing the device the screen shows a new code.
- **Accept instead of typing for Pis too:** Pis with the pairing image now appear in the same box with their code –
  compare and accept (typing still works). The admin therefore shows the code now (numeric comparison, as with
  Bluetooth pairing).
- MCP: `list_pending_devices` (without the code) and `accept_device` (code from the screen, name, channel).
- Samsung and Tizen are trademarks of their owners; SignageCast is not a Samsung product. Signage displays are not yet
  tested on real hardware.

## v0.69.4 (2026-11-24)
- **Two English voices for announcements:** *LJ Speech* (female, dataset public domain) and *Joe* (male, dataset CC0,
  Nabu Casa), next to Kerstin and Thorsten. Settings → Announcement panel lists each voice with its language; the voice
  reads the text as written, so pick one in the language of your announcements. Voices are downloaded on demand from
  piper-voices v1.0.0 and checked against their SHA-256.
- NOTICE and the component list (SBOM) now name Piper and the voices.
- Schedule: the English label before a period reads “from” instead of “of”.

## v0.69.3 (2026-11-24)
- **Direct mode survives a server restart without a browser restart.** After the service restarted it no longer knew
  when a device had last fetched the TV page and reported “never” – the device then treated that as *page does not
  load*, restarted its browser (a short black screen) and, after three restarts within 10 minutes (updates, flaky
  network), switched to stream mode for an hour. Until the first fetch after a start the server now counts from its
  own start time, so a page that really does not load is still detected after 90 seconds. Server-side only; existing
  player images benefit without an update.

## v0.69.2 (2026-11-24)
- **Docker: port 8890 is part of the standard command.** Since 0.69 devices without a graphics unit start in direct
  mode and fetch the TV page through port 8890 (also browser devices and the link shown by the setup assistant). The
  `docker run` line in README and INSTALL, `compose.yaml` and the QNAP/Synology files now publish `-p 8890:8890`;
  before it was optional and following the guide left Pi and browser devices without a connection.

## v0.69.1 (2026-11-22)
- **Direct mode is no longer marked experimental:** tested on a real Raspberry Pi 4 (Wi-Fi), also via Tailscale, without
  stutter. The option under *Display* now reads “direct: the device shows the page itself”; the Raspberry Pi note in
  *Add device* names what is tested (Pi 4) and what is not yet (Pi 5, Pi 3, Zero 2 W).
- PLAYER and HARDWARE docs updated.

## v0.69.0 (2026-11-22)
- **Works without a graphics card – now said and built that way:** if the server finds no usable graphics (no
  hardware encoder passes its test), **new devices start in direct mode** (Pi 4/5, PC; Pi 3/Zero 2 W stay on the
  stream). Existing devices keep their mode.
- **Setup assistant:** without graphics, the path *Browser of the TV* creates a browser device and shows the address
  of the TV page (direct mode) instead of the video stream address.
- **Notes where stream mode costs CPU:** next to *Display* in the device settings (when stream is chosen or the device
  is a Pi 3), in the channel's *Video stream* tab, in the overview tip and in the performance test, each pointing to
  direct mode.
- **Installation:** `proxmox/ct.sh` no longer stops without a GPU (it used to exit with `SIGNAGECAST_YES`) and only
  passes `/dev/dri/renderD128` through if it exists; `installieren.sh` no longer claims the stream cannot be encoded.
- Device setting *Display*: “stream from the server” without “(default)”, since the default now depends on the server.
- README, HARDWARE (new section *Without a graphics card* with a measurement), INSTALL, PLAYER and MANUAL updated.

## v0.68.0 (2026-11-20)
- **One term per thing** (UI rules, stage 3, see [docs/GLOSSARY.md](docs/GLOSSARY.md)), German and English:
  - **Device** instead of “player” in the admin page, messages and notifications (*Add device*, *Pair devices*,
    *Approve device*; the command that restarts the player software is now *Restart playback*). *Player image* stays.
  - **Live video** instead of “stream” wherever YouTube cams are meant (*Live video search*, *minutes per live video*,
    *Add live video*, live video list in backups). “Stream” alone only names the output of a channel (*Restart stream*,
    *stream mode*).
  - Topics are called topics everywhere in the UI; IDs in code, API and MCP (`player`, `streams`, `kategorie`) stay.
- **Tour** (TOUR.md / TOUR.de.md) taken again with 0.68 in both languages: channels and devices as tables with detail
  tabs, layout overview, settings tiles, *Accounts & access*, the emergency button and live videos.
- README, MANUAL, PLAYER, REMOTE and MCP docs use the new button names.

## v0.67.0 (2026-11-20)
- **Layouts, galleries, clips and data sources follow the same frame** (UI rules, stage 2b):
  - **Layouts** keep their preview tiles, now with search, state, where used and last change, and *+ New layout* at
    the top right. An open layout has the tabs *Overview* (preview, usage by channel/schedule/carousel, copy, export,
    versions), *Designer* (opens first, as before) and *History*; *Delete* moved from the ⋯ menu to the bottom.
  - **Galleries** are a table (pictures, size, linked folder, layouts using them); an open gallery has *Overview*
    (incl. rename), *Pictures & pages* (upload, linked folder, pictures) and *History*; *Delete gallery* at the bottom.
    The size limit for all galleries is under *Advanced*.
  - **Clips** are a table (schedule, channels, last fetch); an open clip has *Overview* with *Show now*, *Settings* and
    *History*; each clip is saved on its own.
  - **Data sources** show the last change in the list; the panel on the right has *History* and *Delete* (with where
    the source is used) at the bottom instead of inside the form.
- Single pictures/videos and radio stations stay list entries; deleting them now names where they are used.
- The log also assigns entries to galleries, clips and data sources (history per thing).
- UI rules, section 8: two more agreed interpretations (preview tiles for layouts; small things without detail page).

## v0.66.0 (2026-11-20)
- **Channels and devices follow the same frame** (UI rules, section 2): a table with state in plain words, where it is
  used and the last change, with a search field and *+ New* at the top right. *Open* shows tabs from **Overview** to
  **History**; *Delete*/*Remove* is always at the bottom and says where the thing is still used.
- **Channel:** new *Overview* tab with state, current live video, sound, devices (online/offline in words) and quick
  actions (*Reload TV page*, *Restart stream*, fresh picture) for this channel only. *On/off via Home Assistant* moved
  into *Display & schedule*, so a channel has four topic tabs; the channel ID is under *Advanced*.
- **Device:** tabs *Overview* (status, picture, commands), *Remote management*, *Settings* (incl. Wi-Fi and new
  image) and *History*. The open tab survives the automatic refresh.
- **History per thing:** the log now records which channels, devices and layouts an entry concerns (admin changes,
  device commands, panel actions, emergency screen, picture check). `GET /api/protokoll?ding=kanal:<id>` returns the
  history of one thing; entries before 0.66 have no assignment.
- **Player images** for new devices can now be downloaded again under Settings → System → Updates; the to-do entry
  “player image outdated” leads there.

## v0.65.0 (2026-11-20)
- **Admin page reorganised after fixed UI rules** ([docs/UI-RULES.md](docs/UI-RULES.md), German
  [UI-RULES.de.md](docs/UI-RULES.de.md)): the menu now lists things – Overview · Channels · Devices · Layouts · Data
  sources · **Media** (pictures & videos, galleries, clips) · **Live videos** (collection, topics) · **Radio stations** –
  and **Settings** stand apart at the right end.
- **Settings as tiles:** one tile per topic with icon, one sentence and its state in plain words (e.g. “connected”,
  “2 accesses”, “update ready”). **System** (health, updates, backup, log) is one tile with four tabs.
- **New tile Accounts & access:** admin login, accesses of the announcement panel, AI assistant computers and the
  webhook key in one place; keys for other services stay with their connection and are linked from there.
- **⚠ Emergency is its own button** next to 📢 Announcement in the header and turns red while an emergency screen is shown.
- Live video automation moved to Settings → Live videos; the search state and *Search now* sit above the collection,
  what each channel plays is on the overview. Clips moved to Media.
- All old addresses (`#live`, `#suche`, `#video` …) redirect; page addresses are unchanged otherwise.
- New: [docs/GLOSSARY.md](docs/GLOSSARY.md) (one term per thing, German and English), [CONTRIBUTING.md](CONTRIBUTING.md)
  and a pull request template that asks where a feature belongs according to the UI rules.
- The tour still shows the menu of 0.58; new pictures follow.

## v0.64.1 (2026-11-20)
- **YouTube API: the daily unit count survives restarts and updates** – it is kept in `api-verbrauch.json` (per Pacific
  day). Before, it started again at 0 after every restart although Google kept counting, so *used today* and the cost
  question before *Search now* were wrong. When Google reports the daily quota used up, the display now shows 0 left.
- Consumption unchanged (CT 104, paired): stream 100.2 % / 882 MB, 25 fps, 0 lost; direct 77.0 % / 565 MB, 60 fps.

## v0.64.0 (2026-11-20)
- **YouTube requests made transparent:** Live videos → Automation has a new table *What was asked at YouTube* – every
  search with its **search term**, topic, hit count and the streams it found new, every check (which streams, how many
  live), every channel lookup and key test, with trigger (nightly, by hand, AI assistant, check), way (API or page),
  units and errors in plain words; newest first, the last 300, never the key. System → Log gets one entry per search
  listing all search terms and the result.
- **Search with an API key protected:** only one search at a time (several clicks no longer start several searches);
  before a manual search the admin shows the cost (≈ 100 units per term) and what is left today and asks; terms that
  no longer fit into the daily quota are skipped and logged. *Too many requests in a short time* now pauses for
  15 minutes only, *daily quota used up* until midnight Pacific time – both shown with the time in the Live videos
  overview and under Automation. Seen in practice: ten clicks on *Search now* used up the whole day's quota.
- The YouTube API ran with a real key on the author's instance (key test and searches worked); the “not yet tested”
  notes are removed. The live checks via the API had not run yet because the quota was used up – they are covered by tests.
- **Live demo on GitHub Pages:** <https://thefrozn.github.io/signagecast/> – the real TV page in direct mode without a
  server: templates *Living room*, *Practice*, *Snack bar* and *Hotel*, time of day (real sun position or fixed),
  German/English. Weather, Home Assistant values, calendar and data sources come from fixed sample data; time and sun
  position are real. The video window shows the CC0 picture sets – no YouTube, radio, cameras or external requests, no
  cookies, no tracking, no external fonts or scripts (Content-Security-Policy). A slim bar says “Demo with sample
  data” and links to the repository and the screenshot tour.
- Built by `werkzeug/demo_bauen.py` from the current code (templates, element values, TV page) and published by the
  new workflow *Live-Demo* on every release tag; a test makes sure the demo knows every field the data service sends.
  The real TV page is unchanged. README: link next to the quick start.
- **Consumption unchanged** (CT 104, Imbiss test layout, paired; the TV page itself is unchanged): stream mode
  99.5 % / 876 MB and 96.6 % / 882 MB (0.63: 94.8–100.2 % / 859–880 MB), 25 fps, 0 lost; direct mode 71.8 % / 595 MB and
  75.5 % / 586 MB (0.63: 72.0–77.8 % / 566–576 MB, 0.61: 579–590 MB), about 60 fps, no frame over 50 ms.

## v0.63.0 (2026-11-19)
- **YouTube in stream mode – note and switch per channel:** in stream mode the server records the YouTube picture and
  passes it on. The channel's *Live video* tab now says so (fine for private use, for business or public use prefer
  direct mode; can be hidden like the other notes) and has a switch *Show YouTube in stream mode too* – **on by
  default, so nothing changes for existing installations**. Off: the render chain (it now loads the page with
  `kette=1`) shows own media only and leaves out YouTube clips; TVs and players in direct mode and HDMI on the server
  keep YouTube.
- **Optional YouTube Data API v3 – not yet tested with a real key** (tested with simulated answers and a real call
  with an invalid key; feedback welcome): with your own free key (Live videos → Automation → *YouTube API*, with a *Test*
  button) the nightly search uses `search.list` (only live, embeddable streams) and the live checks `videos.list`
  (50 videos per request) instead of reading YouTube pages. The page shows the units used today (search ≈ 100 per term,
  10,000 free per day) and the last API error in plain words; when the daily quota is used up, SignageCast asks
  YouTube nothing until midnight Pacific time. The key is masked (••••), kept when restoring a backup without secrets
  and left out of such backups. The API does not report the offered resolution: the last known value is kept,
  otherwise the guard judges the picture while playing. **Without a key everything stays as before** – a note (can be
  hidden) says that pages are read then.
- `release.sh` also shellchecks `deinstallieren.sh` and `startpasswort.sh`.
- **Consumption unchanged** (CT 104, Imbiss test layout, 4 paired runs each, 0.62 measured again in between):
  stream mode 94.8–100.2 % (mean 97.7) / 859–880 MB vs 0.62 93.5–100.7 % (97.5) / 848–876 MB; direct mode
  72.0–77.8 % (75.7) / 566–576 MB vs 0.62 72.9–75.7 % (74.3) / 551–574 MB – within the usual spread; 25 fps, 0 lost,
  60 fps, no frame over 50 ms.

## v0.62.0 (2026-11-19)
- **Random initial password everywhere:** Proxmox containers (`ct.sh`) and Debian containers now also get a random
  14-character password for `tvadmin` instead of `tvadmin` (without look-alike characters). It is shown at the end and
  stays readable for root in `/root/signagecast-startpasswort` (Proxmox host: `pct exec <ID> -- cat …`) until you set
  your own – then `signagecast-startpasswort.path` deletes the file by itself. `SC_PASSWORT=…` sets your own right
  away (`ct.sh` passes it via a file, not the command line). Existing installations are not touched.
- **Uninstall:** new `werkzeug/deinstallieren.sh` for Debian, the installation ISO and inside containers – removes
  services and program, keeps settings and data unless `--alles`, always writes a backup to `/root` first, never locks
  you out on the ISO (keeps the login user `tvadmin`). `docs/INSTALL.md` has the uninstall steps for Debian, Proxmox VE,
  Docker/Podman, QNAP, Synology, Windows (Docker Desktop and WSL) and Raspberry Pi players.
- **Docs:** password reset for every way of installation; complete list of what the installation changes on the system
  (packages, users, folders, systemd units, ports – checked against `installieren.sh` by a test); list of tested
  devices in `docs/HARDWARE.md` (AMD Vega now confirmed); quick start: Docker without `/dev/dri` is enough to try it;
  severe weather warnings are Germany only (DWD), weather itself is worldwide (MET Norway). NAS/Windows guides: the
  password is changed under *Settings → Access* (was wrongly *System → Access*).
- **Consumption unchanged** (CT 104, Imbiss test layout, paired): stream mode 98.5 % / 851 MB and 100.7 % / 848 MB
  CPU/RAM of the chain (0.61: 98.7–99.2 % / 875–885 MB), 25 fps, 0 lost; direct mode 72.9 % / 567 MB and
  74.9 % / 551 MB (0.61: 72.4–73.0 % / 579–590 MB), 60 fps, no frame over 50 ms. Nothing in the TV chain changed.

## v0.61.0 (2026-11-19)
- **YouTube only for private use – said clearly:** YouTube's terms allow private, non-commercial use only. The Live
  videos overview, the channel setting *Video window shows* and the README ([YouTube and commercial use](docs/LEGAL.md#youtube-and-commercial-use))
  now say so, including the GEMA note for sound and the hint to prefer direct mode over stream mode for YouTube.
- **Music in public needs a licence – general note:** Content → Radio, Live videos, the channel's sound setting and the
  README say that sound in public or business places (radio, original sound, clips, own videos) is a public performance
  and almost everywhere needs a licence from the music rights organisation (GEMA, AKM, SUISA, PRS/PPL, ASCAP/BMI/SESAC/GMR,
  SACEM, SIAE …); at home it does not apply. Both notes can be hidden with *Got it, hide* (stored for all devices;
  Settings → General → *Show hidden legal notes again*).
- **Video window: “What to show”** – new option on the video element: *as set for the channel* (default, unchanged) or
  *own media only (no YouTube)*. The business templates (practice, company, hotel, gym/club) use *own media only*;
  layouts you already have stay as they are. Without own media the window shows a calm picture instead of
  “No live stream right now”. Layout format: `herkunft: "kanal" | "medien"`.
- **Consumption unchanged** (CT 104, Imbiss test layout, paired with 0.60 under the same conditions): stream mode
  98.7 % / 885 MB and 99.2 % / 875 MB CPU/RAM of the chain (0.60: 95.3 % / 847 MB), 25 fps, 0 lost; direct mode
  73.0 % / 590 MB and 72.4 % / 579 MB (0.60: 75.1 % / 570 MB), 60 fps, no frame over 50 ms.

## v0.60.0 (2026-11-19)
- **MCP interface for AI assistants – everything a person does with content** (27 new tools, 58 in all):
  - **Readability notes:** `preview` returns, next to the picture, a note per element when the main text is under 18 px
    (1080p) or any text under 12 px, the contrast is below 3:1, the content does not fit, an element is completely
    covered or there is more than one live video. Measured on the rendered page in the same run as the picture (no
    second render); the layout editor uses the same rules from now on (`www/hinweise.js`). `save_layout` reports
    covering and live videos right away.
  - **Templates:** `list_templates`, `create_layout_from_template` – the 16 ready layouts for places as a start.
  - **Data sources complete:** `add_source` from an address (JSON, text, RSS, picture, iCal, camera; tested first),
    `update_source` (name, address, interval, pause), `delete_source` (asks when layouts use it), `fetch_source_now`;
    `list_sources` now shows state, last value and the layouts using a source.
  - **Files:** `upload_file` – PDF for the PDF element, picture or video for the video window, picture/PDF into a
    gallery folder, JSON/text/RSS/iCal/CSV file as data source (CSV columns recognised); from an http(s) address or
    Base64, in pieces like the admin.
  - **Gallery:** `list_gallery`, `create_gallery_folder`, `delete_gallery_folder`, `delete_gallery_items`.
  - **Live videos:** `list_topics`, `save_topic`, `delete_topic`, `set_tv_topics` (topics with search terms and title
    words, on/off overall and per TV); `get_video_settings`, `update_video_settings`, `run_stream_search_now`
    (rotation and automatic stream search).
  - **Clips and radio:** `list_clips`, `save_clip`, `delete_clip`, `play_clip_now`; `list_radio`, `search_radio`,
    `add_radio_station`, `remove_radio_station`, `set_tv_sound`.
  - Computers with *only read* see the new reading tools only. Still deliberately not possible: the emergency screen,
    updates, backups, player commands, storage locations with credentials, secrets.
- `run_stream_search_now` starts the search in the background (it can take longer than an MCP answer may wait).
- Consumption unchanged (TV page only loads the small measuring script, which runs only on request): stream 98.1 % ·
  1109 MB and 98.4 % · 1107 MB, 25 fps without losses; direct 73.1 % · 446 MB and 74.4 % · 474 MB, 60 fps without
  stutter (0.59: 95.8–99.4 % · 1133–1164 MB, 71.7–76.6 % · 447–471 MB; test container, 4 cores, snack-bar template).
  The preview with notes takes one headless run as before (screenshot and DOM together).

## v0.59.0 (2026-11-18)
- **Layout editor – properties in tabs:**
  - The panel on the right has the tabs **Element** and **Layout**. *Layout* holds background, picture area, colour
    scheme, cards, accent colour and font – no longer in the collapsed *Background & colours* section above the
    canvas. Clicking an empty spot of the canvas shows it.
  - An element's settings are grouped into **Content**, **Look** and **When** (period and condition, ● when set);
    the chosen tab stays open for the next element.
  - **ⓘ** next to a field opens a one-sentence help (German and English).
- **Zoom** for the canvas: *Fit*, 50–200 % (100 % = real size of a 1080p TV), Ctrl+mouse wheel around the pointer.
- Fix: elements on the canvas no longer paint over the fixed header when the page is scrolled.
- Consumption: only the admin page changed, the TV chain is byte-identical to 0.58. Stream 95.8–99.4 % · 1133–1164 MB,
  25 fps without losses; direct 71.7–76.6 % · 447–471 MB, 60 fps without stutter (three runs). 0.58 measured right
  before under the same conditions: 88.5 % · 1176 MB, direct 66.5 % · 562 MB; at its release 98.2 % · 900 MB and
  72.1 % · 609 MB – the spread comes from the test container, not the code (test container, 4 cores, snack-bar
  template).

## v0.58.0 (2026-11-18)
- **Layout editor easier to use:**
  - **Elements bar** instead of the drop-down list: all elements with symbols, grouped (*Time & weather*, *Text &
    picture*, *Video & media*, *Data*, *Home Assistant*). Click = placed on a free spot (no longer always top left),
    or drag it onto the canvas.
  - **Several elements at once:** Shift+click or drag a frame on an empty part of the canvas (also Shift+click in
    *Layers*); move them together with the mouse or arrow keys, *Align* (left, centre, right, top, middle, bottom),
    *Distribute evenly*, *Duplicate*, *Remove*.
  - **Redo** (button and Ctrl+Y / Ctrl+Shift+Z) next to undo; shortcuts Ctrl+D duplicate, Ctrl+C / Ctrl+V copy and
    paste (also between layouts), Ctrl+A, Del, Esc – not while typing in a field.
  - **Notes (⚠)** on the element and in a list: text too small to read from about 3 m, low contrast, content does
    not fit, completely covered, more than one live video. Measured in the live preview (real font sizes and colours of
    the TV page); they never block saving.
- The TV page marks each element with its id (`data-id`), so the preview can assign the notes.
- **Larger weather forecast:** the element now uses its height and width better (e.g. maximum 25 px instead of 17 px
  in a 5-field-high card) and shrinks the text step by step only if it would not fit – in the templates *Standard*,
  *Info without video* and *Practice – info* it was hard to read from a distance.
- Consumption unchanged (admin page and one attribute on the TV page): stream 98.2 % · 900 MB, 25 fps without losses;
  direct 72.1 % · 609 MB, 60 fps without stutter (0.57: 100.5 % · 871 MB, 72.6 % · 578 MB; test container, 4 cores,
  snack-bar template).

## v0.57.0 (2026-11-18)
- **Data sources reorganised** – the second part of the admin-page restructuring (after “Live videos” in 0.56):
  - **List** with one row per source: type, where it comes from, interval, **used in** which layouts (or *in no
    layout*), the **last value** (`value = 151`, “50 entries · first headline”, “12 events · 2026-12-24 …”) and a
    light – *up to date · 3 min ago*, *waiting for the first fetch* or the error in plain words. Switch to pause
    fetching, ⋯ for *Fetch now* and *Delete* (names the layouts that would lose their values).
  - **Panel on the right** with state, last/next fetch, *Used in*, *View values* (tap a value: path for an element,
    `{id:path}` for free text) and the settings.
  - **Assistant** for new sources: *What?* (tiles: news/feed, value from the web, calendar, table, picture, camera,
    text – or an example) → *Where from?* (address, file or storage location, interval) → *Values* (test, tap a value).
    Identifier, type, method, headers and POST body are under *Advanced*; *Import from a curl command* is in the ⋯ menu.
- `/api/quellen/status` also returns a short form of the last value (`kurz`): first number, otherwise first text;
  count and first entry for feeds, events and table rows.
- Consumption unchanged (only the admin page changed): stream 100.5 % · 871 MB, 25 fps without losses; direct
  72.6 % · 578 MB, 60 fps without stutter (0.56: 98.0 % · 887 MB, 75.9 % · 585 MB; test container, 4 cores, snack-bar
  template).

## v0.56.0 (2026-11-17)
- **“Live videos” instead of “Videos & radio”** – the live-stream pages are reorganised so they can be used without
  studying them first:
  - **Overview** (new): how many streams are in the rotation, ready or dark on site, what each channel plays, problems
    with a *Show* button, the automatic search with *Search now*.
  - **Collection** (was *Streams*): one slim row per stream with its state in plain words (“dark on site · light in
    5:05 h”, “paused after failures”, “blocked – failed too often”), a switch and a ⋯ menu; filter buttons (*Playing*,
    *Ready*, *Dark on site*, *Problems*, *Off*, *Newly found*). A click opens a **panel on the right** with name,
    topic, location (with *Search place …*), *Show now*, keeping a found stream, technical data under *Technical* and
    removing. “Strikes” are now *failures*, “protected” is *Don't count failures*, “reject” is *Never suggest again*.
  - **Topics** (was *Categories*): a list with a switch per topic; a click opens its settings in the panel, with a
    hint how many existing streams the title words match. The shared animal search terms moved here
    (*Search for animals …*), so search terms are only in one place.
  - **Automation** (was *Stream search* + *Rules*): playback and search on one page; blocked words and the location
    table (one row per place, 📍 to search coordinates, a test field for a title) under *Advanced*.
  - **Clips** moved here; **Radio** is now under *Content*. Old addresses (`#suche`, `#video`) lead to *Automation*.
- “Category” is called “topic” everywhere in the admin page and messages.
- Consumption unchanged (only the admin page changed): stream 98.0 % · 887 MB, direct 75.9 % · 585 MB (0.55: 97.0 % ·
  893 MB, 74.4 % · 597 MB; test container, 4 cores, snack-bar template).

## v0.55.0 (2026-11-17)
- **Live preview in the layout editor:** the canvas now shows the real TV page, scaled down – background pictures and
  motion, see-through cards, fonts, lists, weather and values – and updates with every change, before saving. Live
  videos show as placeholders. *View* switches between *Live preview* and *Sketch* (the previous boxes; phones keep the
  list). *Time of day* previews morning, day, evening or night. The draft lives only in the server's memory (30 min)
  and is never shown on a TV. Works in Cockpit (external channels) and in the Docker admin (`/tvseite/`, only after
  login, read-only, without admin rights – the same data a TV sees).
- **Guides while moving or resizing:** lines appear where edges or centres line up with other elements or the middle
  of the screen.
- **Safe area:** optional frame for the edge some TVs cut off (overscan).
- Long labels in the element settings (e.g. the logo upload) wrap instead of widening the page.
- **Consumption** (test container, 4 cores, snack-bar template with moving photos, 0.54.1 and 0.55 alternately, two runs
  each): stream 95.7 → 97.0 % · 892 → 893 MB, direct 74.7 → 74.4 % · 604 → 597 MB – within the noise; 25 fps without
  lost frames, 60 fps without stutter. The preview itself only costs the browser with the editor open (about as much
  as direct mode for that layout); *Sketch* switches it off.

## v0.54.1 (2026-11-17)
- **Fix: changing a password in Cockpit** (Accounts → Set password) reported
  `/var/cache/cracklib/cracklib_dict.pwd: No such file or directory … error loading dictionary` and called every
  password weak. The dictionary package `cracklib-runtime` is only “recommended” by Debian and was skipped by the
  installer; it is now installed (also on update). Workaround on older versions: “Set weak password” is safe if the
  password is actually long, or `apt install cracklib-runtime`.

## v0.54.0 (2026-11-17)
- **Templates with pictures:** the seven templates from 0.53 now have real backgrounds instead of plain colour.
  *Snack bar* shows food photos (burger, kebab plate, grill) as a slow slideshow beside the menu; *Gym* shows sports
  pictures, *Hospital* calm bright architecture; *Shopping centre*, *Practice – info*, *Hotel* and *Canteen* use the
  city, sky, mountain and nature pictures by time of day. Contents stay the same.
- **New option “Move pictures slowly”** (layout editor → background): a gentle zoom (Ken Burns effect), in a
  slideshow once in per picture and once out, with a soft cross-fade on change. Works for picture sets, own pictures,
  weather pictures and gallery backgrounds. Done with a CSS transform (no blur, no redraw of the page contents).
  **Costs CPU:** pictures and motion are more expensive than a plain colour – see *Consumption* below. Templates with
  pictures can be switched to a colour or a still picture in the layout editor at any time.
- **New picture sets** *Food*, *Sport* and *Architecture* (4 pictures each, CC0 from Wikimedia Commons, sources in
  `www/bilder/stile/QUELLEN.md`). *Mixed* still only rotates the landscapes.
- **See-through cards** (layout editor → *Cards*: white, see-through light, see-through dark): the picture shimmers
  through lists, weather and texts. Deliberately without blur, which would cost CPU on every frame.
- Slideshow of a picture set now in **seconds** (10 s – 2 h) instead of minutes; older layouts keep their value.
- *Practice – info* now has a ticker (holidays, flu jabs, prescriptions).
- **Docs:** new [Templates](docs/TEMPLATES.md) page (German: [Vorlagen](docs/TEMPLATES.de.md)) with one page per
  template, an animation recorded from the real TV stream and its elements explained; “Screenshot tour” is now “Tour”.
  Docs pictures are no longer part of the release package (11.6 MB instead of 26.8 MB).
- **Consumption** (test container, 4 cores, Full HD, 100 % = one core; measured in pairs on the same evening).
  Stream = server chain (Chromium + ffmpeg, 25 fps, no lost frames); direct = browser on the player alone (software
  rendering on x86, comparison only – a Pi uses its GPU; 60 fps, no frame over 50 ms):

  | Template | Stream CPU · RAM | Direct CPU · RAM |
  |---|---|---|
  | Snack bar, plain colour (as in 0.53) | 60 % · 805 MB | 27 % · 502 MB |
  | Snack bar, food photos | 95 % · 873 MB | 62 % · 567 MB |
  | Snack bar, food photos moving | 96 % · 919 MB | 74 % · 575 MB |
  | Hospital, pictures | 83 % · 901 MB | 47 % · 571 MB |
  | Hospital, pictures moving (full screen) | 115 % · 928 MB | 91 % · 594 MB |

  For comparison: a template with a live video costs about 129 % in the stream.

## v0.53.0 (2026-11-16)
- **Templates for typical places**, in German and English: *Snack bar – menu board*, *Shopping centre – info*,
  *Practice – info (opening hours)*, *Hospital – lobby*, *Hotel / guest house – lobby*, *Gym / sports club* and
  *Canteen – weekly menu*. Pictures of all of them: [docs/TEMPLATES.md](docs/TEMPLATES.md). The existing templates now
  have English names and texts too.
- **New element “List”** (menu, opening hours, directory): text on the left, small extra line below, value on the right,
  optional icon and highlight, up to 20 rows in 1–3 columns, dotted line to the value. The font fits itself to the
  element and shrinks instead of cutting off a name. Rows can also come from a data source, e.g. a CSV file with the
  columns `text`, `info`, `wert`.

## v0.52.0 (2026-11-16)
- **Installation ISO for a computer of its own** (“bare metal”): `signagecast-server-vX.Y.Z.iso` in every release.
  It is the official Debian 13 netinst with preset answers – write it to a USB stick, choose German or English, set
  the password for `tvadmin`, confirm erasing the disk; SignageCast installs itself on the first start. UEFI only,
  Secure Boot works, no SSH server, security updates automatic.
- **Picture via HDMI on the server itself:** the installer asks “Show the picture on this computer via HDMI too?”.
  The computer then shows a channel like a player in direct mode (Chromium in cage). Switch it on or off later under
  *Displays → + New device → This computer via HDMI*; on other Debian installations with `SC_HDMI=1 sh installieren.sh`.
  Until the setup assistant is finished the screen shows the console with the admin address.
  Tested in a virtual machine (UEFI, Secure Boot); **not yet tested on a real mini PC** (hardware decoding, HDMI sound).

## v0.51.0 (2026-11-15)
- **Offline copy for players in direct mode** (Raspberry Pi and PC player): if the server or the network fails, the
  player keeps showing its last layout with the last values of all data sources – for as long as it takes, and also
  after a cold start without any connection. Live streams, cameras and radio are replaced by own media or a calm local
  picture (the player now triggers that switch itself); a crossed-out globe at the top right shows the state. When
  the server is back, changes arrive within a minute without a restart.
  **Needs a new image (0.51):** the copy lives on its own partition `SCCACHE`; players with older images work as before
  and say so on their card. **Announcements and the emergency screen do not work offline**; schedules (layout by time,
  screen off) stand still at the last state.
  **Tested on the PC player** (server stopped for 22 hours, cold start without network, reconnect). **Not yet tested
  on a real Raspberry Pi** – the Pi could not be emulated; only the image, its partitions and the agent were checked.
- *Displays → + New device → Advanced → Offline copy at most (MB)* (default 512, 0 = off). The device card shows how
  much is used, whether the copy is complete and whether the player is showing it right now. If space runs out, own
  media are dropped first, the page never.
- Player agent 2.0: local service on `127.0.0.1:8891`, signed file list with SHA-256 per file (`/player/offline`), last
  server state and time kept for a cold start; the clock of a Pi without network continues from the last noted time
  and is corrected after reconnecting. The setup hotspot runs in the background while the copy is shown.
- Docs: [PLAYER.md](docs/PLAYER.md#offline-copy-since-051), HOW-IT-WORKS.md, REMOTE.md.

## v0.50.0 (2026-11-14)
- **Channels as a list:** *Displays → Channels* now lists every channel with its layout, state (running or off),
  schedule/carousel/HA, the devices showing it (online/offline) and its address. *Edit* opens one channel with tabs
  **Display & schedule**, **Live video**, **Sound**, **On/off (HA)** and **Video stream** instead of one long form for all
  TVs. **Saved per channel** – a mistake in one channel no longer blocks the others; the open tab stays after saving.
  *Add channel* opens the new channel straight away; *Remove channel* asks and saves at once.
- Clicking *Channels* again (or leaving a channel) asks first if there are unsaved changes.
- **Media library:** *Media* and *Gallery* are one menu item with two tabs (*Media for the video window*, *Galleries
  for layouts*) and a link to the storage locations; the addresses `#medien` and `#galerie` stay.

## v0.49.0 (2026-11-14)
- **Admin menu reordered** so that every topic has exactly one place and the order follows the work:
  Overview · **Displays** (Channels, Devices, Remote sites, *+ New device*) · Content (Layouts, Data sources, Media,
  Gallery, Clips) · **Videos & radio** (Streams, Categories, Stream search, Rules, Radio) · Settings (General, Home
  Assistant, Storage locations, AI assistants, Notifications, Announcement panel, Access in Docker) · System
  (**Health**, Updates, Backup, Log). Remote sites moved from Settings to Displays, Radio from Content to Videos & radio,
  *Rotation & quality* is now *Rules*, *Performance* and *Storage* are one page *Health* (with switching off the
  stream without viewers).
- **Channels:** what a TV shows (layout, schedule, live video, sound, its own address) is now called a **channel**, the
  hardware at the TV a **device** – in the admin, the panel, notifications and the docs. Where the real TV is meant
  (HDMI-CEC, switching via Home Assistant, the TV's browser) it stays “TV”. API and MCP names do not change.
- **📢 Announcement button** at the top right on every page: send an announcement (text, channels, display time, read
  aloud) or a ticker, trigger and end the emergency screen – right from the admin. Voice, templates, panel accounts
  and the webhook stay under *Settings → Announcement panel*.
- Old page addresses (`#leistung`, `#speicher`, …) and remembered pages lead to the new place; all hints and the
  docs use the new names. A test checks that every page in the menu has a name in both languages.

## v0.48.1 (2026-11-14)
- **Correct menu paths in hints and docs:** several texts pointed to places that no longer exist – the initial
  password hint (*Settings → Access*, not *System → Access*), the voice hint of the announcement panel (*Content →
  Announcements*), the encoding hint and notifications (*System → Performance*), direct mode on a Pi (the device's
  card → *Display*), and a few spots in INSTALL, MANUAL, PLAYER, REMOTE and the tour. No change in function.

## v0.48.0 (2026-11-12)
- **Storage locations:** new page *Settings → Storage locations* – enter a folder on a NAS or in a cloud once and use
  it everywhere: **WebDAV** (Nextcloud, ownCloud, many NAS), **SMB** (Windows shares, NAS; SMB3 only) or a **folder on
  the server** (below `/mnt`, `/media`, `/srv` or `/speicherorte`, e.g. a NAS mounted on the Proxmox host and passed
  read-only into the container, or a Docker volume). Read-only by default; *Test connection* per location; passwords
  stay in `speicherorte.json` (mode 600), never in settings, backups, the log or answers to the admin.
- **“From storage location” in every file dialog:** a shared picker (browse folders, only matching files shown) next
  to every file field. Gallery pictures, media and backups are fetched by the server directly (nothing travels twice
  through the network); small files (CSV, playlists, layouts, pictures, PDFs up to 25 MB) go through the usual import.
- **Linked gallery folders:** a gallery folder can be linked to a folder of a storage location (optionally with
  subfolders). Every 5–1440 minutes new and changed pictures are taken, deleted ones removed (switchable), order by
  file name; pictures uploaded by hand stay. If the location is unreachable everything stays as it is and *To do*
  says so.
- **Data sources from a storage location:** iCal/CSV/JSON/RSS/text files are read again on every fetch – e.g. a waste
  calendar that someone keeps up to date on the NAS.
- **Backup copy to a storage location (experimental):** the automatic backup can also go to a location with write
  permission; the last *n* automatic backups are kept there too. A backup can be restored straight from a location.
- Memory: the service needs about 2 MB more; libsmbclient (about 13 MB) is only loaded once an SMB location is used.
  New package `python3-smbc` (installed with the update; Docker image includes it).

## v0.47.0 (2026-11-12)
- **Outdated player image is pointed out:** if the downloaded Pi or PC image is older than SignageCast itself, *To do*
  shows a warning and *TVs → Set up* marks it as outdated with a highlighted *Download again* button. Images built
  from an old base miss later fixes – e.g. a Pi from a 0.42.0 base did not join Wi-Fi on its own at first start (fixed
  in 0.42.1) until it got the new agent over a cable. The warning can be hidden and comes back with the next version.

## v0.46.0 (2026-11-11)
- **Players split into two tabs:** *TVs → Devices* is the everyday page – all Raspberry Pi, PC and browser players
  with status, screenshot, remote management and terminal, now at the top instead of below the setup. *TVs → Set up*
  holds everything for a new device: player and PC image, new player, pairing by code. After creating or pairing a
  device a button leads to *Devices*; a new browser device opens there directly (its link is in its card). Old
  bookmarks to `#player` open *Devices*. Nothing else changes.

## v0.45.1 (2026-11-11)
- **Admin in Cockpit looked off in places:** Cockpit's security policy blocks `style="…"` in HTML, so 28 fixed widths
  and other details were ignored – e.g. narrow address and text fields, no font preview in the font list, copy fields
  not monospaced, and a large picture in a data source test could run over the edge. They are CSS classes now (font
  preview set by script); a test keeps `style="…"` out of the admin.
- **Security (Docker/Podman):** the admin's content security policy no longer allows inline styles – as strict as
  Cockpit.

## v0.45.0 (2026-11-11)
- **Gallery:** new page *Content → Gallery* – folders with pictures (JPG, PNG, WebP, GIF) and PDFs, uploaded straight
  into SignageCast (drag and drop, choose files or a whole folder, from a phone via the file picker; no cloud service).
  Photos are scaled down to at most 3840 × 2160 on upload (rotation from the camera applied) and only this version is
  kept, plus a Full HD copy that TVs up to 1080p use (a decoded 4K picture needs about 30 MB in the browser); PDFs
  become one picture per page. Thumbnails, order by dragging, delete several at once. Limits: 50 MB per
  photo, 100 MB per PDF, 1000 files per folder, gallery limit 5 GB (adjustable).
- **Layout element *Gallery*** and the template **Galerie Vollbild**: seconds per picture, fit (border black or blurred
  picture) or fill, order as in the folder / by name / newest first / random, cross-fade or cut. Pictures change by the
  clock – all TVs show the same one; new pictures appear without saving the layout. A folder can also be the
  **background** of a layout (slideshow). Raspberry Pi and PC players in direct mode load the pictures once and keep
  them cached.
- **Storage guard:** a reserve of 2 GB or 10 % of the disk always stays free. Every upload (gallery, media, PDFs,
  pictures, data source files, restoring a backup) is refused *before* the transfer if it does not fit, and stopped
  if the disk fills during the transfer; the clip cache, player image download and automatic backups do not write
  into the reserve either. New page **System → Storage** with free space and what uses it. Low storage appears in the
  to-do list and as a notification (new event *Storage getting low or full*); at the reserve uploads are blocked,
  everything else keeps running. The overview now shows the free space of the data directory (Docker: the volume).
- The gallery pictures are not part of the backup (the folder names are) – the backup is built in memory.

## v0.44.0 (2026-11-11)
- **Quick start on Windows** (experimental, **not tested on real Windows yet** – feedback welcome): one PowerShell command sets up SignageCast with Docker Desktop – checks
  Docker, finds the PC's IP in the home network, starts the container (ports 19090, 8888 and 8890 for players) and
  shows the initial password. Running it again updates. Alternative with WSL (Debian, mirrored networking) in the new
  guide [docs/install/WINDOWS.md](docs/install/WINDOWS.md). Full HD with CPU encoding – Windows does not pass Quick Sync
  into Linux.
- **Setup wizard:** new step *How does the picture get onto the TV?* – TV browser (address as before, with a hint when
  the admin was opened as “localhost”), Raspberry Pi or PC (leads straight to *Players*). The last step points to
  remote sites, AI assistants and the announcement desk.
- **AI assistants (MCP):** new read-only tool `list_players` – online, last report, display mode wanted/actual,
  temperature, hints and the newest remote management entries. Commands and settings for players stay in the admin.
- Security: under WSL `install.sh` gives the admin user `tvadmin` a random password (like on a real computer) instead
  of the known container default – with mirrored networking Cockpit is reachable from the home network.

## v0.43.0 (2026-11-11)
- **Remote management on every player card:** a section lists everything sent to the player – buttons, changed
  settings (TV, display mode, rotation, output, volume, decoding, write protection), Wi-Fi changes and terminal
  sessions – with who sent it and three steps: *sent* → *picked up* (with how long it took) → *result* (done, applied,
  failed with the reason). Switching between stream and direct mode now shows “being applied …” until the player
  reports the new mode, or why it stays on the stream (no browser on the image, fallback, Pi 3). Not picked up after
  2 minutes → “is the player online?”. Last 20 entries per player, kept over a restart; while something is on its way
  the page asks every 3 s instead of 10 s. Works with every agent – no new image.
- **Last report** in the card title, counting live (green up to 30 s, yellow up to 60 s, then red/offline).
- README (en/de): section *Liability and warranty* / *Haftung und Gewährleistung*.

## v0.42.1 (2026-11-10)
- **Fix: Raspberry Pi players with Wi-Fi did not connect** – no network and no setup hotspot. Raspberry Pi OS keeps
  Wi-Fi switched off in NetworkManager until a region is set (normally done by Raspberry Pi Imager's OS customisation,
  which is greyed out for SignageCast images); the agent only lifted the rfkill block. Agent 1.9 switches Wi-Fi on
  before it sets up the networks and before the hotspot, and the Pi image has it switched on from the start.
- Images already written fix themselves: connect a LAN cable once, the Pi fetches agent 1.9 from SignageCast and Wi-Fi
  works from then on – no new image needed.

## v0.42.0 (2026-11-10)
- **Remote sites by login link – no OAuth client needed:** *Settings → Remote sites* → *Set up Tailscale* (SignageCast
  installs the official package itself, signing key pinned) → *Connect to Tailscale* (log in in a new window) →
  *Switch on*. A player at another site logs in by link on its first start: *Approve player* on its card while it is
  still at home, or a QR code on the TV at the other site. Removed players log themselves out of Tailscale.
- The suggested access rule is complete (players only reach SignageCast, your own devices everything) and can be
  copied with one click, with a link to the Tailscale rule editor. A player that logged in without the tag (rule
  missing) is flagged on its card.
- Agent 1.8: reports through the home network until it has joined, falls back to joining without tag, logs out when
  removed. The OAuth client and Headscale stay available as advanced options; Headscale also works with login links.

## v0.41.0 (2026-11-10)
- **Players at another site – through Tailscale or Headscale:** *Settings → Remote sites* (Tailscale with an OAuth
  client, or your own Headscale). When creating the image of a player, tick *At another site*: SignageCast creates a
  one-time key (single use, pre-approved, tagged, 7 days) and writes it into the image together with its own tailnet
  address. On its first start the player joins the tailnet, deletes the key and talks to SignageCast through the
  tunnel – display, commands and the terminal work as at home, no port is opened anywhere. *Remove* also deletes the
  player from the tailnet. The card shows the tailnet address and whether the connection is direct or through a relay.
- Pi and PC images contain Tailscale (official package, signing key pinned in the build); the agent (1.7) only starts
  it for players at another site, without logs to Tailscale, without DNS and routes from the tailnet, and keeps the
  login across restarts and write protection.
- The access data is kept only in `fernnetz.json` (mode 600) – masked in the admin, not in backups, not available to
  AI assistants. The page suggests an access rule so players may only reach SignageCast. Guide:
  [docs/REMOTE.md](docs/REMOTE.md).

## v0.40.1 (2026-11-09)
- **Downloads in Safari:** the file for Claude Desktop (`.mcpb`), backups, layout exports, older layout versions and the
  layout guide for AI assistants were created in the browser (`blob:`) – Safari does not save such files inside the
  Cockpit admin, nothing happened. They now come from SignageCast as real downloads, like the player image. The
  `.mcpb` stays in memory only until its first start, at most one hour; files from the browser (layout export, guide)
  only for one download within five minutes.

## v0.40.0 (2026-11-09)
- **Connect AI assistants with one click – in your home network:** Settings → *AI assistants* → *Connect a computer*.
  For **Claude Desktop** you get a file (`.mcpb`) – double-click, *Install*, done. It talks HTTPS and trusts only the
  certificate of your SignageCast; it holds a one-time code (valid one hour), no permanent key. For **Claude Code**,
  **Cursor** and **VS Code** you get a ready command or install link with the computer's own key (shown once).
- **Every computer can be removed again:** the list shows name, program, right (*change content* or *only read*) and
  when it was last used; *Remove* cuts the access off immediately. No computer connected = the interface is off.
  Connecting, the first start of Claude Desktop and removing are in the log; changes appear as “MCP *computer*”.
- The panel port (8890) now understands http and https on the same port (certificate created once, 10 years). MCP
  over HTTP (`/mcp`, Streamable HTTP with JSON answers) only with a key; wrong keys are slowed down and blocked after
  10 per minute; requests from web pages (header `Origin`) are refused. SSH stays as an alternative.
- Computers with the right *only read* see only the reading tools.

## v0.39.0 (2026-11-09)
- **MCP server – manage the content with Claude or another AI assistant:** `signagecast-mcp` speaks the Model Context
  Protocol over stdio; the assistant starts it via SSH (`ssh -T tvadmin@<IP> signagecast-mcp`) – no new port, no token,
  login with your SSH key. 30 tools: status, TVs and layouts, the layout format, create/replace/delete layouts (with
  versions and undo), a **preview picture** of any TV page or layout, put a layout on a TV (also schedule and carousel),
  ticker message, layout for a while, announcement, pictures and own media, streams, data sources (also from a curl
  command) and the change log. Deliberately not: updates, backups, players/terminal, Home Assistant connection,
  passwords and keys. Every change is in the log as “MCP *user*”. Guide: [docs/MCP.md](docs/MCP.md).
- Admin API: ticker message, layout for a while and announcement also without the panel (used by MCP, logged).
- TV page: `?layout=<id>` shows another layout for a preview only; `?vorschau=1` leaves out YouTube, radio and the
  long-polling so a headless browser takes the picture in about a second.

## v0.38.0 (2026-11-09)
- **When the internet is gone, the TVs stay calm:** SignageCast checks once a minute whether YouTube is reachable (one
  TCP connection, only while a TV shows live videos). If not (twice in a row), the video window shows your own media
  in a loop – or, without media, a calm picture matching the time of day – instead of black or an error. Clock,
  calendars, Home Assistant values and announcements carry on. Streams get no strikes during the outage; clips from
  the internet are skipped. When the internet is back, the live cams continue by themselves. Overview: new tile
  *Internet*; to-do entry while it is gone; notification (event *Internet not reachable*) – the all-clear names the
  period, because Telegram and e-mail usually cannot get through during the outage.
- **Picture check – a TV that only shows black or a frozen picture:** every 2 minutes SignageCast looks at a tiny
  grey copy (160 × 90) of what is being captured for each running TV – not at the stream, so it never keeps a stream
  alive. Black (three times in a row, unless the schedule wants black) or no change although the layout has a visible
  clock (three times in a row): first the TV page is reloaded, if it happens again the playback is restarted and you
  get a notification (event *TV failure*). The overview and the to-do list show it.
- **Change log:** System → *Log* shows who changed what and when – in the admin (Cockpit user), at the announcement
  panel, via webhook or by SignageCast itself (updates, picture check, internet outage). Only the kind and area are
  recorded, never values: no passwords, keys or announcement texts. The last 500 entries, part of the backup.
- **Layout versions:** before every change the old version of a layout is kept (the last 10 per layout), also when
  it is deleted. Layout → ⋯ → *Versions*: restore or download any version; *Deleted layouts* brings back a deleted
  one. Part of the backup.
- **Let an AI build a layout:** Layout → *Create with AI …* copies instructions with the complete layout format
  (generated from the code, also in [docs/LAYOUT-FORMAT.md](docs/LAYOUT-FORMAT.md)); paste them into ChatGPT, Claude or
  Gemini, describe your wish and apply the answer with *Paste text …*. Importing (file or text) is now forgiving:
  unknown elements and options are left out, invalid values fall back to the default, elements beyond the edge are
  fitted in, missing pictures and data sources are named – the admin lists every repair. Text around the JSON and
  ``` fences do no harm. Export and import of layouts with their pictures (since 0.13) stay as they are.
- **Announcement panel can do more** – three new rights per panel account (Content → Announcements):
  - **Ticker message** at the bottom of the chosen TVs, e.g. “Closed from 4 pm today”, for 15 minutes to 12 hours,
    optionally as warning (red); can be ended early.
  - **Switch layout for a while** (15 minutes to 12 hours), e.g. a presentation layout in the lobby; it takes
    precedence over schedule and carousel and switches back by itself (or with “switch back”).
  - **Switch TVs on and off** via Home Assistant (TVs with a switch entity), with their current state.
  The panel lists what is currently set. Every action is in the log (announcements without their text).
- Panel: logged-in panel sessions may make more requests per minute (they poll regularly and often share one
  address); login and webhook stay limited to 20 per minute.

## v0.37.0 (2026-11-09)
- **Edit categories and create your own:** new page Live videos → *Categories*. Each category has a name, a group
  (animals / more topics), up to 6 own YouTube search terms, words that must appear in the title and “ignore
  day/night”; you see how many streams it holds and on which TVs it is off, and switch it for all TVs or per TV. Own
  categories (e.g. lighthouses) get their own nightly search; deleting one moves its streams to a category you choose
  and removes it from all TVs. Built-in categories can be reset to default; unchanged ones follow improvements in
  updates. The category switches moved from *Rotation & quality* to the new page.
- **Found animal streams are sorted:** instead of all landing in *Newly found* they go to the first category whose
  words match the title (bears, birds, sea …). Existing finds are sorted on the next search or when categories are
  saved; a category set by hand stays. Settings and backups carry the categories; streams of a missing category go to
  *Newly found*. Right after the update the service sorts the existing finds once.
- **Home Assistant: TV state, source and TV page after switching on** – per TV under *Switch via HA*:
  - **State:** SignageCast asks HA once a minute whether the TV is on, off or unreachable (and which source it shows)
    and shows it on the TV card and in the overview.
  - **Select source** after switching on (media_player, e.g. “HDMI 2” where the player is connected); “Get sources
    from HA” lists what the TV offers.
  - **Then open the TV page:** LG webOS (browser with the TV address), Android TV / Google TV / Fire TV (integration
    “Android TV” with ADB) or your own HA service with `{url}` / `{entity}` in its data (e.g. a script for Samsung).
  - After switching on (schedule, emergency screen or test button) SignageCast waits up to 90 s until the TV is ready;
    “Run now (test)” runs it immediately, the last result is shown on the card.
- **Tour:** chapter 14 shows the new categories page; chapter 7 mentions TV state, source and TV page via HA.
- Fix: found streams whose title starts with “LIVE – …” got an empty name.

## v0.36.2 (2026-11-09)
- **Logo:** SignageCast has a logo – a globe with a play symbol and the sun (`docs/logo/`: mark, word mark light/dark,
  PNG, social preview picture). It appears in the admin header and as favicon of the TV page and the announcement panel.
- **New README** (shorter, with logo, badges, features in four groups and a picture gallery) and a German
  `README.de.md` instead of the short German section.
- **Tour:** chapter 8 now shows players as Raspberry Pi, PC or browser device – new pictures of adding a PC, a PC card
  in direct mode and a browser device (English and German).
- Admin: the remote maintenance hint says “player” instead of “Pi” (also true for PCs).

## v0.36.1 (2026-11-09)
- **Direct mode without mouse pointer:** with a mouse attached (or in a VM) the pointer stayed in the middle of the
  screen, and over a YouTube video it kept the title and pause symbol visible. Agent 1.6 (players update it from the
  server) starts the kiosk without input devices – mouse and keyboard are not needed; the TV page passes no mouse
  events into video and web page frames, so YouTube no longer shows its controls when a pointer is over it (also for
  browser devices).

## v0.36.0 (2026-11-09)
- **PC as player (experimental):** an ordinary PC, mini PC or thin client (x86-64 with UEFI, Secure Boot may stay on)
  becomes a player from a USB stick – without touching its disk – and shows the page itself in direct mode (default
  for PCs). New PC image (Debian 13 live, built with every release, signed, SBOM): one file that is both an ISO (Ventoy,
  CD, VM) and a USB image; the admin downloads it per player as `.img.gz` (USB stick) or `.iso`, or as one image for
  several PCs with pairing code. Settings, screenshot, remote maintenance and fallback to the stream as with the Pi;
  any screen connector (HDMI, DisplayPort …), video decoding via VAAPI (Intel/AMD); always write-protected, no system
  updates (new image instead). Tested in a UEFI VM with Secure Boot, not yet on many real PCs.
- **Browser device:** a player without image – just a secret link `/anzeige/<key>` for a smart TV, a Fire TV stick or a
  kiosk live CD; “online” while the page fetches its data, notification after 5 minutes without. *Create new link*
  invalidates the old one.
- **Direct mode fixed for Raspberry Pis too:** found while testing the PC – the browser never started on a screen:
  `seatd` did not start (wrong path in the image, Debian ships `/usr/sbin/seatd`) and `cage` looked for an existing
  Wayland session. The agent (1.5, Pis update it from the server) repairs `seatd` at runtime and starts `cage` correctly;
  new images are fixed as well. Screenshots in direct mode come as PNG (Debian's `grim` has no JPEG).
- mpv no longer shows its idle logo (“Drop files or URLs to play here”, mpv 0.38+) over the player's notes; new images
  include an emoji font (e.g. ⏱ in “up next”); the TV page hides the mouse pointer after 3 s without movement.
- Admin: section *Players* (instead of *Players (Raspberry Pi)*), *Pair a player* for Pis and PCs.
- Server: the data service keeps its memory small after large image downloads (`MALLOC_ARENA_MAX=2`; before: up to
  ~250 MB instead of ~50 MB until the next restart).

## v0.35.0 (2026-11-08)
- **Overview: hide entries of the to-do list:** a ✕ next to each entry hides it without fixing it – tips for good,
  “new version” only for that version, problems until they were solved once (if they come back, they show again; per Pi
  for players). “*n* hidden – show” lists them with “Show again”. “Change the initial password” (Docker) cannot be
  hidden; notifications are not affected. Stored on the server in `/var/lib/signagecast/todo.json` (all browsers and
  accounts) and included in backups. Warnings are now computed by the service, which frees hidden ones 5 minutes
  after start at the earliest, once a problem was absent at two checks in a row (60 s apart).

## v0.34.0 (2026-11-08)
- **Raspberry Pi player: memory recommendations:** the model choice (new player and its settings) says how much memory
  a Pi needs – stream 1 GB (Zero 2 W: 512 MB), direct mode at least 2 GB, better 4 GB (with write protection the browser
  and its cache are kept in memory). Estimates, not yet measured on real Pis. The Pi now reports its memory (agent 1.4,
  Pis update it from the server); the card shows it (e.g. “Raspberry Pi 4 Model B · 2 GB”), and a Pi in direct mode with
  less than 2 GB gets a note – direct mode stays allowed.

## v0.33.0 (2026-11-08)
- **Remote maintenance – terminal to a Raspberry Pi in the browser (experimental):** a root shell drawn with xterm.js (like Cockpit's
  terminal), from the Pi's card in the admin. Off by default: the Pi itself must allow it (box when creating the image,
  or its setup page) – a taken-over server cannot reach Pis that do not. No open port and no SSH on the Pi: two signed
  requests, input and output encrypted, replay-protected; ends after 10 min idle / 60 min; *Remote maintenance active*
  on the TV meanwhile (stream mode and direct mode); every session logged without its content. Agent 1.3 (Pis update it
  from the server). Tested with a simulated Pi (real agent code, mpv overlay on a virtual screen), not yet on a real Pi.
  Bundles xterm.js 5.5.0 and addon-fit 0.10.0 (MIT). See [PLAYER.md](docs/PLAYER.md#remote-maintenance--terminal-in-the-browser-since-033).

## v0.32.1 (2026-11-08)
- **Deleting a TV cleans up after it:** its browser profile (`chromium-<id>`, often 100–300 MB) and its render settings
  (`render-<id>.env`) are removed when the settings are saved, at service start and hourly; if its render chain is still
  running, right after it has ended (usually a few seconds). Backup copies such as `chromium-tv.alt-…` are left alone.
- **No more `BrokenPipeError` tracebacks in the log** when a browser drops a connection (e.g. while a render chain
  stops); other errors are still logged in full.

## v0.32.0 (2026-11-08)
- **More than animals – eight new topics:** cities & squares, beaches & coasts, mountains & ski, harbours & ships,
  airports & planes, trains & railways, space & Earth, natural wonders. Each topic has its own search terms and title
  words; the nightly search only asks YouTube for topics that are switched on, sorts the finds into their category and
  takes the location from the title (exact places such as Maho Beach, Times Square, Dubai, Iceland first; at most two
  streams of the same place per topic; at most 8 per topic, not counted against *maximum found streams*). Space (and northern
  lights) ignore the daylight rule. Categories are grouped into *Animals* and *More topics* in the admin.
- **New categories start switched off on existing installations:** the settings remember the categories they know
  (`kategorien_bekannt`); a category added by an update is switched off until you switch it on. New installations get
  all of them.

## v0.31.1 (2026-11-07)
- **Minimum quality shown as resolution:** the setting and the TV overview show 360p, 720p, 1080p … instead of
  YouTube's internal names (medium, hd720, hd1080 …). Stored values are unchanged.
- **General failures no longer use up the stream list:** if 3 different streams fail for the same reason within
  10 minutes, it is not the streams' fault (e.g. YouTube delivers only 360p everywhere, as seen on 2026-11-07 – a TV
  then skipped every 20 s and paused 27 streams). The TV now stops giving strikes, the data service takes back the
  strikes and pauses of that series, and *To do* in the overview shows a warning. With *resolution too low* the stream
  keeps playing instead of skipping. It ends as soon as a stream runs fine again for a minute.
- **Admin reorganised:** *Content* now holds radio stations and announcements (panel, emergency screen and messages via
  webhook – the webhook receives messages, so it left *Notifications*, which only sends). *Video & sound* became
  *Live videos* (Streams · Rotation & quality · Search). *Access* (Docker) moved to *Settings*, *switch off without
  viewers* to *System → Performance*. Each TV card is split into Display, Live video and Sound; its categories sit with
  the live video. Page addresses (`#video`, `#pult` …) stay the same.
- **One switch for live videos:** the global *show live videos* is gone, only the switch per TV remains. If it was off,
  every TV gets its switch off on update (also when the global value is set via the API).
- **Backup page on phones:** long checkbox texts wrap instead of widening the page.

## v0.31.0 (2026-11-07)
- **Night list instead of lost places:** every stream now has a state – ready, night (with “daylight in …”), not live,
  resolution too low, paused after strike, blocked, location unknown, not checked yet, inactive. Night streams stay out
  of the rotation but are kept and checked now and then (every 6 h), so dead ones do not only show up in the morning.
  Streams where daylight starts within 30 minutes are checked first, so they are ready at sunrise.
- **Found streams: the limit counts only streams in daylight.** Night streams and streams without a location no longer
  use up places of *maximum found streams*; a hard limit of 80 found streams applies (location unknown goes first).
- **Next stream checked in advance:** the TV reports its next and the one after; the data service checks them on
  YouTube right away (live, embeddable, offered resolution – read from the same page, no extra request), independent
  of the switch. If one fails, the TV announces another one long before the switch instead of skipping after it.
  Pre-checks are limited to 10 per 5 minutes on top of the regular 6; HTTP 429 still pauses everything for an hour.
- **Quality before playing:** streams that offer less than the minimum resolution are not put into the rotation
  (protected streams still are). A strike now pauses the stream for all TVs for the configured time.
- **The announcement holds:** “Next: …” only shows checked streams, and the announced stream is the one that comes –
  also if it got dark there a few minutes before (up to 15 min).
- **Admin – Streams:** filter by state (with counts, click to filter) and origin (fixed / found), besides text and
  category; the browser remembers the filter. Cards show the state, “daylight in …” and the offered resolution.

## v0.30.0 (2026-11-06)
- **Software bill of materials (SBOM):** every release now carries `signagecast-vX.Y.Z.cdx.json` (CycloneDX 1.5) –
  bundled third-party components with checksums (Material Design Icons, qrcode-generator, hls.js), MediaMTX and the
  Debian packages the installation adds; listed in `SHA256SUMS` and signed with minisign like the package. Generated
  by `werkzeug/sbom.py` (standard library only, repeatable) from `werkzeug/komponenten.json`; a test keeps it in line
  with `NOTICE.md`, `installieren.sh` and the `Dockerfile`.
- **Raspberry Pi image SBOM:** `signagecast-player-vX.Y.Z.cdx.json` lists every package of the image with version;
  its checksum is part of the signed image description and the file itself is signed too.
- **Container image:** SPDX SBOM and provenance (build attestations) on GHCR.

## v0.29.1 (2026-11-06)
- **Live videos stay H.264:** the render extension now reports VP9 and AV1 as unsupported (also to
  `MediaSource.isTypeSupported` and `canPlayType`, like h264ify). Reporting them only as “not smooth” was not enough –
  YouTube still picked AV1 or VP9 for some streams, and decoding AV1 in software cost about 40 % more CPU (measured
  1080p: ~160 % instead of ~113 % of one core).
- Calendar element, icons only: the labels below the icons (e.g. *Tomorrow* twice) no longer run into each other – the
  text shrinks to fit its icon and the icons get spacing.
- Screenshot tour renewed with 0.29 (new: waste icons on the TV, CSV import with row filter, capture size).

## v0.29.0 (2026-11-06)
Performance release – stability, security and performance rank equally in SignageCast.
- **Capture size per TV:** TVs → Video stream → *Capture (browser)*: 720p, 1080p (default) or 1440p. The browser draws
  the TV page in this size (the layout stays 1920 × 1080 points); the graphics unit converts it to the output. 720p
  saves CPU and fetches live videos in 720p, 1440p is sharper for text on 4K output. A change restarts the stream.
- **Full HD is the new default output** for new installations and new TVs (8 Mbit/s, H.264). The browser draws in
  1080p anyway – a 4K TV upscales itself, Full HD saves bitrate and graphics work. Existing TVs keep their setting.
- **Live videos as H.264 in capture size:** the render extension reports VP9/AV1 as “not smooth” (the CPU decodes them
  far more expensively than H.264) and H.264 only up to the capture height.
- Measured, not changed: drawing without the browser's OpenGL emulation (`--disable-gpu`) used about 8 % more CPU at
  the same power draw (3 rounds each, i5-7500T) – the emulation stays; `GPU=aus` in `tv-render.sh` only for comparisons.
- **Browser background services off** in the render chain (background networking, component updates, sync,
  default apps, domain reliability) – less CPU and network traffic.
- **Announcements and emergency screen by long polling:** the TV page no longer asks every 2 s; the request waits until
  something changes (at most 20 s) – still shown at once, about 90 % fewer requests.
- **Measuring tool** `werkzeug/leistung_messen.py`: CPU and memory (PSS) of the render chains, MediaMTX and the
  service, frame rate and duplicated/lost frames per TV; `--vergleich` compares with an earlier measurement and returns
  1 when it got worse. Every release is measured with it before publishing.
- README: section *Principles* (rock-stable, secure, light).

## v0.28.1 (2026-11-06)
- **TV page reloads after an update:** the page compares the version reported by the service and reloads at once when it
  changes – before, new display features only appeared after the page's 6-hour reload. Static files (`seite.js`,
  `stil.css` …) are now sent with `Cache-Control: no-cache`, so the browser always checks for the new version (usually a
  quick 304). Takes effect from the next update after 0.28.1.

## v0.28.0 (2026-11-06)
- **Calendar element – icons only:** new display *icons only*. Each upcoming event becomes one icon, chosen by rules
  *title contains … → icon and colour* (first match wins, case-insensitive); the same icon appears once (earliest date),
  optionally with *Today*, *Tomorrow* or the weekday below. Events without a matching rule get a default icon or are left
  out. *Insert waste template* adds residual (bin), organic (leaf), paper (newspaper), recycling, bulky and hazardous
  waste. In this display the element may be as small as one grid cell – e.g. a bin in the top right corner, shown
  together with *Days* and *only show when events are due*.

## v0.27.0 (2026-11-06)
- **CSV import – row filter:** only import rows that match all rules. Rules per field: *contains*, *does not contain*,
  *equals*, *does not equal*, *is empty*, *is not empty* (case-insensitive). The import shows how many rows match and
  previews only those. Applies to calendar events too – e.g. a town waste calendar that also lists bulky-waste and
  hazardous-waste dates for other districts: keep only rows whose location column is empty. Part of the reusable
  CSV import module (`app/csvimport.py`, `csvimport.js`); existing sources keep working unchanged.

## v0.26.1 (2026-11-06)
- **Calendar element – only when events are due:** new option *only show when events are due in this period*. The
  element is hidden while there is no event within *Days* – e.g. with 3 days the waste collection appears three days
  before the pickup, stays until the pickup day and disappears afterwards.

## v0.26.0 (2026-11-06)
- **Data sources from a file:** instead of an address, upload a file (up to 1 MB) – iCal (`.ics`), CSV, JSON, RSS or
  text. Useful when your town only offers the waste collection calendar as a download. The type is detected; upload
  again for new dates. Files are part of backups.
- **CSV import:** new type *Table (CSV)*, from a file or an address. Delimiter (comma, semicolon, tab, bar, space),
  quote character (double, single, none), header row and character set (UTF-8, Windows/Excel, ISO-8859-1) are
  detected and can be changed; choose which columns to import and rename them; preview of the first rows. Data appear
  as `zeilen` (list for *API list*, values for placeholders). With a **date column** (e.g. `Mi 07.01.2026`,
  `2026-01-07`, optionally with a time) the rows become events (`termine`) for the *Calendar / waste collection*
  element; past ones are dropped. The import is a separate module (`app/csvimport.py`, `csvimport.js`) for reuse.
- **Removed:** the *Departures (bus & train)* element (hidden since 0.21). There is no open timetable service for
  Germany that allows commercial use; existing elements are dropped silently when loading.

## v0.25.0 (2026-11-06)
- **Raspberry Pi player – one image for several Pis:** *Pair a Pi* → *Download image for several Pis* (server address
  and Wi-Fi, no key). Flash it onto any number of cards; each Pi shows a 6-digit code on the TV, enter it in the admin
  with name and TV → paired. The key is negotiated with Diffie-Hellman (RFC 3526, 2048 bit) and never travels over the
  network; the code is derived from it, so a device intercepting the exchange would show a different code. Codes are
  valid for 10 minutes; at most 20 open and 60 new requests per hour. Needs an image from 0.25; per-screen images keep
  working as before.
- **Data sources – iCal:** an address that returns a web page instead of a calendar (e.g. a login or error page with
  status 200) now shows “no iCal data” instead of silently showing no events.

## v0.24.0 (2026-11-06)
- **Raspberry Pi player – direct mode (experimental):** per Pi under *Settings → Display*. A Pi 4/5 shows the TV page
  itself (Chromium in the kiosk shell cage, no desktop) instead of the stream – sharp text, no stream delay, and the
  server renders and encodes nothing for this Pi. Sound comes from the Pi's HDMI. Full HD by default (4K TVs upscale).
  Pi 3/Zero 2 W always use the stream.
- **Fallback:** three browser crashes or page-load failures within 10 minutes → the Pi shows the stream for one hour
  (note in the admin; *Restart player* retries at once).
- **Access:** the Pi opens `/anzeige/<key>` on port 8890; the key is derived from the device key and only gives access
  to the page of its own TV – no admin API, only the cameras in that TV's layout (camera streams stay closed to the
  network otherwise). Removing the Pi revokes it.
- The player image now contains Chromium, cage, seatd, grim and wlr-randr (larger download). Images from 0.23 keep
  working with the stream; for direct mode flash a new image (the admin says so).

## v0.23.3 (2026-11-05)
- Radio → playlist import: the list of rejected entries is now shown in the admin language (was always German).
- Announcement panel and emergency screen: the preset templates follow the admin language. Templates you changed
  yourself stay as they are.
- Docs: rootless Podman should run with host networking (`--network host`) – its default port forwarder can hide the
  client address, so camera streams would be readable from the network (command in docs/INSTALL.md).

## v0.23.2 (2026-11-05)
- Raspberry Pi player: the Wi-Fi name is quoted as usual in the admin language (English “Office” instead of the German
  „Office“).
- Times in the admin follow the admin language and always use 24 hours (before: player page partly in the browser's
  format, e.g. “since 03:52 PM” next to “Last: 15:52”; also the overview's pause time and the preview time).

## v0.23.1 (2026-11-05)
- Raspberry Pi player: “Download player image” failed with “HTTP Error 415” – the request to GitHub's release list
  sent the wrong Accept header.

## v0.23.0 (2026-11-05)
- **Raspberry Pi as player (experimental):** TVs → *Players (Raspberry Pi)*. A Pi at the TV plays the finished stream
  via HDMI (mpv directly on the screen, no desktop). The admin downloads a signed base image once (Raspberry Pi OS Lite
  64 bit with the player, built by GitHub Actions for each release) and creates a ready SD card image per screen –
  server address, device key and Wi-Fi are written into it on download (no mounting, works in Docker/NAS too). Write it
  with Raspberry Pi Imager or balenaEtcher, plug in, done. Pi 5/4/400 up to 4K (H.265), Pi 3/Zero 2 W Full HD with H.264.
- **Central management:** status (online, model, IP, Wi-Fi signal, screen, video, temperature, under-voltage), warnings
  for settings that do not fit the model, screenshot, show name on the TV, TV on/off via HDMI-CEC (also by the TV's
  schedule), restart, weekly or manual system updates, log; rotation, output resolution, volume, write protection
  (overlayroot, on by default). Notification when a Pi has not reported for 5 minutes. The player updates itself.
- **Wi-Fi:** change it from the admin – the Pi tries the new network and returns to the old one if it cannot reach the
  server. Without network the Pi opens a hotspot and shows a QR code on the TV; the setup page opens on the phone.
  The Wi-Fi password is never stored in plain text (only the WPA key); saving it in the admin is optional.
- **Security:** the Pis only pull (no open port), every request and answer is signed per device (HMAC-SHA256), removed
  players are locked out. Uses the webhook port 8890 – with Docker/NAS publish it (`-p 8890:8890`).
- New package `minisign` in the container image (checks the player image).

## v0.22.0 (2026-11-05)
- **Encoding per TV (advanced):** TVs → Video stream → *Encoding (advanced)*: encoder (Automatic, Intel/AMD graphics
  via VAAPI, Intel Quick Sync, NVIDIA NVENC – experimental, untested –, software libx264), preset (ultrafast …
  medium, default veryfast), tune (zerolatency or none) and B-frames (0–4, default 0), each with an explanation.
  Encoders that do not work on this computer are greyed out with the reason; a changed setting is test-encoded for one
  second first and the TV stays on *Automatic* (with a note) if it fails. Saving restarts the stream of that TV. The
  performance test shows the encoder per TV.
- New package `libmfx-gen1.2` (Intel Quick Sync runtime for Intel graphics of the 11th/12th generation and newer).

## v0.21.2 (2026-11-05)
- Docker/NAS: the log line with the initial admin password is now in German and English and names the right place
  to change it (System → Access); the installer points to Settings → Home Assistant.

## v0.21.1 (2026-11-04)
- Switching TVs via Home Assistant: a clear message when the device cannot be switched on or off by HA (e.g. Samsung/LG
  without Wake-on-LAN) instead of “HA answers 400”.

## v0.21.0 (2026-11-04)
- **PDF element:** upload a PDF (price list, menu, notice, presentation – up to 50 pages) in the layout editor; it is
  converted into pictures once (`pdftoppm`, new package `poppler-utils`) and shown page by page, changing by the clock
  so all TVs turn pages together. Pages are part of the backup.
- **Elements with a period:** every element can get *from*/*until* (date, optionally with time), e.g. “Closed from
  23 Dec to 2 Jan” appears and disappears by itself. Marked with ⏱ in the editor.
- **Emergency screen:** a red full screen with a text (optional warning tone every 10 s) above every layout, also at
  night, until someone ends it – from the admin (Settings → Announcements), from the panel for accounts with the new
  right “may trigger the emergency screen”, or by webhook (`POST /alarm` with the webhook key, `{"aus": true}` ends
  it). Survives a restart of the service.
- **Switch TVs via Home Assistant:** per TV an entity (media_player, switch or remote). When “black” starts in the
  schedule the TV is switched off, afterwards (or for an emergency screen) on again – only at the change, so switching
  on by hand is kept. Test buttons in the TV settings.

## v0.20.0 (2026-11-04)
- **Web page element: new display “Screenshot”** for pages that forbid embedding (X-Frame-Options, CSP
  frame-ancestors). SignageCast loads the page in a short-lived headless Chromium (fresh profile, low priority, one at
  a time) and shows a picture refreshed every *reload* minutes (0 = hourly), with the same zoom and crop as live
  pages. Only while a TV shows the layout; the last picture stays on disk so it appears right after switching on.
  The *Check* button suggests this display when a page forbids embedding.

## v0.19.3 (2026-11-04)
- **Validation messages in English:** errors when saving layouts, TVs, schedules, clips, video streams, radio stations
  and announcements now carry an identifier, so the English admin shows them in English (before: German only).
  Nested messages such as “Layout Hall: colour as #rrggbb” are translated as a whole.
- **Notifications in the admin language:** Telegram, e-mail and Home Assistant notifications (failure, stutter, update,
  backup, Home Assistant) and the test message are sent in the language set in the admin.
- **Connection:** if Home Assistant cannot be reached yet, the setup guide uses the address from the browser instead of
  “?” and a German placeholder; without an IPv4 address it shows a placeholder in the admin language.
- Performance test: the hint for duplicated frames names CPU/graphics shortage as the usual cause (since 0.19.2).

## v0.19.2 (2026-10-31)
- **Stutter fixed for TVs with sound:** if ffmpeg captured the screen and the live sound in one process, it slowed the
  screen capture down – up to 90 % of the frames were duplicates (stutter, sound dropouts). Now one process captures
  only the picture and a second one adds the sound (copying the picture, no second encoding). Measured on a real
  installation for 10 minutes: 0 duplicated frames, 25 frames/s in the stream, sound continuous.
- **No more jumps of about one second:** MediaMTX's queue was too small for 4K and discarded frames
  (“reader is too slow”); `writeQueueSize` is now 8192. The performance test counts these discards.
- **Clearer announcements:** chime, a short silence and the speech are one audio file (the start of the speech is no
  longer cut off), spoken 15 % slower.

## v0.19.1 (2026-10-31)
- Announcements: spoken audio files are now removed every minute after an announcement has ended and when the service
  starts – before, only when the panel or the admin asked for data.

## v0.19.0 (2026-10-31)
- **Announcement panel** `http://<IP>:8890/pult` – e.g. for the reception: send short messages to chosen TVs, shown as
  a large call window in the middle of the screen, optionally **read aloud** with a chime first (radio and animal sound
  get quieter meanwhile). Templates with gaps (“Mrs …, please go to room …”), display time, end early, recent list.
  The panel cannot change any setting.
- **Accounts** in Settings → Announcements: each with its own password (stored only as PBKDF2 hash) and the TVs it may
  reach. Login cookie (HttpOnly, SameSite=Strict), wrong passwords delayed, rate limit.
- **Speech offline with Piper**, voices selectable: Kerstin (female, default) and Thorsten (male), both CC0. Program
  and voice are downloaded once on demand (approx. 90 MB) and only used with a matching checksum.
- **Privacy:** announcement texts (names) are kept only in memory – at most 10, for 2 hours – and never written to
  logs or backups; spoken audio files are deleted when the announcement ends.
- The TV page fetches announcements every 2 s, so they appear after the usual stream delay (about 6–10 s).

## v0.18.1 (2026-10-31)
- **Ticker much cheaper:** the scrolling text (text and API list as ticker) now moves a finished layer (`transform`)
  instead of recalculating layout and text 60 times per second (`left`). Measured with a full-screen video plus ticker
  in Full HD: the TV's render chain needs 0.76 instead of 1.21 CPU cores (−37 %), the TV page runs at 60 instead of
  51 frames/s; on a 2-core container the total CPU load dropped from 94 % to 41 %.
- Checked and not changed: Chromium with `--disable-gpu` (no difference).

## v0.18.0 (2026-10-31)
- **Performance test** (System → Performance): measures for 10 s how smoothly each running TV is rendered (frames/s of
  the TV page) and encoded (frames/s, speed, duplicated/dropped frames), CPU per TV, memory and graphics unit – with
  traffic lights and concrete recommendations (simplify layout, more cores, Full HD, lower bitrate, …).
- **Test on the playback device:** open `http://<IP>:8890/test` on the device that stutters – it loads the stream like
  a TV (data rate, load time per segment) and plays it (dropped frames, stalls); the result also appears in the admin.
- **Monitoring:** if a TV page stays below 20 frames/s for 5 minutes, a to-do entry and optionally a notification.
- **Codec per TV:** “Automatic” (H.265 for 4K, H.264 for Full HD – plays on practically every device), or H.265 / H.264
  fixed, with an explanation in the TV settings.
- TVs that cannot play any sound (sound off, no clip or camera with sound) now record a silent track instead of the
  live sound – this saves CPU and avoids duplicated frames seen with the live sound capture.
- **Duplicated frames are monitored:** if the capture of a TV duplicates more than 3 frames per second for 3 minutes, a
  to-do entry and optionally a notification. “Restart sound and stream” in the performance test restarts PulseAudio and
  the streams (this cured a state seen once in testing where most frames were duplicated).

## v0.17.2 (2026-10-31)
- **Layouts overview:** Content → Layouts now starts with tiles of all layouts – mini preview, name and on which TV
  each one is shown; Edit, and Copy / Export / Delete in the “⋯” menu (actions there are saved immediately).
- **“New layout”** asks for a name and the starting point (empty, a template or a copy of an existing layout) and then
  opens the new layout – an existing layout is never overwritten. Import is on the same tile.
- **Editor header:** “← All layouts”, the name editable directly, a hint when the layout is shown on a TV (changes are
  visible right after saving), Undo and Save; background and colours in their own section. Leaving with unsaved
  changes asks first.

## v0.17.1 (2026-10-31)
- **Layout editor:** the selected element no longer jumps above everything – before, a selected large live video
  covered smaller elements on top of it, and they could not be clicked any more. Only the selection frame (with resize
  corner and a move handle ✥) lies on top now.
- **Layers list** next to the editor: all elements in their stacking order (top = front, as on the TV); click to
  select, eye to show/hide, arrows to bring forward / send backward.
- **Click again on the same spot** to cycle through stacked elements; **Tab / Shift+Tab** selects the next / previous one.

## v0.17.0 (2026-10-31)
- **Admin reorganised:** six areas instead of 14 tabs – Overview, TVs, Content (layouts, data sources, media, clips),
  Video & sound (streams, rules, search, radio), Settings (general, Home Assistant, notifications), System (updates,
  backup; Docker: access). Every page has its own address (e.g. `…#benachrichtigung`) for reload and bookmarks; on a
  phone the areas become one menu. Old remembered tabs are redirected.
- **To-do list** on the overview: problems first, then tips – each entry links to the right page.
- **Unsaved changes** are marked on their card; you are asked before leaving the page.
- Rarely needed options are folded under **“Advanced”** (stream rules, radio buffer, e-mail encryption and sender).
- **Setup assistant** on a new installation: language, location, Home Assistant (optional), address for the TV.
  Existing installations are not affected.
- “?” in the navigation opens the manual.

## v0.16.0 (2026-10-30)
- **Severe weather warnings (DWD):** new layout element with the official warnings of the Deutscher Wetterdienst for
  the location (Germany only), coloured by level; hidden without a warning or “show also without warning”. Fetched
  every 10 minutes, only while a layout uses it.
- **Message via webhook:** other systems (e.g. Home Assistant) can put a short banner on all or one TV –
  `POST http://<IP>:8890/meldung` with a secret key created in Connection (shown only once). Text, duration, style
  info/warning; wrong keys get 403 after a delay, rate limit 20 per minute and address. Port `SC_WEBHOOK_PORT`.
- **Notifications** via Telegram, e-mail (SMTP) and Home Assistant (notify service) when a TV fails, an update fails
  or is rolled back, the automatic backup fails, or Home Assistant is unreachable for more than 5 minutes – once per
  event with an all-clear. Test button per channel; bot token and SMTP password are masked and kept out of backups
  without secrets.
- **Manual and FAQ:** [docs/MANUAL.md](docs/MANUAL.md).

## v0.15.0 (2026-10-30)
- **Own media** (new tab “Media”): upload pictures (JPG, PNG) and videos (MP4/H.264, WebM), also large files (in
  pieces, up to 1 GB). Type is detected from the content; H.265 videos are refused with a hint (the browser in the
  container cannot play them). Pictures stay for their duration, videos play completely.
- **Per TV:** the video window shows live streams (YouTube), only own media, or mixed (every N-th time own media).
- **Layout carousel** per TV: switch between chosen layouts every N minutes; a schedule (e.g. black at night) still
  has priority.
- Backups contain pictures always and videos up to 200 MB in total.
- Fix: the stream announced as “Up next” is now really shown next (unless it became unavailable meanwhile – then
  the announcement changes immediately). Before, a changed stream list (strike, night at the location, new streams)
  could lead to a different stream.

## v0.14.0 (2026-10-30)
- **Automatic tests** (`tests/`, Python standard library): curl import, paths and templates, number format, iCal
  recurrences, masking of secrets, backup password rules and AES-256 ZIP, settings and all layout elements.
- **CI on GitHub** for every push: tests and shellcheck in Debian 13, plus a test run of the container image
  (starts, admin page reachable, software encoding detected, no errors).
- **Release script** `release.sh vX.Y.Z` (for maintainers): checks version, changelog, tests and the signing key,
  then tags, builds, signs, uploads and verifies the uploaded files; `--trocken` for a dry run.
- **Issue templates** for bug reports and feature requests (with a reminder not to post passwords or private data).

## v0.13.1 (2026-10-30)
- **Layouts as portable templates:** “Export” in the layout editor now includes all pictures the layout uses (logo,
  background picture, pictures per time of day). “Import” uploads them on the other installation and links them –
  a layout can be taken to another SignageCast as a complete template. Old exports without pictures still import.

## v0.13.0 (2026-10-29)
- **Updates tab** (LXC/native): check for Debian and SignageCast updates, install all or security updates only,
  update SignageCast, return to the previous version. **Automatic** per type (system: notify / security only / all;
  SignageCast: notify / automatic) within a maintenance window and only while nobody is watching; default notify only.
- **Signed releases** (minisign). The in-app update and `install.sh` require a valid signature for releases from
  v0.13.0 on; older releases are installed with a note.
- **Safe update:** backup of settings and data before the update, previous version kept (`/opt/signagecast.vorher`),
  automatic return if the service does not run within 60 s.
- Privilege separation: the admin drops a request file; a systemd path unit starts the fixed root script
  `werkzeug/aktualisieren.sh` (only fixed actions, symlink-safe, own root-only folder).
- New dependency: `minisign` (Debian package).

## v0.12.0 (2026-10-29)
- **Backup as ZIP** (Backup tab): settings, stream list, strikes, **uploaded pictures** and **chart history**
  (Docker: also the admin password). When creating a backup the admin asks explicitly whether credentials and passwords
  should be included – then the ZIP is **AES-256 encrypted** (WinZip AES via python3-pyzipper, the password never
  appears on a command line) and a **strong password is required** (12+ characters, three character classes, or a
  passphrase of 20+ characters). Opens with SignageCast, 7-Zip or WinRAR.
- **Automatic backups** daily or weekly at a set time, stored in the container (folder only readable by the service),
  keeping the last N; optionally with credentials (then with its own strong password, shown as •••• in the admin).
- **Restore** in the admin (ZIP or old .json, password if encrypted) or directly when installing a new instance:
  `SC_SICHERUNG=/path/backup.zip SC_SICHERUNG_PASSWORT=… sh installieren.sh` (also via install.sh).
- New dependency: `python3-pyzipper` (Debian package).

## v0.11.3 (2026-10-29)
- Messages from data sources, cameras, weather, time and clips carry a code (`app/meldung.py`); the admin shows them in
  its language (English texts added; German stays the service's original text). Errors returned when saving or testing
  are translated as well.

## v0.11.2 (2026-10-29)
- Chart history is saved when the service stops (update, restart) – no more gap of up to 5 minutes.
- Admin overview fully in English when English is set: scheduled tasks, load/cores, RAM, Home Assistant errors (also
  in the connection test) are now translated in the admin instead of coming as German text from the service.

## v0.11.1 (2026-10-29)
- **Docker / Podman: admin now on port 19090** (was 9090) – many servers already run Cockpit on 9090, which collides
  with host networking. Changeable with `SC_VERWALTUNG_PORT`. Update: map `-p 19090:19090` (or set `SC_VERWALTUNG_PORT=9090`).
- **Native installation** (Debian VM or real computer): `tvadmin` gets a random initial password shown once at the end
  (containers keep `tvadmin`); an existing Cockpit is reused – SignageCast appears as a menu entry.
- **Stream port configurable** with `SC_STREAM_PORT` (installer remembers it in `/etc/signagecast/umgebung`); the
  installer stops with a hint if the port is already taken. The admin shows TV addresses with the actual port.
- README: table of ports, login and Cockpit integration per installation type.

## v0.11.0 (2026-10-29)
- **Clip buffer** (per clip): “preload in the container” (default) downloads each new edition as soon as it appears and
  the TV plays it from the container – either **complete** or only the **first X MB** (the rest is fetched from the
  server while playing, with byte ranges); “buffer ahead in the browser” (start after X seconds); or off.
  The previous edition is kept until the new one is complete. Not for YouTube.
- A clip that stalls for 20 s is stopped and the live video continues.

## v0.10.0 (2026-10-29)
- **Cameras**: new data source type “camera” (RTSP, HLS or MJPEG). RTSP/HLS are pulled by the built-in MediaMTX only
  while shown and played with hls.js; MJPEG is passed through by the data service. Credentials in the address are masked
  in the admin and left out of backups. Camera paths can only be read inside the container. Test shows codec and size.
- **History / chart** element: Home Assistant history of an entity, or values of a data source recorded by SignageCast
  (up to 7 days).
- **iCal calendars**: new data source type with recurring events (daily/weekly/monthly/yearly, exceptions, moved
  events, time zones); the calendar element can use it instead of a Home Assistant entity.
- **Web page** element: embedded page with zoom, crop and reload interval; “Check” shows whether the site allows embedding.
- Data source tab: format choice for cameras, example “public holidays (iCal)”; elements only offer matching sources.

## v0.9.0 (2026-10-29)
- **Data sources** (new tab): your own JSON APIs, RSS/Atom feeds and pictures, fetched by the container at an interval
  you choose (30 s – 24 h, longer waits after errors). Import from a `curl` command, test with a clickable response tree,
  secret headers shown as ••••; backups leave secrets out unless “include secrets” is ticked. Examples: water level
  (PEGELONLINE), news (tagesschau.de RSS), Bitcoin price (CoinGecko), pollen (DWD).
- **New elements**: API value, API list / feed (list or ticker), API picture (picture source or picture URL from JSON),
  gauge (bar or traffic light with thresholds), countdown (fixed or from an API), QR code (generated on the TV).
- Placeholders `{source:path}` in free text and ticker; conditions (“only show when …”) on values from data sources.
- Numbers with thousands separators when decimals are set.

## v0.8.0 (2026-10-29)
- **Docker / Podman image** `ghcr.io/thefrozn/signagecast` (amd64), built automatically for every release. All data in
  the volume `/data`; `compose.yaml` included. In the container the admin page is served without Cockpit (port 9090)
  with its own login: initial password random and printed in the log (or `SC_PASSWORT`), changeable under Connection.
  `SC_HOST_IP` tells the Home Assistant guide the host's IP.
- **Hardware detection**: a short test encode decides – graphics with H.265 via VAAPI (Intel Quick Sync, 4K) or a
  software fallback with H.264 in Full HD on the CPU. Shown in the overview; also used by LXC installations.
- Chromium uses /tmp instead of a small /dev/shm (Docker default 64 MB).
- Fix: a new installation without settings file had no layout for a moment (TV page error until the profile was loaded).
- Example picture of the practice template is neutral now.

## v0.7.0 (2026-10-29)
- Own weather from **MET Norway** (api.met.no, free, worldwide, no key) – Home Assistant is no longer needed for weather
  and forecast. Default for new installations; updates switch to it automatically if Home Assistant is not reachable.
  Choice under Display → weather source. The TV shows the required credit “Weather data: MET Norway”.
- **Time source**: SignageCast checks the clock against an NTP server (default: the country pool for the location, e.g.
  `de.pool.ntp.org`). If the host (e.g. Proxmox) keeps its clock synchronised, nothing is changed; otherwise clock,
  rotation and clips are corrected. Time zone selectable; a container running in UTC uses the time zone of the
  location's country. `proxmox/ct.sh` now creates the container with the host's time zone.
- Project moved to github.com/thefrozn/signagecast (GitHub account renamed; old links redirect).

## v0.6.0 – first public release (2026-10-28)
- One-line installation: Proxmox host (`proxmox/ct.sh`) or existing Debian 13 (`install.sh`), releases with SHA-256 checksums.
- Admin language follows the browser on a new installation (German/English).
- Update notice in the admin overview when a newer release exists; links to project page and issues.
- New installations start with the built-in list of wildlife and nature live streams.

## v0.5.0
- Project renamed to SignageCast; paths, services, user and API header use `signagecast`. Installations under the old
  name are migrated automatically; old backups remain importable.

## v0.4.x
- Background picture sets (nature, city, sky, mountains, sea) for sunrise, day, sunset and night by real sun position;
  weather combination, slideshow, own pictures per time of day, picture area, fit and crop, dimmed at night.
- Clips at fixed minutes (e.g. the German "tagesschau in 100 Sekunden" on the hour and half hour) in the video window.
- Templates "Practice – calm (waiting room)", "Company – corporate design", "Window to the world"; logo element,
  text colour, multi-line text, ticker.

## v0.3.x
- Layout editor in Cockpit: drag, resize, snap to a 48 × 27 grid; phone list view; templates; export/import;
  schedule per TV (other layout or black); camera, calendar and message elements from Home Assistant; conditions;
  colour schemes, fonts, weight and 9 text positions per element.
- Radio buffer (default 15 s) bridges dropouts of the station.

## v0.2.x
- Internet radio with station suggestions for the location (radio-browser.info), own streams, M3U/PLS import,
  editing; original sound of the animal videos as an option; several TVs with their own address, sound, categories
  and resolution; place search (OpenStreetMap).

## v0.1.0
- Data service, stream list with daylight filter, live check with YouTube rate limiting, daily search, strikes,
  quality watch via DevTools, Cockpit admin, installer.
