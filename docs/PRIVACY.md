# SignageCast – Privacy

[README](../README.md) · [Documentation](README.md) · [Deutsch](PRIVACY.de.md)

This page describes which data SignageCast stores and which connections it makes to the internet. It is meant for
operators and their data protection officers. Not legal advice.

## Summary

- SignageCast runs **on your own server**. There is no SignageCast cloud, no account with the maker and **no
  telemetry**: no usage data is sent to the maker.
- Under the GDPR the **controller** is whoever runs SignageCast (the practice, the shop). The maker does not see or
  process the data.
- Some features fetch data from the internet (weather, YouTube, update notice). The provider then sees the **IP address**
  of the site. What happens **by itself** with the default settings is in the first table below; everything can be
  switched off.
- The **calling system** stores no names and no numbers – see [CALLING.md](CALLING.md#privacy-to-hand-to-your-data-protection-officer).

## Stored data

Everything is on the server under `/var/lib/signagecast/` (Docker: `/data/`), readable only by the service user
`signagecast`. Database: `signagecast.db` (SQLite).

| Data | Where | Content | How long |
|---|---|---|---|
| Accounts (`konto`) | database | name, role, channel rights, creation time, password only as PBKDF2 hash | until the account is deleted |
| Change log (`protokoll`) | database | who (account/access) changed which area when – **never values**, no passwords, no announcement texts | at most 500 entries, older ones drop out |
| Layouts and versions (`layout`, `layout_version`) | database | layout content (texts, prices, pictures) | 10 old versions per layout, 10 deleted layouts |
| Playback reports (`wiedergabe`) | database | which file ran when on which channel/device | adjustable, default 90 days, deleted at night; can be switched off |
| Media library and playlists (`mediathek_datei`, `playlist`, `playlist_eintrag`) | database + folder | uploaded pictures, videos, PDFs | until deleted |
| Channel groups (`kanalgruppe`) | database | names and channel assignment | until deleted |
| Keys for AI computers and the API (`ki_zugang`, `api_token`) | database | name, rights, key only as SHA-256 hash | until removed |
| Technical data (`meta`) | database | database state (version, migrations) | permanent |
| Settings | `einstellungen.json` | location (coordinates), TVs, channels, credentials for services (Telegram, e-mail, API keys, storage locations) | until changed |
| Devices | folder `player/` | name, model, device key; log sent by the device (at most 300 KB) | until the device is deleted |
| Remote maintenance | `fernwartung.json` | device, account, start, end, reason of each session – no input | at most 200 sessions |
| Web page photos | folder | last screenshot of each web page you entered | overwritten with each photo |
| Network of the compact image (since 0.98) | folder `.system/` (root only), `browser-zone` | in island mode: name and password of the own Wi-Fi, number of short starts, time zone of the browser that set the clock | until changed or switched to the home network (the time zone stays, unused) |
| Backup | ZIP (local or storage location) | settings and media; credentials and accounts **only** in the password-protected ZIP (AES-256) | as long as you keep it |

**Only in memory** (gone after a restart): IP addresses, last state and screenshot of the devices (screenshots also forgotten at midnight), pairings in progress, the calling
queue (names, numbers), login sessions, and since 0.96 the time a webhook key was last sent in the address (`?token=`) – only the time, never the key or the sender, for a hint in the admin.

**Not stored:** web server access logs (no list of IP addresses and page views), content of announcements and calls,
viewers or people in front of the screen (SignageCast does no camera analysis).

**On the players** (Raspberry Pi, PC player): device key and server address; with the offline copy also the page content
(media, texts) for running without network – without calls and announcements.

**System log** (journald): start, errors, updates, end of remote maintenance sessions. Kept as the operating system is
configured.

## Connections to the internet

### By themselves, with the default settings

In **island mode** (compact image without a router, since 0.98) there is no internet; the attempts below then fail.

| What | Target | Sent | Switch off |
|---|---|---|---|
| Update notice | GitHub (`api.github.com`) | IP address; once a day | not possible at the moment (firewall: block `api.github.com`) |
| Weather | MET Norway (`api.met.no`) | IP, coordinates of the location (4 decimals) | only by *Weather source* → Home Assistant |
| Live videos and nightly search | YouTube (`youtube.com`, `youtube-nocookie.com`, with your own key `googleapis.com`) | IP; in direct mode from every device | search: "search for new live videos every day" off; live videos off per TV or video window "own media only" |

The business templates show only your own media; the nightly search is still on until you switch it off.

### Only when you set up the feature

| Feature | Target | Sent |
|---|---|---|
| Severe weather element | German Weather Service (`maps.dwd.de`) | IP, coordinates |
| Place search (connection) | OpenStreetMap Nominatim (`nominatim.openstreetmap.org`) | IP, search text |
| Radio | station directory radio-browser.info, the station itself | IP, region of the location for suggestions |
| Newsflash "100 seconds" | Tagesschau (`tagesschau.de`) | IP |
| Google reviews | Google Places (`places.googleapis.com`) | IP, your API key, place ID |
| Data sources (templates: water level, pollen, price, holidays) | the address you enter, e.g. `pegelonline.wsv.de`, `opendata.dwd.de`, `coingecko.com`, `calendar.google.com` | IP, key if any |
| Web page element | the page you enter | IP (fetched by the server or the device) |
| Notifications | Telegram (`api.telegram.org`) or your mail server | text of the message (faults, no personal data) |
| Announcements (speech) | GitHub and Hugging Face (`huggingface.co`), once | IP; downloads Piper and the voice, offline afterwards |
| Remote sites | Tailscale (`tailscale.com`) or your Headscale | IP, device names in the provider's network |
| Downloading a player image | GitHub | IP |
| Home Assistant, storage locations (SMB/WebDAV), cameras | your own devices | credentials only to them |

**Installation and system updates** download packages from GitHub (`github.com`, `githubusercontent.com`), Debian (`debian.org`), Raspberry Pi
(`raspberrypi.com`) and – for remote sites – Tailscale (`tailscale.com`). PC players set their clock from Debian's time
servers.

**AI assistants** (MCP) connect from your computer to SignageCast, not the other way round. What the assistant reads goes
to the assistant's provider – that is the operator's decision.

**TV browsers** (Samsung, Fire TV …) and phones have their own connections to their makers; SignageCast has no influence
on them.

Plain links in the admin (e.g. to guides at `developers.google.com`, `core.telegram.org`, `t.me`, `headscale.net`,
`console.cloud.google.com`) are opened only by your browser when you click them.

## Technical and organisational measures (template)

To copy into the operator's record of processing activities – adapt to your setup.

- **Access:** named accounts with roles (*Manage*, *Content*, *Read only*) and channel rights; the start password is
  valid only until it is changed; passwords only hashed (PBKDF2).
- **Transfer:** admin over HTTPS (Docker: HTTP – put your own HTTPS proxy in front); devices sign every request
  (HMAC-SHA256); pairing with a confirmation code.
- **Storage:** data only on your own server, files readable only by the service user; keys only as hashes.
- **Logging:** change log without values, remote maintenance log; no access logs.
- **Deletion:** playback reports after the set period; calls only in memory; devices, accounts and media can be deleted
  in the admin.
- **Availability:** backup as ZIP (with credentials only encrypted), offline copy on the players, updates in the
  maintenance window.
- **Remote maintenance:** only with the role *Manage* (or through Cockpit with the system account), every session
  logged.

## Notes for operators

1. **Waiting rooms:** show numbers instead of names in the calling system where others can read along.
2. **Pictures of people** (team photos, gallery) only with consent.
3. **Switch off internet features** you do not need (tables above). The update notice and the weather (without Home
   Assistant) can only be blocked with a firewall at the moment.
4. **Remote maintenance by third parties** (service providers outside your business) usually needs a data processing
   agreement (Art. 28 GDPR); for professions bound by secrecy also a confidentiality obligation.
5. **Backups** contain media and settings – keep them like other business data.

See also: [Going live](GO-LIVE.md) · [Security](../SECURITY.md) · [Legal notes](LEGAL.md)
