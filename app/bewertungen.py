# SignageCast – Google-Bewertungen über die offizielle Places API (New) (seit 0.89, Sprint 5 Teil C).
# Nur die offizielle Schnittstelle (places.googleapis.com), nie Seiten von Google Maps auslesen.
# Google-Bedingungen (geprüft 2026-12-05, ToS 3.2.3 und Service Specific Terms): dauerhaft speichern darf man nur die
# Place ID. Deshalb holt der Datendienst Bewertungen nur, solange ein Bildschirm den Baustein zeigt, hält sie nur im
# Arbeitsspeicher (quellen.Quellen) und schreibt sie nirgends auf Platte; dauerhaft stehen nur Place ID und die
# Freigabe je Bewertungs-Kennung in den Einstellungen. Den Schlüssel gibt keine Schnittstelle zurück (nur „gesetzt“).
# Kosten (Preisseite 2026-12): Place Details mit „reviews“ = SKU „Place Details Enterprise + Atmosphere“, 1.000 Abrufe
# im Monat frei, danach 25 $ je 1.000; Ortssuche mit Name und Adresse = „Text Search Pro“, 5.000 frei.
# Nur Python-Standardbibliothek.
import datetime, json, os, re, threading, urllib.error, urllib.parse, urllib.request, zoneinfo
import jsondatei as JD
from meldung import Meldung

BASIS = "https://places.googleapis.com/v1"
# Nur für den Release-Test (nachgebautes Google auf derselben Maschine): SC_GOOGLE_TEST=http://127.0.0.1:<port> in der
# Umgebung des Dienstes (setzt nur root, z. B. per systemd-Drop-in). Andere Werte gelten nicht – nie ein fremder Rechner.
if re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", os.environ.get("SC_GOOGLE_TEST", "")):
    BASIS = os.environ["SC_GOOGLE_TEST"] + "/v1"
SCHLUESSEL = re.compile(r"[A-Za-z0-9_-]{30,80}")
PLACE_ID = re.compile(r"[A-Za-z0-9_-]{10,300}")
BEWERTUNG_ID = re.compile(r"[A-Za-z0-9_-]{4,200}")
FELDER_DETAILS = "id,displayName,rating,userRatingCount,googleMapsUri,reviews"
FELDER_SUCHE = "places.id,places.displayName,places.formattedAddress"
FREI_JE_MONAT, PREIS_JE_1000 = 1000, 25           # SKU Place Details Enterprise + Atmosphere
TESTORT = {"de": "Kölner Dom", "en": "Tower of London"}     # „Testen“ ohne eigene Google-Quelle
FREI_SUCHE = 5000                                 # SKU Text Search Pro: 5.000 im Monat frei
# „Kostenlos bleiben“ (seit 0.89, Nutzerwunsch): SignageCast zählt seine Abrufe je Monat – Google rechnet nach
# pazifischer Zeit – und fragt nach Erreichen der Grenze bis zum nächsten Monat nicht mehr. Der Zähler (nur Zahlen, nie
# Inhalte) liegt in ZAEHLER (setzt kern.py), damit er einen Neustart übersteht.
ZAEHLER = None
GOOGLE_ZEIT = zoneinfo.ZoneInfo("America/Los_Angeles")
_zaehler_sperre = threading.Lock()
MAX_ANTWORT = 1_000_000
UA = "SignageCast (+https://github.com/thefrozn/signagecast)"
# Grund aus der Fehlerantwort (google.rpc.ErrorInfo „reason“ bzw. Status) -> Kennung in meldung.py
FEHLER = {"API_KEY_INVALID": "g_ungueltig", "SERVICE_DISABLED": "g_nicht_aktiviert", "API_KEY_SERVICE_BLOCKED": "g_gesperrt",
          "API_KEY_HTTP_REFERRER_BLOCKED": "g_gesperrt", "API_KEY_IP_ADDRESS_BLOCKED": "g_gesperrt", "API_KEY_ANDROID_APP_BLOCKED": "g_gesperrt",
          "API_KEY_IOS_APP_BLOCKED": "g_gesperrt", "BILLING_DISABLED": "g_abrechnung", "RATE_LIMIT_EXCEEDED": "g_kontingent",
          "RESOURCE_EXHAUSTED": "g_kontingent", "NOT_FOUND": "g_ort_weg"}
