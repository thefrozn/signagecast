# Tests für SignageCast – Einstellungen, Übersetzungen und Menü, Sicherung, Protokoll, Verlauf, Zugang zur Verwaltung (seit 0.72.3 aus test_kern.py, Inhalt unverändert).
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


class PfadeUndVorlagen(unittest.TestCase):
    D = {"a": {"b": [{"c": 1.5}, {"c": "2,25"}]}, "liste": ["x", "y"]}

    def test_pfade(self):
        self.assertEqual(Q.wert_bei(self.D, "a.b[0].c"), 1.5)
        self.assertEqual(Q.wert_bei(self.D, "a.b.1.c"), "2,25")
        self.assertEqual(Q.wert_bei(self.D, "liste[1]"), "y")
        self.assertEqual(Q.wert_bei(self.D, "a.b.length"), 2)
        self.assertIsNone(Q.wert_bei(self.D, "fehlt.x"))

    def test_vorlage_mit_format(self):
        self.assertEqual(Q.fuellen("{a.b[0].c} € / {liste[0]}", "q", lambda q: self.D, nachkomma=2), "1,50 € / x")
        self.assertEqual(Q.fuellen("{qq:a.b[1].c} cm", None, lambda q: self.D, nachkomma=1, faktor=100), "225,0 cm")

    def test_tausender(self):
        self.assertEqual(Q.formatieren(71654, 0), "71.654")
        self.assertEqual(Q.formatieren(1234.5, 1, sprache="en"), "1,234.5")


class Geheimnisse(unittest.TestCase):
    def test_maskieren_und_zurueck(self):
        qs = Q.pruefen([{"id": "kamera", "url": "rtsp://u:pw@cam/x", "art": "video",
                         "kopf": [{"name": "X-Key", "wert": "geheim1", "geheim": True}]}])
        m = Q.maskieren(qs)
        self.assertNotIn("geheim1", json.dumps(m))
        self.assertNotIn(":pw@", json.dumps(m))
        zurueck = Q.demaskieren(json.loads(json.dumps(m)), qs)
        self.assertEqual(zurueck[0]["kopf"][0]["wert"], "geheim1")
        self.assertIn(":pw@", zurueck[0]["url"])
        self.assertEqual(Q.ohne_geheimnisse(qs)[0]["kopf"][0]["wert"], "")


class Sicherung(unittest.TestCase):
    def test_passwortregeln(self):
        for schlecht, code in (("kurz", "sich_pw_kurz"), ("passwortpasswort", "sich_pw_schwach")):
            with self.assertRaises(M.Meldung) as f:
                S.passwort_pruefen(schlecht)
            self.assertEqual(f.exception.code, code)
        S.passwort_pruefen("Correct-Horse#Battery9")
        S.passwort_pruefen("eine sehr lange passphrase ohne ziffern")

    @unittest.skipIf(S.pyzipper is None, "python3-pyzipper fehlt")
    def test_aes_zip(self):
        man = json.dumps({"art": S.ART}).encode()
        roh = S.erstellen({"manifest.json": man, "geheim.txt": b"GEHEIM"}, "Correct-Horse#Battery9")
        self.assertNotIn(b"GEHEIM", roh)
        self.assertEqual(S.lesen(roh, "Correct-Horse#Battery9")["geheim.txt"], b"GEHEIM")
        for pw, code in ((None, "sich_pw_fehlt"), ("Falsch-Falsch#123", "sich_pw_falsch")):
            with self.assertRaises(M.Meldung) as f:
                S.lesen(roh, pw)
            self.assertEqual(f.exception.code, code)


