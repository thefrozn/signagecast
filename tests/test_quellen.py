# Tests für SignageCast – Datenquellen: curl, iCal, Webseite als Bild, CSV-Import und -Filter, Kalender-Symbole (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import calendar, datetime, json, os, re, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # Test-Helfer dienst_ganz, oberflaeche (seit 0.72.2)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
import einstellungen as E   # noqa: E402
import layouts as L         # noqa: E402
import meldung as M         # noqa: E402
import medien as MED        # noqa: E402
import quellen as Q         # noqa: E402
import sicherung as S       # noqa: E402
import streams as ST        # noqa: E402


class Curl(unittest.TestCase):
    def test_kopfzeilen_und_post(self):
        r = Q.aus_curl("curl -s -H 'Authorization: Bearer abc' -H \"Accept: application/json\" 'https://api.example.com/x?a=1' -d '{\"a\":1}'")
        q = r["quelle"]
        self.assertEqual(q["url"], "https://api.example.com/x?a=1")
        self.assertEqual(q["methode"], "POST")
        self.assertTrue(next(k for k in q["kopf"] if k["name"] == "Authorization")["geheim"])
        self.assertFalse(next(k for k in q["kopf"] if k["name"] == "Accept")["geheim"])

    def test_benutzer_wird_basic_und_geheim(self):
        k = Q.aus_curl("curl -u nutzer:pw https://x.org/a")["quelle"]["kopf"][0]
        self.assertEqual(k["wert"], "Basic bnV0emVyOnB3")
        self.assertTrue(k["geheim"])

    def test_ohne_adresse(self):
        with self.assertRaises(Q.Fehler) as f:
            Q.aus_curl("curl -s")
        self.assertEqual(f.exception.code, "curl_adresse")


class ICal(unittest.TestCase):
    def test_wiederholungen_und_ausnahmen(self):
        heute = datetime.date.today()
        start = heute - datetime.timedelta(weeks=1)                 # vergangen; danach heute, +1 Woche (Ausnahme), +2, +3
        aus = heute + datetime.timedelta(weeks=1)
        ics = f"""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:1
SUMMARY:Woche\\, Halle
DTSTART;VALUE=DATE:{start:%Y%m%d}
RRULE:FREQ=WEEKLY;COUNT=5
EXDATE;VALUE=DATE:{aus:%Y%m%d}
END:VEVENT
BEGIN:VEVENT
UID:2
SUMMARY:Abgesagt
STATUS:CANCELLED
DTSTART;VALUE=DATE:{heute + datetime.timedelta(days=3):%Y%m%d}
END:VEVENT
END:VCALENDAR"""
        t = Q.ical_zerlegen(ics, tage=60)["termine"]
        tage = [x["start"] for x in t]
        self.assertTrue(all(x["titel"] == "Woche, Halle" for x in t))
        self.assertNotIn(aus.isoformat(), tage)
        self.assertNotIn((start).isoformat(), tage)                      # vergangen
        self.assertEqual(tage, [(heute + datetime.timedelta(weeks=w)).isoformat() for w in (0, 2, 3)])   # 5 – vergangen – Ausnahme


