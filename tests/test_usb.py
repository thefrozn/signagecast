# USB-Datenträger als Speicherort (seit 0.87): root-Helfer werkzeug/usb.py (Wunschliste ohne Link-Verfolgung, nur
# USB-Platten ohne Systemteile, feste Einhänge-Optionen, Aushängen abgezogener), die Art „usb“ der Speicherorte
# (nur eingebunden nutzbar – abgezogen wird nichts gelöscht), Hinweis in „Zu erledigen“, MCP und /api/v1.
import importlib.util, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
BASIS = os.path.dirname(HIER)
sys.path.insert(0, HIER)
os.environ.setdefault("SC_EINSTELLUNGEN", os.path.join(tempfile.mkdtemp(), "einstellungen.json"))
os.environ.setdefault("SC_DATEN", tempfile.mkdtemp())
from dienst_ganz import D        # noqa: E402,F401
import api_system as AS          # noqa: E402
import api_v1 as V1              # noqa: E402
import mcp as MCP                # noqa: E402
import speicherorte as SO        # noqa: E402
import todo as TD                # noqa: E402
import usbspeicher as USBS       # noqa: E402
from meldung import Meldung      # noqa: E402

_spec = importlib.util.spec_from_file_location("usb_werkzeug", os.path.join(BASIS, "werkzeug", "usb.py"))
UW = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(UW)

FAT = "1A2B-3C4D"
EXT = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"


def echt(befehle):
    """Statt mount/umount/findmnt: merkt sich die Befehle; findmnt meldet die UUID, die zum Einhängepunkt gehört."""
    def f(a):
        befehle.append(a)
        return (0, os.path.basename(a[-1])) if a[0] == "findmnt" else (0, "")
    return f


def ohne_findmnt(befehle):
    return [b for b in befehle if b[0] != "findmnt"]


def lsblk(*platten):
    return {"blockdevices": list(platten)}


def platte(name, tran="usb", kinder=(), **k):
    return dict({"name": name, "path": "/dev/" + name, "type": "disk", "tran": tran, "uuid": None, "fstype": None, "label": None,
                 "size": 1 << 34, "model": "Stick", "mountpoints": [None], "children": list(kinder)}, **k)


def teil(name, uuid, fs="vfat", label="DATEN", mp=(None,)):
    return {"name": name, "path": "/dev/" + name, "type": "part", "tran": None, "uuid": uuid, "fstype": fs, "label": label,
            "size": 1 << 33, "model": None, "mountpoints": list(mp)}


