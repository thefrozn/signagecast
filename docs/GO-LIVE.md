# Going live – checklist for real use

[Documentation](README.md) · *Deutsch weiter unten*

Before SignageCast runs where customers, patients or guests see it, go through this list once. Each point names where
to do it. Background on ports and encryption: [SECURITY.md](../SECURITY.md).

## Access
- [ ] **Start password changed** – *Settings › Accounts & access*. Docker/Podman: the start password is in the
  container log until you change it.
- [ ] **Named accounts with roles instead of one shared admin** – *Manage* only for the people who look after the
  system, *Content* (limited to channels if needed) for editors, *Read only* for everyone else. Remove accounts of people
  who leave; for browser devices then use *Create new link* once.
- [ ] **Announcement panel and calling** only for accounts that need it (right “may use calling”); open the panel with
  `https://<server>:8890/pult`.
- [ ] **Cockpit (9090) and ssh only from the admin network** (firewall on the server or router), never from the screens'
  network or guest Wi-Fi.

## Network
- [ ] **Screens and server in a network or VLAN of their own**, separated from guest Wi-Fi and other devices. Port 8890
  runs unencrypted for the devices and the stream on port 8888 has no sign-in.
- [ ] **Access from outside only through Tailscale/Headscale** ([REMOTE.md](REMOTE.md)) or a reverse proxy with TLS –
  never open ports to the internet.