SCHLUESSEL_FEHLER = {"g_ungueltig", "g_nicht_aktiviert", "g_gesperrt", "g_abrechnung", "g_ohne_schluessel", "g_format",
                     "g_frei_aufgebraucht"}


class Fehler(Meldung):
    """Fehler der Places API, konkret benannt (UI-Regel Punkt 20)."""


def abrufe_im_monat(intervall_s):
    """Höchstens so viele Abrufe im Monat je Ort, wenn ein Bildschirm ihn ununterbrochen zeigt (31 Tage)."""
    return -(-31 * 86400 // max(60, int(intervall_s)))


def monat(jetzt=None):
    return (jetzt or datetime.datetime.now(GOOGLE_ZEIT)).strftime("%Y-%m")


def naechster_monat(jetzt=None):
    """Erster Tag des nächsten Google-Monats (Datum, pazifische Zeit) – ab dann ist das Gratis-Kontingent wieder da."""
    t = jetzt or datetime.datetime.now(GOOGLE_ZEIT)
    return (t.replace(day=1) + datetime.timedelta(days=32)).replace(day=1).date().isoformat()


def stand(jetzt=None):
    """Abrufe in diesem Google-Monat: {"monat", "details", "suche"}."""
    try:
        d = json.load(open(ZAEHLER)) if ZAEHLER else {}
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict) or d.get("monat") != monat(jetzt):
        d = {"monat": monat(jetzt), "details": 0, "suche": 0}
    return {"monat": d["monat"], "details": int(d.get("details") or 0), "suche": int(d.get("suche") or 0)}


def _zaehlen(art, grenze):
    """Vor jedem Abruf: Grenze prüfen (None = ohne Grenze) und mitzählen – auch wenn Google danach ablehnt (vorsichtig)."""
    with _zaehler_sperre:
        st = stand()
        if grenze is not None and st[art] >= grenze:
            raise Fehler("g_frei_aufgebraucht", n=grenze, bis=naechster_monat())
        st[art] += 1
        if ZAEHLER:
            try:
                JD.schreiben(ZAEHLER, st)
            except OSError:
                pass


def grenzen(g):
    """Aus den Einstellungen „google“: (Grenze Place Details, Grenze Suche) – beide None ohne „kostenlos bleiben“."""
    if not (g or {}).get("kostenlos", True):
        return None, None
    return int((g or {}).get("grenze") or FREI_JE_MONAT), FREI_SUCHE


def _grund(roh, status):
    try:
        f = json.loads(roh or b"{}").get("error") or {}
    except ValueError:
        f = {}
    for d in f.get("details") or []:
        if isinstance(d, dict) and d.get("reason") in FEHLER:
            return d["reason"]
    text = str(f.get("message") or "")
    if "API key not valid" in text or "API_KEY_INVALID" in text:
        return "API_KEY_INVALID"
    if "billing" in text.lower():
        return "BILLING_DISABLED"
    if "has not been used" in text or "is disabled" in text:
        return "SERVICE_DISABLED"
    if f.get("status") in FEHLER:
        return f["status"]
    return {429: "RESOURCE_EXHAUSTED", 404: "NOT_FOUND"}.get(status, "")


def _anfrage(schluessel, pfad, felder, daten=None, sprache="de", art="details", grenze=None):
    if not schluessel:
        raise Fehler("g_ohne_schluessel")
    if not SCHLUESSEL.fullmatch(schluessel):
        raise Fehler("g_format")
    _zaehlen(art, grenze)
    kopf = {"X-Goog-Api-Key": schluessel, "X-Goog-FieldMask": felder, "User-Agent": UA, "Accept": "application/json"}
    if daten is not None:
        kopf["Content-Type"] = "application/json"
    url = BASIS + pfad + ("?" + urllib.parse.urlencode({"languageCode": sprache}) if daten is None else "")
    anf = urllib.request.Request(url, data=None if daten is None else json.dumps(daten).encode(), headers=kopf,
                                 method="GET" if daten is None else "POST")
    try:
        with urllib.request.urlopen(anf, timeout=10) as r:
            roh = r.read(MAX_ANTWORT + 1)
    except urllib.error.HTTPError as ex:
        try:
            roh = ex.read(MAX_ANTWORT)
        except OSError:
            roh = b""
        grund = _grund(roh, ex.code)
        raise Fehler(FEHLER.get(grund, "g_fehler"), code=ex.code, grund=grund or ex.reason) from None
    except (urllib.error.URLError, TimeoutError, OSError) as ex:
        raise Fehler("g_netz", d=getattr(ex, "reason", ex)) from None
    if len(roh) > MAX_ANTWORT:
        raise Fehler("g_fehler", code=200, grund="zu groß")
    try:
        return json.loads(roh)
    except ValueError:
        raise Fehler("g_fehler", code=200, grund="kein JSON") from None