class Helfer(unittest.TestCase):
    """werkzeug/usb.py – läuft als root, deshalb streng."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(UW, "WURZEL", os.path.join(self.t.name, "media", "signagecast"))
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.t.cleanup()

    def test_suchen_nur_usb_ohne_systemplatte(self):
        g = UW.suchen(lsblk(
            platte("sda", tran="sata", kinder=[teil("sda1", "AAAA-AAAA")]),                       # interne Platte
            platte("sdb", kinder=[teil("sdb1", "BBBB-BBBB", mp=["/boot/firmware"]), teil("sdb2", EXT, "ext4", mp=["/"])]),  # Start von USB-SSD
            platte("sdc", kinder=[teil("sdc1", FAT, label="Fotos\x1b[31m"), teil("sdc2", "1234-5678", "swap"),
                                  teil("sdc3", "../../etc", "vfat")]),
            platte("sdd", kinder=[teil("sdd1", EXT, "ext4", mp=[UW.WURZEL + "/" + EXT])])))          # schon von uns eingebunden
        self.assertEqual(sorted(g), sorted([FAT, EXT]))
        self.assertEqual(g[FAT]["name"], "Fotos[31m")                     # Steuerzeichen vom Gerät entfernt
        self.assertEqual((g[FAT]["geraet"], g[FAT]["fs"]), ("/dev/sdc1", "vfat"))
        self.assertEqual(g[EXT]["geraet"], "/dev/sdd1")

    def test_doppelte_uuid_nie_einbinden(self):
        g = UW.suchen(lsblk(platte("sdc", kinder=[teil("sdc1", FAT)]), platte("sdd", kinder=[teil("sdd1", FAT)])))
        self.assertTrue(g[FAT]["doppelt"])
        befehle = []
        f = UW.durchgang({FAT: True}, g, {}, (1000, 1000), echt(befehle))
        self.assertEqual(f, {FAT: "doppelt"})
        self.assertEqual(befehle, [])

    def test_optionen(self):
        o = UW.optionen("vfat", False, (998, 997)).split(",")
        for x in ("nosuid", "nodev", "noexec", "nosymfollow", "ro", "uid=998", "gid=997", "umask=077"):
            self.assertIn(x, o)
        self.assertNotIn("rw", o)
        o = UW.optionen("ext4", True, (998, 997)).split(",")
        self.assertIn("rw", o)
        self.assertFalse([x for x in o if x.startswith(("uid=", "umask="))])          # ext4 kennt das nicht
        self.assertIn("noexec", o)

    def test_durchgang_einbinden_aushaengen_umstellen(self):
        g = UW.suchen(lsblk(platte("sdc", kinder=[teil("sdc1", FAT)]), platte("sdd", kinder=[teil("sdd1", EXT, "ext4")])))
        befehle = []
        f = UW.durchgang({FAT: False}, g, {}, (1000, 1000), echt(befehle))
        self.assertEqual(f, {})
        self.assertEqual(len(ohne_findmnt(befehle)), 1)                    # nur der gewünschte, nicht der zweite Stick
        self.assertEqual(befehle[0][:3], ["mount", "-t", "vfat"])
        self.assertEqual(befehle[0][-2:], ["/dev/sdc1", os.path.join(UW.WURZEL, FAT)])
        self.assertIn("ro", befehle[0][4].split(","))
        self.assertTrue(os.path.isdir(os.path.join(UW.WURZEL, FAT)))
        self.assertEqual(os.stat(os.path.join(UW.WURZEL, FAT)).st_mode & 0o777, 0o700)   # ausgehängt: keine Rechte, nie „leer“
        befehle.clear()                                                    # jetzt mit Schreibrecht: aus- und neu einhängen
        UW.durchgang({FAT: True}, g, {FAT: {"ro": True}}, (1000, 1000), echt(befehle))
        b = ohne_findmnt(befehle)
        self.assertEqual(b[0], ["umount", os.path.join(UW.WURZEL, FAT)])
        self.assertEqual(b[1][:3], ["mount", "-t", "vfat"])
        self.assertIn("rw", b[1][4].split(","))
        befehle.clear()                                                    # abgezogen: aushängen (lazy), Ordner weg
        UW.durchgang({FAT: True}, {}, {FAT: {"ro": False}}, (1000, 1000), echt(befehle))
        self.assertEqual(befehle, [["umount", "-l", os.path.join(UW.WURZEL, FAT)]])
        self.assertFalse(os.path.exists(os.path.join(UW.WURZEL, FAT)))
        befehle.clear()                                                    # nicht mehr gewünscht: aushängen
        UW.durchgang({}, g, {EXT: {"ro": True}}, (1000, 1000), echt(befehle))
        self.assertEqual(befehle[0][:2], ["umount", "-l"])

    def test_ext4_umstellen_auf_schreiben_legt_ordner_an(self):
        g = UW.suchen(lsblk(platte("sdd", kinder=[teil("sdd1", EXT, "ext4")])))
        os.makedirs(os.path.join(UW.WURZEL, EXT))                         # schon nur lesend eingebunden
        befehle = []
        f = UW.durchgang({EXT: True}, g, {EXT: {"ro": True}}, (os.getuid(), os.getgid()), echt(befehle))
        self.assertEqual(f, {})
        self.assertEqual(ohne_findmnt(befehle)[0], ["umount", os.path.join(UW.WURZEL, EXT)])
        self.assertNotIn("noload", ohne_findmnt(befehle)[1][4].split(","))
        self.assertTrue(os.path.isdir(os.path.join(UW.WURZEL, EXT, "SignageCast")))

    def test_umstellen_in_benutzung_bleibt(self):
        g = UW.suchen(lsblk(platte("sdc", kinder=[teil("sdc1", FAT)])))
        os.makedirs(os.path.join(UW.WURZEL, FAT))
        befehle = []
        f = UW.durchgang({FAT: True}, g, {FAT: {"ro": True}}, (1000, 1000),
                         lambda a: befehle.append(a) or ((32, "target is busy") if a[0] == "umount" else (0, "")))
        self.assertEqual(f, {FAT: "target is busy"})
        self.assertEqual([b[0] for b in befehle], ["umount"])             # kein zweites Einhängen darüber

    def test_anderer_datentraeger_unter_dem_geraetenamen(self):
        g = UW.suchen(lsblk(platte("sdc", kinder=[teil("sdc1", FAT)])))
        befehle = []
        f = UW.durchgang({FAT: True}, g, {}, (1000, 1000),
                         lambda a: befehle.append(a) or ((0, "9999-9999") if a[0] == "findmnt" else (0, "")))
        self.assertEqual(f, {FAT: "anderer Datenträger"})
        self.assertEqual(befehle[-1], ["umount", "-l", os.path.join(UW.WURZEL, FAT)])
        self.assertFalse(os.path.exists(os.path.join(UW.WURZEL, FAT)))

    def test_ext4_nur_lesend_ohne_journal(self):
        self.assertIn("noload", UW.optionen("ext4", False, None).split(","))
        self.assertNotIn("noload", UW.optionen("vfat", False, (1, 1)).split(","))

    def test_lsblk_fehler_haengt_nichts_aus(self):
        z = os.path.join(self.t.name, "run")
        with mock.patch.object(UW, "ZUSTAND_ORDNER", z), mock.patch.object(UW, "lsblk", return_value=None), \
                mock.patch.object(UW, "wunschliste", return_value=({FAT: True}, 5)), mock.patch.object(UW, "durchgang") as d, \
                mock.patch.object(UW.subprocess, "run"):
            self.assertEqual(UW.main(), 1)
        d.assert_not_called()
        self.assertFalse(os.path.exists(os.path.join(z, "zustand.json")))

    def test_ruhig_ohne_usb_speicherort(self):
        z = os.path.join(self.t.name, "run")
        os.makedirs(z)
        with open(os.path.join(z, "zustand.json"), "w") as f:
            json.dump({"zeit": 1, "n": 7, "geraete": []}, f)
        sysb = os.path.join(self.t.name, "sys-block")
        os.makedirs(os.path.join(sysb, "mmcblk0"))
        with open(os.path.join(z, "zustand.json"), "w") as f:
            json.dump({"zeit": 1, "n": 7, "bloecke": ["mmcblk0"], "geraete": []}, f)
        with mock.patch.object(UW, "ZUSTAND_ORDNER", z), mock.patch.object(UW, "SYS_BLOCK", sysb), mock.patch.object(UW, "lsblk") as l, \
                mock.patch.object(UW, "wunschliste", return_value=({}, 7)), mock.patch.object(UW, "eingehaengt", return_value={}):
            self.assertEqual(UW.main(), 0)
        l.assert_not_called()                                              # Timer ohne USB-Speicherort: kein lsblk
        os.makedirs(os.path.join(sysb, "sda"))                             # Stick angesteckt (udev), noch kein Speicherort
        with mock.patch.object(UW, "ZUSTAND_ORDNER", z), mock.patch.object(UW, "SYS_BLOCK", sysb), \
                mock.patch.object(UW, "lsblk", return_value=lsblk(platte("sda", kinder=[teil("sda1", FAT)]))) as l, \
                mock.patch.object(UW, "wunschliste", return_value=({}, 7)), mock.patch.object(UW, "eingehaengt", return_value={}), \
                mock.patch.object(UW.subprocess, "run"):
            UW.main()
        l.assert_called()                                                  # sucht – MCP/API sehen den Stick ohne „Neu suchen“
        with open(os.path.join(z, "zustand.json")) as f:
            self.assertEqual([g["uuid"] for g in json.load(f)["geraete"]], [FAT])
        with mock.patch.object(UW, "ZUSTAND_ORDNER", z), mock.patch.object(UW, "SYS_BLOCK", sysb), mock.patch.object(UW, "lsblk", return_value=lsblk()) as l, \
                mock.patch.object(UW, "wunschliste", return_value=({}, 8)), mock.patch.object(UW, "eingehaengt", return_value={}), \
                mock.patch.object(UW.subprocess, "run"):
            UW.main()                                                      # „Neu suchen“ (neue Nummer): sucht
        l.assert_called()
        self.assertEqual(json.load(open(os.path.join(z, "zustand.json")))["n"], 8)

    def test_neue_anfrage_waehrend_eines_durchgangs(self):
        """„Neu suchen“, während der Helfer schon läuft: Der Zustand nennt am Ende die neue Nummer."""
        z = os.path.join(self.t.name, "run")
        nummern = iter([({}, 1), ({}, 2), ({}, 2)])
        with mock.patch.object(UW, "ZUSTAND_ORDNER", z), mock.patch.object(UW, "lsblk", return_value=lsblk()), \
                mock.patch.object(UW, "wunschliste", side_effect=lambda **k: next(nummern)), \
                mock.patch.object(UW, "eingehaengt", return_value={}), mock.patch.object(UW.subprocess, "run"):
            UW.main()
        with open(os.path.join(z, "zustand.json")) as f:
            self.assertEqual(json.load(f)["n"], 2)

    def test_fehler_beim_einbinden(self):
        g = UW.suchen(lsblk(platte("sdc", kinder=[teil("sdc1", FAT)])))
        f = UW.durchgang({FAT: False}, g, {}, (1000, 1000), lambda a: (32, "wrong fs type"))
        self.assertEqual(f, {FAT: "wrong fs type"})
        self.assertFalse(os.path.exists(os.path.join(UW.WURZEL, FAT)))

    def test_einhaengepunkt_kein_link(self):
        os.makedirs(UW.WURZEL)
        os.symlink("/etc", os.path.join(UW.WURZEL, FAT))
        g = UW.suchen(lsblk(platte("sdc", kinder=[teil("sdc1", FAT)])))
        befehle = []
        f = UW.durchgang({FAT: True}, g, {}, (1000, 1000), echt(befehle))
        self.assertIn(FAT, f)
        self.assertEqual(befehle, [])

    def test_ext4_ordner_nur_neu(self):
        d = os.path.join(self.t.name, "ext4")
        os.makedirs(os.path.join(d, "lost+found"))
        UW.ext4_ordner(d, (os.getuid(), os.getgid()))
        self.assertTrue(os.path.isdir(os.path.join(d, "SignageCast")))
        self.assertEqual(os.stat(os.path.join(d, "SignageCast")).st_mode & 0o777, 0o700)
        os.rmdir(os.path.join(d, "SignageCast"))
        os.symlink("/etc", os.path.join(d, "SignageCast"))                 # vom Datenträger untergeschoben: nichts tun
        with mock.patch.object(UW.os, "fchown") as fc:
            UW.ext4_ordner(d, (os.getuid(), os.getgid()))
        fc.assert_not_called()

    def test_wunschliste_streng(self):
        a = os.path.join(self.t.name, "usb-auftrag.json")
        with open(a, "w") as f:
            json.dump({"orte": [{"uuid": FAT, "schreiben": True}, {"uuid": EXT, "schreiben": "ja"}, {"uuid": "../../etc"},
                                {"uuid": "1A2B-3C4D; rm -rf /"}]}, f)
        self.assertEqual(UW.wunschliste(a), {FAT: True, EXT: False})       # nur echte UUIDs, schreiben nur bei true
        self.assertEqual(UW.wunschliste(a, mit_nummer=True)[1], 0)
        os.rename(a, a + ".echt")
        os.symlink(a + ".echt", a)                                         # Link: abgelehnt
        self.assertEqual(UW.wunschliste(a), {})
        os.unlink(a)
        os.link(a + ".echt", a)                                            # Hardlink: abgelehnt
        self.assertEqual(UW.wunschliste(a), {})
        os.unlink(a)
        with open(a, "w") as f:
            f.write(" " * (UW.MAX_AUFTRAG + 1))
        self.assertEqual(UW.wunschliste(a), {})
        os.unlink(a)
        os.mkfifo(a)                                                       # keine Pipe (würde blockieren)
        self.assertEqual(UW.wunschliste(a), {})
        self.assertEqual(UW.wunschliste(os.path.join(self.t.name, "fehlt", "x.json")), {})

    def test_eingehaengt_aus_mountinfo(self):
        m = os.path.join(self.t.name, "mountinfo")
        with open(m, "w") as f:
            f.write(f"36 25 8:33 / {UW.WURZEL}/{FAT} ro,nosuid,nodev,noexec,relatime shared:1 - vfat /dev/sdc1 ro\n"
                    f"37 25 8:49 / {UW.WURZEL}/{EXT} rw,nosuid,nodev,noexec shared:2 - ext4 /dev/sdd1 rw\n"
                    f"38 25 8:50 / {UW.WURZEL}/x/{FAT} rw - ext4 /dev/sdd2 rw\n"
                    "39 25 8:2 / / rw,relatime - ext4 /dev/sda2 rw\n")
        self.assertEqual(UW.eingehaengt(m), {FAT: {"ro": True}, EXT: {"ro": False}})

    def test_zustand_ohne_geheimes(self):
        with mock.patch.object(UW, "ZUSTAND_ORDNER", os.path.join(self.t.name, "run")):
            g = UW.suchen(lsblk(platte("sdc", kinder=[teil("sdc1", FAT)])))
            UW.zustand_schreiben(g, {FAT: {"ro": True}}, {}, {FAT: False, EXT: True})
            z = json.load(open(os.path.join(self.t.name, "run", "zustand.json")))
            self.assertEqual(os.stat(os.path.join(self.t.name, "run", "zustand.json")).st_mode & 0o777, 0o644)
        self.assertEqual(z["geraete"][0]["uuid"], FAT)
        self.assertTrue(z["geraete"][0]["eingebunden"])
        self.assertFalse(z["geraete"][0]["schreiben"])
        self.assertNotIn("geraet", z["geraete"][0])


class Speicherort(unittest.TestCase):
    """Art „usb“: nur angeschlossene Datenträger, nur eingebunden nutzbar, Wunschliste für den Helfer."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        t = self.t.name
        self.marke = os.path.join(t, "signagecast-usb.service")
        self.zustand = os.path.join(t, "zustand.json")
        self.wurzel = os.path.join(t, "media")
        os.makedirs(os.path.join(self.wurzel, FAT))
        self.p = mock.patch.multiple(USBS, MARKE=self.marke, ZUSTAND=self.zustand, WURZEL=self.wurzel,
                                     AUFTRAG=os.path.join(t, "usb-auftrag.json"))
        self.p.start()
        self.drin = set()
        self.p2 = mock.patch.object(USBS.os.path, "ismount", side_effect=lambda p: os.path.basename(p) in self.drin)
        self.p2.start()
        self.orte = SO.Speicherorte(os.path.join(t, "speicherorte.json"))

    def tearDown(self):
        self.p2.stop()
        self.p.stop()
        self.t.cleanup()

    def angeschlossen(self, *uuids):
        with open(self.zustand, "w") as f:
            json.dump({"zeit": 1, "geraete": [{"uuid": u, "fs": "vfat", "name": "FOTOS", "modell": "Stick", "groesse": 8 << 30,
                                               "eingebunden": u in self.drin, "schreiben": False, "fehler": ""} for u in uuids]}, f)

    def test_nur_direkt_auf_dem_rechner(self):
        self.angeschlossen(FAT)
        with self.assertRaises(Meldung) as f:                              # ohne Helfer (LXC, Docker)
            self.orte.speichern([{"art": "usb", "adresse": FAT}])
        self.assertEqual(f.exception.code, "so_usb_nicht")
        open(self.marke, "w").close()
        with mock.patch.dict(os.environ, {"SC_BETRIEB": "container"}):
            self.assertFalse(USBS.moeglich())

    def test_speichern_und_auftrag(self):
        open(self.marke, "w").close()
        self.angeschlossen(FAT)
        for d, code in (({"art": "usb", "adresse": "/dev/sda1"}, "so_usb_uuid"),
                        ({"art": "usb", "adresse": "../../etc"}, "so_usb_uuid"),
                        ({"art": "usb", "adresse": EXT}, "so_usb_fehlt")):          # nicht angeschlossen: nie ein freier Wert
            with self.assertRaises(Meldung, msg=str(d)) as f:
                self.orte.speichern([d])
            self.assertEqual(f.exception.code, code)
        with self.assertRaises(Meldung) as f:
            self.orte.speichern([{"art": "usb", "adresse": FAT}, {"art": "usb", "adresse": FAT}])
        self.assertEqual(f.exception.code, "so_usb_doppelt")
        self.orte.speichern([{"art": "usb", "adresse": FAT, "benutzer": "x", "passwort": "y", "schreiben": True}])
        o = self.orte.orte[0]
        self.assertEqual((o["name"], o["benutzer"], o["passwort"]), ("FOTOS", "", ""))   # Name vom Datenträger
        self.assertEqual(json.load(open(USBS.AUFTRAG))["orte"], [{"uuid": FAT, "schreiben": True}])
        self.assertEqual(os.stat(USBS.AUFTRAG).st_mode & 0o777, 0o600)
        self.assertEqual(self.orte.aussen()[0]["usb"]["angeschlossen"], True)
        self.assertEqual(self.orte.aussen()[0]["usb"]["eingebunden"], False)
        os.remove(self.zustand)                                            # abgezogen: Eintrag bleibt änderbar
        self.orte.speichern([dict(o, name="Archiv", schreiben=False)])
        self.assertEqual(json.load(open(USBS.AUFTRAG))["orte"], [{"uuid": FAT, "schreiben": False}])
        self.assertEqual(self.orte.aussen()[0]["usb"]["angeschlossen"], False)
        vorher = os.stat(USBS.AUFTRAG).st_mtime_ns                         # unverändert: Helfer nicht unnötig starten
        os.utime(USBS.AUFTRAG, ns=(1, 1))
        USBS.auftrag(self.orte.orte)
        self.assertEqual(os.stat(USBS.AUFTRAG).st_mtime_ns, 1)
        USBS.auftrag(self.orte.orte, suchen=True)                          # „Neu suchen“: immer schreiben
        self.assertNotEqual(os.stat(USBS.AUFTRAG).st_mtime_ns, 1)
        self.assertTrue(vorher)

    def test_uuid_schreibweise_und_kein_ordner_unter_media_signagecast(self):
        open(self.marke, "w").close()
        self.angeschlossen(FAT)
        self.orte.speichern([{"art": "usb", "adresse": FAT.lower()}])     # über API/MCP klein geschrieben
        self.assertEqual(self.orte.orte[0]["adresse"], FAT)
        with self.assertRaises(Meldung) as f:
            self.orte.speichern([{"art": "usb", "adresse": FAT}, {"art": "usb", "adresse": FAT.lower()}])
        self.assertEqual(f.exception.code, "so_usb_doppelt")
        alt = SO.LOKAL_WURZELN
        SO.LOKAL_WURZELN = (os.path.dirname(self.wurzel),)
        try:
            for p in (self.wurzel, os.path.join(self.wurzel, FAT)):       # so ginge die Prüfung „eingebunden“ verloren
                with self.assertRaises(Meldung) as f:
                    self.orte.speichern([{"art": "lokal", "adresse": p}])
                self.assertEqual(f.exception.code, "so_lokal_usb")
        finally:
            SO.LOKAL_WURZELN = alt

    def test_ausgehaengt_waehrend_des_lesens(self):
        open(self.marke, "w").close()
        self.angeschlossen(FAT)
        self.orte.speichern([{"id": "stick", "art": "usb", "adresse": FAT}])
        self.drin.add(FAT)
        z = SO.USB(self.orte.ort("stick"))                                 # Zugang angelegt, solange eingebunden
        self.drin.discard(FAT)                                             # dann ausgehängt (Helfer, umount -l)
        with self.assertRaises(Meldung) as f:
            z.liste("")
        self.assertEqual(f.exception.code, "so_usb_fehlt")
        alt = Lokal_liste = SO.Lokal.liste
        try:
            def liste_und_weg(selbst, rel):                                # mitten im Lesen ausgehängt
                aus = alt(selbst, rel)
                self.drin.discard(FAT)
                return aus
            self.drin.add(FAT)
            SO.Lokal.liste = liste_und_weg
            with self.assertRaises(Meldung) as f:
                SO.USB(self.orte.ort("stick")).liste("")
            self.assertEqual(f.exception.code, "so_usb_fehlt")
        finally:
            SO.Lokal.liste = Lokal_liste

    def test_warten_auf_die_eigene_anfrage(self):
        open(self.marke, "w").close()
        with open(self.zustand, "w") as f:
            json.dump({"zeit": 2 ** 40, "n": 1, "geraete": []}, f)           # neuer Zeitstempel, aber andere Anfrage
        self.assertFalse(USBS.warten(2, sekunden=0.3))
        n = USBS.auftrag([], suchen=True)
        self.assertEqual(json.load(open(USBS.AUFTRAG))["n"], n)
        with open(self.zustand, "w") as f:
            json.dump({"zeit": 1, "n": n, "geraete": []}, f)
        self.assertTrue(USBS.warten(n, sekunden=0.3))

    def test_abgezogen_nichts_lesen_nichts_schreiben(self):
        open(self.marke, "w").close()
        self.angeschlossen(FAT)
        self.orte.speichern([{"id": "stick", "art": "usb", "adresse": FAT, "schreiben": True}])
        for f in (lambda: self.orte.ordner("stick"), lambda: self.orte.info("stick", "a.jpg"),
                  lambda: self.orte.ablegen("stick", "x.zip", __file__)):
            with self.assertRaises(Meldung) as m:
                f()
            self.assertEqual(m.exception.code, "so_usb_fehlt")
        self.assertEqual(os.listdir(os.path.join(self.wurzel, FAT)), [])  # nichts in den leeren Einhängepunkt
        self.drin.add(FAT)                                                 # eingebunden: wie ein Ordner auf dem Server
        with open(os.path.join(self.wurzel, FAT, "a.jpg"), "wb") as f:
            f.write(b"x")
        self.assertEqual([x["name"] for x in self.orte.ordner("stick")["eintraege"]], ["a.jpg"])
        self.orte.ablegen("stick", "sich.zip", __file__)
        self.assertTrue(os.path.exists(os.path.join(self.wurzel, FAT, "sich.zip")))
        with self.assertRaises(Meldung):
            self.orte.ordner("stick", "../..")

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
    def test_abgleich_loescht_nichts_beim_abziehen(self):
        """Der Kern von Teil C: Stick ab -> der leere Einhängepunkt darf nicht als „alle Bilder gelöscht“ gelten."""
        open(self.marke, "w").close()
        self.angeschlossen(FAT)
        self.drin.add(FAT)
        fotos = os.path.join(self.wurzel, FAT, "fotos")
        os.makedirs(fotos)
        for n, farbe in (("1.jpg", "red"), ("2.jpg", "blue")):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c={farbe}:s=64x48", "-frames:v", "1", "-y",
                            os.path.join(fotos, n)], check=True)
        alt_orte, D.ORTE = D.ORTE, self.orte
        try:
            self.orte.speichern([{"id": "stick", "art": "usb", "adresse": FAT}])
            o = {"id": "usbgal", "name": "USB", "quelle": {"ort": "stick", "pfad": "fotos", "loeschen": True, "unterordner": False,
                                                          "intervall_min": 15}}
            D.galerie_abgleichen(o)
            self.assertEqual(len(D.GALERIE.liste("usbgal")), 2)
            shutil.rmtree(fotos)                                           # abgezogen: Einhängepunkt leer, nicht eingebunden
            self.drin.discard(FAT)
            D.galerie_abgleichen(o)
            st = D.abgleich_status("usbgal")
            self.assertEqual(st["fehler_m"]["code"], "so_usb_fehlt")
            self.assertEqual((st["weg"], len(D.GALERIE.liste("usbgal"))), (0, 2))
        finally:
            D.ORTE = alt_orte
            D.GALERIE.loeschen("usbgal", [e["id"] for e in D.GALERIE.liste("usbgal")])

    def test_zu_erledigen(self):
        open(self.marke, "w").close()
        self.angeschlossen(FAT)
        self.assertEqual(TD.art("usb:stick"), "warn")
        alt_orte = AS.ORTE
        AS.ORTE = self.orte
        try:
            self.orte.speichern([{"id": "stick", "name": "Archiv", "art": "usb", "adresse": FAT}])
            w = [x for x in AS.todo_warnungen(AS.einst()) if x["key"].startswith(("usb:", "speicherort:"))]
            self.assertEqual(w, [{"key": "usb:stick", "name": "Archiv", "fehler": ""}])
            self.drin.add(FAT)
            self.assertEqual([x for x in AS.todo_warnungen(AS.einst()) if x["key"].startswith(("usb:", "speicherort:"))], [])
        finally:
            AS.ORTE = alt_orte


