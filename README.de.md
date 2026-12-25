<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/logo/signagecast-wortmarke-poliert-dunkel.png">
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo/signagecast-wortmarke-poliert-dunkel.webp">
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/logo/signagecast-wortmarke-poliert-hell.png">
    <source srcset="docs/logo/signagecast-wortmarke-poliert-hell.webp" type="image/webp">
    <img src="docs/logo/signagecast-wortmarke-poliert-hell.png" alt="SignageCast" width="400">
  </picture>
</p>

<p align="center"><strong>Zeig deine eigenen Infos auf jedem Fernseher – selbst gehostet, ohne Cloud, ohne Abo.</strong></p>

<p align="center">
  <a href="https://github.com/thefrozn/signagecast/releases/latest"><img src="https://img.shields.io/github/v/release/thefrozn/signagecast?label=release&color=0066cc" alt="Neueste Version"></a>
  <a href="https://github.com/thefrozn/signagecast/actions/workflows/tests.yml"><img src="https://github.com/thefrozn/signagecast/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSING.md"><img src="https://img.shields.io/badge/license-PolyForm%20Internal%20Use%20%2B%20personal-0066cc" alt="PolyForm Internal Use License 1.0.0 plus personal use"></a>
</p>

<p align="center">
  <a href="https://thefrozn.github.io/signagecast/?sprache=de"><b>Live-Demo</b></a> ·
  <a href="docs/INSTALL.md#deutsch-kurz"><b>Installieren</b></a> ·
  <a href="docs/README.md#deutsch"><b>Doku</b></a> ·
  <a href="README.md"><b>English</b></a>
</p>

<p align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/hauptbild/v0.96-de.jpg"><img src="docs/img/hauptbild/v0.96-de.webp" alt="Ein Fernseher über der Theke eines hellen Imbisses zeigt die Vorlage „Feiertage“: oben eine Tannengirlande mit Kugeln, „Frohe Weihnachten“, Öffnungszeiten über die Feiertage, Countdown bis zum Jahreswechsel, Kamin und Geschenke, während der neue Tannenzweig in der Ecke einblendet, sich dreht und hinausdreht und leichter Schnee über das ganze Bild fällt" width="800"></picture></p>

<p align="center"><sub>Neu in v0.96: ruckelfreie Laufschrift im Stream, https für Pult, Webhook und MCP und neue Saison-Deko mit Tannengirlande und Tannenzweig. <a href="CHANGELOG.md">Changelog</a> · Videos: <a href="https://github.com/thefrozn/signagecast/releases/download/demo-videos/signagecast-demo-short-de.mp4">45 s</a>, <a href="https://github.com/thefrozn/signagecast/releases/download/demo-videos/signagecast-demo-long-de.mp4">3 min</a> (KI-Stimme)</sub></p>

## Ausprobieren

Öffne die [Live-Demo](https://thefrozn.github.io/signagecast/?sprache=de) – die echte TV-Seite mit Beispieldaten,
ohne Installation. Oder starte es mit Docker (`SC_HOST_IP` ist die Adresse deines Docker-Rechners):

```bash
docker run -d --name signagecast --restart unless-stopped -p 8888:8888 -p 8890:8890 -p 19090:19090 \
  -v signagecast:/data -e TZ=Europe/Berlin -e SC_HOST_IP=192.168.1.20 ghcr.io/thefrozn/signagecast:latest
```

Danach `http://<host>:19090` öffnen (das Startpasswort steht in `docker logs signagecast`).
Proxmox, Raspberry Pi, ISO, NAS: siehe [Installation](docs/INSTALL.md#deutsch-kurz).

## Was es kann

- Dein Wartezimmer, Empfang oder Imbiss zeigt Uhrzeit, Wetter, Hinweise und Bilder.
- Fertige Vorlagen für viele Orte, per Maus im Layout-Editor angepasst.
- Jeder Bildschirm geht: Raspberry Pi, PC, Samsung-Display oder der Browser des Fernsehers.
- Die Bildschirme laufen weiter, wenn Netz oder Server ausfallen.
- Ein Klick schickt eine Durchsage oder ein Notfall-Vollbild auf alle Fernseher.
- Praxen rufen Patienten per Nummer auf – Namen werden nie gespeichert.
- Werte aus Home Assistant, eigenen Datenquellen, vom NAS oder USB-Stick.
- Läuft bei dir: Proxmox, Docker, ein Mini-PC oder ein einzelner Raspberry Pi.

<table>
<tr>
<td width="50%"><img src="docs/img/galerie/editor-de.jpg" alt="Layout-Editor mit Live-Vorschau der TV-Seite und der Leiste der Bausteine"></td>
<td width="50%"><img src="docs/vorlagen/praxis-de.jpg" alt="Praxis-Vorlage: Begrüßung, Öffnungszeiten, Hinweise und Uhr"></td>
</tr>
<tr>
<td><img src="docs/vorlagen/imbiss-de.jpg" alt="Imbiss-Vorlage: Speisekarte mit Preisen und Tagesangebot"></td>
<td><img src="docs/vorlagen/firma-de.jpg" alt="Firmen-Vorlage: Empfangsbildschirm mit Begrüßung und Neuigkeiten"></td>
</tr>
</table>

## Mehr erfahren

- **Loslegen:** [Installation](docs/INSTALL.md#deutsch-kurz) · [Erster Bildschirm](docs/INSTALL.md#first-steps) · [Raspberry-Pi-Server](docs/install/RASPBERRY-PI.md#signagecast-auf-einem-raspberry-pi-kompakt-image) · [Tour](docs/TOUR.de.md)
- **Aufgaben lösen:** [Handbuch und FAQ](docs/MANUAL.md#deutsch-kurz) · [Aufrufsystem](docs/AUFRUF.md) · [Player](docs/PLAYER.md#deutsch-raspberry-pi-als-player) · [Fernstandorte](docs/REMOTE.md#deutsch-kurz)
- **Nachschlagen:** [API](docs/API.md#deutsch) · [MCP](docs/MCP.md#deutsch-kurz) · [Layout-Format](docs/LAYOUT-FORMAT.md) · [Glossar](docs/GLOSSARY.md) · [Hardware](docs/HARDWARE.md#deutsch-kurz) · [Alle Funktionen](docs/FEATURES.de.md)
- **Verstehen:** [Wie es funktioniert](docs/HOW-IT-WORKS.md#deutsch-kurz) · [UI-Regel](docs/UI-RULES.de.md) · [README-Regel](docs/README-RULES.de.md) · [Tests](docs/TESTING.md#deutsch) · [Sicherheit](SECURITY.md#sicherheit-deutsch) · [Rechtliches](docs/LEGAL.de.md)

## Mitmachen, Hilfe, Lizenz

- Mitmachen: [CONTRIBUTING.md](CONTRIBUTING.md)
- Fragen und Ideen: [GitHub Discussions](https://github.com/thefrozn/signagecast/discussions) · Fehler: [Issues](https://github.com/thefrozn/signagecast/issues)
- Lizenz: Source Available – [PolyForm Internal Use 1.0.0](LICENSE) plus private Nutzung: kostenlos für dich und dein eigenes Unternehmen, für alles andere eine kommerzielle Lizenz, siehe [LICENSING.md](LICENSING.md) (bis v0.89.0 MIT, v0.89.1–v0.91.0 ELv2); Fremdes: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md); YouTube, Musiklizenzen und Haftung: [Rechtliches](docs/LEGAL.de.md)
