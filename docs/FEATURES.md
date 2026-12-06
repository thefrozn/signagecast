# SignageCast – features

[README](../README.md) · [Documentation](README.md) · [Deutsch](FEATURES.de.md)

SignageCast shows clock, weather and – if you like – values from **Home Assistant** next to a large window with **live
nature and wildlife cams**, always from a place where it is daytime. You design the screen in a **drag-and-drop editor**
and manage everything in the browser, also from your phone. A small Linux container draws the page and streams it to the
TV as video, or a Raspberry Pi or PC at the TV shows it directly.

Made for living rooms, waiting rooms and company receptions. Self-hosted, no cloud, no account – free to use, source available.

## Overview

<table>
<tr>
<td valign="top" width="50%">

**The screen**
- Live window to the world: YouTube live cams that rotate and skip bad streams by themselves
- Clock, weather and forecast worldwide (MET Norway), official severe weather warnings for Germany (DWD)
- Backgrounds that follow the real sun at your location
- [Templates for many places](TEMPLATES.md): living room, waiting room, reception, menu board, shopping centre,
  hospital, hotel, gym, canteen, picture frame and night

</td>
<td valign="top" width="50%">

**Content**
- Layout editor with live preview: drag elements from a bar, select several, align, zoom; notes on text that is too
  small or has too little contrast – or let an AI build a layout
- Home Assistant values, own JSON/RSS sources (assistant: pick values by clicking), charts, calendars
- IP cameras, web pages, PDFs, internet radio, clips at fixed times
- Messages, announcements and a red emergency screen on all TVs

</td>
</tr>
<tr>
<td valign="top">

