# SignageCast – Datendienst: Speicherorte und der Abgleich verknüpfter Galerie-Ordner.
# Teil des Datendienstes (seit 0.72.2 aus dienst.py herausgelöst, Inhalt unverändert). Die Teile nutzen gegenseitig
# ihre Namen – die Importe dafür stehen am Dateiende, damit sich die Teile im Kreis importieren dürfen.
import base64, json, os, re, secrets, threading, time
from streams import DATEN
import galerie as GAL
import jsondatei as JD
import medien as MED
import meldung as M
import speicher as SP
import speicherorte as SO
import usbspeicher as USBS


# ---------- Abgleich mit Speicherorten (seit 0.48) ----------
# Ein Galerie-Ordner kann mit einem Ordner eines Speicherorts verknüpft sein (einst galerie.ordner[].quelle). Alle
# intervall_min Minuten: Liste holen, neue/geänderte Dateien (Größe oder Änderungszeit anders) holen und wie hochgeladene
# übernehmen, Verschwundene (loeschen=True) aus dem Ordner nehmen, Reihenfolge nach Dateinamen. Von Hand hochgeladene
# Bilder bleiben unberührt (hinten). Ist der Speicherort nicht erreichbar, bleibt alles, wie es ist.
# Stand je Ordner in abgleich.json: {rel: {"g": Größe, "z": Zeit, "id": Prüfsumme oder None, "f": Fehlerkennung}}.
ABGLEICH_DATEI = os.path.join(DATEN, "abgleich.json")
GAL_ENDUNGEN = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".pdf")
abgleich = {"galerie": {}}
abgleich_jetzt = threading.Event()


def abgleich_laden():
    try:
        with open(ABGLEICH_DATEI) as f:
            d = json.load(f)
        if isinstance(d.get("galerie"), dict):
            abgleich["galerie"] = d["galerie"]
    except (OSError, ValueError, AttributeError):
        pass
    for st in abgleich["galerie"].values():
        st.pop("laeuft", None)


def abgleich_speichern():
    JD.schreiben(ABGLEICH_DATEI, abgleich)


def speicherort_dateien(ort, rel, unterordner, endungen, tiefe=0):
    """[(relativer Pfad, Eintrag)] passender Dateien, Unterordner höchstens 3 Ebenen tief."""
    aus = []
    d = ORTE.ordner(ort, rel)
    if d["mehr"]:                                    # unvollständige Liste: lieber nichts löschen
        raise M.Meldung("so_zu_viele")
    for x in d["eintraege"]:
        r = (rel + "/" if rel else "") + x["name"]
        if x["ordner"]:
            if unterordner and tiefe < 3:
                aus += speicherort_dateien(ort, r, True, endungen, tiefe + 1)
        elif x["name"].lower().endswith(endungen):
            aus.append((r, x))
    return aus


