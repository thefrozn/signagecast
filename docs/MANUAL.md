# SignageCast – manual and FAQ

[← README](../README.md) · [installation](INSTALL.md) · [hardware](HARDWARE.md) · [how it works](HOW-IT-WORKS.md) · [tour](TOUR.md) · [templates](TEMPLATES.md)

This manual explains the daily use of SignageCast. Installation is described in [installation](INSTALL.md).

---

## 1. The idea in one paragraph

SignageCast renders a web page per TV on the server (Chromium in a virtual screen), encodes it as a video stream and
serves it via HLS. The TV only opens one address (`http://<IP>:8888/<tv>`) – a browser, a media player app or
Home Assistant can show it. Everything you configure in the admin page (layouts, data, streams, radio) is drawn into
that video, so the TV needs no app, no login and no updates.

## 2. How the admin page is organised

Since 0.65 the admin page follows four simple ideas (details for developers: [UI rules](UI-RULES.md)):

- **The menu lists things.** Each menu item is something you create and look after: channels, devices, layouts, data
  sources, media, live videos and radio stations. Click one and you see the list; click an entry and you see its details.
- **Settings are tiles.** Everything you set up once for the whole server is under **Settings** at the right end of the
  menu – one tile per topic, each with one sentence and its state (e.g. “connected”, “2 accounts”).
- **Actions sit in the header.** **📢 Announcement** and **⚠ Emergency** are always at the top right, on every page.
  The emergency button turns red while an emergency screen is shown.
- **Rare things are folded away.** Options you seldom need are under “Advanced”; open it only when you need it.

| Menu item | Second level | What you do there |
|---|---|---|
| **Overview** | – | To-do list (problems first, then tips; entries can be hidden), state of every channel and what it plays, viewers, CPU/RAM, time check, Home Assistant |
| **Channels** | Channels · Groups | A **channel** is what a TV shows. The list is a table with state in plain words, its devices (online/offline) and the last change; *Open* shows the channel with tabs *Overview* (state, devices, quick actions such as *Reload TV page*, *Restart stream*, a fresh picture), *Display & schedule* (with *On/off via Home Assistant*), *Live video*, *Sound*, *Video stream* (technical options) and *History*. *Delete* is at the bottom and says where the channel is still used. Since 0.82 **Groups**: channel groups (see below) |
| **Devices** | – | The players at the TV – Raspberry Pi, PC or browser device ([PLAYER.md](PLAYER.md)). The list shows state in plain words, the channel and the last change; *Open* shows tabs *Overview* (status, picture, commands), *Remote management*, *Settings* and *History*; *Remove* at the bottom. *+ New device* creates images and pairs players. Since 0.70 a device that shows a code (Samsung display/TV or any TV browser at `…:8890/samsung`, Pi with the pairing image) appears on top as *New device waiting* – compare the code, *Accept* or *Decline* |
| **Layouts** | – | Tiles with a preview, state, where used and last change; *Edit* opens the designer, the tabs *Overview* (preview, usage, copy, export, versions) and *History* sit next to it; *Delete* at the bottom (not while a channel uses the layout) |
| **Data sources** | – | Every source as a row with state and last value; an assistant for JSON APIs, feeds, iCal, CSV (also as uploaded file) and cameras |
| **Media** | Files · Playlists · Clips · Playback | Since 0.72 **Files** is the media library: all pictures, videos and PDFs in one table with preview, type, state (*playing*, *until …*, *from …*, *expired*), where used and date; filter by search, type, state and tags; *Edit* opens the row (name, tags, valid from/until, video window on/off, duration, add to a playlist, delete everywhere); playlists as a table – open one for *Overview*, *Pictures & pages* and *History*; clips as a table – open one for *Overview* (*Show now*), *Settings* and *History* |
| **Live videos** | Collection · Topics | Search state and *Search now* above the list of all live streams – click one for details on the right; topics (edit, create, switch on/off, search terms) |
| **Radio stations** | – | Your stations, suggestions for your location, search by name |
| **Settings** | tiles | General · Home Assistant · Notifications · **Accounts & access** · AI assistants · Storage locations · Announcement panel · Live videos (nightly search, minutes per stream, daylight, blocked words, YouTube API) · Remote sites · **System** (health, updates incl. the player images for new devices, backup, log) |

**Accounts & access** collects every way to log in to SignageCast: the admin login, the accounts of the announcement
panel, the computers of AI assistants and the webhook key. Keys for other services (Home Assistant token, Telegram,
SMB/WebDAV passwords, YouTube API key, Tailscale) stay with their connection; the tile links to them.

**Encryption (https, since 0.96):** panel, webhook and MCP also work encrypted over `https://<IP>:8890` – the same port,
the same own certificate as the admin on 19090. Accounts & access → *Encryption (https)* shows its **fingerprint
(SHA-256)**: on the first visit the browser warns about the own certificate; compare the fingerprint in the certificate
details, then accept. There is also the switch **Block http for panel, webhook and MCP** (off by default): afterwards
only https addresses work – webhooks and links with http, and AI assistants over http (Claude Code, Cursor, VS Code),
stop working; Claude Desktop connects encrypted anyway. **Devices and TV pages always keep using http** and are never
affected. Docker without a certificate: http only.

**Admin accounts (since 0.75):** under Accounts & access → *Admin: accounts* you add named accounts (name + password,
at least 8 characters) for the own admin at `https://<IP>:19090` – the same admin without Cockpit; the history shows
which account changed what. Setting a new password ends that account's sessions; the last account cannot be deleted. On Proxmox LXC, VM and ISO 19090 runs only once an account
exists – existing installations keep logging in through Cockpit as before; new installations get `tvadmin` with the
initial password (installation ISO since 0.81.1: with the password chosen in the installer). Docker/Podman: the former single password becomes the account `admin` (log in without a name as
long as it is the only account). **Since 0.76** the Cockpit menu entry “SignageCast” only shows the way to 19090
(button *Open admin*) and the accounts as soon as 19090 runs – that is where you set a new password if one is
forgotten; without an account everything stays in Cockpit. A backup *with credentials* contains the accounts on every
installation type (until 0.75 only on Docker); restoring it brings them back and starts 19090.

**Roles (since 0.77):** each admin account has a role – chosen when you add it and changeable in its row:

| Role | May |
|---|---|
| **Manage** | everything, including accounts, settings, storage locations, backup, updates, pairing and deleting devices |
| **Content** | channels, layouts, playlists, media, clips, data sources, radio, live videos, announcement, message, emergency; TVs on/off (screen, reload page) – a channel's Home Assistant fields view only (since 0.92.1) |
| **Read only** | view everything (including the live preview), change nothing – only the own password |

Accounts from 0.75/0.76 get *Manage*, so nothing changes for them. At least one account always keeps *Manage*
(it cannot be changed or deleted otherwise). A new role ends that account's sessions. The role is checked on 19090
before a request reaches the service; what a role may not do is answered with a clear message. Downloads with
secrets (backup file, AI file, player image) and the remote terminal are *Manage* only. Cockpit is the rescue way
and may do everything. Panel accounts and AI assistants keep their own rights.

