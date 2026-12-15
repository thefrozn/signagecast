# SignageCast – Datendienst, Ding „Medien“: Dateien (Mediathek), Galerien, PDF, Einspieler, Hochladen.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import base64, copy, hashlib, json, os, radio, re, shutil, threading, time, urllib.request
from streams import DATEN
import einstellungen as E
import galerie as GAL
import jsondatei as JD
import layouts as L
import mediathek as MT
import medien as MED
import meldung as M
import pdf as PDF
import speicher as SP
import speicherorte as SO


def einspieler_aufloesen(x):
    """Abspielbare Adresse eines Einspielers: {"art": "video"|"youtube", "url"|"video_id", "stand"}."""
    import urllib.request
    kopf = {"User-Agent": radio.UA["User-Agent"]}
    if x["quelle"] == "tagesschau100":
        d = json.load(urllib.request.urlopen(urllib.request.Request("https://www.tagesschau.de/api2u/channels", headers=kopf), timeout=15))
        k = next(c for c in d.get("channels", []) if "100 Sekunden" in c.get("title", ""))
        st = k.get("streams") or {}
        url = st.get("h264xl") or st.get("h264m")
        gross = url.replace(".webxl.h264.mp4", ".webxxl.h264.mp4") if url else None    # 1080p, wenn vorhanden
        if gross and gross != url:
            try:
                urllib.request.urlopen(urllib.request.Request(gross, method="HEAD", headers=kopf), timeout=10)
                url = gross
            except Exception:
                pass
        return {"art": "video", "url": url, "stand": k.get("date", "")[:16]}
    if x["quelle"] == "video":
        return {"art": "video", "url": x["url"], "stand": ""}
    from streams import aus_link
    art_id = aus_link(x["url"])
    if not art_id:
        raise M.Meldung("kein_youtube")
    if art_id[0] == "video":
        return {"art": "youtube", "video_id": art_id[1], "stand": ""}
    # Kanal: neuestes Video aus dem öffentlichen Feed
    t = urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/feeds/videos.xml?channel_id={art_id[1]}", headers=kopf), timeout=15).read().decode()
    m = re.search(r"<yt:videoId>([\w-]{11})</yt:videoId>.*?<published>([^<]+)</published>", t, re.S)
    if not m:
        raise M.Meldung("kein_video_kanal")
    return {"art": "youtube", "video_id": m.group(1), "stand": m.group(2)[:16]}


EINSPIELER = os.path.join(DATEN, "einspieler")
EINSPIELER_MAX = 500 * 1024 * 1024


def einspieler_vorladen(x, a):
    """Puffer „vorab“: die Ausgabe in den Container laden (nur MP4-Adressen, nie YouTube) und lokal ausliefern –
    komplett (vorab_mb = 0) oder nur die ersten vorab_mb MB; den Rest holt einspieler_ausliefern beim Abspielen nach.
    Bis eine neue Ausgabe fertig ist, gilt die vorherige weiter. -> a mit "lokal" (Adresse für die TV-Seite) und "vorab"."""
    meta_pfad = os.path.join(EINSPIELER, f"{x['id']}.json")
    datei = os.path.join(EINSPIELER, f"{x['id']}.mp4")
    try:
        meta = json.load(open(meta_pfad))
    except (OSError, ValueError):
        meta = {}
    if a.get("art") != "video" or not a.get("url"):
        return a
    grenze = x["vorab_mb"] * 1024 * 1024 if x["vorab_mb"] else EINSPIELER_MAX
    if meta.get("url") != a["url"] or meta.get("vorab_mb") != x["vorab_mb"] or not os.path.exists(datei):
        os.makedirs(EINSPIELER, exist_ok=True)
        tmp, t0, n, gesamt, ende_erreicht = datei + ".neu", time.time(), 0, None, False
        try:
            SP.pruefen(DATEN, grenze)            # seit 0.45: der Vorrat wächst nicht in die Reserve hinein
            kopf = {"User-Agent": radio.UA["User-Agent"]}
            if x["vorab_mb"]:
                kopf["Range"] = f"bytes=0-{grenze - 1}"
            with urllib.request.urlopen(urllib.request.Request(a["url"], headers=kopf), timeout=30) as r, open(tmp, "wb") as f:
                if x["vorab_mb"] and r.status != 206:
                    raise M.Meldung("ep_kein_range")
                m = re.search(r"/(\d+)$", r.headers.get("Content-Range", "") or "")
                gesamt = int(m.group(1)) if m else (int(r.headers["Content-Length"]) if r.headers.get("Content-Length") and r.status == 200 else None)
                while n < grenze:
                    teil = r.read(min(1 << 20, grenze - n))
                    if not teil:
                        ende_erreicht = True
                        break
                    n += len(teil)
                    f.write(teil)
            if not x["vorab_mb"] and not ende_erreicht:
                raise M.Meldung("ep_zu_gross")
            komplett = ende_erreicht or (gesamt is not None and n >= gesamt)
            if not komplett and gesamt is None:
                raise M.Meldung("ep_keine_groesse")
            os.replace(tmp, datei)
            meta = {"url": a["url"], "vorab_mb": x["vorab_mb"], "groesse": n, "gesamt": gesamt if gesamt else n, "komplett": komplett,
                    "zeit": time.strftime("%Y-%m-%d %H:%M"), "stand": a.get("stand", ""), "dauer_s": round(time.time() - t0, 1)}
            JD.schreiben(meta_pfad, meta)
        except Exception as ex:
            try:
                os.remove(tmp)
            except OSError:
                pass
            a = dict(a, vorab_fehler=f"Vorab laden: {str(ex)[:150]}", vorab_fehler_m=M.als_dict(ex))
    if os.path.exists(datei) and meta.get("url"):
        a = dict(a, lokal=f"/einspieler/{x['id']}.mp4?v={hashlib.sha1((meta['url'] + str(meta.get('vorab_mb'))).encode()).hexdigest()[:10]}",
                 vorab={k: meta.get(k) for k in ("groesse", "gesamt", "komplett", "zeit", "stand")} | {"aktuell": meta.get("url") == a["url"]})
    return a