class Webbild(unittest.TestCase):
    """Seit 0.20: Baustein „Webseite“ im Modus Bildschirmfoto."""

    def test_modus_pruefen(self):
        el = {"id": "w", "typ": "webseite", "optionen": {"url": "https://example.org", "modus": "bild"}}
        self.assertEqual(L.pruefe_layout({"id": "ab", "elemente": [el]})["elemente"][0]["optionen"]["modus"], "bild")
        el["optionen"]["modus"] = "video"
        with self.assertRaises(ValueError):
            L.pruefe_layout({"id": "ab", "elemente": [el]})
        self.assertEqual(L.pruefe_layout({"id": "ab", "elemente": [{"id": "w", "typ": "webseite"}]})["elemente"][0]["optionen"]["modus"], "einbetten")

    def test_faellig_und_bild(self):
        import webbild as WB
        with tempfile.TemporaryDirectory() as d:
            a = {"url": "https://example.org", "breite": 640, "hoehe": 480, "faktor": 1, "alle_min": 5}
            f = WB.Fotograf(d, lambda: [a])
            k = WB.schluessel(a["url"], 640, 480, 1)
            self.assertIsNone(f.bild(a))
            self.assertEqual(f.faellig(a, time.time()), k)                  # noch kein Foto
            open(f.datei(k), "wb").write(b"x")
            self.assertTrue(f.bild(a).startswith(f"/webbild/{k}.png?t="))
            self.assertIsNone(f.faellig(a, time.time()))                     # frisch
            self.assertEqual(f.faellig(a, time.time() + 301), k)             # nach 5 min wieder
            os.remove(f.datei(k))
            f.stand[k] = {"zeit": time.time(), "fehler": "kaputt"}
            self.assertIsNone(f.faellig(a, time.time() + 100))               # nach Fehler 5 min Pause
            self.assertEqual(f.faellig(a, time.time() + 301), k)


