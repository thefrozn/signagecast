# SignageCast – im Installer (spaet.sh, im neuen System per chroot): Passwort von stdin → Zugangsdaten für 19090 auf
# stdout (JSON mit Salz und Hash, wie app/konten.py sie speichert – PBKDF2-SHA256, gleiche Runden). Der Klartext kommt
# nie auf die Platte; installieren.sh legt daraus beim ersten Start den Zugang tvadmin an (konten.anlegen_mit_hash).
import hashlib, json, secrets, sys

RUNDEN = 200_000                       # muss zu app/konten.py passen (Test: tests/test_konten_iso.py)
pw = sys.stdin.read()
salz = secrets.token_hex(16)
print(json.dumps({"name": "tvadmin", "salz": salz, "runden": RUNDEN,
                  "hash": hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salz), RUNDEN).hex()}))