- [ ] **Island mode** (compact image without a router): the **Pi and its plug out of reach** (three short starts show the Wi-Fi
  password), the Wi-Fi password only for staff, and know what happens after a power cut: the clock is unknown until someone
  logs in ([Raspberry Pi](install/RASPBERRY-PI.md#running-without-a-router-island-mode-since-098)).
- [ ] **Calling system:** show **numbers, not names**, where others can read along (waiting rooms) –
  [CALLING.md](CALLING.md#privacy-to-hand-to-your-data-protection-officer). Prefer **direct mode** for screens that show
  calls. Put the element **“Calling (waiting room)”** (last calls) into the layout: a call made while a screen was offline then still
  shows up in the list when it is back; the full-screen call shows only right at the moment of calling.

## Updates
- [ ] **Maintenance window outside opening hours** – *Settings › System › Updates › Maintenance window*; automatic updates
  run only inside it and only while nobody is watching.
- [ ] **System updates** at least *security updates automatically* (same page).
- [ ] You know the way back: *Settings › System › Updates › Restore state before the update*
  ([MANUAL.md](MANUAL.md#going-back-to-an-older-version-state-before-the-update-since-085)).

## Backup
- [ ] **Automatic backup with credentials to a second place** – *Settings › System › Backup*, target a storage location
  that is not the server itself (NAS, USB drive). The backup *with credentials* contains secrets: keep it where only
  admins can read it.
- [ ] **Restore tested once** – restore a backup on a test installation and check accounts, layouts and devices.

## Power and failure
- [ ] **The server starts by itself after a power cut** – in the BIOS (“power on after AC loss”) or in Proxmox
  (*Start at boot* of the container/VM).
- [ ] **Behaviour checked:** players in direct mode keep showing their offline copy while the server is away and catch
  up when it is back; screens in stream mode need the server. Pull the plug once before opening and watch it come back.
- [ ] A **UPS** for server and network if a short outage must not interrupt the screens.

## People
- [ ] **Privacy:** internet features you do not need switched off, the measures from [PRIVACY.md](PRIVACY.md)
  copied into your records; with remote maintenance by a third party, an agreement in place.
- [ ] **Contacts written down:** who looks after the system on site, who has *Manage*, who to call when a screen stays
  black – and where the passwords are kept.

---

## Deutsch

Bevor SignageCast dort läuft, wo Kunden, Patienten oder Gäste es sehen, diese Liste einmal durchgehen. Hintergrund zu
Ports und Verschlüsselung: [SECURITY.md](../SECURITY.md#sicherheit-deutsch).

**Zugang**
- [ ] **Startpasswort geändert** – *Einstellungen › Konten & Zugang*. Docker/Podman: Das Startpasswort steht bis zur
  Änderung im Protokoll des Containers.
- [ ] **Benannte Zugänge mit Rollen statt eines gemeinsamen Admins** – *Verwalten* nur für die, die das System betreuen,
  *Inhalte* (bei Bedarf auf Kanäle beschränkt) für die Pflege, *Nur lesen* für alle anderen. Zugänge Ausscheidender
  entfernen; danach bei Browser-Geräten einmal *Neuen Link erzeugen*.
- [ ] **Durchsage-Pult und Aufrufe** nur für Zugänge, die es brauchen (Recht „darf Aufrufe bedienen“); das Pult über
  `https://<server>:8890/pult` öffnen.
- [ ] **Cockpit (9090) und ssh nur aus dem Admin-Netz** (Firewall am Server oder Router), nie aus dem Netz der Bildschirme
  oder dem Gäste-WLAN.

**Netz**
- [ ] **Bildschirme und Server in ein eigenes Netz oder VLAN**, getrennt von Gäste-WLAN und anderen Geräten. Port 8890
  läuft für die Geräte unverschlüsselt, der Stream auf Port 8888 hat keine Anmeldung.
- [ ] **Zugriff von außen nur über Tailscale/Headscale** ([REMOTE.md](REMOTE.md#deutsch-kurz)) oder einen Reverse-Proxy mit
  TLS – nie Ports ins Internet öffnen.
- [ ] **Inselbetrieb** (Kompakt-Image ohne Router): **Pi und Stecker außer Reichweite** (drei kurze Starts zeigen das
  WLAN-Passwort), das WLAN-Passwort nur fürs Personal, und bekannt ist, was nach einem Stromausfall gilt: Die Uhrzeit ist
  unbekannt, bis sich jemand anmeldet ([Raspberry Pi](install/RASPBERRY-PI.md#ohne-router-betreiben-inselbetrieb-seit-098)).
- [ ] **Aufrufsystem:** **Nummern statt Namen** anzeigen, wo andere mitlesen (Wartezimmer) –
  [AUFRUF.md](AUFRUF.md#datenschutz-zum-weitergeben-an-den-datenschutzbeauftragten). Bildschirme, die Aufrufe zeigen,
  möglichst im **Direktmodus**. Den Baustein „Aufruf (Wartezimmer)“ (letzte Aufrufe) ins Layout nehmen: Ein Aufruf, während ein
  Bildschirm offline war, steht dann nach dem Wiederkommen noch in der Liste; das Vollbild erscheint nur im Moment des
  Aufrufs.

**Updates**
- [ ] **Wartungsfenster außerhalb der Öffnungszeiten** – *Einstellungen › System › Updates › Wartungsfenster*;
  automatische Updates laufen nur darin und nur, wenn niemand zusieht.
- [ ] **Systemupdates** mindestens *Sicherheitsupdates automatisch* (gleiche Seite).
- [ ] Der Rückweg ist bekannt: *Einstellungen › System › Updates › Stand vor dem Update wiederherstellen*.

**Sicherung**
- [ ] **Automatische Sicherung mit Zugangsdaten an einem zweiten Ort** – *Einstellungen › System › Sicherung*, Ziel ein
  Speicherort, der nicht der Server selbst ist (NAS, USB-Datenträger). Die Sicherung *mit Zugangsdaten* enthält
  Geheimnisse: nur dort ablegen, wo nur Admins lesen können.
- [ ] **Wiederherstellung einmal getestet** – eine Sicherung auf einer Testinstallation einspielen und Zugänge, Layouts und
  Geräte prüfen.

**Strom und Ausfall**
- [ ] **Der Server startet nach einem Stromausfall von selbst** – im BIOS („Power on after AC loss“) oder in Proxmox
  (*Beim Booten starten* des Containers/der VM).
- [ ] **Verhalten geprüft:** Player im Direktmodus zeigen ohne Server ihre Offline-Kopie weiter und holen nach, wenn er
  zurück ist; Bildschirme im Stream-Modus brauchen den Server. Vor der Eröffnung einmal den Stecker ziehen und zusehen,
  wie alles wiederkommt.
- [ ] Eine **USV** für Server und Netz, wenn ein kurzer Ausfall die Bildschirme nicht unterbrechen darf.

**Menschen**
- [ ] **Datenschutz:** nicht benötigte Internet-Funktionen ausgeschaltet, die Maßnahmen aus [PRIVACY.de.md](PRIVACY.de.md)
  ins eigene Verzeichnis übernommen; bei Fernwartung durch Dritte eine Vereinbarung getroffen.
- [ ] **Ansprechpartner aufgeschrieben:** wer das System vor Ort betreut, wer *Verwalten* hat, wen man anruft, wenn ein
  Bildschirm schwarz bleibt – und wo die Passwörter liegen.