def einspieler_ausliefern(h, eid):
    """Vorab geladenen Einspieler an die TV-Seite geben: komplett aus der Datei, sonst Anfang aus dem Cache und den Rest
    mit einer Range-Anfrage vom Server (der Browser bekommt eine durchgehende Datei)."""
    datei = os.path.join(EINSPIELER, eid + ".mp4")
    try:
        meta = json.load(open(os.path.join(EINSPIELER, eid + ".json")))
    except (OSError, ValueError):
        return h.antwort(404, {"ok": False})
    if meta.get("komplett"):
        return datei_mit_range(h, datei, "video/mp4")
    gesamt, cache = int(meta["gesamt"]), int(meta["groesse"])
    start, ende = 0, gesamt - 1
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", h.headers.get("Range", "") or "")
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            start = int(m.group(1)); ende = min(int(m.group(2)) if m.group(2) else gesamt - 1, gesamt - 1)
        else:
            start = max(0, gesamt - int(m.group(2)))
        if start >= gesamt:
            h.send_response(416); h.send_header("Content-Range", f"bytes */{gesamt}"); h.end_headers(); return
        h.send_response(206); h.send_header("Content-Range", f"bytes {start}-{ende}/{gesamt}")
    else:
        h.send_response(200)
    h.send_header("Content-Type", "video/mp4"); h.send_header("Accept-Ranges", "bytes")
    h.send_header("Content-Length", str(ende - start + 1)); h.send_header("Cache-Control", "no-cache")
    h.end_headers()
    try:
        pos = start
        if pos < cache:                           # Anfang aus dem Cache
            with open(datei, "rb") as f:
                f.seek(pos)
                while pos <= min(ende, cache - 1):
                    teil = f.read(min(1 << 20, min(ende, cache - 1) - pos + 1))
                    if not teil:
                        break
                    h.wfile.write(teil); pos += len(teil)
        if pos <= ende:                           # Rest vom Server nachladen
            anf = urllib.request.Request(meta["url"], headers={"User-Agent": radio.UA["User-Agent"], "Range": f"bytes={pos}-{ende}"})
            with urllib.request.urlopen(anf, timeout=30) as r:
                if r.status != 206:
                    return                        # Server kann kein Range – Browser bricht ab, Wache beendet den Einspieler
                while pos <= ende:
                    teil = r.read(1 << 20)
                    if not teil:
                        break
                    h.wfile.write(teil); pos += len(teil)
    except (OSError, urllib.error.URLError):
        pass


def einspieler_aufraeumen(behalten):
    try:
        for n in os.listdir(EINSPIELER):
            if n.split(".")[0] not in behalten:
                os.remove(os.path.join(EINSPIELER, n))
    except OSError:
        pass


def einspieler_schleife():
    while True:
        neu = {}
        for x in einst()["einspieler"]:
            if not x["aktiv"] or x["quelle"] == "playlist":   # Playlist (seit 0.74): Dateien liegen schon hier
                continue
            try:
                neu[x["id"]] = einspieler_aufloesen(x)
            except Exception as ex:
                neu[x["id"]] = dict(zustand.get("einspieler", {}).get(x["id"], {}), fehler=str(ex)[:200], fehler_m=M.als_dict(ex))
            if x["puffer"] == "vorab":
                neu[x["id"]] = einspieler_vorladen(x, neu[x["id"]])
        einspieler_aufraeumen({x["id"] for x in einst()["einspieler"] if x["aktiv"] and x["puffer"] == "vorab" and x["quelle"] != "playlist"})
        zustand["einspieler"] = neu
        einspieler_neu.wait(300)
        einspieler_neu.clear()


# ---------- PDF (seit 0.21) ----------
PDF_ORDNER = os.path.join(DATEN, "pdf")


def pdf_schleife():
    """Stündlich: umgewandelte PDFs entfernen, die kein Layout mehr nutzt, und Reste gelöschter Fernseher."""
    while True:
        try:                                     # nie still sterben (Audit B5)
            PDF.aufraeumen(PDF_ORDNER, {x["optionen"]["datei"] for l in einst()["layouts"] for x in l["elemente"] if x["typ"] == "pdf"}
                           | set(einst()["mediathek"]["dateien"]))     # seit 0.72: PDFs aus der Mediathek bleiben
            fernseher_reste_entfernen({t["id"] for t in einst()["fernseher"]})   # Kette lief beim Löschen noch
        except Exception as f:
            print("Aufräumen:", repr(f)[:300], flush=True)
        try:
            GALERIE.aufraeumen({o["id"] for o in einst()["galerie"]["ordner"]}, schonfrist_s=GAL.SCHONFRIST_S)   # seit 0.45, D2
        except Exception as f:
            print("Galerie aufräumen:", repr(f), flush=True)
        time.sleep(3600)


def bild_speichern(b64):
    daten = base64.b64decode(str(b64).split(",")[-1], validate=False)
    if len(daten) > 8_000_000:
        raise E.Fehler("e_bild_gross")
    if daten[:3] == b"\xff\xd8\xff":
        endung = "jpg"
    elif daten[:8] == b"\x89PNG\r\n\x1a\n":
        endung = "png"
    else:
        raise E.Fehler("e_bild_art")
    SP.pruefen(DATEN, len(daten))
    os.makedirs(BILDER, exist_ok=True)
    name = hashlib.sha256(daten).hexdigest()[:16] + "." + endung
    JD.roh_schreiben(os.path.join(BILDER, name), daten)     # nie an Ort und Stelle (Stand vor dem Update: Hardlinks)
    return name
