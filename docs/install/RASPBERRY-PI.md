# SignageCast on a Raspberry Pi (compact image)

[← installation](../INSTALL.md) · [README](../../README.md) · *Deutsch weiter unten*

One Raspberry Pi is the server **and** shows a channel on its own TV. More TVs can be added later.

> **Not tested on a real Pi yet** (only in an emulator). Please report how it went in an
> [issue](https://github.com/thefrozn/signagecast/issues).

## You need

- **Raspberry Pi 4 or 5 with at least 4 GB** (Pi 3 or smaller does not work)
- the **official power supply** (Pi 4: 15 W, Pi 5: 27 W)
- a **USB SSD** (best) or a **microSD card A2 / “High Endurance”**, 16 GB or more
- HDMI cable to the TV, network cable (or Wi-Fi, see below)
- a computer with [Raspberry Pi Imager](https://www.raspberrypi.com/software/)

## Step by step

1. Download **`signagecast-kompakt-vX.Y.Z.img.xz`** from the [latest release](https://github.com/thefrozn/signagecast/releases/latest).
2. Open Raspberry Pi Imager: *Choose OS* → **Use custom** → the downloaded file. *Choose storage* → your SSD or card.
   When asked for **OS customisation: “No”**. Write.
3. Plug SSD/card, HDMI, network cable and power into the Pi. The first start takes **a few minutes**.
4. The TV shows the **address**, e.g. `https://signagecast.local:19090`, and a **start password**. Open the address on
   your computer or phone (accept the certificate warning once), log in as **`tvadmin`** with the start password.
5. Set your own password, follow the setup assistant – done. The TV now shows your first channel.

**No network cable?** After about two minutes the Pi opens the Wi-Fi **SignageCast-xxxx** (password on the TV). Connect
your phone, open `http://10.42.0.1`, choose your Wi-Fi, enter its password. Then continue with step 4.
**No router at all?** See the next section.

## Running without a router (island mode, since 0.98)

For a food truck, a market stall or a fair: the Pi opens a Wi-Fi of its own – permanently, without router and internet.
You manage it with your phone. Live videos, weather and other internet content are not available then.

> The Wi-Fi part is **not tested on a real Pi yet**.

1. Start the Pi **without** a network cable. After about two minutes the TV shows the Wi-Fi **SignageCast-xxxx** and its
   password. Connect your phone, open `http://10.42.0.1` and tap **Run without a router**. Name and password stay the same.
2. The TV now shows **two QR codes**: 1. join the Wi-Fi, 2. open the admin. The same is written next to them as text.
3. On the phone, tap **Continue**, then **Open admin** (accept the certificate warning once) and log in as **`tvadmin`** with the
   start password from the TV. If the phone says “no internet”, choose *stay connected*.
4. Set your own password and finish the setup assistant. After that the TV shows your channel and no credentials any more.

**Already set up?** *Settings › Network* switches between *home network* and *own Wi-Fi* at any time, and changes name and
password of the Wi-Fi. If the home network cannot be reached, the own Wi-Fi comes back by itself. A plugged-in network
cable keeps working in island mode; there is no way from the own Wi-Fi into the wired network.

**Forgot the Wi-Fi password?** Unplug the Pi **three times shortly after switching it on**: plug in, wait about 30 seconds
(until the logo is there), unplug – three times, each time before a minute is over. At the fourth start the TV shows the QR
codes, name and password for **10 minutes**. The admin password does not change. Anyone who can reach the plug can do
this, so keep the Pi out of reach.

**The clock:** without internet the Pi does not know the time after a power cut. It takes the time from your phone when you
**log in** to the admin or the announcement panel. Until then schedules and time ranges pause, the TV shows the channel's
normal layout, and clock, date and countdown are hidden. To avoid that, leave the Pi powered or add a **real-time clock
battery** (recommended, not required: Pi 5 – battery for the built-in connector; Pi 4 – a clock module that the system
recognises as `rtc0`).

## Later

- **Updates:** *Settings › System › Updates*. The display keeps running; if an update fails, the Pi goes back by itself.
- **Undo an update:** *Settings › System › Updates* → *Restore state before the update*.
- **More TVs:** *Devices* → *+ New device*.

## Problems

| On the TV | What to do |
|---|---|
| “This device is too small” | Use a Pi 4 or 5 with at least 4 GB. |
| Nothing / rainbow screen | Write the image again; try another card or SSD. Pi 4 with an old bootloader: Raspberry Pi Imager → *Misc utility images* → *Bootloader* → write to a card, start the Pi with it once. |
| Warning “under-voltage” in the admin | Use the official power supply. |
| Island mode: forgot the Wi-Fi password | [Three short starts](#running-without-a-router-island-mode-since-098) |
| Lost the password | [Reset](../INSTALL.md#forgot-the-password-reset) |

---

# SignageCast auf einem Raspberry Pi (Kompakt-Image)

Ein Raspberry Pi ist Server **und** zeigt einen Kanal am eigenen Fernseher. Weitere Fernseher kann man später dazunehmen.

> **Noch nicht auf einem echten Pi getestet** (nur im Emulator). Bitte in einem
> [Issue](https://github.com/thefrozn/signagecast/issues) berichten, wie es lief.

## Du brauchst

- **Raspberry Pi 4 oder 5 mit mindestens 4 GB** (Pi 3 oder kleiner geht nicht)
- das **offizielle Netzteil** (Pi 4: 15 W, Pi 5: 27 W)
- eine **USB-SSD** (am besten) oder **microSD-Karte A2 / „High Endurance“**, ab 16 GB
- HDMI-Kabel zum Fernseher, Netzwerkkabel (oder WLAN, siehe unten)
- einen Computer mit dem [Raspberry Pi Imager](https://www.raspberrypi.com/software/)

## Schritt für Schritt

1. **`signagecast-kompakt-vX.Y.Z.img.xz`** aus dem [neuesten Release](https://github.com/thefrozn/signagecast/releases/latest) laden.
2. Raspberry Pi Imager öffnen: *OS wählen* → **Eigenes Image** → die geladene Datei. *SD-Karte wählen* → SSD oder Karte.
   Frage nach **OS-Anpassungen: „Nein“**. Schreiben.
3. SSD/Karte, HDMI, Netzwerkkabel und Strom an den Pi. Der erste Start dauert **ein paar Minuten**.
4. Der Fernseher zeigt die **Adresse**, z. B. `https://signagecast.local:19090`, und ein **Startpasswort**. Adresse am
   Computer oder Handy öffnen (Zertifikatswarnung einmal bestätigen), als **`tvadmin`** mit dem Startpasswort anmelden.
5. Eigenes Passwort setzen, dem Einrichtungsassistenten folgen – fertig. Der Fernseher zeigt jetzt deinen ersten Kanal.

**Kein Netzwerkkabel?** Nach etwa zwei Minuten öffnet der Pi das WLAN **SignageCast-xxxx** (Passwort steht am
Fernseher). Handy verbinden, `http://10.42.0.1` öffnen, dein WLAN wählen, Passwort eingeben. Dann weiter mit Schritt 4.
**Gar kein Router?** Siehe nächster Abschnitt.

## Ohne Router betreiben (Inselbetrieb, seit 0.98)

Für Imbisswagen, Marktstand oder Messe: Der Pi spannt ein eigenes WLAN auf – dauerhaft, ohne Router und ohne Internet.
Verwaltet wird er mit dem Handy. Live-Videos, Wetter und andere Inhalte aus dem Internet gibt es dann nicht.

> Der WLAN-Teil ist **noch nicht auf einem echten Pi getestet**.

1. Den Pi **ohne** Netzwerkkabel starten. Nach etwa zwei Minuten zeigt der Fernseher das WLAN **SignageCast-xxxx** und sein
   Passwort. Handy verbinden, `http://10.42.0.1` öffnen und auf **Ohne Router betreiben** tippen. Name und Passwort
   bleiben dieselben.
2. Der Fernseher zeigt jetzt **zwei QR-Codes**: 1. WLAN beitreten, 2. Verwaltung öffnen. Daneben steht alles in Klarschrift.
3. Am Handy auf **Weiter**, dann **Verwaltung öffnen** tippen (Zertifikatswarnung einmal bestätigen) und als **`tvadmin`** mit
   dem Startpasswort vom Fernseher anmelden. Meldet das Handy „kein Internet“, *verbunden bleiben* wählen.
4. Eigenes Passwort setzen und den Einrichtungsassistenten abschließen. Danach zeigt der Fernseher deinen Kanal und keine
   Zugangsdaten mehr.

**Schon eingerichtet?** *Einstellungen › Netzwerk* wechselt jederzeit zwischen *Heimnetz* und *eigenem WLAN* und ändert Name
und Passwort des WLANs. Ist das Heimnetz nicht erreichbar, kommt das eigene WLAN von selbst zurück. Ein eingestecktes
Netzwerkkabel funktioniert im Inselbetrieb weiter; aus dem eigenen WLAN führt kein Weg ins Kabelnetz.

**WLAN-Passwort vergessen?** Den Pi **dreimal kurz nach dem Einschalten vom Strom trennen**: einstecken, etwa 30 Sekunden
warten (bis das Logo da ist), ausstecken – dreimal, jeweils bevor eine Minute um ist. Beim vierten Start zeigt der
Fernseher **10 Minuten** lang QR-Codes, Name und Passwort. Das Passwort der Verwaltung ändert sich nicht. Das kann jeder,
der an den Stecker kommt – den Pi also außer Reichweite anbringen.

**Die Uhrzeit:** Ohne Internet kennt der Pi nach einem Stromausfall die Uhrzeit nicht. Er übernimmt sie vom Handy, wenn du
dich an der Verwaltung oder am Durchsage-Pult **anmeldest**. Bis dahin ruhen Zeitpläne und Zeiträume, der Fernseher zeigt
das normale Layout des Kanals, und Uhr, Datum und Countdown sind ausgeblendet. Wer das vermeiden will, lässt den Pi am
Strom oder ergänzt eine **Echtzeituhr** (empfohlen, nicht nötig: Pi 5 – Batterie am eingebauten Anschluss; Pi 4 – ein
Uhrmodul, das das System als `rtc0` erkennt).

## Später

- **Updates:** *Einstellungen › System › Updates*. Die Anzeige läuft weiter; geht ein Update schief, kehrt der Pi von selbst zurück.
- **Update rückgängig:** *Einstellungen › System › Updates* → *Stand vor dem Update wiederherstellen*.
- **Weitere Fernseher:** *Geräte* → *+ Neues Gerät*.

## Probleme

| Am Fernseher | Was tun |
|---|---|
| „Dieses Gerät ist zu klein“ | Pi 4 oder 5 mit mindestens 4 GB nehmen. |
| Nichts / Regenbogenbild | Image neu schreiben; andere Karte oder SSD probieren. Pi 4 mit altem Bootloader: Raspberry Pi Imager → *Misc utility images* → *Bootloader* → auf eine Karte schreiben, Pi einmal damit starten. |
| Warnung „Unterspannung“ in der Verwaltung | Offizielles Netzteil nehmen. |
| Inselbetrieb: WLAN-Passwort vergessen | [Dreimal kurz starten](#ohne-router-betreiben-inselbetrieb-seit-098) |
| Passwort vergessen | [Zurücksetzen](../INSTALL.md#forgot-the-password-reset) |
