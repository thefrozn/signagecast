# SignageCast – Rollen der Zugänge an der eigenen Verwaltung (Port 19090, seit 0.77).
#   verwalten  alles (wie bis 0.76 jeder Zugang)
#   inhalte    Kanäle, Layouts, Playlists, Mediathek/Galerie, Einspieler, Datenquellen, Radio, Live-Videos, Durchsage,
#              Meldung, Notfall; Fernseher ein/aus und Seite neu laden – keine Einstellungen, Zugänge, Geräte, Sicherung
#   lesen      alles ansehen (auch die Live-Vorschau), nichts ändern – nur das eigene Passwort
# Geprüft wird in der eigenen Verwaltung (verwaltung.py), bevor sie eine Anfrage an den Datendienst weiterreicht – sie
# kennt das Konto aus der Sitzung. Der Datendienst selbst (127.0.0.1:8080) bleibt nur lokal erreichbar; Cockpit (Anmeldung
# mit dem Systemkonto) ist der Rettungsweg und darf alles. Grundsatz: Was hier nicht ausdrücklich erlaubt ist, darf nur
# „verwalten“ – ein neuer Weg landet so nie aus Versehen bei einer schwächeren Rolle.
import json, re

ROLLEN = ("verwalten", "inhalte", "lesen")
STANDARD = "verwalten"                      # Konten ohne Rolle (angelegt bis 0.76) – für sie ändert sich nichts

# Schreibende Wege (POST) für „inhalte“ – vollständige Muster
INHALTE = [re.compile(m) for m in (
    r"/api/aktion/(ton-neu|seite-neu-laden|kette-neu-starten)",
    r"/api/fernseher/(schalten|nach-einschalten)",
    r"/api/(alarm|meldung|durchsage|layout-vorrang)",
    r"/api/webseite/pruefen", r"/api/vorschau/entwurf", r"/api/layouts/(pruefen|wiederherstellen)",
    r"/api/kategorien/loeschen", r"/api/streams", r"/api/streams/([\w-]{11}|UC[\w-]{22})(/[a-z-]+)?",
    r"/api/abgelehnt/([\w-]{11}|UC[\w-]{22})/freigeben", r"/api/suche/starten", r"/api/liste/neu",
    r"/api/galerie/(eintrag|ordner|loeschen|ordnen|umbenennen|abgleichen)", r"/api/medien/(teil|loeschen)",
    r"/api/mediathek/(datei|loeschen|zur-galerie|umwandlung-verwerfen)", r"/api/bilder",
    r"/api/speicherorte/(lesen|holen)",
    r"/api/quellen/(datei|curl|test|jetzt)", r"/api/csv/analysieren",
    r"/api/radio/(sender|playlist)", r"/api/radio/sender/[a-z0-9]{4,12}(/entfernen)?",
    r"/api/einspieler/[a-z0-9]{4,12}/jetzt",
)]
# Bereiche von POST /api/einstellungen, die „inhalte“ ändern darf (alle übrigen nur „verwalten“)
INHALTE_BEREICHE = {"fernseher", "layouts", "einspieler", "quellen", "kategorien", "galerie", "mediathek", "medien", "radio",
                    "hinweise_aus", "sprache"}
# Befehle an Geräte, die „inhalte“ schicken darf: Bildschirm ein/aus, Bildschirmfoto
INHALTE_BEFEHLE = {"cec_an", "cec_aus", "bild"}
BEFEHL = re.compile(r"/api/player/[0-9a-f]{8}/befehl")
# Für alle Rollen: Datei zum Herunterladen ablegen (Export) – sie geht nur an den, der sie ablegt
ALLE_POST = {"/api/ablage"}
# Lesende Wege, die nur „verwalten“ bekommt: Dateien mit Geheimnissen oder Zugriff auf ein Gerät
NUR_VERWALTEN_GET = [re.compile(m) for m in (
    r"/api/sicherung/datei", r"/api/ki/datei", r"/api/player/image", r"/api/player/[0-9a-f]{8}/terminal/.*",
)]


def gueltig(rolle):
    return rolle in ROLLEN


def erlaubt(rolle, methode, pfad, koerper=b""):
    """Darf ein Zugang mit dieser Rolle die Anfrage stellen? pfad ohne /dienst und ohne ?…; koerper roh (nur POST)."""
    if rolle == "verwalten":
        return True
    if rolle not in ROLLEN:
        return False
    if methode in ("GET", "HEAD"):
        return not any(m.fullmatch(pfad) for m in NUR_VERWALTEN_GET)
    if methode != "POST":
        return False
    if pfad in ALLE_POST:
        return True
    if rolle != "inhalte":
        return False
    if pfad == "/api/einstellungen":
        d = _json(koerper)
        return isinstance(d, dict) and bool(d) and set(d) <= INHALTE_BEREICHE
    if BEFEHL.fullmatch(pfad):
        d = _json(koerper)
        return isinstance(d, dict) and d.get("art") in INHALTE_BEFEHLE
    return any(m.fullmatch(pfad) for m in INHALTE)


def _json(roh):
    try:
        return json.loads(roh or b"{}")
    except (ValueError, UnicodeDecodeError):
        return None