class EinstellungenUndLayouts(unittest.TestCase):
    def test_standard_hat_layout(self):
        e = E.pruefen({})
        self.assertTrue(e["layouts"])
        self.assertEqual(e["fernseher"][0]["layout"], e["layouts"][0]["id"])
        self.assertEqual(e["updates"]["system"], "melden")

    def test_alle_bausteine_pruefbar(self):
        el = [{"id": f"e{i}", "typ": t, "x": 0, "y": 0, "w": 10, "h": 6} for i, t in enumerate(L.TYPEN)]
        l = L.pruefe_layout({"id": "test", "name": "Test", "elemente": el})
        self.assertEqual(len(l["elemente"]), len(L.TYPEN))

    def test_bedingung_auf_datenquelle(self):
        l = L.pruefe_layout({"id": "test", "elemente": [{"id": "a", "typ": "text", "bedingung": {"quelle": "pegel", "pfad": "value", "op": ">", "wert": "1"}}]})
        self.assertEqual(l["elemente"][0]["bedingung"]["quelle"], "pegel")

    def test_karussell_und_zeitplan(self):
        ls = [{"id": i, "elemente": []} for i in ("aa", "bb", "cc")]
        tv = {"layout": "aa", "zeitplan": [{"von": "22:00", "bis": "06:00", "layout": "schwarz"}],
              "karussell": {"aktiv": True, "layouts": ["aa", "bb"], "minuten": 10}}
        self.assertEqual(L.aktuelles_layout(tv, ls, "12:05")["id"], "aa")
        self.assertEqual(L.aktuelles_layout(tv, ls, "12:15")["id"], "bb")
        self.assertEqual(L.aktuelles_layout(tv, ls, "12:25")["id"], "aa")
        self.assertTrue(L.aktuelles_layout(tv, ls, "23:00").get("schwarz"))         # Zeitplan hat Vorrang
        tv["karussell"]["aktiv"] = False
        self.assertEqual(L.aktuelles_layout(tv, ls, "12:15")["id"], "aa")

    def test_medien_und_fernseher_standard(self):
        e = E.pruefen({"medien": [{"id": "m1ab", "name": "Bild", "art": "bild", "datei": "0123456789abcdef.jpg", "dauer_s": 10}]})
        self.assertEqual(e["medien"][0]["dauer_s"], 10)
        t = e["fernseher"][0]
        self.assertEqual((t["video_quelle"], t["medien_alle"], t["karussell"]["aktiv"]), ("youtube", 3, False))
        with self.assertRaises(E.Fehler):
            E.pruefen({"medien": [{"id": "m1ab", "art": "bild", "datei": "../../etc/passwd"}]})

    def test_webhook_schluessel(self):
        self.assertEqual(E.pruefen({})["webhook"], {"aktiv": False, "token": ""})
        e = E.pruefen({"webhook": {"aktiv": 1, "token": "Ab_9-xY"}})
        self.assertEqual(e["webhook"], {"aktiv": True, "token": "Ab_9-xY"})
        with self.assertRaises(E.Fehler):
            E.pruefen({"webhook": {"token": "mit leerzeichen"}})

    def test_benachrichtigung(self):
        b = E.pruefen({})["benachrichtigung"]
        self.assertFalse(b["telegram"]["aktiv"] or b["email"]["aktiv"] or b["ha"]["aktiv"])
        e = E.pruefen({"benachrichtigung": {"telegram": {"aktiv": True, "token": "123456:" + "A" * 35, "chat_id": "-100123"},
                                            "email": {"port": "465", "sicherheit": "ssl", "empfaenger": "a@b.de, c@d.de"},
                                            "ha": {"dienst": "notify.mobile_app_handy"}, "ereignisse": {"ha": False, "x": True}}})["benachrichtigung"]
        self.assertEqual((e["email"]["port"], e["ereignisse"]["ha"], "x" in e["ereignisse"]), (465, False, False))
        for falsch in ({"telegram": {"token": "kein token"}}, {"ha": {"dienst": "light.turn_on"}}, {"email": {"empfaenger": "x"}}):
            with self.assertRaises(E.Fehler):
                E.pruefen({"benachrichtigung": falsch})

    def test_assistent_nur_bei_neuinstallation(self):
        self.assertFalse(E.pruefen({})["assistent_fertig"])
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"sprache": "de"}, f)
        alt, E.PFAD = E.PFAD, f.name
        try:
            self.assertTrue(E.laden()["assistent_fertig"])           # vorhandene Einrichtung ohne Schlüssel
            E.PFAD = f.name + ".fehlt"
            self.assertFalse(E.laden()["assistent_fertig"])          # Neuinstallation
        finally:
            E.PFAD = alt; os.remove(f.name)

    def test_kodierung_je_fernseher(self):
        t = E.pruefen({})["fernseher"][0]
        self.assertEqual((t["encoder"], t["preset"], t["tune"], t["bframes"]), ("auto", "veryfast", "zerolatency", 0))
        t = E.pruefen({"fernseher": [{"id": "tv", "encoder": "nvenc", "preset": "medium", "tune": "keins", "bframes": 2}]})["fernseher"][0]
        self.assertEqual((t["encoder"], t["preset"], t["tune"], t["bframes"]), ("nvenc", "medium", "keins", 2))
        t = E.pruefen({"fernseher": [{"id": "tv", "encoder": "amf", "preset": "slow", "tune": "film"}]})["fernseher"][0]
        self.assertEqual((t["encoder"], t["preset"], t["tune"]), ("auto", "veryfast", "zerolatency"))
        with self.assertRaises(E.Fehler):
            E.pruefen({"fernseher": [{"id": "tv", "bframes": 5}]})

    def test_video_args(self):
        import hardware as HW
        self.assertIn("libx264 -preset fast -pix_fmt yuv420p -bf 1", HW.video_args("software", "h264", 1920, 1080, "fast", "keins", 1))
        self.assertIn("-tune zerolatency", HW.video_args("software", "h264", 1920, 1080))
        v = HW.video_args("vaapi", "h265", 3840, 2160, "medium", "keins", 2)
        self.assertIn("scale_vaapi=w=3840:h=2160", v)
        self.assertIn("hevc_vaapi -profile:v main -bf 2", v)
        self.assertNotIn("preset", v)
        self.assertIn("h264_qsv -profile:v high -preset faster -async_depth 1 -bf 0", HW.video_args("qsv", "h264", 3840, 2160))
        n = HW.video_args("nvenc", "h265", 1920, 1080, "ultrafast", "zerolatency", 0)
        self.assertIn("hevc_nvenc -profile:v main -preset p1 -tune ull", n)
        for enc in HW.ENCODER[1:]:            # keine Zeichen, die die .env-Datei (sh) stören
            for pr in HW.PRESETS:
                self.assertNotRegex(HW.video_args(enc, "h264", 1920, 1080, pr, "keins", 4), r"[\"'$`\\;]")

    def test_codec_je_fernseher(self):
        self.assertEqual(E.pruefen({})["fernseher"][0]["codec"], "auto")
        t = E.pruefen({"fernseher": [{"id": "tv", "codec": "h264"}]})["fernseher"][0]
        self.assertEqual(t["codec"], "h264")
        self.assertEqual(E.pruefen({"fernseher": [{"id": "tv", "codec": "vp9"}]})["fernseher"][0]["codec"], "auto")

    def test_pult_zugaenge_und_passwort(self):
        import durchsage as DS
        h = DS.passwort_hash("geheim123")
        self.assertTrue(DS.passwort_ok("geheim123", h)); self.assertFalse(DS.passwort_ok("falsch", h))
        p = E.pruefen({"pult": {"zugaenge": [{"id": "rezep1", "name": "Rezeption", "passwort": h, "fernseher": ["tv", "../x"]}],
                                "stimme": "ramona", "dauer_s": 120}})["pult"]
        self.assertEqual((p["zugaenge"][0]["fernseher"], p["stimme"]), (["tv"], "kerstin"))
        import durchsage as DS                                   # seit 0.69.4: englische Stimmen, Liste überall gleich
        self.assertEqual(set(DS.STIMMEN), set(E.STIMMEN))
        self.assertEqual({k for k, v in DS.STIMMEN.items() if v["sprache"] == "en"}, {"ljspeech", "joe"})
        for k, v in DS.STIMMEN.items():
            self.assertTrue(v["pfad"].startswith(v["sprache"] + "/"), k)
            self.assertRegex(v["onnx"] + v["json"], r"^[0-9a-f]{128}$")
        self.assertEqual(E.zusammenfuehren(E.STANDARD, {"pult": {"stimme": "joe"}})["pult"]["stimme"], "joe")
        with self.assertRaises(E.Fehler):
            E.pruefen({"pult": {"dauer_s": 5000}})
        with self.assertRaises(E.Fehler):
            E.pruefen({"pult": {"zugaenge": [{"id": "rezep1", "passwort": "klartext"}]}})

    def test_meldung_mit_code_parameter(self):                              # Fehler aus 0.11.3
        m = M.Meldung("http", code=404, grund="Not Found")
        self.assertEqual((m.code, str(m)), ("http", "HTTP 404 Not Found"))


