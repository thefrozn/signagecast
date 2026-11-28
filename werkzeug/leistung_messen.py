#!/usr/bin/env python3
"""SignageCast – Verbrauch messen (seit 0.29), im Container/auf dem Server ausführen:

    python3 /opt/signagecast/werkzeug/leistung_messen.py [--dauer 60] [--json ergebnis.json] [--vergleich alt.json]
    python3 /opt/signagecast/werkzeug/leistung_messen.py --direkt [--tv tv] [--dauer 60] [--json …] [--vergleich alt.json]

Stream (Standard, während ein Stream läuft): misst über die Dauer die CPU (in % eines Kerns) und den Arbeitsspeicher der
Render-Ketten (Xvfb, Chromium, ffmpeg), von MediaMTX und dem Datendienst sowie je Fernseher Bildrate, doppelte und
verlorene Bilder aus dem Fortschritt von ffmpeg. Liest nur /proc und /dev/shm – ändert nichts.
Direktmodus (--direkt, seit 0.72.4): startet einen eigenen Xvfb und Chromium wie ein Player im Direktmodus (ohne ffmpeg)
mit der TV-Seite eines Kanals, lässt sie einschwingen (--einschwingen, 90 s) und misst CPU und Arbeitsspeicher dieser
beiden sowie die gezeichneten Bilder/s und Ruckler über 50 ms (20 s, requestAnimationFrame); beendet danach beide.
Software-Rendering auf x86 – nur zum Vergleich zwischen Versionen, kein Wert für einen Pi. Eine laufende Stream-Kette
vorher beenden (sonst teilen sich beide die CPU).
Mit --vergleich: Abweichung zu einer früheren Messung derselben Art; Rückgabe 1, wenn CPU oder Arbeitsspeicher um mehr als
10 % (und mindestens 5 Prozentpunkte bzw. 50 MB) schlechter sind, neue Bildverluste auftreten (Stream) oder die Bildrate
um mehr als 5 % sinkt bzw. mehr Ruckler auftreten (Direktmodus). Nur Standardbibliothek."""
import argparse, base64, glob, json, os, re, shutil, socket, struct, subprocess, sys, tempfile, time, urllib.request

TAKT = os.sysconf("SC_CLK_TCK")
GRUPPEN = [("chromium-gpu", re.compile(r"^chrom\S* .*--type=gpu-process")), ("chromium", re.compile(r"^chrom")), ("ffmpeg", re.compile(r"^ffmpeg")), ("xvfb", re.compile(r"^Xvfb")),
           ("mediamtx", re.compile(r"mediamtx")), ("dienst", re.compile(r"python3.*dienst\.py")),
           ("pulseaudio", re.compile(r"^pulseaudio"))]


def prozesse():
    """{pid: (gruppe, cpu_ticks, pss_kb)} aller Prozesse, die zu SignageCast gehören."""
    erg = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            cmd = open(d + "/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace").strip()
            if not cmd:
                continue
            name = os.path.basename(cmd.split(" ")[0]) + cmd[len(cmd.split(" ")[0]):]
            gruppe = next((g for g, m in GRUPPEN if m.search(name)), None)
            if not gruppe:
                continue
            st = open(d + "/stat").read().rsplit(")", 1)[1].split()
            try:                                   # PSS: geteilter Speicher (Chromium!) anteilig, nicht mehrfach
                rss = next(int(z.split()[1]) for z in open(d + "/smaps_rollup") if z.startswith("Pss:"))
            except (OSError, StopIteration):
                rss = next((int(z.split()[1]) for z in open(d + "/status") if z.startswith("VmRSS:")), 0)
            erg[int(d[6:])] = (gruppe, int(st[11]) + int(st[12]), rss)
        except (OSError, ValueError, IndexError):
            continue
    return erg


def fortschritt():
    """{tv: {bilder, doppelt, verloren}} aus /dev/shm/signagecast-ff-<tv> (schreibt tv-render.sh alle 2 s)."""
    erg = {}
    for p in glob.glob("/dev/shm/signagecast-ff-*"):
        if p.endswith((".fifo", ".neu")):
            continue
        try:
            w = dict(z.split("=", 1) for z in open(p).read().split() if "=" in z)
            erg[p.rsplit("-ff-", 1)[1]] = {"bilder": int(w.get("frame", 0)), "doppelt": int(w.get("dup_frames", 0)),
                                           "verloren": int(w.get("drop_frames", 0))}
        except (OSError, ValueError):
            continue
    return erg


