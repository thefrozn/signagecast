# SignageCast Player – Verbindung zum Server: signierte Anfragen an den Webhook-Port 8890.
import hmac, json, time, urllib.error, urllib.request
from .basis import VERSION

class Server:
    def __init__(self, k):
        self.k, self.versatz = k, 0
        self.abweichung = 0                 # Serverzeit minus eigene Uhr (letzte Antwort)
        self.ersatz = None                  # anderer Standort per Link (seit 1.8): bis zur Anmeldung die Adresse im Heimnetz

    def basis(self):
        return (self.ersatz or self.k["server"]).rstrip("/")

    def anfrage(self, pfad, daten=None, roh=None, zeit=20):
        """Signierte Anfrage (HMAC mit dem Geräte-Schlüssel, der Schlüssel selbst geht nie übers Netz); die Antwort ist
        ebenso signiert – ein fremdes Gerät im Netz kann dem Player nichts unterschieben."""
        koerper = roh if roh is not None else json.dumps(daten or {}).encode()
        jetzt = str(int(time.time() + self.versatz))
        sig = hmac.new(bytes.fromhex(self.k["schluessel"]), f"POST\n{pfad}\n{jetzt}\n".encode() + koerper, "sha256").hexdigest()
        anf = urllib.request.Request(self.basis() + pfad, data=koerper, method="POST", headers={
            "Content-Type": "application/octet-stream" if roh is not None else "application/json",
            "X-Geraet": self.k["id"], "X-Zeit": jetzt, "X-Signatur": sig, "User-Agent": f"SignageCast-Player/{VERSION}"})
        try:
            with urllib.request.urlopen(anf, timeout=zeit) as r:
                inhalt, kopf, code = r.read(), r.headers, r.status
        except urllib.error.HTTPError as f:
            inhalt, kopf, code = f.read(), f.headers, f.code
        if kopf.get("X-Server-Zeit", "").isdigit():
            abw = int(kopf["X-Server-Zeit"]) - time.time()
            self.abweichung = abw
            if abs(abw - self.versatz) > 60:          # Uhr des Pi (ohne Echtzeituhr) weicht ab: Serverzeit nehmen
                self.versatz = abw
        erwartet = hmac.new(bytes.fromhex(self.k["schluessel"]), f"antwort\n{jetzt}\n".encode() + inhalt, "sha256").hexdigest()
        if code == 200 and not hmac.compare_digest(erwartet, kopf.get("X-Signatur", "")):
            raise PermissionError("Antwort ohne gültige Signatur")
        return code, inhalt


    def offen(self, pfad, daten, zeit=20):
        """Unsignierte Anfrage (nur Kopplung): (Code, Inhalt, Kopf)."""
        anf = urllib.request.Request(self.basis() + pfad, data=json.dumps(daten).encode(), method="POST", headers={
            "Content-Type": "application/json", "User-Agent": f"SignageCast-Player/{VERSION}"})
        try:
            with urllib.request.urlopen(anf, timeout=zeit) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as f:
            return f.code, f.read(), f.headers


# ---------- Fernwartung (seit 1.3) ----------
FW_LEER_S, FW_MAX_S = 600, 3600
