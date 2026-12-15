// SignageCast – Live-Video der TV-Seite.
// - Rotation: Stream Nr. ⌊Sekunde des Tages / Takt⌋ mod Anzahl; ein Stream bleibt für seinen ganzen Takt fest.
// - "Jetzt zeigen" aus der Verwaltung (vorrang) hat für einen Takt Vorrang.
// - Offizieller YouTube-Einbettungsplayer, intern 1920x1080 (YouTube wählt die Stufe nach der Playergröße), verkleinert.
// - Qualität: Statusmeldungen des Players (enablejsapi). Startet nicht, puffert, Bild steht, Fehler oder läuft
//   länger als erlaubt unter der Mindeststufe (obwohl mehr angeboten wird) -> Strike, lokal überspringen, sofort weiter.
//   Geschützte Streams werden nie wegen Auflösung übersprungen. Regeln kommen aus den Einstellungen (daten.regeln).
// - Allgemeine Störung (seit 0.31.1): fallen 3 verschiedene Streams binnen 10 min aus demselben Grund durch, liegt es
//   nicht an den Streams (z. B. liefert YouTube überall nur 360p). Dann keine Strikes mehr (der Datendienst nimmt die
//   der Serie zurück); bei „aufloesung“ läuft der Stream weiter statt weiterzuschalten. Vorbei, sobald ein Stream wieder
//   die Mindeststufe erreicht bzw. eine Minute ohne Problem läuft.
// - Mehrere Fernseher: versatz (Nummer des Fernsehers) verschiebt die Reihenfolge, damit nicht alle dasselbe zeigen.
// - Ton: nur bei ton = "tiere" mit Originalton (Lautstärke aus den Einstellungen), sonst stumm.
// - Einspieler (z. B. tagesschau in 100 Sekunden): zur eingestellten Minute unterbricht der Beitrag die Rotation und läuft
//   ganz durch (MP4 als <video> oder YouTube-Video), danach geht es normal weiter. Mit Ton pausiert solange das Radio
//   (Ereignisse "einspieler-start"/"einspieler-ende" an die Seite). Keine Strikes während eines Einspielers.
// - Eigene Medien (seit 0.15): Bilder (für ihre Anzeigedauer) und Videos (ganz) laufen als Einschub wie Einspieler –
//   Quelle je Fernseher „medien“ (nur eigene Medien im Kreis) oder „gemischt“ (bei jedem N-ten Stream-Wechsel ein Medium).
// - Internet weg (seit 0.38, daten.offline vom Datendienst): keine Live-Kameras und keine Einspieler aus dem Netz,
//   stattdessen alle eigenen Medien im Kreis (ersatz.medien) oder – ohne Medien – ein ruhiges Bild passend zur Tageszeit
//   (ersatz.bild, liegt lokal). Keine Fehlermeldung am Fernseher, keine Strikes. Ist das Netz zurück, geht es normal weiter.
//   Seit 0.81 laufen Einspieler aus Playlists auch offline (ihre Dateien liegen lokal bzw. in der Offline-Kopie des
//   Players): ist einer fällig, kommt er vor dem nächsten eigenen Medium; Einspieler aus dem Netz bleiben offline aus.
// Zeit: Abweichung zur Zeitquelle (NTP, vom Datendienst gemessen) und optionale Zeitzone – für Uhr, Takt, Einspieler
const ZEIT = { abweichung: 0, zone: null };
function jetztMs() { return Date.now() + ZEIT.abweichung; }
function ortszeit() {
  const d = new Date(jetztMs());
  if (!ZEIT.zone) return { h: d.getHours(), m: d.getMinutes(), s: d.getSeconds(), tag: d.toDateString(), d };
  const t = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: ZEIT.zone, hour12: false, year: "numeric", month: "2-digit",
    day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }).formatToParts(d).map((x) => [x.type, x.value]));
  return { h: Number(t.hour) % 24, m: Number(t.minute), s: Number(t.second), tag: `${t.year}-${t.month}-${t.day}`, d };
}

