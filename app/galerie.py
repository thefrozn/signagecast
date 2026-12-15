# Galerie (seit 0.45): Ordner mit Bildern und PDFs, direkt in SignageCast hochgeladen (kein Cloud-Dienst).
# Die Ordner selbst (Kennung, Name) stehen in den Einstellungen ("galerie": {"ordner": […]}) und damit in der Sicherung;
# der Inhalt liegt in DATEN/galerie:
#   dateien/<prüfsumme>.jpg|png    Bild, beim Hochladen auf höchstens 3840 x 2160 verkleinert (nur diese Fassung bleibt)
#   dateien/<prüfsumme>/1.jpg …    PDF, Seite für Seite (app/pdf.py)
#   dateien/<prüfsumme>.k.jpg      Vorschaubild für die Verwaltung (320 px breit)
#   dateien/<prüfsumme>.hd.jpg     Full-HD-Fassung (≤ 1920 x 1080), nur wenn das Bild größer ist; ebenso <prüfsumme>/<n>.hd.jpg
#                                  je PDF-Seite. Die TV-Seite nimmt sie, solange der Baustein nicht mehr Bildpunkte hat –
#                                  ein dekodiertes 4K-Bild belegt im Browser ~30 MB, die Full-HD-Fassung ~8 MB (gemessen 0.45:
#                                  +220 MB RAM im Chromium der Aufnahme mit 4K-Bildern)
#   eintraege.json                 {ordner-id: [{"id", "name", "art": bild|pdf|video, "datei", "seiten", "zeit", "bytes"}]}
# Seit 0.73 ist ein Ordner eine Playlist (app/playlist.py): Einträge können Videos aus der Mediathek sein (art „video“,
# datei liegt unter DATEN/medien, laenge_s) und tragen optional dauer_s, ab/bis, tage, von/bis_uhr.
# Gleicher Inhalt = gleiche Prüfsumme: liegt ein Bild in zwei Ordnern, gibt es die Datei nur einmal.
# Die Bilder kommen nicht in die Sicherung (die ZIP entsteht im Arbeitsspeicher, Gigabytes wären zu viel).
import hashlib, json, os, re, shutil, subprocess, threading, time
import datenbank as DB
import jsondatei as JD
import kompakt as KOMPAKT

from meldung import Meldung
import pdf as PDF
import playlist as PLY

ORDNER_ID = re.compile(r"[a-z0-9]{2,12}")
SCHONFRIST_S = 7 * 86400                      # verwaiste Playlists (z. B. nach dem Einspielen einer Sicherung, Audit D2)
NAME = re.compile(r"[0-9a-f]{16}")
MAX_BILD = 50 * 1024 * 1024
MAX_PDF = 100 * 1024 * 1024
MAX_EINTRAEGE = 1000                   # je Ordner
MAX_PIXEL = 100_000_000                # größer ist kein Foto, sondern ein Speicherfresser beim Dekodieren
BREITE, HOEHE = 3840, 2160
HD_B, HD_H = 1920, 1080
KLEIN = 320
EINSTELLUNG = ("dauer_s", "ab", "bis", "tage", "von", "bis_uhr")   # seit 0.73: je Eintrag (gehört zur Playlist, nicht zur Datei)
# Pixelformate mit Durchsichtigkeit -> als PNG behalten (sonst JPG)
ALPHA = {"rgba", "bgra", "argb", "abgr", "ya8", "ya16be", "ya16le", "rgba64be", "rgba64le", "pal8", "yuva420p", "yuva444p",
         "gbrap", "gbrap16le", "gbrap16be"}


def art_erkennen(kopf):
    """-> "bild" | "pdf" aus den ersten Bytes, sonst Meldung (HEIC mit eigenem Hinweis)."""
    if kopf[:3] == b"\xff\xd8\xff" or kopf[:8] == b"\x89PNG\r\n\x1a\n" or kopf[:4] == b"GIF8" or (kopf[:4] == b"RIFF" and kopf[8:12] == b"WEBP"):
        return "bild"
    if PDF.ist_pdf(kopf):
        return "pdf"
    if kopf[4:8] == b"ftyp" and kopf[8:12] in (b"heic", b"heix", b"hevc", b"heim", b"heis", b"mif1", b"msf1", b"avif"):
        raise Meldung("gal_heic")
    raise Meldung("gal_art")


def _pruefsumme(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]


