# Alle HTTP-Endpunkte von SignageCast mit ihrem Zugangsweg (seit 0.72.1, Umbau ohne Funktionsänderung).
# Jede Zeile: (Name, Port, Methode, Pfad, Inhalt, Zugang)
#   Port    d = Datendienst (127.0.0.1:8080), w = Pult-/Webhook-Port (8890), v = Docker-Verwaltung (19090)
#   Inhalt  None (ohne), dict (JSON), bytes (roh) oder "@name" (stellt der Prüfstand zur Laufzeit zusammen)
#   Zugang  verwaltung  Kopf X-SignageCast: 1 (nur Cockpit/Docker-Verwaltung können ihn setzen)
#           tvseite     TV-Seite und ihre Dateien – offen, aber nur an 127.0.0.1
#           player_tv   Meldungen der TV-Seite an den Datendienst – offen, nur an 127.0.0.1
#           webhook     Webhook-Schlüssel (Authorization: Bearer … oder ?token=…)
#           pult        Pult-Sitzung (Cookie sc_pult; POST zusätzlich X-Pult: 1)
#           ki          Schlüssel eines verbundenen KI-Computers (Authorization: Bearer …)
#           anzeige     Anzeige-Cookie eines Geräts im Direktmodus (sc_anzeige)
#           anzeige_link  Anzeige-Schlüssel im Pfad (/anzeige/<Schlüssel>)
#           geraet      signierte Anfrage eines Players (X-Geraet, X-Zeit, X-Signatur)
#           sitzung     Sitzung der Docker-Verwaltung (Cookie sc_sitzung)
#           offen       bewusst ohne Anmeldung (Kopplung, Leistungstest, Anmeldeseiten, Seitendateien)
# Platzhalter im Pfad: {gid} Testgerät, {gid2} zweites Testgerät (wird entfernt), {akey} sein Anzeige-Schlüssel.
H16 = "0011223344556677"
VID = "abcdefghijk"

D = [  # ---------- Datendienst: TV-Seite (offen, nur 127.0.0.1) ----------
    ("tv_durchsage", "d", "GET", "/durchsage.json?tv=tv&stand=", None, "tvseite"),
    ("tv_daten", "d", "GET", "/daten.json?tv=tv", None, "tvseite"),
    ("tv_kamera", "d", "GET", "/kamera/camera.test.jpg", None, "tvseite"),
    ("tv_radio", "d", "GET", "/radio/tv/abcd", None, "tvseite"),
    ("tv_medien", "d", "GET", f"/medien/{H16}.jpg", None, "tvseite"),
    ("tv_einspieler", "d", "GET", "/einspieler/abcd.mp4", None, "tvseite"),
    ("tv_stimmung", "d", "GET", "/stimmung/kamin.mp4", None, "tvseite"),     # seit 0.91: noch nicht geladen -> 404, lädt im Hintergrund
    ("tv_qvideo", "d", "GET", "/qvideo/ab", None, "tvseite"),
    ("tv_pdf", "d", "GET", f"/pdf/{H16}/1.jpg", None, "tvseite"),
    ("tv_webbild", "d", "GET", f"/webbild/{H16}.png", None, "tvseite"),
    ("tv_qbild", "d", "GET", "/qbild/ab", None, "tvseite"),
    ("tv_gong", "d", "GET", "/durchsage/gong.wav", None, "tvseite"),
    ("tv_galerie", "d", "GET", f"/galerie/{H16}.jpg", None, "tvseite"),
    ("tv_galerie_seite", "d", "GET", f"/galerie/{H16}/1.jpg", None, "tvseite"),
    ("tv_mt_vorschau", "d", "GET", f"/mediathek/vorschau/{H16}.jpg", None, "tvseite"),
    ("tv_galerie_ordner", "d", "GET", "/galerie/ordner/ab.json", None, "tvseite"),
    ("tv_bild", "d", "GET", f"/bild/{H16}.jpg", None, "tvseite"),
    ("tv_index", "d", "GET", "/", None, "tvseite"),
    ("tv_stil", "d", "GET", "/stil.css", None, "tvseite"),
    ("tv_fehlt", "d", "GET", "/gibt-es-nicht.txt", None, "tvseite"),
    ("tv_m_strike", "d", "POST", "/meldung/strike", {"video_id": VID, "grund": "x"}, "player_tv"),
    ("tv_m_qualitaet", "d", "POST", "/meldung/qualitaet", {"video_id": VID, "stufe": "hd720"}, "player_tv"),
    ("tv_m_naechster", "d", "POST", "/meldung/naechster", {"video_ids": [VID]}, "player_tv"),
    ("tv_m_allgemein", "d", "POST", "/meldung/allgemein", {"grund": "x", "ende": True}, "player_tv"),
]