const STUFEN = ["tiny", "small", "medium", "large", "hd720", "hd1080", "hd1440", "hd2160", "highres"];
const PRUEFUNG = { startetNichtS: 30, puffertS: 15, stehtS: 20, startMeldenS: 30, endeVorWechselS: 20 };
const ALLGEMEIN = { anzahl: 3, fensterS: 600, sperreS: 300, erneutS: 300, gutS: 60 };

// Wiedergabebericht (seit 0.84, siehe seite.js: SC_WG): das Videofenster ist eine Stelle („vf“) – was dort lief.
const wgDatei = (u) => (window.SC_WG ? window.SC_WG.datei(u) : null);
const wgStart = (d, n, a, soll) => { if (window.SC_WG) window.SC_WG.start("vf", d, n, a, soll || undefined); };
const wgEnde = (voll) => { if (window.SC_WG) window.SC_WG.ende("vf", voll); };

class LivePlayer {
  constructor(box, texte) {
    this.box = box;
    this.texte = texte;
    box.innerHTML = '<div class="leer"></div><div class="leiste live"></div><div class="leiste naechstes"></div>';
    this.live = box.querySelector(".live");
    this.naechstes = box.querySelector(".naechstes");
    this.leer = box.querySelector(".leer");
    this.streams = [];
    this.vorrang = null;
    this.versatz = 0; this.ton = "aus"; this.lautstaerke = 70;
    this.einspielerListe = []; this.einspieler = null; this.gespielt = {}; this.video = null;
    this.medien = []; this.medienModus = "youtube"; this.medienAlle = 3; this.medienPos = 0; this.slotZaehler = 0; this.zaehlSlot = null;
    this.regeln = { takt_s: 180, mindeststufe: "hd720", schlecht_s: 20, sperre_s: 7200 };
    this.gesperrt = {};
    this.serie = []; this.allgemein = null;   // letzte Strikes {id, grund, zeit}; allgemeine Störung {grund, gemeldet}
    this.fest = null; this.festSlot = null; this.id = null; this.frame = null; this.z = null;
    this.aus = false;                       // Baustein versteckt (Bedingung) -> kein Video laden, spart Rechenzeit
    this.empfang = (e) => this.nachricht(e);
    window.addEventListener("message", this.empfang);
    this.uhr = setInterval(() => this.tick(), 1000);
    // Durchsage (seit 0.19): Tierton solange leiser
    this.dsStart = () => { this.durchsage = true; this.tonSetzen(); };
    this.dsEnde = () => { this.durchsage = false; this.tonSetzen(); };
    window.addEventListener("durchsage-start", this.dsStart);
    window.addEventListener("durchsage-ende", this.dsEnde);
  }

  setze(d) {
    this.streams = Array.isArray(d.streams) ? d.streams : [];
    this.vorrang = d.vorrang && d.vorrang.bis * 1000 > Date.now() ? d.vorrang : null;
    if (d.regeln) this.regeln = d.regeln;
    // Störung, die der Datendienst kennt (z. B. vor einem Neustart der Seite gemeldet), übernehmen
    if (d.allgemein && !this.allgemein) this.allgemein = { grund: d.allgemein.grund, gemeldet: Date.now() };
    this.versatz = d.versatz || 0;
    this.einspielerListe = Array.isArray(d.einspieler) ? d.einspieler : [];
    this.medien = Array.isArray(d.medien) ? d.medien : [];
    this.medienModus = d.medien_modus || "youtube"; this.medienAlle = d.medien_alle || 3;
    this.offline = !!d.offline; this.ersatz = d.ersatz || null;
    ZEIT.abweichung = d.zeit_abweichung_ms || 0;
    ZEIT.zone = d.zeitzone || null;
    const j = d.einspieler_jetzt;               // „Jetzt zeigen“ aus der Verwaltung
    if (j && !this.gespielt["jetzt " + j.nr] && !this.einspieler) {
      const e = this.einspielerListe.find((x) => x.id === j.id);
      this.gespielt["jetzt " + j.nr] = 1;
      if (e) this.einspielerStarten(e);
    }
    const ton = d.ton || "aus", laut = d.lautstaerke ?? 70;
    if (ton !== this.ton || laut !== this.lautstaerke) { this.ton = ton; this.lautstaerke = laut; this.tonSetzen(); }
  }

