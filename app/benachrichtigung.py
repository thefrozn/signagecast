# Benachrichtigungen (seit 0.16): Ereignisse (Fernseher-Ausfall, Update-/Sicherungsfehler, Home Assistant getrennt)
# über Telegram, E-Mail (SMTP) und Home Assistant melden. Jedes Ereignis nur einmal, Entwarnung wenn es vorbei ist.
import json, re, smtplib, ssl, threading, time, urllib.error, urllib.request
from email.message import EmailMessage

GEHEIM = (("telegram", "token"), ("email", "passwort"))

# Betreff und Text je Ereignis in der Sprache der Verwaltung (seit 0.19.3; vorher nur Deutsch)
TEXTE = {
    "de": {
        "ausfall": ("SignageCast: Ausfall „{tv}“", "Die Wiedergabe für den Kanal „{tv}“ ist ausgefallen (Render-Kette unvollständig)."),
        "ausfall_vorbei": ("SignageCast: „{tv}“ läuft wieder", "Die Wiedergabe für den Kanal „{tv}“ läuft wieder."),
        "update": ("SignageCast: Update fehlgeschlagen", "{aktion}: {meldung} ({zeit})"),
        "sicherung": ("SignageCast: Sicherung fehlgeschlagen", "Die automatische Sicherung um {zeit} ist fehlgeschlagen: {fehler}"),
        "doppelt": ("SignageCast: „{tv}“ ruckelt", "Die Aufnahme für „{tv}“ verdoppelt seit 3 Minuten viele Bilder. "
                    "Abhilfe: Einstellungen → System → Zustand → „Ton und Stream neu starten“."),
        "doppelt_vorbei": ("SignageCast: „{tv}“ läuft wieder flüssig", "Die Aufnahme für „{tv}“ läuft wieder ohne doppelte Bilder."),
        "leistung": ("SignageCast: „{tv}“ ruckelt", "Die TV-Seite für „{tv}“ erreicht seit 5 Minuten nur {fps} Bilder/s (Ziel 25). "
                     "Leistungstest in der Verwaltung: Einstellungen → System → Zustand."),
        "leistung_vorbei": ("SignageCast: „{tv}“ läuft wieder flüssig", "Die TV-Seite für „{tv}“ erreicht wieder genug Bilder/s."),
        "ha": ("SignageCast: Home Assistant nicht erreichbar", "Seit {seit}: {grund}"),
        "ha_vorbei": ("SignageCast: Home Assistant wieder verbunden", "Die Verbindung zu Home Assistant steht wieder."),
        "test": ("SignageCast: Test", "Testnachricht von SignageCast {version} ({host})."),
        "player_aus": ("SignageCast: Gerät „{name}“ meldet sich nicht", "Das Gerät „{name}“ hat sich seit 5 Minuten "
                       "nicht gemeldet (Strom, Netz oder WLAN?)."),
        "player_wieder": ("SignageCast: Gerät „{name}“ wieder da", "Das Gerät „{name}“ meldet sich wieder."),
        "internet": ("SignageCast: Internet nicht erreichbar", "Seit {seit} ist das Internet nicht erreichbar. Die Kanäle zeigen "
                     "eigene Medien bzw. ein Ersatzbild statt der Live-Kameras."),
        "internet_vorbei": ("SignageCast: Internet wieder erreichbar", "Das Internet war von {seit} bis {bis} nicht erreichbar. "
                            "Die Live-Kameras laufen wieder."),
        "bild_schwarz": ("SignageCast: „{tv}“ zeigt nur Schwarz", "Der Kanal „{tv}“ zeigt seit einigen Minuten ein schwarzes Bild, "
                         "obwohl die Wiedergabe läuft. Neu laden und Neustart haben nicht geholfen – bitte in der Verwaltung prüfen."),
        "bild_steht": ("SignageCast: Bild von „{tv}“ steht", "Das Bild von „{tv}“ ändert sich seit einigen Minuten nicht, obwohl die Uhr "
                       "laufen müsste. Neu laden und Neustart haben nicht geholfen – bitte in der Verwaltung prüfen."),
        "bild_vorbei": ("SignageCast: „{tv}“ zeigt wieder ein Bild", "Der Kanal „{tv}“ zeigt wieder ein normales Bild."),
        "speicher_gelb": ("SignageCast: Speicher wird knapp", "Nur noch {frei} GB frei (Reserve {reserve} GB). Uploads gehen noch – "
                          "bitte unter Einstellungen → System → Zustand aufräumen (Galerie, Medien, Sicherungen)."),
        "speicher_rot": ("SignageCast: Speicher voll – Uploads gesperrt", "Nur noch {frei} GB frei, die Reserve von {reserve} GB ist "
                         "erreicht. Alles läuft weiter, aber Uploads sind gesperrt, bis unter Einstellungen → System → Zustand Platz frei ist."),
        "speicher_vorbei": ("SignageCast: Speicher wieder in Ordnung", "Wieder {frei} GB frei."),
        "pi_strom": ("SignageCast: Raspberry Pi meldet {was}", "Der Pi meldet gerade: {was}. Die Anzeige kann ruckeln oder der Pi "
                     "neu starten. Abhilfe: offizielles Netzteil (Pi 4: 5,1 V 3 A, Pi 5: 5,1 V 5 A), Kühlung, Lüftung."),
        "pi_strom_vorbei": ("SignageCast: Raspberry Pi wieder in Ordnung", "Der Pi meldet keine Unterspannung und keine Drosselung mehr."),
    },
    "en": {
        "ausfall": ("SignageCast: “{tv}” failed", "Playback for the channel “{tv}” has failed (render chain incomplete)."),
        "ausfall_vorbei": ("SignageCast: “{tv}” is running again", "Playback for the channel “{tv}” is running again."),
        "update": ("SignageCast: update failed", "{aktion}: {meldung} ({zeit})"),
        "sicherung": ("SignageCast: backup failed", "The automatic backup at {zeit} failed: {fehler}"),
        "doppelt": ("SignageCast: “{tv}” is stuttering", "The capture for “{tv}” has been duplicating many frames for 3 minutes. "
                    "Remedy: Settings → System → Health → “Restart sound and stream”."),
        "doppelt_vorbei": ("SignageCast: “{tv}” is smooth again", "The capture for “{tv}” runs without duplicate frames again."),
        "leistung": ("SignageCast: “{tv}” is stuttering", "The TV page for “{tv}” has only reached {fps} frames/s for 5 minutes (target 25). "
                     "Performance test in the admin: Settings → System → Health."),
        "leistung_vorbei": ("SignageCast: “{tv}” is smooth again", "The TV page for “{tv}” reaches enough frames/s again."),
        "ha": ("SignageCast: Home Assistant not reachable", "Since {seit}: {grund}"),
        "ha_vorbei": ("SignageCast: Home Assistant connected again", "The connection to Home Assistant is back."),
        "test": ("SignageCast: test", "Test message from SignageCast {version} ({host})."),
        "player_aus": ("SignageCast: device “{name}” not responding", "The device “{name}” has not reported for "
                       "5 minutes (power, network or Wi-Fi?)."),
        "player_wieder": ("SignageCast: device “{name}” is back", "The device “{name}” reports again."),
        "internet": ("SignageCast: internet not reachable", "The internet has not been reachable since {seit}. The channels show own media "
                     "or a fallback picture instead of the live cams."),
        "internet_vorbei": ("SignageCast: internet reachable again", "The internet was not reachable from {seit} to {bis}. "
                            "The live cams are running again."),
        "bild_schwarz": ("SignageCast: “{tv}” shows only black", "The channel “{tv}” has shown a black picture for several minutes although "
                         "playback is running. Reloading and restarting did not help – please check the admin."),
        "bild_steht": ("SignageCast: picture of “{tv}” is frozen", "The picture of “{tv}” has not changed for several minutes although "
                       "the clock should run. Reloading and restarting did not help – please check the admin."),
        "bild_vorbei": ("SignageCast: “{tv}” shows a picture again", "The channel “{tv}” shows a normal picture again."),
        "speicher_gelb": ("SignageCast: storage is getting low", "Only {frei} GB free (reserve {reserve} GB). Uploads still work – "
                          "please clean up under Settings → System → Health (gallery, media, backups)."),
        "speicher_rot": ("SignageCast: storage full – uploads blocked", "Only {frei} GB free, the reserve of {reserve} GB is reached. "
                         "Everything keeps running, but uploads are blocked until space is freed under Settings → System → Health."),
        "speicher_vorbei": ("SignageCast: storage OK again", "{frei} GB free again."),
        "pi_strom": ("SignageCast: Raspberry Pi reports {was}", "The Pi currently reports: {was}. The display may stutter or the Pi "
                     "may restart. Remedy: official power supply (Pi 4: 5.1 V 3 A, Pi 5: 5.1 V 5 A), cooling, ventilation."),
        "pi_strom_vorbei": ("SignageCast: Raspberry Pi OK again", "The Pi no longer reports under-voltage or throttling."),
    },
}
# Zustände aus kompakt.drosselung() (seit 0.86) – für Betreff und Text
DROSSEL = {"de": {"unterspannung": "Unterspannung", "takt_begrenzt": "Takt begrenzt", "gedrosselt": "Drosselung",
                  "temperaturgrenze": "Temperaturgrenze erreicht"},
           "en": {"unterspannung": "under-voltage", "takt_begrenzt": "frequency capped", "gedrosselt": "throttling",
                  "temperaturgrenze": "temperature limit reached"}}