for _p in ("status", "einstellungen", "ki", "fernnetz", "alarm", "einspieler", "galerie", "galerie/ordner", "galerie/zeitleiste?id=ab", "konten", "api-zugang", "ha/einrichtung",
           "ha/entitaeten", "ha/quellen?tv=tv", "ha/test", "layouts/format", "layouts/animationen", "layouts/version?id=standard", "layouts/versionen?id=standard",
           "leistung", "mediathek", "ort/suche?q=Berlin", "player", "protokoll", "pult", "quellen/daten?id=ab", "quellen/status",
           "radio/suche?q=x", "radio/vorschlaege", "sicherung", "sicherungen", "speicher", "speicherorte",
           "speicherorte/ordner?id=ab&pfad=", "streams", "streams/abrufe", "updates", "vorlagen", "vorschau/daten?tv=tv",
           "vorschau.jpg?tv=tv", "vorschau/bild?tv=tv", "vorschau/pruefen?tv=tv", "wache", "zeitzonen", "ablage?id=ab",
           "ki/datei?id=ab", "sicherung/datei?name=x.zip", "player/image?id={gid}", "player/{gid}/bild", "player/{gid}/protokoll",
           "player/{gid}/terminal/aus"):
    D.append(("get_" + _p.split("?")[0].replace("/", "_").replace(".", "_").replace("{gid}", "gid"), "d", "GET", "/api/" + _p, None, "verwaltung"))

for _p, _k in (("einstellungen", "@einstellungen"), ("ablage", {"name": "a.txt", "daten": "eA=="}), ("aktion/ton-neu", {}),
               ("alarm", {"text": "Probe", "tvs": ["tv"]}), ("alarm", {"aus": True}), ("benachrichtigung/test", {"kanal": "telegram"}),
               ("bilder", {}), ("csv/analysieren", {"text": "a;b\n1;2"}), ("durchsage", {"text": "Hallo", "fernseher": ["tv"]}),
               ("fernnetz/anmelden", {}), ("fernnetz", {}), ("fernnetz/pruefen", {}), ("fernseher/nach-einschalten", {"tv": "tv"}),
               ("fernseher/schalten", {"tv": "tv", "an": True}), ("galerie/abgleichen", {"id": "ab"}), ("galerie/ordner", {"name": "Test"}), ("galerie/eintrag", {"ordner": "ab", "id": "x"}),
               ("kategorien/loeschen", {"id": "xx"}), ("ki/neu", {"name": "Neu", "art": "code", "recht": "lesen"}), ("ki/entfernen", {"id": "xx"}), ("konten", {"aktion": "loeschen", "name": "gibtsnicht"}), ("api-zugang", {"aktion": "entfernen", "id": "xx"}),
               ("layouts/pruefen", {"text": "{}"}), ("layouts/wiederherstellen", {"id": "standard", "version": 1}),
               ("layout-vorrang", {"fernseher": ["tv"], "layout": "standard", "minuten": 5}), ("leistung/test", {"tv": "tv"}),
               ("liste/neu", {}), ("mediathek/datei", {"h": H16, "name": "x"}), ("mediathek/loeschen", {"h": H16}),
               ("mediathek/umwandlung-verwerfen", {"id": "xx"}), ("mediathek/zur-galerie", {"h": [H16], "ordner": "ab"}),
               ("medien/loeschen", {"id": "xx"}), ("medien/teil", {}), ("meldung", {"text": "Hallo", "fernseher": ["tv"], "dauer_s": 30}),
               ("player/ablehnen", {"id": "xx"}), ("player/basis-laden", {"art": "x"}), ("player/einstellungen", {}),
               ("player/koppeln", {"code": "000000"}), ("player/neu", {"name": "Neu", "tv": "tv"}), ("player/sammel-image", {}),
               ("player/wlan-vergessen", {"ssid": "x"}), ("player/{gid}/aendern", {"name": "Flur 2"}), ("player/{gid}/befehl", {"befehl": "x"}),
               ("player/{gid}/wlan", {}), ("player/{gid}/image", {}), ("player/{gid}/link-neu", {}), ("player/{gid}/samsung", {"was": "x"}),
               ("player/{gid}/terminal/start", {}), ("player/{gid}/terminal/ein", {"sid": "x", "text": ""}),
               ("player/{gid}/terminal/ende", {"sid": "x"}), ("player/{gid2}/entfernen", {}),
               ("pult/probe", {}), ("pult/stimme-laden", {}), ("quellen/curl", {"text": "curl http://x"}), ("quellen/datei", {}),
               ("quellen/jetzt", {"id": "ab"}), ("quellen/test", {}), ("radio/playlist", {"url": "x"}), ("radio/sender", {}),
               ("radio/sender/abcd", {}), ("radio/sender/abcd/entfernen", {}), ("sicherung", {}), ("sicherung/erstellen", {}),
               ("sicherung/loeschen", {"name": "x.zip"}), ("sicherung/zip", {}), ("speicherorte/holen", {}), ("speicherorte/lesen", {}),
               ("speicherorte/pruefen", {}), ("speicherorte", {"orte": []}), ("streams", {}), ("suche/api-pruefen", {}),
               ("suche/starten", {}), ("updates/anfrage", {"aktion": "pruefen"}), ("vorschau/entwurf", {}), ("webhook/neu", {}),
               ("webseite/pruefen", {"url": "http://x"}), ("aktion/seite-neu-laden", {"tv": "tv"}), ("aktion/kette-neu-starten", {"tv": "tv"}),
               ("galerie/loeschen", {}), ("galerie/ordnen", {}), ("galerie/umbenennen", {}), ("todo/aus", {"id": "internet"}),
               ("todo/ein", {"id": "internet"}), (f"abgelehnt/{VID}/freigeben", {}), ("einspieler/abcd/jetzt", {}),
               (f"streams/{VID}", {}), (f"streams/{VID}/entfernen", {}), ("gibt-es-nicht", {})):
    _n = "post_" + _p.replace("/", "_").replace("-", "_").replace("{gid}", "gid").replace("{gid2}", "gid2").replace(VID, "vid")
    while any(r[0] == _n for r in D):
        _n += "_2"
    D.append((_n, "d", "POST", "/api/" + _p, _k, "verwaltung"))

