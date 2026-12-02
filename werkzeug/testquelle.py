# SignageCast – Testdateien für Updates sicher lesen (seit 0.86, aufgerufen von werkzeug/aktualisieren.sh als root).
# Nur für Tests: update-quelle (andere Adresse für Releases) und update-tag (bestimmte Version). Die Signatur wird
# trotzdem geprüft. Bis 0.85 lagen sie in /etc/signagecast – der Ordner gehört dem Dienst-Benutzer: Wer ihn übernommen
# hatte, konnte root eine ältere Version installieren lassen oder per Link (update-tag -> /etc/shadow) root-Dateien als
# Teil der Download-Adresse nach außen schicken. Jetzt gilt:
#   - nur aus einem Ordner, der root gehört (700, kein Link): /var/lib/signagecast-aktualisierung, auf dem Kompakt-Image
#     /var/lib/signagecast/.system
#   - nur eine echte Datei von root (kein Link, keine Gerätedatei), höchstens 200 Byte
#   - update-quelle nur http(s)://…, update-tag nur vX.Y.Z
#   testquelle.py <ordner> update-quelle|update-tag   -> Wert oder nichts (Ausgang 0)
import os, re, stat, sys

FORM = {"update-quelle": re.compile(r"https?://[A-Za-z0-9.:/_-]{1,180}"), "update-tag": re.compile(r"v\d{1,3}\.\d{1,3}\.\d{1,3}")}


def lesen(ordner, name):
    if name not in FORM:
        return ""
    eigen = os.geteuid()                         # im Betrieb root; die Tests laufen mit ihrer eigenen Kennung
    try:
        dfd = os.open(ordner, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return ""
    try:
        st = os.fstat(dfd)
        if st.st_uid != eigen or stat.S_IMODE(st.st_mode) & 0o077:
            return ""
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd)
        except OSError:
            return ""
        with os.fdopen(fd, "rb") as f:
            fs = os.fstat(f.fileno())
            if not stat.S_ISREG(fs.st_mode) or fs.st_uid != eigen:
                return ""
            wert = f.read(201).decode("ascii", "replace").strip()
    finally:
        os.close(dfd)
    return wert if len(wert) <= 200 and FORM[name].fullmatch(wert) else ""


if __name__ == "__main__":
    if len(sys.argv) == 3:
        w = lesen(sys.argv[1], sys.argv[2])
        if w:
            print(w)