MEDIEN = os.path.join(DATEN, "medien")
hochladen = MED.Hochladen(MEDIEN, platz=lambda n: SP.pruefen(DATEN, n))   # seit 0.45 mit Speicherwächter
GALERIE = GAL.Galerie(os.path.join(DATEN, "galerie"))


def galerie_grenze():
    """Höchstens so viele Bytes für alle Galerie-Ordner: eingestellte Grenze, aber nie mehr als belegt + über der Reserve frei."""
    belegt = GALERIE.belegt()
    return min(einst()["galerie"]["grenze_gb"] * SP.GB, belegt + SP.lage(DATEN)["nutzbar"])


def galerie_im_layout(l, oid=None):
    """Ordner, die ein Layout zeigt (Baustein „Galerie“ und Hintergrund) – mit oid: zeigt es diesen Ordner?"""
    ids = {x["optionen"]["ordner"] for x in l.get("elemente", []) if x["typ"] == "galerie" and x["optionen"]["ordner"]}
    hg = l.get("hintergrund") or {}
    if hg.get("art") == "galerie" and hg.get("galerie"):
        ids.add(hg["galerie"])
    return oid in ids if oid else ids


def galerie_stand():
    """Für die Verwaltung: Ordner mit Anzahl und Platz, Belegung und Grenze der Galerie, Lage des Speichers."""
    ordner = []
    for o in einst()["galerie"]["ordner"]:
        l = GALERIE.liste(o["id"])
        if o.get("art") == "auto":                 # seit 0.73: automatische Playlist – Dateien mit dem Schlagwort
            f = pl_folien(o["id"], alle=True)
            ordner.append(dict(o, anzahl=len({x["i"] for x in f}), folien=len(f), bytes=0))
            continue
        ordner.append(dict(o, anzahl=len(l), folien=sum(e["seiten"] for e in l), bytes=sum(e["bytes"] for e in l),
                           **({"abgleich": abgleich_status(o["id"]), "ort_name": ORTE.name(o["quelle"]["ort"])} if o.get("quelle") else {})))
    belegt = GALERIE.belegt()
    return {"ordner": ordner, "belegt": belegt, "grenze": galerie_grenze(), "grenze_gb": einst()["galerie"]["grenze_gb"],
            "speicher": SP.lage(DATEN), "max_bild_mb": GAL.MAX_BILD // 2 ** 20, "max_pdf_mb": GAL.MAX_PDF // 2 ** 20,
            "max_eintraege": GAL.MAX_EINTRAEGE}


# ---------- Mediathek (seit 0.72, app/mediathek.py) ----------
# Ein Katalog über allen drei Ablagen (medien, galerie, pdf) – Schlüssel ist die Prüfsumme. Die Dateien bleiben liegen.


def mt_ok():
    """-> ok(prüfsumme): darf diese Datei jetzt laufen (Gültigkeit der Mediathek)?"""
    meta, jetzt = einst()["mediathek"]["dateien"], time.strftime("%Y-%m-%dT%H:%M")
    return lambda h: MT.gueltig(meta, h, jetzt)


def mt_speichern(medien=None, meta=None):
    """Medienliste und/oder Katalog ersetzen (nicht zusammenführen: gelöschte Einträge sollen verschwinden)."""
    with mt_sperre:                              # Audit D1
        neu = copy.deepcopy(einst())
        if medien is not None:
            neu["medien"] = medien
        if meta is not None:
            neu["mediathek"]["dateien"] = meta
        zustand["einstellungen"] = E.speichern(neu)


def mt_pdf_layouts(h):
    return [l["id"] for l in einst()["layouts"] if any(x["typ"] == "pdf" and x["optionen"]["datei"] == h for x in l["elemente"])]


def mt_katalog():
    """Alle Dateien für die Verwaltung (Reiter Medien › Dateien)."""
    e = einst()
    meta, jetzt = e["mediathek"]["dateien"], time.strftime("%Y-%m-%dT%H:%M")
    z = {}

    def zeile(h):
        return z.setdefault(h, {"id": h, "name": "", "art": "", "bytes": 0, "zeit": 0, "seiten": 0, "dauer_s": 0,
                                "medium": False, "videofenster": False, "galerien": [], "pdf": False, "pdf_layouts": []})
    for m in e["medien"]:
        r, pfad = zeile(m["datei"][:16]), os.path.join(MEDIEN, m["datei"])
        r.update(art=m["art"], medium=True, videofenster=r["videofenster"] or m["aktiv"], dauer_s=m["dauer_s"], name=r["name"] or m["name"])
        try:
            r["bytes"], r["zeit"] = os.path.getsize(pfad), int(os.path.getmtime(pfad))
        except OSError:
            pass
    for o in e["galerie"]["ordner"]:
        for g in GALERIE.liste(o["id"]):
            r = zeile(g["id"])
            r["galerien"].append(o["id"])
            r.update(art=r["art"] or g["art"], name=r["name"] or g["name"], seiten=g["seiten"] if g["art"] == "pdf" else r["seiten"],
                     zeit=r["zeit"] or g["zeit"], bytes=r["bytes"] or g["bytes"])
    try:
        pdfs = [n for n in os.listdir(PDF_ORDNER) if PDF.NAME.fullmatch(n)]
    except OSError:
        pdfs = []
    for h in pdfs:
        n = PDF.seiten(PDF_ORDNER, h)
        if not n:
            continue
        r = zeile(h)
        r.update(art="pdf", pdf=True, seiten=n, pdf_layouts=mt_pdf_layouts(h))
        if not r["zeit"]:
            try:
                r["zeit"] = int(os.path.getmtime(os.path.join(PDF_ORDNER, h)))
            except OSError:
                pass
    for h, r in z.items():
        k = meta.get(h) or {}
        r["name"] = k.get("name") or r["name"] or ("PDF" if r["art"] == "pdf" else h)
        r.update(tags=k.get("tags", []), ab=k.get("ab", ""), bis=k.get("bis", ""))
        r["status"], r["status_wert"] = MT.status(k, jetzt)
    return {"dateien": sorted(z.values(), key=lambda r: -r["zeit"]), "umwandeln": e["mediathek"]["umwandeln"],
            "auftraege": [dict(a, fehler_text=str(M.Meldung(a["fehler"]))) if a["fehler"] else a for a in UMWANDLER.liste()], "tags": sorted({t for k in meta.values() for t in k.get("tags", [])})}


