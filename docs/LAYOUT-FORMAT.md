# SignageCast layout format

A layout describes what a TV shows. It is a JSON object. Screen 1920 × 1080 px, divided into a grid of **48 columns × 27 rows** (one cell = 40 × 40 px). Every element has a position `x`, `y` (top-left cell, 0-based) and a size `w`, `h` in cells. Elements may overlap; later elements in the list are drawn on top. Unknown fields are ignored, invalid values fall back to the default on import (the admin lists every repair).

## Layout

```json
{"art": "signagecast-layout", "version": 2, "layout": {
  "id": "lobby", "name": "Lobby",
  "hintergrund": {"art": "stil", "stil": "natur"},
  "thema": {"schema": "dunkel", "akzent": "#3d8cd0", "schrift": "Roboto"},
  "elemente": [
    {"id": "uhr", "typ": "uhr", "x": 1, "y": 1, "w": 8, "h": 3},
    {"id": "video", "typ": "video", "x": 11, "y": 1, "w": 36, "h": 20, "karte": true}
  ]}}
```

The wrapper (`art`, `version`, `layout`) is optional – a bare layout object works too.

| Field | Meaning |
|---|---|
| `id` | 2–16 characters a–z, 0–9 (a new one is assigned on import if it exists already) |
| `name` | display name, max 40 characters |
| `hintergrund.art` | `"wetter"` (picture matching the current weather), `"stil"` (picture set), `"farbe"` (plain colour), `"bild"` (uploaded picture), `"galerie"` (slideshow of a playlist, without its videos) |
| `hintergrund.galerie`, `hintergrund.galerie_s` | for art `galerie`: playlist id ("" – the user picks it) and seconds per picture (5–3600; videos of the playlist are left out) |
| `hintergrund.stil` | `natur`, `stadt`, `himmel`, `berge`, `meer`, `essen`, `sport`, `architektur`, `gemischt` – picture changes with the time of day |
| `hintergrund.wechsel`, `hintergrund.diashow_s` | `"tageszeit"`, `"tageszeit_wetter"` or `"diashow"`; for the slideshow seconds per picture (10–7200) |
| `hintergrund.bewegen` | true = pictures move slowly (gentle zoom, cross-fade on change) |
| `hintergrund.farbe` | `"#rrggbb"` for art `farbe` |
| `hintergrund.abdunkeln` | true = darken the picture a little so text stays readable |
| `hintergrund.nachts_dunkler` | true = darker at night |
| `thema.schema` | `"dunkel"` (light text on dark), `"hell"` (dark text on light), `"gedimmt"` (very dim, for night) |
| `thema.akzent` | accent colour `"#rrggbb"` |
| `thema.karte` | cards: `"weiss"` (solid white), `"glas_hell"` (see-through light), `"glas_dunkel"` (see-through dark) |
| `thema.schrift` | font: `Roboto`, `Noto Sans`, `Noto Serif`, `Open Sans`, `Lato`, `Montserrat`, `Ubuntu`, `Cantarell`, `DejaVu Sans`, `DejaVu Serif`, `DejaVu Sans Mono`, `Fira Code`, `Comic Neue` |
| `schneefall` | snowfall over the whole screen (since 0.95): `{"stufe": "leicht" or "dicht", "nur_bei_schnee": true}` – nur_bei_schnee = only while the weather at the location is snowy (no weather data = no snow); never over alerts, announcements or calls; missing = off |

## Element

| Field | Meaning | Default |
|---|---|---|
| `id` | 1–16 characters a–z, 0–9, unique in the layout | – |
| `typ` | element type, see below | – |
| `x`, `y`, `w`, `h` | position and size in cells (x + w ≤ 48, y + h ≤ 27) | 0, 0, 4, 2 |
| `sichtbar` | false = hidden | true |
| `karte` | true = drawn on a semi-transparent card | true for kachel, vorhersage, kalender |
| `ausrichtung` | text position: `oben-links`, `oben-mitte`, `oben-rechts`, `links`, `mitte`, `rechts`, `unten-links`, `unten-mitte`, `unten-rechts` | `links` |
| `schrift` | font of this element (see above), "" = layout font | "" |
| `gewicht` | `duenn`, `normal`, `fett` or "" (normal) | "" |
| `textfarbe` | `"#rrggbb"`, "" = colour scheme | "" |
| `optionen` | options of the type, see below | defaults |
| `bedingung` | show only when …: `{"entity": "binary_sensor.door", "op": "an"}` or `{"quelle": "id", "pfad": "a.b", "op": ">", "wert": "5"}`; op: `=`, `!=`, `>`, `<`, `an`, `aus` | null |
| `ab`, `bis` | show only in this period: `"YYYY-MM-DD"` or `"YYYY-MM-DDTHH:MM"` (local time) | "" |
| `jaehrlich` | true = the period repeats every year: only month, day (and time) of `ab`/`bis` count, a period may run over New Year (27 Dec – 6 Jan); also makes a `countdown` aim at the next date of its `ziel` | false (left out) |
| `animationen` | entrance, exit and emphasis animations, see “Animations” below; missing = none | – |

