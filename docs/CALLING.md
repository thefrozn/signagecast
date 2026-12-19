# SignageCast – calling system for practices (since 0.83)

[Deutsch](AUFRUF.md) · [Manual](MANUAL.md) · [API](API.md) · [← README](../README.md)

Patients or customers wait in the waiting room and are called: the screen shows the number (or the name) with the room,
together with a chime and a spoken call. It is operated from the **announcement panel** (reception, tablet) – or by the
practice software through the API.

## Set up

1. **Settings › Announcement panel › Calling (waiting room):** *Calling system on*, choose the **display** and add the
   **destinations** – rooms or counters, e.g. “Treatment room 2”, each with the channels or channel groups that show the
   call. Optionally **full screen** (seconds), **chime** and **speech** (the panel's voice).
2. **Accounts & access › Announcement panel:** tick **“may use calling”** for the reception's panel account. Without this
   right a panel does not see the queue at all (it may contain names).
3. **Layout of the waiting room:** add the element **“Calling (waiting room)”** – it shows the last calls with destination.

| Display | On screen and spoken | Note |
|---|---|---|
| **the number only** (default) | “Number 17 → Treatment room 2” | No name leaves the panel. A name in the panel is only for the staff. A number is required. |
| surname with title | “Ms Smith → Treatment room 2” | title Ms/Mr/none, surname = last word of the name |
| the full name | “Ms Jane Smith → Treatment room 2” | |

## Operate (panel)

At the top of the panel the card **Calling**: enter number, destination, optionally title and name, then **Add to queue**
or **Call now**. Per entry **Call** (then **Call again**), **Done** (disappears from the screen) and **Remove**. A
When calling, the entry's destination applies; the destination chosen above applies to new entries and to entries without
one. *Done* also forgets the entry at once.

- **Keyboard:** `Alt+N` jumps to the number field, `Enter` adds the entry, `Shift+Enter` calls at once, `Tab` reaches every
  button in the list.
- **Tablet:** large buttons, one column on narrow screens.
- A panel account limited to certain TVs only sees destinations whose channels are all its own (destinations without a
  channel not at all) – and only their entries; entries without a destination are only seen by unlimited panel accounts.
  A limited account adds entries only with one of its destinations.

**No calls without the server.** The screens fetch calls live from the server. Without the connection no call appears
– also not on a player that otherwise keeps playing offline. (The panel itself runs on the server too.)

## Practice software (API)

Through the [REST API](API.md) (`https://<IP>:19090/api/v1`, token with *read and write*):

```sh
SC=https://192.168.1.50:19090/api/v1
TOKEN=sct_...
# add and call at once – the name stays in SignageCast's memory only
curl -sk -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"number": "17", "salutation": "ms", "name": "Jane Smith", "target": "raum2", "call_now": true}' "$SC/aufrufe"
# queue (without names), call again, done
curl -sk -H "Authorization: Bearer $TOKEN" "$SC/aufrufe"
curl -sk -X POST -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"again": true}' "$SC/aufrufe/<id>/aufruf"
curl -sk -X POST -H "Authorization: Bearer $TOKEN" "$SC/aufrufe/<id>/erledigt"
```

`target` is the id of a destination (`GET /aufrufe` lists them under `targets`). The queue list **never** contains names
(`has_name` only says whether there is one). AI assistants (MCP) can add entries by number only and can neither read nor
pass names.

## Privacy (to hand to your data protection officer)

**What is processed?** Per queue entry: a number, optionally title and name of a person, the destination (room/counter),
times of adding and calling, status. Nothing else (no date of birth, no diagnosis).

**Where is it kept?** Only in the **memory** of the SignageCast service on your own server in your own network. It is
**never** written to: database, files, change log, history, backups, notifications, playback reports or server logs (the
service does not log requests). The spoken call (speech with Piper, local, no cloud) is made in memory and played from
there – it is not stored as a file either. Screenshots of devices (which may show a call) are also kept in memory only
since 0.83. Automatic tests check this for every version (a test name is in no file, database, log or backup after calls;
a screenshot creates no file). The service writes no core dump when it crashes (`LimitCORE=0`; in a Docker container the
container runtime decides). Like any memory, it may be written to swap by the operating system – to rule that out, run
the server without swap or with encrypted swap.

**For how long?** **Done** or **Remove** deletes an entry at once (also from memory). Otherwise the queue is emptied **at
midnight at the latest** and **on every restart** of the service. The sound of a call stays in memory until *Done* or
*Remove* (since 0.93.1, before up to 5 minutes longer), at most 5 minutes.

**Who sees names?**
- In the panel only accounts with the right “may use calling” (password, session, home network only; accounts limited to
  certain TVs see only their destinations).
- On screen only with the display *surname* or *full name*. With **“the number only” (default)** no name reaches the
  screens, the spoken call or the network outside the panel.
- Through the API names can be passed but not read. AI assistants (MCP): neither.
- Admin accounts see the screens in the live preview – with *surname* or *full name* that includes names.

**Transport:** panel (port 8890) and screens are in the local network. The panel understands http and https – use
**https** for names (`https://<IP>:8890/pult`). The API exists over https only. Players in direct mode do not store calls
(not in their offline copy either). If screens run from the **video stream** (port 8888, no login in the home network),
anyone in the network can watch the stream – that is what “the number only” is for.

**Limits the operator should know:**
- Whatever is on screen is visible to people present – the display setting decides whether that is a name.
- A **screenshot** of a device (admin › Devices › picture) shows what is playing – including a call. It is kept in memory
  only (gone at midnight and after a restart) but until then any admin account (every role, including *Read only*) can
  view and download it. Preview pictures of layouts never show calls; the live picture of a stream channel in the admin
  shows what the stream shows – including a call.
- Free **announcements** (text field of the panel) are not part of the calling system: their text is not logged, but the
  sound file of an announcement stays in the data folder until it ends. Use the calling system for names.

**For medical practices:** show **numbers instead of names**. A name on the waiting-room screen tells everyone present
who is waiting for which doctor or room. In **stream mode** the stream of a channel can be watched in the network without
any sign-in (port 8888) – run the screens in **direct mode** or keep screens and server in a network of their own
(see [SECURITY.md](../SECURITY.md) and [GO-LIVE.md](GO-LIVE.md)).

**Legal basis, duty to inform and consent** are up to the operator (e.g. a notice in the waiting room about the display).
SignageCast sends nothing to third parties.
