<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/logo/signagecast-wortmarke-poliert-dunkel.png">
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo/signagecast-wortmarke-poliert-dunkel.webp">
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/logo/signagecast-wortmarke-poliert-hell.png">
    <source srcset="docs/logo/signagecast-wortmarke-poliert-hell.webp" type="image/webp">
    <img src="docs/logo/signagecast-wortmarke-poliert-hell.png" alt="SignageCast" width="400">
  </picture>
</p>

<p align="center"><strong>Show your own information on any TV – self-hosted, no cloud, no subscription.</strong></p>

<p align="center">
  <a href="https://github.com/thefrozn/signagecast/releases/latest"><img src="https://img.shields.io/github/v/release/thefrozn/signagecast?label=release&color=0066cc" alt="Latest release"></a>
  <a href="https://github.com/thefrozn/signagecast/actions/workflows/tests.yml"><img src="https://github.com/thefrozn/signagecast/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSING.md"><img src="https://img.shields.io/badge/license-PolyForm%20Internal%20Use%20%2B%20personal-0066cc" alt="PolyForm Internal Use License 1.0.0 plus personal use"></a>
</p>

<p align="center">
  <a href="https://thefrozn.github.io/signagecast/?sprache=en"><b>Live demo</b></a> ·
  <a href="docs/INSTALL.md"><b>Install</b></a> ·
  <a href="docs/README.md"><b>Docs</b></a> ·
  <a href="README.de.md"><b>Deutsch</b></a>
</p>

<p align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/hauptbild/v0.96-en.jpg"><img src="docs/img/hauptbild/v0.96-en.webp" alt="A TV above the counter of a bright snack bar shows the holiday template: a fir garland with baubles along the top, “Merry Christmas”, opening hours over the holidays, a countdown to New Year, a fireplace and presents, while the new fir branch in the corner fades in, spins and turns away and light snow falls over the whole screen" width="800"></picture></p>

<p align="center"><sub>New in v0.96: a smooth ticker in the stream, https for panel, webhook and MCP, and new seasonal decoration with fir garland and fir branch. <a href="CHANGELOG.md">Changelog</a> · Videos: <a href="https://github.com/thefrozn/signagecast/releases/download/demo-videos/signagecast-demo-short-en.mp4">45 s</a>, <a href="https://github.com/thefrozn/signagecast/releases/download/demo-videos/signagecast-demo-long-en.mp4">3 min</a> (AI voice)</sub></p>

## Try it

Open the [live demo](https://thefrozn.github.io/signagecast/?sprache=en) – the real TV page with sample data, nothing to
install. Or run it with Docker (`SC_HOST_IP` is the address of your Docker host):

```bash
docker run -d --name signagecast --restart unless-stopped -p 8888:8888 -p 8890:8890 -p 19090:19090 \
  -v signagecast:/data -e TZ=Europe/Berlin -e SC_HOST_IP=192.168.1.20 ghcr.io/thefrozn/signagecast:latest
```

Then open `http://<host>:19090` (the start password is in `docker logs signagecast`).
Proxmox, Raspberry Pi, ISO, NAS: see [installation](docs/INSTALL.md).

## What it does

- Your waiting room, reception or snack bar shows clock, weather, notices and pictures.
- Ready templates for many places, changed by mouse in the layout editor.
- Any screen works: Raspberry Pi, PC, Samsung display or the TV's own browser.
- Screens keep running when the network or the server fails.
- One click sends an announcement or an emergency screen to every TV.
- Practices call patients by number – names are never stored.
- Values from Home Assistant, your own data sources, NAS or USB stick.
- It runs at your place: Proxmox, Docker, a mini PC or a single Raspberry Pi.

<table>
<tr>
<td width="50%"><img src="docs/img/galerie/editor-en.jpg" alt="Layout editor with live preview of the TV page and the elements bar"></td>
<td width="50%"><img src="docs/vorlagen/praxis-en.jpg" alt="Practice template: welcome, opening hours, notices and clock"></td>
</tr>
<tr>
<td><img src="docs/vorlagen/imbiss-en.jpg" alt="Snack bar template: menu board with prices and daily offer"></td>
<td><img src="docs/vorlagen/firma-en.jpg" alt="Company template: reception screen with welcome and company news"></td>
</tr>
</table>

## Learn more

- **Get started:** [Installation](docs/INSTALL.md) · [First screen](docs/INSTALL.md#first-steps) · [Raspberry Pi server](docs/install/RASPBERRY-PI.md) · [Tour](docs/TOUR.md)
- **How-to:** [Manual and FAQ](docs/MANUAL.md) · [Calling system](docs/CALLING.md) · [Players](docs/PLAYER.md) · [Remote sites](docs/REMOTE.md)
- **Reference:** [API](docs/API.md) · [MCP](docs/MCP.md) · [Layout format](docs/LAYOUT-FORMAT.md) · [Glossary](docs/GLOSSARY.md) · [Hardware](docs/HARDWARE.md) · [All features](docs/FEATURES.md)
- **Understand:** [How it works](docs/HOW-IT-WORKS.md) · [UI rules](docs/UI-RULES.md) · [README rules](docs/README-RULES.md) · [Testing](docs/TESTING.md) · [Security](SECURITY.md) · [Legal notes](docs/LEGAL.md)

## Contributing, support, license

- Contributing: [CONTRIBUTING.md](CONTRIBUTING.md)
- Questions and ideas: [GitHub Discussions](https://github.com/thefrozn/signagecast/discussions) · bugs: [issues](https://github.com/thefrozn/signagecast/issues)
- License: source available – [PolyForm Internal Use 1.0.0](LICENSE) plus personal use: free for yourself and your own company, a commercial license for everything else, see [LICENSING.md](LICENSING.md) (up to v0.89.0 MIT, v0.89.1–v0.91.0 ELv2); third parties: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md); YouTube, music licences and liability: [legal notes](docs/LEGAL.md)
