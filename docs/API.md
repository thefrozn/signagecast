# SignageCast REST API (`/api/v1`, since 0.80)

Your own programs and automations (Home Assistant, Node-RED, scripts) read and change SignageCast content over a
versioned REST API. *Deutsch: siehe unten.*

**Scope:** exactly what the [MCP server](MCP.md) offers – channels (TVs), layouts and their versions, templates, ticker,
layout override, announcements, media library, own media, playlists, data sources, live videos and topics, clips,
radio, players (read only) and accepting waiting devices, the change log. Every endpoint calls the **same function** as
the MCP tool of the same purpose. Not available, on purpose: the emergency screen, updates, backups, player commands,
accounts, credentials and secrets.

## Switch it on

1. **Settings → Accounts & access → API for your own programs → Switch the API on.** It is **off** on new and on
   existing installations.
2. **Create token:** name, right (*read only* or *read and write*), expiry date (optional). The token
   (`sct_…`) is shown **once** – copy it then. SignageCast keeps only its SHA-256; *Revoke* refuses it at once.
3. Address: `https://<IP>:19090/api/v1/…` – the admin port, **https only**. The certificate is self-signed (the same as
   for the panel, `/var/lib/signagecast/tls/`); copy it to the calling computer and use `--cacert`, or `-k` for a
   quick test in your own network.

**Not in Docker/Podman:** there port 19090 speaks http (TLS is done by a reverse proxy), so the API is not offered.

## Rules

- Header `Authorization: Bearer <token>` on every request; the description `/api/v1/openapi.json` needs no token
  (only an API that is switched on).
- JSON in, JSON out. Success: `{"daten": …}`. Lists come in pages: `?seite=1&pro_seite=50` (max 200), answer
  `{"daten": [...], "seite": 1, "pro_seite": 50, "gesamt": 123}`.
- Errors always look the same: `{"fehler": {"code": "…", "text": "…"}}` – `400` invalid input, `401` token missing,
  invalid or expired (`token_fehlt`, `token_ungueltig`, `token_abgelaufen`), `403` read-only token (`nur_lesen`),
  `404` unknown address or API off (`api_aus`), `405` wrong method, `429` too many requests (`Retry-After: 60`).
- At most **120 requests per minute per token**; wrong tokens are slowed down per address (20 per minute).
- Every change is in the change log as **“API &lt;token name&gt;”**.

## Resources

