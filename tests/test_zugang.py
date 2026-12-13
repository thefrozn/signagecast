# Sicherheit gebündelt (seit 0.72.5, Sprint 0 Ziel 5): Anmeldung und Rechte prüft im Datendienst genau eine Stelle
# (app/zugang.py). Hier: kein Teil prüft selbst, die bewusst offenen Endpunkte stehen namentlich fest, und die Rechte der
# Pult-Zugänge greifen auch für Zugänge mit wenigen Rechten (die Endpunkt-Tests nutzen einen Zugang mit allen Rechten).
import os, sys, tempfile, time, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HIER), "app")
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import endpunkte_liste as LISTE   # noqa: E402
from dienst_ganz import D, TEILE   # noqa: E402

# Bewusst ohne Anmeldung – jede Änderung hier ist eine Sicherheitsentscheidung (SECURITY.md, Abschnitt „Ports“)
BEWUSST_OFFEN = {
    # TV-Seite und ihre Dateien, nur an 127.0.0.1:8080 (Chromium der Render-Kette, Weiterleitung im Direktmodus)
    "tv_durchsage", "tv_daten", "tv_kamera", "tv_radio", "tv_medien", "tv_einspieler", "tv_stimmung", "tv_qvideo", "tv_pdf", "tv_webbild",
    "tv_qbild", "tv_gong", "tv_galerie", "tv_galerie_seite", "tv_mt_vorschau", "tv_galerie_ordner", "tv_bild", "tv_index",
    "tv_stil", "tv_fehlt",
    "tv_bewertungen", "tv_bewertungen_bild",   # seit 0.89: nur freigegebene Google-Bewertungen einer Quelle aus einem Layout
    # Meldungen der TV-Seite an den Datendienst (nur 127.0.0.1:8080)
    "tv_m_strike", "tv_m_qualitaet", "tv_m_naechster", "tv_m_allgemein",
    "tv_wiedergabe",                     # seit 0.84: Wiedergabebericht der Render-Kette (Kanal geprüft, Gerät „Videostream“)
    # Pult-/Webhook-Port: Kopplung neuer Geräte, Leistungstest, Anmeldeseiten, MCP-Kopplung per Einmal-Code
    "w_koppel_samsung", "w_koppel_tv", "w_tv_koppeln", "w_tv_koppeln_status", "w_test", "w_test_hls", "w_test_info",
    "w_test_ergebnis", "w_pult_seite", "w_pult_anmelden", "w_mcp_koppeln", "w_player_koppeln", "w_player_koppeln_status",
    "w_unbekannt", "w_mcp_get", "w_mcp_delete",
    # Docker-Verwaltung: Anmeldeseite, Ersatz für cockpit.js und die (öffentlichen) Dateien der Oberfläche
    "v_start", "v_cockpit_js", "v_datei", "v_datei_fehlt", "v_anmelden", "v_abmelden",
}
# Prüfungen, die nur zugang.py machen darf
NUR_IN_ZUGANG = ['headers.get("X-SignageCast")', "pult_zugang(", "KI.pruefen(", "PL.pruefen(", "ki_gesperrt(", '"X-Pult"',
                 "compare_digest(", "webhook_versuche", "tv_koppel_versuche"]


class _Kopf(dict):
    def get(self, k, d=None):
        return dict.get(self, k, d)


class _Anfrage:
    def __init__(self, methode="GET", pfad="/", kopf=None):
        self.command, self.path, self.headers, self.client_address = methode, pfad, _Kopf(kopf or {}), ("127.0.0.9", 1)


