// SignageCast – TV-Seite. Baut das Bild aus dem Layout des Fernsehers (Raster 48 x 27 à 40 px) und füllt die
// Bausteine mit Werten aus /daten.json?tv=<kennung> (alle 15 s). Live-Video über player.js, Radio über <audio>.
// Wechselt das Layout (Verwaltung oder Zeitplan), wird die Fläche neu gebaut – ohne Neustart des Streams.
const RASTER = 40;
const BILDER = { "sunny": "sunny", "clear-night": "clear-night", "partlycloudy": "partlycloudy", "cloudy": "cloudy",
  "exceptional": "cloudy", "fog": "fog", "rainy": "rainy", "pouring": "rainy", "lightning": "lightning",
  "lightning-rainy": "lightning", "hail": "snowy", "snowy": "snowy", "snowy-rainy": "snowy", "windy": "windy",
  "windy-variant": "windy" };
const SYMBOL = { "clear-night": "weather-night", "cloudy": "weather-cloudy", "exceptional": "alert-circle-outline",
  "fog": "weather-fog", "hail": "weather-hail", "lightning": "weather-lightning", "lightning-rainy": "weather-lightning-rainy",
  "partlycloudy": "weather-partly-cloudy", "pouring": "weather-pouring", "rainy": "weather-rainy", "snowy": "weather-snowy",
  "snowy-rainy": "weather-snowy-rainy", "sunny": "weather-sunny", "windy": "weather-windy", "windy-variant": "weather-windy-variant" };
const TEXTE = {
  de: { lage: { "clear-night": "Klare Nacht", "cloudy": "Bewölkt", "exceptional": "Außergewöhnlich", "fog": "Nebel",
          "hail": "Hagel", "lightning": "Gewitter", "lightning-rainy": "Gewitter, Regen", "partlycloudy": "Teilweise bewölkt",
          "pouring": "Starkregen", "rainy": "Regnerisch", "snowy": "Schnee", "snowy-rainy": "Schneeregen", "sunny": "Sonnig",
          "windy": "Windig", "windy-variant": "Windig, bewölkt" },
        feuchte: "Luftfeuchte", wind: "Wind", keinStream: "Gerade kein Live-Stream", naechstes: "Als Nächstes", wetterQuelle: "Wetterdaten: MET Norway", fernwartung: "Fernwartung aktiv",
        heute: "Heute", morgen: "Morgen", keineTermine: "Keine Termine", locale: "de-DE",
        bis: "bis", keineWarnung: "Keine Unwetterwarnung", dwd: "Quelle: Deutscher Wetterdienst", alarm: "Notfall",
        bew: { n: (n) => `${n.toLocaleString("de-DE")} Bewertungen`, auswahl: "Ausgewählte Bewertungen", besuch: "Besuch" } },
  en: { lage: { "clear-night": "Clear night", "cloudy": "Cloudy", "exceptional": "Exceptional", "fog": "Fog", "hail": "Hail",
          "lightning": "Thunderstorm", "lightning-rainy": "Thunderstorm, rain", "partlycloudy": "Partly cloudy",
          "pouring": "Pouring", "rainy": "Rainy", "snowy": "Snowy", "snowy-rainy": "Sleet", "sunny": "Sunny",
          "windy": "Windy", "windy-variant": "Windy, cloudy" },
        feuchte: "Humidity", wind: "Wind", keinStream: "No live stream right now", naechstes: "Up next", wetterQuelle: "Weather data: MET Norway", fernwartung: "Remote maintenance active",
        heute: "Today", morgen: "Tomorrow", keineTermine: "No events", locale: "en-GB",
        bis: "until", keineWarnung: "No weather warning", dwd: "Source: Deutscher Wetterdienst", alarm: "Emergency",
        bew: { n: (n) => `${n.toLocaleString("en-GB")} reviews`, auswahl: "Selected reviews", besuch: "Visited" } },
};
const FAKTOR = { uhr: 0.82, temperatur: 0.72, datum: 0.5, wetterlage: 0.6, feuchte: 0.5, wind: 0.5, sender: 0.5, text: 0.55, meldung: 0.42, countdown: 0.55 };
let T = TEXTE.de;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const zahl = (w, nachkomma) => {
  const n = Number(w);
  if (w === null || w === undefined || w === "" || isNaN(n)) return esc(w ?? "–");   // Text (z. B. HA-Zustand) landet per innerHTML – seit 0.92.1 maskiert (Audit S2)
  return n.toLocaleString(T.locale, { minimumFractionDigits: nachkomma, maximumFractionDigits: nachkomma });
};
const stellen = (einheit, wert) => (!einheit || einheit === "W" || einheit === "%" ? 0 : Math.abs(Number(wert)) >= 100 ? 0 : 1);

// Live-Vorschau im Layout-Designer (seit 0.55): Die Seite läuft dann in einem Fenster der Verwaltung (www/vorschau.html)
// und holt alles über deren Weg zum Dienst (Cockpit-Kanal bzw. /tvseite/ im Docker-Betrieb) – SC_VORSCHAU.adr baut die
// Adresse, SC_VORSCHAU.param ersetzt die Adresszeile. Normal (eigenes Fenster, Pi, Stream) ist A() wirkungslos.
const SCV = (() => { try { return window.parent !== window && window.parent.SC_VORSCHAU || null; } catch (_) { return null; } })();
const PARAM = new URLSearchParams(SCV ? SCV.param : location.search);
const A = (u) => (SCV && u && !/^(https?:|data:|blob:)/.test(u) ? SCV.adr(u.startsWith("/") ? u : "/" + u) : u);
// Zeitlimit für Abfragen (Audit B7): eine halboffene Verbindung hinge sonst ewig. Abbrechen nach der fertigen Antwort
// bewirkt nichts; AbortSignal.timeout fehlt älteren Fernsehern, AbortController vor Chromium 66 (dann ohne Zeitlimit wie bisher).
const html = (d, h) => { if (d._html !== h) { d.innerHTML = h; d._html = h; } };   // nur Geändertes ins DOM (Audit P9)
const frist = (ms) => { if (typeof AbortController !== "function") return undefined; const ab = new AbortController(); setTimeout(() => ab.abort(), ms); return ab.signal; };
const TV = PARAM.get("tv") || "tv";
// Vorschau eines bestimmten Layouts (seit 0.39, z. B. für die MCP-Schnittstelle): ?layout=<kennung> – nur Anzeige
const VORSCHAU_LAYOUT = PARAM.get("layout") || "";
const KETTE = PARAM.get("kette") === "1";      // seit 0.63: von der Stream-Kette geladen (tv-render.sh)
// Vorschaubild (seit 0.39, ?vorschau=1): kein YouTube und keine Daueranfrage – ein Headless-Browser soll schnell fertig werden
const VORSCHAU = PARAM.get("vorschau") === "1";
if (VORSCHAU) document.documentElement.classList.add("vorschau");
const ENTWURF = PARAM.get("entwurf") || "";
// Vorschau in der Verwaltung (Layout, Entwurf) und Vorschaubilder: ohne Logo beim Laden (blitzte sonst bei jeder Änderung auf)
if (VORSCHAU_LAYOUT || ENTWURF || VORSCHAU) { const l = document.getElementById("laden"); if (l) l.remove(); }
let daten = null, layoutJson = "", bausteine = [], player = null, seitenVersion = "";
// Wiedergabebericht (seit 0.84): was hier lief – Playlist-Einträge, Dateien im Videofenster, Einspieler (nie Live-Videos,
// Radio, Durchsagen, Aufrufe). Start, Dauer, vollständig; gepuffert im Browser (übersteht Verbindungsabbrüche) und jede
// Minute gebündelt an /wiedergabe – im Stream die Render-Kette an den Server, auf Pi/PC der Agent (puffert auch offline),
// bei Browser-Geräten der Server über den Anzeige-Schlüssel. Kanal und Gerät setzt der Server. Vorschau/Entwurf: nichts.
const WG = (() => {
  const aktiv = !SCV && !VORSCHAU && !VORSCHAU_LAYOUT && !ENTWURF, SCHLUESSEL = "sc-wiedergabe-" + TV, MAX = 5000;
  let liste = [];
  try { liste = JSON.parse(localStorage.getItem(SCHLUESSEL) || "[]"); } catch (_) { /* ohne Speicher: nur bis zum Neuladen */ }
  const merken = () => { try { localStorage.setItem(SCHLUESSEL, JSON.stringify(liste.slice(-MAX))); } catch (_) { /* egal */ } };
  // gebündelt (Audit P8): offline wächst die Liste bis 5000 Einträge (~0,5 MB) – dann nicht nach jeder Folie ganz schreiben
  let merkUhr = 0;
  const spaeter = () => { if (!merkUhr) merkUhr = setTimeout(() => { merkUhr = 0; merken(); }, 5000); };
  if (aktiv) addEventListener("pagehide", merken);   // Neuladen/Verlassen: nichts aus den letzten Sekunden verlieren
  const laufend = new Map();                   // Stelle (Baustein/Videofenster) -> {d, n, a, s, soll}
  const datei = (u) => ((/([0-9a-f]{16})/.exec(u || "") || [])[1] || null);
  function ende(stelle, voll) {
    const x = laufend.get(stelle);
    if (!x) return;
    laufend.delete(stelle);
    const t = (Date.now() - x.s) / 1000;
    if (t < 1) return;                         // nur kurz angetippt (Layoutwechsel): nicht zählen
    // vollständig: ausdrücklich (Video bis zum Ende) oder Bild/Seite für ihre ganze Dauer – sonst (unterbrochen) nicht
    liste.push({ d: x.d, n: x.n, a: x.a, k: TV, s: Math.floor(x.s / 1000), t: Math.round(t * 10) / 10,
                 v: voll !== undefined ? !!voll : x.soll ? t >= x.soll - 1.5 : false });
    if (liste.length > MAX) liste = liste.slice(-MAX);
    if (liste.length > 200) spaeter(); else merken();   // online klein (jede Minute versendet): sofort – kill kennt kein pagehide
  }
  function start(stelle, d, n, a, soll) {
    ende(stelle);
    if (aktiv && d) laufend.set(stelle, { d, n: String(n || "").slice(0, 80), a, s: Date.now(), soll });
  }
  let sendet = false;
  async function senden() {
    if (!liste.length || sendet) return;           // nur ein Versand zugleich (sonst Doppelte und Verlust)
    sendet = true;
    const teil = liste.slice(0, 200);
    try {
      const r = await fetch("/wiedergabe", { method: "POST", headers: { "Content-Type": "application/json" },
                                             body: JSON.stringify({ kanal: TV, eintraege: teil }), signal: frist(30000) });
      if (r.ok) { liste = liste.slice(teil.length); merken(); }   // 429 (gebremst) oder Fehler: alles bleibt für später
    } catch (_) { /* später noch einmal – nichts geht verloren */ } finally { sendet = false; }
  }
  if (aktiv) { setInterval(senden, 60000); setTimeout(senden, 15000); }
  const laenger = (stelle, s) => { const x = laufend.get(stelle); if (x && x.soll) x.soll += s; };   // nächste PDF-Seite
  return { start, ende, datei, laenger, laeuft: (stelle) => (laufend.get(stelle) || {}).d, alleEnden: () => [...laufend.keys()].forEach((k) => ende(k)) };
})();
window.SC_WG = WG;
const meldungen = {};                         // entity -> {wert, seit}

