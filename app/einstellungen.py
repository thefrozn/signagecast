# Einstellungen von SignageCast: Standardwerte, Laden, Prüfen, Speichern.
# Datei: /etc/signagecast/einstellungen.json (Benutzer signagecast, Rechte 600). Unbekannte Schlüssel werden verworfen,
# fehlende mit Standardwerten ergänzt – so übersteht die Datei auch Updates mit neuen Optionen.
import copy, json, os, re
import datenbank as DB
import jsondatei as JD
import hardware as HW
import kompakt as KOMPAKT
import layouts as L
import mediathek as MT
import playlist as PLY
import quellen as Q
from meldung import Meldung
import sicherung as S
import speicherorte as SO
STIMMEN = ("kerstin", "thorsten", "ljspeech", "joe")   # = durchsage.STIMMEN (ohne Import: einstellungen bleibt eigenständig)

PFAD = os.environ.get("SC_EINSTELLUNGEN", "/etc/signagecast/einstellungen.json")

TIER_KATEGORIEN = ["safari", "affen", "meer", "vogel", "baer", "wald", "zoo", "neu"]
# Seit 0.32: Themen ohne Tiere – eigene Suche je Thema. Neue eingebaute Kategorien sind bei bestehenden
# Installationen zunächst aus (siehe kategorien_bekannt), bei neuen an.
THEMEN_KATEGORIEN = ["stadt", "strand", "berge", "hafen", "flug", "bahn", "weltraum", "natur"]
KATEGORIEN = TIER_KATEGORIEN + THEMEN_KATEGORIEN          # die eingebauten
KAT_MAX = 40                                              # höchstens so viele Kategorien
KAT_BEGRIFFE_MAX = 6                                      # Suchbegriffe je Kategorie (jeder ist eine Anfrage bei YouTube)


def _kat(gruppe, begriffe=(), woerter="", ohne_tag=False, ohne_tag_woerter=""):
    return {"name": "", "gruppe": gruppe, "begriffe": list(begriffe), "woerter": [w for w in woerter.split("|") if w],
            "ohne_tag": ohne_tag, "ohne_tag_woerter": [w for w in ohne_tag_woerter.split("|") if w]}


# Seit 0.37 editierbar (Seite „Kategorien“). name leer = übersetzter Standardname der Verwaltung.
# begriffe: eigene YouTube-Suche dieser Kategorie. woerter: reguläre Ausdrücke, einer muss im Titel stehen – bei Tieren
# sortieren sie auch die Funde der allgemeinen Tiersuche ein (erste passende Kategorie gewinnt, sonst „neu“).
# ohne_tag: Tag/Nacht am Ort gilt nicht (ganze Kategorie); ohne_tag_woerter: nur für Streams mit diesen Wörtern im Titel.
KATEGORIEN_STANDARD = {
    "safari": _kat("tiere", woerter=r"elephant|elefant|\blions?\b|löwe|giraffe|zebra|rhino|nashorn|hippo|leopard|cheetah|gepard|"
                                    r"buffalo|safari|waterhole|wasserloch|africam|kruger|savann|serengeti|mara\b|tsavo|sabi|big ?5|big five|"
                                    r"botswana|namibia|hwange|chobe|okavango|etosha"),
    "affen": _kat("tiere", woerter=r"gorilla|chimp|bonobo|orangutan|orang-utan|monkey|\bapes?\b|\baffe|baboon|pavian|lemur"),
    "meer": _kat("tiere", woerter=r"underwater|unterwasser|reef|riff|coral|koralle|aquarium|jelly|qualle|shark|\bhai|whale|\bwal\b|"
                                  r"orca|dolphin|delfin|\bseals?\b|sea lion|robbe|seehund|otter|manatee|turtle|schildkröte|kelp|"
                                  r"ocean|penguin|pinguin"),
    "vogel": _kat("tiere", woerter=r"bird|vogel|vögel|eagle|adler|\bowl\b|eule|osprey|falcon|falke|hawk|stork|storch|\bnest|"
                                   r"feeder|hummingbird|toucan|macaw|flamingo|heron|reiher|puffin"),
    "baer": _kat("tiere", woerter=r"\bbears?\b|bär|grizzly|polar|eisbär|wolf|wolves|wölfe"),
    "wald": _kat("tiere", woerter=r"forest|\bwald|deer|\bhirsch|\breh\b|moose|\belch|\belk\b|bison|\bfox|fuchs|badger|dachs|"
                                  r"beaver|biber|raccoon"),
    "zoo": _kat("tiere", woerter=r"\bzoo|tierpark|panda|koala|kangaroo|känguru|capybara|sloth|faultier|meerkat|erdmännchen|"
                                 r"alligator|crocodile|krokodil"),
    "neu": _kat("tiere"),
    "stadt": _kat("themen", ["city live cam", "times square live cam", "shibuya crossing live cam", "old town square live cam",
                             "piazza live webcam", "city skyline live cam"],
                  r"city|square|plaza|piazza|platz|crossing|downtown|street|skyline|old town|altstadt|harbourfront"),
    "strand": _kat("themen", ["beach live cam", "surf live cam", "island beach live cam", "pier live cam"],
                   r"beach|strand|surf|shore|coast|küste|playa|pier|lagoon|bay\b"),
    "berge": _kat("themen", ["mountain live cam", "alps live webcam", "ski resort live cam", "summit live cam"],
                  r"mountain|alps|alpen|\bberg|ski|summit|gipfel|peak|glacier|gletscher|valley|zugspitze|matterhorn|jungfrau"),
    "hafen": _kat("themen", ["harbor live cam ships", "port live cam ship traffic", "panama canal live cam", "ferry live cam"],
                  r"\bport\b|harbou?r|hafen|ship|schiff|canal|kanal|vessel|ferry|fähre|cruise|container|lock\b|schleuse"),
    "flug": _kat("themen", ["airport live cam", "plane spotting live", "runway live cam"],
                 r"airport|flughafen|plane|runway|landing|spotting|aviation|aircraft|flugzeug"),
    "bahn": _kat("themen", ["train live cam", "railway live cam", "railcam live"],
                 r"train|railway|railroad|\brail|bahn|\bzug\b|railcam|locomotive|station"),
    "weltraum": _kat("themen", ["iss live earth from space", "nasa live stream earth", "space station live"],
                     r"\biss\b|space station|nasa|earth from space|from space|weltraum|orbit", ohne_tag=True),
    "natur": _kat("themen", ["volcano live cam", "northern lights live cam", "waterfall live cam", "niagara falls live cam",
                             "geyser live cam"],
                  r"volcano|vulkan|aurora|northern lights|nordlicht|waterfall|wasserfall|falls\b|geyser|geysir|eruption",
                  ohne_tag_woerter=r"aurora|northern lights|nordlicht"),
}


def kategorien_standard():
    return [dict(copy.deepcopy(KATEGORIEN_STANDARD[k]), id=k, eingebaut=True, standard=True) for k in KATEGORIEN]


def _muster_liste(liste, n, laenge=80):
    aus = [_text(x, laenge) for x in (liste or []) if str(x).strip()][:n]
    for x in aus:
        try:
            re.compile(x)
        except re.error:
            raise Fehler("e_suchmuster", x=repr(x))
    return aus