class Uebersetzungen(unittest.TestCase):
    """Seit 0.19.3: Prüfmeldungen tragen eine Kennung, jede Kennung hat einen englischen Text in der Verwaltung."""

    def test_layoutfehler_mit_innerer_meldung(self):
        with self.assertRaises(E.Fehler) as f:
            E.pruefen({"layouts": [{"id": "ab", "name": "Flur", "thema": {"schema": "bunt"}}]})
        m = M.als_dict(f.exception)
        self.assertEqual((m["code"], m["p"]["name"], m["innen"]["code"]), ("e_layout", "Flur", "l_schema"))
        self.assertEqual(m["text"], "Layout Flur: Schema hell, dunkel oder gedimmt")

    def test_bereich(self):
        with self.assertRaises(E.Fehler) as f:
            E.pruefen({"standort": {"breite": 200}})
        self.assertEqual(f.exception.code, "e_bereich")

    def test_jede_kennung_englisch(self):
        js = __import__("oberflaeche").tv_js()
        en = js[js.index("meldung: {", js.index("Meldungen des Dienstes nach Kennung")):]
        fehlt = [k for k in M.DE if not re.search(r"\b" + k + r":", en[:en.index("\n    },")])]
        self.assertEqual(fehlt, [])

    def test_menue_vollstaendig(self):
        """Seit 0.49, seit 0.65 nach docs/UI-RULES.md: jede Seite im Menü, in den Kacheln und im Kopf hat eine Funktion und einen
        Namen in beiden Sprachen; höchstens 7 Hauptpunkte außer Übersicht und Einstellungen, höchstens 2 Ebenen; alte Adressen zeigen auf Seiten."""
        js = __import__("oberflaeche").tv_js()
        def gruppen(name):
            teil = js[js.index(f"const {name} = ["):js.index("]]];", js.index(f"const {name} = [")) + 4]
            return [(b, re.findall(r'"([a-z]+)"', l)) for b, l in re.findall(r'\["([a-z]+)", \[([^\]]*)\]\]', teil)]
        bereiche, kacheln = gruppen("BEREICHE"), gruppen("KACHELN")
        self.assertEqual([b for b, _ in bereiche][0], "uebersicht")
        self.assertEqual([b for b, _ in bereiche][-1], "einstellungen")
        self.assertLessEqual(len(bereiche) - 2, 7)
        neben = re.findall(r'"([a-z]+)"', js[js.index("const NEBEN = ["):js.index("]", js.index("const NEBEN = ["))])
        unter = dict(re.findall(r'(\w+): "(\w+)"', js[js.index("const UNTER = {"):js.index("}", js.index("const UNTER = {"))]))
        seiten = {s for _, l in bereiche + kacheln for s in l} | set(neben) | set(unter)
        funk = js[js.index("const SEITEN = {"):js.index("\n// ", js.index("const SEITEN = {"))]   # bis zum nächsten Abschnitt
        for sprache, start in (("de", "  de: {"), ("en", "  en: {")):
            t = js[js.index(start):]
            reiter = t[t.index("reiter: {"):t.index("}", t.index("reiter: {"))]
            ber = t[t.index("bereiche: {"):t.index("}", t.index("bereiche: {"))]
            satz = t[t.index("satz: {"):t.index("}", t.index("satz: {"))]
            self.assertEqual([s for s in sorted(seiten) if not re.search(r"\b" + s + r":", reiter)], [], sprache)
            self.assertEqual([b for b, _ in bereiche if not re.search(r"\b" + b + r":", ber)], [], sprache)
            self.assertEqual([k for k, _ in kacheln if not re.search(r"\b" + k + r":", satz)], [], sprache)
        self.assertEqual([s for s in sorted(seiten) if not re.search(r"\b" + s + r"[:,]", funk)], [])
        self.assertEqual([k for k, _ in kacheln if f"{k}:" not in js[js.index("const SYMBOL = {"):js.index("};", js.index("const SYMBOL = {"))]], [])
        alt = dict(re.findall(r'(\w+): "(\w+)"', js[js.index("const ALT = {"):js.index("};", js.index("const ALT = {"))]))
        self.assertEqual([z for z in alt.values() if z not in seiten], [])
        self.assertEqual([z for z in unter.values() if z not in seiten], [])
        # Seiten erscheinen genau einmal (Menü oder Kacheln), keine Seite ist zugleich alte Adresse
        alle = [s for _, l in bereiche + kacheln for s in l]
        self.assertEqual(len(alle), len(set(alle)))
        self.assertEqual(set(alt) & seiten, set())

    def test_benachrichtigung_beide_sprachen(self):
        import benachrichtigung as BN
        self.assertEqual(set(BN.TEXTE["de"]), set(BN.TEXTE["en"]))
        self.assertEqual(BN.texte("en", "ausfall", tv="Flur")[0], "SignageCast: “Flur” failed")
        self.assertEqual(BN.texte("xx", "test", version="1", host="h")[0], "SignageCast: test")


