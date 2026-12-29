# SignageCast – Datendienst: Render-Kette je Kanal (Chromium → ffmpeg → MediaMTX), Bildprüfung, Leistungstest.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import glob, json, os, re, shutil, signal, subprocess, threading, time, wache
from streams import DATEN
import ausgabe as AG
import hardware as HW
import layouts as L
import quellen as Q


dup_stand, dup_hoch = {}, {}              # je Fernseher: (Bilder, doppelte) der letzten Prüfung, Minuten mit vielen doppelten


def ton_neu_starten():
    """PulseAudio (läuft als signagecast) beenden und alle Ketten neu starten – tv-render.sh startet PulseAudio neu."""
    for pid in os.listdir("/proc"):
        try:
            if pid.isdigit() and open(f"/proc/{pid}/comm").read().strip() == "pulseaudio":
                os.kill(int(pid), signal.SIGTERM)
        except OSError:
            pass
    return any([kette_neu_starten(t["id"]) for t in einst()["fernseher"]])


# ---------- Bildprüfung (seit 0.38): schwarzes oder eingefrorenes Bild erkennen und selbst beheben ----------
AUSGABE = AG.Pruefer()
ausgabe_massnahme = {}                             # tv -> {"n": Maßnahmen seit dem letzten guten Befund, "befund"}


def ausgabe_schleife():
    """Alle 2 min je laufendem Fernseher ein Miniaturbild vom virtuellen Bildschirm prüfen (app/ausgabe.py).
    Befund schwarz/steht: 1. TV-Seite neu laden; 2. kommt er wieder: Kette neu starten und melden; danach nur melden."""
    time.sleep(90)
    while True:
        try:
            e = einst()
            jetzt = time.strftime("%Y-%m-%dT%H:%M")
            for t in e["fernseher"]:
                if not kette_laeuft(t["id"]):
                    AUSGABE.vergessen(t["id"])
                    if time.time() - (ausgabe_massnahme.get(t["id"]) or {}).get("zeit", 0) > 600:
                        ausgabe_massnahme.pop(t["id"], None)      # niemand schaut mehr (nicht: gerade neu gestartet)
                    continue
                lay = layout_fuer(t, e["layouts"])
                uhr = any(x["typ"] == "uhr" and x["sichtbar"] and not x["bedingung"] and L.im_zeitraum(x, jetzt)
                          for x in lay.get("elemente", []))
                aw, ah = aufnahme_fuer(t)
                befund = AUSGABE.pruefen(t["id"], AG.aufnehmen(anzeige_nr(t), aw, ah), bool(lay.get("schwarz")),
                                         uhr and not alarm_fuer(t["id"]), time.time())
                if befund in ("schwarz", "steht"):
                    n = (ausgabe_massnahme.get(t["id"]) or {}).get("n", 0) + 1
                    ausgabe_massnahme[t["id"]] = {"n": n, "befund": befund, "zeit": time.time()}
                    AUSGABE.vergessen(t["id"])            # nach der Maßnahme neu zählen
                    if n == 1:
                        ok = False
                        try:
                            ok = wache.seite_neu_laden(wache.BASIS_PORT + t["nr"])
                        except Exception:
                            pass
                        print(f"Bildprüfung {t['id']}: {befund} – TV-Seite neu geladen ({ok})", flush=True)
                        PROTOKOLL.eintragen("SignageCast", "system", "bild_neu_laden", f"{t['name']}: {befund}", dinge=["kanal:" + t["id"]])
                    else:
                        if n == 2:
                            kette_neu_starten(t["id"])
                            print(f"Bildprüfung {t['id']}: {befund} – Kette neu gestartet", flush=True)
                            PROTOKOLL.eintragen("SignageCast", "system", "bild_kette_neu", f"{t['name']}: {befund}", dinge=["kanal:" + t["id"]])
                        melder.melden("bild-" + t["id"], "ausfall", "bild_" + befund, tv=t["name"])
                elif befund == "ok":
                    if ausgabe_massnahme.pop(t["id"], None):
                        print(f"Bildprüfung {t['id']}: wieder in Ordnung", flush=True)
                    melder.vorbei("bild-" + t["id"], "bild_vorbei", tv=t["name"])
        except Exception as ex:                    # nie die Schleife verlieren
            print("Bildprüfung:", repr(ex), flush=True)
        time.sleep(AG.TAKT_S)