def pruefe_kategorien(liste):
    """Kategorien (seit 0.37): eingebaute behalten ihre Kennung und lassen sich nicht löschen (fehlende kommen an ihrer
    Stelle wieder dazu), eigene bekommen eine Kennung aus der Verwaltung. „neu“ hat keine Suche und keine Wörter."""
    if not isinstance(liste, list):
        raise Fehler("e_wert", w="kategorien")
    aus, ids = [], set()
    for k in liste[:KAT_MAX + len(KATEGORIEN)]:
        if not isinstance(k, dict):
            continue
        kid = _text(k.get("id", ""), 12, r"[a-z][a-z0-9]{1,11}")
        if kid in ids:
            raise Fehler("e_kat_doppelt", id=kid)
        ids.add(kid)
        eingebaut = kid in KATEGORIEN_STANDARD
        name = _text(k.get("name", ""), 40).strip()
        if not eingebaut and not name:
            raise Fehler("e_kat_name")
        begriffe = [_text(b, 80).strip() for b in (k.get("begriffe") or []) if str(b).strip()]
        if len(begriffe) > KAT_BEGRIFFE_MAX:
            raise Fehler("e_kat_begriffe", name=name or kid, n=KAT_BEGRIFFE_MAX)
        x = {"id": kid, "eingebaut": eingebaut, "name": name,
             "gruppe": k.get("gruppe") if k.get("gruppe") in ("tiere", "themen") else "tiere",
             "begriffe": begriffe,
             "woerter": _muster_liste(k.get("woerter"), 80),
             "ohne_tag": bool(k.get("ohne_tag", False)),
             "ohne_tag_woerter": _muster_liste(k.get("ohne_tag_woerter"), 20)}
        if kid == "neu":
            x.update(gruppe="tiere", begriffe=[], woerter=[], ohne_tag=False, ohne_tag_woerter=[])
        if eingebaut:
            # standard: unverändert gespeichert -> nach Updates gilt der jeweils aktuelle Standard (verbesserte Wörter
            # kommen an). Wer etwas ändert, behält seine Fassung.
            std = KATEGORIEN_STANDARD[kid]
            if k.get("standard") and any(x[f] != std[f] for f in std):
                x.update(copy.deepcopy(std))
            x["standard"] = all(x[f] == std[f] for f in std)
        aus.append(x)
    for i, kid in enumerate(KATEGORIEN):                   # eingebaute, die fehlen, an ihrer Stelle ergänzen
        if kid not in ids:
            aus.insert(min(i, len(aus)), dict(copy.deepcopy(KATEGORIEN_STANDARD[kid]), id=kid, eingebaut=True, standard=True))
    if len(aus) > KAT_MAX:
        raise Fehler("e_kat_max", n=KAT_MAX)
    return aus
AUFNAHMEN = (720, 1080, 1440)             # Höhe der Aufnahme (Chromium zeichnet in 16:9)
STUFEN = ["tiny", "small", "medium", "large", "hd720", "hd1080", "hd1440", "hd2160", "highres"]

HINWEISE = ("youtube", "musik", "stream", "abruf")           # wegklickbare Rechtshinweise (seit 0.61)