def galerie_abgleichen(o):
    q, oid = o["quelle"], o["id"]
    st = abgleich["galerie"].setdefault(oid, {})
    sig = f'{q["ort"]}:{q["pfad"]}:{q["unterordner"]}'
    dateien = st.setdefault("dateien", {})
    if st.get("quelle") != sig:                      # neu verknüpft: Übernommenes der alten Verknüpfung wieder heraus
        if st.get("quelle") and q["loeschen"]:
            GALERIE.loeschen(oid, {v["id"] for v in dateien.values() if v.get("id")})
        dateien.clear()
        st["quelle"] = sig
    st.update(laeuft=True, jetzt=False)
    neu = weg = 0
    hinweis = None
    try:
        alle = speicherort_dateien(q["ort"], q["pfad"], q["unterordner"], GAL_ENDUNGEN)
        alle.sort(key=lambda x: x[0].lower())
        vorhanden = {rel for rel, _ in alle}
        if len(alle) > GAL.MAX_EINTRAEGE:
            hinweis = M.als_dict(M.Meldung("so_abgleich_viele", n=GAL.MAX_EINTRAEGE))
            alle = alle[:GAL.MAX_EINTRAEGE]
        ids_jetzt = {e["id"] for e in GALERIE.liste(oid)}
        for rel, x in alle:
            alt = dateien.get(rel)
            if alt and alt["g"] == x["groesse"] and alt["z"] == x["zeit"] and (alt.get("id") in ids_jetzt or alt.get("f")):
                continue                             # unverändert (oder schon einmal als unbrauchbar erkannt)
            tmp = os.path.join(DATEN, f".abgleich-{secrets.token_hex(4)}")
            try:
                SP.pruefen(DATEN, x["groesse"] * 3)
                if GALERIE.belegt() + x["groesse"] > galerie_grenze():
                    raise M.Meldung("gal_voll", gb=SP.gb(galerie_grenze()))
                ORTE.kopieren(q["ort"], rel, tmp, GAL.MAX_PDF)
                e = GALERIE.hinzufuegen(oid, tmp, rel.rsplit("/", 1)[-1], galerie_grenze())
            except M.Meldung as ex:
                if ex.code in ("sp_voll", "gal_voll", "gal_viele") or ex.code.startswith("so_") and ex.code not in ("so_gross", "so_fehlt"):
                    raise                            # betrifft alle übrigen auch – später wieder versuchen
                dateien[rel] = {"g": x["groesse"], "z": x["zeit"], "id": None, "f": ex.code}
                continue
            finally:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            if alt and alt.get("id") and alt["id"] != e["id"] and not any(v.get("id") == alt["id"] for k, v in dateien.items() if k != rel):
                GALERIE.loeschen(oid, [alt["id"]])   # Datei wurde am Speicherort geändert: alte Fassung heraus
            dateien[rel] = {"g": x["groesse"], "z": x["zeit"], "id": e["id"]}
            neu += 1
            st["neu"] = neu                          # Fortschritt für die Verwaltung
            time.sleep(0.05)                         # anderen Anfragen Luft lassen
        for rel in [r for r in dateien if r not in vorhanden]:
            alt = dateien.pop(rel)
            if q["loeschen"] and alt.get("id") and not any(v.get("id") == alt["id"] for v in dateien.values()):
                weg += GALERIE.loeschen(oid, [alt["id"]])
        if neu or weg:
            GALERIE.ordnen(oid, [dateien[rel]["id"] for rel, _ in alle if (dateien.get(rel) or {}).get("id")])
            SP.neu_zaehlen()
        st.update(zeit=int(time.time()), fehler_m=None, hinweis_m=hinweis, neu=neu, weg=weg,
                  anzahl=sum(1 for v in dateien.values() if v.get("id")), unbrauchbar=sum(1 for v in dateien.values() if v.get("f")))
    except Exception as ex:
        if neu or weg:
            SP.neu_zaehlen()
        st.update(zeit=int(time.time()), fehler_m=M.als_dict(ex), neu=neu, weg=weg)
    finally:
        st["laeuft"] = False
        abgleich_speichern()


def abgleich_schleife():
    abgleich_laden()
    time.sleep(30)
    while True:
        try:
            ordner = einst()["galerie"]["ordner"]
            for oid in [k for k in abgleich["galerie"] if not any(o["id"] == k and o.get("quelle") for o in ordner)]:
                abgleich["galerie"].pop(oid, None)   # Verknüpfung gelöst oder Ordner gelöscht: Übernommenes bleibt
            for o in ordner:
                q, st = o.get("quelle"), abgleich["galerie"].get(o["id"]) or {}
                if q and (st.get("jetzt") or time.time() - st.get("zeit", 0) >= q["intervall_min"] * 60):
                    galerie_abgleichen(o)
        except Exception as ex:
            print("Abgleich:", repr(ex), flush=True)
        abgleich_jetzt.wait(30)
        abgleich_jetzt.clear()


def abgleich_status(oid):
    st = abgleich["galerie"].get(oid)
    return {k: st.get(k) for k in ("zeit", "fehler_m", "hinweis_m", "neu", "weg", "anzahl", "unbrauchbar", "laeuft", "jetzt")} if st else None


def usb_lage():
    """Seit 0.87: USB-Datenträger für die Verwaltung – möglich (nur direkt auf einem Rechner) und angeschlossene."""
    return {"moeglich": USBS.moeglich(), "geraete": USBS.zustand()["geraete"] if USBS.moeglich() else []}


