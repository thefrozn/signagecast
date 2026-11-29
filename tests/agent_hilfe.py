# Test-Helfer für den Player-Agenten (seit 0.78.1): lädt den Agenten aus player/ und ersetzt Namen für die Dauer eines
# Tests in jedem Modul des Agenten, das den Namen kennt – so prüfen dieselben Tests die eine Datei (bis 0.78.0) und das
# aufgeteilte Paket player/agent/ (ab 0.78.1). Ein Name, den kein Modul kennt, ist ein Fehler im Test.
import contextlib, os, sys, types

PLAYER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "player")


def lade():
    if PLAYER not in sys.path:
        sys.path.insert(0, PLAYER)
    import agent
    return agent


def module():
    a = lade()
    return [a] + [m for n, m in sorted(sys.modules.items()) if n.startswith("agent.") and isinstance(m, types.ModuleType)]


@contextlib.contextmanager
def ersetzt(**werte):
    alt, gefunden = [], set()
    for m in module():
        for n, w in werte.items():
            if n in vars(m):
                alt.append((m, n, vars(m)[n]))
                setattr(m, n, w)
                gefunden.add(n)
    fehlt = set(werte) - gefunden
    if fehlt:
        for m, n, w in reversed(alt):
            setattr(m, n, w)
        raise AssertionError(f"Agent kennt nicht: {sorted(fehlt)}")
    try:
        yield
    finally:
        for m, n, w in reversed(alt):
            setattr(m, n, w)
