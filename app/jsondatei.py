# JSON-Dateien sicher schreiben (seit 0.72.1) – der eine Weg für alle Stellen des Servers, die JSON ablegen.
# Erst daneben schreiben (<Datei>.tmp), auf die Platte zwingen (fsync), dann in einem Schritt ersetzen (os.replace) und
# den Ordner nachziehen. Bricht etwas mittendrin ab (Ausnahme, Absturz, Stromausfall), bleibt die alte Datei unversehrt.
# Mehrere Threads, die dieselbe Datei schreiben, warten aufeinander (sonst überschrieben sie sich die .tmp-Datei).
# Vorbereitung für einen späteren Umstieg auf SQLite: wer speichert, geht nur noch über schreiben()/roh_schreiben().
# Der Player (player/agent/) läuft auf einem anderen Gerät und hat dafür seine eigene, gleich arbeitende Funktion.
import hashlib, json, os, shutil, threading

_sperren = {}
_sperre = threading.Lock()


def _sperre_fuer(pfad):
    with _sperre:
        return _sperren.setdefault(os.path.abspath(pfad), threading.Lock())


def roh_schreiben(pfad, inhalt, rechte=None):
    """inhalt (str oder bytes) atomar nach pfad. rechte z. B. 0o600 (sonst wie open(): 0o666 abzüglich umask).
    Große Inhalte ohne Umweg über den Arbeitsspeicher (seit 0.92.2, Audit B6): eine offene Datei (wird kopiert) oder eine
    Funktion, die selbst in die übergebene Datei schreibt."""
    tmp = pfad + ".tmp"
    with _sperre_fuer(pfad):
        try:
            os.unlink(tmp)                            # Rest eines Abbruchs: neu anlegen, damit die Rechte stimmen
        except FileNotFoundError:
            pass
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666 if rechte is None else rechte)
        try:
            text = isinstance(inhalt, str)
            with os.fdopen(fd, "w" if text else "wb", encoding="utf-8" if text else None) as f:
                if callable(inhalt):
                    inhalt(f)
                elif hasattr(inhalt, "read"):
                    shutil.copyfileobj(inhalt, f)
                else:
                    f.write(inhalt)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, pfad)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        _ordner_sync(os.path.dirname(os.path.abspath(pfad)))


def schreiben(pfad, obj, rechte=None, **dump):
    """obj als JSON atomar nach pfad; dump wie bei json.dump (ensure_ascii, indent, separators …)."""
    roh_schreiben(pfad, json.dumps(obj, **dump), rechte)


def _ordner_sync(ordner):
    """Auch den Ordnereintrag auf die Platte – sonst kann nach einem Stromausfall der alte Name zurückkommen."""
    try:
        fd = os.open(ordner, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def abdruck(obj):
    """Kurzer Abdruck eines JSON-Werts – gleich für gleichen Inhalt, egal in welcher Reihenfolge (seit 0.92.2: MCP weist so
    nach, welchen Stand der Einstellungen es gelesen hat, Audit D1b)."""
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:16]