STANDARD = {
    "sprache": "",                        # de | en – TV-Seite und Verwaltung; leer = beim ersten Öffnen der Verwaltung aus der Browsersprache
    "ha": {"url": "http://homeassistant.local:8123"},
    "kategorien": [],                     # seit 0.37 editierbar; leer = eingebaute (pruefen ergänzt sie)
    "standort": {"breite": 52.52, "laenge": 13.40, "name": ""},
    # Jeder Fernseher ist eine eigene Ausgabe mit eigener Adresse http://<IP>:8888/<id> und eigener Render-Kette
    "fernseher": [
        {"id": "tv", "nr": 0, "name": "TV", "layout": "standard", "zeitplan": [], "video": True, "ton": "aus", "radio_sender": "", "lautstaerke": 70,
         "kategorien_aus": [], "aufloesung": 1080, "aufnahme": 1080, "bitrate_mbit": 8, "codec": "auto",
         "encoder": "auto", "preset": "veryfast", "tune": "zerolatency", "bframes": 0},
    ],
    "radio": {
        "sender": [],                     # [{"id": "s1a2b3", "name": "…", "url": "https://…"}] – für alle Fernseher
        "region_woerter": [],             # zusätzliche Suchwörter für Sender in der Nähe, z. B. ["Oberpfalz"]
        "anzeigen": True,                 # Sendername auf der TV-Seite zeigen
        "puffer_s": 15,                   # Sekunden Vorlauf (Datendienst puffert den Sender) – 0 = direkt abspielen
    },
    "anzeige": {
        "wetter_quelle": "met",           # met = eigenes Wetter (MET Norway, Standort aus „Verbindung“) | ha = Wetter-Entität aus HA
        "wetter": "weather.forecast_home",
        "vorhersage": True,
        "raeume": [],                     # bis 0.2: Räume/Kacheln hier – seit 0.3 als Bausteine im Layout
        "kacheln": [],
    },
    "layouts": [],                        # leer = beim Laden aus „anzeige“ das Layout „Standard“ bauen
    "quellen": [],                        # eigene Datenquellen (API/RSS/Bild), siehe app/quellen.py
    # eigene Medien (seit 0.15): [{"id", "name", "art": bild|video, "datei", "dauer_s", "aktiv"}], Dateien in DATEN/medien
    "medien": [],
    # Galerie (seit 0.45): Ordner mit Bildern/PDFs für den Baustein „Galerie“ und den Hintergrund; Inhalt in DATEN/galerie
    # (app/galerie.py). grenze_gb = höchstens so viel Platz für alle Ordner zusammen (nie mehr als über der Reserve frei ist)
    "galerie": {"grenze_gb": 5, "ordner": []},
    # Mediathek (seit 0.72, app/mediathek.py): Katalog über der Prüfsumme {h: {"name", "tags", "ab", "bis"}};
    # umwandeln = Videos, die der Browser nicht sicher abspielt, im Hintergrund in H.264 umwandeln
    "mediathek": {"umwandeln": True, "dateien": {}},
    # Wiedergabeberichte (seit 0.84, wiedergabe.py): an, Aufbewahrung in Tagen (danach nachts gelöscht)
    "wiedergabe": {"an": True, "tage": 90},
    # Meldung per Webhook (seit 0.16): eigener Port (SC_WEBHOOK_PORT, Standard 8890), nur mit geheimem Schlüssel
    "webhook": {"aktiv": False, "token": ""},
    # Pult, Webhook und MCP nur über https (seit 0.96): aus, bis man es einschaltet; Geräte und TV-Seiten nie betroffen
    "verschluesselung": {"nur_https": False},
    # Durchsage-Pult (seit 0.19): Zugänge nur für Meldungen; Passwort nur als Hash; fernseher leer = alle
    "pult": {"zugaenge": [], "vorlagen": ["Frau …, bitte in Behandlungsraum …", "Herr …, bitte in Behandlungsraum …",
                                          "Bitte haben Sie noch etwas Geduld."],     # = VORLAGEN["de"]["pult"]
             "stimme": "kerstin", "vorlesen": True, "gong": True, "dauer_s": 60,
             # Aufrufsystem (seit 0.83, aufruf.py): aus, bis man es einschaltet; Anzeige-Art nummer|nachname|voll; Ziele
             # (Räume/Schalter) mit Kanälen und/oder Kanalgruppen; Vollbild 0 = aus. Namen von Personen stehen NIE hier.
             "aufruf": {"an": False, "anzeige": "nummer", "ziele": [], "vollbild_s": 0, "gong": True, "vorlesen": True}},
    # Notfall-Vollbild (seit 0.21): rotes Vollbild auf allen (oder gewählten) Fernsehern, bis jemand es beendet;
    # auslösen über die Verwaltung, das Pult (Zugang mit „alarm“) oder den Webhook (/alarm)
    "alarm": {"vorlagen": ["Bitte verlassen Sie das Gebäude über die gekennzeichneten Notausgänge.",
                           "Achtung: Bitte bleiben Sie in den Räumen und folgen Sie den Anweisungen des Personals."],   # = VORLAGEN["de"]["alarm"]
              "ton": True},
    # Einrichtungs-Assistent (seit 0.17): nur bei Neuinstallation; vorhandene Einstellungen ohne den Schlüssel gelten als eingerichtet
    "assistent_fertig": False,
    # Streammodus (seit 0.86): aus = kein Gerät zeigt den Videostream (alle im Direktmodus), MediaMTX läuft nicht. Auf dem
    # Kompakt-Image für den Pi standardmäßig aus (hohe Last, höchstens ein Kanal in Full HD), sonst an.
    "streammodus": not KOMPAKT.aktiv(),
    "hinweise_aus": [],                   # seit 0.61: weggeklickte Rechtshinweise in der Verwaltung ("youtube", "musik")
    # Benachrichtigungen (seit 0.16): Kanäle Telegram, E-Mail (SMTP), Home Assistant; Geheimnisse: Bot-Token, SMTP-Passwort
    "benachrichtigung": {
        "telegram": {"aktiv": False, "token": "", "chat_id": ""},
        "email": {"aktiv": False, "server": "", "port": 587, "sicherheit": "starttls", "benutzer": "", "passwort": "",
                  "absender": "", "empfaenger": ""},
        "ha": {"aktiv": False, "dienst": "notify.notify"},
        "ereignisse": {"ausfall": True, "update": True, "sicherung": True, "ha": True, "leistung": True, "internet": True,
                       "speicher": True,                      # seit 0.45
                       "hardware": True},                     # seit 0.86: Unterspannung/Drosselung am Pi (Kompakt-Image)
    },
    # Google (seit 0.89): Schlüssel für die Places API (New) – Datenquellen der Art „Google-Bewertungen“. Die Verwaltung,
    # MCP und die API geben ihn nie zurück (nur „gesetzt“), keine Sicherung enthält ihn (SECURITY.md).
    # kostenlos: nach „grenze“ Abrufen im Monat (Gratis-Kontingent) bis zum nächsten Monat nicht mehr fragen (Nutzerwunsch)
    "google": {"schluessel": "", "kostenlos": True, "grenze": 1000},
    # automatische Sicherung (seit 0.12): plan aus/taeglich/woechentlich; mit Zugangsdaten nur mit Passwort (AES-256)
    # ziel (seit 0.48): zusätzlich eine Kopie in einen Speicherort mit Schreibrecht ({"ort", "pfad"}, ort leer = aus)
    "sicherung": {"plan": "aus", "wochentag": 0, "uhrzeit": "03:30", "behalten": 7, "mit_geheimnissen": False, "passwort": "",
                  "ziel": {"ort": "", "pfad": ""}},
    # Updates (seit 0.13): melden = nur anzeigen; system auch „sicherheit“ (nur Sicherheitsupdates) oder „auto“ – automatisch
    # nur im Wartungsfenster und nur, wenn niemand zuschaut
    "updates": {"system": "melden", "signagecast": "melden", "fenster_von": "03:00", "fenster_bis": "05:00"},
    "video": {
        "aktiv": True,
        "takt_min": 3,                    # Minuten je Stream
        "nur_tag": True,                  # nur Streams zeigen, wo vor Ort Tag ist
        "min_sonnenhoehe": 3,             # Grad über dem Horizont
        "mindeststufe": "hd720",          # darunter gilt ein Stream als schlecht
        "schlecht_s": 20,                 # so lange unter der Mindeststufe -> Strike und weiter
        "strike_grenze": 3,               # ab so vielen Strikes nicht mehr zeigen
        "sperre_h": 2,                    # nach einem Strike so lange überspringen
        "kategorien_aus": [],             # abgeschaltete Kategorien
        "kategorien_bekannt": list(KATEGORIEN),   # seit 0.32: was es beim letzten Speichern gab – Neues startet aus
    },
    "suche": {
        "aktiv": True,
        "api_schluessel": "",             # seit 0.63: eigener Schlüssel für die YouTube Data API v3 (leer = YouTube-Seiten lesen)
        "uhrzeit": "04:30",
        "max": 40,                        # höchstens so viele gefundene Streams
        "behalten_tage": 14,              # so lange nicht mehr gefunden -> raus
        "begriffe": ["africam live", "waterhole live cam", "safari live cam", "underwater live cam",
                     "coral reef live cam", "aquarium live cam", "zoo live cam", "bear live cam", "wolf live cam",
                     "penguin live cam", "bird feeder live cam", "seal live cam", "otter live cam",
                     "wildlife live cam", "explore.org live", "elephant live cam", "gorilla live cam",
                     "panda live cam", "eagle nest live cam", "hummingbird live cam"],
        "tierwoerter": ["elephant", "lion", "giraffe", "zebra", "rhino", "hippo", "bear", "wolf", "wolves", "bison",
                        "moose", "elk", "deer", "eagle", "owl", "osprey", "falcon", "penguin", "puffin", "seal",
                        "sea lion", "otter", "whale", "orca", "dolphin", "shark", "reef", "coral", "underwater",
                        "aquarium", "jelly", "manatee", "turtle", "alligator", "crocodile", "gorilla", "chimp",
                        "bonobo", "orangutan", "monkey", "sloth", "panda", "koala", "kangaroo", "capybara", "zoo",
                        "safari", "waterhole", "wildlife", "africam", "bird", "feeder", "hummingbird", "toucan",
                        "macaw", "flamingo", "stork", "beaver", "fox", "badger", "meerkat", "lemur", "tier", "vogel",
                        "storch", "adler", "robbe", "seehund", "pinguin", "wasserloch"],
        "ausschluss": ["radio", "music", "song", "lofi", "sleep", "relax", "asmr", "game", "gaming", "minecraft",
                       "roblox", "cartoon", "kids", "news", "stock", "crypto", "street", "city", "downtown", "beach",
                       "traffic", "rail", "airport", "hotel", "resort", r"\bbar\b", "church", "weather", "surf",
                       "hunting", "compilation", "simulator", "8k", "cat tv", "dog tv", "chicken", "hens", "puppy",
                       "kitten", "farm", "sheep", "archive", "documentary", "movie", "episode", "peppa", "disney",
                       "meditation", "ambient", "screensaver", "ukraine", "war", r"best.{0,8}aquarium", "beste",
                       "faszinierend", "mesmerizing", "marvel", "stunning", "real nature", "nature sounds", "giants",
                       "wassergeräusch", "realm", "4k ocean", "katzen"],
        # Ort aus dem Titel gefundener Streams (für Tag/Nacht); erster Treffer gewinnt, genaue Orte zuerst
        "orte": [
            {"muster": r"masai|maasai|mara\b|amboseli|tsavo|kenya|kenia|ol pejeta|lentorre|nairobi", "breite": -1.5, "laenge": 35.5},
            {"muster": r"serengeti|tarangire|ngorongoro|tanzania", "breite": -3.5, "laenge": 35.5},
            {"muster": r"kruger|sabi|klaserie|timbavati|djuma|naledi|tau\b|madikwe|pilanesberg|south africa|südafrika|stony point|africam", "breite": -24.5, "laenge": 31.0},
            {"muster": r"botswana|chobe|okavango|selinda|boteti|kalahari|makgadikgadi|senyati", "breite": -19.5, "laenge": 24.5},
            {"muster": r"zimbabwe|simbabwe|hwange|victoria falls", "breite": -18.5, "laenge": 26.5},
            {"muster": r"namibia|etosha|namib", "breite": -20.0, "laenge": 16.0},
            {"muster": r"malawi|majete|zambia|uganda|congo|kongo|rwanda", "breite": -10.0, "laenge": 30.0},
            {"muster": r"alaska|katmai|brooks|anan|kodiak|juneau|mendenhall", "breite": 59.0, "laenge": -150.0},
            {"muster": r"vancouver|british columbia|orcalab|canada|kanada|banff|alberta", "breite": 50.0, "laenge": -123.0},
            {"muster": r"california|kalifornien|monterey|san diego|santa barbara|catalina|big bear|aquarium of the pacific", "breite": 36.0, "laenge": -120.0},
            {"muster": r"hawaii|maui|honolulu|waikiki", "breite": 21.0, "laenge": -157.0},
            {"muster": r"florida|homosassa|silver spring|st\.? augustine|islamorada|keys|tampa|orlando|miami", "breite": 28.0, "laenge": -82.0},
            {"muster": r"texas|galveston|moody gardens|houston", "breite": 29.5, "laenge": -95.0},
            {"muster": r"minnesota|wisconsin|iowa|decorah|missouri|st\.? louis|kansas|nebraska|ohio|cincinnati|michigan|illinois|chicago", "breite": 41.0, "laenge": -90.0},
            {"muster": r"pennsylvania|pittsburgh|new york|ithaca|cornell|sapsucker|maryland|baltimore|virginia|carolina|new jersey|maine|vermont", "breite": 40.5, "laenge": -76.5},
            {"muster": r"montana|colorado|wyoming|yellowstone|idaho|utah|oregon|washington|seattle|grasslands", "breite": 45.0, "laenge": -110.0},
            {"muster": r"panama|costa rica|honduras|utopia|roatan|belize|guatemala|curaçao|curacao|caribbean|karibik", "breite": 12.0, "laenge": -80.0},
            {"muster": r"ecuador|peru|colombia|brazil|brasil|pantanal|amazon|paraguay|argentina|patagonia", "breite": -10.0, "laenge": -65.0},
            {"muster": r"england|uk\b|wales|scotland|schottland|yorkshire|peak district|skomer|national trust|ireland", "breite": 53.0, "laenge": -2.0},
            {"muster": r"netherlands|niederlande|holland|lauwersoog|texel|ecomare|veluwe|belgium", "breite": 52.5, "laenge": 5.5},
            {"muster": r"germany|deutschland|bayern|austria|österreich|wien|vienna|switzerland|schweiz|czech|tschech|hungary|ungarn|budapest|poland|polen", "breite": 49.0, "laenge": 13.0},
            {"muster": r"latvia|lettland|riga|estonia|lithuania|finland|sweden|schweden|norway|norwegen|denmark|dänemark", "breite": 59.0, "laenge": 20.0},
            {"muster": r"romania|rumänien|bulgaria|greece|italy|italien|spain|spanien|portugal|france|frankreich|croatia", "breite": 43.0, "laenge": 12.0},
            {"muster": r"japan|tokyo|osaka|kyoto|hokkaido|okinawa", "breite": 35.0, "laenge": 137.0},
            {"muster": r"china|chengdu|panda base|gengda|taiwan|taipei|hong kong|korea|seoul", "breite": 31.0, "laenge": 115.0},
            {"muster": r"thailand|vietnam|borneo|malaysia|indonesia|singapore|india|indien|sri lanka|nepal", "breite": 10.0, "laenge": 105.0},
            {"muster": r"australia|australien|sydney|taronga|melbourne|werribee|phillip island|queensland|perth|adelaide", "breite": -34.0, "laenge": 145.0},
            {"muster": r"new zealand|neuseeland|oamaru|ōamaru|otago|auckland|napier|kororā|korora|antipodes|royalcam|albatross", "breite": -42.0, "laenge": 172.0},
            {"muster": r"africa|afrika", "breite": -24.5, "laenge": 31.0},
        ],
    },
    # Einspieler: zu festen Minuten (z. B. :00 und :30) unterbricht ein Beitrag die Rotation im Videofenster
    "einspieler": [],                     # [{"id", "name", "quelle": tagesschau100|video|youtube, "url", "minuten": [0, 30],
                                          #   "von": "06:00", "bis": "23:59", "ton": True, "fernseher": [] (leer = alle), "aktiv": True}]
    # Zeitquelle: NTP-Server (leer = Länder-Pool zum Standort, z. B. de.pool.ntp.org) und Zeitzone (leer = System)
    "zeit": {"ntp": "", "zeitzone": ""},
    "stream": {
        "abschalten_s": 60,               # so lange nach dem letzten Zuschauer bis alles aus ist (plus 60 s HLS)
    },
}