  befehl(func, args) {
    if (this.frame && this.frame.contentWindow)
      this.frame.contentWindow.postMessage(JSON.stringify({ event: "command", func, args: args || [] }), "*");
  }

  tonSetzen() {
    if (this.einspieler) return;
    if (this.durchsage) { this.befehl("setVolume", [Math.min(this.lautstaerke, 15)]); return; }
    if (this.ton === "tiere") { this.befehl("unMute"); this.befehl("setVolume", [this.lautstaerke]); }
    else this.befehl("mute");
  }

  gut(stufe) { return STUFEN.indexOf(stufe) >= STUFEN.indexOf(this.regeln.mindeststufe); }

  // Fälliger Einspieler: Minute passt, in den ersten 50 s der Minute, im Zeitfenster, für diese Minute noch nicht gespielt
  faelligPruefen(nurLokal = false) {      // ohne „gespielt“ zu markieren
    const merk = this.gespielt; this.gespielt = Object.assign({}, merk);
    const e = this.faellig(nurLokal); this.gespielt = merk; return !!e;
  }

  faellig(nurLokal = false) {               // nurLokal (offline, seit 0.81): nur Einspieler aus Playlists
    const o = ortszeit(), hhmm = String(o.h).padStart(2, "0") + ":" + String(o.m).padStart(2, "0");
    if (o.s >= 50) return null;
    for (const e of this.einspielerListe) {
      if (nurLokal && e.art !== "playlist") continue;
      const drin = e.von <= e.bis ? hhmm >= e.von && hhmm <= e.bis : hhmm >= e.von || hhmm <= e.bis;
      const schluessel = `${e.id} ${o.tag} ${hhmm}`;
      if (e.minuten.includes(o.m) && drin && !this.gespielt[schluessel]) { this.gespielt[schluessel] = 1; return e; }
    }
    return null;
  }

  // Einspieler starten; seit 0.74 kann er eine Playlist sein: ihre Folien laufen als Kette nacheinander (Bild für seine
  // Dauer, Video ganz), erst nach der letzten gilt der Einspieler als zu Ende.
  einspielerStarten(e) {
    if (e.art === "playlist") {
      if (!(e.folien || []).length) return;
      this.einspieler = { kette: e.folien.slice(1), knr: 0, kid: e.id, kname: e.name, kton: e.ton, ton: e.ton, start: Date.now() };
      this.ketteGlied(e.folien[0]);
    } else {
      this.einspieler = { ...e, start: Date.now() };
      wgStart(e.art === "playlist" ? null : "einspieler:" + e.id, e.name, "einspieler", e.art === "bild" ? e.dauer_s : 0);
    }
    window.dispatchEvent(new CustomEvent("einspieler-start", { detail: { ton: e.ton } }));
  }

  ketteGlied(f) {                           // nächstes Glied einer Playlist als Einspieler
    const k = this.einspieler;
    Object.assign(k, { id: `${k.kid}-${k.knr}`, name: k.kname, art: f.art === "bild" ? "bild" : "video", url: f.url, dauer_s: f.dauer_s,
                       start: Date.now() });
    wgStart(wgDatei(f.url), f.name || k.kname, "einspieler", f.art === "bild" ? f.dauer_s : 0);   // seit 0.84: jedes Glied
  }

  einspielerEnde() {
    if (!this.einspieler) return;
    const k = this.einspieler;
    // seit 0.84: Wiedergabebericht – ein Video gilt als vollständig, wenn es bis (fast) zum Ende lief; ein Bild nach seiner Dauer
    wgEnde(this.video && this.video.duration > 0 ? this.video.currentTime >= this.video.duration - 1.5 : undefined);
    if (k.kette && k.kette.length) {         // Playlist: nächstes Glied statt Ende
      if (this.video) { this.video.remove(); this.video = null; }
      if (this.frame) { this.frame.remove(); this.frame = null; }
      clearInterval(this.einspielerWache);
      k.knr++;
      this.ketteGlied(k.kette.shift());
      this.id = null;
      return;
    }
    const ton = this.einspieler.ton;
    this.einspieler = null;
    clearInterval(this.einspielerWache);
    if (this.video) { this.video.remove(); this.video = null; }
    this.id = null;                         // Rotation lädt im nächsten tick neu
    window.dispatchEvent(new CustomEvent("einspieler-ende", { detail: { ton } }));
  }