class Csv026(unittest.TestCase):
    """Seit 0.26: allgemeiner CSV-Import, Datenquellen aus hochgeladenen Dateien, CSV als Termine für den Kalender."""
    ROH = ("ORT,ORTSTEIL,STANDORT,FRAKTION,TERMIN\n"
           "Musterstadt,Hauptstr. ,,Restmüll,Mi 07.01.2026\n"
           "Musterstadt,Hauptstr. ,Wertstoffhof; Ringstraße 1,Problemmüll,Sa 07.03.2026\n"
           "\n"
           "Musterstadt,Hauptstr. ,,Papiertonne,Do 08.01.2026\n")

    def test_analysieren_erkennt_und_liest_windows_csv(self):
        import csvimport as C
        zitiert = self.ROH.replace("Wertstoffhof; Ringstraße 1", '"Wertstoffhof; Ringstraße 1"')
        for roh, trenner in ((self.ROH.encode("cp1252"), ","), (zitiert.replace(",", ";").encode(), ";"),
                             (zitiert.replace(",", "\t").encode("utf-8-sig"), "tab")):
            a = C.analysieren(roh)
            self.assertEqual((a["optionen"]["trenner"], a["optionen"]["kopfzeile"], a["zeilen"]), (trenner, True, 3))
            self.assertEqual([s["name"] for s in a["spalten"]], ["ORT", "ORTSTEIL", "STANDORT", "FRAKTION", "TERMIN"])
            self.assertEqual(a["spalten"][3]["beispiele"][0], "Restmüll")
        z = C.lesen(self.ROH.encode(), {"trenner": ",", "felder": [{"spalte": 3, "name": "Art"}, {"spalte": 4, "name": "Wann"}]})
        self.assertEqual(z[1], {"Art": "Problemmüll", "Wann": "Sa 07.03.2026"})
        self.assertEqual(len(C.lesen(self.ROH.encode(), {"trenner": ","})[0]), 5)          # ohne Auswahl alle Spalten
        mit = C.lesen(b'Name;Wert\n"M\xc3\xbcller; Hans";"3"\n', {"trenner": ";"})
        self.assertEqual(mit, [{"Name": "Müller; Hans", "Wert": "3"}])
        ohne = C.lesen(b'a;b\n"x;y\n', {"trenner": ";", "anfuehrung": ""})
        self.assertEqual(ohne, [{"a": '"x', "b": "y"}])
        self.assertEqual(C.analysieren(b"1,2\n3,4\n")["spalten"][0]["name"], "Spalte 1")
        for falsch in ({"trenner": "x"}, {"anfuehrung": "*"}, {"kodierung": "ebcdic"}, {"felder": [{"spalte": 0, "name": ""}]},
                       {"felder": [{"spalte": 0, "name": "a"}, {"spalte": 1, "name": "a"}]}):
            with self.assertRaises(M.Meldung):
                C.optionen_pruefen(falsch)
        with self.assertRaises(M.Meldung):
            C.analysieren(b"\n \n")

    def test_datum_und_zeit(self):
        import csvimport as C
        d = datetime.date
        self.assertEqual([C.datum_finden(s) for s in ("Mi 07.01.2026", "2026-01-07", "7.1.26", "07/01/2026", "31.02.2026", "")],
                         [d(2026, 1, 7)] * 4 + [None, None])
        self.assertEqual(C.zeit_finden("Mi 07.01.2026 18:30 Uhr"), datetime.time(18, 30))
        self.assertIsNone(C.zeit_finden("07.01.2026"))

    def test_quelle_aus_datei_mit_terminen(self):
        heute = datetime.date.today()
        tag = lambda n: (heute + datetime.timedelta(days=n)).strftime("%a %d.%m.%Y")
        roh = (f"FRAKTION;TERMIN;ORT\nRestmüll;{tag(-3)};\nBiotonne;{tag(5)};Hof\nPapier;{tag(1)} 07:30;\nkaputt;irgendwann;\n").encode("cp1252")
        alt = Q.DATEIEN
        with tempfile.TemporaryDirectory() as d:
            Q.DATEIEN = d
            try:
                self.assertEqual(Q.datei_art(roh, "abfuhr.csv"), "csv")
                self.assertEqual(Q.datei_art(b"BEGIN:VCALENDAR\r\nEND:VCALENDAR", "x.ics"), "ical")
                h = Q.datei_ablegen(roh)
                self.assertEqual(Q.datei_ablegen(roh), h)
                q = Q.pruefen([{"id": "muell", "art": "csv", "herkunft": "datei", "datei": {"hash": h, "name": "abfuhr.csv"}, "url": "egal",
                                "csv": {"trenner": ";", "felder": [{"spalte": 0, "name": "Art"}, {"spalte": 1, "name": "Datum"}, {"spalte": 2, "name": "Ort"}],
                                        "kalender": {"datum": "Datum", "titel": "Art", "ort": "Ort"}}}])[0]
                self.assertEqual((q["url"], q["herkunft"], q["csv"]["kalender"]["datum"]), ("", "datei", "Datum"))
                daten, _ = Q.Quellen(lambda: {}).abrufen(q)
                self.assertEqual(len(daten["zeilen"]), 4)
                self.assertEqual([t["titel"] for t in daten["termine"]], ["Papier", "Biotonne"])     # vergangene fallen weg, sortiert
                self.assertFalse(daten["termine"][0]["ganztag"])
                self.assertEqual((daten["termine"][1]["start"], daten["termine"][1]["ort"]), ((heute + datetime.timedelta(days=5)).isoformat(), "Hof"))
                # Kalender-Baustein zeigt CSV-Termine wie iCal
                class Qn:
                    stand, verlauf = {}, None
                    daten = staticmethod(lambda qid: daten if qid == "muell" else None)
                api, _ = Q.baustein_werte({"elemente": [{"id": "k", "typ": "kalender", "optionen": {"quelle": "muell", "tage": 3, "anzahl": 4}}]},
                                          Qn, "de", [q])
                self.assertEqual([t["titel"] for t in api["k"]["termine"]], ["Papier"])
                with self.assertRaises(M.Meldung) as f:
                    Q.csv_zerlegen(roh, dict(q["csv"], kalender={"datum": "Art"}))
                self.assertEqual(f.exception.code, "csv_kein_datum")
                for falsch in ({"datei": {"hash": "../etc/passwd"}}, {"art": "bild"}, {"csv": {"trenner": ";"}}):
                    with self.assertRaises(M.Meldung):
                        Q.pruefen([dict({"id": "muell", "art": "csv", "herkunft": "datei", "datei": {"hash": h},
                                         "csv": {"felder": [{"spalte": 0, "name": "a"}]}}, **falsch)])
                os.utime(os.path.join(d, h), (1, 1))
                Q.dateien_aufraeumen({h})
                self.assertTrue(os.path.exists(os.path.join(d, h)))
                Q.dateien_aufraeumen(set())
                self.assertFalse(os.path.exists(os.path.join(d, h)))
                with self.assertRaises(M.Meldung):
                    Q.datei_lesen(h)
            finally:
                Q.DATEIEN = alt

    def test_kalender_nur_mit_terminen(self):                      # seit 0.26.1
        el = {"id": "k", "typ": "kalender", "optionen": {"quelle": "muell", "tage": 3}}
        self.assertFalse(L.pruefe_layout({"id": "ab", "elemente": [el]})["elemente"][0]["optionen"]["nur_mit_terminen"])
        el["optionen"]["nur_mit_terminen"] = True
        self.assertTrue(L.pruefe_layout({"id": "ab", "elemente": [el]})["elemente"][0]["optionen"]["nur_mit_terminen"])
        js = open(os.path.join(os.path.dirname(__file__), "..", "www", "seite.js"), encoding="utf-8").read()
        self.assertIn("termine.length > 0 || !o.nur_mit_terminen", js)

    def test_alte_quellen_bleiben_gueltig(self):
        q = Q.pruefen([{"id": "news", "art": "rss", "url": "https://example.org/rss"}])[0]
        self.assertEqual((q["herkunft"], "datei" in q, "csv" in q), ("url", False, False))


