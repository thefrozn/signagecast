# SignageCast – Dateien im Ordner des Dienst-Benutzers als root sicher schreiben (seit 0.86, für installieren.sh).
# /etc/signagecast gehört dem Dienst-Benutzer `signagecast`. Bis 0.85 schrieb installieren.sh dort als root mit
# `> datei`, `touch`, `chown` und `chmod` – alle folgen einem Link: Wer den Dienst-Benutzer übernommen hatte, konnte z. B.
# mediamtx.yml als Link auf /etc/passwd anlegen und beim nächsten Update root machen lassen, was er will. Jetzt:
#   - der Ordner wird über ein Handle geöffnet und muss dem Dienst-Benutzer (oder root) gehören – ein Link auf /etc o. Ä.
#     wird abgelehnt
#   - schreiben: neue Datei im Ordner (O_EXCL, O_NOFOLLOW), Besitzer/Rechte über das Handle, dann umbenennen – ein
#     untergeschobener Link wird ersetzt, nie verfolgt
#   - rechte: nur eine echte Datei (O_NOFOLLOW), fchown/fchmod über das Handle
#   - lesen: nur eine echte Datei, höchstens 1 MB, ohne zu blockieren (keine Pipe)
#   sicher_schreiben.py schreiben <datei> <modus oktal>   (Inhalt von stdin)
#   sicher_schreiben.py rechte <datei> <modus oktal>
#   sicher_schreiben.py lesen <datei>                     (Ausgang 1: fehlt oder keine echte Datei)
import os, pwd, secrets, stat, sys

ORDNER = os.O_RDONLY | os.O_DIRECTORY
DATEI = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def besitzer():
    """(uid, gid) des Dienst-Benutzers; ohne ihn (Tests) die eigene Kennung."""
    try:
        p = pwd.getpwnam("signagecast")
        return p.pw_uid, p.pw_gid
    except KeyError:
        return os.geteuid(), os.getegid()


def ordner_auf(pfad):
    """Handle auf den Ordner der Datei. /etc/signagecast selbst darf ein Link von root sein (Kompakt-Image:
    -> /var/lib/signagecast/config); der Ordner, auf den es zeigt, muss dem Dienst-Benutzer gehören (installieren.sh legt
    ihn so an) – zeigt ein untergeschobener Link auf einen Ordner von root (/etc …), wird abgelehnt."""
    fd = os.open(os.path.dirname(os.path.abspath(pfad)) or "/", ORDNER)
    st = os.fstat(fd)
    if st.st_uid != besitzer()[0] or not stat.S_ISDIR(st.st_mode):
        os.close(fd)
        raise SystemExit(f"{os.path.dirname(pfad)}: Ordner gehört nicht dem Dienst-Benutzer – abgelehnt")
    return fd


def schreiben(pfad, modus, inhalt):
    dfd = ordner_auf(pfad)
    name, uid, gid = os.path.basename(pfad), *besitzer()
    try:
        tmp = f".{name}.{secrets.token_hex(4)}"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dfd)
        try:
            os.write(fd, inhalt)
            os.fchown(fd, uid, gid)
            os.fchmod(fd, modus)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


def oeffnen(pfad):
    dfd = ordner_auf(pfad)
    try:
        fd = os.open(os.path.basename(pfad), DATEI, dir_fd=dfd)
    finally:
        os.close(dfd)
    st = os.fstat(fd)
    # keine Gerätedatei/Pipe; kein Hardlink (mediamtx.yml -> /etc/passwd im selben Dateisystem); Besitzer Dienst oder root
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid not in (besitzer()[0], 0):
        os.close(fd)
        raise OSError("keine eigene, echte Datei")
    return fd


def rechte(pfad, modus):
    fd = oeffnen(pfad)
    try:
        os.fchown(fd, *besitzer())
        os.fchmod(fd, modus)
    finally:
        os.close(fd)


def lesen(pfad):
    fd = oeffnen(pfad)
    with os.fdopen(fd, "rb") as f:
        return f.read(2 ** 20)


def main(a):
    if len(a) == 3 and a[0] == "schreiben":
        return schreiben(a[1], int(a[2], 8), sys.stdin.buffer.read(2 ** 20))
    if len(a) == 3 and a[0] == "rechte":
        return rechte(a[1], int(a[2], 8))
    if len(a) == 2 and a[0] == "lesen":
        try:
            sys.stdout.buffer.write(lesen(a[1]))
        except OSError:
            return 1
        return 0
    raise SystemExit("sicher_schreiben.py schreiben|rechte <datei> <modus> | lesen <datei>")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