## Element types and options

### `uhr` – clock (HH:MM)

No minimum size.

| Option | Value | Default |
|---|---|---|
| `sekunden` | true or false | `false` |

### `datum` – date

No minimum size.

| Option | Value | Default |
|---|---|---|
| `wochentag` | true or false | `true` |
| `jahr` | true or false | `true` |

### `temperatur` – current outside temperature

No minimum size.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id (weather.*, sensor.*), empty = none | `""` |

### `wetterlage` – current weather condition (icon and text)

No minimum size.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id (weather.*), empty = none | `""` |

### `feuchte` – humidity

No minimum size.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id (weather.*, sensor.*), empty = none | `""` |

### `wind` – wind speed and direction

No minimum size.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id (weather.*, sensor.*), empty = none | `""` |

### `vorhersage` – weather forecast for the next days

Minimum size 4 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `tage` | integer 1–5 | `3` |

### `raeume` – list of room temperatures from Home Assistant

Minimum size 4 × 2 cells.

| Option | Value | Default |
|---|---|---|
| `liste` | list of {"name": "Living room", "entity": "sensor.living_room_temperature"} (max 8) | `[]` |

### `kachel` – tile with one Home Assistant value (name, icon, value)

No minimum size.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id, empty = none | `""` |
| `name` | text (max 30 characters) | `""` |
| `icon` | Material Design Icon name "mdi-…" (e.g. "mdi-thermometer") | `"mdi-information-outline"` |

### `video` – live video window: rotating YouTube nature/wildlife live cams or own media (at most one per layout makes sense); herkunft "medien" = own media only, never YouTube (use this for business or public places)

Minimum size 8 × 5 cells.

| Option | Value | Default |
|---|---|---|
| `leiste` | true or false | `true` |
| `herkunft` | one of "kanal", "medien" | `"kanal"` |

### `sender` – name of the current live cam or radio station

No minimum size.

### `text` – free text; laufband = scrolling ticker; placeholders {source:path} insert values of own data sources

No minimum size.

| Option | Value | Default |
|---|---|---|
| `text` | text (max 300 characters) | `""` |
| `laufband` | true or false | `false` |

### `logo` – picture (e.g. company logo)

Minimum size 2 × 1 cells.

| Option | Value | Default |
|---|---|---|
| `bild` | file name of an uploaded picture ("" = none; the user uploads it later in the editor) | `""` |

### `kamera` – Home Assistant camera picture

Minimum size 4 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id (camera.*), empty = none | `""` |
| `intervall` | integer 1–60 | `2` |

### `kalender` – calendar (Home Assistant calendar or iCal data source) as list or symbols

Minimum size 6 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id (calendar.*), empty = none | `""` |
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `anzahl` | integer 1–10 | `4` |
| `tage` | integer 1–60 | `14` |
| `nur_mit_terminen` | true or false | `false` |
| `titel` | text (max 40 characters) | `""` |
| `ansicht` | one of "liste", "symbole" | `"liste"` |
| `symbole` | list of rules {"text": "word in the title", "icon": "mdi-…", "farbe": "#rrggbb"} (max 12) | `[]` |
| `ohne_symbol` | Material Design Icon name "mdi-…" or "" for none | `"mdi-calendar"` |
| `wann` | true or false | `true` |

### `meldung` – message banner from a Home Assistant text entity

No minimum size.

| Option | Value | Default |
|---|---|---|
| `entity` | Home Assistant entity id (input_text.*, sensor.*, text.*), empty = none | `""` |
| `dauer` | integer 3–600 | `20` |

### `flaeche` – coloured rectangle, e.g. as panel behind other elements

