# SignageCast – Datenbank für „Zurück auf vorige Version“ zurückbauen (seit 0.82). Aufruf aus werkzeug/aktualisieren.sh
# (zurueck), als Dienst-Benutzer, Dienst angehalten:  python3 db_rueckbau.py <Ordner der vorigen Version>
# Erst nur mit der Standardbibliothek nachsehen (die Programmdateien hier können nach einem gescheiterten Update halb
# ersetzt sein): wie viele Schema-Schritte kennt die vorige Version, wie viele hat die Datenbank? Nur wenn die Datenbank
# neuer ist, wird mit diesem Programm zurückgebaut.
# Rückgabe: 0 = nichts zu tun oder zurückgebaut; 3 = Datenbank ist neuer und der Rückbau ist gescheitert (dann nicht
# zurückgehen – die vorige Version lehnte sie ab); andere = unerwarteter Fehler vor der Prüfung (zurückgehen wie bis 0.81).
import ast, os, sqlite3, sys

alt = os.path.join(sys.argv[1], "app", "datenbank.py")
if not os.path.exists(alt):                     # bis 0.78 ohne Datenbank: nichts zu tun
    sys.exit(0)
baum = ast.parse(open(alt, encoding="utf-8").read())
ziel = next(len(n.value.elts) for n in baum.body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "MIGRATIONEN" for t in n.targets))
pfad = os.path.join(os.environ.get("SC_DATEN", "/var/lib/signagecast"), "signagecast.db")
if not os.path.exists(pfad):
    sys.exit(0)
con = sqlite3.connect(f"file:{pfad}?mode=ro", uri=True)
try:
    ist = con.execute("PRAGMA user_version").fetchone()[0]
finally:
    con.close()
if ist <= ziel:
    print(f"Datenbank: Schema {ist} passt zur vorigen Version ({ziel})")
    sys.exit(0)
try:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
    import datenbank as DB   # noqa: E402
    import umzug   # noqa: E402
    DB.integritaet_pruefen()
    umzug.rueckbau(ziel)
except Exception as f:                          # noqa: BLE001 – jeder Fehler hier heißt: Datenbank bleibt neuer
    print(f"Datenbank: Rückbau von Schema {ist} auf {ziel} gescheitert – {f}", file=sys.stderr)
    sys.exit(3)
print(f"Datenbank: Schema {ist} → {ziel}")