  plan() {
    const jetzt = Date.now();
    const o = ortszeit();
    const sekTag = o.h * 3600 + o.m * 60 + o.s;
    const takt = this.regeln.takt_s || 180;
    const slot = Math.floor(sekTag / takt) + this.versatz * 7, rest = takt - (sekTag % takt);
    // frei: alles Zeigbare; wahl: was neu angekündigt werden darf – ohne „nachlauf“ (am Ort gerade dunkel geworden,
    // läuft nur noch, wenn er schon angekündigt war). Die Liste vom Datendienst enthält nur vorab geprüfte Streams.
    const frei = this.streams.filter((s) => !(this.gesperrt[s.video_id] > jetzt));
    const wahl = frei.filter((s) => !s.nachlauf);
    if (this.vorrang && !(this.gesperrt[this.vorrang.video_id] > jetzt)) {
      const rv = Math.max(0, Math.round((this.vorrang.bis * 1000 - jetzt) / 1000));
      const n = wahl.length ? wahl[(slot + 1) % wahl.length] : null;
      this.vormerken(n, wahl.length > 1 ? wahl[(slot + 2) % wahl.length] : null);
      return { aktuell: { video_id: this.vorrang.video_id, name: this.vorrang.name }, naechster: n, rest: rv };
    }
    if (!wahl.length && !frei.length) { this.fest = null; return { aktuell: null, naechster: null, rest }; }
    const gesperrtJetzt = this.fest && this.gesperrt[this.fest.video_id] > jetzt;
    const verfuegbar = (x) => x && frei.find((f) => f.video_id === x.video_id);
    if (!this.fest || this.festSlot !== slot || gesperrtJetzt) {
      // Angekündigten Stream nehmen, wenn er noch verfügbar ist – sonst wie bisher nach der Position im Takt
      // (die Liste kann sich bis zum Wechsel ändern: Strike, Sperre, Nacht am Ort, neue Streams)
      const angekuendigt = this.naechsterSlot === slot - 1 && !gesperrtJetzt ? verfuegbar(this.naechsterFest) : null;
      const aus = wahl.length ? wahl : frei;
      let i = slot % aus.length;
      if (this.fest && aus.length > 1 && aus[i].video_id === this.fest.video_id) i = (i + 1) % aus.length;
      this.fest = angekuendigt || aus[i]; this.festSlot = slot;
    }
    // Nächsten einmal je Takt festlegen und so ankündigen; fällt er weg, neu wählen (Anzeige stimmt dann sofort)
    if (this.naechsterSlot !== slot || !verfuegbar(this.naechsterFest) || (this.naechsterFest && this.naechsterFest.video_id === this.fest.video_id)) {
      const pos = wahl.findIndex((s) => s.video_id === this.fest.video_id);
      const n = wahl.length ? wahl[((pos >= 0 ? pos : slot) + 1) % wahl.length] : null;
      this.naechsterFest = n && n.video_id !== this.fest.video_id ? n : null;
      this.naechsterSlot = slot;
      const u = wahl.length > 2 ? wahl[((pos >= 0 ? pos : slot) + 2) % wahl.length] : null;
      this.vormerken(this.naechsterFest, u && u.video_id !== this.fest.video_id ? u : null);
    }
    return { aktuell: this.fest, naechster: this.naechsterFest, rest };
  }

  // Nächsten und übernächsten dem Datendienst melden (seit 0.31): er prüft sie vorab bei YouTube (live, einbettbar,
  // angebotene Auflösung). Fällt einer durch, ist er bei der nächsten daten.json (≤ 15 s) nicht mehr in der Liste
  // und plan() kündigt sofort einen anderen an – lange vor dem Wechsel. Nur bei Änderung melden.
  vormerken(n, u) {
    const ids = [n, u].filter(Boolean).map((x) => x.video_id);
    const k = ids.join(" ");
    if (!ids.length || k === this.gemeldet) return;
    this.gemeldet = k;
    melde("naechster", { video_ids: ids });
  }