def zuschauer():
    n = set()
    for datei in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            for z in open(datei).readlines()[1:]:
                f = z.split()
                if int(f[1].split(":")[1], 16) == HLS_PORT and f[3] == "01":
                    n.add(f[2].rsplit(":", 1)[0])
        except Exception:
            pass
    return len(n)


def kette_pids(tv_id):
    """Sitzungen (Xvfb, Chromium, ffmpeg) der Render-Kette eines Fernsehers, laut PID-Datei des Startskripts."""
    try:
        return [int(x) for x in open(os.path.join(DATEN, f"kette-{tv_id}.pids")).read().split()]
    except (OSError, ValueError):
        return []


def kette_laeuft(tv_id):
    pids = kette_pids(tv_id)
    return len(pids) == 3 and all(os.path.exists(f"/proc/{p}") for p in pids)


def anzeige_nr(t):
    return f":{99 + t['nr']}"


def doppelt_hoch(e):
    return [t for t in e["fernseher"] if dup_hoch.get(t["id"], 0) >= 3]


def bildrate_niedrig(e):
    def niedrig(br):
        return len(br) >= 6 and sum(x["fps"] for x in br) / len(br) < 20
    return [t for t in e["fernseher"] if kette_laeuft(t["id"]) and
            niedrig([x for x in (zustand.get("bildrate") or {}).get(t["id"], []) if time.time() - x["t"] < 90])]


def schreib_wenn_anders(pfad, inhalt):
    try:
        if open(pfad).read() == inhalt:
            return
    except OSError:
        pass
    with open(pfad, "w") as f:
        f.write(inhalt)


def braucht_ton(t, e):
    """Kann auf diesem Fernseher überhaupt Ton laufen? (Fernseher-Ton, Einspieler mit Ton, Kamera mit Ton)
    Wenn nicht, nimmt die Kette Stille statt Echtzeit-Ton auf – ein Echtzeit-Toneingang lässt ffmpeg 7.1 bei x11grab
    bis zu 85 % der Bilder doppeln (gemessen 2026-10-31), der Stream ruckelt."""
    if t["ton"] != "aus":
        return True
    p = e.get("pult") or {}
    if p.get("vorlesen") and any(not z["fernseher"] or t["id"] in z["fernseher"] for z in p.get("zugaenge", [])):
        return True
    if any(x["aktiv"] and x["ton"] and (not x.get("fernseher") or t["id"] in x["fernseher"]) for x in e.get("einspieler", [])):
        return True
    ids = {t["layout"]} | {z.get("layout") for z in t.get("zeitplan", [])} | set((t.get("karussell") or {}).get("layouts", []))
    return any(el["typ"] == "webcam" and el["optionen"].get("ton") for l in e["layouts"] if l["id"] in ids for el in l["elemente"])


def codec_fuer(t):
    """Tatsächlicher Codec eines Fernsehers: in Software immer H.264; „auto“ = H.265 bei 4K, H.264 bei Full HD."""
    if encoder_fuer(t) == "software":
        return "h264"
    return t["codec"] if t["codec"] != "auto" else ("h265" if t["aufloesung"] == 2160 else "h264")


def ohne_grafik():
    """Kein Hardware-Encoder nutzbar (seit 0.69): der Streammodus kodiert dann per CPU. Solange die Erkennung läuft: nein."""
    enc = (zustand.get("kodierung") or {}).get("encoder") or {}
    return bool(zustand.get("kodierung")) and not any((enc.get(x) or {}).get("ok") for x in ("vaapi", "qsv", "nvenc"))


def encoder_fuer(t):
    """Tatsächlicher Encoder: der gewählte, wenn er auf diesem Rechner geht und seine Probe bestanden hat – sonst
    automatisch (VAAPI, ohne nutzbare Grafik Software). Solange die Erkennung noch läuft: VAAPI wie bisher."""
    k = zustand.get("kodierung") or {}
    auto = "software" if k.get("art") == "software" else "vaapi"
    w = t.get("encoder", "auto")
    if w == "auto" or not ((k.get("encoder") or {}).get(w) or {}).get("ok") or t["id"] in zustand["kodier_fehler"]:
        return auto
    return w