| Resource | Addresses |
|---|---|
| Status | `GET /status` |
| Channels | `GET /kanaele` · `PUT /kanaele/{tv}/layout`, `…/zeitplan`, `…/karussell`, `…/video`, `…/ton`, `…/themen` · `GET /kanaele/{tv}/vorschau` |
| Short-term | `POST`/`DELETE /laufschrift` · `POST`/`DELETE /layout-vorrang` · `POST /durchsagen` |
| Layouts | `GET`/`POST /layouts` · `GET`/`PUT`/`DELETE /layouts/{id}` · `GET /layouts/{id}/versionen` · `POST /layouts/{id}/wiederherstellung` · `GET /layout-format` · `GET /animationen` (seit 0.91 `?group=magisch`) · `PUT`/`DELETE /layouts/{layout}/elemente/{element}/animationen/{kind}` (seit 0.90; DELETE ohne Effekt entfernt) · `GET /vorlagen` · `POST /vorlagen/{template}/layouts` |
| Media | `GET /medien` · `PATCH /medien/{id}` · `POST /dateien` · `POST /bilder` · `GET /eigene-medien` · `PATCH`/`DELETE /eigene-medien/{id}` |
| Playlists | `GET`/`POST /playlists` · `GET /playlists/{folder}` · `PATCH`/`DELETE /playlists/{id}` · `POST`/`DELETE /playlists/{…}/eintraege` · `PATCH /playlists/{playlist}/eintraege/{id}` |
| Data sources | `GET`/`POST /datenquellen` · `POST /datenquellen/aus-curl` · `PATCH`/`DELETE /datenquellen/{id}` · `GET /datenquellen/{id}/daten` · `POST /datenquellen/{id}/abruf` |
| Google (since 0.89) | `GET /google` (only whether a key is saved – never the key – and this month's requests with *stay free*) · `PUT /google/schluessel` `{"key": "…"}` (set, empty = remove; token *read and write*) |
| Live videos | `GET`/`POST /live-videos` · `PATCH`/`DELETE /live-videos/{id}` · `GET`/`POST /live-videos/themen` · `PATCH`/`DELETE /live-videos/themen/{id}` · `GET`/`PATCH /live-videos/einstellungen` · `POST /live-videos/suche` |
| Clips | `GET`/`POST /einspieler` · `PATCH`/`DELETE /einspieler/{id}` · `POST /einspieler/{id}/wiedergabe` |
| Radio | `GET`/`POST /radio` · `GET /radio/suche` · `DELETE /radio/{id}` |
| Devices | `GET /geraete` · `GET /geraete/wartend` · `POST /geraete/annahme` |
| Change log | `GET /protokoll` |
| Playback reports (since 0.84) | `GET /wiedergabe` – plays, total time and complete plays per file; filters `from`, `to` (YYYY-MM-DD), `tv`, `group`, `file`, `tag`, `kind`, `limit`. Read only |
| Calling (since 0.83) | `GET`/`POST /aufrufe` · `POST /aufrufe/{id}/aufruf` · `POST /aufrufe/{id}/erledigt` · `DELETE /aufrufe/{id}` – queue **without names**; `POST /aufrufe` takes `number`, `target`, `call_now` and (API only) `name`, `salutation`. Example and privacy: [CALLING.md](CALLING.md) |
| Server (since 0.86) | `GET`/`PATCH /server` – hostname and stream mode (changing only on the compact image); since 0.98 also network mode and clock status, read-only |
| USB drives (since 0.87) | `GET`/`POST /speicherorte/usb` · `DELETE /speicherorte/usb/{id}` – connected drives and USB storage locations (`uuid`, `name`, `write`); only on the installation ISO and the compact image. Other storage locations (with passwords) are not part of the API |
| Channel groups (since 0.82) | `GET`/`POST /kanalgruppen` · `PATCH`/`DELETE /kanalgruppen/{id}` · `POST /kanalgruppen/{group}/sammelaktion` (bulk action: `action` layout, schedule, video or sound; `preview: true` only lists the channels). Ticker and announcements take `groups` as target |

Field names and types for each address: `/api/v1/openapi.json` (OpenAPI 3.1, generated from the code; `x-mcp-tool`
names the MCP tool behind it, `x-schreibt` marks changing endpoints). The fields are the arguments of that tool in
[MCP.md](MCP.md).

## Three examples

```sh
SC=https://192.168.1.50:19090/api/v1
TOKEN=sct_...                      # from Settings → Accounts & access

# 1. What is on the TVs right now? (read-only token is enough)
curl -sk -H "Authorization: Bearer $TOKEN" "$SC/status"

# 2. Ticker along the bottom of all TVs for 10 minutes (token with read and write)
curl -sk -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"text": "Doors open at 7 pm", "minutes": 10}' "$SC/laufschrift"

# 3. Put the layout "abend" on channel "tv" – first look at the layouts, page by page
curl -sk -H "Authorization: Bearer $TOKEN" "$SC/layouts?seite=1&pro_seite=20"
curl -sk -X PUT -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"layout": "abend"}' "$SC/kanaele/tv/layout"
```

---

## Deutsch

Eigene Programme und Automationen lesen und ändern Inhalte über die REST-API `/api/v1` – **genau mit dem Umfang des
MCP-Servers** (dieselben Funktionen; kein Notfall, keine Updates, Sicherungen, Player-Befehle, Zugänge oder Geheimnisse).

- **Einschalten:** Einstellungen → Konten & Zugang → *API für eigene Programme* (bei neuen und bestehenden
  Installationen **aus**). Dort **Token erstellen** (Name, *nur lesen* oder *lesen und schreiben*, Ablauf optional); er
  wird **einmal** angezeigt, gespeichert ist nur sein SHA-256, *Widerrufen* sperrt ihn sofort.
- **Adresse:** `https://<IP>:19090/api/v1/…`, **nur https** (selbst signiertes Zertifikat wie beim Pult). Im
  Docker-Container gibt es die API nicht (19090 spricht dort http).
- **Regeln:** `Authorization: Bearer <Token>`; Antwort `{"daten": …}`, Listen seitenweise (`?seite=&pro_seite=`, höchstens
  200); Fehler immer `{"fehler": {"code", "text"}}` mit 400/401/403/404/405/429; höchstens 120 Anfragen je Minute und
  Token; Änderungen im Protokoll als „API &lt;Name&gt;“. Beschreibung aller Adressen: `/api/v1/openapi.json`.
- Die drei Beispiele oben gelten unverändert.
- **Wiedergabeberichte (seit 0.84):** `GET /wiedergabe` – Anzahl, Gesamtdauer und vollständige Wiedergaben je Datei, Filter
  `from`, `to` (JJJJ-MM-TT), `tv`, `group`, `file`, `tag`, `kind`, `limit`; nur lesen.
- **Aufruf (seit 0.83):** `GET`/`POST /aufrufe`, `POST /aufrufe/{id}/aufruf` (`again` = erneut), `POST /aufrufe/{id}/erledigt`,
  `DELETE /aufrufe/{id}` – damit eine Praxissoftware Aufrufe anlegt und auslöst (`name`/`salutation` nur über die API;
  gelesen werden Namen nie). Beispiel und Datenschutz: [AUFRUF.md](AUFRUF.md).
- **USB-Datenträger (seit 0.87):** `GET`/`POST /speicherorte/usb`, `DELETE /speicherorte/usb/{id}` – angeschlossene
  Datenträger sehen, als Speicherort eintragen (`uuid`, `name`, `write`; ohne `write` nur lesend) oder entfernen. Nur auf
  Installations-ISO und Kompakt-Image; Speicherorte mit Passwort gehören nicht zur API. `GET`/`PATCH /server` (seit 0.86):
  Hostname und Streammodus, seit 0.98 auch Netzwerk-Modus und Uhrzeit-Status (nur lesen).
- **Kanalgruppen (seit 0.82):** `GET`/`POST /kanalgruppen`, `PATCH`/`DELETE /kanalgruppen/{id}` und die Sammelaktion
  `POST /kanalgruppen/{group}/sammelaktion` (`action` layout, schedule, video oder sound; `preview: true` nennt nur die
  betroffenen Kanäle). Laufschrift und Durchsage nehmen `groups` als Ziel. Gruppen vererben nichts – die Sammelaktion
  schreibt in jeden Kanal. Ein Token hat wie bisher *nur lesen* oder *lesen und schreiben* (keine Kanal-Beschränkung).
