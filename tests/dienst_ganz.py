# Test-Helfer (seit 0.72.2): Der Datendienst steht seit dem Umbau in mehreren Modulen (kern, tvseite, kette, api_*,
# webhook, http_basis, dienst). Tests, die früher einen Namen in dienst ersetzt haben (D.VERSION = …, D.FERN = …), meinten
# den einen gemeinsamen Namensraum – D setzt den Namen deshalb in jedem Teil, das ihn kennt, und liest ihn aus dem Teil,
# der ihn kennt.
import glob, importlib, os, sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
sys.path.insert(0, APP)
TEILE = ["kern", "tvseite", "kette", "api_kanaele", "api_geraete", "api_layouts", "api_quellen", "api_medien", "api_live",
         "api_radio", "api_einstellungen", "api_speicherorte", "api_sicherung", "api_system", "zugang", "webhook", "http_basis", "dienst"]


def quelltext():
    """Quelltext aller Teile des Datendienstes – für Tests, die prüfen, dass eine Stelle im Code steht."""
    return "\n".join(open(os.path.join(APP, t + ".py"), encoding="utf-8").read() for t in TEILE)


class _Ganz:
    def __getattr__(self, name):
        importlib.import_module("dienst")
        for t in TEILE:                       # aus dem Teil, der den Namen kennt (alle zeigen auf dasselbe Objekt)
            m = sys.modules[t]
            if name in vars(m):
                return vars(m)[name]
        raise AttributeError(name)

    def __setattr__(self, name, wert):
        importlib.import_module("dienst")
        gesetzt = False
        for t in TEILE:
            m = sys.modules[t]
            if name in vars(m):
                setattr(m, name, wert)
                gesetzt = True
        if not gesetzt:
            raise AttributeError(name)


D = _Ganz()