def texte_drossel(sprache, namen):
    t = DROSSEL["en" if sprache == "en" else "de"]
    return [t.get(n, n) for n in namen]


# Gründe aus ha.py (HAFehler.code) – auf Deutsch steht der Text von ha.py
HA_GRUND_EN = {"nicht_erreichbar": "HA not reachable", "kein_trusted": "HA offers no login via trusted networks for this address",
               "kein_benutzer": "trusted_networks: no user assigned to this IP", "abgelehnt": "login rejected",
               "http": "HA answered with an error"}


def texte(sprache, kennung, **p):
    """(betreff, text) für ein Ereignis; unbekannte Sprache -> Englisch."""
    betreff, text = TEXTE.get(sprache, TEXTE["en"])[kennung]
    return betreff.format(**p), text.format(**p)


def telegram(k, betreff, text):
    roh = json.dumps({"chat_id": k["chat_id"], "text": f"{betreff}\n{text}", "disable_web_page_preview": True}).encode()
    r = urllib.request.Request(f"https://api.telegram.org/bot{k['token']}/sendMessage", data=roh,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as a:
            json.load(a)
    except urllib.error.HTTPError as f:            # Text von Telegram statt URL (die den Token enthält)
        try:
            raise RuntimeError(json.load(f).get("description") or f"HTTP {f.code}") from None
        except ValueError:
            raise RuntimeError(f"HTTP {f.code}") from None
    except urllib.error.URLError as f:
        raise RuntimeError(f"Telegram nicht erreichbar: {f.reason}") from None


def telegram_testen(token, chat_id, betreff, text):
    """Seit 0.88 (UI-Regel Punkt 20): Bot und Chat zeigen, dann die Testnachricht schicken. -> {"bot", "chat"} oder
    TelegramFehler mit Kennung (tg_token, tg_chat, tg_blockiert, tg_netz, tg_fehler)."""
    def rufen(methode, daten=None):
        r = urllib.request.Request(f"https://api.telegram.org/bot{token}/{methode}",
                                   data=None if daten is None else json.dumps(daten).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=20) as a:
                return json.load(a).get("result") or {}
        except urllib.error.HTTPError as f:       # nie die URL weitergeben (sie enthält den Token)
            try:
                beschr = str(json.load(f).get("description") or "")
            except ValueError:
                beschr = ""
            if f.code in (401, 404):
                raise TelegramFehler("tg_token") from None
            if "chat not found" in beschr.lower():
                raise TelegramFehler("tg_chat") from None
            if f.code == 403:
                raise TelegramFehler("tg_blockiert") from None
            raise TelegramFehler("tg_fehler", beschr[:120] or f"HTTP {f.code}") from None
        except (urllib.error.URLError, OSError) as f:
            raise TelegramFehler("tg_netz", str(getattr(f, "reason", f))[:120]) from None
    if not re.fullmatch(r"\d{5,12}:[A-Za-z0-9_-]{30,50}", token or ""):
        raise TelegramFehler("tg_token")
    me = rufen("getMe")
    chat = rufen("getChat", {"chat_id": chat_id})
    rufen("sendMessage", {"chat_id": chat_id, "text": f"{betreff}\n{text}", "disable_web_page_preview": True})
    name = chat.get("title") or " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x) or chat.get("username") or str(chat_id)
    return {"bot": "@" + str(me.get("username") or ""), "bot_name": str(me.get("first_name") or ""), "chat": name[:80],
            "chat_art": chat.get("type") or ""}


class TelegramFehler(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def email(k, betreff, text):
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = betreff, k["absender"] or k["benutzer"], k["empfaenger"]
    m.set_content(text)
    kontext = ssl.create_default_context()
    if k["sicherheit"] == "ssl":
        s = smtplib.SMTP_SSL(k["server"], k["port"], timeout=30, context=kontext)
    else:
        s = smtplib.SMTP(k["server"], k["port"], timeout=30)
    with s:
        if k["sicherheit"] == "starttls":
            s.starttls(context=kontext)
        if k["benutzer"]:
            s.login(k["benutzer"], k["passwort"])
        s.send_message(m)


def senden(b, ha_post, betreff, text, nur=None):
    """An alle aktiven Kanäle (oder nur einen) senden -> {kanal: None | Fehlertext}."""
    ergebnis = {}
    for kanal in ("telegram", "email", "ha"):
        k = b[kanal]
        if nur and kanal != nur or not nur and not k["aktiv"]:
            continue
        try:
            if kanal == "telegram":
                telegram(k, betreff, text)
            elif kanal == "email":
                email(k, betreff, text)
            else:
                ha_post("/api/services/notify/" + k["dienst"].split(".", 1)[1], {"title": betreff, "message": text})
            ergebnis[kanal] = None
        except Exception as f:
            ergebnis[kanal] = str(f)[:300] or type(f).__name__
    return ergebnis


class Melder:
    """melden(schluessel, art, kennung, **werte) / vorbei(schluessel, kennung, **werte): jedes Ereignis nur einmal senden.
    Betreff und Text kommen aus TEXTE in der Sprache der Einstellungen."""

    def __init__(self, einst, ha_post):
        self.einst, self.ha_post = einst, ha_post
        self.offen = {}                             # schluessel -> Zeitpunkt der Meldung
        self.letzte = []                            # [{zeit, betreff, ergebnis}] für die Verwaltung

    def _los(self, betreff, text):
        def senden_():
            e = senden(self.einst()["benachrichtigung"], self.ha_post, betreff, text)
            self.letzte = ([{"zeit": time.strftime("%Y-%m-%d %H:%M"), "betreff": betreff, "ergebnis": e}] + self.letzte)[:10]
        threading.Thread(target=senden_, daemon=True).start()

    def sprache(self):
        return self.einst()["sprache"] or "en"

    def melden(self, schluessel, art, kennung, **p):
        if schluessel in self.offen or not self.einst()["benachrichtigung"]["ereignisse"].get(art):
            return
        self.offen[schluessel] = time.time()
        self._los(*texte(self.sprache(), kennung, **p))

    def vorbei(self, schluessel, kennung, **p):
        if self.offen.pop(schluessel, None) is not None:
            self._los(*texte(self.sprache(), kennung, **p))