class Protokoll038(unittest.TestCase):
    """Seit 0.38: Änderungsprotokoll (ohne Werte) und Layout-Versionen (je Layout 10, gelöschte zurückholen)."""

    def test_protokoll_begrenzt_und_einspielen(self):
        import protokoll as PR
        d = tempfile.mkdtemp()
        p = PR.Protokoll(os.path.join(d, "p.json"))
        for i in range(PR.MAX + 5):
            p.eintragen("anna", "verwaltung", "einstellungen", f"x{i}")
        self.assertEqual(len(p.liste()), PR.MAX)
        self.assertEqual(p.liste()[0]["detail"], f"x{PR.MAX + 4}")
        self.assertEqual(PR.Protokoll(os.path.join(d, "p.json")).liste(1)[0]["detail"], f"x{PR.MAX + 4}")
        p.eintragen("<script>", "pult", "x")
        self.assertEqual(p.liste(1)[0]["wer"], "?")
        q = PR.Protokoll(os.path.join(d, "q.json"))
        q.eintragen("bob", "pult", "durchsage")
        q.einspielen(p.als_bytes())
        self.assertEqual(len(q.liste()), PR.MAX)

    def test_versionen(self):
        import protokoll as PR
        d = tempfile.mkdtemp()
        v = PR.Versionen(os.path.join(d, "v.json"))
        a = L.pruefe_layout({"id": "aa", "name": "A", "elemente": [{"id": "u", "typ": "uhr"}]})
        b = L.pruefe_layout({"id": "bb", "name": "B", "elemente": []})
        self.assertEqual(v.merken([a, b], [a, b], "x"), ([], [], []))           # unverändert: nichts aufheben
        a2 = dict(a, name="A2")
        self.assertEqual(v.merken([a, b], [a2, b], "anna"), (["A2"], [], []))
        self.assertEqual(v.liste("aa")[0]["wer"], "anna")
        self.assertEqual(v.holen("aa", 0)["name"], "A")
        for i in range(12):
            v.merken([dict(a2, name=f"n{i}")], [dict(a2, name=f"n{i + 1}")], "x")
        self.assertEqual(len(v.liste("aa")), PR.VERSIONEN_MAX)
        self.assertEqual(v.merken([a2, b], [a2], "x"), ([], ["B"], []))           # gelöscht -> zurückholbar
        self.assertEqual([g["id"] for g in v.geloeschte()], ["bb"])
        self.assertEqual(v.holen("bb", 0)["name"], "B")
        v.merken([a2], [a2, b], "x")                                              # wiederhergestellt
        self.assertEqual(v.geloeschte(), [])
        w = PR.Versionen(os.path.join(d, "v.json"))
        self.assertEqual(len(w.liste("aa")), PR.VERSIONEN_MAX)
        with self.assertRaises(KeyError):
            w.holen("aa", 99)
        for i in range(PR.GELOESCHT_MAX + 3):                                     # gelöschte begrenzt
            x = L.pruefe_layout({"id": f"z{i:02d}", "name": f"z{i}", "elemente": []})
            w.merken([x], [], "x")
        self.assertEqual(len(w.geloeschte()), PR.GELOESCHT_MAX)