class CsvFilter027(unittest.TestCase):
    """Seit 0.27: Zeilenfilter im CSV-Import (alle Regeln müssen zutreffen), auch für die Termine des Kalenders."""
    ROH = Csv026.ROH

    def test_regeln(self):
        import csvimport as C
        z = {"STANDORT": " ", "FRAKTION": "Restmüll"}
        self.assertTrue(C.passt(z, [{"feld": "STANDORT", "regel": "leer", "wert": ""}]))
        self.assertTrue(C.passt(z, [{"feld": "FRAKTION", "regel": "enthaelt", "wert": "rest"}]))
        self.assertFalse(C.passt(z, [{"feld": "FRAKTION", "regel": "enthaelt_nicht", "wert": "MÜLL"}]))
        self.assertTrue(C.passt(z, [{"feld": "FRAKTION", "regel": "gleich", "wert": " restmüll "},
                                    {"feld": "STANDORT", "regel": "ungleich", "wert": "x"}]))
        self.assertFalse(C.passt(z, [{"feld": "STANDORT", "regel": "nicht_leer", "wert": ""}]))
        with self.assertRaises(Exception):
            C.filter_pruefen([{"feld": "FRAKTION", "regel": "ungefähr"}])
        with self.assertRaises(Exception):
            C.optionen_pruefen({"felder": [{"spalte": 3, "name": "FRAKTION"}], "filter": [{"feld": "ORT", "regel": "leer"}]})
        self.assertEqual(C.filter_pruefen([{"feld": "A", "regel": "leer", "wert": "weg"}])[0]["wert"], "")

    def test_lesen_und_analysieren_mit_filter(self):
        import csvimport as C
        o = {"trenner": ",", "anfuehrung": '"', "kopfzeile": True, "kodierung": "auto",
             "felder": [{"spalte": 2, "name": "STANDORT"}, {"spalte": 3, "name": "FRAKTION"}, {"spalte": 4, "name": "TERMIN"}],
             "filter": [{"feld": "STANDORT", "regel": "leer", "wert": ""}]}
        self.assertEqual([z["FRAKTION"] for z in C.lesen(self.ROH.encode(), o)], ["Restmüll", "Papiertonne"])
        a = C.analysieren(self.ROH.encode(), o)
        self.assertEqual((a["zeilen"], a["treffer"], len(a["vorschau"])), (3, 2, 2))
        a = C.analysieren(self.ROH.encode(), dict(o, filter=[{"feld": "GIBTSNICHT", "regel": "leer"}]))
        self.assertNotIn("treffer", a)                       # unbekanntes Feld zählt in der Vorschau nicht
        self.assertNotIn("treffer", C.analysieren(self.ROH.encode(), {}))

    def test_termine_gefiltert(self):
        import datetime
        heute = datetime.date.today()
        roh = "".join(f"Musterstadt,{'Wertstoffhof' if i % 2 else ''},{'Sperrmüll' if i % 2 else 'Restmüll'},"
                      f"{(heute + datetime.timedelta(days=i)).strftime('%d.%m.%Y')}\n" for i in range(1, 5))
        o = {"trenner": ",", "anfuehrung": '"', "kopfzeile": False, "kodierung": "auto",
             "felder": [{"spalte": 1, "name": "STANDORT"}, {"spalte": 2, "name": "FRAKTION"}, {"spalte": 3, "name": "TERMIN"}],
             "filter": [{"feld": "STANDORT", "regel": "leer"}], "kalender": {"datum": "TERMIN", "titel": "FRAKTION"}}
        q = Q.pruefen([{"id": "muell", "art": "csv", "herkunft": "datei", "datei": {"hash": "0123456789abcdef", "name": "a.csv"}, "csv": o}])[0]
        self.assertEqual(q["csv"]["filter"], [{"feld": "STANDORT", "regel": "leer", "wert": ""}])
        d = Q.csv_zerlegen(roh.encode(), q["csv"])
        self.assertEqual([t["titel"] for t in d["termine"]], ["Restmüll", "Restmüll"])
        self.assertEqual(Q.pruefen([{"id": "alt", "art": "csv", "herkunft": "datei", "datei": {"hash": "0123456789abcdef", "name": "a.csv"},
                                     "csv": dict(o, filter=None)}])[0]["csv"]["filter"], [])

    def test_verwaltung_hat_filter(self):
        js = open(os.path.join(os.path.dirname(__file__), "..", "cockpit", "signagecast", "csvimport.js"), encoding="utf-8").read()
        for s in ("cFNeu", "cFFeld", "cFRegel", "cFWert", "filterBereinigen", "enthaelt_nicht"):
            self.assertIn(s, js)


