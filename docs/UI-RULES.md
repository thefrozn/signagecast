# SignageCast – UI rules for the admin page

[Deutsch](UI-RULES.de.md) · [Glossary](GLOSSARY.md) · [Contributing](../CONTRIBUTING.md) · [← README](../README.md)

These rules apply to every new feature in the admin page (`cockpit/signagecast/` – served on port 19090 and, while
there is no admin account, inside Cockpit; with accounts Cockpit only shows the way to 19090). Before you add
something, answer the decision tree in section 5 and state the answer in the pull request.

## 0. Where the rules come from

The rules are not invented here; they adopt proven patterns:

- **Shopify Polaris** – navigation is made of the things you manage (orders, products, customers), not of
  activities. So every feature sits where the thing it is about is.
- **Microsoft Azure portal** – every resource has the same frame: list, overview, topic tabs and activity log.
  If you can operate one thing, you can operate them all.
- **Home Assistant** – settings are a page of tiles, each with an icon, one sentence and a state. Even without
  technical knowledge you see at a glance what is set up and what is missing.
- **Apple Human Interface Guidelines** – depth comes step by step (progressive disclosure): the common things
  first, the rare ones on request. The interface stays calm without losing anything.

## 1. The menu is made of things (Shopify principle)

- Main menu items are plural nouns: things you create, look at and manage (e.g. channels, devices, layouts, media,
  data sources). Never activities, never technical terms.
- At most 7 main items, at most 2 levels.
- At the top: Overview (start page). At the bottom, separated: Settings.
- Actions such as announcement and emergency are fixed buttons in the header, not menu items.

## 2. Every thing has the same frame (Azure principle, lean)

- **List:** table with name, state in plain words, where it is used and last change. “+ New” at the top right,
  filter and search above the table.
- **Detail:** tabs in a fixed order:
  1. **Overview** – state, the most important values, quick actions
  2. **1 to 4 topic tabs**
  3. **History** – log of this thing, if there is one
- **Delete** is always at the bottom of the detail page, with a note where the thing is still used.
- **Child objects** (e.g. the topics of live videos) appear as a tab or list inside the parent, not in the main
  menu.
- **Building blocks (since 0.72.2):** new pages use `cockpit/signagecast/bausteine.js` – `listenZeile()` for a list row,
  `reiterLeiste()` / `reiterMarkieren()` / `reiterAnbinden()` for the tabs of a detail page, `erweitert()` for a
  collapsed “Advanced” section; a settings tile is one row in `KACHELN` (`gemeinsam.js`). The admin page is split by
  thing (`kanaele.js`, `geraete.js`, `medien.js`, …; start in `tv.js`), the data service likewise (`app/api_*.py`).

## 3. Settings like in Home Assistant

- Settings are a page of tiles. Each tile has an icon, a name, one sentence of description and a state
  (e.g. “connected”, “3 accounts”).
- Only what is set once, globally, belongs here: General, Home Assistant, Notifications, Accounts & access,
  AI assistants, Storage locations, Announcement panel and System (health, updates, backup, log).
- Accounts, passwords and access live in exactly one place: **Accounts & access**.

## 4. Calm through gradual depth (Apple principle)

- Every page shows the common things at the top. Rare ones go under a collapsible “Advanced”; technical fields
  (ID, header, ports) always go there.
- Creating something uses an assistant with few steps; advanced options come last.
- Help is an ⓘ with one sentence, no walls of text.

## 5. Decision tree for every new feature

Answer before building and state the answer in the pull request:

1. Do you create several of these and manage them? → **new thing.**
   Is it part of another thing? → **child object there.**
   Only if it stands on its own and is used often → **main menu.**
2. Is it a property or behaviour of an existing thing? → **section or tab on that thing’s detail page.**
3. Is it set once, globally? → **settings tile** (extend an existing tile before adding a new one).
4. Is it a one-off action? → **button on the thing or in the header**, never a menu item.
5. Is it about operation and maintenance? → **Settings › System.**