No minimum size.

| Option | Value | Default |
|---|---|---|
| `farbe` | colour "#rrggbb" or "" for the default | `"#f0f0f0"` |
| `deckkraft` | integer 0–100 | `100` |

### `apiwert` – one value from an own data source

No minimum size.

| Option | Value | Default |
|---|---|---|
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `pfad` | path into the data source answer, e.g. "current.temp" or "items.0.title" | `""` |
| `vorlage` | text (max 300 characters) | `""` |
| `name` | text (max 30 characters) | `""` |
| `icon` | Material Design Icon name "mdi-…" or "" for none | `"mdi-api"` |
| `einheit` | text (max 12 characters) | `""` |
| `nachkomma` | integer -1–6 | `-1` |
| `faktor` | text (max 16 characters) | `"1"` |

### `apiliste` – list or feed from an own data source

Minimum size 4 × 1 cells.

| Option | Value | Default |
|---|---|---|
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `pfad` | path into the data source answer, e.g. "current.temp" or "items.0.title" | `"eintraege"` |
| `zeile` | text (max 300 characters) | `"{titel}"` |
| `anzahl` | integer 1–20 | `5` |
| `titel` | text (max 40 characters) | `""` |
| `laufband` | true or false | `false` |
| `nachkomma` | integer -1–6 | `-1` |
| `faktor` | text (max 16 characters) | `"1"` |

### `apibild` – picture from an own data source

Minimum size 2 × 2 cells.

| Option | Value | Default |
|---|---|---|
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `pfad` | path into the data source answer, e.g. "current.temp" or "items.0.title" | `""` |
| `anpassung` | one of "einpassen", "fuellen" | `"einpassen"` |

### `anzeige` – gauge (bar or traffic light) for a value

No minimum size.

| Option | Value | Default |
|---|---|---|
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `pfad` | path into the data source answer, e.g. "current.temp" or "items.0.title" | `""` |
| `name` | text (max 30 characters) | `""` |
| `darstellung` | one of "balken", "ampel" | `"balken"` |
| `min` | number | `0.0` |
| `max` | number | `100.0` |
| `gelb` | number | `60.0` |
| `rot` | number | `80.0` |
| `umkehren` | true or false | `false` |
| `einheit` | text (max 12 characters) | `""` |
| `nachkomma` | integer -1–6 | `-1` |
| `faktor` | text (max 16 characters) | `"1"` |

### `countdown` – countdown to a date (ziel: YYYY-MM-DD or YYYY-MM-DDTHH:MM)

No minimum size.

| Option | Value | Default |
|---|---|---|
| `ziel` | text (max 40 characters) | `""` |
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `pfad` | path into the data source answer, e.g. "current.temp" or "items.0.title" | `""` |
| `vorlage` | text (max 120 characters) | `"noch {tage} Tage"` |
| `ende` | text (max 60 characters) | `"Heute!"` |

### `qrcode` – QR code

Minimum size 2 × 2 cells.

| Option | Value | Default |
|---|---|---|
| `inhalt` | text (max 900 characters) | `""` |
| `beschriftung` | text (max 60 characters) | `""` |

### `aufruf` – calling system (since 0.83): the last calls with their destination (anzahl = how many); filled live by the server, needs the calling system switched on

Minimum size 4 × 2 cells.

| Option | Value | Default |
|---|---|---|
| `titel` | text (max 40 characters) | `""` |
| `anzahl` | integer 1–10 | `5` |

### `bewertungen` – Google reviews (since 0.89): approved reviews of a data source of kind google_reviews, one after another (wechsel_s seconds each), with stars, author and the Google Maps attribution; qr = QR code to the place on Google Maps; hidden while there is nothing approved or no internet; the user picks the data source and approves reviews in the admin

Minimum size 6 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `titel` | text (max 40 characters) | `""` |
| `anzahl` | integer 1–5 | `5` |
| `wechsel_s` | integer 5–120 | `12` |
| `qr` | true or false | `true` |

### `webcam` – IP camera (own data source of type video)

Minimum size 4 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `ton` | true or false | `false` |
| `anpassung` | one of "fuellen", "einpassen" | `"fuellen"` |

### `diagramm` – history chart of a value

Minimum size 4 × 2 cells.