class SpeicherorteRouten:
    """Routen der Verwaltungs-API (Teil von Bearbeiter, siehe http_basis.py)."""

    def get_speicherorte(self, pfad, q):
        # seit 0.48 – Passwörter nur als ••••
        return self.antwort(200, {"ok": True, "orte": ORTE.aussen(), "smb": SO.smb_verfuegbar(), "lokal_wurzeln": SO.LOKAL_WURZELN,
                                  "container": CONTAINER})

    def get_speicherorte_usb(self, pfad, q):
        # seit 0.87: USB-Datenträger (eigene Route – die Antwort von /api/speicherorte bleibt, wie sie war)
        return self.antwort(200, {"ok": True, "usb": usb_lage()})

    def get_speicherorte_ordner(self, pfad, q):
        # Inhalt eines Ordners für den Dateidialog
        try:
            return self.antwort(200, dict(ORTE.ordner((q.get("ort") or [""])[0], (q.get("pfad") or [""])[0]), ok=True))
        except M.Meldung as ex:
            m = M.als_dict(ex)
            return self.antwort(200, {"ok": False, "fehler": str(ex), "code": m["code"], "p": m["p"]})

    def post_speicherorte(self, p, d):
        # seit 0.48: alle Speicherorte speichern (Passwort •••• = unverändert)
        ORTE.speichern(d.get("orte"))
        self.protokoll_detail = {"text": ", ".join(o["name"] for o in ORTE.orte)[:120] or "–"}
        return {"orte": ORTE.aussen()}

    def post_speicherorte_usb(self, p, d):
        # seit 0.87: angeschlossene USB-Datenträger neu suchen lassen (der Helfer läuft als root, hier nur der Auftrag)
        if not USBS.moeglich():
            raise M.Meldung("so_usb_nicht")
        seit = int(time.time())
        USBS.auftrag(ORTE.orte, suchen=True)
        USBS.warten(seit)
        return {"usb": usb_lage(), "orte": ORTE.aussen()}

    def post_speicherorte_pruefen(self, p, d):
        return {"pruefung": ORTE.pruefen(str(d.get("id", ""))), "orte": ORTE.aussen()}

    def post_speicherorte_lesen(self, p, d):
        # kleine Datei für einen Dateidialog der Verwaltung (Base64)
        rel = SO.rel_pfad(d.get("pfad"))
        roh = ORTE.lesen(str(d.get("ort", "")), rel, SO_LESEN_MAX, DATEN)
        return {"name": rel.rsplit("/", 1)[-1], "daten": base64.b64encode(roh).decode()}

    def post_speicherorte_holen(self, p, d):
        # große Datei direkt auf den Server holen (Galerie, Medien, PDF)
        zweck, ort, rel = str(d.get("zweck", "")), str(d.get("ort", "")), SO.rel_pfad(d.get("pfad"))
        oid = str(d.get("ordner", ""))
        if zweck == "galerie":
            if oid not in {o["id"] for o in einst()["galerie"]["ordner"]}:
                raise M.Meldung("gal_ordner")
            max_b = GAL.MAX_PDF
        elif zweck in ("medien", "pdf", "mediathek"):
            max_b = GAL.MAX_PDF if zweck == "pdf" else MED.MAX_DATEI
        else:
            raise M.Meldung("so_typ")
        info = ORTE.info(ort, rel)
        if info["ordner"] or not rel:
            raise M.Meldung("so_typ")
        if info["groesse"] > max_b:
            raise M.Meldung("so_gross", mb=max_b // 2 ** 20)
        SP.pruefen(DATEN, info["groesse"] * 2)
        if zweck == "galerie" and GALERIE.belegt() + info["groesse"] > galerie_grenze():
            raise M.Meldung("gal_voll", gb=SP.gb(galerie_grenze()))
        os.makedirs(MEDIEN, exist_ok=True)
        tmp = os.path.join(MEDIEN, f".speicherort-{os.urandom(4).hex()}")
        ORTE.kopieren(ort, rel, tmp, max_b)
        name = rel.rsplit("/", 1)[-1]
        if zweck == "mediathek":
            return self.upload_fertig(dict({k: d[k] for k in ("videofenster", "galerien", "tags", "ab", "bis") if k in d},
                                           kennung=hochladen.uebernehmen(tmp, max_b), zweck="mediathek",
                                           name=re.sub(r"\.[^.]+$", "", name)))
        return self.upload_fertig({"kennung": hochladen.uebernehmen(tmp, max_b), "zweck": "" if zweck == "medien" else zweck,
                                   "ordner": oid, "name": name if zweck != "medien" else re.sub(r"\.[^.]+$", "", name)})


# Routen: (Methode, Art, Pfad oder Muster, Platz in der ursprünglichen Kette, Bearbeiter-Methode)
ROUTEN = [
    ('GET', 'exakt', ['/api/speicherorte'], 6, 'get_speicherorte'),
    ('GET', 'exakt', ['/api/speicherorte/ordner'], 7, 'get_speicherorte_ordner'),
    ('GET', 'exakt', ['/api/speicherorte/usb'], 7, 'get_speicherorte_usb'),
    ('POST', 'exakt', ['/api/speicherorte'], 13, 'post_speicherorte'),
    ('POST', 'exakt', ['/api/speicherorte/pruefen'], 14, 'post_speicherorte_pruefen'),
    ('POST', 'exakt', ['/api/speicherorte/usb'], 14, 'post_speicherorte_usb'),
    ('POST', 'exakt', ['/api/speicherorte/lesen'], 15, 'post_speicherorte_lesen'),
    ('POST', 'exakt', ['/api/speicherorte/holen'], 16, 'post_speicherorte_holen'),
]


# Namen aus den anderen Teilen des Datendienstes – erst hier, damit sich die Teile gegenseitig nutzen können
from api_medien import GALERIE, MEDIEN, galerie_grenze, hochladen   # noqa: E402
from kern import CONTAINER, ORTE, SO_LESEN_MAX, einst   # noqa: E402