If none of these fits: do not bend the rules, ask the maintainer (issue or discussion).

## 6. Language

- One term per thing, the same everywhere. The [glossary](GLOSSARY.md) (German and English) is binding.
- State is always in plain words (“running”, “no connection for 10 min”), never only a colour or a code.
- Old addresses are redirected after every change (in `gemeinsam.js` the table `ALT`).

## 7. Documentation

- UI-RULES is part of the official documentation, linked from the README (section “Contributing”) and from
  [CONTRIBUTING.md](../CONTRIBUTING.md).
- [MANUAL.md](MANUAL.md) starts with the section “How the admin page is organised”, written for users without
  developer terms: things in the menu, settings as tiles, actions in the header, advanced options collapsed.
- The pull request template has the required field “Where does the feature go according to UI-RULES (section 5)?”.
- Every change to the menu updates UI-RULES, MANUAL and GLOSSARY in the same commit.

## 8. Agreed interpretation

Cases where the rules were not clear-cut, and how they are decided (since 0.65):

1. **7 main items** are counted without Overview and Settings; both stand apart at the start and the end.
2. **Accounts & access** holds everything used to log in *to SignageCast*: admin page, announcement panel, AI
   assistants, webhook. Credentials *for other services* (Home Assistant token, Telegram, e-mail, SMB/WebDAV, YouTube
   API, Tailscale/Headscale) stay with their connection; Accounts & access links to them.
3. **Live video automation** is global and therefore the “Live videos” tile; the collection links to it.
4. **Topics** are a child object of the collection (Live videos › Topics), only selected per channel.
5. **Clips** belong to Media (own, downloaded videos with a schedule).
6. **Remote sites** and **Live videos** are additional tiles because no existing tile fits.
7. The **layout designer** is a full-screen tool; it counts as a topic tab of the layout.
8. **History per thing** appears only where the log can assign an entry to that thing.
9. **“Video stream without viewers”** is about operation: Settings › System › Health.
10. A **detail panel on the right** (data sources, live videos) is allowed if it keeps the same order; full detail
    pages with tabs where several tabs are needed.
11. **Things with a picture** (layouts) keep tiles with a preview instead of a table; every tile shows the same as a
    table row (name, state, used by, last change), with search and “+ New” at the top right.
12. **Small things without a detail page:** single files (pictures, videos, PDFs) under Media › Files and single radio
    stations stay list entries with name, where they are used and delete with that note. Since 0.72 *Edit* unfolds a
    file's row (name, tags, validity, video window, add to playlist, delete) instead of opening a page.
13. **Media › Files** (since 0.72) is the media library: one table for all pictures, videos and PDFs; playlists and the
    video window use these files.
14. **Media › Playlists** (since 0.73, before *Galleries*) is a thing with list and detail page (Overview with
    *Playback*, Entries, Timeline, History). The duration and times of an entry are properties of the playlist, so they are set
    on its Entries tab (click an entry), not on the file. A playlist is shown by the layout element *Playlist*. A global option (*Convert videos*) lives under Settings › System › Health.
15. **Channels › Groups** (since 0.82) – channel groups are a thing with list and detail page (Overview, Channels,
    Bulk actions, History; Delete below with the accounts that are limited to the group). Decision tree point 1: you create
    several and manage them, they belong to channels → second level under *Channels*, no main item. A group passes
    nothing on; bulk actions are a tab of the group (one-off action on the thing). Groups as a target are chosen where the
    announcement, ticker or emergency screen is sent; groups for account limits under *Accounts & access*.
16. **Calling** (since 0.83) – no new thing in the menu and no new tile: the queue is operated in the **announcement
    panel** (its own page for the reception), the settings (display, destinations, full screen) extend the existing tile
    **Announcement panel** (point 3: extend a tile before adding one), the right to use it is a panel right under
    *Accounts & access*, the screen part is the layout element *Calling*.