| Option | Value | Default |
|---|---|---|
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `pfad` | path into the data source answer, e.g. "current.temp" or "items.0.title" | `""` |
| `entity` | Home Assistant entity id (sensor.*, input_number.*, number.*, counter.*), empty = none | `""` |
| `stunden` | integer 1–168 | `24` |
| `name` | text (max 30 characters) | `""` |
| `einheit` | text (max 12 characters) | `""` |
| `nachkomma` | integer -1–6 | `1` |
| `faktor` | text (max 16 characters) | `"1"` |

### `unwetter` – official severe weather warnings (Germany, DWD)

No minimum size.

| Option | Value | Default |
|---|---|---|
| `anzahl` | integer 1–3 | `1` |
| `immer` | true or false | `false` |

### `webseite` – web page (embedded or as screenshot)

Minimum size 4 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `url` | web address starting with http:// or https:// | `""` |
| `modus` | one of "einbetten", "bild" | `"einbetten"` |
| `neu_laden_min` | integer 0–1440 | `15` |
| `zoom` | integer 25–300 | `100` |
| `versatz_x` | integer 0–10000 | `0` |
| `versatz_y` | integer 0–10000 | `0` |

### `pdf` – PDF shown page by page

Minimum size 3 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `datei` | 16 hex characters of an uploaded PDF ("" = none; the user uploads it later) | `""` |
| `sekunden` | integer 3–3600 | `15` |
| `anpassung` | one of "einpassen", "fuellen" | `"einpassen"` |

### `galerie` – playlist (shown as „Playlist“, since 0.73): pictures, PDF pages and muted videos from Media → Playlists one after another; the playlist can set the duration and the times of each entry, otherwise sekunden applies; the user picks the playlist

Minimum size 3 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `ordner` | id of a playlist (Media → Playlists; until 0.72 called gallery folder), "" = none; the user picks it later in the editor | `""` |
| `sekunden` | integer 3–3600 | `10` |
| `anpassung` | one of "einpassen", "fuellen" | `"einpassen"` |
| `rand` | one of "schwarz", "unscharf" | `"schwarz"` |
| `reihenfolge` | one of "eigene", "name", "neu", "zufall" | `"eigene"` |
| `uebergang` | one of "blenden", "hart" | `"blenden"` |

### `liste` – fixed list with text left, small info line and value right (menu with prices, opening hours, directory); with quelle the rows come from a data source (CSV: columns text, info, wert – or own placeholders in spalte_*)

Minimum size 4 × 2 cells.

| Option | Value | Default |
|---|---|---|
| `titel` | text (max 40 characters) | `""` |
| `zeilen` | list of rows {"text": "Currywurst", "info": "small line below, e.g. allergens", "wert": "4,50 €", "icon": "mdi-…" or "", "hervor": true/false = highlight} (max 20) | `[]` |
| `spalten` | integer 1–3 | `1` |
| `punkte` | true or false | `true` |
| `quelle` | id of one of your own data sources (Data sources), "" = none | `""` |
| `pfad` | path into the data source answer, e.g. "current.temp" or "items.0.title" | `"zeilen"` |
| `spalte_text` | text (max 120 characters) | `"{text}"` |
| `spalte_info` | text (max 120 characters) | `"{info}"` |
| `spalte_wert` | text (max 120 characters) | `"{wert}"` |

### `stimmung` – mood (since 0.91): a seamlessly looping video clip. variante in groups – fire: kamin (fireplace), lagerfeuer (campfire), feuerschale (fire bowl), kerzen (candles), feuerstelle (fire pit), feuerrost (fire grate), feuerring (fire ring); water: bachlauf (brook), regen (rain on a window), brandung (surf), aquarium; nature: wiese (meadow), schneefall (snowfall); sky: wolken (clouds), polarlichter (northern lights). funken = sparks rise from the fire and may fly beyond the element (fire only, default off). qualitaet (since 0.93) = standard (1080p H.264, default, left out of the stored layout) or hoch (4K H.265, not for lagerfeuer and feuerschale – no 4K recording); hoch needs a device that plays 4K/H.265 and more storage, the user decides – SignageCast never switches by itself (device hints sti_h265, sti_herunter, sti_fehler in list_players / GET /api/v1/geraete). The clip is downloaded once on first use, until then (or without internet, or if the device cannot play it) a calm still picture is shown

Minimum size 4 × 3 cells.

