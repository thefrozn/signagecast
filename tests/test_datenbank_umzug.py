# Tests für SignageCast – Umzug in die Datenbank (seit 0.79): Übernahme der JSON-Dateien beim Start (alles oder nichts),
# Module lesen und schreiben danach dort, Sicherung von 0.78 (JSON) auf 0.79 und von 0.79 (Datenbank) auf ein frisches
# System, Meldung in der Übersicht, kein anderes Modul spricht SQL.
# Aufruf im Projektordner:  python3 -m unittest discover -s tests -v   (oder werkzeug/tests.sh)
import json, os, re, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401  (lädt den Dienst samt Querverweisen)
import api_sicherung as AS       # noqa: E402
import api_system as SYS         # noqa: E402
import datenbank as DB           # noqa: E402
import einstellungen as E        # noqa: E402
import galerie as GAL            # noqa: E402
import kizugang as KZ            # noqa: E402
import konten as K               # noqa: E402
import protokoll as PR           # noqa: E402
import sicherung as SI           # noqa: E402
import umzug as U                # noqa: E402
import verwaltung as VW          # noqa: E402

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
H1, H2 = "0123456789abcdef", "fedcba9876543210"


class Umgebung(unittest.TestCase):
    """Eigenes Datenverzeichnis, eigene Einstellungen, eigene Datenbank – danach alles wie vorher."""
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.daten, etc = os.path.join(self.t, "daten"), os.path.join(self.t, "etc")
        os.makedirs(os.path.join(self.daten, "galerie"))
        os.makedirs(etc)
        self.alt = (E.PFAD, K.PFAD, DB._v["pfad"])
        DB.schliessen()
        E.PFAD, K.PFAD = os.path.join(etc, "einstellungen.json"), os.path.join(etc, "verwaltung.json")
        DB._v["pfad"] = os.path.join(self.daten, "signagecast.db")

    def tearDown(self):
        DB.schliessen()
        E.PFAD, K.PFAD, DB._v["pfad"] = self.alt
        DB.zustand.update(integritaet="", uebernahme="")
        shutil.rmtree(self.t, ignore_errors=True)

    def json_bestand(self):
        """Ein Bestand wie bei 0.78 – geschrieben von den Modulen selbst (noch ohne Datenbank)."""
        self.assertFalse(DB.aktiv())
        e = E.STANDARD | {"mediathek": {"umwandeln": False, "dateien": {H1: {"name": "Plakat", "tags": ["angebote"], "ab": "", "bis": ""}}},
                          "galerie": {"grenze_gb": 3, "ordner": [{"id": "pl1", "name": "Fenster"}, {"id": "pl2", "name": "Theke"}]}}
        self.e = E.speichern(e)
        p = PR.Protokoll(os.path.join(self.daten, "protokoll.json"))
        p.eintragen("anna", "verwaltung", "layout_neu", "Start", dinge=["layout:standard"])
        v = PR.Versionen(os.path.join(self.daten, "layout-versionen.json"))
        l = self.e["layouts"][0]
        v.merken([l], [dict(l, name="Neu")], "anna")
        K.anlegen("anna", "passwort1")
        K.anlegen("ben", "passwort2", rolle="inhalte")
        ki = KZ.Zugaenge(os.path.join(self.daten, "ki-zugaenge.json"))
        ki.neu("Laptop", "code", "lesen")
        g = GAL.Galerie(os.path.join(self.daten, "galerie"))
        g.daten = {"pl1": [{"id": H1, "name": "Plakat", "art": "bild", "datei": H1 + ".jpg", "seiten": 1, "zeit": 1, "bytes": 5}]}
        g._speichern()
        return {"einst": E.laden(), "protokoll": p.liste(), "versionen": v.liste(l["id"]), "konten": K.liste(),
                "ki": ki.liste(), "eintraege": g.liste("pl1")}