17. **Media › Playback** (since 0.84) – playback reports evaluate files across channels: not a thing you create (no list
    of own objects), not a property of one file (it compares many) → a page on the second level of *Media*, where the
    files are. The count for one file sits in its opened row (point 12). Switching reports on/off and how long to keep
    them is a global setting of operation → *Settings › System › Log* (extends an existing tab, point 5).
18. **Compact image** (since 0.86) – hostname and stream mode are set once for the whole server and belong to operation
    → a card *Compact image* under *Settings › System › Health* (point 5, extends an existing tab, no new tile or menu
    item). It appears only on the compact image. The device *This computer (HDMI)* is the same thing as with the
    installation ISO (no second term). Clock and power warnings are entries under “To do” in the overview; their
    notification is an event in the existing notification settings.
19. **USB drive** (since 0.87) – you add several and manage them, but they are nothing of their own: a new *type* of the
    existing thing *storage location* under *Settings › Storage locations* (points 1 and 3, existing tile extended, no
    menu item). You only choose from the connected drives, never a free path. As target of the automatic backup it
    appears where storage locations can already be chosen (*Settings › System › Backup*); “unplugged” is an entry under
    “To do”. LXC and Docker do not have this type – there it is a *folder on the server*.
20. **Third-party keys** (since 0.88) – every field for a key of a third-party service has:
    - a direct link to **exactly** the place at the provider where you create the key or enable the API (no start
      page), plus **one sentence** of guidance. Links only to permanent, official addresses of the provider and only
      from the central list `cockpit/signagecast/anbieter.js` (checked by `tests/test_anbieter.py`);
    - a **“Test”** button that fetches exactly the data shown later and shows it as a preview – not a mere tick;
    - **specific errors** instead of “error”: what exactly is wrong and what to do.

    Examples: *Live videos › Automation* – “Enable YouTube Data API v3” and “Create API key” lead to the Google Cloud
    Console; “Test” shows three real live videos for the first search term; errors e.g. “Key valid, but the YouTube Data
    API v3 is not enabled in the Google project” or “Daily quota used up”. *Settings › Notifications* – “Open
    BotFather”; “Test” shows bot and chat and sends the test message; errors e.g. “Bot fine, but it does not know this chat ID
    – first send the bot a message in the chat”. *Settings › Remote sites* – “Create OAuth client” or Headscale's guide; “Test” shows the name of
    SignageCast in the tailnet and how many devices it has. Home Assistant has no key (login via trusted networks) and
    is therefore not covered by this rule.
21. **References open in the side panel** (since 0.88) – wherever a thing refers to another, a click opens that thing
    as a **side panel** on the right above the current page (“side peek” pattern). The panel shows the **normal detail
    page** with all rights of the role – no second, slimmed-down version (technically: the same admin in a frame,
    address `#<page>/<id>`). Closing (✕, Esc, click beside it) returns exactly to where you were; unsaved changes on the
    page below are kept, unsaved changes in the panel ask first. “Open fully” switches to the page itself. If the
    referenced thing has a problem, the reference shows a **warning sign ⚠**; a click on it opens the **cause** directly
    – also in the settings (e.g. a broken storage location instead of the data source using it, or the invalid YouTube
    key instead of the topic). A reference is either the name as a link (e.g. channels of a group, devices of a channel,
    channels of a layout, playlists of a file) or, for a selection, an **“Open”** button next to it (e.g. layout of a
    channel, channel of a device, playlist of a clip, in the layout editor the source of an element). Ctrl/⌘-click
    opens the reference as a normal page. “To do” on the overview opens entries about a single thing in the panel too.
    The elements *Live video* and *Radio station* show what the **channel** sets (topics, own media, clips, station) –
    a layout can run on several channels. Their properties therefore refer to the channels showing the layout; there
    each setting has its own “Open” (decision 2026-12-05).
