# Third-party components / Fremdkomponenten

SignageCast itself is licensed under the **Elastic License 2.0** (ELv2, see `LICENSE`) since v0.89.1; licensor:
thefrozn. In short: you may use, change and pass on SignageCast, also in a company and for customers on their own
devices, but you may not offer it to others as a hosted or managed service. Versions up to and including v0.89.0 were
released under the MIT License and stay under it.

SignageCast selbst steht seit v0.89.1 unter der **Elastic License 2.0** (ELv2, siehe `LICENSE`); Lizenzgeber:
thefrozn. Kurz: Nutzen, Ändern und Weitergeben ist erlaubt, auch in Firmen und für Kunden auf deren eigenen Geräten,
aber nicht das Anbieten als gehosteter oder verwalteter Dienst für andere. Versionen bis einschließlich v0.89.0 sind
unter der MIT-Lizenz erschienen und bleiben es.

It contains or uses (machine-readable in
`werkzeug/komponenten.json` and in the SBOM `signagecast-vX.Y.Z.cdx.json` of every release since v0.30.0):

| Component | Where | License |
|---|---|---|
| [Material Design Icons](https://pictogrammers.com/library/mdi/) 7.4.47 (Pictogrammers) | `www/mdi/`, `cockpit/signagecast/mdi/` | Apache License 2.0 |
| Weather pictures | `www/bilder/*.jpg`, `www/bilder/verlauf.png` | CC0 / public domain – sources in `www/bilder/QUELLEN.md` |
| Background picture sets (20 pictures) | `www/bilder/stile/` | CC0 / public domain – sources in `www/bilder/stile/QUELLEN.md` |
| [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) 1.4.4 (Kazuhiko Arase) | `www/qrcode.js` | MIT License |
| [hls.js](https://github.com/video-dev/hls.js) 1.5.20 (light build) | `www/hls/` (with its `LICENSE`) | Apache License 2.0 |
| [xterm.js](https://github.com/xtermjs/xterm.js) 5.5.0 with addon-fit 0.10.0 (The xterm.js authors) – terminal for remote maintenance | `cockpit/signagecast/xterm/` (with its `LICENSE` files) | MIT License |
| [MediaMTX](https://github.com/bluenviron/mediamtx) v1.21.3 | downloaded by `installieren.sh` (checksum verified), not included | MIT License |
| [Piper](https://github.com/rhasspy/piper) 2023.11.14-2 (text to speech for announcements) and the voices Kerstin, Thorsten (German, datasets CC0), LJ Speech (English, [dataset](https://keithito.com/LJ-Speech-Dataset/) public domain) and Joe (English, [dataset](https://github.com/NabuCasa/voice-datasets) CC0) from [piper-voices](https://huggingface.co/rhasspy/piper-voices) | downloaded on demand when a voice is loaded (checksum verified), not included | Piper: MIT License; voices: see datasets |
| Animation effects (since 0.90) modelled on [Animate.css](https://animate.style) 4.1.1 (Daniel Eden, Elton Mesquita) – own keyframes for the Web Animations API, no Animate.css code included | `app/animationen.py` | Animate.css: MIT License |
| Mood clips (since 0.91): campfire, fireplace, fire bowl, candles – four free stock videos from [Pexels](https://www.pexels.com), cut to seamless loops | downloaded on first use from the release asset `stimmung-1` (checksum verified), not included; still pictures `www/bilder/stimmung/` – sources and authors in `docs/LIZENZEN-STIMMUNG.md` | [Pexels License](https://www.pexels.com/license/) (campfire additionally CC0, uploaded by Pixabay in 2016) |
| Particle effects (since 0.91) | `www/partikel.js` (copy in `cockpit/signagecast/`) | own code, Elastic License 2.0 |
| Chromium, ffmpeg, Xvfb, PulseAudio, Cockpit, fonts | Debian packages, installed by `installieren.sh` | their respective licenses |

Logo (`docs/logo/`, `www/favicon.svg`, `cockpit/signagecast/logo.svg`): own design, Elastic License 2.0 like the rest. The word mark uses
letter shapes of the font [Sora](https://github.com/sora-xor/sora-font) (SIL Open Font License 1.1), converted to paths;
the font itself is not included.

Online services used at runtime (public endpoints, no account): YouTube (official embed player, public pages and oEmbed),
radio-browser.info (station directory), OpenStreetMap Nominatim (place search, only on demand), tagesschau.de API
(optional clip), GitHub API (update notice), GitHub release download of the mood clips (only on first use of the element Mood), MET Norway Locationforecast (weather, data licensed CC BY 4.0 –
credit “Weather data: MET Norway” is shown on the TV), NTP pool (time check, UDP 123). Please respect their terms of use.

Live streams shown are third-party content and remain the property of their operators; SignageCast only embeds them
with the official YouTube player and only if the operator allows embedding.
