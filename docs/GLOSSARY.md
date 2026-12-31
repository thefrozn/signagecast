# SignageCast – glossary / Glossar

[UI rules](UI-RULES.md) · [UI-Regel](UI-RULES.de.md) · [← README](../README.md)

One term per thing, the same in the admin page, the TV page, the documentation and the tour. Internal IDs in code,
API and MCP (e.g. `fernseher`, `tv`, `kategorien`) do not change; this list is about the words people read.

Ein Begriff pro Sache, gleich in Verwaltung, TV-Seite, Doku und Tour. Interne Kennungen in Code, API und MCP
(z. B. `fernseher`, `tv`, `kategorien`) bleiben; diese Liste regelt die Wörter, die Menschen lesen.

## Things / Dinge

| English | Deutsch | Meaning / Bedeutung | Not / Nicht |
|---|---|---|---|
| Channel | Kanal | What one TV shows: layout, schedule, live video, sound, output stream. Was ein Fernseher zeigt. | TV, Fernseher (for the output / für die Ausgabe) |
| Channel group | Kanalgruppe | A named selection of channels (since 0.82, Channels › Groups; in the menu just “Groups”). It passes nothing on: for bulk actions, limiting accounts and as a target. Benannte Auswahl von Kanälen (im Menü kurz „Gruppen“); vererbt nichts. | Gruppe alone for roles / allein für Rollen, Bereich, Standort |
| Encryption (https) | Verschlüsselung (https) | Section under Accounts & access (since 0.96): fingerprint of the own certificate and the switch “Block http for panel, webhook and MCP” (off by default; devices and TV pages always stay on http). Abschnitt unter Konten & Zugang: Fingerabdruck und Schalter „http sperren“. | SSL, TLS-Modus |
| Bulk action | Sammelaktion | Writes one setting (layout, schedule, video source/playlist, sound) to every channel of a group, after a preview “affects N channels”; afterwards each channel keeps its own value. Schreibt eine Einstellung in jeden Kanal der Gruppe. | Vererbung, Vorlage |
| Device | Gerät | The hardware at the TV that plays a channel: Raspberry Pi, PC or browser device. Die Hardware am Fernseher. | Player (as a noun in the UI / als Hauptwort in der Oberfläche) |
| Pairing code | Kopplungscode | 6-digit code a new device shows; compare it and click Accept under Devices (since 0.70). Code, den ein neues Gerät zeigt – vergleichen und unter Geräte annehmen. | PIN, Passwort |
| Animation | Animation | Movement of an element (since 0.90): entrance, exit, emphasis. Bewegung eines Bausteins: Erscheinen, Verschwinden, Betonung. | Effekt alone for the whole / allein für das Ganze, Übergang |
| Mood | Stimmung | Element with a calm, seamless clip (since 0.91; since 0.93 in groups Fire, Water, Nature, Sky), sparks only for fire. Baustein mit ruhigem Clip in Dauerschleife (seit 0.93 in den Gruppen Feuer, Wasser, Natur, Himmel), Funken nur bei Feuer. | Ambiente, Video |
| Quality (Standard, High) | Qualität (Standard, Hoch) | Setting of the mood element (since 0.93): Standard = Full HD, High = 4K with H.265 where a 4K recording exists. The user decides; SignageCast only gives hints. Einstellung des Bausteins Stimmung: Standard = Full HD, Hoch = 4K mit H.265, wo es eine 4K-Aufnahme gibt. Der Nutzer entscheidet, SignageCast gibt Hinweise. | 4K-Modus, Auflösung (that is the channel's / das ist die des Kanals) |
| Magical | Magisch | Group of four exit effects with particles (since 0.91): Enchant, Turn to dust, Puff of smoke, Burn away. Gruppe von vier Verschwinden-Effekten mit Teilchen: Verzaubern, Zu Staub zerfallen, Rauchwolke, Verbrennen. | Zauber-Effekte |
| Sparks / particles | Funken / Teilchen | Small glowing points drawn over the layout (since 0.91); with *Reduce motion* on the device none. Kleine Leuchtpunkte über dem Layout; bei „Bewegung reduzieren“ keine. | Partikel (only in code / nur im Code) |
| Seasonal decoration | Saison-Deko | Element with pictures for the holidays (since 0.95; since 0.96 AI pictures, Christmas trees from Fluent Emoji): groups Christmas and New Year, objects chosen from tiles; shown only during its period, preset every year (Christmas 1–26 Dec, New Year 27 Dec – 6 Jan). Baustein mit Bildern für die Feiertage (seit 0.96 KI-Bilder): Gruppen Weihnachten und Silvester, Objekte per Kachel; erscheint nur im Zeitraum, voreingestellt jedes Jahr (Weihnachten 1.–26.12., Silvester 27.12.–6.1.). | Clipart, Sticker |
| Snowfall (layout) | Schneefall (Layout) | Setting of the layout (since 0.95): off / light / dense, falls over all elements, never over announcement, call or alert; optionally only when it snows outside (weather at the location). Not the mood variant *Snowfall*, which is a recorded clip. Einstellung des Layouts: aus / leicht / dicht, fällt über allen Bausteinen, nie über Durchsage, Aufruf oder Notfall; wahlweise nur, wenn es draußen schneit. Nicht die Stimmungs-Variante *Schneefall* (ein aufgenommener Clip). | Schnee-Effekt |
| Every year | jedes Jahr | Option of an element's period (since 0.95): only day and month count, the period may run over New Year. Einstellung am Zeitraum eines Bausteins: nur Tag und Monat zählen, der Zeitraum darf über den Jahreswechsel gehen. | wiederkehrend, jährlich |
| TV | Fernseher | The real screen (switched on/off via Home Assistant or CEC). Der echte Bildschirm. | – |
| Layout | Layout | Arrangement of elements on the screen. Anordnung der Bausteine. | Seite, Ansicht |
| Template | Vorlage | A ready layout to start from. Fertiges Layout als Ausgangspunkt. | Muster |
| Element | Baustein | One part of a layout (clock, weather, list …). Ein Teil eines Layouts. | Widget, Kachel |
| Data source | Datenquelle | Where an element gets its values (JSON, feed, iCal, CSV, camera). | Quelle (alone / allein), Feed |
| Google reviews | Google-Bewertungen | Since 0.89: a data source type – reviews of one place from the official Google Places API, fetched only while a screen shows them and kept only in memory; only approved ones appear. Art der Datenquelle: Bewertungen eines Orts bei Google, nur live, nur freigegebene. | Rezensionen, Google-Feed |
| Approval | Freigabe | Since 0.89: your decision per Google review whether it may appear on screens; new reviews wait. Entscheidung je Bewertung, ob sie erscheinen darf; neue warten. | Moderation, Filter |
| Media | Medien | All own pictures, videos and PDFs (menu item). Alle eigenen Bilder, Videos und PDFs (Menüpunkt). | Mediathek (UI) |
| File | Datei | One picture, video or PDF under Media › Files, with tags and validity. Ein Bild, Video oder PDF unter Medien › Dateien, mit Schlagwörtern und Gültigkeit. | Medium (in the UI / in der Oberfläche) |
| Playback report | Wiedergabebericht | What played where, when and how long (since 0.84, Media › Playback): playlist entries, files in the video window, clips – never live videos, radio, announcements or calls. Was wo wann wie lange lief. | Statistik, Log |
| Tag | Schlagwort | A word on a file for filters (and playlists from 0.73). Ein Wort an einer Datei zum Filtern. | Label, Etikett |
| Validity | Gültigkeit | Period in which a file may play (valid from/until). Zeitraum, in dem eine Datei laufen darf. | Laufzeit |
| Playlist | Playlist | Pictures, PDFs and videos one after another, fixed (own entries with duration and times) or automatic (all files with a tag); since 0.73, before *gallery*. Bilder, PDFs und Videos nacheinander, fest oder automatisch. | Galerie (since 0.73), Album, Diashow |
| Calling element | Baustein „Aufruf“ | Layout element showing the last calls with destination (since 0.83). Zeigt die letzten Aufrufe mit Ziel. | Aufrufanzeige |
| Clip | Einspieler | A video fetched from an address and played at set times. | Spot |
| Live video | Live-Video | A live stream from YouTube shown in the video window. | Stream (in the UI / in der Oberfläche) |
| Topic | Thema | Group of live videos with search terms. Gruppe von Live-Videos. | Kategorie |
| Radio station | Radiosender | An audio stream played as sound. | Radio (for one station / für einen Sender) |
| Storage location | Speicherort | An SMB/WebDAV/server folder or a USB drive used in file dialogs. | Freigabe, Laufwerk |
| USB drive | USB-Datenträger | Since 0.87: a stick or disk at a USB port of the server, added as storage location (installation ISO, compact image – in LXC/Docker the host mounts it and passes it through as folder on the server); read-only unless writing is allowed; unplugging deletes nothing. Stick oder Festplatte am USB-Anschluss des Servers als Speicherort. | USB-Stick (in the UI / in der Oberfläche), Wechseldatenträger, Laufwerk |
| Remote site | Fernstandort | A place outside the home network reached via Tailscale/Headscale. | VPN |
| Account | Zugang | A login for a person or computer (panel, AI assistant, admin). Anmeldung für Person oder Computer. | Access (EN), Konto (DE, for machines / für Rechner), Benutzer |
| API token | API-Token | Key for your own programs on the REST API /api/v1 (since 0.80): read only or read and write, optional expiry, shown once. Schlüssel für eigene Programme an der REST-API: nur lesen oder lesen und schreiben, Ablauf optional, einmal sichtbar. | API key, Zugangsschlüssel |
| Role | Rolle | What an admin account may do (since 0.77): Manage, Content, Read only; Content can be limited to channels (since 0.78) and channel groups (since 0.82). Was ein Zugang der Verwaltung darf: Verwalten, Inhalte, Nur lesen; Inhalte lässt sich auf Kanäle beschränken. | Rechte (for the panel / für das Pult), Gruppe |
| Backup | Sicherung | Encrypted copy of all settings. | Export |
| State before the update | Stand vor dem Update | Complete copy of program and data made automatically before every update (since 0.85); *Restore state before the update* brings exactly it back – the only way to an older version. The last two are kept. | Back to previous version, Rollback, Downgrade |
| Log | Protokoll | List of changes and events. | Verlauf (page-wide / seitenweit) |
| History | Verlauf | The log of one thing on its detail page. Protokoll eines einzelnen Dings. | – |
| Side panel | Seitenpanel | Since 0.88: a referenced thing opened on the right above the current page – its normal detail page; closing returns to where you were (UI rule 21). Ein verwiesenes Ding rechts über der aktuellen Seite, mit seiner normalen Detailseite. | Popup, Vorschau, Schnellansicht |
| Reference | Verweis | Since 0.88: the name of another thing as a link (or “Open” next to a selection) that opens it in the side panel; a ⚠ next to it leads to the cause of a problem. Name eines anderen Dings als Link ins Seitenpanel. | Link (in der Oberfläche) |

## Actions / Aktionen

| English | Deutsch | Meaning / Bedeutung |
|---|---|---|
| Announcement | Durchsage | Large text in the middle of the picture, optionally read aloud. |
| Ticker | Laufschrift | A message running along the bottom edge. |
| Emergency screen | Notfall-Vollbild | Red full-screen text over every layout until someone ends it. |
| Call | Aufruf | Calling a waiting person (number or name) to a destination – on screen with chime and speech, from the panel or the API (since 0.83). Eine wartende Person an ein Ziel rufen. |
| Queue | Warteschlange | The list of waiting people in the panel's calling card; in memory only, empty at midnight and after a restart. Liste der Wartenden, nur im Speicher. |
| Destination | Ziel | A room or counter people are called to, with the channels or channel groups that show the call. Raum oder Schalter, an den aufgerufen wird. |
| Announcement panel | Durchsage-Pult | Separate page (e.g. reception) that may only send announcements, tickers and emergencies. |

## Technical terms kept on purpose / Bewusst behaltene Fachwörter

| English | Deutsch | Where / Wo |
|---|---|---|
| Video stream | Videostream | The HLS output of a channel (stream mode). Only in the channel’s “Video stream” tab. Die Ausgabe eines Kanals. |
| Direct mode / stream mode | Direktmodus / Streammodus | How a device shows a channel: page in the device’s browser or finished video from the server. |
| Player image | Player-Image | The system image written to a Raspberry Pi or PC. |
| Compact image | Kompakt-Image | Since 0.86: system image for a Raspberry Pi 4/5 (4 GB or more) that is the server *and* shows a channel on its own HDMI output (device “This computer (HDMI)”, as with the installation ISO). Server und Anzeige auf einem Pi. |
| System partition A/B | Systempartition A/B | Since 0.86, compact image: the two read-only copies of the system; an update goes to the free one and is tried once before it counts. Die zwei schreibgeschützten Kopien des Systems; ein Update geht in die freie. |
| Island mode (own Wi-Fi) | Inselbetrieb (eigenes WLAN) | Since 0.98, compact image: the Pi runs without a router and without internet and permanently opens a Wi-Fi of its own; the opposite is *home network*. Der Pi läuft ohne Router und Internet und spannt dauerhaft ein eigenes WLAN auf; Gegenstück: *Heimnetz*. |
| Data partition | Datenpartition | Since 0.86, compact image: the writable part of the card with settings, media and the states before the update. Der beschreibbare Teil der Karte. |
| Main picture | Hauptbild | The picture at the top of the README: the real TV page of the current release placed into a photo of a room ([README rules](README-RULES.md), section 8). Neu je Release. |
| README rules | README-Regel | Fixed structure and limits of README.md/README.de.md ([README-RULES.md](README-RULES.md)); details live in the documentation ([docs/README.md](README.md): Get started, How-to, Reference, Understand / Loslegen, Aufgaben lösen, Nachschlagen, Verstehen). |

## Kept on purpose / Bewusst so belassen (since 0.68)

- **Player** stays in *player image* and where the official YouTube or TV app is meant (“official player on the TV”).
  *Restart playback* (Wiedergabe neu starten) restarts the player software on a device.
- **Stream** alone still names the output of a channel where the context is clear (*Restart stream*, *stream mode*,
  *stream from the server*, *stream port*). Live videos from YouTube are never called “stream” in the admin page.
- Internal IDs in code, API and MCP (`player`, `streams`, `kategorie`, `category`) do not change, so existing
  automations and AI assistants keep working. Since 0.73 the same for playlists: internally still `galerie`
  (`/api/galerie…`, element type `galerie`, MCP `list_gallery`).
- **Playlist** in the radio import (M3U/PLS) means the file format, not the thing under Media › Playlists.