class Fehler(Meldung):
    """Prüffehler mit Kennung (app/meldung.py), damit die Verwaltung ihn übersetzen kann."""


def _zahl(w, lo, hi, art=float):
    try:
        w = art(w)
    except Exception:
        raise Fehler("e_zahl", w=repr(w))
    if not lo <= w <= hi:
        raise Fehler("e_bereich", w=w, lo=lo, hi=hi)
    return w


def _text(w, maxlen=200, muster=None):
    w = str(w).strip()
    if len(w) > maxlen or (muster and not re.fullmatch(muster, w)):
        raise Fehler("e_wert", w=repr(w[:60]))
    return w


ENTITY = r"[a-z_]+\.[a-z0-9_]+"


def _ha_daten(w):
    """Daten für einen eigenen HA-Dienst (seit 0.37): JSON-Objekt als Text, höchstens 1000 Zeichen."""
    w = str(w or "").strip()
    if not w:
        return ""
    if len(w) > 1000:
        raise Fehler("e_ha_daten")
    try:
        if not isinstance(json.loads(w), dict):
            raise ValueError
    except ValueError:
        raise Fehler("e_ha_daten")
    return w


def _zeitplan(z, layout_ids):
    try:
        return L.pruefe_zeitplan(z, layout_ids)
    except Meldung:
        raise
    except (ValueError, TypeError) as ex:
        raise Fehler("e_wert", w=str(ex))


# Vorlagen für Pult und Notfall-Vollbild je Sprache (seit 0.23.3): Sind sie noch die unveränderten Standardtexte einer
# anderen Sprache, gelten die der eingestellten Sprache – eigene Texte bleiben immer, wie sie sind.
VORLAGEN = {
    "de": {"pult": ["Frau …, bitte in Behandlungsraum …", "Herr …, bitte in Behandlungsraum …", "Bitte haben Sie noch etwas Geduld."],
           "alarm": ["Bitte verlassen Sie das Gebäude über die gekennzeichneten Notausgänge.",
                     "Achtung: Bitte bleiben Sie in den Räumen und folgen Sie den Anweisungen des Personals."]},
    "en": {"pult": ["Ms …, please go to treatment room …", "Mr …, please go to treatment room …", "Thank you for your patience."],
           "alarm": ["Please leave the building via the marked emergency exits.",
                     "Attention: please stay in the rooms and follow the instructions of the staff."]},
}


def _vorlagen_sprache(s):
    ziel = VORLAGEN.get(s["sprache"])
    if not ziel:
        return
    for teil in ("pult", "alarm"):
        if any(s[teil]["vorlagen"] == v[teil] for k, v in VORLAGEN.items() if k != s["sprache"]):
            s[teil]["vorlagen"] = list(ziel[teil])