// ---------- Fläche aus dem Layout bauen ----------
function bauen(layout) {
  const f = $("flaeche");
  WG.alleEnden();                               // seit 0.84: neues Layout – was lief, endet hier
  for (const b of bausteine) if (b.stopp) b.stopp();          // Kameras/Webseiten sauber beenden
  if (window.Partikel) Partikel.alleStoppen();               // seit 0.91: Funken und Teilchen des alten Layouts
  schneeQ = null; schneeStufe = "";                           // seit 0.95: Schnee endet mit alleStoppen()
  STIMMUNG_FEHLER.clear();                                    // seit 0.93: neues Layout – jeder Clip bekommt eine neue Chance
  f.querySelectorAll(".baustein").forEach((b) => b.remove());
  if (player) { player.stoppen(); player = null; }
  bausteine = [];
  if (layout.schwarz) { f.className = ""; $("hg").style.background = "#000"; return; }
  const th = layout.thema || {};
  f.className = (th.schema || "dunkel") + (layout.hintergrund.art === "wetter" && layout.hintergrund.abdunkeln ? " abdunkeln" : "") +
                (th.karte && th.karte !== "weiss" ? " karte-" + th.karte : "");
  f.style.setProperty("--akzent", th.akzent || "#3d8cd0");
  // Schrift auf der Akzentfarbe: dunkel auf hellem Akzent, sonst weiß
  const ak = /^#([0-9a-f]{6})$/i.exec(th.akzent || "") ? parseInt(th.akzent.slice(1), 16) : 0x3d8cd0;
  f.style.setProperty("--akzent-text", (0.299 * (ak >> 16) + 0.587 * (ak >> 8 & 255) + 0.114 * (ak & 255)) > 160 ? "#111" : "#fff");
  f.style.setProperty("--schrift", th.schrift || "Roboto");
  for (const e of layout.elemente) {
    const d = document.createElement("div");
    // Ausrichtung "oben-links" usw.; alte Werte "links"/"mitte"/"rechts" = senkrecht mittig
    const [v, h] = (e.ausrichtung || "links").includes("-") ? e.ausrichtung.split("-") : ["mitte", e.ausrichtung || "links"];
    d.className = `baustein typ-${e.typ} v-${v} h-${h}${e.karte ? " karte" : ""}${e.gewicht ? " " + e.gewicht : ""}`;
    d.dataset.id = e.id;                    // seit 0.58: für die Warnungen im Designer
    if (e.schrift) d.style.fontFamily = `"${e.schrift}", var(--schrift), sans-serif`;
    if (e.textfarbe) { d.style.color = e.textfarbe; d.style.textShadow = "none"; }
    Object.assign(d.style, { left: e.x * RASTER + "px", top: e.y * RASTER + "px", width: e.w * RASTER - (e.karte && e.typ !== "video" ? 10 : 0) + "px",
                             height: e.h * RASTER - (e.karte && e.typ !== "video" ? 10 : 0) + "px" });
    if (e.typ === "flaeche") {
      const f = e.optionen.farbe || "#f0f0f0", a = (e.optionen.deckkraft ?? 100) / 100;
      d.style.background = `rgba(${parseInt(f.slice(1, 3), 16)}, ${parseInt(f.slice(3, 5), 16)}, ${parseInt(f.slice(5, 7), 16)}, ${a})`;
    }
    if (e.typ === "text") {
      if (e.optionen.laufband) {
        // Laufband: Text läuft von rechts nach links durch, Tempo nach Textlänge (ca. 120 px/s)
        d.classList.add("laufband");
        d.innerHTML = `<span>${esc(e.optionen.text)}</span>`;
      } else {
        d.textContent = e.optionen.text;
        if (e.h >= 3) d.classList.add("mehrzeilig");
      }
    }
    if (e.typ === "apiwert") d.innerHTML = (e.optionen.icon ? `<span class="mdi ${esc(e.optionen.icon)}"></span>` : "") +
      `<div>${e.optionen.name ? `<div class="name">${esc(e.optionen.name)}</div>` : ""}<div class="wert"></div></div>`;
    if (e.typ === "apiliste") {
      if (e.optionen.laufband) { d.classList.add("laufband"); d.innerHTML = "<span></span>"; }
      else d.innerHTML = (e.optionen.titel ? `<div class="titel">${esc(e.optionen.titel)}</div>` : "") + `<div class="zeilen"></div>`;
    }
    if (e.typ === "liste") d.innerHTML = (e.optionen.titel ? `<div class="titel">${esc(e.optionen.titel)}</div>` : "") +
      `<div class="zeilen sp${e.optionen.spalten || 1}${e.optionen.punkte ? " punkte" : ""}"></div>`;
    if (e.typ === "apibild") { d.innerHTML = `<img alt="">`; d.classList.add(e.optionen.anpassung === "fuellen" ? "fuellen" : "einpassen"); }
    if (e.typ === "anzeige") d.innerHTML = e.optionen.darstellung === "ampel"
      ? `<span class="lampe"></span><div><div class="name">${esc(e.optionen.name)}</div><div class="wert"></div></div>`
      : `<div class="kopf"><span class="name">${esc(e.optionen.name)}</span><span class="wert"></span></div><div class="spur"><div class="fuellung"></div></div>`;
    // seit 0.89: Google-Bewertungen – Namensnennung nach den Google-Richtlinien (Autor mit Bild, „Google Maps“ unverändert
    // und unübersetzt, Hinweis auf die Auswahl); QR-Code zum Ort auf Google Maps
    if (e.typ === "bewertungen") d.innerHTML = `<div class="kopf"><span class="titel"></span><span class="schnitt"></span></div>` +
      `<div class="bew"><div class="sterne"></div><div class="text"></div><div class="autor"><img alt="" hidden><span class="name"></span><span class="wann"></span></div></div>` +
      `<div class="fuss"><span class="maps" translate="no">Google Maps</span><span class="auswahl"></span></div><div class="qr" hidden></div>`;
    if (e.typ === "aufruf") d.innerHTML = (e.optionen.titel ? `<div class="titel">${esc(e.optionen.titel)}</div>` : "") + `<div class="aufrufe"></div>`;
    if (e.typ === "qrcode") d.innerHTML = `<div class="qr"></div>${e.optionen.beschriftung ? `<div class="beschriftung">${esc(e.optionen.beschriftung)}</div>` : ""}`;
    if (e.typ === "diagramm") d.innerHTML = `<div class="kopf"><span class="name">${esc(e.optionen.name)}</span><span class="wert"></span></div><div class="kurve"></div>`;
    if (e.typ === "webcam") d.classList.add(e.optionen.anpassung === "einpassen" ? "einpassen" : "fuellen");
    if (e.typ === "pdf") { d.innerHTML = `<img alt="">`; d.classList.add(e.optionen.anpassung === "fuellen" ? "fuellen" : "einpassen"); }
    if (e.typ === "galerie") {             // seit 0.45: zwei Folien zum Überblenden, je mit unscharfem Rand dahinter
      d.innerHTML = `<div class="folie"><div class="rand"></div><img alt=""><video muted playsinline preload="none"></video></div>`.repeat(2);   // Video seit 0.73
      d.classList.add(e.optionen.anpassung === "fuellen" ? "fuellen" : "einpassen");
      if (e.optionen.rand === "unscharf") d.classList.add("unscharf");
      if (e.optionen.uebergang === "hart") d.classList.add("hart");
    }
    if (e.typ === "logo") d.innerHTML = e.optionen.bild ? `<img src="${esc(A("bild/" + e.optionen.bild))}" alt="">` : `<div class="platzhalter">Logo</div>`;
    if (e.typ === "stimmung") stimmungBauen(e, d);           // seit 0.91
    if (e.typ === "saisondeko") dekoBauen(e, d, layout);      // seit 0.95
    if (e.typ === "video") {
      if (!e.optionen.leiste) d.classList.add("ohneleiste");
      if (VORSCHAU) d.innerHTML = `<div class="platzhalter">▶ Live</div>`;
      else player = new LivePlayer(d, () => T);
    }
    f.appendChild(d);
    bausteine.push({ e, d, sichtbar: e.sichtbar });
    if (e.typ === "stimmung") bausteine[bausteine.length - 1].stopp = function () { stimmungStoppen(this); };
  }
  aufrufBausteine();                                          // seit 0.83: letzte Aufrufe gleich wieder zeigen
  hintergrund(layout);
}

// Hintergrund: Wetterbild, Bilderset nach Tageszeit (optional mit Wetter oder als Diashow), eigenes Bild (auch je
// Tageszeit) oder Farbe. Tageszeit kommt vom Datendienst (Sonnenstand am Standort). Nachts optional gedimmt.
const STILE = ["natur", "stadt", "himmel", "berge", "meer"];
let hgTakt = null;
const SCHLECHTWETTER = ["rainy", "pouring", "snowy", "snowy-rainy", "hail", "fog", "lightning", "lightning-rainy"];
function hintergrund(layout) {
  const hg = layout.hintergrund, h = $("hg");
  const tz = (daten && daten.tageszeit) || "tag";
  const wetter = daten && daten.wetter.zustand;
  const wetterbild = () => `bilder/${BILDER[wetter] || "cloudy"}.jpg`;
  const stil = () => {
    if (hg.stil !== "gemischt") return hg.stil;
    const tag = Math.floor(Date.now() / 86400000);           // gemischt: jeden Tag ein anderer Stil
    return STILE[tag % STILE.length];
  };
  let url = null;
  const dia = (hg.diashow_s || (hg.diashow_min || 10) * 60) * 1000;
  clearTimeout(hgTakt);
  if (hg.art !== "galerie") delete h.dataset.galerie;
  if (hg.art === "galerie") {                 // seit 0.45: Diashow eines Galerie-Ordners (leer: Wetterbild)
    if (!hgGalerieSetzen(hg)) { delete h.dataset.galerie; url = wetterbild(); }
  } else if (hg.art === "farbe") { h.style.backgroundImage = "none"; h.style.backgroundColor = hg.farbe; }
  else if (hg.art === "bild") {
    const b = (hg.bilder_tageszeit || {})[tz] || hg.bild;
    url = b ? `bild/${b}` : wetterbild();
  } else if (hg.art === "stil") {
    if (hg.wechsel === "diashow") {
      const alle = hg.stil === "gemischt" ? STILE.flatMap((s) => ["morgen", "tag", "abend", "nacht"].map((z) => `${s}-${z}`))
                                          : ["morgen", "tag", "abend", "nacht"].map((z) => `${hg.stil}-${z}`);
      url = `bilder/stile/${alle[Math.floor(Date.now() / dia) % alle.length]}.jpg`;
      // seit 0.54 auch in Sekunden: eigener Takt bis zum nächsten Bildwechsel (Datenabruf kommt nur alle 15 s)
      hgTakt = setTimeout(() => { if (daten && !daten.layout.schwarz) hintergrund(daten.layout); }, dia - (Date.now() % dia) + 50);
    } else if (hg.wechsel === "tageszeit_wetter" && SCHLECHTWETTER.includes(wetter) && tz !== "nacht") {
      url = wetterbild();
    } else {
      url = `bilder/stile/${stil()}-${tz}.jpg`;
    }
  } else url = wetterbild();
  if (!url) delete h.dataset.laedt;            // Farbe/Galerie: ein noch ladendes Bild darf nicht mehr gesetzt werden
  if (url) {                                   // erst wechseln, wenn das neue Bild geladen ist (sonst blitzt es beim Überblenden)
    url = A(url);
    const css = `url("${url}")`;
    if (h.style.backgroundImage !== css && h.dataset.laedt !== url) {
      h.dataset.laedt = url;
      const neu = new Image();
      neu.onload = neu.onerror = () => { if (h.dataset.laedt === url) { h.style.backgroundImage = css; delete h.dataset.laedt; } };
      neu.src = url;
    }
  }
  // seit 0.54: Bilder langsam bewegen – sanfter Zoom, je Bild einmal hinein bzw. heraus (nur Compositor, kein Neuzeichnen)
  const bewegt = !!hg.bewegen && hg.art !== "farbe";
  if (bewegt) {
    const takt = hg.art === "stil" && hg.wechsel === "diashow" ? dia : hg.art === "galerie" ? (hg.galerie_s || 60) * 1000 : 40000;
    if (!h.classList.contains("bewegt") || h.dataset.takt !== String(takt)) {
      h.dataset.takt = takt;
      h.style.animationDuration = takt / 1000 + "s";
      h.style.animationDelay = -((Date.now() % (2 * takt)) / 1000) + "s";      // Richtungswechsel fällt auf den Bildwechsel
      h.classList.remove("bewegt"); void h.offsetWidth; h.classList.add("bewegt");
    }
  } else if (h.classList.contains("bewegt")) { h.classList.remove("bewegt"); delete h.dataset.takt; }
  // Bereich (Raster), Füllart und Ausschnitt; außerhalb des Bereichs die Hintergrundfarbe
  const b = hg.bereich || { x: 0, y: 0, w: 48, h: 27 };
  for (const el of [$("hgRahmen") || h, $("verlauf")]) Object.assign(el.style, { left: b.x * RASTER + "px", top: b.y * RASTER + "px", width: b.w * RASTER + "px", height: b.h * RASTER + "px" });
  h.style.backgroundSize = { fuellen: "cover", einpassen: "contain", strecken: "100% 100%" }[hg.anpassung] || "cover";
  h.style.backgroundPosition = { mitte: "center", oben: "center top", unten: "center bottom", links: "left center", rechts: "right center" }[hg.ausschnitt] || "center";
  if (hg.art !== "farbe") h.style.backgroundColor = "transparent";
  document.body.style.background = hg.farbe || "#000";
  h.style.filter = hg.nachts_dunkler ? { nacht: "brightness(.55)", abend: "brightness(.8)", morgen: "brightness(.85)" }[tz] || "none" : "none";
}

// Schrift so groß wie die Box erlaubt (Faktor je Typ), dann verkleinern, bis der Text in die Breite passt
function einpassen(d, faktor) {
  // Zum Messen linksbündig: Text, der nach links übersteht (rechts/mittig ausgerichtet), zählt sonst nicht als Überlauf
  const ausrichtung = d.style.alignItems;
  d.style.alignItems = "flex-start";
  let groesse = Math.max(10, d.clientHeight * faktor);
  d.style.fontSize = groesse + "px";
  for (let i = 0; i < 20 && d.scrollWidth > d.clientWidth + 1; i++) { groesse *= 0.9; d.style.fontSize = groesse + "px"; }
  d.style.alignItems = ausrichtung;
}

// Mehrzeiliger Text: so groß wie möglich, bis er in Breite und Höhe passt
function einpassenMehrzeilig(d) {
  let groesse = Math.min(d.clientHeight * 0.4, 90);
  d.style.fontSize = groesse + "px";
  for (let i = 0; i < 25 && (d.scrollHeight > d.clientHeight + 1 || d.scrollWidth > d.clientWidth + 1); i++) { groesse *= 0.92; d.style.fontSize = groesse + "px"; }
}