| Option | Value | Default |
|---|---|---|
| `variante` | one of "kamin", "lagerfeuer", "feuerschale", "kerzen", "feuerstelle", "feuerrost", "feuerring", "bachlauf", "regen", "brandung", "aquarium", "wiese", "schneefall", "wolken", "polarlichter" | `"kamin"` |
| `qualitaet` | one of "standard", "hoch" | `"standard"` |
| `funken` | true or false | `false` |

### `saisondeko` – seasonal decoration (since 0.95), own flat drawings: gruppe weihnachten (objekt lichterkette = string of lights as top border, girlande = garland as top border, kugeln = hanging baubles, tannenzweig / tannenzweig_beeren / tannenzweig_sterne / tannenzweig_zapfen = fir branch for a corner (natural, with berries, with stars, with cones and hanging baubles), stern, geschenke, zuckerstange, schneeflocke) or silvester (feuerwerk = slowly opening fireworks, sektglaeser, luftschlangen, jahreszahl = number of the coming year, automatic). farbe "" = accent colour of the layout. spiegeln: keins, waagrecht, senkrecht, beide (corner pieces: e.g. waagrecht for the top right corner; hanging objects lichterkette, girlande, kugeln, tannenzweig_zapfen only keins/waagrecht). Combine with ab/bis and jaehrlich, e.g. Christmas 1 Dec – 26 Dec, New Year 27 Dec – 6 Jan

No minimum size.

| Option | Value | Default |
|---|---|---|
| `gruppe` | one of "weihnachten", "silvester" | `"weihnachten"` |
| `objekt` | one of "lichterkette", "girlande", "kugeln", "tannenzweig", "tannenzweig_beeren", "tannenzweig_sterne", "tannenzweig_zapfen", "stern", "geschenke", "zuckerstange", "schneeflocke", "feuerwerk", "sektglaeser", "luftschlangen", "jahreszahl" | `"lichterkette"` |
| `farbe` | colour "#rrggbb" or "" for the default | `""` |
| `bewegung` | true or false | `true` |
| `spiegeln` | one of "keins", "waagrecht", "senkrecht", "beide" | `"keins"` |

## Animations (since 0.90)

Every element may have `animationen`: a list with at most one entry per kind – `erscheinen` (entrance: plays when the element appears – layout start, condition or period becomes true), `verschwinden` (exit: plays before the element is hidden) and `betonung` (emphasis: plays after the entrance). Usually set only the effect id; its keyframes are filled in:

```json
"animationen": [{"typ": "erscheinen", "effekt": "einblenden", "dauer_ms": 800, "verzoegerung_ms": 0},
                {"typ": "betonung", "effekt": "pulsieren", "wiederholung": 0}]
```

| Field | Meaning | Default |
|---|---|---|
| `typ` | `erscheinen`, `verschwinden` or `betonung` | – |
| `effekt` | effect id (see below; must match the kind) or `eigen` with own `keyframes` | – |
| `dauer_ms` | duration 100–20000 ms | effect default |
| `verzoegerung_ms` | delay 0–60000 ms | 0 |
| `easing` | `linear`, `ease`, `ease-in`, `ease-out`, `ease-in-out`, `cubic-bezier(a, b, c, d)` or `steps(n)` | effect default |
| `wiederholung` | 1 = once, 2–100 = so many times, 0 = endless (only `betonung`) | 1 |
| `keyframes` | Web Animations keyframes, filled from the effect; own ones only with `transform`, `opacity`, `transformOrigin`, `filter`, `clipPath`, `maskImage` (black/transparent gradients only), `maskSize`, `maskPosition`, `maskRepeat`, `offset`, `easing` | from the effect |
| `partikel` | since 0.91, only `verschwinden`: particles drawn at the element – `{"art": "glitzer|staub|rauch|glut", "quelle": "flaeche|mitte|kante_links|kante_rechts|kante_oben|kante_unten", "menge": 10–150}` | from the effect |

Effects marked *demanding* use filter, clip-path, mask, particles or 3D and need more power on small players. The group *magical* (`verzaubern`, `zu_staub`, `rauchwolke`, `verbrennen`) hides the element with a mask and particles; with reduced motion it is a plain fade.