  stoppen() {                               // Layout wird neu gebaut
    clearInterval(this.uhr);
    if (this.einspieler) { this.einspieler.kette = null; this.einspielerEnde(); }   // ganz enden, nicht nächstes Glied (Audit B8)
    window.removeEventListener("message", this.empfang);
    window.removeEventListener("durchsage-start", this.dsStart);   // sonst bleibt der alte Player im Speicher (Audit B12)
    window.removeEventListener("durchsage-ende", this.dsEnde);
    if (this.frame) { this.frame.remove(); this.frame = null; }
  }

  medienStart(liste) {                      // nächstes eigenes Medium als Einschub
    liste = liste || this.medien;
    const m = liste[this.medienPos++ % liste.length];
    const ton = m.art === "video" && this.ton === "tiere";
    this.einspieler = { id: "medium-" + m.id, name: m.name, art: m.art === "bild" ? "bild" : "video", url: m.url, ton,
                        dauer_s: m.dauer_s, medium: true, start: Date.now() };
    wgStart(wgDatei(m.url), m.name, "video", m.art === "bild" ? m.dauer_s : 0);           // seit 0.84: Datei im Videofenster
    window.dispatchEvent(new CustomEvent("einspieler-start", { detail: { ton } }));
  }

  // Internet weg: Ersatz statt Live-Kamera. true = tick ist fertig (Ersatzbild steht)
  ersatzTick() {
    const e = this.einspieler;
    if (e && !e.medium && (e.art === "youtube" || /^https?:/i.test(e.url || ""))) this.einspielerEnde();   // braucht das Netz
    const m = (this.ersatz && this.ersatz.medien) || [];
    if (!this.einspieler) {                            // seit 0.81: fälliger Einspieler aus einer Playlist vor dem nächsten Medium
      const f = this.faellig(true);
      if (f) this.einspielerStarten(f);
    }
    if (!this.einspieler && m.length) this.medienStart(m);
    if (this.einspieler) return false;                 // eigenes Medium läuft wie ein Einspieler (siehe unten)
    return this.ersatzBild();
  }

  // ruhiges Bild statt Video (offline oder „nur eigene Medien“ ohne Medien). true = tick ist fertig
  ersatzBild() {
    if (this.id !== "ersatz") {
      if (this.frame) { this.frame.remove(); this.frame = null; }
      if (this.video) { this.video.remove(); this.video = null; }
      this.id = "ersatz"; this.z = null;
    }
    const bild = this.ersatz && this.ersatz.bild;
    if (bild && this.ersatzUrl !== bild) { this.ersatzUrl = bild; this.leer.style.background = `#000 center / cover no-repeat url("${bild}")`; }
    this.leer.textContent = ""; this.leer.style.display = "flex";
    this.live.style.display = "none"; this.naechstes.style.display = "none";
    return true;
  }

  tick() {
    const T = this.texte();
    if (this.offline && !this.aus && this.ersatzTick()) return;
    if (!this.einspieler && !this.aus && this.medienModus === "medien" && this.medien.length && !this.faelligPruefen(this.offline)) this.medienStart();
    if (!this.einspieler && !this.aus) {               // offline (seit 0.81) nur Einspieler aus Playlists
      const e = this.faellig(this.offline);
      if (e) this.einspielerStarten(e);
    }
    if (this.einspieler) {
      const e = this.einspieler, laeuft = Date.now() - e.start;
      if (e.art === "bild" && laeuft > e.dauer_s * 1000) { this.einspielerEnde(); return; }   // Bild: Anzeigedauer vorbei
      if (laeuft > (e.medium ? (e.dauer_s + 60) * 1000 : 10 * 60 * 1000)) this.einspielerEnde();   // Sicherheitsgrenze
      else {
        const kennung = "einspieler:" + this.einspieler.id;
        if (this.id !== kennung) this.ladeEinspieler(kennung);
        this.live.style.display = this.einspieler.medium ? "none" : "block";       // eigene Medien ohne Leiste
        this.live.textContent = `● ${this.einspieler.name}`;
        this.naechstes.style.display = "none";
        this.skaliere();
        if (this.einspieler.art === "youtube" && this.z && this.z.status === 0) this.einspielerEnde();   // Video zu Ende
        return;
      }
    }
    // nur eigene Medien, aber keine da (seit 0.61): ruhiges Bild statt „Gerade kein Live-Stream“
    if (this.medienModus === "medien" && !this.medien.length && !this.aus && this.ersatzBild()) return;
    const p = this.plan();
    // gemischt: bei jedem N-ten Wechsel des Streams zuerst ein eigenes Medium
    if (this.medienModus === "gemischt" && this.medien.length && p.aktuell && !this.aus && this.festSlot !== this.zaehlSlot) {
      this.zaehlSlot = this.festSlot;
      if (++this.slotZaehler % this.medienAlle === 0) { this.medienStart(); return; }
    }
    this.aktuell = p.aktuell;
    const id = p.aktuell && !this.aus ? p.aktuell.video_id : "";
    if (id !== this.id) this.lade(id);
    this.leer.textContent = T.keinStream;
    this.live.style.display = p.aktuell ? "block" : "none";
    if (p.aktuell) this.live.textContent = `● LIVE  ·  ${p.aktuell.name}`;
    this.naechstes.style.display = p.naechster ? "block" : "none";
    if (p.naechster) {
      const mm = Math.floor(p.rest / 60), ss = String(p.rest % 60).padStart(2, "0");
      this.naechstes.textContent = `⏱ ${mm}:${ss}  ·  ${T.naechstes}: ${p.naechster.name}`;
    }
    this.skaliere();
    this.pruefe(p.rest);
  }