class Zugang(unittest.TestCase):
    def test_offene_endpunkte_stehen_fest(self):
        offen = {n for n, _, _, _, _, art in LISTE.ENDPUNKTE if art in LISTE.OFFEN}
        self.assertEqual(sorted(offen - BEWUSST_OFFEN), [], "neuer Endpunkt ohne Anmeldung – bewusst? Dann hier eintragen")
        self.assertEqual(sorted(BEWUSST_OFFEN - offen), [])

    def test_kein_teil_prueft_selbst(self):
        for t in TEILE:
            if t == "zugang":
                continue
            q = open(os.path.join(APP, t + ".py"), encoding="utf-8").read()
            for muster in NUR_IN_ZUGANG:
                with self.subTest(teil=t, muster=muster):
                    self.assertFalse(muster in q, f"{t}.py prüft selbst ({muster}) – gehört nach zugang.py")

    def test_jeder_bearbeiter_fragt_zugang(self):
        hb = open(os.path.join(APP, "http_basis.py"), encoding="utf-8").read()
        wh = open(os.path.join(APP, "webhook.py"), encoding="utf-8").read()
        self.assertEqual(hb.count('self.zugelassen("verwaltung")'), 2)          # GET und POST der Verwaltungs-API
        for weg in ("ki", "geraet", "anzeige_link", "anzeige", "pult", "webhook"):
            self.assertIn(f'"{weg}"', wh[wh.index("def verteilen"):wh.index("def ablehnen")])

    def _pult(self, rechte, methode, pfad):
        import zugang as ZG
        D.zustand["einstellungen"]["pult"]["zugaenge"] = [dict({"id": "wenig", "name": "Wenig", "fernseher": []}, **rechte)]
        D.pult_sitzungen["t" * 32] = {"zugang": "wenig", "bis": time.time() + 60}
        try:
            return ZG.pruefen(_Anfrage(methode, pfad, {"Cookie": "sc_pult=" + "t" * 32, "X-Pult": "1"}), "pult", pfad)
        finally:
            D.pult_sitzungen.pop("t" * 32, None)

    def test_pult_rechte_je_aktion(self):
        import zugang as ZG
        alt = D.zustand["einstellungen"]["pult"]["zugaenge"]
        try:
            for pfad, recht, mit_code in (("/pult/meldung", "meldung", True), ("/pult/layout", "layout", True),
                                          ("/pult/schalten", "schalten", True), ("/pult/alarm", "alarm", False)):
                with self.subTest(pfad):
                    with self.assertRaises(ZG.Abgelehnt) as f:
                        self._pult({}, "POST", pfad)
                    self.assertEqual((f.exception.code, f.exception.antwort), (403, {"ok": False, "code": "p_recht"} if mit_code else {"ok": False}))
                    self.assertEqual(self._pult({recht: True}, "POST", pfad)["id"], "wenig")
            with self.assertRaises(ZG.Abgelehnt):                   # Notfall auch nur ansehen braucht das Recht
                self._pult({}, "GET", "/pult/alarm")
            self.assertEqual(self._pult({}, "GET", "/pult/liste")["id"], "wenig")   # Liste/Info/Stand: jeder Zugang
            self.assertEqual(self._pult({}, "GET", "/pult/meldung")["id"], "wenig")  # ohne POST keine Aktion (→ 404)
        finally:
            D.zustand["einstellungen"]["pult"]["zugaenge"] = alt

    def test_pult_formularschutz_vor_sitzung(self):
        import zugang as ZG
        with self.assertRaises(ZG.Abgelehnt) as f:
            ZG.pruefen(_Anfrage("POST", "/pult/anmelden", {}), "pult", "/pult/anmelden")
        self.assertEqual(f.exception.code, 403)
        self.assertIsNone(ZG.pruefen(_Anfrage("POST", "/pult/anmelden", {"X-Pult": "1"}), "pult", "/pult/anmelden"))
        with self.assertRaises(ZG.Abgelehnt) as f:
            ZG.pruefen(_Anfrage("GET", "/pult/info", {}), "pult", "/pult/info")
        self.assertEqual(f.exception.code, 401)

    def test_security_md_nennt_ports_und_wege(self):
        s = open(os.path.join(os.path.dirname(HIER), "SECURITY.md"), encoding="utf-8").read()
        for x in ("8080", "8890", "8888", "9090", "19090", "8891", "security/advisories/new", "app/zugang.py",
                  "`/meldung`", "`/pult/…`", "`/mcp`", "`/player/…`", "/anzeige/"):
            with self.subTest(x):
                self.assertIn(x, s)

    def test_verwaltung_nur_mit_kopf(self):
        import zugang as ZG
        self.assertTrue(ZG.pruefen(_Anfrage(kopf={"X-SignageCast": "1"}), "verwaltung"))
        for kopf in ({}, {"X-SignageCast": "0"}, {"X-SignageCast": "1 "}):
            with self.subTest(kopf), self.assertRaises(ZG.Abgelehnt):
                ZG.pruefen(_Anfrage(kopf=kopf), "verwaltung")
        with self.assertRaises(ValueError):                         # unbekannter Weg ist ein Fehler, nie „offen“
            ZG.pruefen(_Anfrage(), "irgendwas")


if __name__ == "__main__":
    unittest.main()