class Dienst038(unittest.TestCase):
    """Seit 0.38: Pult-Layout vor dem Zeitplan, Ersatz bei Internet-Ausfall, Protokoll aus der Verwaltung ohne Werte."""

    def test_pult_rechte_einstellung(self):
        z = E.pruefen({"pult": {"zugaenge": [{"id": "abcd", "name": "Empfang", "meldung": 1, "schalten": True}]}})["pult"]["zugaenge"][0]
        self.assertEqual((z["meldung"], z["layout"], z["schalten"], z["alarm"]), (True, False, True, False))

    def test_layout_vorrang(self):
        from dienst_ganz import D
        e = E.pruefen({"layouts": [L.standard(), L.vorlagen()[-1]],
                       "fernseher": [{"id": "tv", "layout": "standard", "zeitplan": [{"von": "00:00", "bis": "23:59", "layout": "schwarz"}]}]})
        t = e["fernseher"][0]
        self.assertTrue(D.layout_fuer(t, e["layouts"]).get("schwarz"))
        D.layout_vorrang["tv"] = {"layout": "nacht", "bis": time.time() + 60, "von": "Empfang"}
        try:
            self.assertEqual(D.layout_fuer(t, e["layouts"])["id"], "nacht")
            D.layout_vorrang["tv"]["bis"] = time.time() - 1                      # abgelaufen
            self.assertTrue(D.layout_fuer(t, e["layouts"]).get("schwarz"))
        finally:
            D.layout_vorrang.pop("tv", None)

    def test_protokoll_ohne_werte(self):
        from dienst_ganz import D
        class H:
            headers = {"X-SignageCast-Benutzer": "anna"}
            protokoll_detail = {"layouts": {"geaendert": ["Lobby"], "geloescht": [], "neu": []}}
        vorher = len(D.PROTOKOLL.liste())
        D.protokoll_verwaltung(H(), "/api/einstellungen", {"ha": {"token": "GEHEIM"}, "layouts": []}, {})
        x = D.PROTOKOLL.liste(1)[0]
        self.assertEqual((x["wer"], x["aktion"]), ("anna", "einstellungen"))
        self.assertEqual(x["detail"], "ha; layouts.geaendert: Lobby")
        self.assertNotIn("GEHEIM", json.dumps(D.PROTOKOLL.liste()))
        H.protokoll_detail = None
        D.protokoll_verwaltung(H(), "/api/player/0123abcd/terminal/ein", {"text": "passwort"}, {})    # Eingaben nie
        D.protokoll_verwaltung(H(), "/api/quellen/test", {}, {})
        self.assertEqual(len(D.PROTOKOLL.liste()), vorher + 1)
        D.protokoll_verwaltung(H(), "/api/streams/abcdefghijk/entfernen", {}, {})
        self.assertEqual(D.PROTOKOLL.liste(1)[0]["aktion"], "stream_entfernen")
        D.protokoll_verwaltung(H(), "/api/streams/abcdefghijk", {}, {})
        self.assertEqual(D.PROTOKOLL.liste(1)[0]["aktion"], "stream_aendern")

    def test_todo_kennungen(self):
        import todo as TD
        self.assertEqual(TD.art("internet"), "warn")
        self.assertEqual(TD.art("bild:tv"), "warn")


