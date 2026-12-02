#!/usr/bin/env python3
# SignageCast – „Stand vor dem Update“ (seit 0.85): vor jedem Update eine vollständige Sicherung von Programm und Daten,
# die „Stand vor dem Update wiederherstellen“ genau so zurückholt. Ersetzt den Rückbau der Datenbank (bis 0.84):
# Downgrades gehen nur noch über diesen Weg – die vorige Version bekommt ihre eigenen, unveränderten Daten zurück.
#
#   stand.py anlegen <basis> <version> [--programm DIR] [--daten DIR] [--etc DIR]
#   stand.py wiederherstellen <basis> [<name>] [--programm DIR] [--daten DIR] [--etc DIR]   (Dienst muss gestoppt sein)
#   stand.py liste <basis>                                                                  (JSON, neuester zuerst)
#   --liste-nach DATEI   nach anlegen/wiederherstellen die Liste (ohne Pfade) für die Verwaltung ablegen (lesbar, atomar)
#
# Läuft als root (aktualisieren.sh, im Container start.sh) mit python3 -I. <basis> gehört nur root (700).
# Inhalt eines Stands <basis>/<version>-<JJJJMMTT-HHMMSS>/:
#   programm/  Kopie des Programmordners (echte Kopie – die Installation überschreibt Dateien an Ort und Stelle)
#   daten/     der Datenordner: Datenbank als konsistente Kopie (SQLite-Backup), kleine Dateien kopiert, Mediendateien
#              als HARDLINKS (sie werden nur über neue Dateien ersetzt, nie an Ort und Stelle beschrieben – belegen also
#              keinen zusätzlichen Platz). Caches (Browser-Profile, Laufzeit) gehören nicht dazu.
#   etc/       die Einstellungen (/etc/signagecast)
#   stand.json Version, Zeit, Liste aller Dateien mit Größe und Änderungszeit; zuletzt geschrieben = vollständig
# Es bleiben die letzten zwei Stände (BEHALTEN), ältere werden nach einem erfolgreichen neuen gelöscht.
#
# Sicherheit: Der Datenordner gehört dem Dienst-Benutzer. root folgt dort keinem symbolischen Link (O_NOFOLLOW, Links
# werden als Links gesichert), übernimmt nur Dateien des Dienst-Benutzers (oder root) und keine Geräte/FIFOs.
import errno, json, os, shutil, sqlite3, stat, sys, time

BEHALTEN = 2
RESERVE = 2 * 1024 ** 3                     # wie der Speicherwächter: 2 GB oder 10 % der Platte bleiben immer frei
HARDLINK = {"galerie", "medien", "einspieler", "pdf", "bilder", "quelldateien", "webbild", "mediathek", "player", "piper",
            "sicherungen"}
CACHE = {"run", ".cache", ".config", ".local"}                     # und alles, was mit chromium beginnt
LAUFEND = ("update-anfrage", "aktualisierung", "staende.json")                     # Anfragen und Status der Updates bleiben aktuell
DB = "signagecast.db"


def _cache(name):
    return name in CACHE or name.startswith("chromium") or (name.startswith("kette-") and name.endswith((".pids", ".skript")))


def _ausgelassen(rel, name):
    if name.startswith(".upload-") or name.startswith(".abgleich-") or name.endswith((".tmp", ".neu")):
        return True                                                 # halbe Uploads und Zwischendateien
    if rel == "" and (name.startswith(LAUFEND) or name in (DB + "-wal", DB + "-shm", ".staende", ".stand-neu", ".stand-alt")):
        return True
    return rel == "" and _cache(name)


def _erlaubt(st, uids):
    return st.st_uid in uids and (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode))