// Takt der Stream-Aufnahme (seit 0.97, nur in der Kette): Die Seite zeichnet 60-mal, gefilmt wird 25-mal je Sekunde – frei
// laufend springt die Schrift im Stream abwechselnd um 4 und 6 px. Im Takt rückt sie je gefilmtem Bild genau einen gleich
// großen Schritt (ganze Gerätepixel) weiter, kurz NACH der Aufnahme: so bleibt der Seite fast das ganze Bild Zeit zum
// Zeichnen (gemessen brauchbar: 5–20 ms danach). null = kein Takt bekannt, alles bewegt sich frei wie im Direktmodus.
let TAKT = null;
const TAKT_NACH_MS = 6;
function taktSetzen(t) {
  if (!KETTE || !t || (TAKT && TAKT.roh === t.start_ms)) return;
  TAKT = { roh: t.start_ms, ms: t.ms, start: t.start_ms + TAKT_NACH_MS - performance.timeOrigin };   // auf der Uhr der Seite
  if (window.Partikel) Partikel.takten(TAKT.start, TAKT.ms);
  laufbaenderNeu();
}
// Bei Schneefall läuft die Schrift frei wie bis 0.96: Dann verpasst die Seite öfter ein gefilmtes Bild, und im Takt bliebe
// die Schrift stehen und holte auf (gemessen 0–45 von ~320 Bildern); frei gibt es das nicht.
function laufTakt() { return schneeStufe ? null : TAKT; }
function laufbaenderNeu() {
  document.querySelectorAll(".laufband").forEach((d) => { if (d.dataset.laeuft) { delete d.dataset.laeuft; laufband(d); } });
}
// Schrittgrenzen einer Laufschrift auf den Takt legen – nach jedem (Neu-)Start der Animation, z. B. nach dem Einblenden
function laufbandAusrichten(sp) {
  const T = laufTakt(), a = T && sp.getAnimations().find((x) => x.animationName === "laufband");
  if (!a) return;
  const t0 = a.startTime === null ? document.timeline.currentTime : a.startTime;
  a.startTime = t0 - (((t0 - T.start) % T.ms) + T.ms) % T.ms;
}
if (KETTE) document.addEventListener("animationstart", (e) => { if (e.animationName === "laufband") laufbandAusrichten(e.target); });

function laufband(d) {
  if (d.dataset.laeuft) return;
  d.dataset.laeuft = 1;
  d.style.fontSize = d.clientHeight * 0.5 + "px";
  const sp = d.querySelector("span");
  const weg = sp.offsetWidth + d.clientWidth;
  sp.style.setProperty("--start", d.clientWidth + "px");
  sp.style.setProperty("--ende", -sp.offsetWidth + "px");
  sp.style.animationDuration = Math.max(8, weg / 120) + "s";
  sp.style.animationTimingFunction = "";
  const takt = laufTakt();
  if (takt) {
    const px = Math.max(1, Math.round(weg / Math.max(8, weg / 120) * takt.ms / 1000 * devicePixelRatio)) / devicePixelRatio;
    const n = Math.ceil(weg / px);
    sp.style.setProperty("--ende", d.clientWidth - n * px + "px");
    sp.style.animationTimingFunction = `steps(${n}, end)`;
    sp.style.animationDuration = n * takt.ms + "ms";
    laufbandAusrichten(sp);
  }
}

function bedingungErfuellt(b) {
  if (!b) return true;
  const w = (daten.werte[b.entity || `api:${b.quelle}:${b.pfad}`] || {}).state;
  if (w === undefined || w === null) return false;
  const an = ["on", "open", "home", "true", "playing", "detected", "unlocked"].includes(String(w).toLowerCase());
  switch (b.op) {
    case "=": return String(w) === b.wert;
    case "!=": return String(w) !== b.wert;
    case ">": return Number(w) > Number(b.wert);
    case "<": return Number(w) < Number(b.wert);
    case "an": return an;
    case "aus": return !an;
  }
  return true;
}

function wert(entity, feld) {
  const w = daten.werte[entity] || {};
  return feld ? w[feld] : w.state;
}

// ---------- Animationen (seit 0.90): Web Animations API, gleich im Direktmodus und im Stream ----------
// Erscheinen: wenn der Baustein sichtbar wird (Layoutstart, Bedingung, Zeitraum, Daten da). Betonung: danach (ohne
// Erscheinen gleich beim Sichtbarwerden), Wiederholungen ohne Pause. Verschwinden: bevor der Baustein ausgeblendet wird –
// nicht beim Layoutwechsel (der baut sofort neu). Im Vorschaubild (?vorschau=1, MCP preview) keine Bewegung: Endzustand.
const ANIMATION = !VORSCHAU && typeof Element !== "undefined" && typeof Element.prototype.animate === "function";
// Seit 0.91: Animationen mit Teilchen (Gruppe „Magisch“) – Maske in den Keyframes, Teilchen aus partikel.js an der Kante.
// Bei „weniger Bewegung“ (prefers-reduced-motion) keine Teilchen und keine Maske, sondern schlichtes Ausblenden.
const SCHLICHT = [{ offset: 0, opacity: 1 }, { offset: 1, opacity: 0 }];
function animStarten(b, typ, fill) {
  const a = ANIMATION && (b.e.animationen || []).find((x) => x.typ === typ);
  if (!a) return null;
  const pt = a.partikel && window.Partikel ? a.partikel : null;
  const schlicht = a.partikel && (!window.Partikel || Partikel.weniger());
  try {
    const l = b.d.animate(schlicht ? SCHLICHT : a.keyframes, { duration: a.dauer_ms, delay: a.verzoegerung_ms, easing: a.easing || "ease",
                                      fill: fill || "none", iterations: a.wiederholung === 0 ? Infinity : Math.max(1, a.wiederholung || 1) });
    if (pt && !schlicht) Partikel.starten({ art: pt.art, quelle: pt.quelle, menge: pt.menge, ziel: b.d, anim: l, samen: b.e.id + ":" + a.effekt });
    return l;
  } catch (_) { return null; }                 // alter Browser oder ungültige Keyframes: ohne Animation zeigen
}

// ---------- Stimmung (seit 0.91): nahtlos geloopter Clip, bis er da ist (oder ohne Internet) das ruhige Standbild ----------
// Funken: Teilchen steigen aus der Zone über dem Feuer (Anteile des Videobilds) und fliegen über den Rand des Bausteins.
const STIMMUNG_FUNKEN = {          // x0…x1, y0…y1 im Videobild (0…1), rate = neue Funken je Sekunde
  kamin: { x0: 0.48, x1: 0.70, y0: 0.25, y1: 0.45, rate: 18 }, lagerfeuer: { x0: 0.45, x1: 0.66, y0: 0.50, y1: 0.65, rate: 24 },
  feuerschale: { x0: 0.30, x1: 0.72, y0: 0.40, y1: 0.60, rate: 22 }, kerzen: { x0: 0.62, x1: 0.70, y0: 0.15, y1: 0.30, rate: 4 },
  feuerstelle: { x0: 0.40, x1: 0.70, y0: 0.45, y1: 0.60, rate: 24 }, feuerrost: { x0: 0.34, x1: 0.62, y0: 0.30, y1: 0.50, rate: 22 },
  feuerring: { x0: 0.36, x1: 0.58, y0: 0.35, y1: 0.50, rate: 18 },
};
function stimmungBauen(e, d) {
  const v = e.optionen.variante || "kamin", bild = A(`bilder/stimmung/${v}.jpg`);
  const clip = v + (e.optionen.qualitaet === "hoch" ? "-hoch" : "");
  if (VORSCHAU) { d.innerHTML = `<img alt="" src="${esc(bild)}">`; return; }
  d.innerHTML = `<video muted loop playsinline autoplay preload="auto" poster="${esc(bild)}"></video>`;
  const vid = d.querySelector("video");
  let versuch = 0;
  const laden = () => { vid.src = A(`stimmung/${clip}.mp4`) + (versuch ? `?n=${versuch}` : ""); vid.play().catch(() => {}); };
  const spaeter = () => {                        // noch nicht geladen oder kein Netz: Standbild bleibt, in einer Minute neu
    if (d.stimmungAus) return;
    clearTimeout(d.stimmungNeu);
    d.stimmungNeu = setTimeout(() => { versuch++; vid.removeAttribute("src"); laden(); }, 60000);
  };
  vid.addEventListener("playing", () => STIMMUNG_FEHLER.delete(clip));   // läuft wieder: Meldung zurücknehmen
  vid.addEventListener("error", () => {
    if (d.stimmungAus) return;
    if (vid.error && vid.error.code === 2) { spaeter(); return; }   // Netzfehler (MEDIA_ERR_NETWORK): später neu, kein Gerätefehler
    // Liegt die Datei da (erstes Byte kommt), kann dieses Gerät sie nicht abspielen: Standbild statt Schwarz, melden
    fetch(A(`stimmung/${clip}.mp4`), { headers: { Range: "bytes=0-0" }, cache: "no-store", signal: frist(15000) }).then((r) => {
      if (d.stimmungAus) return;
      if (!r.ok) { spaeter(); return; }
      STIMMUNG_FEHLER.add(clip);
      vid.pause(); vid.removeAttribute("src"); vid.load();
      d.innerHTML = `<img alt="" src="${esc(bild)}">`;
    }, spaeter);
  });
  laden();
}
// ---------- Saison-Deko und Schneefall (seit 0.95) ----------
// Seit 0.96 sind die Objekte KI-Bilder (WebP mit Transparenz, Herkunft je Datei in docs/LIZENZEN-DEKO.md), je Objekt eine
// große Fassung und eine mit halber Breite („-klein“); die Seite lädt nur die, die für die Größe auf dem Bildschirm reicht.
// Bilder färbt man nicht um. Die Tannenbäume (Fluent Emoji) bleiben SVGs, der flache nimmt die Farbe über --deko.
// Bewegung nur per CSS (stil.css: Schwingen, Glanz, Drehen; „weniger Bewegung“ = still) – ein Standbild, das sich nicht
// bewegt, zeichnet der Browser nicht neu.
// Breite × Höhe der großen Fassung (ein Test hält die Tabelle gleich mit den Dateien in www/deko/)
const DEKO_KI = { lichterkette: [1510, 152], kugeln: [914, 718], stern: [736, 838], geschenke: [654, 958], zuckerstange: [244, 922],
  schneeflocke: [726, 872], tannenzweig: [656, 660], girlande: [1536, 304], feuerwerk: [700, 676], sektglaeser: [758, 922],
  luftschlangen: [1024, 1024] };