# seit 0.82: Kanalgruppen
D += [("get_gruppen", "d", "GET", "/api/gruppen", None, "verwaltung"),
      ("post_gruppen", "d", "POST", "/api/gruppen", {"aktion": "neu", "name": "Wartezimmer", "kanaele": ["tv"]}, "verwaltung"),
      ("post_gruppen_sammel", "d", "POST", "/api/gruppen/sammel", {"gruppe": "00000000", "art": "ton", "ton": "aus", "vorschau": True}, "verwaltung")]

# seit 0.86: Kompakt-Image (Hostname, Streammodus) – außerhalb davon antwortet POST mit „kompakt_nein“
D += [("get_kompakt", "d", "GET", "/api/kompakt", None, "verwaltung"),
      ("post_kompakt", "d", "POST", "/api/kompakt", {"streammodus": True}, "verwaltung")]

# seit 0.98: Netzwerk des Kompakt-Images (Heimnetz/Inselbetrieb) samt Uhrzeit-Status
D += [("get_kompakt_netzwerk", "d", "GET", "/api/kompakt/netzwerk", None, "verwaltung"),
      ("post_kompakt_netzwerk", "d", "POST", "/api/kompakt/netzwerk", {"modus": "heimnetz"}, "verwaltung")]

# seit 0.88: Probleme je Ding (Seitenpanel, Warnsymbole) und Testen fremder Schlüssel mit Vorschau (UI-Regel Punkt 20)
D += [("get_probleme", "d", "GET", "/api/probleme", None, "verwaltung"),
      ("post_suche_api_testen", "d", "POST", "/api/suche/api-testen", {"schluessel": "kurz"}, "verwaltung"),
      ("post_benachrichtigung_testen", "d", "POST", "/api/benachrichtigung/testen", {"chat_id": ""}, "verwaltung")]

# seit 0.89: Google-Bewertungen – Ort suchen, Bewertungen zum Freigeben, Schlüssel testen (ohne Schlüssel: „g_ohne_schluessel“);
# für die TV-Seite live /bewertungen/<quelle>.json und das Bild des Autors (nie in daten.json, nie aufgehoben)
D += [("post_quellen_google_suche", "d", "POST", "/api/quellen/google-suche", {"text": "Kölner Dom"}, "verwaltung"),
      ("post_quellen_bewertungen", "d", "POST", "/api/quellen/bewertungen", {"id": "ab"}, "verwaltung"),
      ("post_google_testen", "d", "POST", "/api/google/testen", {}, "verwaltung"),
      ("get_google_stand", "d", "GET", "/api/google/stand", None, "verwaltung"),
      ("tv_bewertungen", "d", "GET", "/bewertungen/ab.json", None, "tvseite"),
      ("tv_bewertungen_bild", "d", "GET", "/bewertungen/ab/abcdef.bild", None, "tvseite")]

