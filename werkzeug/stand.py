#!/usr/bin/env python3
# SignageCast – „Stand vor dem Update“ (seit 0.85): vor jedem Update eine vollständige Sicherung von Programm und Daten,
# die „Stand vor dem Update wiederherstellen“ genau so zurückholt. Ersetzt den Rückbau der Datenbank (bis 0.84):
# Downgrades gehen nur noch über diesen Weg – die vorige Version bekommt ihre eigenen, unveränderten Daten zurück.
#
#   stand.py anlegen <basis> <version> [--programm DIR] [--daten DIR] [--etc DIR] [--liste-nach DATEI]
#   stand.py wiederherstellen <basis> [<name>] [--programm DIR] [--daten DIR] [--etc DIR] [--liste-nach DATEI]
#   stand.py liste <basis>          (JSON, nur vollständige Stände, neuester zuerst)
#   stand.py reparieren <basis>     einen durch Stromausfall halben Tausch zu Ende bringen (beim Start des Dienstes, root)
#
# Läuft als root (installieren.sh, aktualisieren.sh, im Container start.sh) mit python3 -I. Dienst angehalten.
# Inhalt eines Stands <basis>/<version>-<JJJJMMTT-HHMMSS>/:
#   programm/  Kopie des Programmordners (echte Kopie – die Installation überschreibt Dateien an Ort und Stelle)
#   daten/     der Datenordner: kleine Dateien und die Datenbank kopiert, Mediendateien als HARDLINKS (sie werden nur
#              über neue Dateien ersetzt, nie an Ort und Stelle beschrieben – belegen also keinen zusätzlichen Platz,
#              außer der Datenordner liegt auf einem anderen Dateisystem). Caches (Browser-Profile, Laufzeit) nicht.
#   etc/       die Einstellungen (/etc/signagecast)
#   stand.json Version, Zeit, Liste aller Dateien; zuletzt geschrieben = vollständig
# Es bleiben die letzten zwei Stände (BEHALTEN).
#
# Sicherheit (der Datenordner gehört dem Dienst-Benutzer – root darf dort keinem Link folgen):
# - <basis> muss root gehören, Rechte 700, kein Link; danach nur noch über einen festen Ordner-Handle (/proc/self/fd/N),
#   ein Umbenennen oder Austauschen des Ordners wirkt nicht mehr.
# - Im Datenordner arbeitet root nur über Ordner-Handles mit O_NOFOLLOW (openat/mkdirat/linkat/renameat): ein während
#   des Laufs gegen einen Link getauschter Ordner bricht ab, statt dass root anderswo liest oder schreibt.
# - Wiederhergestellt wird in einen neuen Ordner, der root gehört (700); erst wenn er fertig ist, bekommen seine Einträge
#   ihre Eigentümer – von unten nach oben, der oberste zuletzt –, dann wird getauscht.
# - Jeder Pfad aus stand.json wird geprüft (relativ, ohne ..). Übernommen werden nur Dateien des Dienst-Benutzers oder
#   root, keine Geräte/FIFOs (andere werden ausgelassen).
# - Tausch mit Protokoll (tausch.json): ein Stromausfall mittendrin wird beim nächsten Start zu Ende gebracht.
import errno, json, os, shutil, stat, sys, time

BEHALTEN = 2
RESERVE = 2 * 1024 ** 3                     # wie der Speicherwächter: 2 GB oder 10 % der Platte bleiben immer frei
HARDLINK = {"galerie", "medien", "einspieler", "pdf", "bilder", "quelldateien", "webbild", "mediathek", "player", "piper",
            "sicherungen"}
CACHE = {"run", ".cache", ".config", ".local"}                     # und alles, was mit chromium beginnt
LAUFEND = ("update-anfrage", "aktualisierung", "staende.json", ".stand-wiederherstellen")   # bleiben aktuell
# .system (seit 0.86, Kompakt-Image): A/B-Zustand, Passwort-Datei, Hostname, WLAN – gehört zum Gerät, nicht zum Stand
INTERN = (".staende", ".stand-neu", ".stand-alt", ".version", ".system")
DB = "signagecast.db"
ORDNER = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
LESEN = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class Abbruch(Exception):
    pass