class Verlauf066(unittest.TestCase):
    """Seit 0.66 (UI-Regel Punkt 2): Protokolleinträge nennen die betroffenen Dinge – für den Reiter „Verlauf“ und
    die Spalte „Letzte Änderung“; nur gültige Kennungen, Liste je Ding, neueste Zeit je Ding."""

    def test_dinge_liste_und_zuletzt(self):
        import protokoll as PR
        with tempfile.TemporaryDirectory() as d:
            p = PR.Protokoll(os.path.join(d, "p.json"))
            p.eintragen("Verwaltung", "verwaltung", "einstellungen", "fernseher", dinge=["kanal:tv", "kanal:tv", "layout:ab"])
            p.eintragen("Empfang", "pult", "durchsage", "Flur", dinge=["kanal:tv2", "boese:x", "kanal:../../etc"])
            p.eintragen("SignageCast", "system", "update_ergebnis", "ok")
            self.assertEqual(p.eintraege[0]["dinge"], ["kanal:tv", "layout:ab"])
            self.assertEqual(p.eintraege[1]["dinge"], ["kanal:tv2"])           # ungültige Kennungen fallen weg
            self.assertNotIn("dinge", p.eintraege[2])
            self.assertEqual([x["aktion"] for x in p.liste(ding="kanal:tv")], ["einstellungen"])
            self.assertEqual(len(p.liste()), 3)
            self.assertEqual(set(p.zuletzt()), {"kanal:tv", "layout:ab", "kanal:tv2"})
            self.assertEqual(PR.Protokoll(os.path.join(d, "p.json")).liste(ding="kanal:tv2")[0]["wer"], "Empfang")   # übersteht Neustart

    def test_geaenderte_dinge(self):
        from dienst_ganz import D
        alt = [{"id": "tv", "name": "A"}, {"id": "flur", "name": "B"}, {"id": "weg", "name": "C"}]
        neu = [{"id": "tv", "name": "A"}, {"id": "flur", "name": "B2"}, {"id": "neu", "name": "D"}]
        self.assertEqual(D.geaenderte_dinge("kanal", alt, neu), ["kanal:flur", "kanal:neu", "kanal:weg"])
        self.assertEqual(D.geaenderte_dinge("layout", alt, alt), [])

    def test_verwaltung_kennt_verlauf(self):
        js = __import__("oberflaeche").tv_js()
        for f in ("verlaufZeichnen", "protTabelle", "zuletztText", "playerImagesKarte"):
            self.assertIn(f"{f}", js)
        self.assertIn('const KANAL_TEILE = ["uebersicht", "anzeige", "video", "ton", "stream", "verlauf"]', js)
        self.assertIn('verlaufZeichnen(k.querySelector("[data-verlauf]"), "geraet:" + g.id)', js)
        self.assertIn("updates: teile(updatesSeite, playerImagesKarte)", js)
        for sprache in ("  de: {", "  en: {"):
            t = js[js.index(sprache):]
            self.assertIn("verlaufLeer:", t[:t.index("prot: {") + 600])