def messen(dauer):
    p0, f0, t0 = prozesse(), fortschritt(), time.time()
    rss_max = {}
    while time.time() - t0 < dauer:
        time.sleep(min(5, max(0.5, dauer - (time.time() - t0))))
        rss = {}
        for g, _, kb in prozesse().values():
            rss[g] = rss.get(g, 0) + kb
        for g, kb in rss.items():
            rss_max[g] = max(rss_max.get(g, 0), kb)
    p1, f1, dt = prozesse(), fortschritt(), time.time() - t0
    cpu = {}
    for pid, (g, ticks, _) in p1.items():
        vorher = p0.get(pid)
        d = ticks - (vorher[1] if vorher and vorher[0] == g else 0)
        cpu[g] = cpu.get(g, 0) + d
    gruppen = {g: {"cpu": round(100 * cpu.get(g, 0) / TAKT / dt, 1), "ram_mb": round(rss_max.get(g, 0) / 1024)}
               for g in sorted(set(cpu) | set(rss_max))}
    tvs = {}
    for tv, b in f1.items():
        a = f0.get(tv)
        if not a or b["bilder"] < a["bilder"]:
            continue                               # Kette erst während der Messung gestartet
        n = b["bilder"] - a["bilder"]
        tvs[tv] = {"fps": round(n / dt, 1), "doppelt": b["doppelt"] - a["doppelt"], "verloren": b["verloren"] - a["verloren"]}
    last = open("/proc/loadavg").read().split()[:3]
    return {"zeit": time.strftime("%Y-%m-%dT%H:%M:%S"), "dauer_s": round(dt), "kerne": os.cpu_count(),
            "last": [float(x) for x in last], "summe": {"cpu": round(sum(x["cpu"] for x in gruppen.values()), 1),
                                                       "ram_mb": sum(x["ram_mb"] for x in gruppen.values())},
            "gruppen": gruppen, "fernseher": tvs}


def vergleichen(alt, neu):
    """Liste der Verschlechterungen (leer = gut)."""
    schlecht = []
    a, n = alt["summe"], neu["summe"]
    if n["cpu"] > a["cpu"] * 1.1 and n["cpu"] - a["cpu"] >= 5:
        schlecht.append(f"CPU {a['cpu']} % -> {n['cpu']} %")
    if n["ram_mb"] > a["ram_mb"] * 1.1 and n["ram_mb"] - a["ram_mb"] >= 50:
        schlecht.append(f"RAM {a['ram_mb']} MB -> {n['ram_mb']} MB")
    for tv, x in neu["fernseher"].items():
        v = alt["fernseher"].get(tv, {"doppelt": 0, "verloren": 0})
        for k in ("doppelt", "verloren"):
            if x[k] > max(v[k] * 1.5, v[k] + 10):
                schlecht.append(f"{tv}: {k} {v[k]} -> {x[k]}")
    return schlecht


# ---------- Direktmodus (seit 0.72.4) ----------
class _Cdp:
    """Kleinster Chrome-DevTools-Client: eine Seite, Befehle mit Antwort (WebSocket nach RFC 6455, nur Text)."""

    def __init__(self, port, zeit=60):
        for _ in range(60):
            try:
                ziele = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2))
                url = next(z["webSocketDebuggerUrl"] for z in ziele if z.get("type") == "page")
                break
            except (OSError, ValueError, StopIteration):
                time.sleep(0.5)
        else:
            raise RuntimeError("Chromium antwortet nicht (DevTools)")
        m = re.match(r"ws://([^/:]+):(\d+)(/.*)", url)
        self.s = socket.create_connection((m.group(1), int(m.group(2))), timeout=zeit)
        k = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {m.group(3)} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {k}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        kopf = b""
        while b"\r\n\r\n" not in kopf:
            teil = self.s.recv(4096)
            if not teil:
                raise RuntimeError("DevTools-Verbindung abgelehnt")
            kopf += teil
        self.rest, self.nr = kopf.split(b"\r\n\r\n", 1)[1], 0

    def _holen(self, n):
        while len(self.rest) < n:
            teil = self.s.recv(65536)
            if not teil:
                raise RuntimeError("DevTools-Verbindung zu")
            self.rest += teil
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def _lesen(self):
        while True:
            b1, b2 = self._holen(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._holen(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._holen(8))[0]
            daten = self._holen(n)
            if b1 & 0x0F == 0x1:
                return json.loads(daten)

    def rufen(self, methode, **params):
        self.nr += 1
        roh = json.dumps({"id": self.nr, "method": methode, "params": params}).encode()
        maske = os.urandom(4)
        n = len(roh)
        kopf = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0xFE]) + struct.pack(">H", n) if n < 65536
                                else bytes([0xFF]) + struct.pack(">Q", n))
        self.s.sendall(kopf + maske + bytes(b ^ maske[i % 4] for i, b in enumerate(roh)))
        while True:
            m = self._lesen()
            if m.get("id") == self.nr:
                return m.get("result") or {}