# ---------- Hilfen ----------
def _cache(name):
    return name in CACHE or name.startswith("chromium") or (name.startswith("kette-") and name.endswith((".pids", ".skript")))


def _ausgelassen(rel, name):
    if name.startswith((".upload-", ".abgleich-")) or name.endswith((".tmp", ".neu")):
        return True                                                 # halbe Uploads und Zwischendateien
    if rel == "" and (name.startswith(LAUFEND) or name in INTERN or name in (DB + "-wal", DB + "-shm")):
        return True
    return rel == "" and _cache(name)


def _uids():
    import pwd
    try:
        return {0, os.geteuid(), pwd.getpwnam("signagecast").pw_uid}
    except KeyError:
        return {0, os.geteuid()}


def _root():
    return os.geteuid() == 0                     # im Betrieb immer; die Tests laufen ohne root


def _rel_ok(rel):
    """Pfad aus stand.json: relativ, ohne .., ohne leere Teile."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\0" in rel:
        return False
    teile = rel.split("/")
    return all(t not in ("", ".", "..") for t in teile) and os.path.normpath(rel) == rel


def _ordner_auf(pfad):
    """Ordner-Handle ohne Link als letztem Glied (die Eltern von pfad gehören root)."""
    return os.open(pfad, ORDNER)


def _unter(top_fd, rel, anlegen=False, modus=0o700):
    """Handle auf top/rel – jedes Glied einzeln mit O_NOFOLLOW (ein getauschter Ordner bricht ab)."""
    fd = os.dup(top_fd)
    try:
        for teil in [t for t in rel.split("/") if t]:
            try:
                neu = os.open(teil, ORDNER, dir_fd=fd)
            except FileNotFoundError:
                if not anlegen:
                    raise
                os.mkdir(teil, modus, dir_fd=fd)
                neu = os.open(teil, ORDNER, dir_fd=fd)
            os.close(fd)
            fd = neu
        return fd
    except BaseException:
        os.close(fd)
        raise


def _basis(basis, anlegen):
    """<basis> prüfen und als festen Pfad /proc/self/fd/N zurückgeben (dazu den Handle)."""
    if anlegen and not os.path.lexists(basis):
        os.mkdir(basis, 0o700)
    try:
        fd = os.open(basis, ORDNER)
    except FileNotFoundError:
        raise Abbruch("kein Stand vor dem Update vorhanden") from None
    except OSError:
        raise Abbruch(f"{basis}: kein Ordner (oder ein Link) – abgelehnt") from None
    st = os.fstat(fd)
    if (_root() and st.st_uid != 0) or stat.S_IMODE(st.st_mode) & 0o077:
        os.close(fd)
        raise Abbruch(f"{basis}: gehört nicht root oder ist für andere lesbar – abgelehnt")
    return fd, f"/proc/self/fd/{fd}"


def _kopie_fd(src_fd, name, ziel_fd, zname, uids):
    """Datei name (unter src_fd) nach zname (unter ziel_fd) – nie einem Link folgen; nur normale Dateien erlaubter
    Eigentümer. -> stat der Quelle oder None (ausgelassen)."""
    try:
        q = os.open(name, LESEN, dir_fd=src_fd)
    except OSError:
        return None
    try:
        st = os.fstat(q)
        if not stat.S_ISREG(st.st_mode) or st.st_uid not in uids:
            return None
        z = os.open(zname, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=ziel_fd)
        try:
            while True:
                b = os.read(q, 1 << 20)
                if not b:
                    break
                os.write(z, b)
            os.fchmod(z, stat.S_IMODE(st.st_mode))
            if _root():
                os.fchown(z, st.st_uid, st.st_gid)
            os.utime(z, ns=(st.st_atime_ns, st.st_mtime_ns))
        finally:
            os.close(z)
        return st
    finally:
        os.close(q)


def _link_fd(src_fd, name, ziel_fd, zname, uids):
    """Hardlink (Quelle ohne Link zu folgen); auf einem anderen Dateisystem: kopieren. -> (stat, verlinkt) oder None."""
    try:
        os.link(name, zname, src_dir_fd=src_fd, dst_dir_fd=ziel_fd, follow_symlinks=False)
    except OSError as f:
        if f.errno not in (errno.EXDEV, errno.EMLINK, errno.EPERM):
            return None
        st = _kopie_fd(src_fd, name, ziel_fd, zname, uids)
        return (st, False) if st else None
    st = os.stat(zname, dir_fd=ziel_fd, follow_symlinks=False)
    if not stat.S_ISREG(st.st_mode) or st.st_uid not in uids:    # inzwischen getauscht: wieder weg
        os.unlink(zname, dir_fd=ziel_fd)
        return None
    return st, True


# ---------- Liste ----------
def _staende(bpfad):
    aus = []
    for n in os.listdir(bpfad):
        if n.endswith(".neu") or n.startswith("."):
            continue
        try:
            m = json.load(open(os.path.join(bpfad, n, "stand.json")))
        except (OSError, ValueError):
            continue
        if isinstance(m, dict):
            aus.append(dict(m, name=n))
    return sorted(aus, key=lambda m: m.get("zeit", 0), reverse=True)


def liste_ablegen(bpfad, ziel):
    """Liste für die Verwaltung (Version, Zeit) in den Ordner der Datei – tmp dort (O_EXCL, kein Link) und ersetzen:
    so auch über Dateisystemgrenzen, und root folgt keinem untergeschobenen Link."""
    if not ziel:
        return
    inhalt = json.dumps([{k: s[k] for k in ("name", "version", "zeit", "programm")} for s in _staende(bpfad)]).encode()
    dfd = _ordner_auf(os.path.realpath(os.path.dirname(ziel)))
    try:
        name, tmp = os.path.basename(ziel), "." + os.path.basename(ziel) + ".tmp"
        try:
            os.unlink(tmp, dir_fd=dfd)
        except FileNotFoundError:
            pass
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
        try:
            os.write(fd, inhalt)
            os.fchmod(fd, 0o644)
        finally:
            os.close(fd)
        os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


# ---------- Anlegen ----------
def _bedarf(src_fd, rel, auslassen, hardlinks_zaehlen, uids):
    """Bytes, die ein Stand belegt. hardlinks_zaehlen: Medien zählen mit (anderes Dateisystem – dann wird kopiert)."""
    n = 0
    for e in os.scandir(src_fd):
        if auslassen and auslassen(rel, e.name):
            continue
        try:
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if st.st_uid not in uids:
            continue
        oben = rel.split("/")[0] if rel else e.name
        if stat.S_ISDIR(st.st_mode):
            try:
                c = os.open(e.name, ORDNER, dir_fd=src_fd)
            except OSError:
                continue
            try:
                n += _bedarf(c, f"{rel}/{e.name}" if rel else e.name, auslassen, hardlinks_zaehlen, uids)
            finally:
                os.close(c)
        elif stat.S_ISREG(st.st_mode) and (hardlinks_zaehlen or not (rel and oben in HARDLINK)):
            n += st.st_size
    return n


def platz_pruefen(pfad, bedarf):
    s = os.statvfs(pfad)
    frei, gesamt = s.f_bavail * s.f_frsize, s.f_blocks * s.f_frsize
    reserve = max(RESERVE, gesamt // 10)
    if frei - bedarf < reserve:
        raise Abbruch(f"zu wenig Platz für den Stand vor dem Update ({bedarf // 1048576} MB nötig, "
                      f"{max(0, frei - reserve) // 1048576} MB über der Reserve frei)")


def _baum(src_fd, ziel_fd, rel, liste, mit_hardlinks, uids, auslassen):
    """src (Datenordner, gehört dem Dienst) -> ziel (im Stand, nur root). liste[rel] = [groesse, mtime_ns, art]."""
    for e in sorted(os.scandir(src_fd), key=lambda e: e.name):
        name = e.name
        if auslassen and auslassen(rel, name):
            continue
        r = f"{rel}/{name}" if rel else name
        try:
            st = os.stat(name, dir_fd=src_fd, follow_symlinks=False)
        except OSError:
            continue
        if st.st_uid not in uids:
            continue
        oben = rel.split("/")[0] if rel else name
        if stat.S_ISLNK(st.st_mode):
            os.symlink(os.readlink(name, dir_fd=src_fd), name, dir_fd=ziel_fd)
            if _root():
                os.chown(name, st.st_uid, st.st_gid, dir_fd=ziel_fd, follow_symlinks=False)
            liste[r] = [0, 0, "l"]
        elif stat.S_ISDIR(st.st_mode):
            try:
                c = os.open(name, ORDNER, dir_fd=src_fd)
            except OSError:
                continue                                         # inzwischen ein Link: auslassen, nie hinein
            try:
                cst = os.fstat(c)
                if not stat.S_ISDIR(cst.st_mode) or cst.st_uid not in uids:
                    continue
                os.mkdir(name, 0o700, dir_fd=ziel_fd)
                z = os.open(name, ORDNER, dir_fd=ziel_fd)
                try:
                    _baum(c, z, r, liste, mit_hardlinks, uids, auslassen)
                    os.fchmod(z, stat.S_IMODE(cst.st_mode))
                    if _root():
                        os.fchown(z, cst.st_uid, cst.st_gid)
                finally:
                    os.close(z)
                liste[r] = [stat.S_IMODE(cst.st_mode), 0, "o"]
            finally:
                os.close(c)
        elif stat.S_ISREG(st.st_mode):
            if mit_hardlinks and rel and oben in HARDLINK:
                x = _link_fd(src_fd, name, ziel_fd, name, uids)
                if x:
                    liste[r] = [x[0].st_size, x[0].st_mtime_ns, "h" if x[1] else "k"]
            else:
                x = _kopie_fd(src_fd, name, ziel_fd, name, uids)
                if x:
                    liste[r] = [x.st_size, x.st_mtime_ns, "d" if (rel == "" and name == DB) else "k"]


def _db_fertig(pfad):
    """Kopie der Datenbank zu einer Datei zusammenführen – nur im Stand (gehört root). Der Dienst ist angehalten."""
    import sqlite3
    if os.path.exists(pfad):
        con = sqlite3.connect(pfad)
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.execute("PRAGMA journal_mode=DELETE")
        con.close()
    for x in ("-wal", "-shm"):
        try:
            os.unlink(pfad + x)
        except FileNotFoundError:
            pass


def anlegen(basis, version, programm, daten, etc):
    """-> (name, fester Basis-Pfad, Basis-Handle) – der Aufrufer schließt den Handle."""
    bfd, bpfad = _basis(basis, True)
    try:
        reparieren_pfad(bpfad)
        name = "".join(c if c.isalnum() or c in "._-" else "_" for c in version)[:20] + "-" + time.strftime("%Y%m%d-%H%M%S")
        uids = _uids()
        d_echt, e_echt = os.path.realpath(daten), os.path.realpath(etc)
        etc_in_daten = e_echt.startswith(d_echt + os.sep)
        rel_etc = os.path.relpath(e_echt, d_echt) if etc_in_daten else None
        aus = lambda rel, n: _ausgelassen(rel, n) or (rel == "" and n == rel_etc)   # noqa: E731
        dfd = _ordner_auf(d_echt)
        efd = _ordner_auf(e_echt)
        try:
            anderes_fs = os.fstat(dfd).st_dev != os.fstat(bfd).st_dev
            bedarf = _bedarf(dfd, "", aus, anderes_fs, uids) + _bedarf(efd, "", None, True, uids)
            if programm:
                pfd = _ordner_auf(programm)
                try:
                    bedarf += _bedarf(pfd, "", None, True, {0, os.geteuid()})
                finally:
                    os.close(pfd)
            platz_pruefen(bpfad, bedarf)
            halb = name + ".neu"
            shutil.rmtree(os.path.join(bpfad, halb), ignore_errors=True)
            os.mkdir(os.path.join(bpfad, halb), 0o700)
            liste = {"programm": {}, "daten": {}, "etc": {}}
            try:
                hfd = os.open(halb, ORDNER, dir_fd=bfd)
                try:
                    if programm:
                        shutil.copytree(programm, os.path.join(bpfad, halb, "programm"), symlinks=True)
                    for teil, qfd, hl in (("daten", dfd, True), ("etc", efd, False)):
                        st = os.fstat(qfd)
                        os.mkdir(teil, 0o700, dir_fd=hfd)
                        zfd = os.open(teil, ORDNER, dir_fd=hfd)
                        try:
                            _baum(qfd, zfd, "", liste[teil], hl, uids, aus if teil == "daten" else None)
                            if teil == "daten" and DB in liste["daten"]:
                                # die letzten Änderungen stehen oft nur in -wal (der Dienst endet ohne Checkpoint):
                                # mitnehmen und gleich in die Kopie einarbeiten (_db_fertig)
                                _kopie_fd(qfd, DB + "-wal", zfd, DB + "-wal", uids)
                            os.fchmod(zfd, stat.S_IMODE(st.st_mode))
                            if _root():
                                os.fchown(zfd, st.st_uid, st.st_gid)
                        finally:
                            os.close(zfd)
                    _db_fertig(os.path.join(bpfad, halb, "daten", DB))
                    if DB in liste["daten"]:
                        liste["daten"][DB][0] = os.path.getsize(os.path.join(bpfad, halb, "daten", DB))
                    info = {"version": version, "zeit": int(time.time()), "programm": bool(programm), "dateien": liste}
                    fd = os.open("stand.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=hfd)
                    with os.fdopen(fd, "w") as f:
                        json.dump(info, f)
                        f.flush()
                        os.fsync(f.fileno())
                finally:
                    os.close(hfd)
                os.rename(halb, name, src_dir_fd=bfd, dst_dir_fd=bfd)
            except BaseException:
                shutil.rmtree(os.path.join(bpfad, halb), ignore_errors=True)
                raise
        finally:
            os.close(dfd)
            os.close(efd)
        for alt in _staende(bpfad)[BEHALTEN:]:
            shutil.rmtree(os.path.join(bpfad, alt["name"]), ignore_errors=True)
        for n in os.listdir(bpfad):                                    # Reste abgebrochener Läufe
            if n.endswith(".neu"):
                shutil.rmtree(os.path.join(bpfad, n), ignore_errors=True)
        return name, bpfad, bfd
    except BaseException:
        os.close(bfd)
        raise


# ---------- Wiederherstellen ----------
def _pruefen(quelle, liste):
    """Pfade gültig, Hardlinks unverändert? (sonst wurde eine Datei an Ort und Stelle beschrieben)"""
    falsch = []
    for rel, (groesse, zeit, art) in liste.items():
        if not _rel_ok(rel):
            raise Abbruch(f"ungültiger Pfad im Stand: {rel!r} – abgelehnt")
        if art != "h":
            continue
        try:
            st = os.lstat(os.path.join(quelle, rel))
        except OSError:
            falsch.append(rel)
            continue
        if st.st_size != groesse or st.st_mtime_ns != zeit:
            falsch.append(rel)
    return falsch


def _aufbauen(quelle, ziel_fd, liste, uids):
    """Stand -> neuer Ordner (gehört root, bis er fertig ist). -> Einträge, die danach Eigentümer/Rechte bekommen."""
    eigen = []                                                     # (rel, uid, gid, modus, ist_ordner)
    for rel in sorted(liste, key=lambda r: (r.count("/"), r)):
        art = liste[rel][2]
        q = os.path.join(quelle, rel)
        st = os.lstat(q)
        if st.st_uid not in uids:
            continue
        eltern, name = os.path.split(rel)
        pfd = _unter(ziel_fd, eltern, anlegen=True)
        try:
            if art == "o":
                os.mkdir(name, 0o700, dir_fd=pfd)
                eigen.append((rel, st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode), True))
            elif art == "l":
                os.symlink(os.readlink(q), name, dir_fd=pfd)
                eigen.append((rel, st.st_uid, st.st_gid, None, False))
            else:
                qd = os.open(os.path.dirname(q), ORDNER)
                try:
                    if art == "h":
                        ok = _link_fd(qd, os.path.basename(q), pfd, name, uids)
                    else:
                        ok = _kopie_fd(qd, os.path.basename(q), pfd, name, uids)
                        if ok and _root():                          # gehört bis zum Ende root
                            os.chown(name, 0, 0, dir_fd=pfd, follow_symlinks=False)
                finally:
                    os.close(qd)
                if not ok:
                    raise Abbruch(f"{rel} nicht übernommen")
                if art != "h":
                    eigen.append((rel, st.st_uid, st.st_gid, None, False))
        finally:
            os.close(pfd)
    return eigen


def _eigentuemer(ziel_fd, eigen):
    """Eigentümer und Rechte setzen – von unten nach oben, nie einem Link folgen."""
    for rel, uid, gid, modus, ordner in sorted(eigen, key=lambda x: -x[0].count("/")):
        eltern, name = os.path.split(rel)
        pfd = _unter(ziel_fd, eltern)
        try:
            if ordner:
                c = os.open(name, ORDNER, dir_fd=pfd)
                try:
                    os.fchmod(c, modus)
                    if _root():
                        os.fchown(c, uid, gid)
                finally:
                    os.close(c)
            elif _root():
                os.chown(name, uid, gid, dir_fd=pfd, follow_symlinks=False)
        finally:
            os.close(pfd)


def _plaetze(ordner):
    """(neuer Ordner, Platz für den alten, Art): auf demselben Dateisystem wie ordner."""
    if os.path.ismount(ordner):
        return os.path.join(ordner, ".stand-neu"), os.path.join(ordner, ".stand-alt"), "inhalt"
    return ordner + ".stand", ordner + ".fehlgeschlagen", "umbenennen"


def _neuer_ordner(pfad):
    """Neuen Ordner (root, 700) anlegen und als Handle öffnen; liegt er im Ordner des Dienstes: prüfen, dass es unserer ist."""
    shutil.rmtree(pfad, ignore_errors=True)
    os.mkdir(pfad, 0o700)
    fd = os.open(pfad, ORDNER)
    st = os.fstat(fd)
    if (_root() and st.st_uid != 0) or stat.S_IMODE(st.st_mode) != 0o700:
        os.close(fd)
        raise Abbruch(f"{pfad}: nicht der eigene neue Ordner – abgebrochen")
    return fd


def _bauen(quelle, ziel, uids, liste, extra=None):
    """Ordner ziel neu (root, 700) aus quelle; Eigentümer/Rechte erst am Ende, der oberste zuletzt."""
    fd = _neuer_ordner(ziel)
    try:
        eigen = _aufbauen(quelle, fd, liste, uids)
        if extra:
            eigen += extra(fd)
        _eigentuemer(fd, eigen)
        st = os.lstat(quelle)
        os.fchmod(fd, stat.S_IMODE(st.st_mode))
        if _root():
            os.fchown(fd, st.st_uid, st.st_gid)
    finally:
        os.close(fd)


def wiederherstellen(basis, name, programm, daten, etc):
    """Daten, Einstellungen und (falls gesichert) Programm genau wie im Stand. Der Dienst muss gestoppt sein."""
    bfd, bpfad = _basis(basis, False)
    try:
        reparieren_pfad(bpfad)
        staende = _staende(bpfad)
        m = next((s for s in staende if s["name"] == name), None) if name else (staende[0] if staende else None)
        if not m:
            raise Abbruch("kein Stand vor dem Update vorhanden")
        quelle = os.path.join(bpfad, m["name"])
        for teil in ("daten", "etc"):
            falsch = _pruefen(os.path.join(quelle, teil), m["dateien"][teil])
            if falsch:
                raise Abbruch(f"Stand nicht mehr vollständig ({len(falsch)} Dateien verändert, z. B. {falsch[0]})")
        uids = _uids()
        d_echt, e_echt = os.path.realpath(daten), os.path.realpath(etc)
        etc_in_daten = e_echt.startswith(d_echt + os.sep)
        bedarf = sum(x[0] for teil in ("daten", "etc") for x in m["dateien"][teil].values() if x[2] in ("k", "d"))
        if programm and m.get("programm"):
            bedarf += sum(os.lstat(os.path.join(w, f)).st_size for w, _, fs in os.walk(os.path.join(quelle, "programm")) for f in fs)
        platz_pruefen(d_echt, bedarf)
        tausch = []
        # 1. Neue Ordner bauen (gehören root, bis sie fertig sind)
        neu_d, weg_d, art_d = _plaetze(d_echt)

        def etc_hinein(fd):                                        # Docker: /etc/signagecast liegt im Datenordner
            if not etc_in_daten:
                return []
            rel_e = os.path.relpath(e_echt, d_echt)
            efd = _unter(fd, rel_e, anlegen=True)
            try:
                innen = _aufbauen(os.path.join(quelle, "etc"), efd, m["dateien"]["etc"], uids)
            finally:
                os.close(efd)
            st_e = os.lstat(os.path.join(quelle, "etc"))
            return [(f"{rel_e}/{r}", u, g, mo, o) for r, u, g, mo, o in innen] + \
                   [(rel_e, st_e.st_uid, st_e.st_gid, stat.S_IMODE(st_e.st_mode), True)]
        _bauen(os.path.join(quelle, "daten"), neu_d, uids, m["dateien"]["daten"], etc_hinein)
        nst = os.lstat(neu_d)                                      # beim Tausch: noch derselbe Ordner?
        tausch.append({"art": art_d, "alt": d_echt, "neu": neu_d, "weg": weg_d, "phase": 0, "ino": nst.st_ino, "uid": nst.st_uid})
        if not etc_in_daten:
            neu_e, weg_e, art_e = _plaetze(e_echt)
            _bauen(os.path.join(quelle, "etc"), neu_e, uids, m["dateien"]["etc"])
            tausch.append({"art": art_e, "alt": e_echt, "neu": neu_e, "weg": weg_e, "phase": 0})
        if programm and m.get("programm"):
            neu_p = programm + ".stand"
            shutil.rmtree(neu_p, ignore_errors=True)
            shutil.copytree(os.path.join(quelle, "programm"), neu_p, symlinks=True)
            tausch.append({"art": "umbenennen", "alt": programm, "neu": neu_p, "weg": programm + ".fehlgeschlagen", "phase": 0})
        # 2. Caches und laufende Status-Dateien des jetzigen Datenordners mitnehmen (über Handles, nie per Pfad)
        afd, nfd = _ordner_auf(d_echt), _ordner_auf(neu_d)
        try:
            for n in os.listdir(afd):
                if n in (".stand-neu", ".stand-alt"):
                    continue
                if _cache(n) or n.startswith(LAUFEND) or n in (".staende", ".version", ".system"):
                    try:
                        os.stat(n, dir_fd=nfd, follow_symlinks=False)
                    except FileNotFoundError:
                        os.rename(n, n, src_dir_fd=afd, dst_dir_fd=nfd)
        finally:
            os.close(afd)
            os.close(nfd)
        # 3. Tauschen – mit Protokoll, damit ein Stromausfall mittendrin beim nächsten Start zu Ende gebracht wird
        protokoll = {"stand": m["name"], "schritte": tausch}
        _protokoll_schreiben(bpfad, protokoll)
        _tauschen(bpfad, protokoll)
        return m
    finally:
        os.close(bfd)


def _protokoll_schreiben(bpfad, protokoll):
    tmp = os.path.join(bpfad, ".tausch.tmp")
    with open(tmp, "w") as f:
        json.dump(protokoll, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, os.path.join(bpfad, "tausch.json"))
    fd = os.open(bpfad, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _tauschen(bpfad, protokoll):
    """Alle Schritte vorwärts zu Ende bringen (auch nach einem Stromausfall – jeder Schritt ist wiederholbar)."""
    for s in protokoll["schritte"]:
        if s["art"] == "umbenennen":
            # Eltern (/var/lib, /etc, /opt) gehören root: Namen reichen
            if os.path.lexists(s["neu"]):
                if os.path.lexists(s["alt"]):
                    shutil.rmtree(s["weg"], ignore_errors=True)
                    os.rename(s["alt"], s["weg"])
                os.rename(s["neu"], s["alt"])
            shutil.rmtree(s["weg"], ignore_errors=True)
        else:                                                      # Einhängepunkt (Docker-Volume): Inhalt tauschen
            afd = _ordner_auf(s["alt"])
            try:
                if s["phase"] < 1:
                    try:
                        os.mkdir(".stand-alt", 0o700, dir_fd=afd)
                    except FileExistsError:
                        pass
                    wfd = os.open(".stand-alt", ORDNER, dir_fd=afd)
                    try:
                        if _root() and os.fstat(wfd).st_uid != 0:
                            raise Abbruch(".stand-alt gehört nicht root – abgebrochen")
                        for n in os.listdir(afd):
                            if n not in (".stand-neu", ".stand-alt"):
                                os.rename(n, n, src_dir_fd=afd, dst_dir_fd=wfd)
                    finally:
                        os.close(wfd)
                    s["phase"] = 1
                    _protokoll_schreiben(bpfad, protokoll)
                try:
                    nfd = os.open(".stand-neu", ORDNER, dir_fd=afd)
                except FileNotFoundError:
                    nfd = None
                if nfd is not None:
                    try:
                        nst = os.fstat(nfd)
                        if s.get("ino") and (nst.st_ino, nst.st_uid) != (s["ino"], s["uid"]):
                            raise Abbruch(".stand-neu ist nicht mehr der gebaute Ordner – abgebrochen")
                        modus = stat.S_IMODE(nst.st_mode)
                        for n in os.listdir(nfd):
                            os.rename(n, n, src_dir_fd=nfd, dst_dir_fd=afd)
                    finally:
                        os.close(nfd)
                    os.rmdir(".stand-neu", dir_fd=afd)
                    os.fchmod(afd, modus)
                try:
                    wfd = os.open(".stand-alt", ORDNER, dir_fd=afd)
                except FileNotFoundError:
                    wfd = None
                if wfd is not None:
                    os.close(wfd)
                    shutil.rmtree(".stand-alt", dir_fd=afd)
            finally:
                os.close(afd)
    os.unlink(os.path.join(bpfad, "tausch.json"))
    shutil.rmtree(os.path.join(bpfad, protokoll["stand"]), ignore_errors=True)   # verbraucht: der nächste ist der ältere


def reparieren_pfad(bpfad):
    p = os.path.join(bpfad, "tausch.json")
    try:
        protokoll = json.load(open(p))
    except FileNotFoundError:
        return False
    except ValueError:
        os.unlink(p)
        return False
    _tauschen(bpfad, protokoll)
    return True


def main(argv):
    if len(argv) < 2:
        raise SystemExit("stand.py anlegen|wiederherstellen|liste|reparieren <basis> …")
    befehl, basis = argv[0], argv[1]
    opt, rest = {}, argv[2:]
    for i, a in enumerate(rest):
        if a.startswith("--") and i + 1 < len(rest):
            opt[a[2:]] = rest[i + 1]
    frei = [a for i, a in enumerate(rest) if not a.startswith("--") and not (i and rest[i - 1].startswith("--"))]
    programm = opt.get("programm") or None
    daten = opt.get("daten", "/var/lib/signagecast")
    etc = opt.get("etc", "/etc/signagecast")
    try:
        if befehl == "anlegen":
            name, bpfad, bfd = anlegen(basis, frei[0], programm, daten, etc)
            try:
                liste_ablegen(bpfad, opt.get("liste-nach"))
            finally:
                os.close(bfd)
            print(name)
        elif befehl == "wiederherstellen":
            m = wiederherstellen(basis, frei[0] if frei else None, programm, daten, etc)
            bfd, bpfad = _basis(basis, False)
            try:
                liste_ablegen(bpfad, opt.get("liste-nach"))
            finally:
                os.close(bfd)
            print(m["version"])
        elif befehl == "liste":
            bfd, bpfad = _basis(basis, False)
            try:
                print(json.dumps([{k: s[k] for k in ("name", "version", "zeit", "programm")} for s in _staende(bpfad)]))
            finally:
                os.close(bfd)
        elif befehl == "reparieren":
            if not os.path.isdir(basis):
                return
            bfd, bpfad = _basis(basis, False)
            try:
                if reparieren_pfad(bpfad):
                    print("halben Tausch zu Ende gebracht")
            finally:
                os.close(bfd)
        else:
            raise SystemExit("unbekannter Befehl")
    except Abbruch as f:
        raise SystemExit(str(f)) from None


if __name__ == "__main__":
    main(sys.argv[1:])
