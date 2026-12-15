# SignageCast – öffentliche REST-API /api/v1 (seit 0.80) auf dem Verwaltungsport 19090, nur über https.
#
# Umfang: genau das, was MCP kann (mcp.py, WERKZEUGE) – mit denselben Ausnahmen (kein Notfallbildschirm, keine Updates,
# Sicherungen, Player-Befehle, Konten, Zugangsdaten oder Geheimnisse). Jede Route ruft DIESELBE Funktion auf wie das
# gleichnamige MCP-Werkzeug; hier steht nur die Zuordnung Adresse → Werkzeug, keine eigene Logik.
#
# Einheitlich: Ressourcen als Hauptwörter, JSON. Antwort {"daten": …}; Listen seitenweise (?seite=1&pro_seite=50) mit
# {"daten": [...], "seite", "pro_seite", "gesamt"}; Fehler immer {"fehler": {"code", "text"}} mit passendem HTTP-Status.
#
# Zentrale Prüfstelle (pruefen): https (Docker spricht auf 19090 nur http → dort gibt es die API nicht), API unter
# Konten & Zugang eingeschaltet, Token gültig und nicht abgelaufen (apitoken.py, nur SHA-256 gespeichert), Recht (nur
# lesen / lesen und schreiben), höchstens GRENZE Anfragen je Minute und Token, Fehlversuche je Adresse gebremst. Erst dann
# das Werkzeug – im Änderungsprotokoll steht „API <Name des Tokens>“.
# Die OpenAPI-Beschreibung (/api/v1/openapi.json) entsteht aus ROUTEN und den Schemata der MCP-Werkzeuge.
import json, re, threading, time, urllib.parse

import apitoken as AT
import mcp as MCP

GRENZE = 120                  # Anfragen je Minute und Token
FEHLVERSUCHE = 20             # fehlende/falsche Tokens je Minute und Adresse
MAX_KOERPER = 20 * 1024 * 1024
PRO_SEITE, PRO_SEITE_MAX = 50, 200
_sperre = threading.Lock()
_anfragen, _fehlversuche = {}, {}