def pruefen(e):
    """Nimmt beliebige (z. B. aus der Verwaltung kommende) Einstellungen und liefert eine geprüfte, vollständige Fassung."""
    s = copy.deepcopy(STANDARD)
    if not isinstance(e, dict):
        raise Fehler("e_objekt")
    if "sprache" in e:
        s["sprache"] = e["sprache"] if e["sprache"] in ("de", "en", "") else ""
    s["kategorien"] = pruefe_kategorien(e.get("kategorien") or [])
    kat_ids = {k["id"] for k in s["kategorien"]}
    ha = e.get("ha", {})
    if "url" in ha:
        s["ha"]["url"] = _text(ha["url"], 200, r"https?://[\w.\-]+(:\d{1,5})?/?").rstrip("/")
    st = e.get("standort", {})
    if "breite" in st: s["standort"]["breite"] = round(_zahl(st["breite"], -90, 90), 4)
    if "laenge" in st: s["standort"]["laenge"] = round(_zahl(st["laenge"], -180, 180), 4)
    if "name" in st: s["standort"]["name"] = _text(st["name"], 120)
    # Layouts (seit 0.3). Fehlen sie, wird aus der bisherigen Anzeige (Räume, Kacheln) das Layout „Standard“ gebaut.
    if e.get("layouts"):
        ls, ids = [], set()
        for l in e["layouts"][:30]:
            try:
                l = L.pruefe_layout(l)
            except (ValueError, TypeError) as ex:
                raise Fehler("e_layout", innen=ex, name=l.get("name", "?"))
            if l["id"] in ids:
                raise Fehler("e_layout_doppelt", id=l["id"])
            ids.add(l["id"])
            ls.append(l)
        s["layouts"] = ls
    else:
        an_alt = e.get("anzeige", {})
        s["layouts"] = [L.standard(an_alt.get("raeume", []), an_alt.get("kacheln", []), an_alt.get("vorhersage", True))]
    layout_ids = {l["id"] for l in s["layouts"]}
    alt = e.get("stream", {})                 # bis 0.1: Auflösung/Bitrate global – als Vorgabe für die Fernseher
    if True:                                  # immer prüfen: Layout-Verweise müssen zu den Layouts passen
        liste, ids = [], set()
        for t in (e.get("fernseher") or [dict(STANDARD["fernseher"][0])])[:8]:
            tid = _text(t.get("id", "tv"), 12, r"[a-z][a-z0-9]{0,11}")
            if tid in ids:
                raise Fehler("e_tv_doppelt", id=tid)
            ids.add(tid)
            ton = t.get("ton", "aus")
            if ton not in ("aus", "radio", "tiere"):
                raise Fehler("e_ton")
            aufl = int(t.get("aufloesung", alt.get("aufloesung", 2160)))
            if aufl not in (1080, 2160):
                raise Fehler("e_aufloesung")
            # seit 0.29: Größe, in der Chromium die TV-Seite zeichnet (Aufnahme); die Seite bleibt 1920×1080 Punkte
            # und wird nur feiner oder gröber gerastert – 720p spart CPU, 1440p ist schärfer und braucht mehr
            aufn = int(t.get("aufnahme", alt.get("aufnahme", 1080)))
            if aufn not in AUFNAHMEN:
                raise Fehler("e_aufnahme")
            liste.append({"id": tid, "name": _text(t.get("name", tid), 40) or tid, "video": bool(t.get("video", True)),
                          "ton": ton, "radio_sender": _text(t.get("radio_sender", ""), 12, r"[a-z0-9]*"),
                          "lautstaerke": _zahl(t.get("lautstaerke", 70), 0, 100, int),
                          "kategorien_aus": [k for k in t.get("kategorien_aus", []) if k in kat_ids],
                          "aufloesung": aufl, "aufnahme": aufn, "bitrate_mbit": _zahl(t.get("bitrate_mbit", alt.get("bitrate_mbit", 16)), 2, 40, int),
                          # seit 0.18: auto = H.265 bei 4K, H.264 bei Full HD (läuft auf praktisch jedem Gerät)
                          "codec": t.get("codec", alt.get("codec")) if t.get("codec", alt.get("codec")) in ("auto", "h264", "h265") else "auto",
                          # seit 0.22: Kodierung für Fortgeschrittene (Werte siehe hardware.py)
                          "encoder": t.get("encoder") if t.get("encoder") in HW.ENCODER else "auto",
                          "preset": t.get("preset") if t.get("preset") in HW.PRESETS else "veryfast",
                          "tune": t.get("tune") if t.get("tune") in HW.TUNES else "zerolatency",
                          "bframes": _zahl(t.get("bframes", 0), 0, 4, int),
                          "nr": t.get("nr") if isinstance(t.get("nr"), int) and 0 <= t.get("nr") < 8 else None,
                          "layout": t.get("layout") if t.get("layout") in layout_ids else s["layouts"][0]["id"],
                          "zeitplan": _zeitplan(t.get("zeitplan"), layout_ids),
                          # seit 0.21: Fernseher über HA aus-/einschalten, wenn der Zeitplan „schwarz“ beginnt/endet
                          "ha_schalten": _text(t.get("ha_schalten") or "", 100, r"((media_player|switch|remote)\.[a-z0-9_]+)?"),
                          # seit 0.37: nach dem Einschalten diese Quelle wählen (nur media_player, z. B. „HDMI 2“)
                          "ha_quelle": _text(t.get("ha_quelle") or "", 60, r"[^\x00-\x1f]*"),
                          # seit 0.37: danach die TV-Seite öffnen – lg (webOS-Browser), android (ADB, Android/Google/Fire TV),
                          # eigen (beliebiger HA-Dienst, {url} und {entity} in den Daten werden ersetzt)
                          "ha_oeffnen": t.get("ha_oeffnen") if t.get("ha_oeffnen") in ("", "lg", "android", "eigen") else "",
                          "ha_dienst": _text(t.get("ha_dienst") or "", 80, r"([a-z_]+\.[a-z0-9_]+)?"),
                          "ha_daten": _ha_daten(t.get("ha_daten")),
                          # seit 0.15: Quelle des Videofensters und Layout-Karussell
                          "video_quelle": t.get("video_quelle") if t.get("video_quelle") in ("youtube", "medien", "gemischt") else "youtube",
                          # seit 0.63: YouTube auch im Stream-Modus (Server nimmt auf und gibt weiter) – Standard ja (privat);
                          # aus = im Stream nur eigene Medien, Fernseher/Player im Direktmodus zeigen YouTube weiter
                          "youtube_im_stream": bool(t.get("youtube_im_stream", True)),
                          "medien_alle": _zahl(t.get("medien_alle", 3), 1, 20, int),
                          # seit 0.74: eigene Medien im Videofenster aus einer Playlist ("" = alle fürs Videofenster markierten)
                          "medien_playlist": _text(t.get("medien_playlist") or "", 12, r"([a-z0-9]{2,12})?"),
                          "karussell": {"aktiv": bool((t.get("karussell") or {}).get("aktiv", False)),
                                        "layouts": [x for x in (t.get("karussell") or {}).get("layouts", []) if x in layout_ids][:10],
                                        "minuten": _zahl((t.get("karussell") or {}).get("minuten", 5), 1, 1440, int)}})
        # feste Nummer je Fernseher (virtueller Bildschirm :99+nr, DevTools-Port 9222+nr) – bleibt beim Umsortieren gleich
        belegt = set()
        for t in liste:
            if t["nr"] in belegt:
                t["nr"] = None
            belegt.add(t["nr"])
        for t in liste:
            if t["nr"] is None:
                t["nr"] = min(set(range(8)) - belegt)
                belegt.add(t["nr"])
        if not liste:
            raise Fehler("e_tv_fehlt")
        s["fernseher"] = liste
    ra = e.get("radio", {})
    if "sender" in ra:
        sender, ids = [], set()
        for x in ra["sender"][:200]:
            sid = _text(x.get("id", ""), 12, r"[a-z0-9]{4,12}")
            if sid in ids:
                continue
            ids.add(sid)
            url = _text(x.get("url", ""), 500, r"https?://\S+")
            sender.append({"id": sid, "name": _text(x.get("name", ""), 60) or url[:60], "url": url})
        s["radio"]["sender"] = sender
    if "region_woerter" in ra:
        s["radio"]["region_woerter"] = [_text(w, 40) for w in ra["region_woerter"] if str(w).strip()][:10]
    if "anzeigen" in ra: s["radio"]["anzeigen"] = bool(ra["anzeigen"])
    if "puffer_s" in ra: s["radio"]["puffer_s"] = _zahl(ra["puffer_s"], 0, 120, int)
    an = e.get("anzeige", {})
    if "wetter" in an: s["anzeige"]["wetter"] = _text(an["wetter"], 100, r"weather\.[a-z0-9_]+|")
    if "wetter_quelle" in an:
        s["anzeige"]["wetter_quelle"] = an["wetter_quelle"] if an["wetter_quelle"] in ("met", "ha") else "met"
    elif an.get("wetter"):
        s["anzeige"]["wetter_quelle"] = "ha"      # bis 0.6: Wetter kam immer aus HA – so lassen, bis jemand umstellt
    z = e.get("zeit", {})
    if "ntp" in z:
        s["zeit"]["ntp"] = _text(z["ntp"], 100, r"([a-zA-Z0-9-]+\.)*[a-zA-Z0-9-]+|")
    if "zeitzone" in z:
        import zoneinfo
        zz = _text(z["zeitzone"], 60)
        if zz and zz not in zoneinfo.available_timezones():
            raise Fehler("e_zeitzone", zz=repr(zz))
        s["zeit"]["zeitzone"] = zz
    if "vorhersage" in an: s["anzeige"]["vorhersage"] = bool(an["vorhersage"])
    if "raeume" in an:
        s["anzeige"]["raeume"] = [{"name": _text(r.get("name", ""), 30), "entity": _text(r.get("entity", ""), 100, ENTITY)}
                                  for r in an["raeume"][:4]]
    if "kacheln" in an:
        s["anzeige"]["kacheln"] = [{"name": _text(k.get("name", ""), 30), "entity": _text(k.get("entity", ""), 100, ENTITY),
                                    "icon": _text(k.get("icon", "mdi-information-outline"), 60, r"mdi-[a-z0-9-]+")}
                                   for k in an["kacheln"][:8]]
    v = e.get("video", {})
    sv = s["video"]
    if "aktiv" in v: sv["aktiv"] = bool(v["aktiv"])
    if "takt_min" in v: sv["takt_min"] = _zahl(v["takt_min"], 1, 30, int)
    if "nur_tag" in v: sv["nur_tag"] = bool(v["nur_tag"])
    if "min_sonnenhoehe" in v: sv["min_sonnenhoehe"] = _zahl(v["min_sonnenhoehe"], -18, 30)
    if "mindeststufe" in v:
        if v["mindeststufe"] not in STUFEN: raise Fehler("e_stufe")
        sv["mindeststufe"] = v["mindeststufe"]
    if "schlecht_s" in v: sv["schlecht_s"] = _zahl(v["schlecht_s"], 5, 170, int)
    if "strike_grenze" in v: sv["strike_grenze"] = _zahl(v["strike_grenze"], 1, 20, int)
    if "sperre_h" in v: sv["sperre_h"] = _zahl(v["sperre_h"], 0, 72)
    if "kategorien_aus" in v: sv["kategorien_aus"] = [k for k in v["kategorien_aus"] if k in kat_ids]
    # Neue Kategorien bei bestehenden Installationen aus: Einstellungen von vor 0.32 kennen nur die Tier-Kategorien.
    # Ganz neue Installation (noch kein „video“) bekommt alle eingeschaltet.
    if "video" in e:
        bekannt = v.get("kategorien_bekannt") if isinstance(v.get("kategorien_bekannt"), list) else TIER_KATEGORIEN
        sv["kategorien_aus"] += [k for k in KATEGORIEN if k not in bekannt and k not in sv["kategorien_aus"]]
    sv["kategorien_bekannt"] = list(KATEGORIEN)
    g = e.get("google") if isinstance(e.get("google"), dict) else {}
    if "schluessel" in g: s["google"]["schluessel"] = _text(g["schluessel"] or "", 80, r"([A-Za-z0-9_-]{30,80})?")
    if "kostenlos" in g: s["google"]["kostenlos"] = bool(g["kostenlos"])
    if "grenze" in g: s["google"]["grenze"] = _zahl(g["grenze"], 1, 1000, int)       # nie über dem Gratis-Kontingent
    su = e.get("suche", {})
    ss = s["suche"]
    if "aktiv" in su: ss["aktiv"] = bool(su["aktiv"])
    if "api_schluessel" in su: ss["api_schluessel"] = _text(su["api_schluessel"] or "", 80, r"([A-Za-z0-9_-]{30,80})?")
    if "uhrzeit" in su: ss["uhrzeit"] = _text(su["uhrzeit"], 5, r"([01]\d|2[0-3]):[0-5]\d")
    if "max" in su: ss["max"] = _zahl(su["max"], 0, 200, int)
    if "behalten_tage" in su: ss["behalten_tage"] = _zahl(su["behalten_tage"], 1, 365, int)
    for feld in ("begriffe", "tierwoerter", "ausschluss"):
        if feld in su:
            liste = [_text(x, 80) for x in su[feld] if str(x).strip()][:200]
            for x in liste:
                try:
                    re.compile(x)
                except re.error:
                    raise Fehler("e_suchmuster", x=repr(x))
            ss[feld] = liste
    if "orte" in su:
        orte = []
        for o in su["orte"][:100]:
            m = _text(o.get("muster", ""), 300)
            try:
                re.compile(m)
            except re.error:
                raise Fehler("e_ortsmuster", m=repr(m))
            orte.append({"muster": m, "breite": _zahl(o.get("breite"), -90, 90), "laenge": _zahl(o.get("laenge"), -180, 180)})
        ss["orte"] = orte
    if "einspieler" in e:
        liste, ids = [], set()
        for x in (e["einspieler"] or [])[:20]:
            eid = _text(x.get("id", ""), 12, r"[a-z0-9]{4,12}")
            if eid in ids:
                continue
            ids.add(eid)
            quelle = x.get("quelle", "tagesschau100")
            if quelle not in ("tagesschau100", "video", "youtube", "playlist"):   # playlist seit 0.74
                raise Fehler("e_ep_quelle")
            url = _text(x.get("url", ""), 500, r"(https?://\S+|[\w-]{11}|UC[\w-]{22})?") if quelle != "playlist" else ""
            pl = _text(x.get("playlist", ""), 12, r"([a-z0-9]{2,12})?") if quelle == "playlist" else ""
            if quelle == "playlist" and not pl:
                raise Fehler("e_ep_playlist")
            if quelle not in ("tagesschau100", "playlist") and not url:
                raise Fehler("e_ep_adresse")
            minuten = sorted({_zahl(m, 0, 59, int) for m in (x.get("minuten") or [0])})
            liste.append({"id": eid, "name": _text(x.get("name", "") or quelle, 40), "quelle": quelle, "url": url, "playlist": pl,
                          "minuten": minuten, "von": _text(x.get("von", "00:00"), 5, r"([01]\d|2[0-3]):[0-5]\d"),
                          "bis": _text(x.get("bis", "23:59"), 5, r"([01]\d|2[0-3]):[0-5]\d"), "ton": bool(x.get("ton", True)),
                          "fernseher": [str(t)[:12] for t in (x.get("fernseher") or [])][:8], "aktiv": bool(x.get("aktiv", True)),
                          # Puffer (seit 0.11): vorab = Container lädt die Ausgabe komplett herunter und spielt sie lokal ab;
                          # vorlauf = direkt vom Server, Start erst nach vorlauf_s gepufferten Sekunden; aus = direkt
                          "puffer": x.get("puffer") if x.get("puffer") in ("vorab", "vorlauf", "aus") else "vorab",
                          "vorlauf_s": _zahl(x.get("vorlauf_s", 10), 0, 60, int),
                          "vorab_mb": _zahl(x.get("vorab_mb", 0), 0, 2000, int)})      # 0 = komplett, sonst so viele MB vorab
        s["einspieler"] = liste
    up = e.get("updates", {})
    if "system" in up: s["updates"]["system"] = up["system"] if up["system"] in ("melden", "sicherheit", "auto") else "melden"
    if "signagecast" in up: s["updates"]["signagecast"] = up["signagecast"] if up["signagecast"] in ("melden", "auto") else "melden"
    for k in ("fenster_von", "fenster_bis"):
        if k in up: s["updates"][k] = _text(up[k], 5, r"([01]\d|2[0-3]):[0-5]\d")
    si = e.get("sicherung", {})
    ss_ = s["sicherung"]
    if "plan" in si: ss_["plan"] = si["plan"] if si["plan"] in ("aus", "taeglich", "woechentlich") else "aus"
    if "wochentag" in si: ss_["wochentag"] = _zahl(si["wochentag"], 0, 6, int)
    if "uhrzeit" in si: ss_["uhrzeit"] = _text(si["uhrzeit"], 5, r"([01]\d|2[0-3]):[0-5]\d")
    if "behalten" in si: ss_["behalten"] = _zahl(si["behalten"], 1, 60, int)
    if "mit_geheimnissen" in si: ss_["mit_geheimnissen"] = bool(si["mit_geheimnissen"])
    if "passwort" in si:
        ss_["passwort"] = str(si["passwort"] or "")[:200]
        if ss_["passwort"]:
            S.passwort_pruefen(ss_["passwort"])          # auch das Passwort der automatischen Sicherung muss stark sein
    if isinstance(si.get("ziel"), dict):
        z = si["ziel"]
        ss_["ziel"] = {"ort": _text(z.get("ort") or "", 12, r"([a-z0-9]{2,12})?"), "pfad": SO.rel_pfad(z.get("pfad"))}
    if ss_["mit_geheimnissen"] and ss_["plan"] != "aus" and not ss_["passwort"]:
        raise Meldung("sich_geheim_ohne_pw")
    if "assistent_fertig" in e: s["assistent_fertig"] = bool(e["assistent_fertig"])
    if "streammodus" in e: s["streammodus"] = bool(e["streammodus"])
    if isinstance(e.get("hinweise_aus"), list):
        s["hinweise_aus"] = sorted({x for x in e["hinweise_aus"] if x in HINWEISE})
    pu = e.get("pult", {})
    if isinstance(pu, dict):
        sp = s["pult"]
        if "zugaenge" in pu:
            tv_ids = {t["id"] for t in s["fernseher"]} if "fernseher" in e else None
            sp["zugaenge"] = []
            for z in (pu["zugaenge"] or [])[:20]:
                sp["zugaenge"].append({"id": _text(z.get("id", ""), 12, r"[a-z0-9]{4,12}"), "name": _text(z.get("name", ""), 40) or "Pult",
                                       "passwort": _text(z.get("passwort", ""), 200, r"(pbkdf2\$\d+\$[0-9a-f]+\$[0-9a-f]+)?"),
                                       "fernseher": [x for x in (z.get("fernseher") or []) if isinstance(x, str) and re.fullmatch(r"[a-z][a-z0-9]{0,11}", x)
                                                     and (tv_ids is None or x in tv_ids)],
                                       "alarm": bool(z.get("alarm", False)),           # darf das Notfall-Vollbild auslösen (seit 0.21)
                                       # seit 0.38: Laufschrift-Meldung senden, Layout vorübergehend umschalten, Fernseher an/aus (HA)
                                       "meldung": bool(z.get("meldung", False)), "layout": bool(z.get("layout", False)),
                                       "schalten": bool(z.get("schalten", False)),
                                       "aufruf": bool(z.get("aufruf", False))})          # seit 0.83: Aufrufsystem bedienen
        if "vorlagen" in pu: sp["vorlagen"] = [_text(v, 120) for v in (pu["vorlagen"] or [])[:20] if str(v).strip()]
        if "stimme" in pu: sp["stimme"] = pu["stimme"] if pu["stimme"] in STIMMEN else "kerstin"
        for k in ("vorlesen", "gong"):
            if k in pu: sp[k] = bool(pu[k])
        if "dauer_s" in pu: sp["dauer_s"] = _zahl(pu["dauer_s"], 10, 3600, int)
        ar = pu.get("aufruf")
        if isinstance(ar, dict):                  # seit 0.83: Aufrufsystem (ohne Namen von Personen)
            sa = sp["aufruf"]
            if "an" in ar: sa["an"] = bool(ar["an"])
            if "anzeige" in ar: sa["anzeige"] = ar["anzeige"] if ar["anzeige"] in ("nummer", "nachname", "voll") else "nummer"
            for k in ("gong", "vorlesen"):
                if k in ar: sa[k] = bool(ar[k])
            if "vollbild_s" in ar: sa["vollbild_s"] = _zahl(ar["vollbild_s"], 0, 30, int)
            if "ziele" in ar:
                tv_ids = {t["id"] for t in s["fernseher"]}
                ziele, ids = [], set()
                for z in (ar["ziele"] or [])[:30]:
                    if not isinstance(z, dict):
                        continue
                    zid = _text(z.get("id", ""), 12, r"[a-z0-9]{4,12}")
                    name = _text(z.get("name", ""), 40)
                    if not zid or not name or zid in ids:
                        continue
                    ids.add(zid)
                    ziele.append({"id": zid, "name": name,
                                  "fernseher": [x for x in (z.get("fernseher") or []) if isinstance(x, str) and x in tv_ids][:8],
                                  "gruppen": [x for x in (z.get("gruppen") or []) if isinstance(x, str) and re.fullmatch(r"[0-9a-f]{8}", x)][:8]})
                sa["ziele"] = ziele
    al = e.get("alarm", {})
    if isinstance(al, dict):
        if "vorlagen" in al: s["alarm"]["vorlagen"] = [_text(v, 200) for v in (al["vorlagen"] or [])[:10] if str(v).strip()]
        if "ton" in al: s["alarm"]["ton"] = bool(al["ton"])
    wg = e.get("wiedergabe")
    if isinstance(wg, dict):                      # seit 0.84
        if "an" in wg: s["wiedergabe"]["an"] = bool(wg["an"])
        if "tage" in wg: s["wiedergabe"]["tage"] = _zahl(wg["tage"], 1, 3650, int)
    wh = e.get("webhook", {})
    if "aktiv" in wh: s["webhook"]["aktiv"] = bool(wh["aktiv"])
    if "token" in wh: s["webhook"]["token"] = _text(wh.get("token") or "", 64, r"[A-Za-z0-9_-]*")
    vs = e.get("verschluesselung")
    if isinstance(vs, dict) and "nur_https" in vs: s["verschluesselung"]["nur_https"] = bool(vs["nur_https"])
    be, sb = e.get("benachrichtigung", {}), s["benachrichtigung"]
    if isinstance(be, dict):
        tg = be.get("telegram", {})
        if "aktiv" in tg: sb["telegram"]["aktiv"] = bool(tg["aktiv"])
        if "token" in tg: sb["telegram"]["token"] = _text(tg["token"] or "", 100, r"(\d{5,15}:[A-Za-z0-9_-]{20,80})?")
        if "chat_id" in tg: sb["telegram"]["chat_id"] = _text(tg["chat_id"] or "", 40, r"(-?\d{1,20}|@[A-Za-z0-9_]{4,32})?")
        em = be.get("email", {})
        if "aktiv" in em: sb["email"]["aktiv"] = bool(em["aktiv"])
        if "server" in em: sb["email"]["server"] = _text(em["server"] or "", 200, r"[\w.\-]*")
        if "port" in em: sb["email"]["port"] = _zahl(em["port"], 1, 65535, int)
        if "sicherheit" in em: sb["email"]["sicherheit"] = em["sicherheit"] if em["sicherheit"] in ("starttls", "ssl", "keine") else "starttls"
        if "benutzer" in em: sb["email"]["benutzer"] = _text(em["benutzer"] or "", 200)
        if "passwort" in em: sb["email"]["passwort"] = _text(em["passwort"] or "", 200)
        for k in ("absender", "empfaenger"):
            if k in em: sb["email"][k] = _text(em[k] or "", 300, r"([^@\s,]+@[^@\s,]+)?(\s*,\s*[^@\s,]+@[^@\s,]+)*")
        hb = be.get("ha", {})
        if "aktiv" in hb: sb["ha"]["aktiv"] = bool(hb["aktiv"])
        if "dienst" in hb: sb["ha"]["dienst"] = _text(hb["dienst"] or "notify.notify", 100, r"notify\.[a-z0-9_]+")
        for k, w in (be.get("ereignisse") or {}).items():
            if k in sb["ereignisse"]: sb["ereignisse"][k] = bool(w)
    if "medien" in e:
        aus_m, ids_m = [], set()
        for m in (e.get("medien") or [])[:300]:
            mid = _text(m.get("id", ""), 12, r"[a-z0-9]{4,12}")
            if mid in ids_m:
                continue
            ids_m.add(mid)
            if m.get("art") not in ("bild", "video"):
                raise Fehler("e_medium_art")
            aus_m.append({"id": mid, "name": _text(m.get("name", "") or mid, 60), "art": m["art"],
                          "datei": _text(m.get("datei", ""), 40, r"[0-9a-f]{16}\.(jpg|png|mp4|webm)"),
                          "dauer_s": _zahl(m.get("dauer_s", 15), 1, 7200), "aktiv": bool(m.get("aktiv", True))})
        s["medien"] = aus_m
    s["mediathek"] = MT.pruefen(e.get("mediathek") or {}, s["mediathek"])
    ga = e.get("galerie") or {}
    if "grenze_gb" in ga:
        s["galerie"]["grenze_gb"] = _zahl(ga["grenze_gb"], 1, 2000, int)
    if "ordner" in ga:
        aus_g, ids_g = [], set()
        for o in (ga.get("ordner") or [])[:50]:
            oid = _text(o.get("id", ""), 12, r"[a-z0-9]{2,12}")
            if oid in ids_g:
                continue
            ids_g.add(oid)
            eintrag = {"id": oid, "name": _text(str(o.get("name", "") or oid)[:40], 40) or oid}
            eintrag.update(PLY.ordner_pruefen(o))   # seit 0.73: Playlist – Art (fest/auto), Schlagwort, Reihenfolge, Dauer
            q = o.get("quelle")                     # seit 0.48: mit einem Ordner eines Speicherorts verknüpft
            if isinstance(q, dict) and q.get("ort"):
                eintrag["quelle"] = {"ort": _text(q["ort"], 12, r"[a-z0-9]{2,12}"), "pfad": SO.rel_pfad(q.get("pfad")),
                                     "loeschen": bool(q.get("loeschen", True)), "unterordner": bool(q.get("unterordner", False)),
                                     "intervall_min": _zahl(q.get("intervall_min", 15), 5, 1440, int)}
            aus_g.append(eintrag)
        s["galerie"]["ordner"] = aus_g
    if "quellen" in e:
        try:
            s["quellen"] = Q.pruefen(e["quellen"])
        except Q.Fehler:
            raise                                  # Meldung mit Kennung (Verwaltung übersetzt sie)
    sr = e.get("stream", {})
    if "abschalten_s" in sr: s["stream"]["abschalten_s"] = _zahl(sr["abschalten_s"], 10, 3600, int)
    _vorlagen_sprache(s)
    # Seit 0.31.1 gibt es keinen Schalter „Live-Videos zeigen“ für alle mehr, nur noch je Fernseher. War er aus (oder
    # schaltet ihn jemand über die API aus), gilt das für jeden Fernseher.
    if not s["video"]["aktiv"]:
        for t in s["fernseher"]:
            t["video"] = False
        s["video"]["aktiv"] = True
    return s