class Schnittstellen(unittest.TestCase):
    def test_mcp_und_api(self):
        for w, aendert in (("list_usb_storage", False), ("add_usb_storage", True), ("delete_usb_storage", True)):
            self.assertIn(w, MCP.WERKZEUGE)
            self.assertEqual(bool(MCP.WERKZEUGE[w][3]), aendert, w)
        wege = {(m, p): w for m, p, w, _ in V1.ROUTEN}
        self.assertEqual(wege[("GET", "/speicherorte/usb")], "list_usb_storage")
        self.assertEqual(wege[("POST", "/speicherorte/usb")], "add_usb_storage")
        self.assertEqual(wege[("DELETE", "/speicherorte/usb/{id}")], "delete_usb_storage")
        import rollen as R
        for rolle in ("inhalte", "lesen"):                                 # Speicherorte ändern nur „verwalten“
            self.assertFalse(R.erlaubt(rolle, "POST", "/api/speicherorte/usb", b"{}"))
            self.assertFalse(R.erlaubt(rolle, "POST", "/api/speicherorte", b'{"orte": []}'))

    def test_mcp_fuegt_hinzu_ohne_passwoerter_zu_aendern(self):
        orte = [{"id": "nas", "name": "NAS", "art": "smb", "adresse": "smb://nas/a", "benutzer": "b", "passwort": "••••", "schreiben": False,
                 "zustand": None, "unverschluesselt": False}]
        gesendet = []

        def get(pfad, **q):
            return {"usb": {"moeglich": True, "geraete": []}} if pfad.endswith("/usb") else {"orte": orte}
        with mock.patch.object(MCP, "get", side_effect=get), mock.patch.object(MCP, "post", side_effect=lambda p, d: gesendet.append((p, d)) or {}):
            MCP.w_add_usb_storage({"uuid": FAT, "name": "Stick", "write": True})
            with self.assertRaises(MCP.Fehler):
                MCP.w_delete_usb_storage({"id": "nas"})                    # nur USB-Speicherorte
        self.assertEqual(gesendet[0][0], "/api/speicherorte")
        neu = gesendet[0][1]["orte"]
        self.assertEqual(neu[0]["passwort"], "••••")                       # bleibt unverändert (Maske)
        self.assertEqual({k: neu[1][k] for k in ("art", "adresse", "schreiben", "name")},
                         {"art": "usb", "adresse": FAT, "schreiben": True, "name": "Stick"})
        self.assertEqual(len(gesendet), 1)

    def test_texte_de_en(self):
        import meldung as M
        en = open(os.path.join(BASIS, "cockpit", "signagecast", "texte-en.js"), encoding="utf-8").read()
        for c in ("so_usb_fehlt", "so_usb_uuid", "so_usb_nicht", "so_usb_doppelt"):
            self.assertIn(c, M.DE)
            self.assertIn(c + ":", en)

    def test_installation(self):
        sh = open(os.path.join(BASIS, "installieren.sh")).read()
        self.assertIn('if [ "$UMGEBUNG" = none ]; then', sh.split("signagecast-usb.service")[0][-600:])   # nicht in Containern
        regel = open(os.path.join(BASIS, "render", "90-signagecast-usb.rules")).read()
        self.assertIn('ENV{ID_BUS}=="usb"', regel)
        dienst = open(os.path.join(BASIS, "render", "signagecast-usb.service")).read()
        self.assertIn("python3 -I /opt/signagecast/werkzeug/usb.py", dienst)


if __name__ == "__main__":
    unittest.main()
