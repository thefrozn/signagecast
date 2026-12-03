# USB-Datenträger als Speicherort (seit 0.87) – die Seite des Datendienstes (ohne root, nur Standardbibliothek).
# Einbinden und Aushängen macht allein der root-Helfer werkzeug/usb.py (signagecast-usb.service). Der Datendienst
#   - schreibt die Wunschliste (UUID + schreiben) nach usb-auftrag.json – die Path-Unit startet den Helfer,
#   - liest dessen Zustand aus /run/signagecast-usb/zustand.json (angeschlossene Datenträger, eingebunden, Fehler),
#   - greift nur auf /media/signagecast/<UUID> zu, und nur, wenn dort wirklich etwas eingebunden ist: Ist der
#     Datenträger abgezogen, ist der Ordner leer – ein Abgleich hielte sonst alle Dateien für gelöscht.
# Verfügbar nur, wenn der Helfer installiert ist (installieren.sh direkt auf einem Rechner: ISO, Kompakt-Image, Debian).
import json, os, re, time
import jsondatei as JD

WURZEL = os.environ.get("SC_USB_WURZEL", "/media/signagecast")
ZUSTAND = os.environ.get("SC_USB_ZUSTAND", "/run/signagecast-usb/zustand.json")
MARKE = os.environ.get("SC_USB_MARKE", "/etc/systemd/system/signagecast-usb.service")
AUFTRAG = os.path.join(os.environ.get("SC_DATEN", "/var/lib/signagecast"), "usb-auftrag.json")
UUID = re.compile(r"[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9A-Fa-f]{16}")
MAX_ZUSTAND = 256 * 1024


def moeglich():
    return os.environ.get("SC_BETRIEB") != "container" and os.path.exists(MARKE)


def pfad(uuid):
    return os.path.join(WURZEL, uuid)


def normal(uuid):
    """UUID so geschrieben, wie lsblk sie meldet: ext4 klein, FAT/exFAT/NTFS groß."""
    uuid = str(uuid or "").strip()
    return uuid.lower() if len(uuid) == 36 else uuid.upper()


def eingebunden(uuid):
    return bool(UUID.fullmatch(uuid or "")) and os.path.ismount(pfad(uuid))


def zustand():
    """{"zeit", "geraete": [{uuid, fs, name, modell, groesse, eingebunden, schreiben, fehler}]} – leer ohne Helfer."""
    try:
        with open(ZUSTAND, "rb") as f:
            d = json.loads(f.read(MAX_ZUSTAND))
        geraete = [g for g in d.get("geraete") or [] if isinstance(g, dict) and UUID.fullmatch(str(g.get("uuid") or ""))]
        return {"zeit": int(d.get("zeit") or 0), "n": d.get("n"), "geraete": geraete}
    except (OSError, ValueError, AttributeError, TypeError):
        return {"zeit": 0, "n": None, "geraete": []}


def geraet(uuid):
    return next((g for g in zustand()["geraete"] if g["uuid"] == uuid), None)


def auftrag(orte, suchen=False):
    """Wunschliste für den Helfer schreiben (nur USB-Speicherorte). suchen=True: auch ohne Änderung neu suchen lassen
    (die Path-Unit reagiert auf jedes Schreiben)."""
    if not moeglich():
        return False
    liste = [{"uuid": o["adresse"], "schreiben": bool(o["schreiben"])} for o in orte if o["art"] == "usb"]
    if not suchen:
        try:
            with open(AUFTRAG) as f:
                if json.load(f).get("orte") == liste:
                    return True                  # unverändert – den Helfer nicht unnötig starten
        except (OSError, ValueError, AttributeError):
            pass
    n = time.time_ns() // 1000                   # Nummer der Anfrage – der Helfer nennt sie im Zustand (warten)
    JD.schreiben(AUFTRAG, {"orte": liste, "n": n}, 0o600)
    return n


def warten(n, sekunden=8):
    """Nach einem Auftrag kurz auf den Zustand warten, den der Helfer genau für diese Anfrage (n) geschrieben hat."""
    ende = time.time() + sekunden
    while time.time() < ende:
        if zustand().get("n") == n:
            return True
        time.sleep(0.25)
    return False
