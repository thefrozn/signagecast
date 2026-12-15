# Eigene Medien: Bilder (JPG/PNG) und Videos (MP4/WebM) für das Videofenster. Hochladen in Stücken (große Videos über
# die Verwaltung), Art am Inhalt erkennen (nicht an der Endung), Dauer/Codec per ffprobe, Name = Prüfsumme.
import hashlib, json, os, re, secrets, shutil, subprocess, time

from meldung import Meldung

MAX_DATEI = 1024 * 1024 * 1024           # 1 GB je Datei
KENNUNG = re.compile(r"[a-z0-9]{8,24}")


def art_erkennen(kopf):
    """-> (art, endung) aus den ersten Bytes, sonst Meldung."""
    if kopf[:3] == b"\xff\xd8\xff":
        return "bild", "jpg"
    if kopf[:8] == b"\x89PNG\r\n\x1a\n":
        return "bild", "png"
    if kopf[4:8] == b"ftyp":                 # seit 0.72: QuickTime (iPhone) erkennen – wird umgewandelt
        return "video", "mov" if kopf[8:12] == b"qt  " else "mp4"
    if kopf[:4] == b"RIFF" and kopf[8:11] == b"AVI":
        return "video", "avi"
    if kopf[:4] == b"\x1a\x45\xdf\xa3":
        return "video", "webm"
    raise Meldung("med_art")


