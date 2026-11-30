# SignageCast – Datenbank für „Zurück auf vorige Version“ zurückbauen (seit 0.82). Aufruf aus werkzeug/aktualisieren.sh
# (zurueck), als Dienst-Benutzer, Dienst angehalten:  python3 db_rueckbau.py <Ordner der vorigen Version>
# Liest aus der vorigen Version, wie viele Schema-Schritte sie kennt; ohne Datenbank-Modul (bis 0.78) nichts zu tun.
import ast, os, sys

alt = os.path.join(sys.argv[1], "app", "datenbank.py")
if not os.path.exists(alt):
    sys.exit(0)
baum = ast.parse(open(alt, encoding="utf-8").read())
ziel = next(len(n.value.elts) for n in baum.body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "MIGRATIONEN" for t in n.targets))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import datenbank as DB   # noqa: E402
import umzug   # noqa: E402

if not os.path.exists(DB.pfad()):
    sys.exit(0)
DB.integritaet_pruefen()
ist = umzug.rueckbau(ziel)
print(f"Datenbank: Schema {ist} → {min(ist, ziel)}" if ist > ziel else f"Datenbank: Schema {ist} passt")