def _kopie(q, z, st):
    """Datei q (kein Link) nach z kopieren – ohne q als Link zu folgen; Rechte und Eigentümer wie q."""
    fd = os.open(q, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        with os.fdopen(fd, "rb") as a, open(z, "wb") as b:
            shutil.copyfileobj(a, b, 1 << 20)
    except BaseException:
        raise
    os.chmod(z, stat.S_IMODE(st.st_mode))
    _chown(z, st)
    os.utime(z, ns=(st.st_atime_ns, st.st_mtime_ns))


def _baum(quelle, ziel, liste, hardlink_wurzel, uids, auslassen=None):
    """quelle -> ziel. liste[rel] = [groesse, mtime_ns, art]; art: k(opie), h(ardlink), l(ink), d(atenbank)."""
    for wurzel, ordner, dateien in os.walk(quelle, followlinks=False):
        rel = os.path.relpath(wurzel, quelle)
        rel = "" if rel == "." else rel
        oben = rel.split(os.sep)[0] if rel else ""
        for name in list(ordner):
            p = os.path.join(wurzel, name)
            st = os.lstat(p)
            if (auslassen and auslassen(rel, name)) or not _erlaubt(st, uids):
                ordner.remove(name)
                continue
            if stat.S_ISLNK(st.st_mode):                              # Link auf einen Ordner: als Link sichern, nicht hinein
                ordner.remove(name)
                dateien.append(name)
                continue
            z = os.path.join(ziel, rel, name)
            os.mkdir(z, stat.S_IMODE(st.st_mode))
            _chown(z, st)
        for name in dateien:
            p = os.path.join(wurzel, name)
            st = os.lstat(p)
            if (auslassen and auslassen(rel, name)) or not _erlaubt(st, uids):
                continue
            r = os.path.join(rel, name)
            z = os.path.join(ziel, r)
            if stat.S_ISLNK(st.st_mode):
                os.symlink(os.readlink(p), z)
                _chown(z, st, link=True)
                liste[r] = [0, 0, "l"]
            elif stat.S_ISDIR(st.st_mode):
                continue
            elif hardlink_wurzel and oben in HARDLINK:
                liste[r] = [st.st_size, st.st_mtime_ns, "h" if _link(p, z, st) else "k"]
            elif hardlink_wurzel and rel == "" and name == DB:
                _db_kopie(p, z, st)
                liste[r] = [os.path.getsize(z), 0, "d"]
            else:
                _kopie(p, z, st)
                liste[r] = [st.st_size, st.st_mtime_ns, "k"]


def _link(q, z, st):
    """Hardlink; liegen Quelle und Ziel auf verschiedenen Dateisystemen: kopieren. -> True, wenn verlinkt."""
    try:
        os.link(q, z, follow_symlinks=False)
        return True
    except OSError as f:
        if f.errno not in (errno.EXDEV, errno.EMLINK, errno.EPERM):
            raise
    _kopie(q, z, st)
    return False


def _db_kopie(q, z, st):
    """Konsistente Kopie der Datenbank (auch mit WAL) – über die Backup-API, nur lesend geöffnet."""
    fd = os.open(q, os.O_RDONLY | os.O_NOFOLLOW)                    # kein Link (sqlite selbst würde folgen)
    os.close(fd)
    quelle = sqlite3.connect(f"file:{q}?mode=ro", uri=True, timeout=30)
    try:
        kopie = sqlite3.connect(z)
        with kopie:
            quelle.backup(kopie)
        kopie.close()
    finally:
        quelle.close()
    os.chmod(z, stat.S_IMODE(st.st_mode))
    _chown(z, st)


def _chown(pfad, st, link=False):
    if os.geteuid() == 0:                       # als root (immer im Betrieb); die Tests laufen ohne root
        (os.lchown if link else os.chown)(pfad, st.st_uid, st.st_gid)


def _uids():
    import pwd
    try:
        return {0, os.geteuid(), pwd.getpwnam("signagecast").pw_uid}
    except KeyError:
        return {0, os.geteuid()}


def _staende(basis):
    aus = []
    for n in os.listdir(basis) if os.path.isdir(basis) else []:
        p = os.path.join(basis, n, "stand.json")
        try:
            m = json.load(open(p))
        except (OSError, ValueError):
            continue
        aus.append(dict(m, name=n))
    return sorted(aus, key=lambda m: m.get("zeit", 0), reverse=True)


def _bedarf(ordner, auslassen, hardlinks):
    """Bytes, die ein Stand wirklich belegt (Hardlinks zählen nicht)."""
    n = 0
    for wurzel, ordner_, dateien in os.walk(ordner, followlinks=False):
        rel = os.path.relpath(wurzel, ordner)
        rel = "" if rel == "." else rel
        oben = rel.split(os.sep)[0] if rel else ""
        ordner_[:] = [o for o in ordner_ if not (auslassen and auslassen(rel, o))]
        if hardlinks and oben in HARDLINK:
            continue
        for d in dateien:
            if not (auslassen and auslassen(rel, d)):
                try:
                    n += os.lstat(os.path.join(wurzel, d)).st_size
                except OSError:
                    pass
    return n


def platz_pruefen(basis, bedarf):
    s = os.statvfs(basis)
    frei, gesamt = s.f_bavail * s.f_frsize, s.f_blocks * s.f_frsize
    if frei - bedarf < max(RESERVE, gesamt // 10):
        raise SystemExit(f"zu wenig Platz für den Stand vor dem Update ({bedarf // 1048576} MB nötig, "
                         f"{max(0, frei - max(RESERVE, gesamt // 10)) // 1048576} MB über der Reserve frei)")


def liste_ablegen(basis, ziel):
    """Liste für die Verwaltung (Version, Zeit) – im root-Ordner erzeugt und nur verschoben (kein fremder Link wird verfolgt)."""
    if not ziel:
        return
    tmp = os.path.join(basis, ".liste.tmp")
    with open(tmp, "w") as f:
        json.dump([{k: s[k] for k in ("name", "version", "zeit", "programm")} for s in _staende(basis)], f)
    os.chmod(tmp, 0o644)
    os.replace(tmp, ziel)


def anlegen(basis, version, programm, daten, etc):
    os.makedirs(basis, mode=0o700, exist_ok=True)
    os.chmod(basis, 0o700)
    name = "".join(c if c.isalnum() or c in "._-" else "_" for c in version)[:20] + "-" + time.strftime("%Y%m%d-%H%M%S")
    ziel = os.path.join(basis, name)
    halb = ziel + ".neu"
    uids = _uids()
    liste = {"programm": {}, "daten": {}, "etc": {}}
    etc_in_daten = os.path.realpath(etc).startswith(os.path.realpath(daten) + os.sep)
    rel_etc = os.path.relpath(os.path.realpath(etc), os.path.realpath(daten)) if etc_in_daten else None
    platz_pruefen(basis, _bedarf(os.path.realpath(daten), lambda rel, n: _ausgelassen(rel, n) or (rel == "" and n == rel_etc), True)
                  + _bedarf(os.path.realpath(etc), None, False) + (_bedarf(programm, None, False) if programm else 0))
    shutil.rmtree(halb, ignore_errors=True)
    os.makedirs(halb, mode=0o700)
    try:
        if programm:
            shutil.copytree(programm, os.path.join(halb, "programm"), symlinks=True)
        for teil, quelle, hl, aus in (("daten", daten, True, lambda rel, n: _ausgelassen(rel, n) or (rel == "" and n == rel_etc)),
                                      ("etc", etc, False, None)):
            st = os.stat(quelle)                                       # Wurzel darf ein Link sein (Docker: /var/lib/signagecast)
            z = os.path.join(halb, teil)
            os.mkdir(z, stat.S_IMODE(st.st_mode))
            _chown(z, st)
            _baum(os.path.realpath(quelle), z, liste[teil], hl, uids, aus)
        info = {"version": version, "zeit": int(time.time()), "programm": bool(programm), "dateien": liste}
        with open(os.path.join(halb, "stand.json"), "w") as f:
            json.dump(info, f)
            f.flush()
            os.fsync(f.fileno())
        os.rename(halb, ziel)
    except BaseException:
        shutil.rmtree(halb, ignore_errors=True)
        raise
    for alt in _staende(basis)[BEHALTEN:]:
        shutil.rmtree(os.path.join(basis, alt["name"]), ignore_errors=True)
    for n in os.listdir(basis):                                         # Reste abgebrochener Läufe
        if n.endswith(".neu"):
            shutil.rmtree(os.path.join(basis, n), ignore_errors=True)
    return name


def _pruefen(ordner, liste):
    """Hardlinks unverändert? (sonst wurde eine Datei an Ort und Stelle beschrieben – der Stand wäre nicht exakt)"""
    falsch = []
    for rel, (groesse, zeit, art) in liste.items():
        if art != "h":
            continue
        try:
            st = os.lstat(os.path.join(ordner, rel))
        except OSError:
            falsch.append(rel)
            continue
        if st.st_size != groesse or st.st_mtime_ns != zeit:
            falsch.append(rel)
    return falsch


def wiederherstellen(basis, name, programm, daten, etc):
    """Daten, Einstellungen und (falls gesichert) Programm genau wie im Stand. Der Dienst muss gestoppt sein."""
    staende = _staende(basis)
    m = next((s for s in staende if s["name"] == name), None) if name else (staende[0] if staende else None)
    if not m:
        raise SystemExit("kein Stand vor dem Update vorhanden")
    quelle = os.path.join(basis, m["name"])
    falsch = _pruefen(os.path.join(quelle, "daten"), m["dateien"]["daten"])
    if falsch:
        raise SystemExit(f"Stand nicht mehr vollständig ({len(falsch)} Dateien verändert, z. B. {falsch[0]})")
    uids = _uids()
    d_echt, e_echt = os.path.realpath(daten), os.path.realpath(etc)
    etc_in_daten = e_echt.startswith(d_echt + os.sep)
    # 1. Neue Daten neben die alten bauen (Hardlinks zurück, Rest kopiert) – erst am Ende wird getauscht
    neu, _ = _plaetze(d_echt)
    shutil.rmtree(neu, ignore_errors=True)
    st = os.stat(os.path.join(quelle, "daten"))
    os.mkdir(neu, stat.S_IMODE(st.st_mode))
    _chown(neu, st)
    _zurueck_baum(os.path.join(quelle, "daten"), neu, m["dateien"]["daten"], uids)
    # Caches, laufende Status-Dateien und den Stände-Ordner (Docker) aus dem jetzigen Ordner mitnehmen
    for n in os.listdir(d_echt):
        if n in (".stand-neu", ".stand-alt"):
            continue
        if (_cache(n) or n.startswith(LAUFEND) or n == ".staende") and not os.path.lexists(os.path.join(neu, n)):
            os.rename(os.path.join(d_echt, n), os.path.join(neu, n))
    etc_neu = None
    if etc_in_daten:
        etc_neu = os.path.join(neu, os.path.relpath(e_echt, d_echt))
    else:
        etc_neu = _plaetze(e_echt)[0]
        shutil.rmtree(etc_neu, ignore_errors=True)
    st = os.stat(os.path.join(quelle, "etc"))
    os.mkdir(etc_neu, stat.S_IMODE(st.st_mode))
    _chown(etc_neu, st)
    _zurueck_baum(os.path.join(quelle, "etc"), etc_neu, m["dateien"]["etc"], uids)
    # 2. Programm (nur wenn gesichert – Docker: das Image ist das Programm)
    if programm and m.get("programm"):
        p_neu = _plaetze(programm)[0]
        shutil.rmtree(p_neu, ignore_errors=True)
        shutil.copytree(os.path.join(quelle, "programm"), p_neu, symlinks=True)
    # 3. Tauschen (je ein rename; die alten Ordner bleiben als .fehlgeschlagen, bis alles getauscht ist)
    weg = []
    for alt in (d_echt,) + (() if etc_in_daten else (e_echt,)) + ((programm,) if programm and m.get("programm") else ()):
        nn, f = _plaetze(alt)
        shutil.rmtree(f, ignore_errors=True)
        if os.path.ismount(alt):                     # Docker-Volume/Datenpartition: Inhalt tauschen, nicht den Ordner
            os.mkdir(f, 0o700)
            for n in os.listdir(alt):
                if n not in (".stand-neu", ".stand-alt"):
                    os.rename(os.path.join(alt, n), os.path.join(f, n))
            for n in os.listdir(nn):
                os.rename(os.path.join(nn, n), os.path.join(alt, n))
            os.chmod(alt, stat.S_IMODE(os.stat(nn).st_mode))
            os.rmdir(nn)
        else:
            os.rename(alt, f)
            os.rename(nn, alt)
        weg.append(f)
    for f in weg:
        shutil.rmtree(f, ignore_errors=True)
    # verbraucht: der nächste „Wiederherstellen“ führt zum älteren Stand (falls noch einer da ist)
    shutil.rmtree(quelle, ignore_errors=True)
    return m


def _plaetze(ordner):
    """(neuer Ordner zum Aufbauen, Platz für den alten) – auf demselben Dateisystem wie ordner."""
    if os.path.ismount(ordner):
        return os.path.join(ordner, ".stand-neu"), os.path.join(ordner, ".stand-alt")
    return ordner + ".stand", ordner + ".fehlgeschlagen"


def _zurueck_baum(quelle, ziel, liste, uids):
    for rel in sorted(liste, key=lambda r: r.count(os.sep)):
        groesse, zeit, art = liste[rel]
        q, z = os.path.join(quelle, rel), os.path.join(ziel, rel)
        os.makedirs(os.path.dirname(z), exist_ok=True)
        st = os.lstat(q)
        if not _erlaubt(st, uids):
            continue
        if art == "l":
            os.symlink(os.readlink(q), z)
            _chown(z, st, link=True)
        elif art == "h":
            _link(q, z, st)
        else:
            _kopie(q, z, st)
    # Ordner (auch leere) mit Rechten und Eigentümer wie gesichert
    for wurzel, ordner, _ in os.walk(quelle, followlinks=False):
        for n in ordner:
            q = os.path.join(wurzel, n)
            z = os.path.join(ziel, os.path.relpath(q, quelle))
            st = os.lstat(q)
            if stat.S_ISLNK(st.st_mode):
                continue
            os.makedirs(z, exist_ok=True)
            os.chmod(z, stat.S_IMODE(st.st_mode))
            _chown(z, st)


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__ or "stand.py anlegen|wiederherstellen|liste <basis> …")
    befehl, basis = argv[0], argv[1]
    opt = {}
    rest = argv[2:]
    for i, a in enumerate(rest):
        if a.startswith("--") and i + 1 < len(rest):
            opt[a[2:]] = rest[i + 1]
    frei = [a for i, a in enumerate(rest) if not a.startswith("--") and not (i and rest[i - 1].startswith("--"))]
    programm = opt.get("programm") or None
    daten = opt.get("daten", "/var/lib/signagecast")
    etc = opt.get("etc", "/etc/signagecast")
    if befehl == "anlegen":
        print(anlegen(basis, frei[0], programm, daten, etc))
        liste_ablegen(basis, opt.get("liste-nach"))
    elif befehl == "wiederherstellen":
        m = wiederherstellen(basis, frei[0] if frei else None, programm, daten, etc)
        liste_ablegen(basis, opt.get("liste-nach"))
        print(m["version"])
    elif befehl == "liste":
        print(json.dumps([{k: s[k] for k in ("name", "version", "zeit", "programm")} for s in _staende(basis)]))
    else:
        raise SystemExit("unbekannter Befehl")


if __name__ == "__main__":
    main(sys.argv[1:])
