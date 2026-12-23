# Fremde Bestandteile / Third-party notices

SignageCast selbst steht ab v0.92.0 unter der PolyForm Internal Use License 1.0.0 mit zusätzlicher Erlaubnis für
private Nutzung (siehe [LICENSING.md](LICENSING.md)). Die folgenden Bestandteile stammen von Dritten und stehen unter
ihren eigenen Lizenzen; deren Copyright- und Lizenzhinweise bleiben unverändert erhalten.

SignageCast itself is licensed under the PolyForm Internal Use License 1.0.0 with an additional permission for
personal use from v0.92.0 (see [LICENSING.md](LICENSING.md)). The following components come from third parties and
are licensed under their own terms; their copyright and license notices are kept unchanged.

It contains or uses (machine-readable in
`werkzeug/komponenten.json` and in the SBOM `signagecast-vX.Y.Z.cdx.json` of every release since v0.30.0):

| Component | Where | License |
|---|---|---|
| [Material Design Icons](https://pictogrammers.com/library/mdi/) 7.4.47 (Pictogrammers) | `www/mdi/`, `cockpit/signagecast/mdi/` (with its `LICENSE`) | Apache License 2.0 (fonts, icons), MIT (CSS) – Pictogrammers Free License |
| Weather pictures | `www/bilder/*.jpg`, `www/bilder/verlauf.png` | CC0 / public domain – sources in `www/bilder/QUELLEN.md` |
| Background picture sets (20 pictures) | `www/bilder/stile/` | CC0 / public domain – sources in `www/bilder/stile/QUELLEN.md` |
| [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) 1.4.4 (Kazuhiko Arase) | `www/qrcode.js` | MIT License |
| [hls.js](https://github.com/video-dev/hls.js) 1.5.20 (light build) | `www/hls/` (with its `LICENSE`) | Apache License 2.0 |
| [xterm.js](https://github.com/xtermjs/xterm.js) 5.5.0 with addon-fit 0.10.0 (The xterm.js authors) – terminal for remote maintenance | `cockpit/signagecast/xterm/` (with its `LICENSE` files) | MIT License |
| [MediaMTX](https://github.com/bluenviron/mediamtx) v1.21.3 | downloaded by `installieren.sh` (checksum verified), not included | MIT License |
| [Piper](https://github.com/rhasspy/piper) 2023.11.14-2 (text to speech for announcements) and the voices Kerstin, Thorsten (German, datasets CC0), LJ Speech (English, [dataset](https://keithito.com/LJ-Speech-Dataset/) public domain) and Joe (English, [dataset](https://github.com/NabuCasa/voice-datasets) CC0) from [piper-voices](https://huggingface.co/rhasspy/piper-voices) | downloaded on demand when a voice is loaded (checksum verified), not included | Piper: MIT License; voices: see datasets |
| Animation effects (since 0.90) modelled on [Animate.css](https://animate.style) 4.1.1 (Daniel Eden, Elton Mesquita) – own keyframes for the Web Animations API, no Animate.css code included | `app/animationen.py` | Animate.css: MIT License |
| Mood clips (since 0.91; since 0.93 also fire pit, fire grate, fire ring, brook, rain, surf, aquarium, meadow, snowfall, clouds, northern lights and 4K versions): free stock videos from [Pexels](https://www.pexels.com) and [Pixabay](https://pixabay.com), cut to seamless loops | downloaded on first use from the release assets `stimmung-1` and `stimmung-2` (checksum verified), not included; still pictures `www/bilder/stimmung/` – sources and authors in `docs/LIZENZEN-STIMMUNG.md` | [Pexels License](https://www.pexels.com/license/) (campfire additionally CC0, uploaded by Pixabay in 2016); fire pit, fire grate, fire ring: [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| Christmas trees of the seasonal decoration (since 0.95.1): “Christmas tree” Color and Flat from [Fluent Emoji](https://github.com/microsoft/fluentui-emoji) (Microsoft Corporation), commit 1ffb34c; size attributes and IDs adapted, baubles of the flat tree take the decoration colour (`werkzeug/deko_fluent.py`) | `www/deko/tannenbaum.svg`, `www/deko/tannenbaum-flach.svg` (with `www/deko/LICENSE-fluentui-emoji`) | MIT License |
| Particle effects (since 0.91) | `www/partikel.js` (copy in `cockpit/signagecast/`) | own code, licensed like SignageCast |
| Chromium, ffmpeg, Xvfb, PulseAudio, Cockpit, fonts | Debian packages, installed by `installieren.sh` | their respective licenses |

Logo (`docs/logo/`, `www/favicon.svg`, `cockpit/signagecast/logo.svg`): own design, licensed like the rest of SignageCast. The word mark uses
letter shapes of the font [Sora](https://github.com/sora-xor/sora-font) (SIL Open Font License 1.1), converted to paths;
the font itself is not included.
The polished logo (since 0.94: `docs/logo/*-poliert-*`, boot picture `player/bootbild/plymouth/`, loading picture
`www/bilder/laden-*`) is rendered by `werkzeug/logo/logo_bauen.py` from exactly these paths. Its only outside material is
`werkzeug/logo/material/studio.png`, a strongly blurred studio-light map used for reflections only, derived from a picture
generated with [1min.AI](https://1min.ai) (model FLUX 1.1 [pro] Ultra, Black Forest Labs). 1min.AI states that the user
owns generated content and may use it commercially ([help center](https://1minai.tawk.help/article/do-i-have-ownership-of-the-photos-i-create-using-the-image-generator),
checked 2026-12-19); its terms of service (as of 2026-12-16) contain no restriction on output. Details: `docs/logo/README.md`.

Online services used at runtime (public endpoints, no account): YouTube (official embed player, public pages and oEmbed),
radio-browser.info (station directory), OpenStreetMap Nominatim (place search, only on demand), tagesschau.de API
(optional clip), GitHub API (update notice), GitHub release download of the mood clips (only on first use of the element Mood), MET Norway Locationforecast (weather, data licensed CC BY 4.0 –
credit “Weather data: MET Norway” is shown on the TV), NTP pool (time check, UDP 123). Please respect their terms of use.

Live streams shown are third-party content and remain the property of their operators; SignageCast only embeds them
with the official YouTube player and only if the operator allows embedding.

Apache-2.0: MDI 7.4.47 and hls.js 1.5.20 ship no `NOTICE` file (checked in their npm packages); their license texts are
included next to them. If an Apache-2.0 component ships a `NOTICE` file, it is included unchanged.
Apache-2.0: Liefert ein Bestandteil eine `NOTICE`-Datei mit, wird sie unverändert mitgeliefert (MDI und hls.js haben keine).