def video_pruefen(pfad):
    """Dauer (s) und Video-Codec; H.265 kann Chromium im Container nicht abspielen."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name",
                            "-of", "json", pfad], capture_output=True, text=True, timeout=60)
        d = json.loads(r.stdout or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        raise Meldung("med_kaputt")
    codec = next((s.get("codec_name") for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if not codec:
        raise Meldung("med_kaputt")
    if codec in ("hevc", "h265"):
        raise Meldung("med_hevc")
    return max(1, round(float((d.get("format") or {}).get("duration") or 0))), codec


class Hochladen:
    """Datei in Stücken annehmen: teil(kennung, nr, bytes) … fertig(kennung) -> (art, datei, dauer)."""

    def __init__(self, ordner, platz=None):
        self.ordner = ordner
        self.offen = {}                   # kennung -> {"pfad", "naechste", "groesse", "zeit", "max"}
        self.platz = platz                # seit 0.45: platz(bytes) prüft den freien Speicher (Meldung, wenn er nicht reicht)
        try:                              # Reste abgebrochener Uploads vor einem Neustart (Audit B14) – ein laufender schreibt
            for n in os.listdir(ordner):      # laufend, ist also jünger als eine Stunde
                p = os.path.join(ordner, n)
                if n.startswith(".upload-") and time.time() - os.path.getmtime(p) > 3600:
                    os.remove(p)
        except OSError:
            pass

    def teil(self, kennung, nr, daten, gesamt=0, max_bytes=MAX_DATEI):
        """Ein Stück annehmen. gesamt (seit 0.45) = angekündigte Größe der ganzen Datei: passt sie nicht, wird schon das
        erste Stück abgelehnt – es wird nichts erst übertragen und dann verworfen."""
        if not KENNUNG.fullmatch(kennung or ""):
            raise Meldung("med_upload")
        os.makedirs(self.ordner, exist_ok=True)
        for k in [k for k, v in self.offen.items() if time.time() - v["zeit"] > 3600]:   # liegen gebliebene
            self._weg(k)
        u = self.offen.get(kennung)
        if nr == 0:
            self._weg(kennung)
            if gesamt > max_bytes:
                raise Meldung("med_gross") if max_bytes == MAX_DATEI else Meldung("gal_gross", mb=max_bytes // (1024 * 1024))
            if self.platz:
                self.platz(max(gesamt, len(daten)) + sum(x["max_rest"] for x in self.offen.values()))
            u = self.offen[kennung] = {"pfad": os.path.join(self.ordner, f".upload-{kennung}"), "naechste": 0, "groesse": 0,
                                       "max": max_bytes, "max_rest": max(0, gesamt - len(daten)), "zeit": time.time()}
            open(u["pfad"], "wb").close()
        if not u or nr != u["naechste"]:
            raise Meldung("med_upload")
        u["groesse"] += len(daten)
        if u["groesse"] > u["max"]:
            self._weg(kennung)
            raise Meldung("med_gross") if u["max"] == MAX_DATEI else Meldung("gal_gross", mb=u["max"] // (1024 * 1024))
        if self.platz and nr:
            try:
                self.platz(len(daten))
            except Meldung:
                self._weg(kennung)          # Platte füllt sich (z. B. durch etwas anderes): abbrechen, Reste weg
                raise
        u["max_rest"] = max(0, u["max_rest"] - (len(daten) if nr else 0))
        with open(u["pfad"], "ab") as f:
            f.write(daten)
        u["naechste"], u["zeit"] = nr + 1, time.time()

    def fertig(self, kennung, umwandeln=False):
        """-> (art, datei, dauer). Seit 0.72 mit umwandeln=True: ein Video, das der Browser so nicht sicher abspielt, kommt
        als ("umwandeln", roh_pfad, info) zurück – der Aufrufer stellt es beim Umwandler an (app/mediathek.py)."""
        import mediathek as MT
        u = self.offen.pop(kennung, None)
        if not u:
            raise Meldung("med_upload")
        try:
            with open(u["pfad"], "rb") as f:
                art, endung = art_erkennen(f.read(16))
                f.seek(0)
                h = hashlib.sha256()
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            dauer = 15
            if art == "video":
                info = MT.video_info(u["pfad"])
                if umwandeln and MT.braucht_umwandlung(info, endung):
                    roh = os.path.join(self.ordner, f".roh-{kennung}.{endung}")
                    os.replace(u["pfad"], roh)
                    return "umwandeln", roh, info
                if info["codec"] in ("hevc", "h265"):
                    raise Meldung("med_hevc")
                if endung == "avi":
                    raise Meldung("med_art")
                endung = "mp4" if endung == "mov" else endung
                dauer = info["dauer"]
            name = f"{h.hexdigest()[:16]}.{endung}"
            os.replace(u["pfad"], os.path.join(self.ordner, name))
            return art, name, dauer
        except Exception:
            try:
                os.remove(u["pfad"])
            except OSError:
                pass
            raise

    def uebernehmen(self, pfad, max_bytes=MAX_DATEI):
        """Fertige Datei (seit 0.48: aus einem Speicherort geholt) wie ein vollständiges Hochladen anmelden -> Kennung.
        Die Datei wird verschoben; danach fertig()/fertig_roh() wie gewohnt."""
        kennung = secrets.token_hex(6)
        ziel = os.path.join(self.ordner, f".upload-{kennung}")
        os.makedirs(self.ordner, exist_ok=True)
        groesse = os.path.getsize(pfad)
        if groesse > max_bytes:
            os.remove(pfad)
            raise Meldung("med_gross") if max_bytes == MAX_DATEI else Meldung("gal_gross", mb=max_bytes // (1024 * 1024))
        shutil.move(pfad, ziel)
        self.offen[kennung] = {"pfad": ziel, "naechste": -1, "groesse": groesse, "max": max_bytes, "max_rest": 0, "zeit": time.time()}
        return kennung

    def fertig_roh(self, kennung):
        """Fertige Datei ohne Prüfung (z. B. PDF für app/pdf.py) -> Pfad; der Aufrufer löscht sie danach."""
        u = self.offen.pop(kennung, None)
        if not u:
            raise Meldung("med_upload")
        return u["pfad"]

    def _weg(self, kennung):
        u = self.offen.pop(kennung, None)
        if u:
            try:
                os.remove(u["pfad"])
            except OSError:
                pass


def neue_kennung():
    return secrets.token_hex(4)