def _ffmpeg(args, zeit_s=90):
    try:
        r = subprocess.run(KOMPAKT.hintergrund(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-threads",
                                                "1" if KOMPAKT.aktiv() else "2"] + args),
                           capture_output=True, timeout=zeit_s)
    except subprocess.TimeoutExpired:
        raise Meldung("gal_zeit", s=zeit_s) from None
    return r.returncode, r.stderr.decode("utf-8", "replace").strip()


def bild_umwandeln(pfad, ziel, name):
    """Bild -> ziel/<name>.jpg|png (höchstens 3840 x 2160, Drehung aus EXIF angewendet). -> Dateiname."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,pix_fmt",
                            "-of", "json", pfad], capture_output=True, text=True, timeout=30)
        s = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    except (OSError, subprocess.TimeoutExpired, ValueError):
        raise Meldung("gal_kaputt", d="ffprobe") from None
    b, h = int(s.get("width") or 0), int(s.get("height") or 0)
    if not b or not h:
        raise Meldung("gal_kaputt", d="?")
    if b * h > MAX_PIXEL:
        raise Meldung("gal_pixel", mp=round(b * h / 1e6))
    endung = "png" if s.get("pix_fmt") in ALPHA else "jpg"
    datei = f"{name}.{endung}"
    tmp = os.path.join(ziel, f".neu-{name}.{endung}")
    skal = f"scale=w='min({BREITE},iw)':h='min({HOEHE},ih)':force_original_aspect_ratio=decrease:flags=lanczos"
    code, fehler = _ffmpeg(["-i", pfad, "-frames:v", "1", "-vf", skal] + (["-q:v", "3"] if endung == "jpg" else []) +
                           ["-update", "1", "-y", tmp])
    if code != 0 or not os.path.exists(tmp) or not os.path.getsize(tmp):
        _weg(tmp)
        raise Meldung("gal_kaputt", d=(fehler.splitlines() or ["?"])[-1][:160])
    os.replace(tmp, os.path.join(ziel, datei))
    return datei


def hd_fassung(quelle, ziel):
    """Full-HD-Fassung (JPG) neben das Bild legen, wenn es größer als 1920 x 1080 ist. -> True, wenn angelegt."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", quelle],
                           capture_output=True, text=True, timeout=30)
        b, h = (int(x) for x in r.stdout.strip().split(",")[:2])
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return False
    if b <= HD_B and h <= HD_H:
        return False
    tmp = ziel + ".neu.jpg"
    code, _ = _ffmpeg(["-i", quelle, "-frames:v", "1", "-vf", f"scale=w={HD_B}:h={HD_H}:force_original_aspect_ratio=decrease:flags=lanczos",
                       "-q:v", "3", "-update", "1", "-y", tmp], 60)
    if code == 0 and os.path.exists(tmp):
        os.replace(tmp, ziel)
        return True
    _weg(tmp)
    return False


def vorschau(quelle, ziel):
    """Kleines Vorschaubild (JPG, 320 px breit) für die Verwaltung – Fehler sind egal (dann ohne Vorschau)."""
    tmp = ziel + ".neu.jpg"
    code, _ = _ffmpeg(["-i", quelle, "-frames:v", "1", "-vf", f"scale='min({KLEIN},iw)':-2:flags=bilinear", "-q:v", "5", "-update", "1", "-y", tmp], 30)
    if code == 0 and os.path.exists(tmp):
        os.replace(tmp, ziel)
    else:
        _weg(tmp)


def _weg(pfad):
    try:
        if os.path.isdir(pfad):
            shutil.rmtree(pfad, ignore_errors=True)
        else:
            os.remove(pfad)
    except OSError:
        pass


