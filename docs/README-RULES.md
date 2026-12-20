# SignageCast README rules

[Deutsch](README-RULES.de.md) · [Documentation](README.md) · Applies to `README.md` and `README.de.md`; checked by `tests/test_readme.py`.

## 0. Model
The README follows the structure of successful self-hosting projects (Uptime Kuma, Immich, Homepage): one promise, one
picture, try it right away, a short list, everything else in the documentation. The README is the shop window, not the
manual.

## 1. Fixed order (nothing in between, nothing before)
1. Logo (word mark, light/dark as today; since 0.94 the polished version `docs/logo/signagecast-wortmarke-poliert-*`:
   animated WebP, still PNG for "reduce motion", original SVGs stay).
2. One sentence, at most 15 words, phrased as a benefit for the reader. It says: self-hosted, no cloud, no
   subscription. No technical term.
3. At most three badges: release, tests, license.
4. Exactly four links: Live demo · Install · Docs · Deutsch.
5. The main picture (section 8), below it one line "New in vX.Y: <one sentence>" with a link to the changelog. This
   line is replaced with every release, never made longer. The demo videos are also linked from this caption, not as a
   block of their own.
6. "Try it": live demo link and EXACTLY ONE install command (Docker). Below it one line: "Proxmox, Raspberry Pi, ISO,
   NAS: see installation".
7. "What it does": at most 8 points, one line each, benefit first ("Your waiting room shows …", not "Supports …").
8. Gallery: at most 4 pictures in a 2×2 grid, all in the same format.
9. "Learn more": list of links into the documentation, grouped as in section 4.
10. Contributing, support, license: one line each with a link.

## 2. Limits
- At most 800 words per language (without code and picture alternative texts).
- At most 10 headings, at most 2 levels.
- No tables except the gallery. No legal texts, no test reports, no version notes except the line "New in", no
  measurements.
- Whatever does not fit section 1 belongs in the documentation.

## 3. Picture rules (all pictures)
- All pictures 16:9, the same colour world, light templates preferred.
- At most one admin picture in the gallery (the layout editor).
- Every picture with an alternative text in its language.
- Short loops at most 10 seconds, under 5 MB, with a still picture as fallback.

## 4. Documentation in four kinds (Diátaxis)
docs/README.md becomes the start page of the documentation with exactly four groups:
- Get started: installation, first screen, Pi server, tour.
- How-to: manual/FAQ, calling system, players, remote sites.
- Reference: API, MCP, layout format, glossary, hardware.
- Understand: how it works, UI rules, README rules, tests, security, legal.
New pages: first into the glossary, named like the existing files. The former README sections on YouTube/commercial
use and liability moved to docs/LEGAL.md (EN) and docs/LEGAL.de.md (DE), the detailed feature list to docs/FEATURES.md
(EN) and docs/FEATURES.de.md (DE).

## 5. New features
A new feature only goes into "What it does" if a first-time visitor would judge the project differently without it.
Then it replaces one of the 8 points; the list does not get longer. Everything else: documentation and CHANGELOG.

## 6. Enforcement
- A test in tests/ checks for README.md and README.de.md: word count, number of headings, number of badges, order of
  the sections from 1., the line "New in" with the current version, and that all links and pictures exist. It fails on
  a violation.
- The repository description on GitHub (About) uses the same sentence as section 1, point 2.

## 7. Language
English and German with the same content, same order, same pictures. Short sentences, no advertising tone, no
superlatives.

## 8. Main picture per release (mockup)
Every release gets a new main picture, so visitors see at once that something happened. The structure of the README
does not change.

Content
- The screen shows the real TV page of the new release, recorded on a test instance. No invented features, no content
  edited afterwards on the screen.
- If the release brings something visible on the screen, the main picture shows exactly that (e.g. a new element).
- The screenshot is placed with correct perspective into a photo of a real room with a TV. Rooms change per release:
  waiting room, reception, counter/snack bar, living room, hotel lobby, office.
- Template and room match (practice template in the waiting room and so on).
- A room comes again only after all six rooms have had their turn (addendum 2026-12-09).

Animation (addendum 2026-12-09)
- The main picture is animated: at least one effect from the layout designer runs on the screen. The tool draws one
  effect per kind (entrance, emphasis, exit) – fixed per version, without the effects of the last three main pictures.
  If a release brings new effects or elements itself, one of those is used instead of a drawn one.