def _text(t):
    return str((t or {}).get("text") or "") if isinstance(t, dict) else ""


def bewertung_id(name):
    """„places/<place>/reviews/<kennung>“ -> „<kennung>“ (nur diese Kennung steht dauerhaft in der Freigabe)."""
    k = str(name or "").rsplit("/", 1)[-1]
    return k if BEWERTUNG_ID.fullmatch(k) else ""


def zerlegen(d):
    """Antwort von Place Details -> kompakte Form für Arbeitsspeicher und Bildschirm (Text im Original, ohne Übersetzung)."""
    aus = []
    for r in (d.get("reviews") or [])[:5]:
        if not isinstance(r, dict):
            continue
        rid = bewertung_id(r.get("name"))
        if not rid:
            continue
        a = r.get("authorAttribution") or {}
        original = r.get("originalText") or r.get("text") or {}
        v = r.get("visitDate") or {}
        aus.append({"id": rid, "sterne": max(0, min(5, int(r.get("rating") or 0))), "text": _text(original)[:1500],
                    "sprache": str(original.get("languageCode") or "")[:12], "autor": str(a.get("displayName") or "")[:80],
                    "autor_url": str(a.get("uri") or "")[:500] if str(a.get("uri") or "").startswith("https://") else "",
                    "foto": str(a.get("photoUri") or "")[:500] if str(a.get("photoUri") or "").startswith("https://") else "",
                    "wann": str(r.get("relativePublishTimeDescription") or "")[:40], "zeit": str(r.get("publishTime") or "")[:40],
                    "besuch": f"{int(v['year']):04d}-{int(v['month']):02d}" if v.get("year") and v.get("month") else "",
                    "maps": str(r.get("googleMapsUri") or "")[:500]})
    try:
        bewertung = round(float(d.get("rating")), 1) if d.get("rating") is not None else None
    except (TypeError, ValueError):
        bewertung = None
    return {"ort": _text(d.get("displayName"))[:120], "bewertung": bewertung, "anzahl": int(d.get("userRatingCount") or 0),
            "maps": str(d.get("googleMapsUri") or "")[:500], "bewertungen": aus}


def details(schluessel, place_id, sprache="de", grenze=None):
    """Ort mit bis zu 5 Bewertungen (Google wählt sie aus, nach Relevanz). Ein Abruf = eine Einheit der SKU oben;
    grenze = höchstens so viele im Monat („kostenlos bleiben“), None = ohne Grenze."""
    if not PLACE_ID.fullmatch(str(place_id or "")):
        raise Fehler("g_ort_weg")
    return zerlegen(_anfrage(schluessel, "/places/" + place_id, FELDER_DETAILS, sprache=sprache, grenze=grenze))


def suchen(schluessel, text, sprache="de", grenze=None):
    """Ortssuche nach Name und Adresse (Text Search): höchstens 5 Treffer mit Place ID, Name und Adresse."""
    text = str(text or "").strip()[:200]
    if len(text) < 3:
        raise Fehler("g_suche_kurz")
    d = _anfrage(schluessel, "/places:searchText", FELDER_SUCHE, {"textQuery": text, "languageCode": sprache, "pageSize": 5},
                 art="suche", grenze=grenze)
    return [{"place_id": p["id"], "name": _text(p.get("displayName"))[:120], "adresse": str(p.get("formattedAddress") or "")[:200]}
            for p in (d.get("places") or [])[:5] if isinstance(p, dict) and PLACE_ID.fullmatch(str(p.get("id") or ""))]


def foto(url):
    """Bild des Autors (für die Namensnennung) – nur von Google-Adressen, höchstens 300 KB, nur für den Arbeitsspeicher."""
    host = urllib.parse.urlsplit(url).hostname or ""
    if not url.startswith("https://") or not (host == "googleusercontent.com" or host.endswith(".googleusercontent.com")):
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=10) as r:
            roh, typ = r.read(300_001), r.headers.get("Content-Type", "").split(";")[0]
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    return {"bild": roh, "typ": typ} if typ.startswith("image/") and len(roh) <= 300_000 else None