**Channels per account (since 0.78; groups since 0.82, see [channel groups](#channel-groups-since-082)):** an account with *Content* can be limited to channels – in its row under
*Channels* (only shown with more than one channel; none ticked = all channels, as before). It then changes only these
channels (not add, delete or reorder channels), only layouts no other channel shows (in its layout, schedule or
carousel) and only clips that run only on its channels; announcement, message, layout override, emergency, TV on/off,
reload and device commands go only to its channels – “all channels” means *its* channels. Media, playlists, data
sources, radio and live videos are shared by all channels and stay allowed. Other channels and locked layouts and
clips stay visible with the note *View only*. A new channel list ends that account's sessions.

**📢 Announcement**: send an announcement or a ticker to chosen channels. **⚠ Emergency**: trigger and end the
emergency screen.

**Side panel (since 0.88):** where one thing refers to another (channels of a group, layout of a channel, channel of a
device, playlist of a clip, playlists of a file, the source of an element in the layout editor), the name is a link or
there is an **Open** button. A click opens that thing on the right above the page – its normal detail page, with your
role's rights. ✕, Esc or a click beside it closes the panel; you are back exactly where you were, unsaved changes below
stay. **Open fully** switches to the page itself; Ctrl/⌘-click does the same. A **⚠** next to a reference means the
thing has a problem – a click opens the cause directly (e.g. the storage location a data source reads from, or the
YouTube key in the settings). “To do” on the overview opens entries about a single device or storage location the
same way.

**Keys of other services (since 0.88):** fields for a YouTube API key, a Telegram bot or Tailscale/Headscale access
link to exactly the page where you create the key, with one sentence of guidance. **Test** fetches real data and
shows it (three live videos, the bot and chat, the tailnet) – or says exactly what is wrong, e.g. “key valid, but the
YouTube Data API v3 is not enabled in this Google project”.

Every page has its own address (e.g. `…/index.html#benachrichtigung`; since 0.88 also a single thing, e.g. `#fernseher/tv1`). Unsaved changes are marked on their card;
rarely needed options are folded under “Advanced”. On a new installation a short assistant asks for language,
location and (optionally) Home Assistant and shows the TV address.

## 3. Typical tasks

### More than animals: cities, beaches, space …
Live videos → Topics → **More topics**: cities & squares, beaches & coasts,
mountains & ski, harbours & ships, airports & planes, trains & railways, space & Earth, natural wonders. Each topic has
its own nightly search (only while it is switched on), sorts what it finds into its topic and takes the location
from the title (daylight rule as for animals; space and northern lights ignore it). On an update new topics start
**switched off**, so your rotation does not change until you switch them on. Per TV you can switch topics off again
under Channels → Live video → Topics.

### Live videos: overview, collection, automation (since 0.56)
**Live videos → Overview** shows how many streams are in the rotation, ready or dark on site, what each channel is
playing and which problems there are (*Show* opens the collection filtered). **Collection** lists all streams as rows:
name, topic, state in plain words (“dark on site · light in 5:05 h”, “paused after failures”, “blocked – failed too
often”) and a switch; the filter buttons narrow it down (*Playing*, *Ready*, *Dark on site*, *Problems*, *Off*, *Newly
found*). Click a row: on the right you change name, topic and location (or *Search place …*), *Show now*, *Don't count
failures* (formerly “protected”), keep a found stream permanently, see technical data and remove it – *Never suggest
again* (formerly “reject”) keeps the search from taking it in again. **Automation** joins the former *Live video search*
and *Rules* pages: playback (minutes per stream, daylight), search (time, how many, how long to keep) and under
*Advanced* blocked words and the location table with a test field (“recognised: Kruger → −24.5 / 31”). Old addresses
(`#suche`, `#video`) lead there.

### Data sources: list, assistant, values (since 0.57)
**Data sources** lists every source as a row: name, type, where it comes from, how often it is fetched, in
which layouts it is used (or *in no layout*), the **last value** (e.g. `value = 151`, “50 entries · first headline”)
and a light: green *up to date · 3 min ago*, amber *waiting for the first fetch*, red *Error: …* in plain words. The
switch turns fetching on or off; ⋯ has *Fetch now* and *Delete* (it names the layouts that would lose their values).
Click a row: on the right you see state, last and next fetch, *Used in*, *View values* (tap a value to see its path for
an element and the placeholder `{id:path}` for free text) and the settings.
**+ Add data source** opens an assistant in three steps: **What?** – tiles for news/feed, value from the web (JSON),
calendar, table (CSV), picture, camera and text, or *Try an example*; **Where from?** – name, address, uploaded file
or storage location, how often; **Values** – *Test* fetches once and shows the answer, tap the value you need. The
identifier, type, method, headers (API keys, marked *secret*) and POST body are under *Advanced*; it opens by itself
when a curl command brought headers (⋯ → *Import from a curl command …*).

### Google reviews (since 0.89)
Show reviews of your place from Google Maps – only the ones you approve.
1. **Key:** at the top of *Data sources* the card **Google** links straight to *Enable Places API (New)*, *Create API
   key* and *Google pricing*. Google needs a billing account even for the free usage. Paste the key, **Test** shows
   real reviews (of your first Google source, otherwise of a well-known place) or says exactly what is wrong (“Places
   API (New) not enabled in this project”, “no billing set up”, “key blocked for this API” …), then **Save**. A saved
   key is never shown again – not in the admin, not via MCP or the API – and no backup contains it; after restoring
   on a new server enter it again. Only *Manage* sets it.
2. **Source:** *+ Add data source* → **Google reviews** → search name and town (“Smith Bakery London”) and pick your
   place from the hits. Only Google's *Place ID* is stored. *Fetch again every* offers every 15/30 minutes, every hour
   (default), every 3/6/12 hours or **once a day**; the card and the form show how many requests per month this can
   cause at most – Google gives 1,000 per month for free, then USD 25 per 1,000. **Stay free** (on by default, card
   *Google*): SignageCast counts its requests per Google month (Pacific time) and stops asking Google at the limit (at
   most 1,000, lower if your Google account is used for other things too) until the next month – the reviews disappear
   until then. The card shows *This month: 37 of 1,000 free requests*.
3. **Approve:** open the source → **Approve reviews** → *Fetch reviews*. Google returns up to 5 reviews, chosen by
   relevance. Mark each *show* or *don't show* and **Save approval**. New reviews are marked *new* and never appear
   before you decide.
4. **Layout:** in the layout editor add **Google reviews** (group *Data*), pick the source. It shows one approved review
   after another (stars, text, author with picture, time), the place's average and count, “Google Maps” and “Selected
   reviews”, and optionally a QR code to the place.

**Only live, only in memory** (Google allows storing only the Place ID): the server fetches the reviews only while a
screen shows the element, at most once per interval, and keeps them in memory until the next fetch (with *once a day*
for up to 24 hours) – never on disk, not in backups,
not in the history of a chart, never on a Pi's card (player agent 2.4; Pis with an image before 0.78.1 do not update
their agent and show the element empty – install a new image). Without internet the element hides itself. Other
elements and placeholders cannot use Google sources.

### Edit topics or create your own (since 0.37)
Live videos → **Topics** (called *Categories* until 0.55) lists every topic with the number of its streams and where it is
switched off; the switch in the row turns it on or off for all channels. Click a row to change in the panel on the right:
- **Name** – empty keeps the built-in name (translated); own topics need one.
- **Group** – *Animals* or *More topics* (only decides where it is listed and which filters apply).
- **Switched on** – for all channels and, with several channels, per channel (the same switches as on the channel card).
- **Search terms** – up to 6, one per line; each is one YouTube request per nightly search. The search only runs while
  the topic is switched on for all channels. Animal topics can stay empty – the shared animal search (*Search for animals …*
  above the list) fills them.
- **Words in the title** – one must appear in the title of a found stream (regular expressions allowed). For animals
  they also sort the finds of the general animal search: the first matching topic wins, otherwise *Newly found*.
  When you save, found streams in *Newly found* are sorted again; a topic you set by hand on a stream stays.
- **Ignore day/night** – for things without daylight like space; optionally only for certain words in the title
  (northern lights).

**New topic** adds your own (e.g. lighthouses: search term `lighthouse live cam`, words `lighthouse`, `leuchtturm`).
Built-in topics can be **reset to default** but not deleted; unchanged ones follow improvements in updates. When you
delete your own topic you choose where its streams go; it disappears from all TVs.

### Switch the TV on and off via Home Assistant
Channels → *Switch via HA*: the TV's entity (`media_player`, `switch` or `remote`). When “black” starts in the
schedule the TV is switched off, when it ends switched on again (also for the emergency screen). Since 0.37:
- the card and the overview show whether the TV is **on, off or unreachable** according to HA (asked once a minute);
- **after switching on** SignageCast waits until the TV is ready (up to 90 s) and can **select a source** (media_player,
  e.g. `HDMI 2` where the player is connected – “Get sources from HA” shows the names) and then **open the TV page**:
  *LG webOS* (opens the browser with the TV address, integration “LG webOS TV”), *Android TV / Google TV / Fire TV*
  (integration “Android TV” with ADB; a kiosk app as default browser works best) or an *own HA service* – its data is
  JSON, `{url}` becomes the TV address and `{entity}` the entity (e.g. a script for Samsung TVs, whose standard
  integration cannot open web addresses);
- “Run now (test)” runs this immediately while the TV is on.

### Channel groups (since 0.82)
Channels › **Groups**: a **channel group** is a named selection of channels, e.g. “Waiting room” or “North site”; a
channel can be in several groups. A group **passes nothing on** – it is used for three things only:

1. **Bulk actions** (tab *Bulk actions* of a group): choose layout, schedule, video source/playlist or sound and the
   value, click *Preview* – it shows “affects N channels” and their names –, then *Apply* and confirm. The value is
   written to each of these channels; afterwards it belongs to each channel as before (changing one channel later only
   changes that one, a channel added to the group later gets nothing).
2. **Limiting accounts:** under Settings › Accounts & access an account with the role *Content* can be limited to
   groups as well as to channels. A channel added to one of its groups later is included right away; deleting a group
   takes its channels away from the account (it never gets “all channels” by that). A limited account only sees its own
   groups.
3. **Targets:** announcement, ticker and emergency screen can go to a group.

Only an account with the role *Manage* creates, changes and deletes groups. *Delete* (at the bottom of the group) keeps
the channels and names the accounts still limited to the group. Groups are kept in the database and are part of the
backup; the API (`/api/v1/kanalgruppen`) and MCP (`list_channel_groups`, `apply_to_channel_group`, …) offer the same.

### Show something different at night
Channels → *Schedule*: add a time range with another layout or “black”. A schedule always wins over the carousel.

### Rotate several layouts
Channels → *Carousel*: tick the layouts and set the minutes. Example: weather dashboard and photo layout every 5 minutes.

### Own pictures and videos instead of (or between) live cams
Media → Files → **+ Upload**: choose pictures, videos or PDFs, tick *Where should it play?* (video window and/or
galleries) and *How long?* (always, until Sunday, 1 week, 1 month or a date; *Start later, tags* for a start date and
tags). Then Channels → *Video source*: “own media” or “mixed” (every N-th item own media). Since 0.74 *Own media from*
chooses a **playlist** instead of all files marked for the video window – with its durations and time rules. Under
Media → Clips the source **Playlist** plays a playlist once at the set minutes (e.g. a short info block at :00 and :30),
then the rotation continues.

**Validity (since 0.72):** outside *valid from/until* no TV shows the file – not in the video window, not in a gallery,
not in the PDF element; it reappears by itself when the period starts. **Video conversion:** videos the browser cannot
play reliably (phone videos in H.265/MOV, MKV, AVI, 4K) are converted to H.264 (at most Full HD) in the background –
low priority, one at a time, the original is deleted afterwards. Switch it off under Settings → System → Health →
*Convert videos* (then H.265 is rejected as before).
Since 0.61 a single layout can do this too: select the video window → *What to show* → “own media only (no YouTube)”.
The business templates (practice, company, hotel, gym/club) come set this way. **YouTube allows private, non-commercial
use only** – in business or public places show own media or clear the rights yourself (see the README). Sound in
public (radio, original sound, clips, own videos) needs a licence from your music rights organisation (GEMA, PRS, ASCAP …).

### When the internet is gone (since 0.38)
Nothing to set up. If YouTube is not reachable (checked once a minute, two failures in a row), the video window shows
all your own media in a loop – upload a few calm pictures under *Media* for this – or, without media, a calm picture
matching the time of day. Clips from a playlist still run at their minutes (since 0.81), clips from the net do not.
No error appears on the TV; streams get no strikes. Overview → *Internet* shows the state;
under Settings → Notifications the event *Internet not reachable* sends a message (via Home Assistant it arrives right
away, Telegram/e-mail usually only with the all-clear, which names the period).

### A TV shows only black or a frozen picture (since 0.38)
SignageCast checks every running TV every 2 minutes on a tiny grey copy of the captured picture. Black three times in a
row (unless the schedule says black) or no change three times in a row although the layout shows a clock: first the
TV page is reloaded; if it happens again the playback is restarted and a notification is sent (event *TV failure*).
Layouts without a clock may stand still (e.g. only text or a picture). TVs in direct mode (player shows the page
itself) are not checked this way.

### The server or the network fails (since 0.51)
Players in **direct mode** with an image from 0.51 on keep showing their last layout with the last values from their
offline copy – also after a restart without network. Live videos, cameras and radio are replaced by own media or a
calm picture, a crossed-out globe stands at the top right. **Announcements and the emergency screen do not reach these
screens until the connection is back**, and schedules stand still. Channels shown as a stream (TV browser, stream
mode) stop when the server stops. Size and state of the copy: *Devices* (card of the device), limit under
*+ New device → Advanced*. Details: [PLAYER.md](PLAYER.md#offline-copy-since-051).

### Undo a layout change, bring back a deleted layout (since 0.38)
Layouts → ⋯ on the layout → *Versions*: the last 10 versions with time and user; *Restore* replaces the layout (the
current one becomes a version), *Download* saves one as file. Below the layouts, *Deleted layouts* brings back
deleted ones.

### Live preview, guides and safe area in the layout editor (since 0.55)
Layouts → *Edit*: the canvas shows the **real TV page**, scaled down – background pictures and their motion,
see-through cards, fonts, lists, weather and values – and updates with every change, **before saving**. Live videos
appear as placeholders (so the preview costs the browser little). *View* switches between *Live preview* and *Sketch*
(the old boxes, also used on phones); *Time of day* shows the layout as in the morning, day, evening or night.
While moving or resizing an element, **guides** appear where its edges or centre line up with other elements or the
middle of the screen. *Safe area* marks the edge some TVs cut off (overscan) – keep important things inside.
The draft only lives in the server's memory for 30 minutes and is never shown on a TV until you save.

### Elements bar, several elements at once, shortcuts and notes in the layout editor (since 0.58)
**+ Element** opens a bar with all elements grouped by *Time & weather*, *Text & picture*, *Video & media*, *Data* and
*Home Assistant*. Click one and it lands on a free spot, or drag it onto the canvas where you want it.
**Select several:** Shift+click elements (on the canvas or in *Layers*) or drag a frame on an empty part of the canvas.
Drag or use the arrow keys to move them together; the panel on the right offers *Align* (left, centre, right, top,
middle, bottom), *Distribute evenly* (from three elements), *Duplicate* and *Remove*. A click on one of them without
moving selects only that one again.
**Shortcuts** (not while typing in a field): Ctrl+Z undo, Ctrl+Y or Ctrl+Shift+Z **redo** (also a button next to
*Undo*), Ctrl+D duplicate, Ctrl+C / Ctrl+V copy and paste (also into another layout), Ctrl+A select all, Del remove,
Esc deselect.
**Notes (⚠)** appear on an element and in a list under the toolbar when its text is small for reading from about 3 m
(main text under 18 px at 1080p), when text and an opaque background have little contrast (below 3:1), when content
does not fit, when an element is completely covered by another one, and when a layout has more than one live video.
They are measured in the live preview; in *Sketch* view only covering and videos are checked. Notes never block saving.

### Properties in tabs, Layout tab and zoom in the layout editor (since 0.59)
The panel on the right has two tabs: **Element** shows the selected element, **Layout** the settings of the whole
layout – background, picture area, colour scheme, cards, accent colour and font (before 0.59 the collapsed section
*Background & colours* above the canvas). Clicking an empty spot of the canvas or the *Layout* tab deselects and shows
the layout; *Element* is greyed out until you select one.
An element's settings are split into **Content** (what it shows: text, source, entity, options), **Look** (card,
position of the text, font, text colour, weight, position and size, plus colour, opacity and picture fit where an
element has them), **When** (period and condition – a ● on the tab shows that one is set) and, since 0.90,
**Animation** (see below). The tab you chose stays open when you select the next element and after reloading. **ⓘ** next to a field opens a short explanation below it.
**Animation** (since 0.90), like in PowerPoint: choose *Entrance*, *Exit* or *Emphasis*, then a tile – the 8 common
effects come first, above them *Recently used*; hovering a tile plays the effect on a small sample. *Show all* lists
every effect by kind with a search field. Each animation has a duration and a delay; *Advanced* sets the easing and
the repeat (off, a count, or endless – endless only for emphasis). *Play* shows the animation on the canvas, the live
preview plays it too. Entrance plays when the element appears (start of the layout, condition or period), emphasis
right after it, exit before the element is hidden by its condition, period or missing data – a layout change switches
at once. Effects marked *demanding* use blur, clipping or 3D; a short note such as “May stutter on Pi 3” or “Higher
server load in stream mode” appears only where a measurement showed it clearly (since 0.90: *Circle* and *Circle
(close)*, since 0.91 also the four *Magical* effects). In stream mode every running animation costs extra server time (measured: about half a core per channel
while it runs), so *endless* shows a note of its own; a single entrance or exit costs it only for its duration.
Direct mode and stream look the same.
**Magical** (since 0.91): four exit effects with particles – *Enchant* (shrinks in a circle with glitter), *Turn to
dust* (crumbles from right to left), *Puff of smoke* and *Burn away* (a glowing edge burns from the bottom up). They are
a group of their own under the common exit effects and in *Show all*; all four count as *demanding*. The element is not
copied as a picture: a mask hides it step by step while particles fly from the edge. If the device asks for reduced
motion, it simply fades out.
**Mood** (since 0.91, elements bar › *Media*): a calm, seamless clip – fireplace, campfire, fire bowl or candles (Full
HD, no sound, free stock videos, sources in `docs/LIZENZEN-STIMMUNG.md`). The server downloads a clip the first time a
layout uses it (2–10 MB, checked against a fixed checksum) and keeps it; until then, or without internet, the still
picture shows – never an error. *Sparks* lets sparks rise from the fire, also beyond the element (off by default; at
most 150 particles on a Pi, 400 otherwise). Players keep the clip in their offline copy.
**Seasonal decoration** (since 0.95, elements bar › *Text & picture*): pictures for the holidays (since 0.96 AI-generated
pictures with transparency, origin of each file in [LIZENZEN-DEKO.md](LIZENZEN-DEKO.md); the Christmas trees come from Microsoft Fluent Emoji, MIT licence) – group
**Christmas** (string of lights and fir garland as top border, hanging baubles, star, presents, candy cane, snowflake, fir branch for a top corner, Christmas tree in two styles) and **New Year** (fireworks, champagne glasses, streamers, the number of the new year in gold –
taken from the date). Group and object are chosen from tiles. Pictures are not recoloured – only the flat Christmas tree
takes the layout's accent or your own colour. *Motion* (on by default) lets lights and fireworks shimmer slowly, baubles
swing and the snowflake turn – never faster than three changes a second, and nothing moves when the device asks for
reduced motion. Borders repeat across the width and are never stretched. Mirror puts the fir branch into the other top
corner (hanging objects only mirror horizontally). When you insert it, the period is set for its group and **every year**: Christmas 1–26 Dec, New
Year 27 Dec – 6 Jan. **Every year** (tab *When*) works for any element: only day and month count, a period may run over
New Year, and a countdown then counts to the next date. **Snowfall** (side tab *Layout*): *off* (default), *light* or
*dense* – flakes in three depths fall over all elements but never over an announcement, a call or an alert; *only when
it snows outside* uses the weather at the location (no weather data, no snow). At most 60/120 flakes on a Pi and
120/250 otherwise. Snow costs up to about one CPU core more in the stream (measured 2026-12-29 with 1440p
capture; light and dense cost about the same – the full-screen layer is what costs). While snow is chosen, a small note
below the choice says so. Since 0.97 a **ticker** in the stream moves by exactly the same step per captured picture and
runs smoothly; with snowfall it runs freely as before. Existing layouts never get snow or decoration by themselves. The template **Holidays** uses all of it
([templates/feiertage.md](templates/feiertage.md)).
**Zoom** in the toolbar: *Fit* (as before), 50, 75, 100 (real size of a 1080p TV), 150 or 200 %; Ctrl+mouse wheel
over the canvas zooms around the mouse pointer. When zoomed, the canvas scrolls; dragging, the frame, guides and
arrow keys work as usual.

### Let an AI build a layout (since 0.38)
Layouts → *Create with AI …* → *Copy instructions*. Paste them into an AI (ChatGPT, Claude, Gemini …), describe your wish
at the marked place (“MY WISH: …”), copy the answer, then Layouts → *Paste text …* → *Apply*. SignageCast repairs what
it can and lists it (unknown elements, invalid values, pictures that are not here yet). Then open the layout, upload
pictures and choose Home Assistant entities. The format is described in [LAYOUT-FORMAT.md](LAYOUT-FORMAT.md) –
generated from the code, so it is always current.

### Let Claude manage the content (since 0.39)
SignageCast has an MCP server for AI assistants. Since 0.40: **Settings → AI assistants → Connect a computer** – for
Claude Desktop a file to double-click, for Claude Code, Cursor and VS Code a ready command or link. Each computer gets
its own access (*change content* or *only read*) that you can **remove** there at any time. Home network only.
Alternatively over SSH: `claude mcp add signagecast -- ssh -T tvadmin@<IP> signagecast-mcp`. The assistant can build
layouts, look at preview pictures, assign layouts and schedules, send tickers and announcements, upload pictures,
manage streams and data sources – not updates, backups, players or secrets. Details: [MCP.md](MCP.md).

### Own programs: REST API (since 0.80)
For your own programs and automations there is a REST API with the same scope as the MCP server:
**Settings → Accounts & access → API for your own programs** – switch it on (it is off by default) and create a token
(*read only* or *read and write*, optional expiry). The token is shown once; *Revoke* stops it at once. Address
`https://<IP>:19090/api/v1/…`, https only (not in the Docker container). Changes are logged as “API &lt;name&gt;”.
Details and examples: [API.md](API.md).

### Who changed what? (since 0.38)
System → *Log*: every change in the admin (with the Cockpit user), at the announcement panel, via webhook and by
SignageCast itself (updates, picture check, internet outages). Only kind and area, never values – no passwords, no
announcement texts. The last 500 entries; part of the backup.
H.265 videos are refused – convert them first, e.g. `ffmpeg -i in.mp4 -c:v libx264 -crf 20 -c:a aac out.mp4`.

### Severe weather warnings (Germany)
Layout → add the element **“Weather warning (DWD)”**. It shows the official warnings of the Deutscher Wetterdienst for
the configured location (Settings → General → Location), coloured by level (1 yellow, 2 orange, 3 red, 4 dark purple). Without a warning the element is hidden – or tick
“show also without warning”. The data are fetched every
10 minutes and only while a layout uses the element. Outside Germany there are no data.

### Put a short message on all TVs (webhook)
Settings → Announcement panel → *Message via webhook* → **Create new key**. The key is shown **only once** – store it, e.g. in a password
manager. Then any system in your network can send:

```sh
curl -X POST https://<IP>:8890/meldung -k \
  --pinnedpubkey "sha256//<pin>" \
  -H "Authorization: Bearer <key>" \
  -H "Content-Type: application/json" \
  -d '{"text": "The parcel service is at the door", "dauer": 120, "stil": "warnung"}'
```

| Field | Meaning |
|---|---|
| `text` | up to 300 characters; empty text removes the current message |
| `dauer` | seconds, 5 … 86400 (default 60) |
| `stil` | `info` (blue) or `warnung` (red) |
| `tv` | optional: only this TV (its id, e.g. `tv`); otherwise all TVs |

The banner lies above every layout (also above “black”) and appears within 15 seconds. Wrong keys are answered with
403 after a short delay; more than 20 requests per minute from one address get 429. Port: `SC_WEBHOOK_PORT`
(default 8890; Docker: publish it with `-p 8890:8890`). Since 0.96 the admin shows the example over https: `-k` accepts
the own certificate, `--pinnedpubkey` (the pin is shown with the new key) checks exactly this server's key instead.
`http://` keeps working unless http is blocked (Accounts & access); Docker without a certificate: `http://` only. Send
the key in the `Authorization` header – `?token=…` in the address still works, but the admin then shows a hint.

Home Assistant example (`configuration.yaml`; the key belongs in `secrets.yaml`):

```yaml
rest_command:
  signagecast_meldung:
    url: "https://<IP>:8890/meldung"
    method: post
    verify_ssl: false     # own certificate; the connection is still encrypted
    headers:
      Authorization: !secret signagecast_webhook
    content_type: "application/json"
    payload: '{"text": "{{ text }}", "dauer": {{ dauer | default(60) }}, "stil": "{{ stil | default("info") }}"}'
```

with `signagecast_webhook: "Bearer <key>"` in `secrets.yaml`, and in an automation:
`action: rest_command.signagecast_meldung` with `data: {text: "Doorbell", stil: warnung}`.

### Announcements from the reception
From the admin itself (since 0.49): **📢 Announcement** at the top right – text, channels, display time, read aloud;
the same page shows a ticker or the emergency screen.

Settings → Announcement panel: download a voice (German: Kerstin or Thorsten; English since 0.69.4: LJ Speech or Joe – once), add an account with a password and tick the
channels it may reach. At the reception open `https://<IP>:8890/pult` (since 0.96 shown like this; opened over http,
the panel offers a button to the encrypted address), log in, choose channels, click a template (the first “…”
is selected – type the name), tick “read aloud” and send. The call appears in the middle of the screen and is read
after a chime; because of the stream it takes about 6–10 seconds. Names are not stored (memory only, 2 hours).
Channels reachable by a panel account record real sound so that announcements can be heard.

Since 0.38 an account can get more rights (tick them at the account): **ticker message** (runs along the bottom of the
chosen TVs for 15 min – 12 h, optionally red), **switch layout for a while** (15 min – 12 h, before schedule and
carousel, switches back by itself) and **switch TVs on/off** via Home Assistant (TVs with a switch entity). The panel
shows what is currently set, with “switch back” / “end”. Every panel action is in the log (announcements without text).

### Playback reports (since 0.84)
Media › **Playback** shows what played how often and for how long: playlist entries, files in the video window and clips
(never live videos, radio, announcements or calls). Filter by period, channel, channel group, file, tag and kind; the table
sums per file (plays, total time, share played completely, last time); **Download as CSV** gives the single plays. In
Media › Files the opened row of a file says “played N times in the last 30 days”. In stream mode the server records (device
“Video stream”), in direct mode each device – Raspberry Pi and PC through their agent (2.3) also while the server is
unreachable, delivered later; browser devices keep them in the browser until delivered. On by default; switch off and set
how many days to keep (default 90, older entries are deleted at night) under Settings › System › **Log**. Reports are not
part of the backup (size). Also through the API (`GET /api/v1/wiedergabe`) and MCP (`get_playback_report`).

Good to know: every picture/page shown and every video or clip played counts once, also the same file again in the next
round; the pages of one PDF count as one play. *Complete* means a picture was shown for its full duration or a video played
to its end – interrupted (layout change, next item early) it is not complete. In stream mode the server counts once per
channel while its stream runs – also when only the admin's live preview or someone else in the network watches. A report
keeps the file name it had (also after the file is deleted) until it is removed after the keep time; mind that for file
names with personal data. Switched off, new reports are dropped; existing ones stay until their keep time. At most 200
reports per device and minute are accepted (devices deliver the rest later); a device reports the channel
of the time of playing, but only a channel it actually had – never another one; a CSV holds the newest 100,000 rows (choose a
shorter period for more). Size: roughly 250 bytes per play.

### Calling patients or customers (since 0.83)
For practices and counters: a **queue** in the announcement panel, calls to a **destination** (room/counter) on the screen
– element **“Calling (waiting room)”** with the last calls, optionally a few seconds full screen – with chime and speech.
Set up under Settings › Announcement panel › **Calling** (on, display: number only / surname with title / full name,
destinations with their channels or channel groups, full screen seconds) and give the reception's panel account the
right **“may use calling”** (Accounts & access). Practice software can add and call entries through the API. **Names stay
in memory only** (never in database, files, log or backup; the queue is empty at midnight and after a restart), MCP never
sees names, and without the server there are no calls. Details and a privacy section for your data protection officer:
[CALLING.md](CALLING.md).

### Show a web page that forbids embedding
Many sites (news, dashboards, timetables) refuse to be embedded – the *Check* button in the layout editor tells you.
Set the web page element's **Display** to **Screenshot**: SignageCast loads the page itself and shows a fresh picture
every *reload* minutes (0 = hourly). Zoom and crop work as with live pages. Limits: no motion or video, no login, and
cookie banners stay visible – pick a page or a direct sub-page without a banner if possible. Each picture costs about
2–5 seconds of CPU for Chromium, so intervals of 5 minutes or more are sensible.

### Show a PDF (price list, menu, presentation)
Add the element **PDF (page by page)** and upload the file (up to 50 pages; export PowerPoint or Word as PDF first).
SignageCast converts every page into a picture once; the element shows them one after another, *seconds per page*
apart. Pages change by the clock, so several TVs turn pages together. *Fit* shows the whole page, *fill* crops it. A new
upload replaces the file in this element only – save the layout afterwards.

### Menu, opening hours, directory (list, since 0.53)
Add the element **List (menu, times, directory)** – or start from one of the templates *Snack bar – menu board*,
*Practice – info*, *Hospital – lobby*, *Canteen – weekly menu* ([all templates](TEMPLATES.md)). Each row has a text, a
small extra line below (description, allergens, room), a value on the right (price, time, floor), an optional icon and
*highlight* (accent colour); up to 20 rows in 1–3 columns. To maintain the rows in a file instead, choose a data source,
e.g. an uploaded CSV with the columns `text`, `info`, `wert` – other column names via placeholders like `{Dish}`.

### Playlists: pictures, PDFs and videos one after another (since 0.73; galleries since 0.45)
**Media → Playlists** (until 0.72 *Galleries* – existing galleries became fixed playlists by themselves, nothing to do):
create a playlist (e.g. “Notices”, “Menu”) and choose how it is filled under *Overview → Playback*:

- **Fixed** – your own entries in your own order: drag pictures (JPG, PNG, WebP, GIF) and PDFs onto the *Entries* tab, choose
  files or a whole folder, or take them *From files* (pictures, PDFs and – since 0.73 – **videos** already under
  Media → Files); from a phone use the file picker (iPhone photos arrive as JPG). Drag thumbnails to change the order,
  tick several to remove them. **Click an entry** to set its **duration** (pictures and PDF pages; videos always play their
  own length), **valid from/until**, **weekdays** and **time from–to** (may pass midnight, e.g. 22:00–06:00). An entry
  plays only if its file is valid as well (Media → Files).
- **Automatic** – every valid file under Media → Files with a **tag** (e.g. `#menu`), sorted by name, newest first or
  random. New files with the tag appear by themselves; set tags on the file.

*Duration per picture / per PDF page* on the overview applies to all entries without their own duration; empty = the
element's *seconds per picture*. Photos are scaled down to at most 3840 × 2160 when uploaded and only this version is
kept; PDFs become one picture per page. Limits: 50 MB per photo, 100 MB per PDF, 1000 files per playlist, and the limit
for all playlists (default 5 GB, adjustable on the same page). Videos stay in the media library and do not count.

In the layout add the element **Playlist (pictures, PDFs, videos)** and choose the playlist – or start from the template
**Galerie Vollbild** (full screen). Options: *seconds per picture* (3 s–60 min, unless the playlist sets a duration), *fit*
(whole picture, border black or the blurred picture behind) or *fill* (crop), order *as in the playlist*, *by name*,
*newest first* or *random* (new shuffle every round), change *cross-fade* or *cut*. Everything changes by the clock, so all
TVs show the same; videos play muted and in step. New entries and changed times appear without saving the layout. A
playlist can also be the **background** of a layout (Background → “Playlist (slideshow)”, pictures only). The files stay on
this server only and are **not part of the backup** (the playlists with their settings are) – keep your originals. Players
without the server (offline copy) show the pictures and PDFs of a playlist and, since 0.74, its videos too (if space is
short, videos drop out first).

**Since 0.74:** *When nothing plays* (Overview → Playback) names a **fallback playlist** for times when no entry is valid
– otherwise the element is hidden. The tab **Timeline** shows the next 14 days in half hours: blue = entries play,
light = gap (then the fallback plays).

### Compact image: server and display on one Raspberry Pi (since 0.86)
On the compact image (see [installation](INSTALL.md#compact-image-raspberry-pi-4-and-5)) **Settings → System → Health**
has the card **Compact image**: the **hostname** (also `<name>.local` in the home network), the switch **stream mode**
(off by default: all devices run in direct mode; on means high load on the Pi, at most one channel in Full HD, may
stutter – also needed for RTSP cameras and Pi 3/Zero 2 W players) and the state of clock and power supply. The overview
warns under “To do” while the clock is not synchronised (schedules stay at the last valid state) and when the Pi reports
under-voltage or throttling (notification event “Raspberry Pi: under-voltage or throttling”). Video conversion runs on
one core with the lowest priority so the display at the HDMI output always goes first.

**Without a router (island mode, since 0.98):** **Settings → Network** (only on the compact image) switches between *home
network* and *own Wi-Fi*. Step by step, forgotten Wi-Fi password and clock:
[Raspberry Pi](install/RASPBERRY-PI.md#running-without-a-router-island-mode-since-098). While the time is unknown, a hint
says so at the top of the admin; logging in with *Manage* or *Content* sets it (never *Read only*). If the clock differs by
more than two minutes from your phone later, the hint offers **Take the time from the phone**. Time from the internet, from
a real-time clock or from an earlier login is never overwritten by a login. In the home network nothing changes.

### Storage guard (since 0.45)
SignageCast never fills its disk. A reserve of **2 GB or 10 % of the disk** (whichever is more) always stays free for
streams, logs and automatic backups. Uploads (gallery, media, PDFs, pictures, backups to restore) are checked
**before** anything is transferred – the announced size has to fit above the reserve – and again for every chunk.
**Settings → System → Health** shows free space and what uses it (gallery, media, backups, clip cache …) with links to clean up.
Below twice the reserve the to-do list and notifications (event “Storage getting low or full”) warn; at the reserve
uploads and the clip cache stop, everything already there keeps running.

### Going back to an older version (state before the update, since 0.85)
Before every update SignageCast saves the **state before the update** – program and data, complete (media as hard links,
no extra space). **Settings → System → Updates → Restore state before the update** brings exactly this state back:
everything changed since the update (new playlists, uploads, accounts) is gone afterwards. This is the only way back –
data are never converted backwards. The last two states are kept; after restoring, the next restore leads to the older
one. If an update fails, the state before it comes back by itself. Docker/Podman: the container restores the data and
then waits for the previous image – details in [INSTALL.md](INSTALL.md#going-back-to-an-older-version-since-085-only-through-the-state-before-the-update).

### Pictures and files from a NAS or cloud (storage locations, since 0.48)
**Settings → Storage locations:** add a **WebDAV** address (Nextcloud/ownCloud: Files → Settings → WebDAV; best with an
app password), an **SMB** share (`smb://nas/share/folder`, SMB3 only, best a read-only account) or a **folder on the
server** (below `/mnt`, `/media`, `/srv`; in Docker mount a volume to `/speicherorte`, see `compose.yaml`). On Proxmox
you can mount the NAS on the host and pass it read-only into the container
(`pct set <ID> -mp0 /mnt/pve/nas,mp=/mnt/nas,ro=1`) – then SignageCast needs no password at all. *Test connection*
lists the folder (and, with write permission, writes and deletes a small test file). Locations are read-only unless you
tick *Allow writing* (only needed for backups).

Afterwards every file field in the admin has a **From storage location** button: browse the folders and pick one or
several files. Gallery pictures, media and backups to restore are fetched by the server itself; other files (CSV,
playlist, layout, background picture, PDF up to 25 MB) run through the normal import. In **Media → Galleries** a folder
can be **linked** to a folder of a location: new and changed pictures arrive by themselves (every 5–1440 minutes or
*Sync now*), deleted ones disappear (can be switched off), the order follows the file names; pictures you upload by hand
stay. A **data source** can read its file from a location on every fetch (origin *File from storage location*). Under
**Settings → System → Backup** the automatic backup can also be stored in a location with write permission (experimental; on a USB drive no longer experimental since 0.87). If a
location cannot be reached, nothing is deleted and *To do* shows it. Passwords are never shown again, are not part of
backups and never reach the log – after restoring a backup on a new server, enter the locations again.

**USB drives (since 0.87, installation ISO and compact image):** plug in a stick or disk, then *Settings → Storage
locations → New storage location*, type **USB drive**, and pick it from the list of connected drives (FAT, exFAT, NTFS,
ext4 – *Search again* after plugging in). SignageCast mounts it so that nothing on it can be executed, read-only unless
you tick *Allow writing* (ext4 with writing: choose the folder “SignageCast” it creates as backup target). As media
source it works like SMB/WebDAV – the server takes copies, so unplugging never stops playback. Unplugged: an entry under
*To do*, linked playlists stay as they are, backups keep landing on the server. In LXC and Docker mount the drive on the
host and pass it through as folder on the server ([INSTALL.md](INSTALL.md#usb-drives-since-087)).

### Show something only for a while
Every element has **Only during …** with *from* and *until* (date, optionally a time). Without a time the whole day
counts: from 2026-12-23 until 2027-01-02 shows the text from the morning of 23 December to the end of 2 January. The
editor marks such elements with ⏱. Combine it with a condition if needed (both must apply).

### Emergency screen
Settings → Announcement panel → **Emergency screen**: enter templates (the first is used by the webhook) and
optionally a warning tone. To trigger it: **📢 Announcement** at the top right → *Emergency screen* → choose a template or type
a text, all channels or one → *Trigger now*; *End* stops it. It shows the text in red across the whole
screen above every layout – also during “black” – and stays until someone ends it, even across a restart. Panel
accounts with **may trigger the emergency screen** get a red section in the panel. By webhook (key from “Message via
webhook”):

```bash
curl -X POST https://<IP>:8890/alarm -k --pinnedpubkey "sha256//<pin>" -H "Authorization: Bearer <key>" -H "Content-Type: application/json" -d '{"text": "Please leave the building."}'
curl -X POST https://<IP>:8890/alarm -k --pinnedpubkey "sha256//<pin>" -H "Authorization: Bearer <key>" -d '{"aus": true}'      # end
```

The warning tone is audible only on TVs that record sound (sound on, or reachable by a panel account with read-aloud).
An emergency screen is an additional notice, not a replacement for a certified alarm system.

### Really switch TVs off at night
Channels → **Switch via HA**: enter the TV's entity in Home Assistant (`media_player.…`, `switch.…` for a smart plug, or
`remote.…`), save, try *Off (test)* and *On (test)*. From then on the TV is switched off when “black” starts in its
schedule and on again when it ends or an emergency screen comes – only at that moment, so a TV switched on by hand at
night stays on. Switching on works only if Home Assistant can do it (Samsung and LG usually need Wake-on-LAN in their
integration; a smart plug works with TVs that start on power). After switching on, the TV must open the SignageCast
address by itself (start page or autostart of its browser).

### Play on a Raspberry Pi at the TV

From 0.23 (experimental): **Devices → + New device** creates a ready SD card image per screen (Wi-Fi included);
**Devices** manages all Pis – status, screenshot, TV on/off via HDMI-CEC, rotation, Wi-Fi change, updates. Step by step:
[Raspberry Pi as player](PLAYER.md). Pi 3 and Zero 2 W need the TV on H.264 / Full HD.
Since 0.33 a Pi that allows it opens a **terminal** (root shell in the browser) from its card – off by default,
see [Remote maintenance](PLAYER.md#remote-maintenance--terminal-in-the-browser-since-033).
Since 0.41 a player can stand **at another site** and reach SignageCast through Tailscale or Headscale
(*Settings → Remote sites*, then tick *At another site* for its image) – see [REMOTE.md](REMOTE.md).

### Output and capture size
Channels → **Video stream**, per channel:

| Setting | Values | Meaning |
|---|---|---|
| **Output** | **Full HD** (default since 0.29) · 4K | Size of the stream the TV receives. The page is drawn at the capture size anyway – a 4K TV upscales Full HD itself, so Full HD saves bitrate and graphics work without visible loss in most cases. 4K needs a TV that plays H.265. |
| **Capture (browser)** | 720p · **1080p** · 1440p | Size in which the browser draws the TV page (the layout stays 1920 × 1080 points and is only rasterised coarser or finer). 720p saves CPU and fetches live videos in 720p; 1440p is sharper for text on a 4K output but needs clearly more CPU. More than the output brings nothing. A change briefly restarts the stream. |

### Choose the encoder (advanced)
Channels → **Video stream** → **Encoding (advanced)**, per channel. Normally leave everything on *Automatic*. Every option has an
explanation in the admin; in short:

| Setting | Values | Meaning |
|---|---|---|
| **Encoder** | Automatic · Intel/AMD graphics (VAAPI) · Intel Quick Sync (QSV) · NVIDIA NVENC (experimental) · Software (libx264) | Automatic = VAAPI, without usable graphics software. QSV needs Intel graphics of the 11th/12th generation or newer (e.g. N100); NVENC needs an NVIDIA card with driver passed into the container – untested. Software: H.264, Full HD, at most 8 Mbit/s, about 1–2 cores per TV. |
| **Preset** | ultrafast · superfast · **veryfast** · fast · medium | Slower = nicer picture at the same bitrate, but more computing time. Software uses the names directly, QSV and NVENC get their matching level (NVENC p1–p5). VAAPI has no presets. |
| **Tune** | **zerolatency** · none | zerolatency = low delay (recommended for live pictures). VAAPI ignores it. |
| **B-frames** | **0**–4 | Save about 5–15 % data but add delay; some TV browsers stutter. 0 is the safe choice. |

Encoders that do not work on this computer are greyed out with the reason. Before a changed setting is used,
SignageCast encodes one second as a test; if that fails, the TV stays on *Automatic* and the TV page says why. Saving
restarts the stream of that TV (a few seconds black). Then check **Settings → System → Health**: a speed below 1.0× means the
setting is too heavy (measured on an i5-7500T: software *medium* without tune ran at only 0.73× real time).

### Get notified when something breaks
Settings → Notifications. Channels (any combination):

- **Telegram:** create a bot with @BotFather, copy the bot token; send the bot a message and read your chat id, e.g.
  from `https://api.telegram.org/bot<token>/getUpdates`. Group chats have negative ids.
- **E-mail (SMTP):** server, port, encryption (STARTTLS on 587, SSL on 465), user/password, sender and recipients.
- **Home Assistant:** uses the existing connection and calls a notify service, e.g. `notify.mobile_app_<phone>`.

Each channel has a **Test message** button (it saves first). Events: a TV fails (render chain incomplete for two
minutes), an update fails or was rolled back, the automatic backup fails, Home Assistant is unreachable for more than
5 minutes. Every event is sent once, plus an all-clear when it is over. The bot token and the SMTP password are shown as
•••• and are not part of a backup unless you include secrets.

### Hide an entry in the to-do list
Overview → *To do*: the **✕** next to an entry hides it without fixing it. How long depends on the kind of entry:

- **Tips** (automatic backup off, no notification, video in software): for good, until you show them again.
- **New version available:** only for this version – the next one appears again.
- **Problems** (player not responding, Home Assistant or weather not reachable, TV stutters, backup or notification
  failed): until the problem was solved once. If it comes back later, it shows again. For players this applies per Pi.

“*n* hidden – show” below the list shows the hidden entries with a **Show again** button. *Change the initial password*
(Docker) cannot be hidden. Hiding only affects the list – notifications are still sent. The hidden entries are kept on
the server (`/var/lib/signagecast/todo.json`, valid for every browser and account) and are part of backups.

## 4. FAQ

**The TV shows nothing / “connecting” forever.**
Open `http://<IP>:8888/<tv>` in a desktop browser first. If that works, the TV's browser or player is the issue. If not:
Overview shows whether the render chain runs; the first start takes 10–20 seconds.

**Sound is missing.**
Browsers block autoplay with sound until you interact once. Click/press OK once on the TV, or use a player app.

**Which TV address do I use in Home Assistant?**
The same HLS address, e.g. in a media player card or with `media_player.play_media` and content type `video`.

**Do I need a graphics card?**
No (since 0.69 this is the intended way, not a fallback). Without usable graphics new devices start in **direct mode**
– the device draws the TV page itself and the server hardly works. Stream mode still works per device, but then the CPU
encodes the video stream (Full HD, about one more core per channel while someone is watching); the admin page says
so next to *Display*, in the channel's *Video stream* tab and in the performance test. See
[hardware](HARDWARE.md#without-a-graphics-card).

**Can I use a Raspberry Pi as server?**
Not recommended – rendering and encoding need an x86 CPU with Intel/AMD graphics (see [hardware](HARDWARE.md)).
A Pi is fine as the *player* that opens the stream.

**Why does a live stream disappear from the list?**
Streams that stall, deliver only low resolution or cannot be embedded get strikes and are skipped. Protect favourites
in the Streams tab; rejected ones stay rejected. The Streams tab shows each stream's state – filter by *night* (with
“daylight in …”), *not live*, *resolution too low*, *paused after strike* or *location unknown* to see why. Night
streams come back on their own at daylight; streams without a location never run until you enter it (Edit).

**Why does the next stream not get skipped any more?**
The TV tells the data service which streams come next; they are checked on YouTube in advance (live, embeddable,
offered resolution). Only checked streams are announced, so “Next: …” is what comes.

**Is anything sent to the internet?**
Only what you configure: YouTube (official embed player), weather (MET Norway), DWD warnings, radio, your own data
sources, GitHub for update checks, and your notification channels. No telemetry.

**How do I move to new hardware?**
Backup tab → create a backup (with secrets if you want credentials to move along – then it is AES-256 encrypted),
install SignageCast on the new machine with `SC_SICHERUNG=<file> SC_SICHERUNG_PASSWORT=… sh install.sh` or restore in
the admin.

**The webhook answers 403 although the key is right.**
Is “Accept messages” ticked? A new key replaces the old one immediately. With `?token=` in the URL, special characters
must not be changed by the sending tool – prefer the `Authorization` header. Since 0.96: is **Block http** on (Accounts &
access)? Then only `https://` works – the answer is 403 with `"code": "nur_https"`.

**I lost the webhook key.**
It is never shown again. Create a new one and update the senders.

---

## Deutsch (kurz)

**So ist die Verwaltung aufgebaut (seit 0.65):** Das Menü zeigt Dinge, die du anlegst und pflegst – Übersicht ·
**Kanäle** (Kanäle, Gruppen) · Geräte · Layouts · Datenquellen · **Medien** (Dateien, Playlists, Einspieler, Wiedergabe) · **Live-Videos** (Sammlung,
Themen) · **Radiosender**. Rechts getrennt stehen die **Einstellungen** als Kacheln: Allgemein, Home Assistant,
Benachrichtigungen, **Konten & Zugang** (alle Anmeldungen: Verwaltung, Pult, KI-Assistenten, Webhook), KI-Assistenten,
Speicherorte, Durchsage-Pult, Live-Videos (Nachtsuche, Minuten je Live-Video, YouTube-API), Fernstandorte und **System**
(Zustand, Updates, Sicherung, Protokoll). Jede Kachel zeigt einen Satz und ihren Zustand. **📢 Durchsage** und
**⚠ Notfall** sind feste Knöpfe oben rechts; der Notfall-Knopf wird rot, solange ein Notfall-Vollbild läuft. Seltenes
liegt unter „Erweitert“. Alte Adressen (z. B. `#live`) leiten weiter.

**Seitenpanel (seit 0.88):** Wo ein Ding auf ein anderes verweist (Kanäle einer Gruppe, Layout eines Kanals, Kanal eines
Geräts, Playlist eines Einspielers, Playlists einer Datei, Quelle eines Bausteins im Layout-Editor), ist der Name ein
Link oder daneben steht **Öffnen**. Ein Klick öffnet das Ding rechts über der Seite – seine normale Detailseite mit den
Rechten deiner Rolle. ✕, Esc oder ein Klick daneben schließt es; du bist genau dort, wo du warst, ungespeicherte
Änderungen darunter bleiben. **Ganz öffnen** wechselt auf die Seite selbst (ebenso Strg/⌘-Klick). Ein **⚠** am Verweis
heißt: Das Ding hat ein Problem – ein Klick öffnet direkt die Ursache (z. B. den Speicherort, aus dem eine Datenquelle
liest, oder den YouTube-Schlüssel in den Einstellungen). „Zu erledigen“ öffnet Einträge zu einem Gerät oder Speicherort
ebenso. Jedes Ding hat eine eigene Adresse, z. B. `#fernseher/tv1`.

**Schlüssel fremder Dienste (seit 0.88):** Felder für den YouTube-API-Schlüssel, den Telegram-Bot oder den Zugang zu
Tailscale/Headscale verlinken genau die Seite, auf der man den Schlüssel anlegt, mit einem Satz Anleitung. **Testen**
holt echte Daten und zeigt sie (drei Live-Videos, Bot und Chat, das Tailnet) – oder sagt genau, was nicht stimmt, z. B.
„Schlüssel gültig, aber die YouTube Data API v3 ist in diesem Google-Projekt nicht aktiviert“.

**Zugänge zur Verwaltung (seit 0.75):** Die Verwaltung gibt es zusätzlich mit eigener Anmeldung unter
`https://<IP>:19090` – dieselbe Oberfläche wie in Cockpit, nur ohne Cockpit drumherum. **Seit 0.76** ist 19090 die
Verwaltung, sobald es einen Zugang gibt: der Menüpunkt „SignageCast“ in Cockpit zeigt dann nur noch den Weg dorthin
(Knopf *Verwaltung öffnen*) und die Zugänge. Ein **Zugang** ist ein Name
mit Passwort; der Verlauf zeigt bei jeder Änderung, welcher Zugang sie gemacht hat. Was ein Zugang darf, legt seit
0.77 seine **Rolle** fest.

- **Wo:** Einstellungen → Konten & Zugang → Karte *Verwaltung: Zugänge*. Dort stehen die Adresse, ob 19090 läuft,
  und die Liste der Zugänge.
- **Zugang hinzufügen:** Name (2–32 Zeichen, Kleinbuchstaben, Ziffern, `.`, `_`, `-`) und Passwort (mindestens 8
  Zeichen). Großbuchstaben im Namen werden zu Kleinbuchstaben.
- **Passwort ändern:** beim Zugang *Neues Passwort*. Alle Sitzungen dieses Zugangs enden sofort; wer gerade
  angemeldet ist, muss sich neu anmelden.
- **Löschen:** beendet ebenfalls dessen Sitzungen. Den letzten Zugang kannst du nicht löschen – sonst wäre 19090
  ohne Anmeldung nicht mehr erreichbar.
- **Rolle (seit 0.77):** beim Hinzufügen wählen, später in der Zeile des Zugangs ändern:

  | Rolle | Darf |
  |---|---|
  | **Verwalten** | alles, auch Zugänge, Einstellungen, Speicherorte, Sicherung, Updates, Geräte koppeln und löschen |
  | **Inhalte** | Kanäle, Layouts, Playlists, Medien, Einspieler, Datenquellen, Radio, Live-Videos, Durchsage, Meldung, Notfall; Fernseher ein/aus (Bildschirm, Seite neu laden) – Home-Assistant-Felder eines Kanals nur ansehen (seit 0.92.1) |
  | **Nur lesen** | alles ansehen (auch die Live-Vorschau), nichts ändern – nur das eigene Passwort |

  Zugänge aus 0.75/0.76 haben *Verwalten* – für sie ändert sich nichts. Mindestens ein Zugang behält immer
  *Verwalten*. Eine neue Rolle beendet die Sitzungen dieses Zugangs. 19090 prüft die Rolle, bevor eine Anfrage beim
  Dienst ankommt; was die Rolle nicht darf, beantwortet sie mit einer klaren Meldung. Downloads mit Geheimnissen
  (Sicherungsdatei, KI-Datei, Player-Image) und das Terminal zu den Geräten gibt es nur mit *Verwalten*. Cockpit ist
  der Rettungsweg und darf alles. Pult-Zugänge und KI-Assistenten behalten ihre eigenen Rechte.
- **Kanalgruppen (seit 0.82):** unter Kanäle › **Gruppen** eine benannte Auswahl von Kanälen (z. B. „Wartezimmer“,
  „Standort Nord“; ein Kanal kann in mehreren sein). Eine Gruppe **vererbt nichts**. Sie dient für *Sammelaktionen*
  (Layout, Zeitplan, Videoquelle/Playlist oder Ton wählen, *Vorschau* zeigt „betrifft N Kanäle“, dann *Anwenden* und
  bestätigen – der Wert wird in jeden dieser Kanäle geschrieben und gilt danach am einzelnen Kanal), um Zugänge mit
  *Inhalte* auf Gruppen zu beschränken (ein später aufgenommener Kanal gehört gleich dazu; eine gelöschte Gruppe nimmt
  dem Zugang deren Kanäle, er bekommt dadurch nie „alle“; ein beschränkter Zugang sieht nur seine Gruppen) und als Ziel
  für Durchsage, Laufschrift und Notfall-Vollbild. Anlegen, Ändern und Löschen nur mit *Verwalten*; Löschen behält die
  Kanäle und nennt die Zugänge, die noch auf die Gruppe beschränkt sind. Auch über API und MCP.
- **Kanäle je Zugang (seit 0.78):** Ein Zugang mit *Inhalte* lässt sich auf Kanäle beschränken – in seiner Zeile unter
  *Kanäle* (nur bei mehr als einem Kanal; keiner angehakt = alle Kanäle wie bisher). Er ändert dann nur diese Kanäle
  (keine Kanäle anlegen, löschen oder umsortieren), nur Layouts, die kein anderer Kanal zeigt (als Layout, im Zeitplan
  oder Karussell), und nur Einspieler, die nur auf seinen Kanälen laufen; Durchsage, Laufschrift, Layout vorübergehend,
  Notfall, Fernseher ein/aus, Seite neu laden und Gerätebefehle gehen nur an seine Kanäle – „alle Kanäle“ heißt dann
  *seine* Kanäle. Medien, Playlists, Datenquellen, Radio und Live-Videos teilen sich alle Kanäle und bleiben erlaubt.
  Fremde Kanäle, gesperrte Layouts und Einspieler bleiben sichtbar mit dem Hinweis *Nur ansehen*. Eine neue
  Kanal-Liste beendet die Sitzungen dieses Zugangs.
- **Anmelden:** auf 19090 mit Name und Passwort. Gibt es nur einen Zugang, reicht das Passwort. Nach 20
  Fehlversuchen in einer Minute wartet die Anmeldung, bis die Minute um ist (auch mit richtigem Passwort).
- **Verbindung:** Proxmox-LXC, VM, echter Rechner und ISO mit https und dem selbst ausgestellten Zertifikat von
  Port 8890 (der Browser warnt beim ersten Mal); wer `http://` eintippt, wird umgeleitet. Docker/Podman mit http –
  für https einen Reverse-Proxy davorsetzen.
- **Cockpit (seit 0.76):** Läuft 19090, zeigt der Menüpunkt „SignageCast“ eine Karte mit der Adresse und dem Knopf
  *Verwaltung öffnen*, darunter die Karte *Verwaltung: Zugänge* – der Rettungsweg, wenn ein Passwort vergessen ist.
  Alles andere (Kanäle, Geräte, Einstellungen …) bedienst du auf 19090. Gibt es keinen Zugang oder startet 19090 nicht,
  bleibt die volle Verwaltung in Cockpit.
- **Sicherung:** Eine Sicherung *mit Zugangsdaten* enthält die Zugänge (nur als Hash) – seit 0.76 auf allen
  Installationsarten, bis 0.75 nur bei Docker. Beim Einspielen kommen sie zurück und 19090 startet; Sitzungen von
  Zugängen, die danach fehlen oder ein anderes Passwort haben, enden.

**Was sich je Installation ändert:**

| Installation | 19090 |
|---|---|
| Neu installiert (Proxmox-LXC, Debian-Container, VM) | Zugang `tvadmin` mit demselben Startpasswort wie für Cockpit, 19090 läuft sofort; Cockpit zeigt den Weg dorthin |
| Schon vorhanden (Update auf 0.75) | **nichts ändert sich** – 19090 bleibt aus, bis du in Cockpit den ersten Zugang anlegst |
| Installations-ISO | seit 0.81.1 Zugang `tvadmin` mit dem Passwort aus dem Installer, 19090 läuft sofort (0.75–0.81.0: wie „schon vorhanden“) |
| Docker / Podman / NAS | das bisherige Passwort wird zum Zugang `admin`; Anmeldung wie gewohnt ohne Namen, solange es der einzige ist |

Cockpit bleibt in jedem Fall – für das System und als Rettungsweg für die Zugänge. Das Linux-Passwort von `tvadmin` (Cockpit) und das Passwort des Zugangs `tvadmin`
(19090) sind getrennt – ändern des einen ändert das andere nicht.

**API für eigene Programme (seit 0.80):** Einstellungen → Konten & Zugang → *API für eigene Programme* einschalten
(Standard: aus), Token erstellen (*nur lesen* oder *lesen und schreiben*, Ablauf optional; nur einmal sichtbar,
*Widerrufen* sperrt sofort). Adresse `https://<IP>:19090/api/v1/…`, nur https (im Docker-Container nicht). Umfang wie
die KI-Assistenten; Änderungen im Protokoll als „API &lt;Name&gt;“. Mehr: [API.md](API.md).

**Passwort eines Zugangs vergessen:** Proxmox/Debian/ISO über Cockpit (9090) anmelden und unter Konten & Zugang ein
neues Passwort setzen – oder als root `/etc/signagecast/verwaltung.json` löschen und `systemctl restart signagecast`
(19090 ist dann aus, bis es wieder einen Zugang gibt). Docker/Podman: `docker exec signagecast rm
/data/config/verwaltung.json`, Container neu starten, neues Startpasswort im Protokoll. Einstellungen und Daten
bleiben unberührt.

**Seit 0.66:** Kanäle und Geräte zeigen eine Tabelle (Status in Klartext, Verwendung, letzte Änderung, Suche); *Öffnen*
zeigt Reiter von *Übersicht* (Status, Schnellaktionen) bis *Verlauf* (was mit genau diesem Kanal oder Gerät passiert ist).
Löschen steht unten, mit dem Hinweis, wo das Ding noch verwendet wird. Die Player-Images für neue Geräte lädst du unter
Einstellungen → System → Updates.

**Seit 0.85: Stand vor dem Update.** Vor jedem Update sichert SignageCast Programm und Daten vollständig (Medien als
Hardlinks, ohne zusätzlichen Platz). **Einstellungen → System → Updates → Stand vor dem Update wiederherstellen** holt
genau diesen Stand zurück – was seit dem Update geändert wurde (neue Playlists, Uploads, Zugänge), ist danach weg. Nur so
geht es zurück auf eine ältere Version; Daten werden nie rückwärts umgebaut. Die letzten zwei Stände bleiben; nach einem
Wiederherstellen führt das nächste zum älteren. Misslingt ein Update, kommt der Stand davor von selbst zurück.
Docker/Podman: der Container stellt die Daten wieder her und wartet dann auf das vorige Image ([INSTALL.md](INSTALL.md)).

**Seit 0.67:** dasselbe für Layouts (Kacheln mit Vorschau; geöffnet: Übersicht → Designer → Verlauf), Galerien
(Übersicht → Bilder & Seiten → Verlauf), Einspieler (Übersicht → Einstellungen → Verlauf) und Datenquellen (Verlauf und
Löschen unten im Feld rechts). Einzelne Bilder, Videos und Radiosender bleiben einfache Listeneinträge; beim Löschen steht
dabei, wo sie verwendet werden.
Ein **Kanal** ist das, was ein Fernseher zeigt (früher hieß er selbst „Fernseher“). Seit 0.50 zeigt „Kanäle“ eine Liste;
*Bearbeiten* öffnet einen Kanal mit den Reitern Anzeige & Zeitplan, Live-Video, Ton, Ein/Aus (HA) und Videostream – gespeichert
wird je Kanal.

Seit 0.23 (experimentell): **Raspberry Pi als Player** unter Geräte → + Neues Gerät – fertiges Image je Bildschirm mit WLAN,
zentrale Verwaltung unter Geräte; Anleitung in [PLAYER.md](PLAYER.md#deutsch-raspberry-pi-als-player).
Seit 0.41 auch **an anderen Standorten** über Tailscale oder Headscale (Einstellungen → Fernstandorte, beim Image
„An einem anderen Standort“) – [REMOTE.md](REMOTE.md#deutsch-kurz).

Seit 0.35: Einträge in **Zu erledigen** (Übersicht) mit **✕** ausblenden, ohne sie zu erledigen – Tipps dauerhaft, „Neue Version“ nur für diese Version, Probleme bis sie einmal behoben waren (tritt es wieder auf, erscheint es wieder). „Startpasswort ändern“ lässt sich nicht ausblenden; Benachrichtigungen kommen weiter.

Seit 0.32: **Themen ohne Tiere** – Städte, Strände, Berge, Häfen, Flughäfen, Bahn, Weltraum, Naturschauspiele (Live-Videos → Themen → *Weitere Themen*); eigene Suche je Thema, beim Update zunächst ausgeschaltet.

Seit 0.37: **Themen (bis 0.55 „Kategorien“) bearbeiten und eigene anlegen** unter Live-Videos → **Themen**: Name, Gruppe, bis zu 6 Suchbegriffe (je eine YouTube-Anfrage pro Suchlauf), Wörter im Titel, Tag/Nacht egal, ein-/ausschalten für alle Fernseher oder je Fernseher, Zahl der Streams. Gefundene Tier-Streams landen über die Wörter in der passenden Kategorie statt in „Neu gefunden“. Eingebaute lassen sich auf den Standard zurücksetzen (unveränderte folgen Verbesserungen per Update), eigene löschen – ihre Streams wandern in eine Kategorie deiner Wahl.

Seit 0.63: **YouTube-API (optional)** – Live-Videos → Automatik → *YouTube-API*: eigenen, kostenlosen Schlüssel für die
YouTube Data API v3 eintragen und mit *Prüfen* testen; Suche und Prüfung laufen dann über die offizielle Schnittstelle statt
über YouTube-Seiten (Anzeige des Tagesverbrauchs dort). Ohne Schlüssel bleibt alles wie bisher, ein wegklickbarer Hinweis
sagt, dass dann Seiten abgerufen werden. **YouTube im Stream-Modus** je Kanal (Kanäle → Live-Video): an
(Standard) wie bisher; aus = der Stream zeigt nur eigene Medien, Direktmodus und HDMI am Server behalten YouTube.

Seit 0.61: **Musik in der Öffentlichkeit** – unter Inhalte → Radio, Live-Videos und beim Ton des Kanals steht: Ton an
öffentlichen oder gewerblichen Orten (Radio, Originalton, Einspieler, eigene Videos) ist eine öffentliche Wiedergabe und
braucht fast überall eine Lizenz der zuständigen Verwertungsgesellschaft (z. B. GEMA, AKM, SUISA, PRS/PPL, ASCAP/BMI).
Die Hinweise lassen sich mit „Verstanden, ausblenden“ wegklicken (gilt für alle Geräte); unter Einstellungen → Allgemein
wieder einblendbar.

Seit 0.61: **Videofenster → „Was zeigen“** – „wie im Kanal eingestellt“ oder „nur eigene Medien (ohne YouTube)“; die
Geschäftsvorlagen (Praxis, Firma, Hotel, Fitness/Verein) sind so voreingestellt. YouTube erlaubt nur private,
nicht-gewerbliche Nutzung – an gewerblichen oder öffentlichen Orten eigene Medien zeigen oder die Rechte selbst klären.

Seit 0.38: **Internet weg** – das Videofenster zeigt eigene Medien im Kreis (ohne Medien ein ruhiges Bild zur
Tageszeit) statt Schwarz oder Fehler, keine Strikes; Einspieler aus Playlists laufen weiter (seit 0.81), solche aus dem Netz
nicht; Kachel *Internet* in der Übersicht, Ereignis „Internet nicht
erreichbar“ (die Entwarnung nennt den Zeitraum). **Bildprüfung** – alle 2 min ein Miniaturbild je laufendem Fernseher:
schwarz oder (mit sichtbarer Uhr) stehend, dreimal hintereinander → TV-Seite neu laden, beim nächsten Mal Wiedergabe neu
starten und melden. **Änderungsprotokoll** (Einstellungen → System → Protokoll: wer, wann, was – nie Werte), **Layout-Versionen**
(⋯ → Versionen, die letzten 10, auch gelöschte Layouts) und **Layout mit KI bauen** (Layouts → „Mit KI erstellen …“ →
Anleitung kopieren, Antwort mit „Text einfügen …“ übernehmen; der Import repariert und nennt jede Änderung; Format in
[LAYOUT-FORMAT.md](LAYOUT-FORMAT.md)). **Pult-Rechte** je Zugang: Laufschrift-Meldung, Layout vorübergehend
umschalten, Fernseher über HA ein/aus; seit 0.83 **Aufrufe bedienen**.

**Wiedergabeberichte (seit 0.84):** Medien › **Wiedergabe** zeigt, was wie oft und wie lange lief – Playlist-Einträge,
Dateien im Videofenster und Einspieler (nie Live-Videos, Radio, Durchsagen oder Aufrufe). Filter Zeitraum, Kanal,
Kanalgruppe, Datei, Schlagwort und Art; Summen je Datei (Anzahl, Gesamtdauer, Anteil vollständig, zuletzt); **Als CSV
herunterladen** liefert die einzelnen Wiedergaben. In der aufgeklappten Zeile einer Datei unter Medien › Dateien steht
„lief N-mal in den letzten 30 Tagen“. Im Streammodus erfasst der Server (Gerät „Videostream“), im Direktmodus jedes Gerät –
Pi und PC über ihren Agenten (2.3) auch ohne Server und liefern nach, Browser-Geräte halten sie im Browser bis zur
Lieferung. Standardmäßig an; ausschalten und Aufbewahrung (Standard 90 Tage, ältere nachts gelöscht) unter Einstellungen ›
System › **Protokoll**. Nicht Teil der Sicherung (Größe). Auch über API (`GET /api/v1/wiedergabe`) und MCP
(`get_playback_report`). Gut zu wissen: Jedes gezeigte Bild/jede Seite und jedes Video zählt einmal, auch dieselbe Datei in
der nächsten Runde; die Seiten eines PDFs zählen als eine Wiedergabe. *Vollständig* = Bild seine ganze Dauer bzw. Video bis
zum Ende – unterbrochen (Layoutwechsel) nicht. Im Streammodus zählt der Server einmal je Kanal, solange sein Stream läuft –
auch wenn nur die Live-Vorschau oder sonst jemand im Netz zusieht. Ein Bericht behält den Dateinamen von damals bis zur
Löschung nach der Aufbewahrung (Achtung bei Dateinamen mit Personenbezug). Ausgeschaltet werden neue Meldungen verworfen,
vorhandene bleiben bis zum Ablauf. Höchstens 200 Meldungen je Gerät und Minute (Geräte liefern den Rest später); ein Gerät meldet den Kanal
zur Zeit der Wiedergabe, aber nur einen, den es wirklich hatte – nie einen fremden; eine CSV
enthält die neuesten 100 000 Zeilen. Größe: etwa 250 Byte je Wiedergabe.

**Aufrufsystem (seit 0.83):** Warteschlange im Durchsage-Pult, Aufruf an ein **Ziel** (Raum/Schalter) am Bildschirm
(Baustein **„Aufruf (Wartezimmer)“**, optional kurz als Vollbild) mit Gong und Sprachausgabe. Einrichten unter
Einstellungen › Durchsage-Pult › **Aufruf** (an, Anzeige: nur Nummer / Nachname mit Anrede / voller Name, Ziele mit
Kanälen oder Kanalgruppen, Vollbild-Sekunden), dem Pult-Zugang des Empfangs das Recht **„darf Aufrufe bedienen“** geben.
Eine Praxissoftware legt Aufrufe über die API an. **Namen nur im Arbeitsspeicher** (nie in Datenbank, Dateien,
Protokoll oder Sicherung; um Mitternacht und nach einem Neustart leer), MCP sieht nie Namen, ohne Server keine Aufrufe.
Ausführlich mit Datenschutz-Abschnitt für den Datenschutzbeauftragten: [AUFRUF.md](AUFRUF.md).

Seit 0.55: **Live-Vorschau im Layout-Editor** – die Leinwand zeigt die echte TV-Seite verkleinert (Hintergrund,
Bewegung, Karten, Schriften, Werte) und ändert sich mit jeder Bearbeitung, schon vor dem Speichern; Live-Videos als
Platzhalter. *Ansicht*: Live-Vorschau oder Skizze (wie bisher, auch am Handy), *Tageszeit*: Morgen/Tag/Abend/Nacht
vorspielen. Beim Verschieben **Hilfslinien**, wo Kanten oder Mitten mit anderen Bausteinen oder der Bildmitte
übereinstimmen; *Sicherer Rand* markiert den Bereich, den manche Fernseher abschneiden (Overscan).

Seit 0.56: **Live-Videos** statt „Videos & Radio“ – Übersicht (Zahlen, läuft gerade, Probleme, Suche), **Sammlung**
(statt Streams: Liste, Klick öffnet rechts die Details), **Themen** (statt Kategorien, Suchbegriffe nur noch dort;
die gemeinsame Tiersuche über „Suche für Tiere …“), **Automatik** (Live-Video-Suche und Regeln zusammen, Ortserkennung als
Tabelle mit Test) und Einspieler; Radio steht jetzt unter Inhalte.

Seit 0.57: **Datenquellen** als Liste mit Ampel (aktuell / wartet / Fehler in Klartext), letztem Wert und „in Layout …“
bzw. „in keinem Layout“; Klick öffnet rechts Details, Werte ansehen (Wert antippen → Pfad und Platzhalter) und
Einstellungen. **+ Datenquelle hinzufügen** führt in drei Schritten: **Was?** (Kacheln Nachrichten, Wert aus dem Netz,
Kalender, Tabelle, Bild, Kamera, Text oder Beispiel) → **Woher?** (Adresse, Datei, Speicherort, Abstand) → **Werte**
(Testen, Wert antippen). Kennung, Art, Methode und Kopfzeilen stehen unter „Erweitert“; curl über ⋯.

Seit 0.89: **Google-Bewertungen** – nur freigegebene, nur live. (1) Oben unter *Datenquellen* die Karte **Google**: Links
direkt zu „Places API (New) aktivieren“, „API-Schlüssel erstellen“ und „Preise bei Google“ (Google verlangt ein
Rechnungskonto, auch fürs Gratis-Kontingent); Schlüssel einfügen, **Testen** zeigt echte Bewertungen oder nennt den Fehler
genau, **Speichern**. Ein gespeicherter Schlüssel erscheint nie wieder – weder hier noch über MCP oder die API – und steht
in keiner Sicherung (nach dem Einspielen auf einem neuen Server neu eintragen); setzen darf nur *Verwalten*. (2) **+
Datenquelle hinzufügen** → **Google-Bewertungen** → Name und Ort suchen, den eigenen Ort aus den Treffern wählen;
gespeichert wird nur Googles *Place ID*. Abstand zur Auswahl: alle 15/30 Minuten, jede Stunde (Standard), alle 3/6/12
Stunden oder **einmal täglich** – Karte und Formular zeigen, wie viele Abrufe im Monat das höchstens kostet (1.000 im
Monat frei, danach 25 $ je 1.000). **Kostenlos bleiben** (Standard an, Karte *Google*): SignageCast zählt seine Abrufe je
Google-Monat (pazifische Zeit) und fragt an der Grenze (höchstens 1.000, niedriger, wenn das Google-Konto noch anderes
nutzt) bis zum nächsten Monat nicht mehr – bis dahin verschwinden die Bewertungen; die Karte zeigt „Diesen Monat: 37
von 1.000 kostenlosen Abrufen“. (3) Quelle öffnen → **Bewertungen
freigeben** → *Bewertungen abrufen*: bis zu 5, von Google nach Relevanz gewählt; je *zeigen* oder *nicht zeigen*,
**Freigabe speichern**. Neue sind als *neu* markiert und erscheinen nie vor der Entscheidung. (4) Im Layout-Editor den
Baustein **Google-Bewertungen** (Gruppe *Daten*) mit der Quelle: eine freigegebene Bewertung nach der anderen mit
Sternen, Text, Autor mit Bild und Zeit, Schnitt und Anzahl, „Google Maps“, „Ausgewählte Bewertungen“, wahlweise QR-Code
zum Ort. **Nur live, nur im Arbeitsspeicher** (Google erlaubt, nur die Place ID zu speichern): geholt nur, solange ein
Bildschirm den Baustein zeigt, höchstens einmal je Abstand, und bis zum nächsten Abruf im Arbeitsspeicher gehalten (bei
„einmal täglich“ bis zu 24 Stunden); nie auf Platte, in Sicherungen, im Verlauf eines Diagramms
oder auf der Karte eines Pi (Agent 2.4; Pis mit Image vor 0.78.1 zeigen den Baustein leer – neues Image). Ohne Internet
blendet er sich aus. Andere Bausteine und Platzhalter können Google-Quellen nicht nutzen.

Seit 0.91: **Stimmung und Magisch.** Der Baustein **Stimmung** (Elementleiste › *Medien*) zeigt einen ruhigen Clip in
Dauerschleife – Kamin, Lagerfeuer, Feuerschale oder Kerzen (Full HD, ohne Ton, freie Stock-Videos, Quellen in
`docs/LIZENZEN-STIMMUNG.md`), gewählt aus Kacheln mit Bild. Der Server lädt einen Clip, sobald ein Layout ihn nutzt
(2–10 MB, geprüft gegen eine feste Prüfsumme), und behält ihn; bis dahin oder ohne Internet steht das Standbild, nie ein
Fehler. **Funken** (Standard aus) lässt Funken aufsteigen, auch über den Baustein hinaus – höchstens 150 Teilchen auf
einem Pi, 400 sonst. Pis nehmen den Clip in ihre Offline-Kopie. Auf dem Reiter *Animation* gibt es bei *Verschwinden*
die Gruppe **Magisch**: *Verzaubern*, *Zu Staub zerfallen*, *Rauchwolke*, *Verbrennen* – eine Maske blendet den Baustein
Stück für Stück aus, während Teilchen von der Kante fliegen; alle vier gelten als *aufwendig*. Verlangt das Gerät
reduzierte Bewegung, gibt es keine Teilchen, nur ein schlichtes Ausblenden.

Seit 0.93: **Stimmung mit Wasser, Natur, Himmel und 4K.** Die Kacheln stehen in Gruppen: **Feuer** (Kamin, Lagerfeuer,
Feuerschale, Kerzen, neu Feuerstelle, Feuerrost, Feuerring), **Wasser** (Bachlauf, Regen, Brandung, Aquarium), **Natur**
(Wiese, Schneefall) und **Himmel** (Wolken, Polarlichter). *Funken* gibt es nur bei Feuer. Die neue Einstellung
**Qualität** steht auf *Standard* (Full HD, H.264, 2–11 MB); *Hoch* zeigt 4K mit H.265 (bis 27 MB je Clip) und braucht
ein Gerät, das das abspielt (z. B. Fernseher-Browser oder PC mit Chrome/Edge und aktueller Grafik), sowie mehr Speicher
auf den Playern. Der Stream und die eigenen Player mit Debian-Chromium (PC-Player, Server-ISO) können H.265 nicht abspielen
und zeigen das Standbild; auf einem echten Raspberry Pi ist 4K ungetestet. Bei
Lagerfeuer und Feuerschale ist *Hoch* ausgegraut: Für diese Variante gibt es keine 4K-Aufnahme. Die Wahl gilt immer so, wie
du sie triffst – SignageCast schaltet nie selbst um, es gibt Hinweise: Meldet ein Gerät eines Kanals, dass es 4K/H.265
vermutlich nicht abspielen kann, steht ein ⚠ am Baustein im Layout-Editor und auf der Detailseite des Geräts, mit dem Knopf
**Auf Standard stellen**. Im Stream unter 4K rechnet der Server 4K herunter – mehr Last, kein sichtbarer Gewinn. Kann ein
Gerät einen Clip trotzdem nicht abspielen, zeigt es das Standbild und meldet das unter „Zu erledigen“ in der Übersicht und
auf seiner Detailseite. Geladen wird nur die gewählte Stufe; sie gehört auch zur Offline-Kopie. Bestehende Layouts bleiben
unverändert auf *Standard*.

Seit 0.95: **Saison-Deko und Schneefall.** Der Baustein **Saison-Deko** (Elementleiste › *Text & Bild*) zeigt Deko
für die Feiertage (seit 0.96 KI-Bilder mit Transparenz, Herkunft je Datei in [LIZENZEN-DEKO.md](LIZENZEN-DEKO.md); die Tannenbäume stammen aus Microsoft Fluent Emoji, MIT-Lizenz): Gruppe **Weihnachten** (Lichterkette und Tannengirlande als Rand oben, hängende Kugeln, Stern, Geschenke, Zuckerstange, Tannenzweig für eine obere Ecke, Tannenbaum in zwei Stilen,
Schneeflocke) und **Silvester** (Feuerwerk, Sektgläser,
Luftschlangen, Zahl des neuen Jahres in Gold – aus dem Datum). Gruppe und Objekt wählt man per Kachel. Bilder werden
nicht umgefärbt – nur der flache Tannenbaum nimmt die Akzentfarbe des Layouts oder eine eigene. *Bewegung* (Standard an)
lässt Lichter und Feuerwerk langsam schimmern, Kugeln schwingen und die Schneeflocke sich drehen – nie schneller als drei
Wechsel pro Sekunde, bei reduzierter Bewegung steht alles still. Ränder wiederholen sich über die Breite und werden nie
gestreckt. *Spiegeln* setzt den Tannenzweig in die andere obere Ecke (Hängendes nur waagrecht). Beim Einfügen ist der Zeitraum der Gruppe gesetzt,
**jedes Jahr**: Weihnachten 1.–26.12., Silvester 27.12.–6.1. **Jedes Jahr** (Reiter *Wann*) gibt es für jeden Baustein:
nur Tag und Monat zählen, der Zeitraum darf über den Jahreswechsel gehen, ein Countdown zählt dann zum nächsten Termin.
**Schneefall** (Seitenreiter *Layout*): *aus* (Standard), *leicht* oder *dicht* – Flocken in drei Tiefen fallen über
allen Bausteinen, nie über Durchsage, Aufruf oder Notfall; *nur wenn es draußen schneit* nutzt das Wetter des Standorts
(ohne Wetterdaten kein Schnee). Höchstens 60/120 Flocken auf einem Pi, 120/250 sonst. Schnee braucht im Stream bis zu etwa einen Prozessorkern mehr
(gemessen 2026-12-29 mit 1440p-Aufnahme; leicht und dicht kosten etwa gleich viel – teuer ist die Ebene über dem ganzen
Bild). Solange Schnee gewählt ist, steht dieser Hinweis klein unter der Auswahl. Seit 0.97 rückt eine **Laufschrift** im
Stream je gefilmtem Bild genau einen gleich großen Schritt weiter und läuft dadurch ruhig; bei Schneefall läuft sie frei
wie bisher. Bestehende Layouts bekommen nie
von selbst Schnee oder Deko. Die Vorlage **Feiertage** nutzt alles ([templates/feiertage.de.md](templates/feiertage.de.md)).

Seit 0.58 im **Layout-Editor**: **+ Baustein** öffnet eine Leiste mit allen Bausteinen nach Gruppen (anklicken = freie
Stelle, oder auf die Leinwand ziehen). **Mehrere wählen** mit Umschalt+Klick oder einem aufgezogenen Rahmen, dann
zusammen verschieben, ausrichten, gleich verteilen, duplizieren oder entfernen. **Kurzbefehle:** Strg+Z/Strg+Y
(rückgängig/**wiederholen**), Strg+D, Strg+C/V, Strg+A, Entf, Esc. **Hinweise (⚠)** am Baustein: Schrift aus 3 m zu
klein, wenig Kontrast, Inhalt passt nicht, ganz verdeckt, mehrere Live-Videos – nur Hinweise, Speichern geht immer.

Seit 0.39: **MCP-Schnittstelle** für Claude & Co.: Layouts bauen, Vorschaubild, Zuweisung, Zeitplan, Laufschrift,
Durchsage, Bilder, Streams, Datenquellen; nichts am System. Seit 0.40 per Klick: Einstellungen → **KI-Assistenten** →
*Computer verbinden* (Claude Desktop: Datei zum Doppelklicken; Claude Code, Cursor, VS Code: Befehl/Link); jeder
Computer lässt sich dort wieder **entfernen**. Weiter auch per SSH (`ssh -T tvadmin@<IP> signagecast-mcp`). Anleitung:
[MCP.md](MCP.md#deutsch-kurz).

Das Handbuch erklärt den Alltag: Zeitplan und Karussell je Fernseher, eigene Medien (H.264, kein H.265),
**Webseiten als Bildschirmfoto** (Baustein „Webseite“ → Darstellung „Bildschirmfoto“ für Seiten, die das Einbetten
verbieten; Foto alle *n* Minuten, ohne Anmeldung, Cookie-Hinweise bleiben sichtbar),
**Unwetterwarnungen des DWD** als Layout-Baustein (Stufenfarben, nur Deutschland, Abruf alle 10 min nur bei Nutzung),
**Meldung per Webhook** (Schlüssel unter Einstellungen → Durchsage-Pult erzeugen – wird nur einmal angezeigt –, dann
`POST https://<IP>:8890/meldung` (seit 0.96 verschlüsselt; http geht weiter, außer unter Konten & Zugang ist „http
sperren“ an) mit `Authorization: Bearer <Schlüssel>` und JSON `text`, `dauer`, `stil`, optional `tv`;
Beispiel für Home Assistant oben) und **Benachrichtigungen** über Telegram, E-Mail (SMTP) und Home Assistant bei
Ausfall eines Fernsehers, Update- oder Sicherungsfehler und getrenntem Home Assistant – je einmal, mit Entwarnung,
Test-Knopf je Kanal.
Seit 0.53: **Liste** (Speisekarte, Öffnungszeiten, Wegweiser) – Text, Zusatz, Wert rechts, Symbol, Hervorhebung, bis 20
Zeilen in 1–3 Spalten, wahlweise aus einer CSV-Datenquelle (Spalten `text`, `info`, `wert`); dazu Vorlagen für Imbiss,
Einkaufszentrum, Praxis, Krankenhaus, Hotel, Fitnessstudio und Kantine ([alle Vorlagen](TEMPLATES.de.md)).
Seit 0.72: **Medien → Dateien** ist die Mediathek – alle Bilder, Videos und PDFs in einer Tabelle mit Vorschau, Art, Status (läuft, läuft bis …, ab …, abgelaufen), Verwendung und Datum; Filter nach Suche, Art, Status und Schlagwort. **+ Hochladen**: „Wo soll das laufen?“ (Videofenster, Playlists) und „Wie lange?“ (immer, bis Sonntag, 1 Woche, 1 Monat, bis …). **Gültigkeit**: außerhalb von *gültig ab/bis* zeigt kein Fernseher die Datei (Videofenster, Playlist, PDF-Baustein). Handyvideos (H.265/MOV), MKV, AVI und 4K wandelt der Server im Hintergrund in H.264 (höchstens Full HD) um – abschaltbar unter Einstellungen → System → Zustand → *Videos umwandeln*. *Bearbeiten* klappt die Zeile auf: Name, Schlagwörter, Gültigkeit, im Videofenster an/aus, Anzeigedauer, in Playlist aufnehmen, überall löschen.
Seit 0.73: **Playlists** – Medien → Playlists (bis 0.72 *Galerien*; vorhandene Galerien sind von selbst feste Playlists).
**Fest**: eigene Einträge in eigener Reihenfolge – Bilder und PDFs hineinziehen oder auswählen (auch ganze Ordner, vom
Handy über die Dateiauswahl), *Aus den Dateien* auch **Videos**; **Klick auf einen Eintrag**: Dauer (Videos laufen ihre
Länge), gültig ab/bis, Wochentage, Uhrzeit von–bis (auch über Mitternacht) – ein Eintrag läuft nur, wenn auch die Datei
gültig ist. **Automatisch**: alle gültigen Dateien mit einem **Schlagwort**, nach Name, neueste zuerst oder zufällig.
Dauer je Bild/PDF-Seite für alle Einträge ohne eigene Dauer, leer = Sekunden des Bausteins. Im Layout der Baustein
**Playlist** (oder die Vorlage „Galerie Vollbild“): einpassen (Rand schwarz oder unscharf) oder füllen, Reihenfolge wie in
der Playlist/Name/neueste/zufällig, überblenden oder direkt – alle Fernseher zeigen dasselbe, Videos stumm und im Takt.
Auch als **Hintergrund-Diashow** (nur Bilder). Die Dateien kommen nicht in die Sicherung (die Playlists schon); offline
zeigen Player Bilder und PDFs der Playlists, seit 0.74 auch die Videos. **Seit 0.74:** *Läuft gerade nichts* nennt eine
Ersatz-Playlist, der Reiter **Zeitleiste** zeigt die nächsten 14 Tage je halbe Stunde (hell = Lücke). Das Videofenster
eines Kanals kann seine eigenen Medien aus einer Playlist nehmen (*Eigene Medien aus*), ein Einspieler kann eine
Playlist sein, die zur eingestellten Minute einmal durchläuft.
**Kompakt-Image (seit 0.86):** Einstellungen → System → Zustand → Karte *Kompakt-Image*: Hostname (auch `<name>.local`),
Schalter **Streammodus** (Standard aus = alle Geräte im Direktmodus; an = hohe Last, höchstens ein Kanal in Full HD, auch
für RTSP-Kameras und Pi-3-Player nötig), Uhrzeit und Stromversorgung. „Zu erledigen“ warnt, solange die Uhr nicht
abgeglichen ist (Zeitpläne bleiben auf dem zuletzt gültigen Stand), und bei Unterspannung/Drosselung (Benachrichtigung
„Raspberry Pi: Unterspannung oder Drosselung“).
**Ohne Router (Inselbetrieb, seit 0.98):** Einstellungen → Netzwerk (nur Kompakt-Image) wechselt zwischen *Heimnetz* und
*eigenem WLAN*. Schritt für Schritt, vergessenes WLAN-Passwort und Uhrzeit:
[Raspberry Pi](install/RASPBERRY-PI.md#ohne-router-betreiben-inselbetrieb-seit-098). Ist die Uhrzeit unbekannt, steht das oben in der
Verwaltung; eine Anmeldung mit *Verwalten* oder *Inhalte* stellt sie (nie *Nur lesen*). Weicht sie später um mehr als zwei
Minuten vom Handy ab, bietet der Hinweis **Uhrzeit vom Handy übernehmen** an. Zeit aus dem Internet, aus einer Echtzeituhr
oder von einer früheren Anmeldung überschreibt eine Anmeldung nie. Im Heimnetz ändert sich nichts.
**Speicherwächter**: Reserve von 2 GB bzw. 10 % der Platte bleibt immer frei; Uploads werden schon vor dem Übertragen
abgelehnt, wenn sie nicht passen. **Einstellungen → System → Zustand** zeigt, was wie viel belegt; bei wenig Platz Hinweis unter
„Zu erledigen“ und Benachrichtigung, ist die Reserve erreicht, sind Uploads gesperrt – alles andere läuft weiter.
Seit 0.48: **Speicherorte** – Einstellungen → Speicherorte: WebDAV (Nextcloud, ownCloud, NAS), SMB (nur SMB3) oder ein
Ordner auf dem Server (unter /mnt, /media, /srv; Docker: Volume nach /speicherorte) einmal eintragen, standardmäßig nur
lesend. Danach hat jedes Dateifeld den Knopf **Aus Speicherort**. Galerie-Ordner lassen sich mit einem Ordner
**verknüpfen** (neue/geänderte Bilder kommen von selbst, gelöschte gehen, von Hand hochgeladene bleiben),
Datenquellen lesen ihre Datei bei jedem Abruf aus dem Speicherort, und die automatische Sicherung kann zusätzlich in
einen Speicherort mit Schreibrecht (experimentell; auf einen USB-Datenträger seit 0.87 nicht mehr). Passwörter bleiben nur auf dem Server (nicht in Sicherungen).
Seit 0.87: **USB-Datenträger** als Art der Speicherorte (Installations-ISO und Kompakt-Image): Stick oder Festplatte
anstecken, unter Einstellungen → Speicherorte → Neuer Speicherort → Art „USB-Datenträger“ aus der Liste der
angeschlossenen wählen (FAT, exFAT, NTFS, ext4). SignageCast bindet ihn so ein, dass darauf nichts ausgeführt werden
kann; ohne „Schreiben erlauben“ nur lesend (ext4 mit Schreibrecht: Ordner „SignageCast“ als Ziel wählen). Als Ablage für
Medien wie SMB/WebDAV: Der Server übernimmt Kopien, Abziehen stört die Wiedergabe nie. Abgezogen: Hinweis unter „Zu
erledigen“, verknüpfte Playlists bleiben, wie sie sind, die Sicherung landet weiter auf dem Server. In LXC und Docker
den Datenträger auf dem Host einbinden und als Ordner auf dem Server durchreichen ([INSTALL.md](INSTALL.md#usb-drives-since-087)).
Seit 0.21: **PDF** als Baustein (bis 50 Seiten, blättert nach der Uhr), **Zeitraum** je Baustein
(„ab“/„bis“, ohne Uhrzeit der ganze Tag), **Notfall-Vollbild** (📢 Durchsage oben rechts, Vorlagen unter Einstellungen → Durchsage-Pult; im Pult für Zugänge mit
dem Recht dazu; Webhook `POST /alarm`, beenden mit `{"aus": true}`) und **Fernseher über Home Assistant schalten**
(Kanäle → „Über HA schalten“: bei „schwarz“ aus, danach wieder an – nur beim Wechsel).
Seit 0.22: **Kodierung je Fernseher** (Kanäle → Videostream → „Kodierung (für Fortgeschrittene)“): Encoder
(Automatisch, VAAPI, Intel Quick Sync ab 11./12. Generation, NVIDIA NVENC experimentell, Software libx264), Preset
(ultrafast bis medium, Standard veryfast), Tune (zerolatency oder keins) und B-Frames (0–4, Standard 0) – mit Erklärung
je Feld; was hier nicht geht, ist ausgegraut, jede Änderung wird vorher kurz probekodiert, sonst bleibt „Automatisch“.
Seit 0.29: **Ausgabe** Standard Full HD (ein 4K-Fernseher rechnet selbst hoch; spart Bitrate) und **Aufnahme (Browser)** je
Fernseher: 720p (spart CPU, Live-Videos in 720p), 1080p (Standard) oder 1440p (schärfer, deutlich mehr CPU) – das Layout
bleibt 1920 × 1080 Punkte. Danach FAQ zu Bild, Ton, Hardware, Datenschutz, Umzug und Webhook-Schlüssel.

**Ohne Grafikkarte (seit 0.69):** Findet SignageCast keine nutzbare Grafik, starten neue Geräte im **Direktmodus**
(Pi 4/5, PC; Browser-Geräte ohnehin), und der Einrichtungsassistent gibt dem Fernseher-Browser die Adresse der
TV-Seite statt des Videostreams. Vorhandene Geräte behalten ihren Modus. Der Streammodus bleibt je Gerät wählbar – dann
kodiert die CPU (H.264, höchstens Full HD, etwa ein Kern mehr je Kanal, solange jemand zuschaut); ein Hinweis steht an
der Wahl *Anzeige*, im Reiter *Videostream* des Kanals und im Leistungstest. Pi 3 und Zero 2 W gehen nur mit Stream.

**Samsung und Fernseher-Browser per Code (seit 0.70):** Am Gerät `http://<Server>:8890/samsung` (oder `/tv`) öffnen –
es zeigt einen Code und erscheint unter **Geräte** als *Neues Gerät wartet*. Code vergleichen, Name und Kanal wählen,
**Annehmen**. Samsung-Signage-Displays starten über den URL Launcher nach dem Einschalten von allein; bei Fernsehern die
Adresse als Startseite setzen. Pis mit Kopplungs-Image erscheinen dort genauso. Seit 0.71 steuert SignageCast
Samsung-Fernseher übers Netzwerk (einmal „Zulassen“ am Fernseher): Seite öffnen/neu laden, Lautstärke, aus/ein und auf
Wunsch automatisch öffnen, wenn der Fernseher an ist. Details: [PLAYER.md](PLAYER.md).

**Server oder Netz fällt aus (seit 0.51):** Player im **Direktmodus** mit Image ab 0.51 zeigen ihr letztes Layout mit dem
letzten Datenstand aus ihrer Offline-Kopie weiter – auch nach einem Neustart ohne Netz. Statt Live-Videos, Kameras und
Radio laufen eigene Medien oder ein ruhiges Bild, oben rechts steht eine durchgestrichene Weltkugel. **Durchsagen und
der Notfallbildschirm erreichen diese Bildschirme erst wieder, wenn die Verbindung zurück ist**, Zeitpläne stehen
still. Kanäle, die als Stream laufen (Browser des Fernsehers, Stream-Modus), bleiben stehen, wenn der Server steht.
Größe und Stand der Kopie: *Geräte* (Karte des Geräts), Grenze unter *+ Neues Gerät → Erweitert*.
Mehr: [PLAYER.md](PLAYER.md#offline-kopie-seit-051).