class Uebernahme(Umgebung):
    def test_alles_kommt_an_und_bleibt_gleich(self):
        vorher = self.json_bestand()
        self.assertTrue(U.beim_start(self.daten))
        self.assertTrue(DB.aktiv())
        self.assertEqual((DB.zustand["uebernahme"], DB.zustand["integritaet"]), ("", ""))
        for n in ("protokoll.json", "layout-versionen.json", "ki-zugaenge.json", os.path.join("galerie", "eintraege.json")):
            p = os.path.join(self.daten, n)                  # seit 0.81 kopiert, nicht umbenannt (Rückweg auf 0.78)
            self.assertEqual(open(p, "rb").read(), open(p + ".vor-sqlite", "rb").read(), n)
        self.assertTrue(os.path.exists(K.PFAD + ".vor-sqlite"))
        self.assertEqual(json.load(open(K.PFAD)), U.MERKDATEI)          # Merkdatei ohne Geheimnisse
        datei = json.load(open(E.PFAD))                      # seit 0.81 vollständig (Rückweg auf 0.78), maßgeblich ist die Datenbank
        self.assertEqual(datei["galerie"]["ordner"], vorher["einst"]["galerie"]["ordner"])
        self.assertEqual(json.load(open(E.PFAD + ".vor-sqlite"))["galerie"]["ordner"], vorher["einst"]["galerie"]["ordner"])
        # dieselben Daten, jetzt aus der Datenbank
        l = vorher["einst"]["layouts"][0]["id"]
        self.assertEqual(E.laden(), vorher["einst"])
        self.assertEqual(PR.Protokoll(os.path.join(self.daten, "protokoll.json")).liste(), vorher["protokoll"])
        self.assertEqual(PR.Versionen(os.path.join(self.daten, "layout-versionen.json")).liste(l), vorher["versionen"])
        self.assertEqual(K.liste(), vorher["konten"])
        self.assertTrue(K.pruefen("anna", "passwort1") if hasattr(K, "pruefen") else K.anmelden("anna", "passwort1"))
        self.assertEqual(KZ.Zugaenge(os.path.join(self.daten, "ki-zugaenge.json")).liste(), vorher["ki"])
        self.assertEqual(GAL.Galerie(os.path.join(self.daten, "galerie")).liste("pl1"), vorher["eintraege"])
        self.assertFalse(U.beim_start(self.daten))           # zweiter Start: nichts mehr zu tun

    def test_danach_wird_dort_geschrieben(self):
        self.json_bestand()
        U.beim_start(self.daten)
        e = E.speichern(E.zusammenfuehren(E.laden(), {"galerie": {"ordner": [{"id": "pl9", "name": "Neu"}]}}))
        self.assertEqual([o["id"] for o in DB.einstellungen_lesen()[1]], ["pl9"])
        self.assertEqual([o["id"] for o in json.load(open(E.PFAD))["galerie"]["ordner"]], ["pl9"])     # Datei wird mitgeschrieben
        self.assertEqual(E.laden()["galerie"]["ordner"], e["galerie"]["ordner"])
        K.anlegen("carl", "passwort3")
        self.assertIn("carl", [k["name"] for k in DB.konten_lesen()])
        self.assertEqual(json.load(open(K.PFAD)), U.MERKDATEI)
        p = PR.Protokoll(os.path.join(self.daten, "protokoll.json"))
        p.eintragen("carl", "verwaltung", "x")
        self.assertEqual(DB.protokoll_lesen()[-1]["wer"], "carl")
        self.assertEqual(len(json.load(open(os.path.join(self.daten, "protokoll.json")))["eintraege"]), 1)   # alte Datei bleibt beim Stand der Übernahme

    def test_rueckweg_dateien_aus_079_zurueck(self):
        """0.79/0.80 hatten umbenannt: 0.81 legt die alten Dateien aus der .vor-sqlite-Sicherung wieder an."""
        self.json_bestand()
        U.beim_start(self.daten)
        p = U.pfade(self.daten)
        for k in U.RUECKWEG:
            os.remove(p[k])                                  # so sah es nach 0.79 aus
        self.assertFalse(U.beim_start(self.daten))
        for k in U.RUECKWEG:
            self.assertEqual(open(p[k], "rb").read(), open(p[k] + ".vor-sqlite", "rb").read(), k)

    def test_zurueck_auf_078_loescht_keine_playlist_bilder(self):
        """Nachgestellt: Update auf 0.81 (Übernahme), dann „Zurück auf vorige Version“ 0.78 – sie kennt keine Datenbank,
        bekommt die Einstellungen von vor dem Update zurück (Sicherung des Updates) und räumt beim Start auf."""
        self.json_bestand()
        datei = os.path.join(self.daten, "galerie", "dateien", H1 + ".jpg")
        os.makedirs(os.path.dirname(datei))
        open(datei, "wb").write(b"jpg")
        einst_vor_update = open(E.PFAD, "rb").read()
        U.beim_start(self.daten)
        # 0.78: keine Datenbank, Einstellungen von vor dem Update
        DB.schliessen()
        DB._v["pfad"] = os.path.join(self.t, "gibt-es-nicht", "signagecast.db")
        open(E.PFAD, "wb").write(einst_vor_update)
        self.assertFalse(DB.aktiv())
        g = GAL.Galerie(os.path.join(self.daten, "galerie"))
        self.assertEqual([e["id"] for e in g.liste("pl1")], [H1])
        g.aufraeumen({o["id"] for o in E.laden()["galerie"]["ordner"]}, alter_s=0)
        self.assertTrue(os.path.exists(datei))
        self.assertEqual(len(PR.Protokoll(os.path.join(self.daten, "protokoll.json")).liste()), 1)

    def test_zurueck_ohne_sicherung_mit_neuer_playlist(self):
        """Update per install.sh (keine Sicherung der Einstellungen), danach eine neue Playlist, dann zurück auf 0.78:
        alte und neue Playlist samt Bildern bleiben (Dateien werden mitgeschrieben)."""
        self.json_bestand()
        U.beim_start(self.daten)
        E.speichern(E.zusammenfuehren(E.laden(), {"galerie": {"ordner": E.laden()["galerie"]["ordner"] + [{"id": "pl9", "name": "Neu"}]}}))
        g = GAL.Galerie(os.path.join(self.daten, "galerie"))
        g.daten["pl9"] = [{"id": H2, "name": "Neu", "art": "bild", "datei": H2 + ".jpg", "seiten": 1, "zeit": 2, "bytes": 3}]
        g._speichern()
        dateien = os.path.join(self.daten, "galerie", "dateien")
        os.makedirs(dateien)
        for h in (H1, H2):
            open(os.path.join(dateien, h + ".jpg"), "wb").write(b"jpg")
        DB.schliessen()                                      # 0.78: keine Datenbank, Einstellungen wie sie sind
        DB._v["pfad"] = os.path.join(self.t, "gibt-es-nicht", "signagecast.db")
        alt = GAL.Galerie(os.path.join(self.daten, "galerie"))
        self.assertEqual(sorted(alt.daten), ["pl1", "pl9"])
        alt.aufraeumen({o["id"] for o in E.laden()["galerie"]["ordner"]}, alter_s=0)
        self.assertTrue(all(os.path.exists(os.path.join(dateien, h + ".jpg")) for h in (H1, H2)))

    def test_gekuerzte_einstellungen_aus_079_werden_vollstaendig(self):
        self.json_bestand()
        U.beim_start(self.daten)
        voll = E.laden()
        d = json.load(open(E.PFAD))                          # so hatte 0.79 sie gespeichert
        d["galerie"]["ordner"], d["mediathek"]["dateien"] = [], {}
        open(E.PFAD, "w").write(json.dumps(d))
        os.remove(os.path.join(self.daten, "galerie", "eintraege.json"))
        U.beim_start(self.daten)
        d = json.load(open(E.PFAD))
        self.assertEqual((d["galerie"]["ordner"], d["mediathek"]["dateien"]), (voll["galerie"]["ordner"], voll["mediathek"]["dateien"]))
        self.assertEqual(json.load(open(os.path.join(self.daten, "galerie", "eintraege.json"))), DB.eintraege_lesen())

    def test_notweg_verwaltung_json_loeschen(self):
        """Wie bis 0.78 dokumentiert: verwaltung.json löschen und neu starten setzt die Zugänge zurück; Docker legt danach
        wieder „admin“ mit Startpasswort an."""
        self.json_bestand()
        U.beim_start(self.daten)
        self.assertFalse(U.beim_start(self.daten))           # Neustart mit Merkdatei: nichts passiert
        self.assertEqual([k["name"] for k in K.liste()], ["anna", "ben"])
        os.remove(K.PFAD)
        U.beim_start(self.daten)
        self.assertEqual(K.liste(), [])
        self.assertEqual(json.load(open(K.PFAD)), U.MERKDATEI)
        self.assertFalse(K.vorhanden())
        K.einrichten_container()
        self.assertEqual([k["name"] for k in K.liste()], ["admin"])
        self.assertTrue(K.startpasswort())

    def test_ohne_zugaenge_merkdatei_ohne_konten(self):
        self.assertFalse(DB.aktiv())
        U.beim_start(self.daten)
        self.assertEqual(json.load(open(K.PFAD)), U.MERKDATEI)
        self.assertFalse(K.vorhanden())                      # Installer fragt das Modul: keine Zugänge

    def test_unlesbare_datei_nichts_uebernommen(self):
        self.json_bestand()
        with open(os.path.join(self.daten, "ki-zugaenge.json"), "w") as f:
            f.write("{kaputt")
        vorher = {n: open(os.path.join(r, n), "rb").read() for r, _, ns in os.walk(self.t) for n in ns if n.endswith(".json")}
        self.assertFalse(U.beim_start(self.daten))
        self.assertFalse(DB.aktiv())
        self.assertIn("ki-zugaenge.json", DB.zustand["uebernahme"])
        nachher = {n: open(os.path.join(r, n), "rb").read() for r, _, ns in os.walk(self.t) for n in ns if n.endswith(".json")}
        self.assertEqual(nachher, vorher)                    # alter Zustand vollständig erhalten
        self.assertFalse([n for _, _, ns in os.walk(self.t) for n in ns if n.endswith(".vor-sqlite")])
        self.assertEqual([k["name"] for k in K.liste()], ["anna", "ben"])     # Module arbeiten weiter mit den Dateien
        w = SYS.todo_warnungen(E.laden()) if SYS.todo_warnungen.__code__.co_argcount else SYS.todo_warnungen()
        self.assertIn("datenbank_umzug", [x["key"] for x in w])

    def test_abbruch_nach_der_transaktion(self):
        """Transaktion durch, dann bricht das Umbenennen ab (Strom weg): die Datenbank gilt, nichts fehlt."""
        vorher = self.json_bestand()
        alt = U._ablegen
        U._ablegen = lambda p: (_ for _ in ()).throw(OSError("Strom weg"))
        try:
            self.assertTrue(U.beim_start(self.daten))
        finally:
            U._ablegen = alt
        self.assertTrue(os.path.exists(E.PFAD) and os.path.exists(K.PFAD))
        self.assertEqual(E.laden(), vorher["einst"])         # Datei noch vollständig, Datenbank hat dieselben Teile
        self.assertEqual(K.liste(), vorher["konten"])

    def test_integritaet_gemeldet(self):
        self.json_bestand()
        U.beim_start(self.daten)
        DB.zustand["integritaet"] = "row 3 missing from index"
        w = SYS.todo_warnungen(E.laden()) if SYS.todo_warnungen.__code__.co_argcount else SYS.todo_warnungen()
        self.assertIn({"key": "datenbank", "grund": "row 3 missing from index"}, w)


