# Sicherung als ZIP: Einstellungen, Streamliste, Strikes, hochgeladene Bilder, Verlauf der Diagramme (und im Docker-
# Betrieb das Passwort der Verwaltung). Mit Zugangsdaten/Passwörtern nur verschlüsselt: AES-256 (WinZip-AES, über
# python3-pyzipper – das Passwort geht nie über eine Befehlszeile) und ein starkes Passwort ist Pflicht.
# Lesbar auch mit 7-Zip/WinRAR (nicht mit den Bordmitteln von Windows/macOS).
import collections.abc, io, json, os, re, time, zipfile

from meldung import Meldung
import jsondatei as JD

try:
    import pyzipper
except ImportError:                       # ohne pyzipper: nur unverschlüsselte Sicherungen
    pyzipper = None

ART = "signagecast-sicherung-zip"
NAME = re.compile(r"(auto|manuell)-\d{4}-\d{2}-\d{2}_\d{4}(-geheim)?\.zip")
BILD = re.compile(r"[0-9a-f]{16}\.(jpg|png)")
MAX_ZIP = 300 * 1024 * 1024


def passwort_pruefen(pw):
    """Mindestens 12 Zeichen und drei der vier Zeichenarten (klein, groß, Ziffer, Sonderzeichen) – ab 20 Zeichen reicht
    die Länge (Passphrase). Gleiche oder fortlaufende Zeichen allein sind kein Passwort."""
    pw = pw or ""
    if len(pw) < 12:
        raise Meldung("sich_pw_kurz")
    arten = sum(bool(re.search(m, pw)) for m in (r"[a-z]", r"[A-Z]", r"\d", r"[^a-zA-Z\d]"))
    if (arten < 3 and len(pw) < 20) or len(set(pw)) < 6:
        raise Meldung("sich_pw_schwach")


def erstellen(dateien, passwort=None, ziel=None):
    """dateien: {pfad im ZIP: bytes oder Pfad einer Datei auf der Platte} -> ZIP (bytes); mit Passwort AES-256.
    Mit ziel (offene Datei) wird direkt dorthin geschrieben – Dateien fließen dann stückweise (Audit B6)."""
    puffer = io.BytesIO() if ziel is None else ziel
    if passwort:
        if pyzipper is None:
            raise Meldung("sich_kein_aes")
        z = pyzipper.AESZipFile(puffer, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES)
        z.setpassword(passwort.encode())
        z.setencryption(pyzipper.WZ_AES, nbits=256)
    else:
        z = zipfile.ZipFile(puffer, "w", compression=zipfile.ZIP_DEFLATED)
    with z:
        for name, inhalt in dateien.items():
            if isinstance(inhalt, bytes):
                z.writestr(name, inhalt)
            else:
                try:
                    z.write(inhalt, name)
                except FileNotFoundError:     # beim Packen inzwischen gelöscht (Medium, Quelldatei) – fehlt eben
                    pass
    return puffer.getvalue() if ziel is None else None


class Inhalt(collections.abc.Mapping):
    """Die Dateien einer gelesenen Sicherung: erst beim Zugriff ausgepackt, groß stückweise über oeffnen() (Audit B6)."""
    def __init__(self, z, namen):
        self._z, self._namen = z, namen

    def __getitem__(self, name):
        with self.oeffnen(name) as f:
            return f.read()

    def oeffnen(self, name):
        if name not in self._namen:
            raise KeyError(name)
        try:
            return self._z.open(name)
        except RuntimeError:
            raise Meldung("sich_pw_falsch")

    def __iter__(self):
        return iter(self._namen)

    def __len__(self):
        return len(self._namen)


def lesen(roh, passwort=None):
    """ZIP -> {pfad: bytes} (als Inhalt, ausgepackt erst beim Zugriff). Verschlüsselt ohne/mit falschem Passwort -> Meldung."""
    if len(roh) > MAX_ZIP:
        raise Meldung("sich_zu_gross")
    try:
        z = (pyzipper.AESZipFile if pyzipper else zipfile.ZipFile)(io.BytesIO(roh))
    except zipfile.BadZipFile:
        raise Meldung("sich_ungueltig")
    infos = z.infolist()
    if any(i.flag_bits & 1 for i in infos):
        if pyzipper is None:
            raise Meldung("sich_kein_aes")
        if not passwort:
            raise Meldung("sich_pw_fehlt")
        z.setpassword(passwort.encode())
    namen = [i.filename for i in infos if not (i.is_dir() or i.filename.startswith("/") or ".." in i.filename.split("/"))]
    # zipfile liefert nie mehr als die angegebene Größe (sonst Fehler) – die Summe begrenzt also auch ZIP-Bomben
    if sum(i.file_size for i in infos if i.filename in namen) > MAX_ZIP * 2:
        raise Meldung("sich_zu_gross")
    aus = Inhalt(z, set(namen))
    if "manifest.json" not in aus:
        raise Meldung("sich_ungueltig")
    m = json.loads(aus["manifest.json"])
    if m.get("art") != ART:
        raise Meldung("sich_ungueltig")
    return aus


def verschluesselt(pfad):
    try:
        with zipfile.ZipFile(pfad) as z:
            return any(i.flag_bits & 1 for i in z.infolist())
    except (OSError, zipfile.BadZipFile):
        return None


def liste(ordner):
    aus = []
    try:
        namen = sorted(os.listdir(ordner), key=lambda n: os.path.getmtime(os.path.join(ordner, n)), reverse=True)   # neueste zuerst
    except OSError:
        return aus
    for n in namen:
        if NAME.fullmatch(n):
            p = os.path.join(ordner, n)
            aus.append({"name": n, "groesse": os.path.getsize(p), "zeit": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p))),
                        "auto": n.startswith("auto-"), "geheim": n.endswith("-geheim.zip"), "verschluesselt": verschluesselt(p)})
    return aus


def ablegen(ordner, roh, auto, geheim, behalten=None):
    """Sicherung speichern; bei automatischen nur die letzten `behalten` aufheben."""
    os.makedirs(ordner, mode=0o700, exist_ok=True)
    name = f"{'auto' if auto else 'manuell'}-{time.strftime('%Y-%m-%d_%H%M')}{'-geheim' if geheim else ''}.zip"
    pfad = os.path.join(ordner, name)
    JD.roh_schreiben(pfad, roh, 0o600)                    # seit 0.92.1 mit fsync – übersteht Stromausfall (Audit D4)
    for n in os.listdir(ordner):                          # Reste älterer Fassungen (.neu, ohne fsync geschrieben) und
        p = os.path.join(ordner, n)                       # abgebrochener Sicherungen (.tmp, älter als ein Tag – nie eine laufende)
        try:
            if n.endswith(".zip.neu") or (n.endswith(".zip.tmp") and time.time() - os.path.getmtime(p) > 86400):
                os.remove(p)
        except OSError:
            pass
    if auto and behalten:
        for alt in [x["name"] for x in liste(ordner) if x["auto"]][behalten:]:
            os.remove(os.path.join(ordner, alt))
    return name