  ladeEinspieler(kennung) {
    if (this.frame) { this.frame.remove(); this.frame = null; }
    if (this.video) { this.video.remove(); this.video = null; }
    this.id = kennung;
    this.leer.style.display = "none";
    const e = this.einspieler;
    if (e.art === "bild") {
      const b = document.createElement("img");
      b.className = "einspieler"; b.src = e.url; b.alt = "";
      b.addEventListener("error", () => this.einspielerEnde());
      this.box.insertBefore(b, this.box.firstChild);
      this.video = b;
    } else if (e.art === "video") {
      // Puffer: „vorab“ kommt schon als lokale Datei aus dem Container; bei „vorlauf“ erst starten, wenn so viele Sekunden
      // im Browser gepuffert sind (höchstens 30 s warten). Steht das Bild danach 20 s still, Einspieler abbrechen.
      const vorlauf = e.vorlauf_s || 0;
      const v = document.createElement("video");
      Object.assign(v, { src: e.url, autoplay: !vorlauf, preload: "auto", muted: !e.ton, playsInline: true });
      v.volume = Math.max(0, Math.min(1, this.lautstaerke / 100));
      v.className = "einspieler";
      v.addEventListener("ended", () => this.einspielerEnde());
      v.addEventListener("error", () => this.einspielerEnde());
      this.box.insertBefore(v, this.box.firstChild);
      this.video = v;
      const beginn = Date.now();
      let gestartet = !vorlauf, letzteZeit = -1, steht = 0;
      if (!vorlauf) v.play().catch(() => {});
      clearInterval(this.einspielerWache);
      this.einspielerWache = setInterval(() => {
        if (this.video !== v) { clearInterval(this.einspielerWache); return; }
        if (!gestartet) {
          const vorne = v.buffered.length ? v.buffered.end(v.buffered.length - 1) - v.currentTime : 0;
          if (vorne >= vorlauf || v.readyState >= 4 || Date.now() - beginn > 30000) { gestartet = true; v.play().catch(() => {}); }
          return;
        }
        if (v.currentTime !== letzteZeit) { letzteZeit = v.currentTime; steht = 0; return; }
        if (++steht >= 20) this.einspielerEnde();          // 20 s ohne Fortschritt: zurück zum Live-Video
      }, 1000);
    } else {
      this.z = { start: Date.now(), status: null, angemeldet: false };
      const f = document.createElement("iframe");
      f.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(e.video_id)}?autoplay=1&mute=${e.ton ? 0 : 1}&controls=0&rel=0&playsinline=1` +
              `&modestbranding=1&enablejsapi=1&origin=${encodeURIComponent(location.origin)}`;
      f.allow = "autoplay; encrypted-media; picture-in-picture";
      f.referrerPolicy = "strict-origin-when-cross-origin";
      f.addEventListener("load", () => { if (f.contentWindow) f.contentWindow.postMessage(JSON.stringify({ event: "listening", id: kennung, channel: "widget" }), "*"); });
      this.box.insertBefore(f, this.box.firstChild);
      this.frame = f;
    }
  }

  lade(id) {
    if (this.frame) { this.frame.remove(); this.frame = null; }
    if (this.video) { this.video.remove(); this.video = null; }
    this.id = id;
    this.z = { start: Date.now(), laeuft: false, puffer: 0, letzteZeit: null, letzteBewegung: Date.now(),
               qualitaet: null, angemeldet: false, status: null, stufe: null, startGemeldet: false, endeGemeldet: false,
               schlechtSeit: null, gutSeit: null };
    if (this.ersatzUrl) { this.ersatzUrl = null; this.leer.style.background = ""; }      // Ersatzbild (Internet weg) vorbei
    this.leer.style.display = id ? "none" : "flex";
    if (!id) return;
    const f = document.createElement("iframe");
    f.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(id)}?autoplay=1&mute=${this.ton === "tiere" ? 0 : 1}&controls=0&rel=0&playsinline=1` +
            `&modestbranding=1&enablejsapi=1&origin=${encodeURIComponent(location.origin)}`;
    f.allow = "autoplay; encrypted-media; picture-in-picture";
    f.referrerPolicy = "strict-origin-when-cross-origin";
    f.addEventListener("load", () => this.anmelden());
    this.box.insertBefore(f, this.box.firstChild);
    this.frame = f;
    this.skaliere();
  }