@unittest.skipIf(SI.pyzipper is None, "python3-pyzipper fehlt")
class Sicherung(Umgebung):
    PW = "Correct-Horse#Battery9"

    def setUp(self):
        super().setUp()
        self.ein = VW.einschalten
        VW.einschalten = lambda tls=None: True
        self.einst = AS.zustand["einstellungen"]
        self.vorher = set(os.listdir(AS.DATEN))           # Einspielen legt Dateien im gemeinsamen Datenverzeichnis an
        self.objekte = (AS.PROTOKOLL.pfad, AS.VERSIONEN.pfad)
        AS.PROTOKOLL.pfad = os.path.join(self.daten, "protokoll.json")
        AS.VERSIONEN.pfad = os.path.join(self.daten, "layout-versionen.json")

    def tearDown(self):
        VW.einschalten = self.ein
        AS.zustand["einstellungen"] = self.einst
        for n in set(os.listdir(AS.DATEN)) - self.vorher:
            p = os.path.join(AS.DATEN, n)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        AS.PROTOKOLL.pfad, AS.VERSIONEN.pfad = self.objekte
        super().tearDown()
        AS.PROTOKOLL.laden()
        AS.VERSIONEN.laden()

    def test_078_auf_079(self):
        """Eine Sicherung ohne Datenbank (wie 0.78) auf einem System mit Datenbank einspielen."""
        self.json_bestand()
        AS.PROTOKOLL.laden()
        AS.VERSIONEN.laden()
        AS.zustand["einstellungen"] = E.laden()
        zip_alt = AS.sicherung_zip(True, self.PW)
        self.assertNotIn("signagecast.db", SI.lesen(zip_alt, self.PW))
        self.start()
        K.loeschen("ben")
        AS.sicherung_zip_einspielen(zip_alt, self.PW)
        self.assertEqual([k["name"] for k in DB.konten_lesen()], ["anna", "ben"])
        self.assertTrue(any(x["wer"] == "anna" for x in DB.protokoll_lesen()))
        self.assertTrue(DB.versionen_lesen()[0])

    def start(self):
        """Wie dienst.datenbank_start(): übernehmen, dann lesen die Teile neu (auch die Einstellungen im Speicher)."""
        U.beim_start(self.daten)
        AS.PROTOKOLL.laden()
        AS.VERSIONEN.laden()
        AS.zustand["einstellungen"] = E.laden()

    def test_079_auf_frisches_system(self):
        self.json_bestand()
        self.start()
        zip_neu = AS.sicherung_zip(True, self.PW)
        inhalt = SI.lesen(zip_neu, self.PW)
        self.assertIn("signagecast.db", inhalt)
        self.assertEqual([k["name"] for k in DB.aus_sicherung(inhalt["signagecast.db"])["konten"]], ["anna", "ben"])
        ohne = SI.lesen(AS.sicherung_zip(False), None)
        self.assertEqual(DB.aus_sicherung(ohne["signagecast.db"])["konten"], [])          # ohne Zugangsdaten: keine Konten
        einst_vorher, protokoll_vorher = E.laden(), DB.protokoll_lesen()
        # frisches System: neues Datenverzeichnis, leere Einstellungen, Umzug ohne Dateien
        self.tearDown()
        self.setUp()
        self.start()
        self.assertEqual(DB.konten_lesen(), [])
        AS.sicherung_zip_einspielen(zip_neu, self.PW)
        self.assertEqual([k["name"] for k in DB.konten_lesen()], ["anna", "ben"])
        self.assertEqual([x["wer"] for x in DB.protokoll_lesen() if x["wer"] == "anna"], [x["wer"] for x in protokoll_vorher if x["wer"] == "anna"])
        self.assertTrue(DB.versionen_lesen()[0])
        e = E.laden()
        self.assertEqual((e["mediathek"]["dateien"], e["galerie"]["ordner"]),
                         (einst_vorher["mediathek"]["dateien"], einst_vorher["galerie"]["ordner"]))


class NurEinModulSprichtSQL(unittest.TestCase):
    def test_sql_nur_in_datenbank_py(self):
        muster = re.compile(r"\bimport sqlite3\b|\b(SELECT|INSERT INTO|DELETE FROM|CREATE TABLE|UPDATE \w+ SET|PRAGMA)\b")
        for n in sorted(os.listdir(APP)):
            if n.endswith(".py") and n != "datenbank.py":
                self.assertIsNone(muster.search(open(os.path.join(APP, n), encoding="utf-8").read()), n)


if __name__ == "__main__":
    unittest.main()