# seit 0.87: USB-Datenträger (Zustand, neu suchen) – außerhalb einer Installation direkt auf dem Rechner „so_usb_nicht“
D += [("get_speicherorte_usb", "d", "GET", "/api/speicherorte/usb", None, "verwaltung"),
      ("post_speicherorte_usb", "d", "POST", "/api/speicherorte/usb", {}, "verwaltung")]

W = [  # ---------- Pult-/Webhook-Port ----------
    ("w_koppel_samsung", "w", "GET", "/samsung", None, "offen"),
    ("w_koppel_tv", "w", "GET", "/tv", None, "offen"),
    ("w_tv_koppeln", "w", "POST", "/tv/koppeln", {"seite": "tv"}, "offen"),
    ("w_tv_koppeln_status", "w", "POST", "/tv/koppeln/status", {"kennung": "x"}, "offen"),
    ("w_test", "w", "GET", "/test", None, "offen"),
    ("w_test_hls", "w", "GET", "/test/hls.js", None, "offen"),
    ("w_test_info", "w", "GET", "/test/info", None, "offen"),
    ("w_test_ergebnis", "w", "POST", "/test/ergebnis", {"tv": "tv", "mbit": 8}, "offen"),
    ("w_pult_seite", "w", "GET", "/pult", None, "offen"),
    ("w_pult_anmelden", "w", "POST", "/pult/anmelden", {"passwort": "falsch"}, "offen"),
    ("w_mcp_koppeln", "w", "POST", "/mcp/koppeln", "@ki_code", "offen"),
    ("w_player_koppeln", "w", "POST", "/player/koppeln", {}, "offen"),
    ("w_player_koppeln_status", "w", "POST", "/player/koppeln/status", {}, "offen"),
    ("w_unbekannt", "w", "GET", "/gibt-es-nicht", None, "offen"),
    ("w_mcp_get", "w", "GET", "/mcp", None, "offen"),
    ("w_mcp_delete", "w", "DELETE", "/mcp", None, "offen"),
    ("w_meldung_get", "w", "GET", "/meldung?text=Hallo", None, "webhook"),
    ("w_meldung_post", "w", "POST", "/meldung", {"text": "Hallo", "dauer": 30}, "webhook"),
    ("w_meldung_leer", "w", "POST", "/meldung", {"text": ""}, "webhook"),
    ("w_alarm_post", "w", "POST", "/alarm", {"text": "Probe"}, "webhook"),
    ("w_alarm_get", "w", "GET", "/alarm", None, "webhook"),
    ("w_alarm_aus", "w", "POST", "/alarm", {"aus": True}, "webhook"),
    ("w_pult_info", "w", "GET", "/pult/info", None, "pult"),
    ("w_pult_liste", "w", "GET", "/pult/liste", None, "pult"),
    ("w_pult_stand", "w", "GET", "/pult/stand", None, "pult"),
    ("w_pult_alarm_get", "w", "GET", "/pult/alarm", None, "pult"),
    ("w_pult_senden", "w", "POST", "/pult/senden", {"text": "Hallo", "fernseher": ["tv"]}, "pult"),
    ("w_pult_beenden", "w", "POST", "/pult/beenden", {"id": "x"}, "pult"),
    ("w_pult_alarm", "w", "POST", "/pult/alarm", {"aus": True}, "pult"),
    ("w_pult_meldung", "w", "POST", "/pult/meldung", {"text": "Hallo", "fernseher": ["tv"]}, "pult"),
    ("w_pult_layout", "w", "POST", "/pult/layout", {"aus": True, "fernseher": ["tv"]}, "pult"),
    ("w_pult_schalten", "w", "POST", "/pult/schalten", {"tv": "tv", "an": True}, "pult"),
    ("w_pult_unbekannt", "w", "GET", "/pult/gibt-es-nicht", None, "pult"),
    ("w_pult_abmelden", "w", "POST", "/pult/abmelden", {}, "pult"),
    ("w_mcp", "w", "POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, "ki"),
    ("w_mcp_hinweis", "w", "POST", "/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"}, "ki"),
    ("w_player_melden", "w", "POST", "/player/melden", {}, "geraet"),
    ("w_player_bild", "w", "POST", "/player/bild", b"\xff\xd8\xff\xe0" + b"0" * 100, "geraet"),
    ("w_player_protokoll", "w", "POST", "/player/protokoll", b"Zeile\n", "geraet"),
    ("w_player_agent", "w", "POST", "/player/agent", b"", "geraet"),
    ("w_player_offline", "w", "POST", "/player/offline", b"", "geraet"),
    ("w_player_terminal_ein", "w", "POST", "/player/terminal/ein", b"{}", "geraet"),
    ("w_player_terminal_aus", "w", "POST", "/player/terminal/aus", b"{}", "geraet"),
    ("w_player_unbekannt", "w", "POST", "/player/gibt-es-nicht", b"", "geraet"),
    ("w_anzeige_link", "w", "GET", "/anzeige/{akey}", None, "anzeige_link"),
    ("w_anzeige_seite", "w", "GET", "/", None, "anzeige"),
    ("w_anzeige_daten", "w", "GET", "/daten.json?tv=fremd", None, "anzeige"),
    ("w_anzeige_stil", "w", "GET", "/stil.css", None, "anzeige"),
    ("w_anzeige_api", "w", "GET", "/api/status", None, "anzeige"),
    ("w_anzeige_hlscam", "w", "GET", "/hlscam/cam_ab/index.m3u8", None, "anzeige"),
    ("w_anzeige_radio_fremd", "w", "GET", "/radio/xx/abcd", None, "anzeige"),
]

