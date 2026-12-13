# Clips of the element “Mood” / Clips des Bausteins „Stimmung“ (since 0.91)

The clips are **not** part of the Git repository or the release package. They are published once as the release asset
[`stimmung-1`](https://github.com/thefrozn/signagecast/releases/tag/stimmung-1) (pre-release, never “latest”). SignageCast
downloads a variant on first use, checks size and SHA-256 (fixed in `app/stimmung.py`, part of the signed package) and
only then keeps it. Until then – or without internet – the screen shows the still picture from `www/bilder/stimmung/`.
The clips belong to the offline copy of a player when one of its layouts uses them.

Die Clips liegen **nicht** im Git-Repository und nicht im Release-Paket. Sie stehen einmal als Release-Asset `stimmung-1`
(Vorabversion, nie „latest“) bereit. SignageCast lädt eine Variante beim ersten Gebrauch, prüft Größe und SHA-256 (fest in
`app/stimmung.py`, Teil des signierten Pakets) und behält sie erst dann. Bis dahin – oder ohne Internet – zeigt der Bildschirm
das Standbild aus `www/bilder/stimmung/`. Die Clips gehören zur Offline-Kopie eines Players, wenn eines seiner Layouts sie nutzt.

| Variant | Original | Author (as shown on Pexels) | License | SHA-256 of the loop |
|---|---|---|---|---|
| `lagerfeuer` (campfire) | [Campfire Burning At Night](https://www.pexels.com/video/campfire-burning-at-night-854746/), Pexels 854746, uploaded 2016-11-24 | Pixabay | [Pexels License](https://www.pexels.com/license/); uploaded by Pixabay before 2019-01-09, therefore also CC0 | `5c0e646f2345a3695bd87475b9329db1380d834dee58d8b89c1c4e32e6b1717a` |
| `kamin` (fireplace) | [Burning Logs in a Fireplace](https://www.pexels.com/video/burning-logs-in-a-fireplace-13270910/), Pexels 13270910, uploaded 2022-08-18 | Volodymyr Kostiev | [Pexels License](https://www.pexels.com/license/) | `f8f21c792a8c3e6cd0c78bd1b395cc2f5406d377de58398ce803464c20c38339` |
| `feuerschale` (fire bowl) | [Mesmerizing Outdoor Fire Pit at Night](https://www.pexels.com/video/mesmerizing-outdoor-fire-pit-at-night-29376046/), Pexels 29376046, uploaded 2024-11-12 | K (@kelly) | [Pexels License](https://www.pexels.com/license/) | `c31b96a6053912edc7e2394063a01fcc731b3066f62bb6ea249dcb0b77375c57` |
| `kerzen` (candles) | [Close-Up Video of Lighted Candles](https://www.pexels.com/video/close-up-video-of-lighted-candles-5555358/), Pexels 5555358, uploaded 2020-10-08 | Miguel Á. Padriñán | [Pexels License](https://www.pexels.com/license/) | `6cd797c410ca68bfe9625a979f3c1fdc7d235012b0179d8d278bf0995634e717` |

Checked when picking: real footage (no AI video), no people, no brands or readable signs. Pexels shows all four as “Free”
under the Pexels License: free use, modification allowed; not allowed are selling unaltered copies and offering them on
other stock platforms. SignageCast does neither – the clips are cut, cropped, looped and re-encoded and only serve as
part of the element.

Ausgewählt nach: echte Aufnahmen (keine KI-Videos), keine Personen, keine Marken oder lesbaren Schilder.

## Changes / Bearbeitung

Built with [`werkzeug/stimmung_clips.sh`](../werkzeug/stimmung_clips.sh): section (fire bowl: 16:9 crop of the portrait
original), 1920 × 1080, no audio, H.264 High@4.0 (CRF 22, at most 6 Mbit/s, keyframe every 2 s), seamless loop – the last
1.5 s blend into the start. Lengths: campfire 16 s, fireplace 12 s (60 → 30 fps), fire bowl 16 s, candles 10 s
(before the small candles go out). Still pictures: one frame of each loop, 1280 × 720 JPEG.