const DEKO_RAND = ["lichterkette", "girlande"];        // Rand oben: Band in voller Breite, nie verzerrt (wiederholt statt gestreckt)
const DEKO_GLANZ = ["lichterkette", "girlande", "stern", "feuerwerk", "sektglaeser"];   // langsamer Schimmer
const DEKO_SVG = {};
let dekoNr = 0;
function dekoText(name) {
  return DEKO_SVG[name] || (DEKO_SVG[name] = fetch(A("deko/" + name + ".svg"), { signal: frist(15000) }).then((r) => (r.ok ? r.text() : "")).catch(() => { delete DEKO_SVG[name]; return ""; }));
}
function dekoEinsetzen(text) {          // eigene Kennungen je Einsatz, sonst greifen zwei Bilder auf denselben Verlauf zu
  const k = "d" + (++dekoNr);
  return text.replace(/id="([a-z0-9]+)"/g, `id="$1${k}"`).replace(/url\(#([a-z0-9]+)\)/g, `url(#$1${k})`);
}
// Große oder kleine Fassung: gebraucht werden die Pixel auf dem Bildschirm (Seite 1920 breit, auf 4K hochskaliert)
function dekoDatei(o, e) {
  const [bw, bh] = DEKO_KI[o], f = Math.max(1, (window.innerWidth || 1920) / 1920) * (window.devicePixelRatio || 1);
  const w = e.w * RASTER, h = e.h * RASTER;
  const noetig = DEKO_RAND.includes(o) ? (h * f) * (bw / bh) : Math.min(w, h * bw / bh) * f;
  return A("deko/" + o + (noetig <= (bw >> 1) * 1.05 ? "-klein" : "") + ".webp");
}
function dekoBauen(e, d, layout) {
  const o = e.optionen;
  d.classList.add("deko-" + o.objekt.replace(/_/g, "-"), "spiegel-" + o.spiegeln);
  if (o.bewegung) d.classList.add("bewegt");
  d.style.setProperty("--deko", o.farbe || (layout.thema && layout.thema.akzent) || "#c62828");
  d.innerHTML = `<div class="deko-innen"></div>`;
  const innen = d.firstChild;
  if (o.objekt === "jahreszahl") {                     // Ziffern aus dem Datum, Goldfolie als Bild (seit 0.96)
    innen.innerHTML = `<span class="jahr"></span>`;
    innen.firstChild.style.backgroundImage = `url("${A("deko/jahr-gold.webp")}")`;
    return;
  }
  if (DEKO_KI[o.objekt]) {
    const u = dekoDatei(o.objekt, e), glanz = DEKO_GLANZ.includes(o.objekt);
    if (DEKO_RAND.includes(o.objekt)) {
      innen.innerHTML = `<div class="band"></div>${glanz ? `<div class="band glanz"></div>` : ""}`;
      innen.querySelectorAll(".band").forEach((x) => { x.style.backgroundImage = `url("${u}")`; });
    } else {
      innen.innerHTML = `<div class="teil bild"><img alt="" decoding="async">${glanz ? `<img alt="" class="glanz" decoding="async">` : ""}</div>`;
      innen.querySelectorAll("img").forEach((x) => { x.src = u; });
    }
    return;
  }
  dekoText(o.objekt.replace(/_/g, "-")).then((t) => {   // Tannenbäume (SVG)
    if (d.isConnected) innen.innerHTML = `<div class="teil">${dekoEinsetzen(t)}</div>`;
  });
}
// Neujahrszahl: im Dezember das kommende Jahr, sonst das laufende (Ortszeit vom Dienst)
function dekoJahr(b) {
  if (b.e.optionen.objekt !== "jahreszahl") return;
  const j = (daten && daten.jetzt_lokal) || "", jahr = +j.slice(0, 4) + (+j.slice(5, 7) >= 7 ? 1 : 0);
  const s = b.d.querySelector(".jahr");
  if (s && jahr && s.textContent !== String(jahr)) { s.textContent = jahr; einpassen(b.d.firstChild, 0.85); }
}
// Schneefall am Layout: über allen Bausteinen (Teilchen-Ebene), unter Meldung, Durchsage, Aufruf und Alarm.
// „Nur wenn es draußen schneit“: Wetterlage des Standorts; ohne Wetterdaten fällt kein Schnee.
const SCHNEE_WETTER = ["snowy", "snowy-rainy"];
let schneeQ = null, schneeStufe = "";
function schnee(layout) {
  const sf = layout && !layout.schwarz && layout.schneefall;
  let stufe = sf ? sf.stufe : "";
  if (stufe && sf.nur_bei_schnee && !SCHNEE_WETTER.includes(daten && daten.wetter && daten.wetter.zustand)) stufe = "";
  if (!window.Partikel || !ANIMATION) stufe = "";
  if (stufe === schneeStufe) return;
  if (schneeQ) { schneeQ.stoppen(); schneeQ = null; }
  schneeStufe = stufe;
  if (stufe) schneeQ = Partikel.starten({ art: "schnee", stufe, samen: "schnee:" + (layout.id || "") });
  if (TAKT) laufbaenderNeu();                                 // seit 0.97: Laufschrift im Takt nur ohne Schnee
}
window.SC_SCHNEE = () => ({ stufe: schneeStufe, laeuft: !!schneeQ });     // für Tests und Messung

// Seit 0.93: Qualität „Hoch“ spielt <variante>-hoch.mp4 (4K/H.265). Die Seite meldet über daten.json, ob dieser Browser das
// abspielen kann (h265, Medienfähigkeiten) und welche Clips trotz vorhandener Datei nicht liefen (sti_fehler) – daraus macht
// die Verwaltung Hinweise. Die Seite schaltet nie selbst auf Standard um: Was nicht läuft, zeigt das Standbild.
let STIMMUNG_H265 = "";
const STIMMUNG_FEHLER = new Set();
(async () => {
  const typ = 'video/mp4; codecs="hvc1.1.6.L150.90"';         // H.265 Main, Level 5.0 – wie die Clips „Hoch“
  try {
    if (navigator.mediaCapabilities && navigator.mediaCapabilities.decodingInfo) {
      const r = await navigator.mediaCapabilities.decodingInfo({ type: "file", video: { contentType: typ, width: 3840, height: 2160,
                                                                                        framerate: 30, bitrate: 16000000 } });
      STIMMUNG_H265 = r.supported && r.smooth ? "1" : "0";
      return;
    }
  } catch (_) { /* alter Browser: canPlayType */ }
  STIMMUNG_H265 = document.createElement("video").canPlayType(typ) ? "1" : "0";
})();
function stimmungFunken(b, an) {
  const z = STIMMUNG_FUNKEN[b.e.optionen.variante] || STIMMUNG_FUNKEN.kamin;
  if (!an || !b.e.optionen.funken || !window.Partikel || !ANIMATION) {
    if (b.funken) { b.funken.stoppen(); b.funken = null; }
    return;
  }
  if (b.funken) return;
  const r = b.d.getBoundingClientRect(), s = Math.max(r.width / 1920, r.height / 1080) || 1;   // Video füllt (cover)
  const ox = (r.width - 1920 * s) / 2, oy = (r.height - 1080 * s) / 2;
  const fx = (x) => (ox + x * 1920 * s) / (r.width || 1), fy = (y) => (oy + y * 1080 * s) / (r.height || 1);
  b.funken = Partikel.starten({ art: "funken", rate: z.rate, ziel: b.d, samen: b.e.id + ":funken",
                                bereich: { x0: fx(z.x0), x1: fx(z.x1), y0: fy(z.y0), y1: fy(z.y1) } });
}
function stimmungStoppen(b) {
  stimmungFunken(b, false);
  b.d.stimmungAus = true;
  clearTimeout(b.d.stimmungNeu);
  const vid = b.d.querySelector("video");
  if (vid) { vid.pause(); vid.removeAttribute("src"); vid.load(); }
}
function animStoppen(b) {
  if (b.lauf) { const l = b.lauf; b.lauf = null; b.phase = null; l.cancel(); }
}
function animFolge(b, l, phase, danach) {
  b.lauf = l; b.phase = phase;
  l.onfinish = () => { if (b.lauf !== l) return; b.lauf = null; b.phase = null; danach(); };
}
function betonen(b) {
  const l = animStarten(b, "betonung");
  if (l) animFolge(b, l, "betonung", () => {});
}
function zeigen(b, an) {
  if (an) {
    if (b.zeigt === true) return;
    animStoppen(b);                            // auch ein laufendes Verschwinden: dann wieder erscheinen
    b.zeigt = true;
    b.d.classList.remove("versteckt");
    const l = animStarten(b, "erscheinen", "backwards");     // während der Verzögerung im Anfangszustand
    if (l) animFolge(b, l, "erscheinen", () => betonen(b)); else betonen(b);
  } else {
    if (b.zeigt === false) return;
    const warDa = b.zeigt === true;
    animStoppen(b);
    b.zeigt = false;
    const l = warDa ? animStarten(b, "verschwinden", "forwards") : null;
    if (!l) { b.d.classList.add("versteckt"); return; }
    animFolge(b, l, "verschwinden", () => { b.d.classList.add("versteckt"); l.cancel(); });
  }
}

// Bausteine, die ohne bekannte Uhrzeit nichts Richtiges zeigen könnten (seit 0.98)
const nurMitUhr = (e) => ["uhr", "datum", "countdown"].includes(e.typ) || (e.typ === "saisondeko" && e.optionen.objekt === "jahreszahl");
// ---------- Werte eintragen ----------
function fuellen() {
  const w = daten.wetter || {};
  for (const b of bausteine) {
    const { e, d } = b;
    const o = e.optionen;
    let sichtbar = e.sichtbar && bedingungErfuellt(e.bedingung) && imZeitraum(e) && !(daten.ohne_uhr && nurMitUhr(e));
    switch (e.typ) {
      case "aufruf": break;                       // seit 0.83: füllt aufrufZeigen() (Long-Polling), nicht daten.json
      case "bewertungen": {                       // seit 0.89: live über /bewertungen/<quelle>.json, nie aus daten.json
        b.bwQuelle = ((daten.api || {})[e.id] || {}).quelle || "";
        bewertungenHolen(b);
        sichtbar = sichtbar && bewertungDa(b);
        bewertungZeigen(b);
        break;
      }
      case "temperatur": {
        const t = o.entity && !o.entity.startsWith("weather.") ? wert(o.entity) : (o.entity ? wert(o.entity, "temperature") : w.temperatur);
        d.textContent = t != null ? `${zahl(t, 1)} °C` : ""; break;
      }
      case "wetterlage": { const z = o.entity ? wert(o.entity) : w.zustand; d.textContent = T.lage[z] || z || ""; break; }
      case "feuchte": {
        const f = o.entity && !o.entity.startsWith("weather.") ? wert(o.entity) : (o.entity ? wert(o.entity, "humidity") : w.feuchte);
        d.textContent = f != null ? `${T.feuchte} ${zahl(f, 0)} %` : ""; break;
      }
      case "wind": {
        const v = o.entity && !o.entity.startsWith("weather.") ? wert(o.entity) : (o.entity ? wert(o.entity, "wind_speed") : w.wind);
        d.textContent = v != null ? `${T.wind} ${zahl(v, 1)} ${w.wind_einheit || "km/h"}` : ""; break;
      }
      case "raeume": {
        const n = Math.max(1, o.liste.length);
        d.innerHTML = o.liste.map((r) => `<div>${esc(r.name)} ${zahl(wert(r.entity), 1)} ${esc(wert(r.entity, "einheit"))}</div>`).join("");
        d.style.fontSize = Math.min(d.clientHeight / n * 0.3, 40) + "px"; break;
      }
      case "kachel": {
        const x = daten.werte[o.entity] || {};
        const gr = Math.min(d.clientHeight * 0.085, d.clientWidth * 0.075);
        d.innerHTML = `<span class="mdi ${esc(o.icon)}" style="font-size:${gr * 1.75}px"></span><div><div class="name" style="font-size:${gr}px">${esc(o.name || x.name || o.entity)}</div>` +
                      `<div class="wert" style="font-size:${gr * 0.87}px">${zahl(x.state, stellen(x.einheit, x.state))} ${esc(x.einheit)}</div></div>`;
        break;
      }
      case "vorhersage": {
        const tage = (daten.vorhersage || []).slice(0, o.tage);
        // seit 0.58 größer: Höhe und Breite besser genutzt; passt es nicht, wird die Schrift schrittweise kleiner
        // nur bei geändertem Inhalt oder Maß neu zeichnen und einpassen (Audit P9)
        const marke = JSON.stringify(tage) + "|" + d.clientWidth + "x" + d.clientHeight + "|" + T.locale;
        if (d._marke === marke) break;
        d._marke = marke;
        let gr = Math.min(d.clientHeight * 0.11, d.clientWidth / Math.max(1, tage.length) * 0.22);
        const zeichnenV = () => {
          d.innerHTML = tage.map((v) => {
            const t = new Date(v.tag + "T12:00:00");
            return `<div class="tag" style="font-size:${gr}px">${t.toLocaleDateString(T.locale, { weekday: "short" }).replace(".", "")}` +
                   `<span class="mdi mdi-${SYMBOL[v.zustand] || "weather-cloudy"}" style="font-size:${gr * 2.3}px"></span>` +
                   `<div class="max" style="font-size:${gr * 1.2}px">${zahl(v.max, 1)}°</div><div class="min">${zahl(v.min, 1)}°</div></div>`;
          }).join("");
        };
        zeichnenV();
        for (let i = 0; i < 12 && (d.scrollHeight > d.clientHeight + 1 || d.scrollWidth > d.clientWidth + 1); i++) { gr *= 0.92; zeichnenV(); }
        break;
      }
      case "sender":
        d.textContent = daten.radio && daten.radio.anzeigen ? `♪ ${daten.radio.name}` : "";
        sichtbar = sichtbar && !!d.textContent; break;
      case "kalender": {
        const aus_ical = o.quelle ? ((daten.api || {})[e.id] || {}).termine : null;
        const termine = (aus_ical || (daten.kalender || {})[o.entity] || []).slice(0, o.anzahl);
        // seit 0.26.1: ohne anstehende Termine (im Zeitraum „Tage“) ganz ausblenden – z. B. Müllabfuhr nur 3 Tage vorher
        sichtbar = sichtbar && (termine.length > 0 || !o.nur_mit_terminen);
        const heute = new Date(); heute.setHours(0, 0, 0, 0);
        const wannText = (t) => {
          const s = new Date(t.start); const tag = new Date(s); tag.setHours(0, 0, 0, 0);
          const diff = Math.round((tag - heute) / 86400000);
          return diff === 0 ? T.heute : diff === 1 ? T.morgen : s.toLocaleDateString(T.locale, { weekday: "short" });
        };
        if (o.ansicht === "symbole") {
          // seit 0.28: je Termin ein Symbol (erste Regel, deren Text im Titel steht), gleiches Symbol nur einmal (frühester Termin)
          const regeln = o.symbole || [], gesehen = new Set(), sym = [];
          for (const t of termine) {
            const titel = String(t.titel || "").toLocaleLowerCase();
            const r = regeln.find((x) => titel.includes(String(x.text).toLocaleLowerCase()));
            const icon = r ? r.icon : o.ohne_symbol;
            if (!icon) continue;
            const farbe = r ? r.farbe : "";
            if (gesehen.has(icon + farbe)) continue;
            gesehen.add(icon + farbe); sym.push({ icon, farbe, wann: wannText(t), titel: t.titel });
          }
          if (o.nur_mit_terminen && !sym.length) sichtbar = false;
          const n = Math.max(sym.length, 1);
          const gr = Math.max(8, Math.min(d.clientHeight * (o.wann ? 0.62 : 0.85), d.clientWidth / n * 0.8));
          // Beschriftung so klein, dass sie in ihren Platz passt (sonst laufen z. B. zweimal „Morgen“ ineinander)
          const lang = Math.max(1, ...sym.map((s) => (s.wann || "").length));
          const wg = Math.max(8, Math.min(gr * 0.28, (d.clientWidth / n) * 0.9 / (lang * 0.55)));
          html(d, `<div class="symbole" style="gap:${Math.round(gr * 0.2)}px">${sym.map((s) => `<div class="symbol" title="${esc(s.titel)}"><span class="mdi ${esc(s.icon)}" style="font-size:${gr}px${s.farbe ? ";color:" + s.farbe : ""}"></span>` +
            (o.wann ? `<span class="wann" style="font-size:${wg}px">${esc(s.wann)}</span>` : "") + "</div>").join("")}</div>`);
          break;
        }
        const zeilen = termine.length + (o.titel ? 1 : 0) || 1;
        d.style.fontSize = Math.min(d.clientHeight / zeilen * 0.5, 34) + "px";
        html(d, (o.titel ? `<div class="titel">${esc(o.titel)}</div>` : "") + (termine.length ? termine.map((t) => {
          const s = new Date(t.start); const tag = new Date(s); tag.setHours(0, 0, 0, 0);
          const diff = Math.round((tag - heute) / 86400000);
          const wann = diff === 0 ? T.heute : diff === 1 ? T.morgen : s.toLocaleDateString(T.locale, { weekday: "short", day: "2-digit", month: "2-digit" });
          const zeit = t.ganztag ? "" : " " + s.toLocaleTimeString(T.locale, { hour: "2-digit", minute: "2-digit" });
          return `<div class="zeile"><span class="wann">${esc(wann + zeit)}</span>${esc(t.titel)}</div>`;
        }).join("") : `<div class="zeile">${esc(T.keineTermine)}</div>`));
        break;
      }
      case "kamera": {
        if (!o.entity) { sichtbar = false; break; }
        if (sichtbar) {
          if (!b.bild) { b.bild = document.createElement("img"); d.appendChild(b.bild); }
          if (!b.letztes || Date.now() - b.letztes > o.intervall * 1000) {
            b.letztes = Date.now(); b.bild.src = A(`/kamera/${o.entity}.jpg?t=${Date.now()}`);
          }
        }
        break;
      }
      case "text": {
        const a = (daten.api || {})[e.id];
        if (a && a.text !== b.apiText) {
          b.apiText = a.text;
          if (o.laufband) { d.querySelector("span").textContent = a.text; delete d.dataset.laeuft; }
          else d.textContent = a.text;
        }
        break;
      }
      case "liste": {                     // seit 0.53: feste Zeilen oder Zeilen aus einer Datenquelle
        const a = (daten.api || {})[e.id];
        const zeilen = o.quelle ? ((a && a.zeilen) || []) : (o.zeilen || []);
        if (o.quelle && a && a.da === false && !zeilen.length) sichtbar = false;
        const neu = JSON.stringify(zeilen) + d.clientWidth + "x" + d.clientHeight;
        if (neu !== b.apiText) {
          b.apiText = neu;
          const z = d.querySelector(".zeilen");
          z.innerHTML = zeilen.map((r) => `<div class="zeile${r.hervor ? " hervor" : ""}${r.icon ? " mit-icon" : ""}"><div class="oben">` +
            (r.icon ? `<span class="mdi ${esc(r.icon)}"></span>` : "") + `<span class="text">${esc(r.text || "")}</span>` +
            (r.wert ? `<span class="leit"></span><span class="wert">${esc(r.wert)}</span>` : "") + "</div>" +
            (r.info ? `<div class="info">${esc(r.info)}</div>` : "") + "</div>").join("");
          // Schrift so groß, dass alle Zeilen passen: Zeilen je Spalte (Zusatzzeile zählt halb), dann verkleinern bis nichts überläuft
          const sp = Math.max(1, o.spalten || 1);
          const hoehe = zeilen.slice(0, Math.ceil(zeilen.length / sp)).reduce((n, r) => n + 1.35 + (r.info ? 0.75 : 0), 0) + (o.titel ? 1.6 : 0);
          d.style.fontSize = Math.max(10, Math.min(d.clientHeight / Math.max(hoehe, 1), d.clientWidth / sp / 9, 56)) + "px";
        }
        // auch verkleinern, solange ein Text abgeschnitten wäre (… statt ganzer Name) – bei jedem Durchlauf, weil
        // Schriften später fertig laden können und dann breiter sind
        const z = d.querySelector(".zeilen");
        const zuEng = () => d.scrollHeight > d.clientHeight + 1 || z.scrollWidth > z.clientWidth + 1 ||
          [...z.querySelectorAll(".text")].some((t) => t.scrollWidth > t.clientWidth + 1);
        for (let i = 0; i < 30 && sichtbar && zuEng(); i++)
          d.style.fontSize = Math.max(8, parseFloat(d.style.fontSize) * 0.93) + "px";
        break;
      }
      case "apiwert": {
        const a = (daten.api || {})[e.id] || {};
        d.querySelector(".wert").textContent = a.text || "";
        d.style.fontSize = Math.min(d.clientHeight * (o.name ? 0.3 : 0.5), 120) + "px";
        for (let i = 0; i < 15 && d.scrollWidth > d.clientWidth + 1; i++) d.style.fontSize = parseFloat(d.style.fontSize) * 0.9 + "px";
        sichtbar = sichtbar && (a.da !== false || !o.quelle);
        break;
      }
      case "apiliste": {
        const a = (daten.api || {})[e.id] || { zeilen: [] };
        const neu = JSON.stringify(a.zeilen);
        if (neu !== b.apiText) {
          b.apiText = neu;
          if (o.laufband) {
            d.querySelector("span").textContent = a.zeilen.join("   ·   "); delete d.dataset.laeuft;
          } else {
            const z = d.querySelector(".zeilen");
            z.innerHTML = a.zeilen.map((x) => `<div class="zeile">${esc(x)}</div>`).join("");
            const n = Math.max(1, a.zeilen.length + (o.titel ? 1.3 : 0));
            d.style.fontSize = Math.min(d.clientHeight / n * 0.62, 44) + "px";
            for (let i = 0; i < 15 && d.scrollHeight > d.clientHeight + 1; i++) d.style.fontSize = parseFloat(d.style.fontSize) * 0.92 + "px";
          }
        }
        sichtbar = sichtbar && a.zeilen.length > 0;
        break;
      }
      case "apibild": {
        const a = (daten.api || {})[e.id];
        const img = d.querySelector("img");
        if (a && a.bild && img.dataset.src !== a.bild) { img.dataset.src = a.bild; img.src = A(a.bild); }
        sichtbar = sichtbar && !!(a && a.bild);
        break;
      }
      case "anzeige": {
        const a = (daten.api || {})[e.id] || {};
        const z = a.zahl;
        d.querySelector(".wert").textContent = a.text || "";
        let farbe = "gruen";
        if (z != null) {
          const schlecht = (g) => (o.umkehren ? z <= g : z >= g);
          farbe = schlecht(o.rot) ? "rot" : schlecht(o.gelb) ? "gelb" : "gruen";
        }
        d.dataset.farbe = z == null ? "" : farbe;
        if (o.darstellung === "ampel") d.style.fontSize = Math.min(d.clientHeight * 0.22, d.clientWidth * 0.1) + "px";
        else {
          d.style.fontSize = Math.min(d.clientHeight * 0.28, d.clientWidth * 0.08) + "px";
          const anteil = z == null || o.max === o.min ? 0 : Math.max(0, Math.min(1, (z - o.min) / (o.max - o.min)));
          d.querySelector(".fuellung").style.width = anteil * 100 + "%";
        }
        break;
      }
      case "countdown": {
        b.ziel = ((daten.api || {})[e.id] || {}).ziel || "";
        sichtbar = sichtbar && !!b.ziel;
        countdown(b);
        break;
      }
      case "qrcode": {
        const inhalt = ((daten.api || {})[e.id] || {}).inhalt || "";
        if (inhalt !== b.apiText && typeof qrcode === "function") {
          b.apiText = inhalt;
          const q = d.querySelector(".qr");
          if (inhalt) {
            qrcode.stringToBytes = qrcode.stringToBytesFuncs["UTF-8"];
            const qr = qrcode(0, "M"); qr.addData(inhalt); qr.make();
            q.innerHTML = qr.createSvgTag({ cellSize: 4, margin: 2, scalable: true });
          } else q.innerHTML = "";
        }
        sichtbar = sichtbar && !!inhalt;
        break;
      }
      case "unwetter": {
        const ws = (daten.unwetter || []).slice(0, o.anzahl);
        sichtbar = sichtbar && (ws.length > 0 || o.immer);
        const bis = (x) => x ? new Date(x).toLocaleString(T.locale, { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "";
        d.dataset.stufe = ws.length ? ws[0].stufe : 0;
        d.innerHTML = (ws.length ? ws.map((w) => `<div class="warnung"><b>⚠ ${esc(w.titel)}</b><span class="leise"> · ${esc(T.bis)} ${esc(bis(w.bis))}</span></div>`).join("")
          : `<div class="warnung">${esc(T.keineWarnung)}</div>`) + `<div class="dwd">${esc(T.dwd)}</div>`;
        d.style.fontSize = Math.min(d.clientHeight / (Math.max(1, ws.length) + 0.8) * 0.55, 40) + "px";
        break;
      }
      case "webcam": {
        const a = (daten.api || {})[e.id];
        sichtbar = sichtbar && !!a;
        if (sichtbar) kameraStarten(b, a); else kameraStoppen(b);
        break;
      }
      case "diagramm": {
        const a = (daten.api || {})[e.id] || { punkte: [] };
        d.querySelector(".wert").textContent = a.text || "";
        d.style.fontSize = Math.min(d.clientHeight * 0.12, 36) + "px";
        diagrammZeichnen(d.querySelector(".kurve"), a.punkte);
        break;
      }
      case "webseite": {
        const foto = o.modus === "bild" ? (daten.webbild || {})[e.id] : null;   // Modus Bild: Foto vom Dienst (seit 0.20)
        sichtbar = sichtbar && !!o.url && (o.modus !== "bild" || !!foto);
        if (sichtbar) webseite(b, foto); else if (b.stopp) { b.stopp(); }
        break;
      }
      case "galerie": {
        const g = o.ordner ? galerieHolen(o.ordner) : null;
        sichtbar = sichtbar && !!(g && g.folien.length);
        if (sichtbar) galerieFolie(b);
        break;
      }
      case "pdf": {
        b.pdf = (daten.pdf || {})[e.id];
        sichtbar = sichtbar && !!(b.pdf && b.pdf.seiten);
        if (sichtbar) pdfSeite(b);
        break;
      }
      case "meldung": {
        const s = wert(o.entity);
        const m = meldungen[o.entity];
        if (!m) meldungen[o.entity] = { wert: s, seit: 0 };          // beim Laden alte Meldung nicht zeigen
        else if (s !== m.wert) { m.wert = s; m.seit = Date.now(); }
        const aktuell = meldungen[o.entity];
        const leer = !s || ["unknown", "unavailable", ""].includes(s);
        sichtbar = sichtbar && !leer && aktuell.seit && Date.now() - aktuell.seit < o.dauer * 1000;
        d.textContent = s || "";
        break;
      }
    }
    zeigen(b, sichtbar);                         // seit 0.90 mit Animation (Erscheinen/Verschwinden)
    if (e.typ === "stimmung") stimmungFunken(b, sichtbar);
    if (e.typ === "saisondeko") dekoJahr(b);
    if (e.typ === "video" && player) player.aus = !sichtbar;
    if (sichtbar && (e.typ === "text" || e.typ === "apiliste") && e.optionen.laufband) laufband(d);
    else if (sichtbar && e.typ === "text" && d.classList.contains("mehrzeilig")) einpassenMehrzeilig(d);
    else if (sichtbar && FAKTOR[e.typ] && e.typ !== "uhr" && e.typ !== "datum") einpassen(d, FAKTOR[e.typ]);
  }
  uhr();
}

// ---------- Kamera: HLS (über MediaMTX im Container, mit hls.js) oder MJPEG (über den Datendienst) ----------
let hlsLaden = null;
function hlsBereit() {
  if (window.Hls) return Promise.resolve();
  if (!hlsLaden) hlsLaden = new Promise((ok, fehler) => {            // nur laden, wenn eine Kamera im Layout ist
    const sc = document.createElement("script"); sc.src = A("hls/hls.light.min.js"); sc.onload = ok; sc.onerror = fehler;
    document.head.appendChild(sc);
  });
  return hlsLaden;
}
function kameraStoppen(b) {
  if (b.hls) { b.hls.destroy(); b.hls = null; }
  if (b.medien) { b.medien.remove(); b.medien = null; }
  clearTimeout(b.neuVersuch); b.kamUrl = "";
}
function kameraStarten(b, a) {
  if (b.kamUrl === a.url) return;
  kameraStoppen(b);
  b.kamUrl = a.url;
  b.stopp = () => kameraStoppen(b);
  // bei mehreren Fehlern hintereinander nur ein Neustart-Timer – sonst lief ein überschriebener weiter (Audit B18)
  const neu = () => { clearTimeout(b.neuVersuch); b.neuVersuch = setTimeout(() => { const u = b.kamUrl; kameraStoppen(b); if (u) kameraStarten(b, a); }, 10000); };
  if (a.art === "mjpeg") {
    const img = document.createElement("img");
    img.onerror = neu;
    img.src = A(a.url + "?t=" + Date.now());
    b.d.appendChild(img); b.medien = img;
    return;
  }
  const v = document.createElement("video");
  v.muted = !b.e.optionen.ton; v.autoplay = true; v.playsInline = true;
  b.d.appendChild(v); b.medien = v;
  hlsBereit().then(() => {
    if (b.medien !== v) return;
    const h = new Hls({ lowLatencyMode: false, liveSyncDurationCount: 2, manifestLoadingMaxRetry: 4, levelLoadingMaxRetry: 4 });
    b.hls = h;
    h.on(Hls.Events.ERROR, (_, x) => { if (x.fatal) neu(); });
    h.loadSource(a.url); h.attachMedia(v);
    v.play().catch(() => {});
  }).catch(neu);
}

// ---------- Diagramm: Verlauf als Linie mit Fläche, kleinster/größter Wert am Rand ----------
function diagrammZeichnen(z, punkte) {
  const w = z.clientWidth, h = z.clientHeight;
  if (!w || !h) return;
  const marke = w + "x" + h + "|" + T.locale + "|" + JSON.stringify(punkte || []);   // unverändert: nicht neu zeichnen (Audit P9)
  if (z._marke === marke) return;
  z._marke = marke;
  if (!punkte || punkte.length < 2) { z.innerHTML = ""; return; }
  const ts = punkte.map((p) => p[0]), vs = punkte.map((p) => p[1]);
  let lo = Math.min(...vs), hi = Math.max(...vs);
  if (hi === lo) { hi += 1; lo -= 1; }
  const t0 = ts[0], t1 = ts[ts.length - 1] || t0 + 1, rand = 4, beschr = 40;
  const x = (t) => beschr + (t - t0) / Math.max(1, t1 - t0) * (w - beschr - rand);
  const y = (v) => rand + (1 - (v - lo) / (hi - lo)) * (h - 2 * rand);
  const linie = punkte.map((p) => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ");
  const f = "var(--akzent)";
  const zahl1 = (n) => zahl(n, Math.abs(hi - lo) < 10 ? 1 : 0);
  z.innerHTML = `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
    <polygon points="${beschr},${h - rand} ${linie} ${x(t1).toFixed(1)},${h - rand}" fill="${f}" opacity=".18"/>
    <polyline points="${linie}" fill="none" stroke="${f}" stroke-width="3" stroke-linejoin="round"/>
    <text x="0" y="${rand + 14}" class="achse">${zahl1(hi)}</text><text x="0" y="${h - rand}" class="achse">${zahl1(lo)}</text></svg>`;
}

// ---------- Webseite: eingebettet (nur wenn die Seite es erlaubt) oder als Foto, mit Zoom, Ausschnitt und Neuladen ----------
function webseite(b, foto) {
  const o = b.e.optionen, d = b.d;
  const skala = (o.zoom || 100) / 100;
  if (foto) {                               // Foto in der Größe des iframes, gleicher Ausschnitt und Zoom
    if (!b.foto) { if (b.stopp) b.stopp(); b.foto = document.createElement("img"); b.foto.alt = ""; d.appendChild(b.foto);
      b.stopp = () => { if (b.foto) { b.foto.remove(); b.foto = null; } }; }
    if (b.foto.dataset.src !== foto) { b.foto.dataset.src = foto; b.foto.src = A(foto); }
    Object.assign(b.foto.style, { left: -o.versatz_x * skala + "px", top: -o.versatz_y * skala + "px", transform: `scale(${skala})` });
    return;
  }
  if (b.foto) b.stopp();
  if (!b.rahmen || b.rahmenUrl !== o.url) {
    if (b.rahmen) b.rahmen.remove();
    const f = document.createElement("iframe");
    f.setAttribute("sandbox", "allow-scripts allow-same-origin");   // keine Pop-ups, keine Formulare, kein Wegnavigieren
    f.setAttribute("referrerpolicy", "no-referrer");
    f.setAttribute("scrolling", "no");                                  // keine Bildlaufleisten am Fernseher
    f.src = o.url; b.rahmen = f; b.rahmenUrl = o.url; b.geladen = Date.now();
    d.appendChild(f);
    b.stopp = () => { if (b.rahmen) { b.rahmen.remove(); b.rahmen = null; b.rahmenUrl = ""; } };
  }
  Object.assign(b.rahmen.style, { left: -o.versatz_x * skala + "px", top: -o.versatz_y * skala + "px",
    width: d.clientWidth / skala + o.versatz_x + "px", height: d.clientHeight / skala + o.versatz_y + "px", transform: `scale(${skala})` });
  if (o.neu_laden_min > 0 && Date.now() - b.geladen > o.neu_laden_min * 60000) { b.geladen = Date.now(); b.rahmen.src = o.url; }
}

// Zeitraum (seit 0.21): „ab“/„bis“ als Datum oder Datum mit Uhrzeit; ein reines Datum bei „bis“ gilt bis Tagesende.
// Ortszeit vom Dienst (gleiche Zeitzone wie Zeitplan und Uhr).
// Seit 0.95 „jaehrlich“: nur Monat, Tag (und Uhrzeit) – jedes Jahr wieder, auch über den Jahreswechsel (wie layouts.py).
function imZeitraum(e) {
  const jetzt = (daten && daten.jetzt_lokal) || "";
  if (!jetzt || (!e.ab && !e.bis)) return true;
  if (daten.ohne_uhr) return false;                 // seit 0.98 (Inselbetrieb): Uhrzeit unbekannt – Zeitgesteuertes ruht
  if (e.jaehrlich) {
    const j = jetzt.slice(5, 16), a = (e.ab || "").slice(5), b = (e.bis || "").slice(5);
    const nachAb = !a || j.slice(0, a.length) >= a, vorBis = !b || (b.length === 5 ? j.slice(0, 5) <= b : j.slice(0, 11) < b);
    return a && b && a > b ? nachAb || vorBis : nachAb && vorBis;
  }
  if (e.ab && jetzt.slice(0, e.ab.length) < e.ab) return false;
  if (e.bis && (e.bis.length === 10 ? jetzt.slice(0, 10) > e.bis : jetzt.slice(0, 16) >= e.bis)) return false;
  return true;
}

// PDF (seit 0.21): Seite nach der Uhr, damit alle Fernseher gleich blättern; nächste Seite erst nach dem Laden zeigen
function pdfSeite(b) {
  const o = b.e.optionen, p = b.pdf;
  if (!p || !p.seiten) return;
  const nr = Math.floor(jetztMs() / 1000 / Math.max(3, o.sekunden)) % p.seiten + 1;
  const url = A(`pdf/${p.datei}/${nr}.jpg`);
  if (b.pdfUrl === url) return;
  b.pdfUrl = url;
  const neu = new Image();
  neu.onload = () => { if (b.pdfUrl === url) b.d.querySelector("img").src = url; };
  neu.src = url;
}

// ---------- Galerie (seit 0.45), seit 0.73 Playlist ----------
// Die Liste der Folien holt die Seite nur, wenn sich der Stand des Ordners (aus daten.json) ändert. Welche Folie dran
// ist, bestimmt die Uhr – wie beim PDF zeigen alle Fernseher dieselbe. „zufall“ mischt bei jedem Durchgang neu
// (gleich auf allen Fernsehern); die Seiten eines PDFs bleiben zusammen. Seit 0.73: jede Folie hat ihre Dauer (d, sonst
// die Sekunden des Bausteins), Videos (v) laufen ihre Länge, stumm und im Takt der Uhr; eine automatische Playlist kann
// „zufall“ vorgeben.
const galerien = {};                          // ordner -> {stand, folien, laedt, ordnungen}
function galerieHolen(oid) {
  const g = galerien[oid] || (galerien[oid] = { stand: null, folien: [], laedt: false, ordnungen: {} });
  const st = ((daten && daten.galerie) || {})[oid];
  if (st && st !== g.stand && !g.laedt) {
    g.laedt = true;
    fetch(A(`galerie/ordner/${encodeURIComponent(oid)}.json`), { cache: "no-store", signal: frist(30000) })
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => {
        if (!j || !j.ok) return;
        const vorher = g.folien.length;
        g.stand = j.stand; g.folien = j.folien || []; g.ordnungen = {}; g.zufall = !!j.zufall;
        if (!vorher !== !g.folien.length && daten && !daten.layout.schwarz) fuellen();   // gleich zeigen bzw. ausblenden
      })
      .catch(() => {})
      .finally(() => { g.laedt = false; });
  }
  return g;
}
function zufallszahl(text) {                   // einfache, überall gleiche Zufallsfolge aus einem Text
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); return ((h ^= h >>> 16) >>> 0) / 4294967296; };
}
function galerieOrdnung(oid, g, reihenfolge, runde) {
  if (g.zufall && (!reihenfolge || reihenfolge === "eigene")) reihenfolge = "zufall";   // automatische Playlist (seit 0.73)
  const key = reihenfolge === "zufall" ? `zufall-${runde}` : reihenfolge;
  if (g.ordnungen[key]) return g.ordnungen[key];
  let f = g.folien;
  if (reihenfolge === "name") f = [...f].sort((a, b) => a.n.localeCompare(b.n, undefined, { numeric: true, sensitivity: "base" }) || a.i - b.i);
  else if (reihenfolge === "neu") f = [...f].sort((a, b) => b.z - a.z || a.i - b.i);
  else if (reihenfolge === "zufall") {
    const gruppen = [];
    for (const x of f) { if (!gruppen.length || gruppen[gruppen.length - 1][0].i !== x.i) gruppen.push([]); gruppen[gruppen.length - 1].push(x); }
    const z = zufallszahl(`${oid}-${g.stand}-${runde}`);
    for (let i = gruppen.length - 1; i > 0; i--) { const j = Math.floor(z() * (i + 1)); [gruppen[i], gruppen[j]] = [gruppen[j], gruppen[i]]; }
    f = gruppen.flat();
    g.ordnungen = { [key]: f };                // alte Runden vergessen
  }
  g.ordnungen[key] = f;
  return f;
}
// Welche Folie läuft jetzt? Über die Summe aller Dauern (eine Runde) – gleich auf allen Fernsehern. -> {f, beginn_s} oder null
function galerieAktuell(oid, reihenfolge, sekunden, ohneVideo) {
  const g = galerien[oid];
  if (!g || !g.folien.length) return null;
  const dauer = (x) => Math.max(3, x.d || sekunden);
  const alle = ohneVideo ? g.folien.filter((x) => !x.v) : g.folien;
  if (!alle.length) return null;
  const runde_s = alle.reduce((s, x) => s + dauer(x), 0), t = jetztMs() / 1000, runde = Math.floor(t / runde_s);
  const liste = galerieOrdnung(oid, g, reihenfolge, runde).filter((x) => !ohneVideo || !x.v);
  let beginn = runde * runde_s;
  for (const f of liste) {
    if (t < beginn + dauer(f)) return { f, beginn_s: beginn };
    beginn += dauer(f);
  }
  return { f: liste[liste.length - 1], beginn_s: beginn - dauer(liste[liste.length - 1]) };
}
// Full-HD-Fassung, solange die Fläche (in echten Bildpunkten) nicht größer ist – spart im Browser ~20 MB je Bild
function galerieUrl(oid, reihenfolge, sekunden, breite, hoehe, ohneVideo) {
  const a = galerieAktuell(oid, reihenfolge, sekunden, ohneVideo);
  if (!a) return null;
  const dpr = window.devicePixelRatio || 1;
  return a.f.h && breite * dpr <= 1920 && hoehe * dpr <= 1080 ? a.f.h : a.f.u;
}
function galerieFolie(b) {
  const o = b.e.optionen;
  const a = galerieAktuell(o.ordner, o.reihenfolge, Math.max(3, o.sekunden));
  if (!a) return;
  const dpr = window.devicePixelRatio || 1;
  const url = A(a.f.h && !a.f.v && b.d.clientWidth * dpr <= 1920 && b.d.clientHeight * dpr <= 1080 ? a.f.h : a.f.u);
  const key = url + "@" + a.beginn_s;
  const folien = b.d.querySelectorAll(".folie");
  const vorne = [...folien].find((x) => x.classList.contains("an"));
  if (b.galUrl === key) {                        // läuft schon – ein Video bei Abweichung zur Uhr nachstellen
    const v = vorne && vorne.classList.contains("video") && vorne.querySelector("video");
    if (v && v.readyState >= 2 && Math.abs(v.currentTime - (jetztMs() / 1000 - a.beginn_s)) > 1.5) v.currentTime = jetztMs() / 1000 - a.beginn_s;
    return;
  }
  b.galUrl = key;
  // seit 0.84: Wiedergabebericht – die Seiten eines PDFs zählen als eine Wiedergabe der Datei
  // seit 0.84: jede Folie ist eine Wiedergabe – nur die nächste Seite desselben PDFs (gleicher Eintrag i) setzt sie fort
  const wgDatei = WG.datei(a.f.u), pdfWeiter = WG.laeuft("pl-" + b.e.id) === wgDatei && b.wgI === a.f.i && /\/pdf\//.test(a.f.u) && b.wgU !== a.f.u;
  if (!pdfWeiter) WG.start("pl-" + b.e.id, wgDatei, a.f.n, "playlist", Math.max(3, a.f.d || o.sekunden));
  else WG.laenger("pl-" + b.e.id, Math.max(3, a.f.d || o.sekunden));
  b.wgI = a.f.i; b.wgU = a.f.u;
  const hinten = vorne === folien[0] ? folien[1] : folien[0];
  const zeigen = () => {
    if (b.galUrl !== key) return;
    hinten.querySelector(".rand").style.backgroundImage = !a.f.v && b.d.classList.contains("unscharf") ? `url("${url}")` : "none";
    hinten.classList.toggle("video", !!a.f.v);
    hinten.classList.add("an");
    if (vorne) {
      vorne.classList.remove("an");
      const alt = vorne.querySelector("video");   // altes Video anhalten und freigeben (Speicher, CPU)
      if (alt.getAttribute("src")) setTimeout(() => { if (!vorne.classList.contains("an")) { alt.pause(); alt.removeAttribute("src"); alt.load(); } }, 900);
    }
  };
  if (a.f.v) {                                   // Video: erst zeigen, wenn es spielt – sonst bleibt die vorige Folie
    const v = hinten.querySelector("video");
    v.onloadeddata = () => {
      if (b.galUrl !== key) return;
      v.currentTime = Math.max(0, jetztMs() / 1000 - a.beginn_s);
      v.play().then(zeigen, zeigen);
    };
    v.src = url;
    v.load();
    return;
  }
  const neu = new Image();
  neu.onload = () => { if (b.galUrl === key) { hinten.querySelector("img").src = url; zeigen(); } };
  neu.src = url;
}
function hgGalerieSetzen(hg) {                // Hintergrund als Diashow: erst zeigen, wenn das Bild geladen ist
  if (!hg.galerie || !galerieHolen(hg.galerie).folien.some((x) => !x.v)) return false;
  const h = $("hg"), u = A(galerieUrl(hg.galerie, "eigene", hg.galerie_s || 60, h.clientWidth || 1920, h.clientHeight || 1080, true));   // Hintergrund: ohne Videos
  const a = galerieAktuell(hg.galerie, "eigene", hg.galerie_s || 60, true);             // seit 0.84: jedes Bild eine Wiedergabe
  if (a && h.dataset.wg !== a.f.u + "@" + a.beginn_s) {                                   // auch dasselbe Bild in der nächsten Runde
    h.dataset.wg = a.f.u + "@" + a.beginn_s;
    WG.start("hg", WG.datei(a.f.u), a.f.n, "playlist", Math.max(3, a.f.d || hg.galerie_s || 60));
  }
  if (u && h.dataset.galerie !== u) {
    h.dataset.galerie = u;
    const neu = new Image();
    neu.onload = () => { if (h.dataset.galerie === u) h.style.backgroundImage = `url("${u}")`; };
    neu.src = u;
  }
  return true;
}

// Countdown: Rest bis zum Ziel in Tagen/Stunden/Minuten/Sekunden nach der Vorlage, danach der Ende-Text
function countdown(b) {
  const o = b.e.optionen, d = b.d;
  if (!b.ziel) { d.textContent = ""; return; }
  const rest = Math.floor((new Date(b.ziel).getTime() - jetztMs()) / 1000);
  let text;
  if (isNaN(rest)) text = "";
  else if (rest <= 0) text = o.ende || "";
  else {
    const w = { tage: Math.floor(rest / 86400), stunden: Math.floor(rest % 86400 / 3600), minuten: Math.floor(rest % 3600 / 60), sekunden: rest % 60 };
    // ohne {tage} in der Vorlage zählen die Stunden alles mit
    if (!/\{tage\}/.test(o.vorlage)) w.stunden += w.tage * 24;
    text = (o.vorlage || "{tage}").replace(/\{(tage|stunden|minuten|sekunden)\}/g, (_, k) => (k === "tage" || k === "stunden" ? String(w[k]) : String(w[k]).padStart(2, "0")));
  }
  if (text !== d.textContent) { d.textContent = text; if (!d.classList.contains("versteckt")) einpassen(d, FAKTOR.countdown); }
}

function uhr() {
  const jetzt = new Date(jetztMs());
  const zone = ZEIT.zone ? { timeZone: ZEIT.zone } : {};
  const hg = daten && daten.layout && !daten.layout.schwarz && daten.layout.hintergrund;
  if (hg && hg.art === "galerie" && !hgGalerieSetzen(hg) && $("hg").dataset.galerie) hintergrund(daten.layout);   // Ordner leer geworden
  for (const b of bausteine) {
    const { e, d } = b;
    if (e.typ === "uhr") {
      d.textContent = jetzt.toLocaleTimeString(T.locale, { hour: "2-digit", minute: "2-digit", ...(e.optionen.sekunden ? { second: "2-digit" } : {}), ...zone });
      if (!d.dataset.gepasst) { einpassen(d, FAKTOR.uhr); d.dataset.gepasst = 1; }
    } else if (e.typ === "datum") {
      d.textContent = jetzt.toLocaleDateString(T.locale, { ...(e.optionen.wochentag ? { weekday: "long" } : {}), day: "numeric", month: "long",
                                                           ...(e.optionen.jahr ? { year: "numeric" } : {}), ...zone });
      if (!d.dataset.gepasst) { einpassen(d, FAKTOR.datum); d.dataset.gepasst = 1; }
    } else if (e.typ === "countdown") {
      countdown(bausteine.find((x) => x.e === e));
    } else if (e.typ === "pdf" && !d.classList.contains("versteckt")) {
      pdfSeite(bausteine.find((x) => x.e === e));
    } else if (e.typ === "galerie" && !d.classList.contains("versteckt")) {
      galerieFolie(bausteine.find((x) => x.e === e));
    } else if (e.typ === "meldung" && !d.classList.contains("versteckt")) {
      const m = meldungen[e.optionen.entity];
      if (m && Date.now() - m.seit > e.optionen.dauer * 1000) zeigen(b, false);
    }
  }
}

// ---------- Radio ----------
const radio = $("radio");
let radioUrl = "", radioFehler = 0;
function radioSetzen(d) {
  const r = d.ton === "radio" && d.radio && !VORSCHAU ? d.radio : null;
  radio.volume = Math.max(0, Math.min(1, (d.lautstaerke ?? 70) / 100));
  const url = r ? r.url : "";
  if (url !== radioUrl) {
    radioUrl = url; radioFehler = 0;
    if (url) { radio.src = url; radio.play().catch(() => {}); } else { radio.pause(); radio.removeAttribute("src"); radio.load(); }
  } else if (url && radio.paused) {
    radio.play().catch(() => {});
  }
}
// Abbruch des Senders: nach kurzer Pause neu verbinden (länger warten, je öfter es scheitert).
// NICHT auf "stalled" reagieren: mit Puffer lädt der Browser zeitweise nichts nach und meldet das – das ist normal.
function radioNeu() {
  if (!radioUrl) return;
  const url = radioUrl;
  setTimeout(() => { if (radioUrl === url) { radio.src = url; radio.play().catch(() => {}); } }, Math.min(60, 5 * ++radioFehler) * 1000);
}
for (const ereignis of ["error", "ended"]) radio.addEventListener(ereignis, radioNeu);
radio.addEventListener("playing", () => { radioFehler = 0; });
// Einspieler mit Ton: Radio solange stumm
window.addEventListener("einspieler-start", (e) => { if (e.detail.ton) radio.muted = true; });
window.addEventListener("einspieler-ende", () => { radio.muted = false; });
// Wache: läuft die Wiedergabezeit 90 s nicht weiter (obwohl ein Sender gewählt ist), neu verbinden
let radioZeit = -1, radioSteht = 0;
setInterval(() => {
  if (!radioUrl) { radioSteht = 0; return; }
  if (radio.currentTime !== radioZeit) { radioZeit = radio.currentTime; radioSteht = 0; return; }
  if (++radioSteht >= 9) { radioSteht = 0; radio.src = radioUrl; radio.play().catch(() => {}); }
}, 10000);

// ---------- Laden ----------
// seit 0.90.1: Lebenszeichen für den Player-Agenten (Direktmodus mit Offline-Kopie). Je Abruf ein einziges
// requestAnimationFrame – kommt es, zeichnet Chromium wirklich; der nächste Abruf meldet das mit bild=1. Fehlt es 90 s,
// startet der Agent den Browser neu, auch ohne Server (Kaltstart 2026-12-10: weißes Bild, JavaScript lief weiter oder
// nicht). Der Server ignoriert den Wert. Kein Dauer-requestAnimationFrame: das hielte die Bildpipeline wach.
let gezeichnet = false, laedt = false;
// seit 0.94: Das Logo beim Laden verschwindet, sobald das erste echte Bild gezeichnet ist (zwei Bilder später) – nie
// liegt es über laufendem Inhalt. Beim Nachladen (neue Version) erscheint es von selbst wieder.
function ladebildWeg() {
  const l = $("laden");
  if (l && !l.dataset.weg) { l.dataset.weg = "1"; requestAnimationFrame(() => requestAnimationFrame(() => l.remove())); }
}

async function laden() {
  if (laedt) return;                            // nur ein Abruf zugleich – sonst überschreibt eine alte Antwort eine neue
  laedt = true;
  const bild = gezeichnet;
  gezeichnet = false;
  requestAnimationFrame(() => { gezeichnet = true; });
  // seit 0.93: für die Hinweise der Stimmung – kann der Browser 4K/H.265, welche Clips liefen nicht
  const sti = (STIMMUNG_H265 ? "&h265=" + STIMMUNG_H265 : "")
              + (STIMMUNG_FEHLER.size ? "&sti_fehler=" + encodeURIComponent([...STIMMUNG_FEHLER].join(",")) : "");
  try {
    const r = await fetch(A("/daten.json?tv=" + encodeURIComponent(TV) + (VORSCHAU_LAYOUT ? "&layout=" + encodeURIComponent(VORSCHAU_LAYOUT) : "")
                            + (ENTWURF ? "&entwurf=" + encodeURIComponent(ENTWURF) : "") + (KETTE ? "&kette=1" : "") + (bild ? "&bild=1" : "") + sti),
                          { cache: "no-store", signal: frist(20000) });
    // seit 0.70: per Code gekoppelter Fernseher-Browser, Gerät in der Verwaltung gelöscht → zurück zur Seite mit dem Code
    const koppel = /(?:^|;\s*)sc_koppel=(samsung|tv)/.exec(document.cookie);
    if (r.status === 403 && koppel) { location.replace("/" + koppel[1]); return; }
    const d = await r.json();
    if (!d || !d.ok) return;
    // seit 0.28.1: nach einem Update (andere Version im Dienst) sofort mit dem neuen Code neu laden
    if (d.version) {
      if (!seitenVersion) seitenVersion = d.version;
      else if (d.version !== seitenVersion) { location.reload(); return; }
    }
    daten = d;
    T = TEXTE[d.sprache] || TEXTE.de;
    document.documentElement.lang = d.sprache || "de";
    taktSetzen(d.takt);
    const lj = JSON.stringify(d.layout);
    if (lj !== layoutJson) { layoutJson = lj; bauen(d.layout); }
    if (!d.layout.schwarz) { hintergrund(d.layout); fuellen(); }
    ladebildWeg();
    schnee(d.layout);                                         // seit 0.95: Schneefall am Layout
    if (player) player.setze(d); else { ZEIT.abweichung = d.zeit_abweichung_ms || 0; ZEIT.zone = d.zeitzone || null; }
    // Quellenhinweis für das eigene Wetter (Lizenz CC BY 4.0 von MET Norway)
    $("quelle").textContent = d.wetter && d.wetter.quelle === "MET Norway" && !d.layout.schwarz ? T.wetterQuelle : "";
    radioSetzen(d);
    meldungExtern(d.meldung_extern);
    durchsage(d.durchsage);
    alarmZeigen(d.alarm);
    fernwartungZeigen(d.fernwartung);
    offlineZeigen(d.player_offline);
  } catch (_) { /* nächster Versuch */ } finally { laedt = false; }
}

// Offline-Kopie (seit 0.51): Der Player erreicht den Server nicht und zeigt den letzten Stand – oben rechts steht solange
// eine durchgestrichene Weltkugel. Das Feld setzt nur der lokale Dienst des Players, nie der Server.
function offlineZeigen(an) {
  let el = $("offline");
  if (!an) { if (el) el.hidden = true; return; }
  if (!el) { el = document.createElement("div"); el.id = "offline"; el.className = "mdi mdi-web-off"; document.body.appendChild(el); }
  el.hidden = false;
}

// Fernwartung (seit 0.33): Nur im Direktmodus eines Pi setzt der Server das Feld – solange ein Terminal zu diesem Pi
// offen ist, steht der Hinweis oben rechts (im Stream-Modus blendet ihn mpv auf dem Pi ein, nicht die geteilte Seite).
function fernwartungZeigen(an) {
  let el = $("fernwartung");
  if (!an) { if (el) el.hidden = true; return; }
  if (!el) { el = document.createElement("div"); el.id = "fernwartung"; document.body.appendChild(el); }
  el.textContent = T.fernwartung;
  el.hidden = false;
}

// Meldung per Webhook (seit 0.16): Banner über jedem Layout, auch bei „schwarz“
function meldungExtern(m) {
  const el = $("meldung-extern");
  if (!m || m.bis * 1000 < Date.now()) { el.hidden = true; return; }
  el.textContent = m.text;
  el.className = m.stil === "warnung" ? "warnung" : "";
  el.hidden = false;
}

// Notfall-Vollbild (seit 0.21): rotes Vollbild über allem (auch über „schwarz“), bis es beendet wird; optional
// alle 10 s ein Warnton (erzeugt im Browser, keine Datei). Radio und Ton der Kameras solange stumm.
let alarmId = null, alarmTon = null, alarmCtx = null;
function alarmPiepen() {
  try {
    alarmCtx = alarmCtx || new AudioContext();
    const t0 = alarmCtx.currentTime;
    for (let i = 0; i < 3; i++) {
      const osc = alarmCtx.createOscillator(), g = alarmCtx.createGain();
      osc.frequency.value = i % 2 ? 660 : 880; osc.connect(g); g.connect(alarmCtx.destination);
      g.gain.setValueAtTime(0.0001, t0 + i * 0.6); g.gain.exponentialRampToValueAtTime(0.5, t0 + i * 0.6 + 0.05);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + i * 0.6 + 0.5);
      osc.start(t0 + i * 0.6); osc.stop(t0 + i * 0.6 + 0.55);
    }
  } catch (_) { /* ohne Ton */ }
}
function alarmZeigen(a) {
  const el = $("alarm");
  if (!a) {
    if (alarmId) { el.hidden = true; alarmId = null; clearInterval(alarmTon); alarmTon = null; radio.muted = false; }
    return;
  }
  $("alarm-text").textContent = a.text;
  $("alarm-titel").textContent = "⚠ " + T.alarm;
  el.hidden = false;
  if (a.id === alarmId) return;
  alarmId = a.id; radio.muted = true;
  clearInterval(alarmTon); alarmTon = null;
  if (a.ton) { alarmPiepen(); alarmTon = setInterval(alarmPiepen, 10000); }
}

// Aufruf (seit 0.83): letzte Aufrufe im Baustein „Aufruf“, ein neuer Aufruf optional einige Sekunden als Vollbild, Ton
// (Gong/Sprache) einmal je Aufruf. Kommt nur über /durchsage.json (nie gespeichert); der Text ist schon in der Anzeige-Art
// der Installation (nur Nummer: kein Name). Ohne Server keine Aufrufe.
let AUFRUF = null, aufrufTonId = null;
const aufrufTon = new Audio();
function aufrufBausteine() {
  document.querySelectorAll(".baustein.typ-aufruf").forEach((d) => {
    const b = bausteine.find((x) => x.d === d), n = b ? b.e.optionen.anzahl || 5 : 5;
    const ziel = d.querySelector(".aufrufe");
    if (!ziel) return;
    ziel.replaceChildren(...((AUFRUF && AUFRUF.letzte) || []).slice(0, n).map((a) => {
      const z = document.createElement("div"); z.className = "zeile";
      const w = document.createElement("span"); w.className = "wer"; w.textContent = a.text;
      const r = document.createElement("span"); r.className = "ziel"; r.textContent = a.ziel;
      z.append(w, r); return z;
    }));
  });
}
function aufrufZeigen(x) {
  AUFRUF = x || null;
  aufrufBausteine();
  const v = $("aufruf-voll"), neu = AUFRUF && AUFRUF.neu, erster = AUFRUF && AUFRUF.letzte && AUFRUF.letzte[0];
  if (neu && neu.bis && neu.bis * 1000 > Date.now() && erster) {
    $("aufruf-voll-text").textContent = erster.text; $("aufruf-voll-ziel").textContent = erster.ziel; v.hidden = false;
  } else v.hidden = true;
  if (!neu || neu.id === aufrufTonId) return;
  aufrufTonId = neu.id;
  const u = (neu.audio || [])[0];
  if (!u) return;
  window.dispatchEvent(new CustomEvent("durchsage-start"));
  const ende = () => window.dispatchEvent(new CustomEvent("durchsage-ende"));
  aufrufTon.src = u; aufrufTon.volume = 1; aufrufTon.onended = ende; aufrufTon.onerror = ende;
  aufrufTon.play().catch(ende);
}

// Google-Bewertungen (seit 0.89): nur live und nur im Speicher dieser Seite. Höchstens jede Minute neu gefragt – der
// Server holt sie selbst höchstens einmal je eingestelltem Abstand und nur in den Arbeitsspeicher. Keine Antwort (kein
// Internet, nichts freigegeben): ausgeblendet. Wechsel nach der Uhr, damit alle Bildschirme dieselbe Bewertung zeigen.
const bewertungDa = (b) => !!(b.bwQuelle && b.bw && b.bw.da && b.bw.quelle === b.bwQuelle && (b.bw.bewertungen || []).length);
function bewertungenHolen(b) {
  if (!bausteine.includes(b)) return;            // Layout gewechselt: dieser Baustein ist weg (auch kein neuer Versuch)
  const q = b.bwQuelle;
  if (!q) { b.bw = null; return; }
  // nichts da (erster Abruf läuft noch, nichts freigegeben): nach 10 s wieder fragen – der Server antwortet aus dem
  // Arbeitsspeicher, Google fragt er trotzdem höchstens einmal je Abstand
  if (b.bwLaedt || (b.bw && b.bw.quelle === q && Date.now() - b.bwZeit < (bewertungDa(b) ? 60000 : 10000))) return;
  b.bwLaedt = true;
  fetch(A("/bewertungen/" + encodeURIComponent(q) + ".json?tv=" + encodeURIComponent(TV)), { cache: "no-store", signal: frist(30000) })
    .then((r) => (r.ok ? r.json() : { da: false })).catch(() => ({ da: false }))
    .then((x) => {
      b.bw = Object.assign(x && typeof x === "object" ? x : { da: false }, { quelle: q });
      b.bwZeit = Date.now(); b.bwLaedt = false; b.bwMarke = "";
      const sichtbar = b.e.sichtbar && bedingungErfuellt(b.e.bedingung) && imZeitraum(b.e) && bewertungDa(b);
      zeigen(b, sichtbar);
      bewertungZeigen(b);
      if (!bewertungDa(b)) setTimeout(() => bewertungenHolen(b), 10500);
    });
}
function bewertungZeigen(b) {
  if (!bewertungDa(b)) return;
  const x = b.bw, d = b.d, o = b.e.optionen;
  const liste = x.bewertungen.slice(0, o.anzahl || 5);
  const r = liste[Math.floor(Date.now() / 1000 / Math.max(5, o.wechsel_s || 12)) % liste.length];
  const marke = [x.quelle, r.id, liste.length, d.clientWidth, d.clientHeight].join("|");
  if (b.bwMarke === marke) return;
  b.bwMarke = marke;
  d.style.fontSize = Math.max(10, Math.min(d.clientHeight / 8, d.clientWidth / 17)) + "px";      // am Fernseher aus der Ferne lesbar
  d.querySelector(".titel").textContent = o.titel || x.ort || "";
  d.querySelector(".schnitt").textContent = x.bewertung != null ? `★ ${zahl(x.bewertung, 1)} · ${T.bew.n(x.anzahl || 0)}` : "";
  d.querySelector(".sterne").textContent = "★".repeat(r.sterne) + "☆".repeat(5 - r.sterne);
  d.querySelector(".text").textContent = r.text;
  const img = d.querySelector(".autor img");
  if (r.foto) { img.src = A(r.foto); img.hidden = false; } else { img.hidden = true; img.removeAttribute("src"); }
  d.querySelector(".autor .name").textContent = r.autor;
  const besuch = r.besuch ? `${T.bew.besuch} ${r.besuch.slice(5)}/${r.besuch.slice(0, 4)}` : "";
  d.querySelector(".autor .wann").textContent = [r.wann, besuch].filter(Boolean).join(" · ");
  d.querySelector(".auswahl").textContent = T.bew.auswahl;
  const q = d.querySelector(".qr");
  q.hidden = !o.qr || !x.maps;
  if (!q.hidden && b.bwQr !== x.maps && typeof qrcode === "function") {
    b.bwQr = x.maps;
    qrcode.stringToBytes = qrcode.stringToBytesFuncs["UTF-8"];
    const qr = qrcode(0, "M"); qr.addData(x.maps); qr.make();
    q.innerHTML = qr.createSvgTag({ cellSize: 4, margin: 2, scalable: true });
  }
  if (!einpassenBewertung(d)) b.bwMarke = "";       // noch unsichtbar (keine Maße): beim nächsten Takt neu einpassen
}
// Alles muss hineinpassen – vor allem die Namensnennung im Fuß („Google Maps“, „Ausgewählte Bewertungen“): erst weniger
// Textzeilen (bis 1), dann kleinere Schrift
function einpassenBewertung(d) {
  if (!d.clientHeight || !d.clientWidth) return false;
  const t = d.querySelector(".text"), bew = d.querySelector(".bew");
  const passt = () => d.scrollHeight <= d.clientHeight + 1 && d.scrollWidth <= d.clientWidth + 1 && bew.scrollHeight <= bew.clientHeight + 1;
  let zeilen = 4, groesse = parseFloat(d.style.fontSize) || 20;
  t.style.webkitLineClamp = zeilen;
  while (!passt() && zeilen > 1) { zeilen -= 1; t.style.webkitLineClamp = zeilen; }
  while (!passt() && groesse > 10) { groesse *= 0.9; d.style.fontSize = groesse + "px"; }
  return true;
}
setInterval(() => { for (const b of bausteine) if (b.e.typ === "bewertungen") bewertungZeigen(b); }, 1000);

// Durchsage (seit 0.19): Fenster zeigen, Gong und Sprache nacheinander abspielen; Radio und Tierton solange leiser
let durchsageId = null;
const durchsageTon = new Audio();
function durchsage(x) {
  const el = $("durchsage");
  if (!x || x.bis * 1000 < Date.now()) { el.hidden = true; durchsageId = null; return; }
  $("durchsage-text").textContent = x.text;
  el.hidden = false;
  if (x.id === durchsageId) return;
  durchsageId = x.id;
  const liste = [...(x.audio || [])];
  if (!liste.length) return;
  window.dispatchEvent(new CustomEvent("durchsage-start"));
  const naechste = () => {
    const u = liste.shift();
    if (!u) { window.dispatchEvent(new CustomEvent("durchsage-ende")); return; }
    durchsageTon.src = u; durchsageTon.volume = 1;
    durchsageTon.play().catch(naechste);
  };
  durchsageTon.onended = naechste; durchsageTon.onerror = naechste;
  naechste();
}
window.addEventListener("durchsage-start", () => { radio.dataset.vorher = radio.volume; radio.volume = Math.min(radio.volume, 0.15); });
window.addEventListener("durchsage-ende", () => { if (radio.dataset.vorher) radio.volume = Number(radio.dataset.vorher); });

const start = Date.now();
laden(); setInterval(laden, 15000);
// Durchsagen und Notfall-Vollbild per Long-Polling (seit 0.29): der Datendienst antwortet, sobald sich etwas ändert
// (sonst nach 20 s) – sofort sichtbar, ohne alle 2 s zu fragen. Bei einem Fehler 2 s warten.
(async function durchsagenHolen() {
  if (VORSCHAU) return;
  let stand = "";
  for (;;) {
    try {
      const r = await (await fetch("/durchsage.json?tv=" + encodeURIComponent(TV) + "&stand=" + encodeURIComponent(stand),
                                       { cache: "no-store", signal: frist(35000) })).json();   // Server antwortet nach spätestens 20 s
      if (r.ok) { durchsage(r.durchsage); alarmZeigen(r.alarm); aufrufZeigen(r.aufruf); stand = r.stand || ""; }
      if (!r.stand) await new Promise((w) => setTimeout(w, 2000));     // älterer Datendienst ohne Long-Polling
    } catch (_) { stand = ""; await new Promise((w) => setTimeout(w, 2000)); }
  }
})();
setInterval(uhr, 1000);
// Speicher frei halten: alle 6 h einmal neu laden
setInterval(() => { if (new Date().getSeconds() < 5 && Date.now() - start > 6 * 3600 * 1000) location.reload(); }, 1000);
// Mauszeiger nach 3 s ohne Bewegung ausblenden (seit 0.36 – PC-Player, Browser-Geräte; Bewegung zeigt ihn wieder)
let zeigerZeit = null;
const zeigerWeg = () => { document.documentElement.style.cursor = "none"; };
addEventListener("mousemove", () => { document.documentElement.style.cursor = ""; clearTimeout(zeigerZeit); zeigerZeit = setTimeout(zeigerWeg, 3000); }, { passive: true });
zeigerZeit = setTimeout(zeigerWeg, 3000);
