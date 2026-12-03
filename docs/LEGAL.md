# SignageCast – legal notes

[README](../README.md) · [Documentation](README.md) · [Deutsch](LEGAL.de.md)

## YouTube and commercial use

The live cams come from YouTube through the official embed player. YouTube's terms allow **private, non-commercial
use** only. If you run SignageCast in a practice, shop, restaurant, hotel, club or any other public or business place,
showing YouTube streams there is your responsibility: check YouTube's terms, the camera operator's conditions and – for
sound – music licensing (e.g. GEMA in Germany). The simple way: show **own media only**. The templates for businesses
do this from 0.61 on (video window → *What to show* → “own media only”); for other layouts set it there or per channel
(Channels → *Video window shows*). In **stream mode** the server records the picture and passes it on to
the TVs; that is fine for private use at home – for business or public use prefer **direct mode**, where every TV
plays the official player itself, or switch off *Show YouTube in stream mode too* for the channel (since 0.63; the
stream then shows own media, TVs and devices in direct mode keep YouTube).

**Search and checks:** without further setup SignageCast fetches public YouTube pages automatically (nightly search,
live checks) – sparingly and pausing when YouTube says “too many requests”, but YouTube's terms do not really allow
automated access. Since 0.63 you can enter your own free key for the **YouTube Data API v3** (Live videos →
Automation): search and checks then use the official interface (about 100 units per search term and night, of 10,000
free per day). Or switch the search off and keep only streams you added yourself.

**Music and sound in public:** as soon as SignageCast plays sound in a public or business place – internet radio, the
original sound of the live cams, clips or own videos – that is a public performance. Almost everywhere it needs a licence
from the music rights organisation in charge, e.g. GEMA (Germany), AKM (Austria), SUISA (Switzerland), PRS for Music/PPL
(UK), ASCAP, BMI, SESAC or GMR (USA), SACEM (France) or SIAE (Italy). A station being freely audible on the internet does
not replace this licence. If you use SignageCast in public, this is your responsibility – without a licence better switch
the sound off or use only music you have licensed yourself. At home it does not apply. This is not legal advice.

## Liability and warranty

SignageCast is free of charge and provided without consideration; you use it at your own risk. Liability is limited to
intent and gross negligence and to injury to life, body or health, as far as mandatory law requires (for defects only
if fraudulently concealed). No warranty for availability or freedom from errors, for content and services of third
parties (e.g. YouTube streams, data sources, weather, Tailscale), or for damage to devices, data or networks. Make a
backup before updates; remote access, remote maintenance and connected services are the responsibility of whoever
runs them. The disclaimer of the [MIT license](../LICENSE) applies in addition, as far as it is valid under the applicable
law (for users in Germany: German law, see the German version in [LEGAL.de.md](LEGAL.de.md#haftung-und-gewährleistung)).

## Thanks

Special thanks to **[RaspiSignage](https://github.com/boschkundendienst/raspisignage)** by boschkundendienst – the
Raspberry Pi signage project that inspired the idea of a self-hosted screen that “normal” people manage in the browser.
SignageCast contains no code from it; the approach (server-side rendering and streaming) is different.