class KalenderSymbole028(unittest.TestCase):
    """Seit 0.28: Kalender-Baustein als reine Symbole (z. B. Mülltonne), Regeln „Titel enthält“ -> Symbol/Farbe."""

    def el(self, **o):
        return L.pruefe_layout({"id": "ab", "elemente": [{"id": "m", "typ": "kalender", "x": 46, "y": 0, "w": 2, "h": 2, "optionen": o}]})["elemente"][0]

    def test_standard_bleibt_liste(self):
        e = self.el(quelle="muell")
        self.assertEqual((e["optionen"]["ansicht"], e["optionen"]["symbole"], e["optionen"]["ohne_symbol"], e["optionen"]["wann"]),
                         ("liste", [], "mdi-calendar", True))
        self.assertEqual((e["w"], e["h"]), (6, 3))                 # Liste: Mindestgröße wie bisher

    def test_symbole_pruefen(self):
        e = self.el(quelle="muell", ansicht="symbole", ohne_symbol="", symbole=[
            {"text": " Rest ", "icon": "mdi-trash-can", "farbe": "#9e9e9e"}, {"text": "", "icon": "mdi-leaf"},
            {"text": "Bio", "icon": "", "farbe": ""}])
        self.assertEqual(e["optionen"]["symbole"], [{"text": "Rest", "icon": "mdi-trash-can", "farbe": "#9e9e9e"},
                                                     {"text": "Bio", "icon": "mdi-calendar", "farbe": ""}])
        self.assertEqual(e["optionen"]["ohne_symbol"], "")
        self.assertEqual((e["x"], e["w"], e["h"]), (46, 2, 2))   # Symbol darf klein in die Ecke
        for falsch in ({"ansicht": "kacheln"}, {"symbole": [{"text": "x", "icon": "fa-trash"}]}, {"symbole": [{"text": "x", "farbe": "rot"}]}):
            with self.assertRaises(Exception):
                self.el(**falsch)
        self.assertEqual(len(self.el(symbole=[{"text": str(i)} for i in range(20)])["optionen"]["symbole"]), 12)

    def test_seite_und_verwaltung(self):
        basis = os.path.join(os.path.dirname(__file__), "..")
        js = open(os.path.join(basis, "www", "seite.js"), encoding="utf-8").read()
        for s in ('o.ansicht === "symbole"', "gesehen.has(icon + farbe)", "o.ohne_symbol"):
            self.assertIn(s, js)
        lj = __import__("oberflaeche").layout_js()
        for s in ("symListe", "symVorlage", "SYM_VORSCHLAG", 'ansicht: ["liste", "symbole"]'):
            self.assertIn(s, lj)
        css = open(os.path.join(basis, "www", "mdi", "css", "materialdesignicons.min.css"), encoding="utf-8").read()
        import re
        for icon in re.findall(r'"(mdi-[a-z0-9-]+)"', lj[lj.index("SYM_VORSCHLAG"):lj.index("const QUELL_ARTEN")]):
            self.assertIn("." + icon + ":", css, icon)       # alle Vorschläge gibt es in der eingebauten Schrift