def aufnahme_fuer(t):
    """(Breite, Höhe), in der Chromium die TV-Seite zeichnet (seit 0.29 je Fernseher). In Software kodiert die CPU
    genau diese Größe – dort höchstens Full HD."""
    h = t.get("aufnahme", 1080)
    if encoder_fuer(t) == "software":
        h = min(h, 1080)
    return h * 16 // 9, h


def video_fuer(t):
    """(Encoder, Ausgabegröße, ffmpeg-Argumente) eines Fernsehers. Weicht etwas vom bewährten Standard ab (anderer
    Encoder, Preset, Tune oder B-Frames), wird es einmal probekodiert; geht der Encoder hier nicht oder scheitert die
    Probe, gilt „Automatisch“ und der Grund steht beim Fernseher (zustand["kodier_fehler"])."""
    k, fehler = zustand.get("kodierung"), zustand["kodier_fehler"]
    fehler.pop(t["id"], None)

    def standard():
        enc = encoder_fuer(t)
        ow, oh = aufnahme_fuer(t) if enc == "software" else (3840, 2160) if t["aufloesung"] == 2160 else (1920, 1080)
        return enc, (ow, oh), HW.video_args(enc, codec_fuer(t), ow, oh)
    w = t.get("encoder", "auto")
    if not k or (w == "auto" and t["preset"] == "veryfast" and t["tune"] == "zerolatency" and not t["bframes"]):
        return standard()
    if w != "auto" and not (k.get("encoder") or {}).get(w, {}).get("ok"):
        fehler[t["id"]] = {"encoder": w, "grund": (k.get("encoder") or {}).get(w, {}).get("grund") or k.get("grund") or "unbekannt"}
        return standard()
    enc = encoder_fuer(t)
    ow, oh = aufnahme_fuer(t) if enc == "software" else (3840, 2160) if t["aufloesung"] == 2160 else (1920, 1080)
    args = HW.video_args(enc, codec_fuer(t), ow, oh, t["preset"], t["tune"], t["bframes"])
    if args not in zustand["probe"]:
        zustand["probe"][args] = HW.probe(args)
    ok, grund = zustand["probe"][args]
    if ok:
        return enc, (ow, oh), args
    fehler[t["id"]] = {"encoder": enc, "grund": grund}
    return standard()


# ---------- Leistungstest (seit 0.18) ----------
def ff_fortschritt(tv_id):
    """Letzter Fortschritts-Block von ffmpeg (tv-render.sh schreibt ihn alle 2 s nach /dev/shm)."""
    try:
        return dict(z.split("=", 1) for z in open(f"/dev/shm/signagecast-ff-{tv_id}").read().split("\n") if "=" in z)
    except OSError:
        return {}


def takt(tv_id):
    """Takt der Aufnahme (seit 0.97) für die TV-Seite in der Kette: Zeitpunkt des ersten Bildes und Abstand der Bilder in ms.
    None, solange ffmpeg noch nicht läuft oder nichts Brauchbares gemeldet hat – dann bewegt sich alles wie im Direktmodus."""
    try:
        start = float(open(f"/dev/shm/signagecast-takt-{tv_id}").read(40))
    except (OSError, ValueError):
        return None
    return {"start_ms": start * 1000, "ms": 40} if 1e9 < start < 1e11 else None


def sitzungs_cpu():
    """CPU-Zeit (Ticks) je Sitzung – die Render-Kette startet Xvfb, Chromium und ffmpeg je in einer eigenen Sitzung."""
    je = {}
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
                je[int(f[3])] = je.get(int(f[3]), 0) + int(f[11]) + int(f[12])
            except (OSError, IndexError, ValueError):
                pass
    return je


def gpu_takt():
    for k in sorted(glob.glob("/sys/class/drm/card*/gt_act_freq_mhz")):
        try:
            d = os.path.dirname(k)
            return int(open(k).read()), int(open(os.path.join(d, "gt_RP0_freq_mhz")).read())
        except (OSError, ValueError):
            pass
    return None