def mt_meta(h, name=None, tags=None, ab=None, bis=None):
    """Katalogeintrag h ändern (None = unverändert) -> neues Katalog-Dict (noch nicht gespeichert)."""
    meta = copy.deepcopy(einst()["mediathek"]["dateien"])
    k = dict(meta.get(h) or {"name": "", "tags": [], "ab": "", "bis": ""})
    for feld, w in (("name", name), ("tags", tags), ("ab", ab), ("bis", bis)):
        if w is not None:
            k[feld] = w
    meta[h] = k
    return MT.pruefen({"dateien": meta}, einst()["mediathek"])["dateien"]


def mt_medium_eintragen(datei, art, name, dauer, aktiv):
    """Medium in die Medienliste (gibt es die Datei schon, nur einschalten, wenn gewünscht) -> Medium."""
    with mt_sperre:
        alle = copy.deepcopy(einst()["medien"])
        schon = next((m for m in alle if m["datei"] == datei), None)
        if schon:
            schon["aktiv"] = schon["aktiv"] or aktiv
        else:
            schon = {"id": MED.neue_kennung(), "name": str(name or datei)[:60], "art": art, "datei": datei, "dauer_s": dauer, "aktiv": aktiv}
            alle.append(schon)
        mt_speichern(medien=alle)
        return schon


def mt_umwandlung_fertig(a, pfad):
    """Umwandler: fertiges MP4 unter seiner Prüfsumme ablegen und eintragen; Katalogeintrag des Originals übernehmen."""
    h = GAL._pruefsumme(pfad)
    datei = f"{h}.mp4"
    os.replace(pfad, os.path.join(MEDIEN, datei))
    dauer = MT.video_info(os.path.join(MEDIEN, datei))["dauer"]
    mt_medium_eintragen(datei, "video", a["name"], dauer, a["videofenster"])
    if a.get("meta"):
        with mt_sperre:
            mt_speichern(meta=mt_meta(h, **a["meta"]))
    print(f"Umwandlung fertig: {a['name']} -> {datei}", flush=True)


UMWANDLER = MT.Umwandler(MEDIEN, mt_umwandlung_fertig)


MT_VORSCHAU = os.path.join(DATEN, "mediathek", "vorschau")


def mt_vorschau(h):
    """Pfad eines kleinen Vorschaubilds (320 px) – aus der Galerie, sonst einmal erzeugt (Bild, Video bei 1 s, PDF Seite 1)."""
    k = os.path.join(GALERIE.dateien, f"{h}.k.jpg")
    if os.path.exists(k):
        return k
    ziel = os.path.join(MT_VORSCHAU, f"{h}.jpg")
    if os.path.exists(ziel):
        return ziel
    quelle = next((os.path.join(MEDIEN, m["datei"]) for m in einst()["medien"] if m["datei"][:16] == h), None)
    if not quelle and PDF.seiten(PDF_ORDNER, h):
        quelle = os.path.join(PDF_ORDNER, h, "1.jpg")
    if not quelle or not os.path.exists(quelle):
        return None
    os.makedirs(MT_VORSCHAU, exist_ok=True)
    tmp = ziel + f".{os.urandom(3).hex()}.jpg"
    vor = ["-ss", "1"] if quelle.endswith((".mp4", ".webm")) else []
    code, _ = GAL._ffmpeg(vor + ["-i", quelle, "-frames:v", "1", "-vf", f"scale='min({GAL.KLEIN},iw)':-2:flags=bilinear", "-q:v", "5",
                                 "-update", "1", "-y", tmp], 30)
    if code != 0 and vor:                         # Video kürzer als 1 s
        code, _ = GAL._ffmpeg(["-i", quelle, "-frames:v", "1", "-vf", f"scale='min({GAL.KLEIN},iw)':-2", "-update", "1", "-y", tmp], 30)
    if code == 0 and os.path.exists(tmp):
        os.replace(tmp, ziel)
        return ziel
    MT._weg(tmp)
    return None