class Admin039(unittest.TestCase):
    """Seit 0.39: Laufschrift, Layout auf Zeit und Vorschau-Layout auch über die Verwaltungs-API (für MCP)."""

    def test_meldung_und_vorrang(self):
        from dienst_ganz import D
        alt = D.zustand["einstellungen"]
        D.zustand["einstellungen"] = E.pruefen({"layouts": [L.standard(), L.vorlagen()[-1]], "fernseher": [{"id": "tv"}, {"id": "b"}]})
        try:
            D.meldung_setzen(["tv", "gibtsnicht"], "  Heute   zu ", 120, "warnung", "MCP x")
            self.assertEqual(D.meldung_fuer("tv")["text"], "Heute zu")
            self.assertIsNone(D.meldung_fuer("b"))
            D.meldung_beenden(["tv"])
            self.assertIsNone(D.meldung_fuer("tv"))
            with self.assertRaises(M.Meldung):
                D.meldung_setzen(["tv"], " ", 60, "", "x")
            l, m = D.vorrang_setzen(["b"], "nacht", 1, "x")
            self.assertEqual((l["id"], m), ("nacht", 5))                              # mindestens 5 min
            self.assertEqual(D.layout_fuer(D.fernseher("b"))["id"], "nacht")
            D.vorrang_beenden(["b"])
            self.assertEqual(D.layout_fuer(D.fernseher("b"))["id"], "standard")
            self.assertEqual(D.tv_daten("tv", "nacht")["layout"]["id"], "nacht")       # Vorschau-Layout
            self.assertEqual(D.tv_daten("tv", "gibtsnicht")["layout"]["id"], "standard")
        finally:
            D.zustand["einstellungen"] = alt
            D.layout_vorrang.clear(); D.zustand["meldung_pult"] = None


class Geruest067(unittest.TestCase):
    """Seit 0.67 (UI-Regel Stufe 2b): Layouts, Galerien, Einspieler und Datenquellen mit Verlauf und Löschen unten."""

    def lesen(self, n):
        return open(os.path.join(os.path.dirname(__file__), "..", "cockpit", "signagecast", n), encoding="utf-8").read()

    def test_verlauf_und_loeschen(self):
        tv, lj, qj = __import__("oberflaeche").tv_js(), __import__("oberflaeche").layout_js(), self.lesen("quellen.js")
        self.assertIn('verlaufZeichnen(z.querySelector("[data-verlauf]"), "layout:" + l.id)', lj)
        self.assertIn('["uebersicht", "designer", "verlauf"]', lj)
        self.assertNotIn('data-a="l"', lj)                                  # Löschen nicht mehr im ⋯-Menü der Kachel
        self.assertIn('"galerie:" + o.id', tv)
        self.assertIn('"einspieler:" + x.id', tv)
        self.assertIn('"quelle:" + q.id', qj)
        self.assertNotIn('id="qLoeschen"', qj)                              # Löschen unten statt im Formular
        for f in ("galVerwendung", "EP_OFFEN"):
            self.assertIn(f, tv)

    def test_protokoll_kennt_neue_dinge(self):
        import protokoll as PR
        for k in ("galerie:ab12cd34", "einspieler:tagesx", "quelle:wetter"):
            self.assertTrue(PR.DING.fullmatch(k), k)
        self.assertFalse(PR.DING.fullmatch("medien:x"))


