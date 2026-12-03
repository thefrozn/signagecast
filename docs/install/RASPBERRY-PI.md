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
| Passwort vergessen | [Zurücksetzen](../INSTALL.md#forgot-the-password-reset) |