V = [  # ---------- Docker-Verwaltung ----------
    ("v_start", "v", "GET", "/", None, "offen"),
    ("v_cockpit_js", "v", "GET", "/base1/cockpit.js", None, "offen"),
    ("v_datei", "v", "GET", "/tv.js", None, "offen"),
    ("v_datei_fehlt", "v", "GET", "/../einstellungen.json", None, "offen"),
    ("v_anmelden", "v", "POST", "/anmelden", b"passwort=falsch", "offen"),
    ("v_abmelden", "v", "POST", "/abmelden", b"", "offen"),
    ("v_info", "v", "GET", "/verwaltung/info", None, "sitzung"),
    ("v_index", "v", "GET", "/index.html", None, "sitzung"),
    ("v_dienst_get", "v", "GET", "/dienst/api/status", None, "sitzung"),
    ("v_dienst_post", "v", "POST", "/dienst/api/todo/aus", {"id": "internet"}, "sitzung"),
    ("v_tvseite", "v", "GET", "/tvseite/daten.json?tv=tv", None, "sitzung"),
    ("v_laden_image", "v", "GET", "/laden/player-image?id=xx", None, "sitzung"),
    ("v_laden_ki", "v", "GET", "/laden/ki-datei?id=xx", None, "sitzung"),
    ("v_laden_sicherung", "v", "GET", "/laden/sicherung?name=x.zip", None, "sitzung"),
    ("v_laden_ablage", "v", "GET", "/laden/ablage?id=xx", None, "sitzung"),
    ("v_passwort", "v", "POST", "/verwaltung/passwort", {"alt": "falsch", "neu": "12345678"}, "sitzung"),
]

# seit 0.83: Aufrufsystem (Verwaltungs-API ohne Namen, Pult mit Recht „Aufruf“)
D += [("get_aufruf", "d", "GET", "/api/aufruf", None, "verwaltung"),
      ("post_aufruf", "d", "POST", "/api/aufruf", {"aktion": "neu", "nummer": "17"}, "verwaltung")]
W += [("w_pult_aufruf_get", "w", "GET", "/pult/aufruf", None, "pult"),
      ("w_pult_aufruf_post", "w", "POST", "/pult/aufruf", {"aktion": "neu", "nummer": "17"}, "pult")]

# seit 0.84: Wiedergabeberichte (Verwaltung; TV-Seite der Render-Kette nur 127.0.0.1; Browser-Gerät per Anzeige-Schlüssel;
# Player signiert)
D += [("get_wiedergabe", "d", "GET", "/api/wiedergabe", None, "verwaltung"),
      ("get_wiedergabe_datei", "d", "GET", f"/api/wiedergabe/datei?h={H16}", None, "verwaltung"),
      ("post_wiedergabe_csv", "d", "POST", "/api/wiedergabe/csv", {}, "verwaltung"),
      ("tv_wiedergabe", "d", "POST", "/wiedergabe", {"kanal": "tv", "eintraege": []}, "player_tv")]
W += [("w_wiedergabe_anzeige", "w", "POST", "/wiedergabe", {"eintraege": []}, "anzeige"),
      ("w_player_wiedergabe", "w", "POST", "/player/wiedergabe", {"eintraege": []}, "geraet")]

ENDPUNKTE = D + W + V
# Bewusst ohne Anmeldung (Ziel 5: alle anderen müssen ohne gültige Anmeldung abgelehnt werden)
OFFEN = {"tvseite", "player_tv", "offen"}