class Neu021(unittest.TestCase):
    """Seit 0.21: PDF, Zeitraum, Notfall-Vollbild, Fernseher über HA schalten."""

    def test_zeitraum(self):
        el = {"id": "z", "typ": "text", "ab": "2026-12-23", "bis": "2027-01-02"}
        e = L.pruefe_layout({"id": "ab", "elemente": [el]})["elemente"][0]
        self.assertEqual((e["ab"], e["bis"]), ("2026-12-23", "2027-01-02"))
        self.assertFalse(L.im_zeitraum(e, "2026-12-22T23:59"))
        self.assertTrue(L.im_zeitraum(e, "2026-12-23T00:00"))
        self.assertTrue(L.im_zeitraum(e, "2027-01-02T23:59"))          # reines Datum: bis Tagesende
        self.assertFalse(L.im_zeitraum(e, "2027-01-03T00:00"))
        e = L.pruefe_layout({"id": "ab", "elemente": [dict(el, ab="2026-12-23 08:30", bis="2026-12-23T12:00")]})["elemente"][0]
        self.assertEqual(e["ab"], "2026-12-23T08:30")
        self.assertFalse(L.im_zeitraum(e, "2026-12-23T08:29"))
        self.assertTrue(L.im_zeitraum(e, "2026-12-23T11:59"))
        self.assertFalse(L.im_zeitraum(e, "2026-12-23T12:00"))
        self.assertTrue(L.im_zeitraum({"ab": "", "bis": ""}, "2026-01-01T00:00"))
        with self.assertRaises(ValueError):
            L.pruefe_layout({"id": "ab", "elemente": [dict(el, ab="23.12.2026")]})

    def test_pdf_pruefen(self):
        l = L.pruefe_layout({"id": "ab", "elemente": [{"id": "p", "typ": "pdf", "optionen": {"datei": "0123456789abcdef", "sekunden": 20}},
                                                      {"id": "a", "typ": "abfahrten", "optionen": {"haltestelle": "8011160"}}]})
        self.assertEqual(l["elemente"][0]["optionen"]["sekunden"], 20)
        self.assertEqual(len(l["elemente"]), 1)              # Abfahrten seit 0.26 ausgebaut: alte Bausteine fallen still weg
        with self.assertRaises(ValueError):
            L.pruefe_layout({"id": "ab", "elemente": [{"id": "p", "typ": "pdf", "optionen": {"datei": "../x"}}]})

    def test_pdf_erkennen_und_aufraeumen(self):
        import pdf as PDF
        self.assertTrue(PDF.ist_pdf(b"%PDF-1.7\n"))
        self.assertFalse(PDF.ist_pdf(b"\x89PNG"))
        with tempfile.TemporaryDirectory() as d:
            for n in ("0123456789abcdef", "fedcba9876543210"):
                os.makedirs(os.path.join(d, n))
                for i in (1, 2, 3):
                    open(os.path.join(d, n, f"{i}.jpg"), "wb").write(b"x")
            self.assertEqual(PDF.seiten(d, "0123456789abcdef"), 3)
            alt = time.time() - 2 * 86400
            os.utime(os.path.join(d, "fedcba9876543210"), (alt, alt))
            PDF.aufraeumen(d, {"0123456789abcdef"})
            self.assertEqual(sorted(os.listdir(d)), ["0123456789abcdef"])
            falsch = os.path.join(d, "kein.pdf")
            open(falsch, "wb").write(b"hallo")
            with self.assertRaises(M.Meldung) as f:
                PDF.umwandeln(falsch, d)
            self.assertEqual(f.exception.code, "pdf_art")

    def test_alarm_und_schalten_einstellungen(self):
        e = E.pruefen({"fernseher": [{"id": "tv", "ha_schalten": "media_player.wohnzimmer"}],
                       "pult": {"zugaenge": [{"id": "abcd", "name": "Empfang", "alarm": True}]}, "alarm": {"vorlagen": ["Raus!", " "], "ton": False}})
        self.assertEqual(e["fernseher"][0]["ha_schalten"], "media_player.wohnzimmer")
        self.assertTrue(e["pult"]["zugaenge"][0]["alarm"])
        self.assertEqual(e["alarm"], {"vorlagen": ["Raus!"], "ton": False})
        self.assertFalse(E.pruefen({})["pult"]["zugaenge"] or E.pruefen({"pult": {"zugaenge": [{"id": "abcd"}]}})["pult"]["zugaenge"][0]["alarm"])
        with self.assertRaises(E.Fehler):
            E.pruefen({"fernseher": [{"id": "tv", "ha_schalten": "light.flur"}]})


if __name__ == "__main__":
    unittest.main()