**Devices**
- Any TV browser that plays H.265 – just open one address
- Raspberry Pi or PC from a ready image, managed centrally
- Direct mode: the device shows the page itself, no encoding on the server
- Offline copy: if the server or the network fails, the player keeps showing its last layout – also after a cold start ([details](PLAYER.md#offline-copy-since-051))
- Browser device: a secret link for a smart TV or kiosk browser
- Samsung signage displays and TV browsers: open `…:8890/samsung`, the device shows a code – accept it in the admin ([details](PLAYER.md#samsung-displays-and-tv-browsers--pairing-by-code-since-070))
- Devices at another site through Tailscale or Headscale ([REMOTE.md](REMOTE.md))

</td>
<td valign="top">

**Operation**
- **Works offline:** no cloud, no account; without internet the screen shows your own media or a calm picture
- **Installation ISO** for a computer of its own, optionally with the picture via HDMI
- Admin in Cockpit, German and English, with a to-do list
- Signed updates that roll back by themselves
- Backup and restore, notifications via Telegram, e-mail or Home Assistant
- Rendering runs only while someone watches
- Picture check, calm fallback when the internet is gone, change log and layout versions

</td>
</tr>
</table>

<details>
<summary><b>All features in detail</b></summary>

- **Live window to the world** – fixed and automatically discovered YouTube live streams (safari, sea, birds, bears;
  also cities, beaches, mountains, harbours, airports, trains, space and natural wonders – switch on what you like),
  rotating every few minutes, only where it is daytime. Bad streams (not starting, buffering, frozen, low resolution)
  are skipped; favourites can be protected, unwanted ones rejected. For private use – see
  [YouTube and commercial use](LEGAL.md#youtube-and-commercial-use).
- **Layout editor** – clock, date, weather, forecast, rooms, tiles with any Home Assistant value, live video, radio,
  free text and ticker, logo, camera, calendar / waste collection, messages from Home Assistant. Conditions (“only show
  when …”), fonts, colours, 9 text positions. The canvas shows the **real TV page as live preview** before saving;
  elements come from a bar (click or drag), several can be moved, aligned and distributed together, undo/redo and
  shortcuts. Each element's settings are split into *Content*, *Look* and *When* with a short help per field; zoom up to
  200 %. **Notes (⚠)** mark text that is too small to read from 3 m, low contrast or content that does not fit.
- **Your own data sources** – any JSON API, RSS/Atom feed or picture address, fetched at your interval (paste a `curl`
  command, pick values by clicking in the response). Elements: value, list / feed (also as ticker), picture, gauge,
  countdown, QR code, placeholders like `{source:path}` in any text.
- **Cameras, charts, calendars, web pages** – IP cameras (RTSP, HLS, MJPEG; e.g. the doorbell only when it rings),
  history charts, calendars from iCal addresses or uploaded .ics/.csv files, web pages live or as a regular screenshot.
- **Templates for many places** – 16 ready layouts: Standard, Large video, Video only, Info without video, *Window to
  the world*, *Gallery full screen*, Night, *Practice – calm*, *Practice – info*, *Company – corporate design*, *Snack
  bar – menu board*, *Shopping centre – info*, *Hospital – lobby*, *Hotel / guest house – lobby*, *Gym / sports club* and *Canteen – weekly
  menu*; each one a starting point you change in the editor ([pictures](TEMPLATES.md)).
- **Lists** – menus with prices, opening hours, directories with floors: typed in the editor or from a CSV file.
- **Backgrounds by time of day** – picture sets for sunrise, day, sunset and night, weather pictures, slideshow or your
  own pictures.
- **Internet radio** – own streams or suggestions for your location; or the original sound of the cams. In public or
  business places you need a music licence (e.g. GEMA) – see [YouTube and commercial use](LEGAL.md#youtube-and-commercial-use).
- **Clips at fixed times** – e.g. *tagesschau in 100 Sekunden* on the hour.
- **Several TVs** – each with its own address, layout, schedule, sound and topics.
- **Live videos** – one area for the collection (list with panel), topics with search words, automatic stream search
  and rules, clips.
- **Raspberry Pi as device** (experimental) – a ready SD card image per screen (Wi-Fi included, hotspot with QR code
  as fallback) or one image for many Pis with a pairing code; status, screenshot, TV on/off via HDMI-CEC, rotation,
  updates; optional terminal in the browser. [PLAYER.md](PLAYER.md)
- **PC as device** (experimental) – a PC or thin client (x86-64, UEFI, Secure Boot may stay on) starts from a USB stick
  and shows the page itself. [PLAYER.md](PLAYER.md#pc-as-player-since-036-experimental)
- **Messages and notifications** – DWD warnings as an element (Germany only; weather itself works worldwide via MET Norway); banners from other systems via a webhook; notifications
  when a TV fails, an update or backup fails or Home Assistant is disconnected.
- **Elements with a period** – e.g. “Closed from 23 Dec to 2 Jan” appears and disappears by itself.
- **Emergency screen and announcement panel** – a red full-screen message on all TVs; a separate reception page that
  sends calls like “Mrs Baker, please go to room 2”, read aloud offline (Piper) – and, if allowed, ticker messages,
  a layout for a while and switching TVs on/off.
- **Energy saving** – schedules switch a TV to night mode or black, and really off and on via Home Assistant.
- **Offline mode** – no cloud and no account; everything runs on your own server. Without internet the video window
  shows your own media or a calm picture by time of day (no error on the TV), values keep their last state. **Offline
  copy** (since 0.51): devices in direct mode keep showing their last layout when the server or the network fails –
  also after a restart – and mark it with a small crossed-out globe ([details](PLAYER.md#offline-copy-since-051)).
- **Installation ISO** (since 0.52) – for a mini PC or old laptop without Proxmox: the official Debian 13 installer with
  preset answers on a USB stick (UEFI, Secure Boot may stay on); optionally the computer shows a channel itself via
  HDMI ([details](INSTALL.md#own-computer-installation-iso)). Not tested on many real computers yet.
- **Built to run unattended** – when the internet is gone the video window shows your own media or a calm picture
  instead of an error; a picture check notices a black or frozen TV and repairs it (reload, restart, notify).
- **Side panel** (since 0.88) – a click on a referenced thing (channel, layout, playlist, data source …) opens its
  normal detail page on the right above the current page; closing keeps unsaved work. A ⚠ next to it leads straight to
  the cause of a problem. Keys of other services (YouTube, Telegram, Tailscale/Headscale) link to exactly where you
  create them and can be tested with a real preview.
- **Google reviews** (since 0.89) – reviews of your place from Google Maps through the official Places API (New) with your
  own key: search the place, approve review by review, show them one after another with stars, author, “Google Maps” and
  a QR code. Only live and only in memory (Google allows storing only the Place ID), fetched only while a screen shows
  them; the admin shows how many requests per month this can cost (1,000 free).
- **Change log and layout versions** – who changed what and when (admin, panel, webhook, system – never values); the
  last 10 versions of every layout, also of deleted ones.
- **AI assistants via MCP** – Claude, Cursor, VS Code and other assistants manage layouts, TVs, tickers, pictures
  and streams, look at preview pictures; connect a computer with one click in the admin (Claude Desktop: a file to
  double-click), remove it any time; every change lands in the log ([MCP.md](MCP.md)). Since 0.60 also templates,
  data sources, files (PDF, media, playlists), topics, stream search, clips and radio – and `preview` returns the same
  readability notes as the layout editor (text size, contrast, fit).
- **Layouts from an AI** – copy the instructions with the complete [layout format](LAYOUT-FORMAT.md) into
  ChatGPT, Claude or Gemini and paste the answer; the import repairs what it can and tells you what.

</details>

## Templates for many places

<table>
<tr>
<td width="33%" align="center"><a href="templates/praxis.md"><img src="vorlagen/praxis-en.jpg" alt="Practice template"></a><br><sub>Waiting room</sub></td>
<td width="33%" align="center"><a href="templates/firma.md"><img src="vorlagen/firma-en.jpg" alt="Company template"></a><br><sub>Reception</sub></td>
<td width="33%" align="center"><a href="templates/imbiss.md"><img src="vorlagen/imbiss-en.jpg" alt="Menu board template"></a><br><sub>Menu board</sub></td>
</tr>
<tr>
<td align="center"><a href="templates/klinik.md"><img src="vorlagen/klinik-en.jpg" alt="Hospital template"></a><br><sub>Hospital lobby</sub></td>
<td align="center"><a href="templates/hotel.md"><img src="vorlagen/hotel-en.jpg" alt="Hotel template"></a><br><sub>Hotel lobby</sub></td>
<td align="center"><a href="templates/kantine.md"><img src="vorlagen/kantine-en.jpg" alt="Canteen template"></a><br><sub>Canteen</sub></td>
</tr>
</table>
<p align="center"><a href="TEMPLATES.md">All 16 templates – each with a moving picture and the elements used</a></p>

## Admin, offline and installation

<table>
<tr>
<td width="50%" align="center"><img src="tour/06d-editor-multi.jpg" alt="Layout editor with live preview, elements bar and three elements selected"><br><sub>Layout editor with live preview</sub></td>
<td width="50%" align="center"><img src="tour/04-overview.jpg" alt="Overview in the admin"><br><sub>Overview of all screens</sub></td>
</tr>
<tr>
<td align="center"><img src="tour/01c-tv-offline.jpg" alt="TV page on a device without server: last layout, calm picture instead of the live cam, crossed-out globe at the top right"><br><sub>Offline: the device keeps its last layout</sub></td>
<td align="center"><img src="tour/05g-server-hdmi.jpg" alt="New device dialog with the option This computer via HDMI"><br><sub>Installed from the ISO: picture via HDMI</sub></td>
</tr>
</table>

## Principles

Three goals rank equally – none is traded for another:

- **Rock-stable** – a screen runs for months unattended; every part restarts itself, updates roll back on failure.
- **Secure** – signed releases, secrets stay on the server, nothing listens that does not have to, no cloud needed.
- **Light** – runs on a small mini PC; every release is measured (CPU, memory, lost frames) before it is published.