class Datenquellen057(unittest.TestCase):
    """Seit 0.57: Datenquellen als Liste mit letztem Wert, Seitenfeld und Assistent."""

    def test_kurzwert(self):
        self.assertIsNone(Q.kurzwert(None))
        self.assertEqual(Q.kurzwert({"bitcoin": {"eur": 81234}}), {"pfad": "bitcoin.eur", "text": "81234"})
        self.assertEqual(Q.kurzwert({"titel": "t", "eintraege": [{"titel": "A"}, {"titel": "B"}]}), {"n": 2, "liste": "eintraege", "text": "A"})
        self.assertEqual(Q.kurzwert({"termine": [{"titel": "Neujahr", "start": "2027-01-01"}]})["text"], "2027-01-01 Neujahr")
        self.assertEqual(Q.kurzwert({"zeilen": [{"a": "", "b": "Pommes"}]})["text"], "Pommes")
        self.assertEqual(Q.kurzwert({"zeilen": []}), {"n": 0, "liste": "zeilen", "text": ""})
        self.assertEqual(Q.kurzwert("\n  erste Zeile\nzweite"), {"text": "erste Zeile"})
        self.assertEqual(Q.kurzwert({"bild": b"x" * 4096, "typ": "image/png", "groesse": 4096}), {"text": "image/png, 4 KB"})
        self.assertEqual(Q.kurzwert({"a": "x" * 200})["text"], "x" * 80)
        self.assertEqual(Q.kurzwert({"timestamp": "2026-11-18T06:45", "value": 151, "ok": True}), {"pfad": "value", "text": "151"})   # Zahl vor Text
        self.assertEqual(Q.kurzwert({"ok": True, "name": "x"}), {"pfad": "name", "text": "x"})
        tief = cur = {}
        for _ in range(20):
            cur["k"] = {}; cur = cur["k"]
        self.assertEqual(Q.kurzwert(tief), {"text": ""})          # zu tief: kein Absturz

    def test_status_mit_kurzwert(self):
        qn = Q.Quellen(lambda: {"quellen": [{"id": "a", "art": "json"}, {"id": "b", "art": "rss"}]})
        qn.stand["a"] = {"daten": {"wert": 5}, "abruf": 1}
        st = qn.status()
        self.assertEqual(st["a"]["kurz"], {"pfad": "wert", "text": "5"})
        self.assertIsNone(st["b"]["kurz"])

    def test_oberflaeche(self):
        js = open(os.path.join(os.path.dirname(__file__), "..", "cockpit", "signagecast", "quellen.js"), encoding="utf-8").read()
        for f in ("quelleBenutzt", "quelleAssistent", "quelleDetails", "quelleFormular"):
            self.assertIn(f"function {f}(", js)
        for a in Q.ARTEN:                                         # jede Art hat eine Kachel im Assistenten
            self.assertRegex(js, rf"\n\s+{a}: \[\"")
        for f in ("pfadWaehlen", "baumZeigen"):                  # vom Layout-Editor benutzt
            self.assertIn(f"function {f}(", js)