def mt_aufnehmen(roh, d):
    """Hochgeladene Datei (Reiter Dateien, zweck "mediathek") in die passende Ablage übernehmen. roh wird verbraucht.
    d: name, videofenster (bool), galerien [ids], tags, ab, bis."""
    name = re.sub(r"[\x00-\x1f]", "", str(d.get("name") or ""))[:80] or "?"
    ordner = {o["id"] for o in einst()["galerie"]["ordner"]}
    galerien = [str(x) for x in (d.get("galerien") or [])[:50] if str(x) in ordner]
    meta = {"tags": MT.tags_pruefen(d.get("tags")), "ab": L._zeitpunkt(d.get("ab")), "bis": L._zeitpunkt(d.get("bis"))}
    video = bool(d.get("videofenster", True))
    try:
        with open(roh, "rb") as f:
            kopf = f.read(16)
        if PDF.ist_pdf(kopf):
            if os.path.getsize(roh) > GAL.MAX_PDF:
                raise M.Meldung("gal_gross", mb=GAL.MAX_PDF // 2 ** 20)
            SP.pruefen(DATEN, os.path.getsize(roh) * 2 + PDF.SEITEN_MAX * 1024 * 1024)
            for oid in galerien:
                GALERIE.hinzufuegen(oid, roh, name, galerie_grenze())
            h, _ = PDF.umwandeln(roh, PDF_ORDNER)
            with mt_sperre:
                mt_speichern(meta=mt_meta(h, name=name, **meta))
            return {"id": h, "art": "pdf"}
        try:
            art, endung = MED.art_erkennen(kopf)
        except M.Meldung:
            GAL.art_erkennen(kopf)                  # WebP/GIF/HEIC: ein Bild, das erst umgewandelt wird – sonst Meldung
            art, endung = "bild", ""
        if art == "bild":
            if os.path.getsize(roh) > GAL.MAX_BILD:
                raise M.Meldung("gal_gross", mb=GAL.MAX_BILD // 2 ** 20)
            h = GAL._pruefsumme(roh)
            for oid in galerien:
                GALERIE.hinzufuegen(oid, roh, name, galerie_grenze())
            datei = next((x for x in (f"{h}.jpg", f"{h}.png") if os.path.exists(os.path.join(MEDIEN, x))), None)
            if not datei and endung:
                datei = f"{h}.{endung}"
                os.replace(roh, os.path.join(MEDIEN, datei))
            elif not datei:
                datei = GAL.bild_umwandeln(roh, MEDIEN, h)
            mt_medium_eintragen(datei, "bild", name, 10, video)
            if any(meta.values()):
                with mt_sperre:
                    mt_speichern(meta=mt_meta(h, **meta))
            return {"id": h, "art": "bild"}
        # Video: wie bisher über den Hochlader (Prüfung, Prüfsumme) – mit Umwandlung, wenn eingeschaltet
        kennung = hochladen.uebernehmen(roh)
        erg = hochladen.fertig(kennung, umwandeln=einst()["mediathek"]["umwandeln"])
        if erg[0] == "umwandeln":
            aid = MED.neue_kennung()
            UMWANDLER.anstellen({"id": aid, "name": name, "roh": erg[1], "dauer": erg[2]["dauer"], "videofenster": video,
                                 "meta": meta if any(meta.values()) else None})
            return {"umwandeln": aid, "art": "video"}
        _, datei, dauer = erg
        mt_medium_eintragen(datei, "video", name, dauer, video)
        if any(meta.values()):
            with mt_sperre:
                mt_speichern(meta=mt_meta(datei[:16], **meta))
        return {"id": datei[:16], "art": "video"}
    finally:
        if os.path.exists(roh):
            os.remove(roh)


def mt_aendern(d):
    """Eine Datei bearbeiten: Name, Schlagwörter, Gültigkeit, im Videofenster an/aus, Anzeigedauer (Bild)."""
    h = str(d.get("id", ""))
    if not MT.H.fullmatch(h) or not any(r["id"] == h for r in mt_katalog()["dateien"]):
        raise M.Meldung("mt_unbekannt")
    name = re.sub(r"[\x00-\x1f]", "", str(d.get("name") or ""))[:80].strip() if "name" in d else None
    with mt_sperre:
        meta = mt_meta(h, name=name if name is not None else None, tags=MT.tags_pruefen(d["tags"]) if "tags" in d else None,
                       ab=d.get("ab") if "ab" in d else None, bis=d.get("bis") if "bis" in d else None)
        medien = copy.deepcopy(einst()["medien"])
        for m in medien:
            if m["datei"][:16] == h:
                if name:
                    m["name"] = name[:60]
                if "videofenster" in d:
                    m["aktiv"] = bool(d["videofenster"])
                if "dauer_s" in d and m["art"] == "bild":
                    m["dauer_s"] = int(E._zahl(d["dauer_s"], 1, 3600))
        if name:
            for oid in GALERIE.eintraege_von(h):
                GALERIE.umbenennen(oid, h, name)
        mt_speichern(medien=medien, meta=meta)


def mt_loeschen(h):
    """Datei überall entfernen: Medienliste, alle Galerien, PDF-Ablage, Katalog."""
    if not MT.H.fullmatch(h or ""):
        raise M.Meldung("mt_unbekannt")
    with mt_sperre:
        medien = [m for m in einst()["medien"] if m["datei"][:16] != h]
        weg = [m["datei"] for m in einst()["medien"] if m["datei"][:16] == h]
        meta = {k: w for k, w in einst()["mediathek"]["dateien"].items() if k != h}
        mt_speichern(medien=medien, meta=meta)
    for datei in weg:
        try:
            os.remove(os.path.join(MEDIEN, datei))
        except OSError:
            pass
    for oid in GALERIE.eintraege_von(h):
        GALERIE.loeschen(oid, [h])
    MT._weg(os.path.join(MT_VORSCHAU, f"{h}.jpg"))
    if not mt_pdf_layouts(h):                     # ein Layout zeigt das PDF noch: Seiten behalten, dann blendet es sich aus
        shutil.rmtree(os.path.join(PDF_ORDNER, h), ignore_errors=True)


def mt_zur_galerie(ids, oid):
    """Dateien aus der Mediathek in eine Galerie aufnehmen -> Anzahl."""
    o = next((o for o in einst()["galerie"]["ordner"] if o["id"] == oid), None)
    if not o:
        raise M.Meldung("gal_ordner")
    if o.get("art") == "auto":                    # seit 0.73: automatische Playlist nimmt Dateien über das Schlagwort
        raise M.Meldung("pl_auto")
    katalog = {r["id"]: r for r in mt_katalog()["dateien"]}
    for h in ids:                                 # erst alles prüfen, dann übernehmen (nichts halb)
        if h not in katalog:
            raise M.Meldung("mt_unbekannt")
    n = 0
    for h in ids:
        r = katalog[h]
        if GALERIE.verknuepfen(oid, h):
            n += 1
            continue
        if r["art"] == "video" and r["medium"]:   # seit 0.73: Videos der Mediathek in Playlists
            m = next(m for m in einst()["medien"] if m["datei"][:16] == h)
            GALERIE.video_aufnehmen(oid, h, m["datei"], r["name"], m["dauer_s"], r["bytes"])
        elif r["medium"]:
            datei = next(m["datei"] for m in einst()["medien"] if m["datei"][:16] == h)
            GALERIE.hinzufuegen(oid, os.path.join(MEDIEN, datei), r["name"], galerie_grenze())
        elif r["pdf"]:
            GALERIE.pdf_uebernehmen(oid, os.path.join(PDF_ORDNER, h), h, r["name"], galerie_grenze())
        n += 1
    return n


class MedienRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def upload_fertig(self, d):
        """Vollständig angekommene Datei (hochgeladen oder seit 0.48 aus einem Speicherort geholt) übernehmen."""
        oid = str(d.get("ordner", ""))
        if d.get("zweck") == "mediathek":       # seit 0.72: Reiter Dateien – Art am Inhalt, Ziele aus dem Dialog
            erg = mt_aufnehmen(hochladen.fertig_roh(str(d["kennung"])), d)
            self.protokoll_detail = {"text": str(d.get("name") or "?")[:60]}
            return dict(erg, einstellungen=einst_aussen())
        if d.get("zweck") == "galerie":
            roh = hochladen.fertig_roh(str(d["kennung"]))
            try:
                SP.pruefen(DATEN, os.path.getsize(roh) * 2)    # Platz für die umgewandelte Fassung
                try:
                    eintrag = GALERIE.hinzufuegen(oid, roh, os.path.basename(str(d.get("name") or ""))[:80], galerie_grenze())
                except M.Meldung as f:          # Grenze nur wegen der Platte erreicht: das sagen
                    if f.code == "gal_voll" and galerie_grenze() < einst()["galerie"]["grenze_gb"] * SP.GB:
                        SP.pruefen(DATEN, SP.lage(DATEN)["nutzbar"] + 1)
                    raise
            finally:
                os.remove(roh)
                SP.neu_zaehlen()
            self.protokoll_detail = {"text": eintrag["name"][:60], "aktion": "galerie_neu"}
            return {"eintrag": eintrag, "galerie": galerie_stand()}
        if d.get("zweck") == "pdf":           # PDF für den Baustein „PDF“: in Seitenbilder umwandeln, nicht in die Medienliste
            roh = hochladen.fertig_roh(str(d["kennung"]))
            try:
                SP.pruefen(DATEN, os.path.getsize(roh) * 2 + PDF.SEITEN_MAX * 1024 * 1024)
                name, n = PDF.umwandeln(roh, PDF_ORDNER)
            finally:
                os.remove(roh)
            self.protokoll_detail = {"text": "PDF"}
            return {"pdf": name, "seiten": n}
        art, datei, dauer = hochladen.fertig(str(d["kennung"]))
        self.protokoll_detail = {"text": str(d.get("name") or datei)[:60]}
        medium = {"id": MED.neue_kennung(), "name": str(d.get("name") or datei)[:60], "art": art, "datei": datei,
                  "dauer_s": dauer, "aktiv": True}
        with mt_sperre:                              # Audit D1
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), {"medien": einst()["medien"] + [medium]}))
        return {"medium": medium, "einstellungen": einst_aussen()}

    def get_mediathek(self, pfad, q):
        # seit 0.72: alle Dateien, Umwandlungen, Schlagwörter
        return self.antwort(200, dict(mt_katalog(), ok=True))

    def get_galerie(self, pfad, q):
        # seit 0.45: Ordner, Belegung, Grenze
        return self.antwort(200, dict(galerie_stand(), ok=True))

    def get_galerie_zeitleiste(self, pfad, q):
        # seit 0.74: wann laufen wie viele Einträge (14 Tage, je 30 min)
        oid = (q.get("id") or [""])[0]
        if oid not in {o["id"] for o in einst()["galerie"]["ordner"]}:
            return self.antwort(404, {"ok": False})
        return self.antwort(200, dict(pl_zeitleiste(oid), ok=True))

    def get_galerie_ordner(self, pfad, q):
        oid = (q.get("id") or [""])[0]
        if oid not in {o["id"] for o in einst()["galerie"]["ordner"]}:
            return self.antwort(404, {"ok": False})
        return self.antwort(200, {"ok": True, "eintraege": GALERIE.liste(oid)})

    def get_einspieler(self, pfad, q):
        return self.antwort(200, {"einspieler": einst()["einspieler"], "stand": zustand.get("einspieler", {})})

    def post_galerie_abgleichen(self, p, d):
        # seit 0.48: verknüpften Ordner jetzt abgleichen (läuft im Hintergrund)
        o = next((o for o in einst()["galerie"]["ordner"] if o["id"] == str(d.get("ordner", "")) and o.get("quelle")), None)
        if not o:
            raise M.Meldung("gal_ordner")
        abgleich["galerie"].setdefault(o["id"], {})["jetzt"] = True
        abgleich_jetzt.set()
        self.protokoll_detail = {"text": o["name"][:60]}
        return {"galerie": galerie_stand()}

    def post_galerie_ordner(self, p, d):
        # seit 0.45: Ordner anlegen, umbenennen, löschen
        with mt_sperre:                              # Audit D1 – shortcut: hält die Sperre auch beim Prüfen eines verknüpften Ordners (SMB/WebDAV, Sekunden), erweitern, falls das andere Speichervorgänge spürbar aufhält
            g = einst()["galerie"]
            ordner = [dict(o) for o in g["ordner"]]
            a, oid = d.get("aktion"), str(d.get("id", ""))
            if a == "neu":
                if len(ordner) >= 50:
                    raise M.Meldung("gal_ordner_viele")
                oid = next(k for k in (MED.neue_kennung()[:8] for _ in range(20)) if k not in {o["id"] for o in ordner})
                ordner.append({"id": oid, "name": str(d.get("name") or "").strip()[:40] or oid})
            elif a == "umbenennen":
                for o in ordner:
                    if o["id"] == oid:
                        o["name"] = str(d.get("name") or "").strip()[:40] or oid
            elif a == "verknuepfen":                # seit 0.48: mit einem Ordner eines Speicherorts (quelle None = lösen)
                q = d.get("quelle") if isinstance(d.get("quelle"), dict) else None
                if q:
                    ORTE.ort(str(q.get("ort", "")))
                    if not ORTE.info(str(q["ort"]), SO.rel_pfad(q.get("pfad")))["ordner"]:
                        raise M.Meldung("so_ordner_typ")
                for o in ordner:
                    if o["id"] == oid:
                        o.pop("quelle", None)
                        if q:
                            o["quelle"] = q
                abgleich_jetzt.set()
            elif a == "einstellen":                 # seit 0.73: Art (fest/auto), Schlagwort, Reihenfolge, Dauer je Art
                for o in ordner:
                    if o["id"] == oid:
                        if d.get("art") == "auto" and o.get("quelle"):
                            raise M.Meldung("pl_auto_quelle")
                        o.update({k: d[k] for k in ("art", "schlagwort", "reihenfolge", "dauer", "ersatz") if k in d})
            elif a == "loeschen":
                benutzt = [l["name"] for l in einst()["layouts"] if galerie_im_layout(l, oid)]
                benutzt += [t["name"] for t in einst()["fernseher"] if t.get("medien_playlist") == oid]          # seit 0.74
                benutzt += [x["name"] for x in einst()["einspieler"] if x.get("playlist") == oid]
                benutzt += [o["name"] for o in ordner if o.get("ersatz") == oid and o["id"] != oid]
                if benutzt:
                    raise M.Meldung("gal_benutzt", layouts=", ".join(benutzt))
                ordner = [o for o in ordner if o["id"] != oid]
            else:
                raise M.Meldung("gal_ordner")
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), {"galerie": {"ordner": ordner}}))
        if a == "verknuepfen" and d.get("quelle"):
            abgleich["galerie"].setdefault(oid, {})["jetzt"] = True
            abgleich_jetzt.set()
        if a == "loeschen":
            GALERIE.aufraeumen({o["id"] for o in ordner}, alter_s=0, schonfrist_s=GAL.SCHONFRIST_S, sofort={oid})
            SP.neu_zaehlen()
        self.protokoll_detail = {"text": next((o["name"] for o in ordner if o["id"] == oid), oid)[:60]}
        return {"id": oid, "galerie": galerie_stand(), "einstellungen": einst_aussen()}

    def post_galerie_loeschen(self, p, d):
        oid = str(d.get("ordner", ""))
        if oid not in {o["id"] for o in einst()["galerie"]["ordner"]}:
            raise M.Meldung("gal_ordner")
        ids = [str(x) for x in (d.get("ids") or [])[:GAL.MAX_EINTRAEGE] if GAL.NAME.fullmatch(str(x))]
        if p.endswith("/loeschen"):
            self.protokoll_detail = {"text": str(GALERIE.loeschen(oid, ids))}
            SP.neu_zaehlen()
        elif p.endswith("/ordnen"):
            GALERIE.ordnen(oid, ids)
        else:
            GALERIE.umbenennen(oid, str(d.get("id", "")), str(d.get("name", "")))
        return {"eintraege": GALERIE.liste(oid), "galerie": galerie_stand()}

    def post_galerie_eintrag(self, p, d):
        # seit 0.73: Dauer, Zeitraum, Wochentage und Uhrzeit eines Eintrags einer Playlist
        oid = str(d.get("ordner", ""))
        o = next((o for o in einst()["galerie"]["ordner"] if o["id"] == oid), None)
        if not o or o.get("art") == "auto":
            raise M.Meldung("gal_ordner")
        e = GALERIE.einstellen(oid, str(d.get("id", "")), d)
        self.protokoll_detail = {"text": e["name"][:60]}
        return {"eintraege": GALERIE.liste(oid), "galerie": galerie_stand()}

    def post_medien_teil(self, p, d):
        stueck = base64.b64decode(str(d.get("daten", "")), validate=False)
        nr, gesamt, max_b = int(d.get("nr", -1)), max(0, int(d.get("gesamt") or 0)), MED.MAX_DATEI
        if d.get("zweck") == "galerie":        # seit 0.45: Bild/PDF für einen Galerie-Ordner
            oid = str(d.get("ordner", ""))
            if oid not in {o["id"] for o in einst()["galerie"]["ordner"]}:
                raise M.Meldung("gal_ordner")
            if nr == 0:
                max_b = GAL.MAX_PDF if GAL.art_erkennen(stueck[:16]) == "pdf" else GAL.MAX_BILD
                SP.pruefen(DATEN, min(gesamt, max_b) * 2)   # erst die Platte (klarere Meldung), dann die Grenze der Galerie
                if GALERIE.belegt() + min(gesamt, max_b) > galerie_grenze():
                    raise M.Meldung("gal_voll", gb=SP.gb(galerie_grenze()))
            else:
                max_b = GAL.MAX_PDF
        hochladen.teil(str(d.get("kennung", "")), nr, stueck, gesamt=gesamt, max_bytes=max_b)
        if not d.get("fertig"):
            return {}
        return self.upload_fertig(d)

    def post_mediathek_datei(self, p, d):
        # seit 0.72: Datei bearbeiten
        mt_aendern(d)
        self.protokoll_detail = {"text": str(d.get("name") or d.get("id"))[:60]}
        return dict(mt_katalog(), einstellungen=einst_aussen())

    def post_mediathek_loeschen(self, p, d):
        namen = {r["id"]: r["name"] for r in mt_katalog()["dateien"]}
        if str(d.get("id")) not in namen:
            raise M.Meldung("mt_unbekannt")
        self.protokoll_detail = {"text": namen[str(d["id"])][:60]}
        mt_loeschen(str(d["id"]))
        return dict(mt_katalog(), einstellungen=einst_aussen())

    def post_mediathek_zur_galerie(self, p, d):
        ids = [str(x) for x in (d.get("ids") or [])[:GAL.MAX_EINTRAEGE] if MT.H.fullmatch(str(x))]
        n = mt_zur_galerie(ids, str(d.get("ordner", "")))
        self.protokoll_detail = {"text": str(n)}
        return dict(mt_katalog(), anzahl=n, galerie=galerie_stand())

    def post_mediathek_umwandlung_verwerfen(self, p, d):
        UMWANDLER.verwerfen(str(d.get("id", "")))
        return mt_katalog()

    def post_medien_loeschen(self, p, d):
        with mt_sperre:                              # Audit D1
            alle = einst()["medien"]
            weg = next((m for m in alle if m["id"] == d.get("id")), None)
            if not weg:
                raise M.Meldung("med_unbekannt")
            rest = [m for m in alle if m["id"] != weg["id"]]
            zustand["einstellungen"] = E.speichern(E.zusammenfuehren(einst(), {"medien": rest}))
        if not any(m["datei"] == weg["datei"] for m in rest):
            try:
                os.remove(os.path.join(MEDIEN, weg["datei"]))
            except OSError:
                pass
        return {"einstellungen": einst_aussen()}

    def post_bilder(self, p, d):
        return {"bild": bild_speichern(d.get("daten", ""))}

    def post_einspieler_x_jetzt(self, p, d):
        m = re.fullmatch(r"/api/einspieler/([a-z0-9]{4,12})/jetzt", p)
        if m:                                     # zum Testen sofort zeigen (die TV-Seiten holen es mit den nächsten Daten)
            if m.group(1) not in zustand.get("einspieler", {}):
                einspieler_neu.set()
                raise M.Meldung("ep_nicht_bereit")
            zustand["einspieler_jetzt"] = {"id": m.group(1), "nr": int(time.time()), "bis": time.time() + 40}
            return {}


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/galerie/zeitleiste'], 0, 'get_galerie_zeitleiste'),   # seit 0.74
    ('POST', 'exakt', ['/api/galerie/eintrag'], 0, 'post_galerie_eintrag'),   # seit 0.73
    ('GET', 'exakt', ['/api/mediathek'], 8, 'get_mediathek'),
    ('GET', 'exakt', ['/api/galerie'], 9, 'get_galerie'),
    ('GET', 'exakt', ['/api/galerie/ordner'], 10, 'get_galerie_ordner'),
    ('GET', 'exakt', ['/api/einspieler'], 23, 'get_einspieler'),
    ('POST', 'exakt', ['/api/galerie/abgleichen'], 17, 'post_galerie_abgleichen'),
    ('POST', 'exakt', ['/api/galerie/ordner'], 18, 'post_galerie_ordner'),
    ('POST', 'exakt', ['/api/galerie/loeschen', '/api/galerie/ordnen', '/api/galerie/umbenennen'], 19, 'post_galerie_loeschen'),
    ('POST', 'exakt', ['/api/medien/teil'], 20, 'post_medien_teil'),
    ('POST', 'exakt', ['/api/mediathek/datei'], 21, 'post_mediathek_datei'),
    ('POST', 'exakt', ['/api/mediathek/loeschen'], 22, 'post_mediathek_loeschen'),
    ('POST', 'exakt', ['/api/mediathek/zur-galerie'], 23, 'post_mediathek_zur_galerie'),
    ('POST', 'exakt', ['/api/mediathek/umwandlung-verwerfen'], 24, 'post_mediathek_umwandlung_verwerfen'),
    ('POST', 'exakt', ['/api/medien/loeschen'], 25, 'post_medien_loeschen'),
    ('POST', 'exakt', ['/api/bilder'], 60, 'post_bilder'),
    ('POST', 'regex', ['/api/einspieler/([a-z0-9]{4,12})/jetzt'], 59, 'post_einspieler_x_jetzt'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_speicherorte import abgleich, abgleich_jetzt, abgleich_status   # noqa: E402
from api_playlists import pl_folien, pl_zeitleiste   # noqa: E402
from kern import einst_sperre as mt_sperre   # noqa: E402  seit 0.92.1 dieselbe Sperre wie alle Einstellungen (Audit D1)
from kern import einst_sperre, BILDER, ORTE, einspieler_neu, einst, einst_aussen, zustand   # noqa: E402
from kette import fernseher_reste_entfernen   # noqa: E402
from tvseite import datei_mit_range   # noqa: E402