- The effects are normal settings on the element (sample data: `animation_element`). Recording is frame by frame: all
  other movement on the page is stopped, and for every frame the effect is set to exactly that point in time with the
  same keyframes as on the TV page. So no frame is lost and nothing stutters.
- Sequence as a seamless loop of 6–8 seconds: invisible – entrance – hold – emphasis – hold – exit – invisible. Nothing
  moves outside the TV.
- The README shows an animated WebP inside a `<picture>`; with "reduced motion" (`prefers-reduced-motion`) the browser
  shows the still JPG instead. The still is a moment in which the element is fully visible.

What is on the screen
- Well-kept sample data that looks like real operation: sensible, friendly texts (e.g. opening hours, welcome,
  daily offer), realistic values, nice or seasonal weather.
- Real, freely licensed pictures in galleries and playlists, no placeholders, no "Lorem ipsum", no test names, no
  error messages or empty elements, no notice like "no connection".
- No live video from YouTube and no third-party logo on the screen.
- These sample data exist once as a fixed set under werkzeug/ (per template), so every main picture has the same
  quality.

Season (by release date)
- Winter Dec–Feb: warm light inside, winter mood outside or in the template's background. Spring Mar–May: bright,
  fresh green. Summer Jun–Aug: sunny, strong colours. Autumn Sep–Nov: warm tones.
- The season shows through the room photo, the light and the template's background. No holiday motifs, no kitsch
  decoration.

Size and readability (addendum 2026-12-04)
- The TV's screen fills at least 40 % of the width of the finished main picture. The quality check measures this from
  the corners in the JSON file and fails below it.
- The room photo may be enlarged by at most a factor of 1.25 when cropping. For the choice of photos this means: in the
  original the TV is wide enough that 40 % can be reached without more enlargement (a screen of at least 512 px).
  Photos that cannot do this are not used.
- The screenshot of the TV page is inserted only after cropping, at the full target resolution, so it stays sharp.
- The room type is recognisable at first glance (a waiting room looks like a waiting room, not like a hotel lobby).
  Nothing in the picture draws the eye more than the screen, e.g. no striking technology on the ceiling, no large
  pictures on the wall next to it.
- All texts on the screen are readable at a display width of 800 px. The check takes the smallest visible font: at
  least 1.5 % of the picture height.

Room photos
- Only real photos with a free license (CC0, Unsplash or Pexels license). Collected once under docs/img/raeume/ with
  source and license per photo in docs/img/raeume/LIZENZEN.md. No AI-generated photos.
- No recognisable people, no third-party brands or logos in the picture.
- If no free photo of the room with a suitable TV exists, a mockup is allowed: a real room photo with the TV (no brand,
  in the perspective of the wall) drawn in. Marked as mockup in `LIZENZEN.md`.

Quality check (automatic, all must pass)
- Brightness: mean luminance above a fixed minimum, no picture mostly dark; saturation above a minimum.
- Text on the screen still readable at half the picture size (largest font of the template at least 2 % of the
  picture height).
- The screen fills the TV exactly, no borders, no distortion over 2 % at the corners.
- 16:9, 1600 px wide, alternative text DE/EN. Still JPG under 400 KB, animation WebP at most 3 MB.
- Animation (since 2026-12-09): loop of 6–8 seconds, endless; something visibly moves inside the TV, nothing outside;
  first and last frame the same (seamless); every frame bright enough. The values are stored in
  `<version>-pruefung.json` next to the picture.
- The tool lives under werkzeug/ and is not part of the product; an image library is allowed there, not in the product.

Process
- Per release make three variants, run the check, take the best. New picture and new line "New in" are part of the
  release process and are checked in the standard release test.
- The first time: HOLD POINT. Show room photos, sample data, all three variants and the check values and wait for the
  maintainer's OK. Afterwards without asking.
- Only the last four main pictures stay in the repository, older ones are removed (they stay in the Git history).
- In the final report of every release: link to the new picture.
- Social preview (addendum 2026-12-10): fixed and without version reference, `docs/logo/signagecast-vorschau.jpg` (JPG since 0.94, under 300 KB),
  1280 × 640 px (GitHub recommendation). Logo, benefit sentence and a TV with the real TV page; logo and sentence on
  the left so they stay readable in small messenger previews. No "open source", no third-party logos. Not uploaded
  again per release, only when the logo or the benefit sentence change.
- After the addendum of 2026-12-09 (animation) the hold point applies once more: show three variants, check values and
  the drawn effects, wait for OK.