  skaliere() {
    if (!this.frame) return;
    const b = this.box.clientWidth, h = this.box.clientHeight;
    if (b && h) this.frame.style.transform = `scale(${b / 1920}, ${h / 1080})`;
  }

  anmelden() {
    if (this.frame && this.frame.contentWindow)
      this.frame.contentWindow.postMessage(JSON.stringify({ event: "listening", id: this.id, channel: "widget" }), "*");
    this.tonSetzen();
  }

  nachricht(e) {
    let host; try { host = new URL(e.origin).hostname; } catch (_) { return; }
    if (!/(^|\.)youtube(-nocookie)?\.com$/.test(host) || !this.frame || e.source !== this.frame.contentWindow) return;
    let d; try { d = typeof e.data === "string" ? JSON.parse(e.data) : e.data; } catch (_) { return; }
    const z = this.z; if (!z || !d) return;
    z.angemeldet = true;
    if (d.event === "onError") return this.einspieler ? this.einspielerEnde() : this.strike("fehler");
    const info = d.info && typeof d.info === "object" ? d.info : {};
    if (d.event === "onStateChange" && typeof d.info === "number") info.playerState = d.info;
    if (info.playerState !== undefined) z.status = info.playerState;
    if (info.currentTime !== undefined) {
      if (z.letzteZeit === null || info.currentTime > z.letzteZeit + 0.1) z.letzteBewegung = Date.now();
      z.letzteZeit = info.currentTime;
    }
    if (Array.isArray(info.availableQualityLevels) && info.availableQualityLevels.length) z.qualitaet = info.availableQualityLevels;
    if (typeof info.playbackQuality === "string") z.stufe = info.playbackQuality;
  }