def zusammenfuehren(alt, neu):
    """Teiländerung (z. B. nur {"video": {"takt_min": 4}}) in die bestehenden Einstellungen einarbeiten; Listen werden ersetzt."""
    erg = copy.deepcopy(alt)
    for k, w in (neu or {}).items():
        if isinstance(w, dict) and isinstance(erg.get(k), dict):
            erg[k] = zusammenfuehren(erg[k], w)
        else:
            erg[k] = w
    return erg


def _aus_db(d):
    """Seit 0.79: Mediathek-Katalog (mediathek.dateien) und Playlists (galerie.ordner) stehen in der Datenbank, sobald
    die JSON-Dateien übernommen sind – hier wieder an ihren Platz, die Form der Einstellungen bleibt dieselbe."""
    if isinstance(d, dict) and DB.aktiv():
        dateien, ordner = DB.einstellungen_lesen()
        d = dict(d, mediathek=dict(d.get("mediathek") or {}, dateien=dateien), galerie=dict(d.get("galerie") or {}, ordner=ordner))
    return d


def laden():
    try:
        with open(PFAD) as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("assistent_fertig", True)
        return pruefen(_aus_db(d))
    except (FileNotFoundError, Fehler):
        return pruefen(_aus_db(copy.deepcopy(STANDARD)))   # baut u. a. das Layout „Standard“ – sonst fehlt der TV-Seite ein Layout


def ohne_db_teile(e):
    """Die Einstellungen ohne die Teile, die in der Datenbank stehen (so steht es in einstellungen.json)."""
    return dict(e, mediathek=dict(e["mediathek"], dateien={}), galerie=dict(e["galerie"], ordner=[]))


def speichern(e):
    e = pruefen(e)
    if DB.aktiv():          # erst die Datenbank, dann die Datei: bricht es dazwischen ab, liest laden() die Datenbank
        DB.einstellungen_schreiben(e["mediathek"]["dateien"], e["galerie"]["ordner"])
    # Die Datei bleibt vollständig (seit 0.81): maßgeblich ist die Datenbank, aber ein „Zurück“ auf 0.78 (kennt keine
    # Datenbank) braucht Playlists und Mediathek hier – sonst räumt es die Bilder der Playlists weg.
    JD.schreiben(PFAD, e, 0o600, ensure_ascii=False, indent=1)
    return e