def _direkt_prozesse(profil, disp):
    """{pid: (gruppe, cpu_ticks, pss_kb)} nur des eigenen Xvfb und Chromium."""
    erg = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            cmd = open(d + "/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
            if profil not in cmd and not cmd.startswith("Xvfb " + disp + " "):
                continue
            st = open(d + "/stat").read().rsplit(")", 1)[1].split()
            pss = next((int(z.split()[1]) for z in open(d + "/smaps_rollup") if z.startswith("Pss:")), 0)
            erg[int(d[6:])] = ("xvfb" if cmd.startswith("Xvfb") else "chromium", int(st[11]) + int(st[12]), pss)
        except (OSError, ValueError, IndexError, StopIteration):
            continue
    return erg


def _kette_laeuft():
    for p in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            if b"tv-render.sh" in open(p, "rb").read():
                return True
        except OSError:
            continue
    return False


def messen_direkt(tv, dauer, einschwingen, port=None):
    """Eigener Xvfb + Chromium mit der TV-Seite (wie ein Player im Direktmodus) messen und danach beenden."""
    port = port or int(os.environ.get("SC_PORT", "8080"))
    if _kette_laeuft():
        print("Hinweis: eine Stream-Kette läuft – sie teilt sich die CPU mit der Messung (Zuschauer vorher beenden).")
    profil, disp, dport = tempfile.mkdtemp(prefix="sc-direkt-messen-"), ":97", 9355
    xv = subprocess.Popen(["Xvfb", disp, "-screen", "0", "1920x1080x24", "-nolisten", "tcp", "-nocursor"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    cr = None
    try:
        time.sleep(1)
        cr = subprocess.Popen([shutil.which("chromium") or "chromium", "--kiosk", "--no-sandbox", "--noerrdialogs", "--disable-infobars",
                               "--no-first-run", "--autoplay-policy=no-user-gesture-required", "--force-device-scale-factor=1",
                               "--window-position=0,0", "--window-size=1920,1080", f"--user-data-dir={profil}",
                               f"--remote-debugging-port={dport}", "--remote-debugging-address=127.0.0.1",
                               "--disable-background-networking", "--disable-component-update", "about:blank"],
                              env=dict(os.environ, DISPLAY=disp), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              start_new_session=True)
        s = _Cdp(dport, zeit=max(60, dauer + 30))
        s.rufen("Page.navigate", url=f"http://127.0.0.1:{port}/?tv={tv}")
        time.sleep(einschwingen)                           # Seite, Bilder und Bewegung einschwingen lassen
        p0, t0 = _direkt_prozesse(profil, disp), time.time()
        r = s.rufen("Runtime.evaluate", awaitPromise=True, returnByValue=True, expression="""new Promise(r => {
            let n = 0, lang = 0, v = performance.now(); const t0 = v;
            function f(t) { n++; if (t - v > 50) lang++; v = t; if (t - t0 < 20000) requestAnimationFrame(f); else r({fps: n / 20, ueber50ms: lang}); }
            requestAnimationFrame(f); })""")
        bilder = (r.get("result") or {}).get("value") or {"fps": 0, "ueber50ms": 0}
        rest = dauer - (time.time() - t0)
        if rest > 0:
            time.sleep(rest)
        p1, dt = _direkt_prozesse(profil, disp), time.time() - t0
    finally:
        for p in (cr, xv):
            if p:
                try:
                    os.killpg(p.pid, 15)
                except OSError:
                    pass
        time.sleep(2)
        shutil.rmtree(profil, ignore_errors=True)
    gruppen = {}
    for pid, (g, ticks, pss) in p1.items():
        a = gruppen.setdefault(g, {"cpu": 0.0, "ram_mb": 0.0})
        if pid in p0:
            a["cpu"] += (ticks - p0[pid][1]) / TAKT / dt * 100
        a["ram_mb"] += pss / 1024
    gruppen = {g: {"cpu": round(a["cpu"], 1), "ram_mb": round(a["ram_mb"])} for g, a in sorted(gruppen.items())}
    last = open("/proc/loadavg").read().split()[:3]
    return {"zeit": time.strftime("%Y-%m-%dT%H:%M:%S"), "modus": "direkt", "tv": tv, "dauer_s": round(dt), "kerne": os.cpu_count(),
            "last": [float(x) for x in last], "summe": {"cpu": round(sum(x["cpu"] for x in gruppen.values()), 1),
                                                       "ram_mb": sum(x["ram_mb"] for x in gruppen.values())},
            "gruppen": gruppen, "bilder": {"fps": round(float(bilder.get("fps", 0)), 2), "ueber50ms": int(bilder.get("ueber50ms", 0))}}


def _direkt_werte(m):
    """Summe und Bilder einer Direkt-Messung – auch aus älteren Dateien von direkt_messen.py (cpu_prozent, bilder_s)."""
    summe = m.get("summe") or {"cpu": m.get("cpu_prozent", 0), "ram_mb": m.get("ram_mb", 0)}
    return summe, m.get("bilder") or m.get("bilder_s") or {"fps": 0, "ueber50ms": 0}


def vergleichen_direkt(alt, neu):
    """Liste der Verschlechterungen im Direktmodus (leer = gut)."""
    schlecht = []
    (a, ab), (n, nb) = _direkt_werte(alt), _direkt_werte(neu)
    if n["cpu"] > a["cpu"] * 1.1 and n["cpu"] - a["cpu"] >= 5:
        schlecht.append(f"CPU {a['cpu']} % -> {n['cpu']} %")
    if n["ram_mb"] > a["ram_mb"] * 1.1 and n["ram_mb"] - a["ram_mb"] >= 50:
        schlecht.append(f"RAM {a['ram_mb']} MB -> {n['ram_mb']} MB")
    if nb["fps"] < ab["fps"] * 0.95:
        schlecht.append(f"Bilder/s {ab['fps']} -> {nb['fps']}")
    if nb["ueber50ms"] > max(ab["ueber50ms"] * 1.5, ab["ueber50ms"] + 3):
        schlecht.append(f"Ruckler über 50 ms {ab['ueber50ms']} -> {nb['ueber50ms']}")
    return schlecht


def main():
    ap = argparse.ArgumentParser(description="Verbrauch von SignageCast messen")
    ap.add_argument("--dauer", type=int, default=60)
    ap.add_argument("--json", help="Ergebnis zusätzlich als JSON speichern")
    ap.add_argument("--vergleich", help="frühere Messung (JSON) zum Vergleich")
    ap.add_argument("--direkt", action="store_true", help="Direktmodus messen (eigener Xvfb + Chromium, seit 0.72.4)")
    ap.add_argument("--tv", default="tv", help="Kanal für --direkt (Standard: tv)")
    ap.add_argument("--einschwingen", type=int, default=90, help="Sekunden vor der Messung für --direkt (Standard: 90)")
    arg = ap.parse_args()
    if arg.direkt:
        e = messen_direkt(arg.tv, max(25, arg.dauer), max(0, arg.einschwingen))
        print(f"Direktmodus {e['zeit']} über {e['dauer_s']} s, Kanal {e['tv']}, {e['kerne']} Kerne, Last {e['last']}")
    else:
        e = messen(max(5, arg.dauer))
        print(f"Messung {e['zeit']} über {e['dauer_s']} s, {e['kerne']} Kerne, Last {e['last']}")
    print(f"{'Teil':<12}{'CPU %':>8}{'RAM MB':>9}")
    for g, x in e["gruppen"].items():
        print(f"{g:<12}{x['cpu']:>8}{x['ram_mb']:>9}")
    print(f"{'Summe':<12}{e['summe']['cpu']:>8}{e['summe']['ram_mb']:>9}")
    if arg.direkt:
        print(f"Bilder/s {e['bilder']['fps']}, Ruckler über 50 ms: {e['bilder']['ueber50ms']}")
    else:
        for tv, x in e["fernseher"].items():
            print(f"Fernseher {tv}: {x['fps']} Bilder/s, doppelt {x['doppelt']}, verloren {x['verloren']}")
        if not e["fernseher"]:
            print("Hinweis: kein laufender Stream gefunden – zum Messen einen Stream öffnen (z. B. ffmpeg -c copy).")
    if arg.json:
        with open(arg.json, "w") as f:
            json.dump(e, f, indent=1)
    if arg.vergleich:
        alt = json.load(open(arg.vergleich))
        schlecht = vergleichen_direkt(alt, e) if arg.direkt else vergleichen(alt, e)
        print("Vergleich: " + ("schlechter – " + "; ".join(schlecht) if schlecht else "nicht schlechter"))
        return 1 if schlecht else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