  pruefe(rest) {
    const z = this.z; if (!this.id || !z || this.einspieler) return;
    const jetzt = Date.now(), alter = (jetzt - z.start) / 1000;
    const geschuetzt = !!(this.aktuell && this.aktuell.geschuetzt);
    if (!z.angemeldet && alter > 3 && alter < 15) this.anmelden();
    if (z.status === 1) z.laeuft = true;
    if (z.status === 3) z.puffer += 1;
    if (!z.angemeldet) return;
    if (this.allgemein) this.allgemeinPruefen(z, jetzt);
    const aufl = !(this.allgemein && this.allgemein.grund === "aufloesung");   // bei allgemeiner Störung nicht weiterschalten
    if (!z.laeuft && alter > PRUEFUNG.startetNichtS) return this.strike("startet_nicht");
    if (z.puffer > PRUEFUNG.puffertS) return this.strike("puffert");
    if (z.status === 1 && (jetzt - z.letzteBewegung) / 1000 > PRUEFUNG.stehtS) return this.strike("steht");
    // Läuft unter der Mindeststufe, obwohl mehr angeboten wird – nach schlecht_s am Stück weiter
    const angebotGut = z.qualitaet && z.qualitaet.some((q) => STUFEN.includes(q) && this.gut(q));
    if (aufl && !geschuetzt && z.laeuft && alter > 20 && z.qualitaet && !angebotGut) return this.strike("aufloesung");
    const unter = aufl && !geschuetzt && z.status === 1 && STUFEN.includes(z.stufe) && !this.gut(z.stufe) && angebotGut;
    z.schlechtSeit = unter ? (z.schlechtSeit || jetzt) : null;
    if (unter && (jetzt - z.schlechtSeit) / 1000 > this.regeln.schlecht_s) {
      if (!z.startGemeldet) { z.startGemeldet = true; this.meldeStufe("start"); }
      return this.strike("aufloesung");
    }
    if (z.laeuft && !z.startGemeldet && alter > PRUEFUNG.startMeldenS) { z.startGemeldet = true; this.meldeStufe("start"); }
    if (z.laeuft && z.startGemeldet && !z.endeGemeldet && rest > 0 && rest <= PRUEFUNG.endeVorWechselS) {
      z.endeGemeldet = true; this.meldeStufe("ende");
    }
  }

  meldeStufe(phase) {
    const z = this.z;
    const beste = (z.qualitaet || []).filter((q) => STUFEN.includes(q))
      .sort((a, b) => STUFEN.indexOf(b) - STUFEN.indexOf(a))[0] || "unknown";
    const stufe = STUFEN.includes(z.stufe) || z.stufe === "auto" ? z.stufe : "unknown";
    melde("qualitaet", { video_id: this.id, stufe, beste, phase });
  }

  allgemeinPruefen(z, jetzt) {
    const a = this.allgemein;
    // Ende erst nach gutS am Stück – YouTube beginnt oft hoch und stuft dann ab (so fing es am 2026-11-07 an)
    const gut = a.grund === "aufloesung" ? z.status === 1 && STUFEN.includes(z.stufe) && this.gut(z.stufe) : z.status === 1;
    z.gutSeit = gut ? (z.gutSeit || jetzt) : null;
    const ok = gut && (jetzt - z.gutSeit) / 1000 > ALLGEMEIN.gutS;
    if (ok) { this.allgemein = null; this.serie = []; melde("allgemein", { grund: a.grund, ende: true }); }
    else if (jetzt - a.gemeldet > ALLGEMEIN.erneutS * 1000) { a.gemeldet = jetzt; melde("allgemein", { grund: a.grund }); }
  }

  strike(grund) {
    const id = this.id; if (!id) return;
    const jetzt = Date.now();
    if (!this.allgemein) {
      this.serie = this.serie.filter((x) => jetzt - x.zeit < ALLGEMEIN.fensterS * 1000 && x.id !== id);
      this.serie.push({ id, grund, zeit: jetzt });
      const gleich = this.serie.filter((x) => x.grund === grund);
      if (gleich.length >= ALLGEMEIN.anzahl) {
        this.allgemein = { grund, gemeldet: jetzt };
        for (const x of gleich) delete this.gesperrt[x.id];      // die Serie war nicht ihre Schuld
        melde("allgemein", { grund });
        if (grund === "aufloesung") return;                        // weiterlaufen lassen
      }
    }
    if (this.allgemein && this.allgemein.grund === grund) {        // nur lokal kurz überspringen, kein Strike
      this.gesperrt[id] = jetzt + ALLGEMEIN.sperreS * 1000;
      if (this.vorrang && this.vorrang.video_id === id) this.vorrang = null;
      this.tick();
      return;
    }
    this.gesperrt[id] = jetzt + (this.regeln.sperre_s || 7200) * 1000;
    if (this.vorrang && this.vorrang.video_id === id) this.vorrang = null;
    melde("strike", { video_id: id, grund });
    this.tick();
  }
}

function melde(art, daten) {
  fetch(`/meldung/${art}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(daten) })
    .catch(() => {});
}