22. **Google reviews** (since 0.89) – you add them per place and manage them, but they are nothing of their own: a new
    *type* of the existing thing *data source* (point 1, no menu item, like USB for storage locations). The place is
    **searched on Google and picked from the hits**, never typed as an address or ID. **Approval per review** is a
    property of that source and is a section on its detail page (point 2). The **Google key** is set once globally; it
    is the card “Google” at the top of the *Data sources* page because only data sources need it – like the YouTube
    key under *Live videos › Automatic* (interpretation 3), with everything from point 20 (links to the Places API
    (New), the key and the pricing; “Test” shows real reviews; specific errors), the estimate of requests per month and
    the switch **Stay free** with this month's count (a property of the key, therefore on the same card).
    The element *Google reviews* is in the layout editor under *Data*; only it can pick Google sources.
23. **Mood and Magical** (since 0.91) – nothing you create or manage: the element *Mood* is a new element type in the
    layout designer (point 7) in the elements bar under *Media*; the variant (fireplace, campfire, fire bowl, candles) is
    chosen from **tiles with a picture**, *Sparks* is a switch on its *Content* tab. The clips are loaded by the server
    itself on first use – no setting, no download page; until then the still picture shows. The four effects of
    *Magical* are a **group** in the existing tile picker of the *Animation* tab (exit only, under the common effects and
    in *Show all*), not a new tab or kind.
24. **Mood: groups and quality** (since 0.93) – the variants are shown in **groups** (Fire, Water, Nature, Sky) in the
    same tile picker; *Quality* (Standard/High) is a property of the element on its *Content* tab (point 2). Whether a
    device can play 4K/H.265 is a **hint on the device** on its detail page (point 2) and a warning symbol on the
    element in the layout designer; *Set to Standard* is a button next to the hint (point 4). A clip a device cannot
    play shows up under “To do” in the overview. No menu item, no tile, no new setting. Rule 9 applies.
25. **Seasonal decoration and snowfall** (since 0.95) – nothing you create or manage: *Seasonal decoration* is a new
    element type in the layout editor (point 7) in the elements bar under *Text & picture*; **group** (Christmas, New Year)
    and **object** are chosen from **tiles with a picture**, colour, motion and mirroring are on its tabs *Content* and
    *Look*. The period is the existing one on the tab *When*; the only new thing there is the switch **every year**
    (point 2, a property of the period). **Snowfall** is a property of the layout and sits on the side tab *Layout*
    (point 2). No menu entry, no tile, no new setting.
26. **Network of the compact image** (since 0.98) – home network or own Wi-Fi (*island mode*) is set once for the whole
    device → a tile of its own, *Settings › Network* (point 3), no menu item. It appears only on the compact image;
    elsewhere the network belongs to the operating system. Before the change the dialog names the new way to the admin.
    The clock in island mode is a hint at the top of every page (with a button if it differs), not a setting of its own.

## 9. The user decides, SignageCast gives hints

Since 0.93. Choices are **not** locked because hardware is missing or suspected to be missing, and they are **never
switched behind the user's back**. Instead a clear hint stands next to them: what the choice needs, which device
probably cannot handle it, what it costs – and, where it helps, a button for the recommended choice that changes
something only **after a click**. Locked (greyed out, with one sentence why) is only what **does not exist technically**
or would be **unsafe**.

Example: element *Mood*, setting *Quality*:

- “High” is greyed out for campfire and fire bowl: “There is no 4K recording for this variant” – that version does not
  exist.
- With “High” the panel always says what it needs (4K with H.265, a suitable device, more storage on the players) and
  where it does not play (stream and own players with Debian Chromium) – honest, not glossed over.
- If a device of a channel reports that it probably cannot play 4K/H.265, a warning symbol appears on the element and
  on the device detail page with “Set to Standard”. The choice stays “High” until someone clicks.
- In a stream below 4K: “The server scales 4K down – more load, no visible gain” – a hint, not a lock.
- If a device still cannot play the quality, it shows the still picture (never a black picture) and reports it; it does
  not play the other quality instead.