# (Methode, Pfad, MCP-Werkzeug, Liste?) – {name} im Pfad wird zum gleichnamigen Argument des Werkzeugs.
ROUTEN = [
    ("GET", "/status", "status", False),
    ("GET", "/kanaele", "list_tvs", True),
    ("PUT", "/kanaele/{tv}/layout", "set_tv_layout", False),
    ("PUT", "/kanaele/{tv}/zeitplan", "set_tv_schedule", False),
    ("PUT", "/kanaele/{tv}/karussell", "set_tv_carousel", False),
    ("PUT", "/kanaele/{tv}/video", "set_tv_video", False),
    ("PUT", "/kanaele/{tv}/ton", "set_tv_sound", False),
    ("PUT", "/kanaele/{tv}/themen", "set_tv_topics", False),
    ("GET", "/kanaele/{tv}/vorschau", "preview", False),
    ("POST", "/laufschrift", "send_ticker", False),
    ("DELETE", "/laufschrift", "end_ticker", False),
    ("POST", "/layout-vorrang", "show_layout_for_a_while", False),
    ("DELETE", "/layout-vorrang", "end_layout_for_a_while", False),
    ("POST", "/durchsagen", "announce", False),
    ("GET", "/layouts", "list_layouts", True),
    ("POST", "/layouts", "save_layout", False),
    ("GET", "/layouts/{id}", "get_layout", False),
    ("PUT", "/layouts/{replace_id}", "save_layout", False),
    ("DELETE", "/layouts/{id}", "delete_layout", False),
    ("GET", "/layouts/{id}/versionen", "list_layout_versions", False),
    ("POST", "/layouts/{id}/wiederherstellung", "restore_layout_version", False),
    ("GET", "/layout-format", "get_layout_format", False),
    ("GET", "/animationen", "list_animation_effects", True),                                   # seit 0.90
    ("PUT", "/layouts/{layout}/elemente/{element}/animationen/{kind}", "set_element_animation", False),
    ("DELETE", "/layouts/{layout}/elemente/{element}/animationen/{kind}", "set_element_animation", False),
    ("GET", "/vorlagen", "list_templates", True),
    ("POST", "/vorlagen/{template}/layouts", "create_layout_from_template", False),
    ("GET", "/medien", "list_files", True),
    ("PATCH", "/medien/{id}", "set_file", False),
    ("POST", "/dateien", "upload_file", False),
    ("POST", "/bilder", "upload_picture", False),
    ("GET", "/eigene-medien", "list_media", True),
    ("PATCH", "/eigene-medien/{id}", "set_media", False),
    ("DELETE", "/eigene-medien/{id}", "delete_media", False),
    ("GET", "/playlists", "list_gallery", True),
    ("POST", "/playlists", "set_playlist", False),
    ("GET", "/playlists/{folder}", "list_gallery", False),
    ("PATCH", "/playlists/{id}", "set_playlist", False),
    ("DELETE", "/playlists/{id}", "delete_gallery_folder", False),
    ("POST", "/playlists/{playlist}/eintraege", "add_to_playlist", False),
    ("DELETE", "/playlists/{folder}/eintraege", "delete_gallery_items", False),
    ("PATCH", "/playlists/{playlist}/eintraege/{id}", "set_playlist_entry", False),
    ("GET", "/datenquellen", "list_sources", True),
    ("GET", "/google", "get_google_status", False),               # seit 0.89: nur „gesetzt“, nie der Schlüssel
    ("PUT", "/google/schluessel", "set_google_key", False),
    ("POST", "/datenquellen", "add_source", False),
    ("POST", "/datenquellen/aus-curl", "add_source_from_curl", False),
    ("PATCH", "/datenquellen/{id}", "update_source", False),
    ("DELETE", "/datenquellen/{id}", "delete_source", False),
    ("GET", "/datenquellen/{id}/daten", "get_source_data", False),
    ("POST", "/datenquellen/{id}/abruf", "fetch_source_now", False),
    ("GET", "/live-videos", "list_streams", True),
    ("POST", "/live-videos", "add_stream", False),
    ("GET", "/live-videos/themen", "list_topics", True),
    ("POST", "/live-videos/themen", "save_topic", False),
    ("PATCH", "/live-videos/themen/{id}", "save_topic", False),
    ("DELETE", "/live-videos/themen/{id}", "delete_topic", False),
    ("GET", "/live-videos/einstellungen", "get_video_settings", False),
    ("PATCH", "/live-videos/einstellungen", "update_video_settings", False),
    ("POST", "/live-videos/suche", "run_stream_search_now", False),
    ("PATCH", "/live-videos/{id}", "update_stream", False),
    ("DELETE", "/live-videos/{id}", "remove_stream", False),
    ("GET", "/einspieler", "list_clips", True),
    ("POST", "/einspieler", "save_clip", False),
    ("PATCH", "/einspieler/{id}", "save_clip", False),
    ("DELETE", "/einspieler/{id}", "delete_clip", False),
    ("POST", "/einspieler/{id}/wiedergabe", "play_clip_now", False),
    ("GET", "/radio", "list_radio", False),
    ("GET", "/radio/suche", "search_radio", True),
    ("POST", "/radio", "add_radio_station", False),
    ("DELETE", "/radio/{id}", "remove_radio_station", False),
    ("GET", "/geraete", "list_players", True),
    ("GET", "/geraete/wartend", "list_pending_devices", True),
    ("POST", "/geraete/annahme", "accept_device", False),
    ("GET", "/protokoll", "get_log", True),
    ("GET", "/wiedergabe", "get_playback_report", False),
    ("GET", "/aufrufe", "list_calls", False),
    ("POST", "/aufrufe", "create_call", False),
    ("POST", "/aufrufe/{id}/aufruf", "call_entry", False),
    ("POST", "/aufrufe/{id}/erledigt", "finish_call", False),
    ("DELETE", "/aufrufe/{id}", "delete_call", False),
    ("GET", "/server", "get_server_settings", False),
    ("PATCH", "/server", "update_server_settings", False),
    ("GET", "/speicherorte/usb", "list_usb_storage", False),
    ("POST", "/speicherorte/usb", "add_usb_storage", False),
    ("DELETE", "/speicherorte/usb/{id}", "delete_usb_storage", False),
    ("GET", "/kanalgruppen", "list_channel_groups", True),
    ("POST", "/kanalgruppen", "save_channel_group", False),
    ("PATCH", "/kanalgruppen/{id}", "save_channel_group", False),
    ("DELETE", "/kanalgruppen/{id}", "delete_channel_group", False),
    ("POST", "/kanalgruppen/{group}/sammelaktion", "apply_to_channel_group", False),
]
# MCP-Werkzeuge ohne eigene Route: create_gallery_folder ist POST /playlists (set_playlist ohne id) – dasselbe, mehr Felder.
OHNE_ROUTE = {"create_gallery_folder"}
_MUSTER = [(m, re.compile("^/api/v1" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", p) + "$"), p, w, l) for m, p, w, l in ROUTEN]


class Abgelehnt(Exception):
    def __init__(self, status, code, text="", kopf=None):
        super().__init__(code)
        self.status, self.code, self.text, self.kopf = status, code, text or code, kopf or {}


def aendert(werkzeug):
    return bool(MCP.WERKZEUGE[werkzeug][3])


def suchen(methode, pfad):
    """-> (Route, Pfad-Argumente) oder Abgelehnt (404 unbekannt / 405 Methode)."""
    andere = False
    for m, muster, p, w, l in _MUSTER:
        t = muster.match(pfad)
        if t:
            if m == methode:
                return (m, p, w, l), {k: urllib.parse.unquote(v) for k, v in t.groupdict().items()}
            andere = True
    if andere:
        raise Abgelehnt(405, "methode", "Methode für diese Adresse nicht erlaubt")
    raise Abgelehnt(404, "unbekannt", "Unbekannte Adresse")


def _wert(roh, sch):
    t = (sch or {}).get("type")
    t = t[0] if isinstance(t, list) else t
    if t == "integer":
        return int(roh)
    if t == "boolean":
        if roh.lower() not in ("true", "false", "1", "0"):
            raise ValueError(f"kein Wahrheitswert: {roh}")
        return roh.lower() in ("true", "1")
    if t == "array":
        return [x for x in roh.split(",") if x]
    return roh


def _bremse(schluessel, speicher, grenze):
    jetzt = time.time()
    with _sperre:
        liste = [t for t in speicher.get(schluessel, []) if jetzt - t < 60]
        speicher[schluessel] = (liste + [jetzt])[-(grenze + 5):]
        return len(liste) >= grenze


def pruefen(tls, kopfzeile, ip, werkzeug):
    """Die zentrale Prüfstelle. -> Token-Eintrag oder Abgelehnt."""
    if not tls or not AT.an():                          # Docker (http) oder ausgeschaltet: es gibt keine API
        raise Abgelehnt(404, "api_aus", "Die API ist ausgeschaltet (Einstellungen › Konten & Zugang) oder nur über https verfügbar")
    teile = (kopfzeile or "").split(None, 1)
    token = teile[1].strip() if len(teile) == 2 and teile[0].lower() == "bearer" else ""
    try:
        t = AT.pruefen(token)
    except AT.Fehler as f:
        if _bremse(ip, _fehlversuche, FEHLVERSUCHE):
            raise Abgelehnt(429, "zu_viele", "Zu viele Fehlversuche – bitte eine Minute warten", {"Retry-After": "60"}) from None
        time.sleep(1)                                   # Raten bremsen
        raise Abgelehnt(401, str(f), {"token_fehlt": "Kopfzeile Authorization: Bearer <Token> fehlt",
                                      "token_abgelaufen": "Token abgelaufen"}.get(str(f), "Token ungültig"),
                        {"WWW-Authenticate": 'Bearer realm="signagecast"'}) from None
    if aendert(werkzeug) and t["recht"] != "aendern":
        raise Abgelehnt(403, "nur_lesen", "Dieser Token darf nur lesen")
    if _bremse(t["id"], _anfragen, GRENZE):
        raise Abgelehnt(429, "zu_viele", f"Höchstens {GRENZE} Anfragen je Minute und Token", {"Retry-After": "60"})
    return t


def argumente(werkzeug, pfad_args, query, koerper):
    sch = MCP.WERKZEUGE[werkzeug][2].get("properties", {})
    a = {}
    for k, v in query.items():
        if k in ("seite", "pro_seite"):
            continue
        if k not in sch:
            raise ValueError(f"unbekannter Parameter {k}")
        a[k] = _wert(v[-1], sch[k])
    if koerper:
        if not isinstance(koerper, dict):
            raise ValueError("JSON-Objekt erwartet")
        a.update(koerper)
    for k, v in pfad_args.items():
        a[k] = _wert(v, sch.get(k)) if k in sch else v
    return a


def seitenweise(daten, query):
    seite = max(1, int(query.get("seite", ["1"])[-1]))
    pro = max(1, min(PRO_SEITE_MAX, int(query.get("pro_seite", [str(PRO_SEITE)])[-1])))
    return {"daten": daten[(seite - 1) * pro:seite * pro], "seite": seite, "pro_seite": pro, "gesamt": len(daten)}


def ausfuehren(werkzeug, a, token):
    """Das MCP-Werkzeug selbst (dieselbe Funktion), mit „API <Name>“ als Urheber im Protokoll."""
    MCP._lokal.wer, MCP._lokal.nur_lesen = "API " + token["name"], token["recht"] != "aendern"
    try:
        return MCP.mit_neuversuch(MCP.WERKZEUGE[werkzeug][0], a)     # seit 0.92.2 (Audit D1b)
    finally:
        MCP._lokal.wer, MCP._lokal.nur_lesen = MCP.WER, False


def bearbeiten(methode, pfad_voll, kopf, koerper_roh, tls, ip):
    """Eine Anfrage → (Status, Antwort-dict, Zusatz-Kopfzeilen). Wirft nie."""
    u = urllib.parse.urlparse(pfad_voll)
    query = urllib.parse.parse_qs(u.query)
    try:
        if u.path == "/api/v1/openapi.json" and methode == "GET":
            if not tls or not AT.an():
                raise Abgelehnt(404, "api_aus", "Die API ist ausgeschaltet oder nur über https verfügbar")
            return 200, openapi(), {}
        (m, p, werkzeug, liste), pfad_args = suchen(methode, u.path)
        token = pruefen(tls, kopf.get("Authorization"), ip, werkzeug)
        koerper = json.loads(koerper_roh) if koerper_roh else None
        a = argumente(werkzeug, pfad_args, query, koerper)
        erg = ausfuehren(werkzeug, a, token)
        if isinstance(erg, dict) and "_bild" in erg:
            erg = {"bild_base64": erg["_bild"], "typ": erg["_typ"], "hinweise": erg.get("_text")}
        if liste and isinstance(erg, list):
            return 200, seitenweise(erg, query), {}
        return 200, {"daten": erg}, {}
    except Abgelehnt as f:
        return f.status, {"fehler": {"code": f.code, "text": f.text}}, f.kopf
    except MCP.Fehler as f:
        text = str(f)
        return 400, {"fehler": {"code": text if re.fullmatch(r"[a-z][a-z0-9_]{1,40}", text) else "abgelehnt", "text": text}}, {}
    except (KeyError, TypeError, ValueError) as f:
        return 400, {"fehler": {"code": "ungueltig", "text": f"ungültige Angaben: {f}"}}, {}
    except Exception as f:                                    # nie den Dienst mitreißen
        return 500, {"fehler": {"code": "intern", "text": type(f).__name__}}, {}


# ---------- OpenAPI (aus ROUTEN und den Schemata der MCP-Werkzeuge) ----------
FEHLER_SCHEMA = {"type": "object", "properties": {"fehler": {"type": "object", "properties": {"code": {"type": "string"}, "text": {"type": "string"}},
                                                             "required": ["code", "text"]}}, "required": ["fehler"]}


def openapi():
    pfade = {}
    for m, p, w, liste in ROUTEN:
        _, beschreibung, sch, schreibt = MCP.WERKZEUGE[w]
        props = sch.get("properties", {})
        in_pfad = re.findall(r"\{(\w+)\}", p)
        par = [{"name": n, "in": "path", "required": True, "schema": props.get(n, {"type": "string"})} for n in in_pfad]
        rest = {k: v for k, v in props.items() if k not in in_pfad}
        pflicht = [k for k in sch.get("required", []) if k not in in_pfad]
        op = {"operationId": f"{m.lower()}_{w}" + ("_" + "_".join(in_pfad) if in_pfad else ""), "summary": beschreibung,
              "tags": [p.strip("/").split("/")[0]], "x-mcp-tool": w, "x-schreibt": bool(schreibt),
              "responses": {"200": {"description": "OK", "content": {"application/json": {"schema": {"type": "object", "properties": {"daten": {}}}}}},
                            **{c: {"description": t, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Fehler"}}}}
                               for c, t in (("400", "ungültige Angaben"), ("401", "Token fehlt, ungültig oder abgelaufen"),
                                            ("403", "Token darf nur lesen"), ("404", "unbekannt oder API aus"), ("429", "zu viele Anfragen"))}}}
        if m in ("GET", "DELETE"):
            par += [{"name": k, "in": "query", "required": k in pflicht, "schema": v} for k, v in rest.items()]
        elif rest:
            op["requestBody"] = {"required": bool(pflicht), "content": {"application/json": {"schema": {"type": "object", "properties": rest,
                                                                                                     **({"required": pflicht} if pflicht else {})}}}}
        if liste:
            par += [{"name": "seite", "in": "query", "schema": {"type": "integer", "minimum": 1}},
                    {"name": "pro_seite", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": PRO_SEITE_MAX}}]
        if par:
            op["parameters"] = par
        pfade.setdefault("/api/v1" + p, {})[m.lower()] = op
    return {"openapi": "3.1.0", "info": {"title": "SignageCast API", "version": "1", "x-signagecast": MCP.VERSION,
                                         "description": "Same scope as the MCP server (docs/MCP.md). Bearer token from Settings › Accounts & access."},
            "servers": [{"url": "/"}], "security": [{"token": []}],
            "components": {"securitySchemes": {"token": {"type": "http", "scheme": "bearer"}}, "schemas": {"Fehler": FEHLER_SCHEMA}},
            "paths": pfade}