def leistung_test(dauer=10):
    """Misst dauer Sekunden lang Erzeugung (Chromium), Kodierung (ffmpeg) und System und gibt Empfehlungen."""
    e = einst()
    laufend = [t for t in e["fernseher"] if kette_laeuft(t["id"])]
    def cpu_ges():
        w = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        return sum(w), w[3] + w[4]
    a_cpu, a_s, a_ff, t0 = cpu_ges(), sitzungs_cpu(), {t["id"]: ff_fortschritt(t["id"]) for t in laufend}, time.time()
    gpu = []
    for _ in range(dauer):
        time.sleep(1)
        g = gpu_takt()
        if g:
            gpu.append(g[0] / g[1] if g[1] else 0)
    b_cpu, b_s, dt = cpu_ges(), sitzungs_cpu(), time.time() - t0
    ticks = os.sysconf("SC_CLK_TCK")
    ges, leer = b_cpu[0] - a_cpu[0], b_cpu[1] - a_cpu[1]
    m = {k: int(v.split()[0]) for k, v in (z.split(":", 1) for z in open("/proc/meminfo"))}
    kerne = os.cpu_count() or 1
    erg = {"zeit": time.strftime("%Y-%m-%d %H:%M:%S"), "dauer_s": dauer,
           "system": {"cpu": round(100 * (ges - leer) / ges, 1) if ges else None, "kerne": kerne,
                      "ram_frei_mb": m.get("MemAvailable", 0) // 1024, "ram_gesamt_mb": m.get("MemTotal", 0) // 1024,
                      "gpu_last": round(100 * sum(gpu) / len(gpu)) if gpu else None,
                      "kodierung": (zustand.get("kodierung") or {}).get("art")},
           "fernseher": []}
    for t in e["fernseher"]:
        z = {"id": t["id"], "name": t["name"], "laeuft": t in laufend, "aufloesung": t["aufloesung"],
             "aufnahme": aufnahme_fuer(t)[1],
             "bitrate_mbit": t["bitrate_mbit"], "codec": codec_fuer(t), "encoder": encoder_fuer(t), "ton": braucht_ton(t, e)}
        if z["laeuft"]:
            br = [x for x in (zustand.get("bildrate") or {}).get(t["id"], []) if time.time() - x["t"] < 60]
            if br:
                z["fps_seite"] = round(sum(x["fps"] for x in br) / len(br), 1)
                z["ruckler"] = sum(x["ruckler"] for x in br)
            f0, f1 = a_ff.get(t["id"]) or {}, ff_fortschritt(t["id"])
            try:
                z["fps_kodierung"] = float(f1.get("fps", 0))
                z["tempo"] = float((f1.get("speed") or "0x").rstrip("x") or 0)
                z["doppelt"] = int(f1.get("dup_frames", 0)) - int(f0.get("dup_frames", f1.get("dup_frames", 0)))
                z["verworfen"] = int(f1.get("drop_frames", 0)) - int(f0.get("drop_frames", f1.get("drop_frames", 0)))
            except ValueError:
                pass
            sids = kette_pids(t["id"])
            z["cpu_kerne"] = round(sum(b_s.get(s, 0) - a_s.get(s, 0) for s in sids) / ticks / dt, 2)
        erg["fernseher"].append(z)
    erg["system"]["mediamtx_verworfen"] = mediamtx_verworfen()
    erg["empfehlungen"] = empfehlen(erg)
    zustand["leistung"] = erg
    return erg