class NichtAnDenServerSelbst(unittest.TestCase):
    """Sprint 7 (S1): Eine Datenquelle durfte 127.0.0.1 abfragen – mit dem Kopf X-SignageCast: 1 erreichte sie die
    Verwaltungs-API des Datendiensts (8080). So machte sich ein Konto „Inhalte“ zum Verwalter. Loopback ist gesperrt,
    auch über eine Weiterleitung."""
    def test_loopback_gesperrt(self):
        import http.server, threading
        class A(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(b'{"geheim": 1}')
            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), A)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            for host in ("127.0.0.1", "localhost"):
                with self.subTest(host=host), self.assertRaises(Q.Fehler):
                    Q.holen({"url": f"http://{host}:{srv.server_address[1]}/api/konten", "kopf": [], "methode": "GET", "art": "json"})
        finally:
            srv.shutdown()

    def test_weiterleitung_auf_loopback_gesperrt(self):
        import urllib.request
        anf = urllib.request.Request("https://example.org/a", headers={"Authorization": "x"})
        with self.assertRaises(Q.Fehler):
            Q._Weiterleitung().redirect_request(anf, None, 302, "Found", {}, "http://127.0.0.1:8080/api/konten")


class GeheimeKopfzeilenNurZumEigenenHost(unittest.TestCase):
    """Sprint 7 (S4): Kopfzeilen einer Quelle (z. B. Authorization) gingen bei Bild-Adressen eines anderen Hosts und bei
    Weiterleitungen auf einen anderen Host mit."""
    Q_ = {"id": "aa", "url": "https://api.example.org/x", "kopf": [{"name": "Authorization", "wert": "Bearer geheim"}],
          "methode": "GET", "art": "json", "intervall_s": 60}

    def test_weiterleitung_auf_fremden_host_ohne_kopfzeilen(self):
        import urllib.request
        anf = urllib.request.Request("https://api.example.org/a", headers={"Authorization": "Bearer geheim", "User-Agent": Q.UA})
        neu = Q._Weiterleitung().redirect_request(anf, None, 302, "Found", {}, "https://cdn.example.net/b")
        self.assertNotIn("Authorization", neu.headers)
        gleich = Q._Weiterleitung().redirect_request(anf, None, 302, "Found", {}, "https://api.example.org/c")
        self.assertIn("Authorization", gleich.headers)
        for ziel in ("http://api.example.org/c", "https://api.example.org:8443/c"):   # Review: Klartext, anderer Dienst
            with self.subTest(ziel=ziel):
                self.assertNotIn("Authorization", Q._Weiterleitung().redirect_request(anf, None, 302, "Found", {}, ziel).headers)

    def test_bild_eines_fremden_hosts_ohne_kopfzeilen(self):
        gesehen = []
        alt = Q.holen
        Q.holen = lambda q, url=None, max_bytes=None: (gesehen.append((url, q["kopf"])), (b"x", "image/png"))[1]
        try:
            qs = Q.Quellen(lambda: {})
            qs.bild_aus_url(self.Q_, "https://cdn.example.net/bild.png")
            qs.bild_aus_url(self.Q_, "https://api.example.org/bild.png")
            qs.bild_aus_url(self.Q_, "http://api.example.org/bild2.png")
        finally:
            Q.holen = alt
        self.assertEqual(gesehen[0][1], [])
        self.assertEqual(gesehen[1][1], self.Q_["kopf"])
        self.assertEqual(gesehen[2][1], [])                     # gleicher Name, aber http: kein Schlüssel im Klartext


if __name__ == "__main__":
    unittest.main()
