# Logo

| Datei / file | Inhalt / content |
|---|---|
| `signagecast-logo.svg`, `signagecast-wortmarke.svg`, `signagecast-wortmarke-dunkel.svg` | Original (Form und Farben / shape and colours) |
| `signagecast-logo-512.png`, `signagecast-vorschau.png` | Original als PNG, Social Preview |
| `signagecast-logo-poliert-512.png` | wertige Fassung (seit 0.94), transparent / polished version, transparent |
| `signagecast-wortmarke-poliert-hell.png/.webp`, `…-dunkel.png/.webp` | Wortmarke poliert, Standbild und Animation (5 s, nahtlos) / word mark, still and animation |

**Deutsch.** Die wertige Fassung („poliert“, gewählt 2026-12-19) hat dieselbe Form und dieselben Farben wie das
Original: `werkzeug/logo/logo_bauen.py` rendert Masken direkt aus den SVG-Pfaden und gibt ihnen nur Licht, Glanz und
Schatten (Kantenabweichung zur SVG höchstens 0,03 px bei 512 px – `logo_bauen.py pruefen`). Dasselbe Werkzeug baut das
Bootbild der Player (`player/bootbild/plymouth/`) und das Ladebild der TV-Seite (`www/bilder/laden-*`); die Logo-Videos
des Agenten entstehen beim Image-Bau (`player/bootbild/videos.sh`).

Einziges fremdes Material: `werkzeug/logo/material/studio.png`, eine stark weichgezeichnete Studiolicht-Karte nur für
Spiegelungen, abgeleitet aus einem mit 1min.AI erzeugten Bild (Modell FLUX 1.1 [pro] Ultra von Black Forest Labs, zwei
Läufe am 2026-12-19). Kein KI-Bild enthält oder verändert die Logoform. 1min.AI sagt in seinem Help Center, dass erzeugte
Inhalte dem Nutzer gehören und kommerziell genutzt werden dürfen (geprüft 2026-12-19); die Nutzungsbedingungen (Stand
2026-12-16) schränken die Ausgaben nicht ein. Lizenz des Logos wie SignageCast (siehe `LICENSING.md`).

**English.** The polished version keeps the exact shape and colours: `werkzeug/logo/logo_bauen.py` renders masks from the
SVG paths and adds light, gloss and shadow only (edge deviation ≤ 0.03 px at 512 px). The only outside material is
`werkzeug/logo/material/studio.png`, a blurred studio-light map for reflections, derived from a picture generated with
1min.AI (FLUX 1.1 [pro] Ultra by Black Forest Labs); no AI picture contains or changes the logo shape. 1min.AI states that
users own generated content and may use it commercially. The logo is licensed like SignageCast (see `LICENSING.md`).