**erscheinen:** `einblenden`, `einblenden_oben`, `einblenden_oben_weit`, `einblenden_unten`, `einblenden_unten_weit`, `einblenden_links`, `einblenden_links_weit`, `einblenden_rechts`, `einblenden_rechts_weit`, `einblenden_oben_links`, `einblenden_oben_rechts`, `einblenden_unten_links`, `einblenden_unten_rechts`, `hineinschweben`, `hereinfliegen_oben`, `hereinfliegen_unten`, `hereinfliegen_links`, `hereinfliegen_rechts`, `hereinschieben_oben`, `hereinschieben_unten`, `hereinschieben_links`, `hereinschieben_rechts`, `zoomen`, `zoomen_oben`, `zoomen_unten`, `zoomen_links`, `zoomen_rechts`, `springen`, `springen_oben`, `springen_unten`, `springen_links`, `springen_rechts`, `anfliegen_oben`, `anfliegen_unten`, `anfliegen_links`, `anfliegen_rechts`, `hineindrehen`, `hineindrehen_links_ab`, `hineindrehen_rechts_ab`, `hineindrehen_links_auf`, `hineindrehen_rechts_auf`, `lichtgeschwindigkeit_rechts`, `lichtgeschwindigkeit_links`, `hereinkippen_waagrecht` *(demanding)*, `hereinkippen_senkrecht` *(demanding)*, `hereinrollen`, `springteufel`, `wischen_oben` *(demanding)*, `wischen_unten` *(demanding)*, `wischen_links` *(demanding)*, `wischen_rechts` *(demanding)*, `teilen_waagrecht` *(demanding)*, `teilen_senkrecht` *(demanding)*, `kreis` *(demanding)*, `unscharf_einblenden` *(demanding)*

**verschwinden:** `ausblenden`, `ausblenden_oben`, `ausblenden_oben_weit`, `ausblenden_unten`, `ausblenden_unten_weit`, `ausblenden_links`, `ausblenden_links_weit`, `ausblenden_rechts`, `ausblenden_rechts_weit`, `ausblenden_oben_links`, `ausblenden_oben_rechts`, `ausblenden_unten_links`, `ausblenden_unten_rechts`, `hinausschweben`, `hinausfliegen_oben`, `hinausfliegen_unten`, `hinausfliegen_links`, `hinausfliegen_rechts`, `hinausschieben_oben`, `hinausschieben_unten`, `hinausschieben_links`, `hinausschieben_rechts`, `wegzoomen`, `wegzoomen_oben`, `wegzoomen_unten`, `wegzoomen_links`, `wegzoomen_rechts`, `wegspringen`, `wegspringen_oben`, `wegspringen_unten`, `wegspringen_links`, `wegspringen_rechts`, `abfliegen_oben`, `abfliegen_unten`, `abfliegen_links`, `abfliegen_rechts`, `hinausdrehen`, `hinausdrehen_links_ab`, `hinausdrehen_rechts_ab`, `hinausdrehen_links_auf`, `hinausdrehen_rechts_auf`, `lichtgeschwindigkeit_raus_rechts`, `lichtgeschwindigkeit_raus_links`, `wegkippen_waagrecht` *(demanding)*, `wegkippen_senkrecht` *(demanding)*, `hinausrollen`, `abstuerzen`, `wegwischen_oben` *(demanding)*, `wegwischen_unten` *(demanding)*, `wegwischen_links` *(demanding)*, `wegwischen_rechts` *(demanding)*, `teilen_waagrecht_zu` *(demanding)*, `teilen_senkrecht_zu` *(demanding)*, `kreis_zu` *(demanding)*, `unscharf_ausblenden` *(demanding)*, `verzaubern` *(demanding)*, `zu_staub` *(demanding)*, `rauchwolke` *(demanding)*, `verbrennen` *(demanding)*

**betonung:** `pulsieren`, `herzschlag`, `blinken`, `huepfen`, `gummiband`, `schuetteln`, `schuetteln_senkrecht`, `kopfschuetteln`, `schaukeln`, `tada`, `wackeln`, `wabbeln`, `ueberschlag` *(demanding)*, `drehen`, `vergroessern`, `transparenz`

## Rules for good layouts

- Leave a margin of 1 cell at the screen edges (TVs often cut off the border).
- Text needs height: a clock of 3 rows is easy to read from 3 m, a text line needs at least 1 row.
- Only reference Home Assistant entities, data sources, pictures and PDFs that exist; otherwise leave them empty ("") – the user fills them in the editor.
- Use `flaeche` with `deckkraft` 40–80 as a calm panel behind text on pictures or video.
- Answer with the JSON only.