class Galerie:
    def __init__(self, wurzel):
        self.wurzel = wurzel
        self.dateien = os.path.join(wurzel, "dateien")
        self.index = os.path.join(wurzel, "eintraege.json")
        self.sperre = threading.RLock()
        self.umwandeln = threading.Lock()      # immer nur eine Umwandlung gleichzeitig (CPU der Fernseher geht vor)
        self.verwaist = {}                     # Ordner ohne Playlist -> seit (nur im Speicher: nach Neustart neu gezählt)
        self.laden()

    def laden(self):
        """Seit 0.79 aus der Datenbank (Tabelle playlist_eintrag), sobald die JSON-Dateien übernommen sind."""
        d = {}
        if DB.aktiv():
            d = DB.eintraege_lesen()
        else:
            try:
                with open(self.index) as f:
                    d = json.load(f)
            except (OSError, ValueError):
                pass
        with self.sperre:
            self.daten = {k: v for k, v in d.items() if ORDNER_ID.fullmatch(k) and isinstance(v, list)} if isinstance(d, dict) else {}

    def _speichern(self):
        if DB.aktiv():
            DB.eintraege_schreiben(self.daten)
        os.makedirs(self.wurzel, exist_ok=True)
        try:                    # seit 0.81 auch mit Datenbank: für ein „Zurück“ auf 0.78 (sonst löscht es die Bilder)
            JD.schreiben(self.index, self.daten, ensure_ascii=False)
        except OSError as f:
            if not DB.aktiv():
                raise
            print("Galerie: eintraege.json nicht geschrieben –", f, flush=True)

    def liste(self, oid):
        with self.sperre:
            return [dict(e) for e in self.daten.get(oid, [])]

    def anzahl(self, oid):
        with self.sperre:
            return len(self.daten.get(oid, []))

    def stand(self, oid, ok=None, ordner=None, jetzt=None):
        """Kurzer Fingerabdruck des Ordnerinhalts – die TV-Seite lädt die Liste nur neu, wenn er sich ändert.
        ok (seit 0.72): ok(prüfsumme) -> darf jetzt laufen (Gültigkeit aus der Mediathek); ändert sie sich, ändert sich der Stand.
        Seit 0.73 auch Zeitregel und Dauer der Einträge (ordner = Einstellungen der Playlist)."""
        roh = json.dumps([(f["u"], f["n"], f.get("d"), f.get("v")) for f in self.folien(oid, ok, ordner, jetzt)])
        return hashlib.sha1(roh.encode()).hexdigest()[:10]

    def folien(self, oid, ok=None, ordner=None, jetzt=None, alle=False):
        """Alles, was die TV-Seite zeigt: je Bild eine Folie, je PDF-Seite eine, je Video eine (v, Länge d); Reihenfolge =
        eigene Reihenfolge. ok wie bei stand(): nicht (mehr) gültige Dateien fehlen; ebenso Einträge, deren Zeitraum,
        Wochentag oder Uhrzeit gerade nicht passt (seit 0.73). d = Dauer in Sekunden, ohne d gilt die des Bausteins.
        alle: jeden Eintrag, ohne Gültigkeit und Zeitregel (Offline-Kopie: was später laufen kann, liegt schon bereit)."""
        aus, ordner = [], ordner or {}
        jetzt = jetzt or time.localtime()
        for i, e in enumerate(self.liste(oid)):
            if not alle and ((ok and not ok(e["id"])) or not PLY.laeuft(e, jetzt)):
                continue
            d = PLY.dauer(e, ordner)
            extra = {"d": d} if d else {}
            if e["art"] == "video":
                aus.append(dict({"u": f"medien/{e['datei']}", "n": e["name"], "z": e["zeit"], "i": i, "v": 1}, **extra))
            elif e["art"] == "pdf":
                aus += [dict({"u": f"galerie/{e['id']}/{n}.jpg", "n": e["name"], "z": e["zeit"], "i": i},
                             **({"h": f"galerie/{e['id']}/{n}.hd.jpg"} if e.get("hd") else {}), **extra) for n in range(1, e["seiten"] + 1)]
            else:
                aus.append(dict({"u": f"galerie/{e['datei']}", "n": e["name"], "z": e["zeit"], "i": i},
                                **({"h": f"galerie/{e['id']}.hd.jpg"} if e.get("hd") else {}), **extra))
        return aus

    def video_aufnehmen(self, oid, h, datei, name, laenge_s, bytes_=0):
        """Seit 0.73: Video der Mediathek (liegt unter DATEN/medien) als Eintrag aufnehmen -> Eintrag (schon da = derselbe)."""
        if not ORDNER_ID.fullmatch(oid or "") or not NAME.fullmatch(h or "") or not re.fullmatch(r"[0-9a-f]{16}\.(mp4|webm)", datei or ""):
            raise Meldung("gal_ordner")
        with self.sperre:
            schon = next((e for e in self.daten.get(oid, []) if e["id"] == h), None)
            if schon:
                return dict(schon)
            if len(self.daten.get(oid, [])) >= MAX_EINTRAEGE:
                raise Meldung("gal_viele", n=MAX_EINTRAEGE)
            e = {"id": h, "name": re.sub(r"[\x00-\x1f]", "", str(name or h))[:80] or h, "art": "video", "datei": datei, "seiten": 1,
                 "zeit": int(time.time()), "bytes": int(bytes_ or 0), "hd": False, "laenge_s": max(1, int(laenge_s or 1))}
            self.daten.setdefault(oid, []).append(e)
            self._speichern()
        return dict(e)

    def einstellen(self, oid, h, d):
        """Seit 0.73: Dauer, Zeitraum, Wochentage und Uhrzeit eines Eintrags setzen (leer = ohne) -> Eintrag."""
        neu = PLY.eintrag_pruefen(d)
        with self.sperre:
            e = next((e for e in self.daten.get(oid, []) if e["id"] == h), None)
            if not e:
                raise Meldung("mt_unbekannt")
            for k in EINSTELLUNG:
                e.pop(k, None)
            e.update(neu)
            self._speichern()
            return dict(e)

    def belegt(self):
        summe = 0
        try:
            for n in os.listdir(self.dateien):
                p = os.path.join(self.dateien, n)
                if os.path.isdir(p):
                    summe += sum(os.path.getsize(os.path.join(p, x)) for x in os.listdir(p))
                else:
                    summe += os.path.getsize(p)
        except OSError:
            pass
        return summe

    def hinzufuegen(self, oid, pfad, name, grenze_bytes):
        """Hochgeladene Datei (pfad, wird nicht gelöscht) in den Ordner übernehmen -> Eintrag. Schon im Ordner = derselbe Eintrag."""
        if not ORDNER_ID.fullmatch(oid or ""):
            raise Meldung("gal_ordner")
        if self.anzahl(oid) >= MAX_EINTRAEGE:
            raise Meldung("gal_viele", n=MAX_EINTRAEGE)
        with open(pfad, "rb") as f:
            art = art_erkennen(f.read(16))
        groesse = os.path.getsize(pfad)
        if groesse > (MAX_PDF if art == "pdf" else MAX_BILD):
            raise Meldung("gal_gross", mb=(MAX_PDF if art == "pdf" else MAX_BILD) // (1024 * 1024))
        h = _pruefsumme(pfad)
        with self.sperre:
            schon = next((e for e in self.daten.get(oid, []) if e["id"] == h), None)
        if schon:
            return dict(schon)
        os.makedirs(self.dateien, exist_ok=True)
        with self.umwandeln:
            vorher = self.belegt()
            neu_angelegt = False
            if art == "pdf":
                neu_angelegt = not PDF.seiten(self.dateien, h)
                _, seiten = PDF.umwandeln(pfad, self.dateien)
                datei, bytes_ = None, sum(os.path.getsize(os.path.join(self.dateien, h, x)) for x in os.listdir(os.path.join(self.dateien, h)))
                erste = os.path.join(self.dateien, h, "1.jpg")
            else:
                vorhanden = next((x for x in (f"{h}.jpg", f"{h}.png") if os.path.exists(os.path.join(self.dateien, x))), None)
                datei = vorhanden or bild_umwandeln(pfad, self.dateien, h)
                neu_angelegt = not vorhanden
                seiten, bytes_ = 1, os.path.getsize(os.path.join(self.dateien, datei))
                erste = os.path.join(self.dateien, datei)
            if neu_angelegt and vorher + bytes_ > grenze_bytes:   # Grenze der Galerie: nicht übernehmen
                self._datei_weg(h)
                raise Meldung("gal_voll", gb=round(grenze_bytes / 1024 ** 3, 1))
            if art == "pdf":                   # Full-HD-Fassungen (siehe oben); hd nur, wenn jede Seite eine hat
                hd = all(os.path.exists(os.path.join(self.dateien, h, f"{n}.hd.jpg")) or
                         hd_fassung(os.path.join(self.dateien, h, f"{n}.jpg"), os.path.join(self.dateien, h, f"{n}.hd.jpg"))
                         for n in range(1, seiten + 1))
                bytes_ = sum(os.path.getsize(os.path.join(self.dateien, h, x)) for x in os.listdir(os.path.join(self.dateien, h)))
            else:
                hd = os.path.exists(os.path.join(self.dateien, f"{h}.hd.jpg")) or hd_fassung(erste, os.path.join(self.dateien, f"{h}.hd.jpg"))
                if hd:
                    bytes_ += os.path.getsize(os.path.join(self.dateien, f"{h}.hd.jpg"))
            if not os.path.exists(os.path.join(self.dateien, f"{h}.k.jpg")):
                vorschau(os.path.join(self.dateien, f"{h}.hd.jpg") if hd and art != "pdf" else erste, os.path.join(self.dateien, f"{h}.k.jpg"))
            e = {"id": h, "name": re.sub(r"[\x00-\x1f]", "", str(name or h))[:80] or h, "art": art, "datei": datei, "seiten": seiten,
                 "zeit": int(time.time()), "bytes": bytes_, "hd": hd}
            with self.sperre:                  # noch unter self.umwandeln: aufraeumen sieht nie eine Datei ohne Eintrag
                self.daten.setdefault(oid, []).append(e)
                self._speichern()
        return dict(e)

    def verknuepfen(self, oid, h):
        """Seit 0.72: Eintrag h, der schon in einem anderen Ordner liegt, auch in oid aufnehmen (die Datei gibt es nur einmal).
        -> Eintrag oder None (h liegt in keinem Ordner)."""
        if not ORDNER_ID.fullmatch(oid or ""):
            raise Meldung("gal_ordner")
        with self.sperre:
            schon = next((e for e in self.daten.get(oid, []) if e["id"] == h), None)
            if schon:
                return dict(schon)
            vorlage = next((e for l in self.daten.values() for e in l if e["id"] == h), None)
            if not vorlage:
                return None
            if len(self.daten.get(oid, [])) >= MAX_EINTRAEGE:
                raise Meldung("gal_viele", n=MAX_EINTRAEGE)
            e = {k: v for k, v in vorlage.items() if k not in EINSTELLUNG}   # Einstellungen gehören zur anderen Playlist
            e["zeit"] = int(time.time())
            self.daten.setdefault(oid, []).append(e)
            self._speichern()
        return dict(e)

    def pdf_uebernehmen(self, oid, quelle, h, name, grenze_bytes):
        """Seit 0.72: schon umgewandelte PDF-Seiten (DATEN/pdf/<h>/n.jpg) in den Ordner übernehmen – das PDF selbst wird
        nicht aufbewahrt. -> Eintrag."""
        if not ORDNER_ID.fullmatch(oid or "") or not NAME.fullmatch(h or ""):
            raise Meldung("gal_ordner")
        n = PDF.seiten(os.path.dirname(quelle), h)
        if not n:
            raise Meldung("mt_unbekannt")
        if self.anzahl(oid) >= MAX_EINTRAEGE:
            raise Meldung("gal_viele", n=MAX_EINTRAEGE)
        ziel = os.path.join(self.dateien, h)
        with self.umwandeln:
            vorher = self.belegt()
            os.makedirs(ziel, exist_ok=True)
            for i in range(1, n + 1):
                if not os.path.exists(os.path.join(ziel, f"{i}.jpg")):
                    shutil.copyfile(os.path.join(quelle, f"{i}.jpg"), os.path.join(ziel, f"{i}.jpg"))
            hd = all(os.path.exists(os.path.join(ziel, f"{i}.hd.jpg")) or
                     hd_fassung(os.path.join(ziel, f"{i}.jpg"), os.path.join(ziel, f"{i}.hd.jpg")) for i in range(1, n + 1))
            bytes_ = sum(os.path.getsize(os.path.join(ziel, x)) for x in os.listdir(ziel))
            if not self._benutzt(h) and vorher + bytes_ > grenze_bytes:
                self._datei_weg(h)
                raise Meldung("gal_voll", gb=round(grenze_bytes / 1024 ** 3, 1))
            if not os.path.exists(os.path.join(self.dateien, f"{h}.k.jpg")):
                vorschau(os.path.join(ziel, "1.jpg"), os.path.join(self.dateien, f"{h}.k.jpg"))
            e = {"id": h, "name": re.sub(r"[\x00-\x1f]", "", str(name or h))[:80] or h, "art": "pdf", "datei": None, "seiten": n,
                 "zeit": int(time.time()), "bytes": bytes_, "hd": hd}
            with self.sperre:
                self.daten.setdefault(oid, []).append(e)
                self._speichern()
        return dict(e)

    def eintrag(self, h):
        """Seit 0.73: irgendein Eintrag mit dieser Prüfsumme (für automatische Playlists: wo liegt die Datei?) oder None."""
        with self.sperre:
            return next((dict(e) for l in self.daten.values() for e in l if e["id"] == h), None)

    def eintraege_von(self, h):
        """Ordner, in denen h liegt (seit 0.72, „wo läuft das“)."""
        with self.sperre:
            return [oid for oid, l in self.daten.items() if any(e["id"] == h for e in l)]

    def _benutzt(self, h):
        return any(e["id"] == h for l in self.daten.values() for e in l)

    def _datei_weg(self, h):
        for n in (f"{h}.jpg", f"{h}.png", f"{h}.k.jpg", f"{h}.hd.jpg", h):
            _weg(os.path.join(self.dateien, n))

    def einspielen(self, d, medien):
        """Einträge aus einer Sicherung (Audit D2): je Playlist ersetzt, nur Einträge, deren Datei hier liegt (die ZIP
        enthält keine Fotos der Galerie) – Bild in dateien/, PDF als Ordner dateien/<id>/, Video in medien/;
        Playlists, die die Sicherung nicht kennt, bleiben (Schonfrist)."""
        def da(e):
            if not (isinstance(e, dict) and re.fullmatch(r"[0-9a-f]{16}", str(e.get("id")))):
                return False
            if e.get("art") == "pdf":
                return os.path.isdir(os.path.join(self.dateien, e["id"]))
            n = e.get("datei")
            if not (isinstance(n, str) and os.path.basename(n) == n and not n.startswith(".")):
                return False
            return os.path.exists(os.path.join(medien if e.get("art") == "video" else self.dateien, n))
        with self.sperre:
            for oid, liste in (d if isinstance(d, dict) else {}).items():
                if ORDNER_ID.fullmatch(str(oid)) and isinstance(liste, list):
                    self.daten[oid] = [e for e in liste if da(e)]
            self._speichern()

    def loeschen(self, oid, ids):
        """Einträge aus dem Ordner nehmen; Dateien, die kein Ordner mehr nutzt, gleich löschen. -> Anzahl."""
        ids = set(ids)
        with self.sperre:
            alt = self.daten.get(oid, [])
            self.daten[oid] = [e for e in alt if e["id"] not in ids]
            weg = [e["id"] for e in alt if e["id"] in ids]
            for h in weg:
                if not self._benutzt(h):
                    self._datei_weg(h)
            self._speichern()
        return len(weg)

    def ordnen(self, oid, ids):
        """Eigene Reihenfolge: ids in der neuen Reihenfolge (Fehlende bleiben hinten in alter Reihenfolge)."""
        with self.sperre:
            alt = self.daten.get(oid, [])
            pos = {h: i for i, h in enumerate(ids)}
            self.daten[oid] = sorted(alt, key=lambda e: (pos.get(e["id"], len(pos)), alt.index(e)))
            self._speichern()

    def umbenennen(self, oid, h, name):
        with self.sperre:
            for e in self.daten.get(oid, []):
                if e["id"] == h:
                    e["name"] = re.sub(r"[\x00-\x1f]", "", str(name))[:80] or h
            self._speichern()

    def aufraeumen(self, ordner_ids, alter_s=3600, schonfrist_s=0, sofort=()):
        """Inhalte gelöschter Ordner und Dateien ohne Eintrag entfernen (Reste abgebrochener Umwandlungen erst nach alter_s).
        Ordner ohne Playlist erst nach schonfrist_s – das stündliche Aufräumen gibt SCHONFRIST_S (Audit D2: nach dem
        Einspielen einer Sicherung, die sie nicht kennt, nicht gleich endgültig weg); in der Verwaltung gelöscht (sofort):
        gleich, ohne die anderen verwaisten mitzunehmen."""
        with self.sperre:
            jetzt = time.time()
            for k in [k for k in self.verwaist if k in ordner_ids or k not in self.daten]:
                del self.verwaist[k]
            weg = [k for k in self.daten if k not in ordner_ids
                   and (k in sofort or jetzt - self.verwaist.setdefault(k, jetzt) >= schonfrist_s)]
            for oid in weg:
                del self.daten[oid]
                self.verwaist.pop(oid, None)
            if weg:
                self._speichern()
        try:
            namen = os.listdir(self.dateien)
        except OSError:
            return
        for n in namen:
            p = os.path.join(self.dateien, n)
            m = re.fullmatch(r"([0-9a-f]{16})(\.k\.jpg|\.hd\.jpg|\.jpg|\.png)?", n)
            try:
                alt = time.time() - os.path.getmtime(p) > alter_s
            except OSError:
                continue
            if not m and not alt:              # .neu-…: gerade in Arbeit
                continue
            with self.umwandeln, self.sperre:  # nie während einer Umwandlung entscheiden
                if not m or not self._benutzt(m.group(1)):
                    _weg(p)