def mediamtx_verworfen(seit_s=600):
    """Wie oft hat MediaMTX zuletzt Bilder weggeworfen („reader is too slow“)? – sichtbar als Sprung um ~1 s."""
    try:
        r = subprocess.run(["journalctl", "-u", "signagecast-mediamtx", "--since", f"-{seit_s}s", "--no-pager", "-q", "-o", "cat"],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.count("too slow") if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def empfehlen(erg):
    """Ampel-Hinweise als Kennung + Werte; die Verwaltung setzt den Text in ihrer Sprache."""
    l, s = [], erg["system"]
    laufend = [t for t in erg["fernseher"] if t["laeuft"]]
    if not laufend:
        l.append({"code": "keine_kette", "stufe": "info"})
    for t in laufend:
        p = {"tv": t["name"], "aufloesung": t["aufloesung"], "bitrate": t["bitrate_mbit"], "codec": t["codec"]}
        if t.get("fps_seite") is not None and t["fps_seite"] < 22:
            l.append({"code": "seite_langsam", "stufe": "schlecht", "p": dict(p, fps=t["fps_seite"])})
        if t.get("tempo") and t["tempo"] < 0.97:
            l.append({"code": "kodierung_langsam", "stufe": "schlecht", "p": dict(p, tempo=t["tempo"])})
        if t.get("verworfen", 0) + t.get("doppelt", 0) > erg["dauer_s"] * 2:
            n = t.get("verworfen", 0) + t.get("doppelt", 0)
            seite_ok = (t.get("fps_seite") or 0) >= 22
            # Seite flüssig, aber viele Kopien und Ton live: bekannte Ursache (Echtzeit-Toneingang, siehe braucht_ton)
            l.append({"code": "ton_doppelt" if seite_ok and t["ton"] else "bilder_verloren", "stufe": "warn", "p": dict(p, n=n)})
    if s["cpu"] is not None and s["cpu"] > 85:
        l.append({"code": "cpu_hoch", "stufe": "schlecht", "p": {"cpu": s["cpu"], "kerne": s["kerne"], "ketten": len(laufend)}})
    elif s["cpu"] is not None and s["cpu"] > 70:
        l.append({"code": "cpu_knapp", "stufe": "warn", "p": {"cpu": s["cpu"], "kerne": s["kerne"], "ketten": len(laufend)}})
    if s["ram_frei_mb"] < 400:
        l.append({"code": "ram_knapp", "stufe": "schlecht", "p": {"frei": s["ram_frei_mb"]}})
    if s["gpu_last"] is not None and s["gpu_last"] > 90:
        l.append({"code": "gpu_hoch", "stufe": "warn", "p": {"gpu": s["gpu_last"]}})
    if s.get("mediamtx_verworfen"):
        l.append({"code": "mediamtx_langsam", "stufe": "schlecht", "p": {"n": s["mediamtx_verworfen"]}})
    if s["kodierung"] == "software":
        l.append({"code": "software", "stufe": "warn"})
    if laufend and not any(x["stufe"] in ("schlecht", "warn") for x in l):
        l.append({"code": "server_ok", "stufe": "gut"})
    return l


def fernseher_reste_entfernen(ids):
    """Dateien gelöschter Fernseher entfernen: render-<id>.env und das Browser-Profil chromium-<id> (seit 0.32.1).
    Nur genaue Namen (gesicherte Profile wie chromium-tv.alt-… bleiben) und nur, wenn seine Kette nicht mehr läuft."""
    weg = []
    for pfad in glob.glob(os.path.join(DATEN, "render-*.env")) + glob.glob(os.path.join(DATEN, "chromium-*")):
        name = os.path.basename(pfad)
        tid = name[len("render-"):-len(".env")] if name.startswith("render-") else name[len("chromium-"):]
        if not re.fullmatch(r"[a-z][a-z0-9]{0,11}", tid) or tid in ids or os.path.exists(os.path.join(DATEN, f"kette-{tid}.pids")):
            continue
        try:
            if os.path.isdir(pfad) and not os.path.islink(pfad):
                shutil.rmtree(pfad)
            else:
                os.remove(pfad)
            weg.append(name)
        except OSError as f:
            print(f"Reste von Fernseher {tid}: {f}", flush=True)
    if weg:
        print("Reste gelöschter Fernseher entfernt: " + ", ".join(sorted(weg)), flush=True)
    return weg


def reste_nach_kette(ids):
    """Läuft die Kette eines gerade gelöschten Fernsehers noch (MediaMTX beendet sie nach dem Neuladen), nach ihrem Ende
    aufräumen statt erst beim stündlichen Durchlauf. Ein Thread, höchstens 2 min."""
    offen = [os.path.basename(p)[len("kette-"):-len(".pids")] for p in glob.glob(os.path.join(DATEN, "kette-*.pids"))]
    if not [x for x in offen if x not in ids] or zustand.get("reste_wartet"):
        return
    zustand["reste_wartet"] = True

    def warten():
        try:
            for _ in range(60):
                time.sleep(2)
                if all(t in {x["id"] for x in einst()["fernseher"]} or not os.path.exists(os.path.join(DATEN, f"kette-{t}.pids"))
                       for t in offen):
                    break
            fernseher_reste_entfernen({t["id"] for t in einst()["fernseher"]})
        finally:
            zustand["reste_wartet"] = False
    threading.Thread(target=warten, daemon=True).start()


def render_schreiben(e):
    """Je Fernseher die Werte für tv-render.sh (wirken beim nächsten Start seiner Kette) und die MediaMTX-Pfade
    (MediaMTX lädt die Datei bei Änderung selbst neu)."""
    pfade, geaendert = "", []
    for t in e["fernseher"]:
        enc, (ow, oh), video = video_fuer(t)            # Software: H.264 in Full HD per CPU
        pfad = os.path.join(DATEN, f"render-{t['id']}.env")
        aw, ah = aufnahme_fuer(t)
        try:
            alt = open(pfad).read()
        except OSError:
            alt = None
        neu = f'VIDEO="{video}"'
        # neue Kodierung oder Aufnahmegröße: Kette neu starten (Xvfb und Chromium haben die Größe beim Start bekommen)
        if alt:
            v_alt = re.search(r"^VIDEO=.*$", alt, re.M)
            a_alt = re.search(r'^AUFNAHME="(.*)"$', alt, re.M)
            if (v_alt and v_alt.group(0) != neu) or (a_alt.group(1) if a_alt else "1920 1080") != f"{aw} {ah}":
                geaendert.append(t["id"])
        schreib_wenn_anders(pfad, f"DISP={anzeige_nr(t)}\nDEVPORT={wache.BASIS_PORT + t['nr']}\nAUSGABE=\"{ow} {oh}\"\n"
                                  f"AUFNAHME=\"{aw} {ah}\"\n"
                                  f"BITRATE={t['bitrate_mbit']}\nKODIERUNG={'software' if enc == 'software' else 'vaapi'}\n"
                                  f"CODEC={codec_fuer(t)}\n{neu}\nTON={'live' if braucht_ton(t, e) else 'stille'}\n")
        pfade += (f"  {t['id']}:\n    runOnDemand: /opt/signagecast/render/tv-render.sh\n    runOnDemandRestart: yes\n"
                  f"    runOnDemandStartTimeout: 40s\n    runOnDemandCloseAfter: {e['stream']['abschalten_s']}s\n")
    # Kameras (Datenquellen der Art „video“, RTSP/HLS): MediaMTX holt sie nur, solange jemand schaut; lesen darf sie
    # nur der Container selbst (siehe authInternalUsers in render/mediamtx.yml)
    for q in e.get("quellen", []):
        if q["art"] == "video" and q["aktiv"] and Q.video_format(q) in ("rtsp", "hls"):
            pfade += (f"  cam_{q['id']}:\n    source: {json.dumps(q['url'])}\n    sourceOnDemand: yes\n"
                      f"    sourceOnDemandStartTimeout: 15s\n    sourceOnDemandCloseAfter: 20s\n")
    fernseher_reste_entfernen({t["id"] for t in e["fernseher"]})
    reste_nach_kette({t["id"] for t in e["fernseher"]})
    try:
        if os.path.exists(MEDIAMTX_YML):
            vorlage = open(MEDIAMTX_VORLAGE).read().replace("hlsAddress: :8888", f"hlsAddress: :{HLS_PORT}")
            schreib_wenn_anders(MEDIAMTX_YML, vorlage.replace("{PFADE}", pfade.rstrip("\n")))
    except OSError:
        pass
    return geaendert


def kette_neu_starten(tv_id):
    # Das Startskript des Fernsehers beenden (räumt Browser, ffmpeg und Xvfb auf); MediaMTX startet neu, solange jemand schaut
    try:
        pid = int(open(os.path.join(DATEN, f"kette-{tv_id}.skript")).read())
        os.kill(pid, 2)
        return True
    except (OSError, ValueError):
        return False


def devport(tv_id):
    t = fernseher(tv_id)
    return wache.BASIS_PORT + t["nr"] if t else None


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_einstellungen import melder   # noqa: E402
from api_kanaele import alarm_fuer   # noqa: E402
from kern import HLS_PORT, MEDIAMTX_VORLAGE, MEDIAMTX_YML, PROTOKOLL, einst, fernseher, layout_fuer, zustand   # noqa: E402
