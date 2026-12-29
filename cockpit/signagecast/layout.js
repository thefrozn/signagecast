// SignageCast – Layout-Editor (Reiter „Layout“). Wird vor tv.js geladen und nutzt dessen Hilfsfunktionen zur Laufzeit.
// PC/Tablet: Bausteine auf einer verkleinerten Fläche ziehen (verschieben) und an der Ecke größer/kleiner ziehen,
// alles rastet im Raster 48 x 27 ein. Handy: Liste mit Ein/Aus, Größe −/+ und Einstellungen.
"use strict";

let AUSWAHL = new Set();    // Mehrfachauswahl (GEWAEHLT = der Baustein, dessen Einstellungen rechts stehen)
let VORWAERTS = [];         // Wiederholen
let WARN = {};              // Warnungen je Baustein: { id: [Text, …] }
let LTASTEN = null;         // Kurzbefehle (document-weit, nur im Editor)

// Freie Stelle für einen neuen Baustein (zeilenweise, innerhalb des sicheren Rands), sonst leicht versetzt oben links
function freieStelle(els, w, h) {
  const frei = (x, y) => els.every((o) => !o.sichtbar || x + w <= o.x || o.x + o.w <= x || y + h <= o.y || o.y + o.h <= y);
  for (let y = 1; y + h <= 26; y++) for (let x = 1; x + w <= 47; x++) if (frei(x, y)) return [x, y];
  const n = els.length % 10;
  return [klemm(1 + n, 0, 48 - w), klemm(1 + n, 0, 27 - h)];
}
// Kontrast nach WCAG aus zwei CSS-Farben (rgb/rgba)
// Warnungen aus dem Layout selbst (auch ohne Vorschau): verdeckt, mehrere Live-Videos
// seit 0.88 (UI-Regel Punkt 21): Problem der Quelle eines Bausteins (Datenquelle, Playlist) – Warnsymbol mit Sprung zur Ursache
const elementProblem = (e) => {
  const o = (e && e.optionen) || {};
  return (o.quelle && dingProblem("quelle", o.quelle)) || (o.ordner && dingProblem("galerie", o.ordner)) || null;
};
function warnGeometrie(l) {
  const B = LB(), w = {}, els = l.elemente, dazu = (id, t) => { (w[id] = w[id] || []).push(t); };
  els.forEach((e, i) => {
    if (!e.sichtbar) return;
    const drueber = els.slice(i + 1).find((o) => o.sichtbar && (o.typ === "video" || o.typ === "flaeche" && (o.optionen.deckkraft ?? 100) >= 90 || o.karte) &&
      o.x <= e.x && o.y <= e.y && o.x + o.w >= e.x + e.w && o.y + o.h >= e.y + e.h);
    if (drueber) dazu(e.id, B.w.verdeckt);
  });
  const videos = els.filter((e) => e.sichtbar && e.typ === "video");
  if (videos.length > 1) videos.forEach((e) => dazu(e.id, B.w.videos(videos.length)));
  return w;
}
// Warnungen aus der Live-Vorschau (echte Schriftgrößen und Farben der TV-Seite). Seit 0.60 misst www/hinweise.js in der
// Vorschau selbst – dieselben Regeln gelten für das MCP-Werkzeug „preview“.
function warnVorschau(f) {
  const B = LB(), w = {};
  let roh = {};
  try { roh = f && f.contentWindow && typeof f.contentWindow.scHinweise === "function" ? f.contentWindow.scHinweise() : {}; } catch (_) { return w; }
  for (const [id, liste] of Object.entries(roh || {})) {
    const t = liste.map((h) => (h.art === "klein" ? B.w.klein(h.px) : h.art === "kontrast" ? B.w.kontrast(h.wert) : h.art === "ueberlauf" ? B.w.ueberlauf : "")).filter(Boolean);
    if (t.length) w[id] = t;
  }
  return w;
}
// welche Arten von Datenquellen ein Baustein anbietet
// Kalender als Symbole (seit 0.28): Vorschläge und Müll-Vorlage
const SYM_VORSCHLAG = ["mdi-trash-can", "mdi-trash-can-outline", "mdi-delete-variant", "mdi-leaf", "mdi-flower", "mdi-newspaper-variant",
  "mdi-package-variant", "mdi-recycle", "mdi-bottle-soda", "mdi-sofa", "mdi-biohazard", "mdi-pine-tree", "mdi-calendar", "mdi-calendar-star",
  "mdi-cake-variant", "mdi-school", "mdi-briefcase", "mdi-bell"];
const SYM_TEXTE = {
  de: { text: "Titel enthält", icon: "Symbol", farbe: "Farbe", neu: "Regel hinzufügen", vorlage: "Müll-Vorlage einfügen", weg: "entfernen",
        hilfe: "Für Termine, deren Titel den Text enthält (ohne Groß-/Kleinschreibung). Gleiche Symbole erscheinen nur einmal.",
        muell: [["Rest", "mdi-trash-can", "#9e9e9e"], ["Bio", "mdi-leaf", "#5aa646"], ["Papier", "mdi-newspaper-variant", "#3d8cd0"],
                ["Gelb", "mdi-recycle", "#f2c200"], ["Wertstoff", "mdi-recycle", "#f2c200"], ["Sperr", "mdi-sofa", "#a07850"], ["Problem", "mdi-biohazard", "#e05050"]] },
  en: { text: "Title contains", icon: "Icon", farbe: "Colour", neu: "Add rule", vorlage: "Insert waste template", weg: "remove",
        hilfe: "For events whose title contains the text (case-insensitive). The same icon appears only once.",
        muell: [["Residual", "mdi-trash-can", "#9e9e9e"], ["Organic", "mdi-leaf", "#5aa646"], ["Paper", "mdi-newspaper-variant", "#3d8cd0"],
                ["Recycl", "mdi-recycle", "#f2c200"], ["Bulky", "mdi-sofa", "#a07850"], ["Hazard", "mdi-biohazard", "#e05050"]] },
};
const QUELL_ARTEN = { webcam: ["video"], kalender: ["ical", "csv"], apibild: ["bild", "json"], apiliste: ["json", "rss", "ical", "text", "csv"],
  diagramm: ["json", "text", "csv"], apiwert: ["json", "text", "rss", "ical", "csv"], anzeige: ["json", "text", "csv"], countdown: ["json", "text", "ical", "csv"], liste: ["csv", "json"],
  bewertungen: ["google"] };     // Google-Quellen nur hier (seit 0.89) – ihre Werte stehen nie in daten.json
const WAHL = { herkunft: ["kanal", "medien"], ansicht: ["liste", "symbole"], darstellung: ["balken", "ampel"], anpassung: ["einpassen", "fuellen"], modus: ["einbetten", "bild"],
  rand: ["schwarz", "unscharf"], reihenfolge: ["eigene", "name", "neu", "zufall"], uebergang: ["blenden", "hart"] };   // Galerie seit 0.45
// Schriftvorschau in Auswahllisten (seit 0.45.1 per Skript – Cockpit lässt style="…" im HTML nicht zu)
const schriftVorschau = (w) => w.querySelectorAll("option[data-schrift]").forEach((o) => { o.style.fontFamily = `'${o.dataset.schrift}'`; });
const galerieOptionen = (w, leer) => `<option value="">${esc(leer)}</option>` + ((E.galerie && E.galerie.ordner) || [])
  .map((o) => `<option value="${esc(o.id)}" ${o.id === w ? "selected" : ""}>${esc(o.name)}</option>`).join("");
const ENT_DOMAINS = { temperatur: ["weather", "sensor"], wetterlage: ["weather"], feuchte: ["weather", "sensor"], wind: ["weather", "sensor"],
  kamera: ["camera"], kalender: ["calendar"], meldung: ["input_text", "sensor", "text"] };

let LS = null;            // Arbeitskopie aller Layouts
let LAYOUT_ZIEL = null;   // seit 0.88: #layout/<kennung> öffnet dieses Layout direkt im Editor (auch im Seitenpanel)
const LAYOUT_GEAENDERT = () => !!(LS && GEAENDERT);   // ungespeicherte Arbeitskopie (für Seitenpanel und direkte Adressen)
let LI = 0;               // gewähltes Layout
let GEWAEHLT = null;      // gewählter Baustein (id)
let letzterKlick = null;  // Stelle des letzten Klicks auf die Leinwand (Durchschalten übereinanderliegender Bausteine)
let VERLAUF = [];         // Rückgängig
let GEAENDERT = false;
let VORSCHAU = null;      // Werte für die Vorschau

// ---------- Live-Vorschau (seit 0.55) ----------
// Die echte TV-Seite läuft verkleinert unter der Leinwand (www/vorschau.html in einem eingebetteten Fenster). Der Entwurf
// geht ungespeichert an den Dienst (/api/vorschau/entwurf, nur im Speicher), die Seite holt ihn mit ?entwurf=<Kennung>.
// Adressen: in Cockpit externe Kanäle (gleicher Ursprung, kein Kopf X-SignageCast), im Docker-Betrieb /tvseite/.
window.SC_VORSCHAU = {
  param: "",
  adr: (p) => (EIGEN ? "/tvseite" + p : "/cockpit/channel/" + cockpit.transport.csrf_token + "?" + window.btoa(JSON.stringify(
    { payload: "http-stream2", address: "127.0.0.1", port: 8080, method: "GET", path: p, headers: {}, binary: "raw", external: {} }))),
};
let EIG_REITER = "inhalt";  // seit 0.59: Reiter der Baustein-Eigenschaften (Inhalt, Aussehen, Wann; seit 0.90 Animation)
try { EIG_REITER = localStorage.getItem("signagecast-eig-reiter") || "inhalt"; } catch (_) { /* egal */ }
let ZOOM = 0;               // seit 0.59: 0 = einpassen, sonst Maßstab zur echten Größe (1 = 1920 px breit)
const ZOOM_STUFEN = [0.5, 0.75, 1, 1.5, 2];
const AUSSEHEN_OPT = ["farbe", "deckkraft", "anpassung", "laufband", "zoom", "spiegeln", "bewegung"];
// Saison-Deko (seit 0.95) – wie DEKO_GRUPPEN, DEKO_ZEITRAUM, DEKO_HAENGT und DEKO_FARBIG in app/layouts.py (ein Test hält beide gleich)
const DEKO_GRUPPEN = { weihnachten: ["lichterkette", "kugeln", "stern", "geschenke", "zuckerstange", "schneeflocke", "tannenbaum", "tannenbaum_flach", "tannenzweig", "girlande"],
                       silvester: ["feuerwerk", "sektglaeser", "luftschlangen", "jahreszahl"] };
const DEKO_ZEITRAUM = { weihnachten: ["12-01", "12-26"], silvester: ["12-27", "01-06"] };
const DEKO_HAENGT = ["lichterkette", "kugeln", "girlande", "tannenzweig"];
const DEKO_FARBIG = ["tannenbaum_flach"];                // seit 0.96: nur er nimmt eine Farbe an, die KI-Bilder färbt man nicht um
const DEKO_BILD = (o) => (["tannenbaum", "tannenbaum_flach"].includes(o) ? o.replace(/_/g, "-") + ".svg" : o + "-klein.webp");
// Zeitraum der Gruppe als ab/bis mit Jahreszahl (zählt nicht – „jedes Jahr“); über Silvester endet er im Folgejahr
const dekoZeitraum = (g) => { const j = new Date().getFullYear(), [a, b] = DEKO_ZEITRAUM[g];
  return { ab: `${j}-${a}`, bis: `${b < a ? j + 1 : j}-${b}`, jaehrlich: true }; };
const VS = { an: true, id: "", tageszeit: "", takt: null, fenster: null, rand: false, warnTakt: null, nachLaden: null };
try { VS.an = localStorage.getItem("signagecast-vorschau") !== "skizze"; VS.rand = localStorage.getItem("signagecast-rand") === "1"; } catch (_) { /* egal */ }
// Hilfslinien (seit 0.55): beim Verschieben/Größe ändern Linien, wo Kanten oder Mitten mit anderen Bausteinen oder der
// Bildmitte übereinstimmen. Das Raster (48 × 27 Felder) bleibt die Einheit – es wird nichts verschoben, nur gezeigt.
function hilfslinien(lw, e, alle) {
  lw.querySelectorAll(".lw-linie").forEach((x) => x.remove());
  if (!e) return;
  const andere = alle.filter((o) => o.id !== e.id && o.sichtbar);
  const achsen = [["x", "w", 48, 24], ["y", "h", 27, 13.5]];
  for (const [p, g, max, mitte] of achsen) {
    const eig = [e[p], e[p] + e[g] / 2, e[p] + e[g]];
    const ziele = new Map([[mitte, [0, p === "x" ? 27 : 48]]]);
    for (const o of andere) {
      for (const v of [o[p], o[p] + o[g] / 2, o[p] + o[g]]) {
        const q = p === "x" ? "y" : "x", h = p === "x" ? "h" : "w";
        const [a, b] = ziele.get(v) || [Infinity, -Infinity];
        ziele.set(v, [Math.min(a, o[q], e[q]), Math.max(b, o[q] + o[h], e[q] + e[h])]);
      }
    }
    for (const v of new Set(eig)) {
      if (!ziele.has(v) || v <= 0 || v >= max) continue;
      const [a, b] = ziele.get(v), li = document.createElement("div");
      li.className = "lw-linie " + (p === "x" ? "senkrecht" : "waagrecht") + (v === mitte ? " mitte" : "");
      const quer = p === "x" ? 27 : 48;
      Object.assign(li.style, p === "x" ? { left: v / 48 * 100 + "%", top: a / quer * 100 + "%", height: (b - a) / quer * 100 + "%" }
                                         : { top: v / 27 * 100 + "%", left: a / quer * 100 + "%", width: (b - a) / quer * 100 + "%" });
      lw.appendChild(li);
    }
  }
}
function vorschauFenster(huelle) {
  if (!huelle) return;
  let f = huelle.querySelector("iframe.lw-vorschau");
  if (!VS.an || !VS.id) { if (f) f.remove(); VS.fenster = null; return; }
  if (!f) {
    window.SC_VORSCHAU.param = `tv=${encodeURIComponent(E.fernseher[0].id)}&vorschau=1&entwurf=${VS.id}`;
    f = document.createElement("iframe");
    f.className = "lw-vorschau"; f.title = "Vorschau"; f.tabIndex = -1;
    f.setAttribute("aria-hidden", "true");
    f.src = window.SC_VORSCHAU.adr("/vorschau.html");
    huelle.prepend(f);
  }
  VS.fenster = f;
  const lw = huelle.querySelector(".leinwand");
  const passen = () => { if (lw) f.style.transform = `scale(${lw.clientWidth / 1920})`; };
  passen();
  if (!huelle.dataset.beobachtet && window.ResizeObserver) { huelle.dataset.beobachtet = "1"; new ResizeObserver(passen).observe(huelle); }
}
function vorschauSenden(layout) {
  if (!VS.an) return;
  clearTimeout(VS.takt);
  VS.takt = setTimeout(async () => {
    try {
      const r = await senden("/api/vorschau/entwurf", { id: VS.id, layout, tageszeit: VS.tageszeit });
      const neu = r.id !== VS.id;
      VS.id = r.id;
      const f = VS.fenster, w = f && f.isConnected && f.contentWindow;
      if (!neu && w && typeof w.laden === "function") w.laden();
      else vorschauFenster(document.querySelector(".lw-huelle"));
      clearTimeout(VS.warnTakt);                 // seit 0.58: Warnungen aus der fertig gezeichneten Vorschau
      VS.warnTakt = setTimeout(() => { if (VS.nachLaden) VS.nachLaden(); }, neu ? 4000 : 1800);
    } catch (_) { /* Vorschau ist Komfort – Fehler nicht melden */ }
  }, 250);
}
let ANSICHT = "liste";
let LTEIL = "designer", LSUCHE = "";   // seit 0.66: Reiter des offenen Layouts (uebersicht | designer | verlauf) und Suche in der Liste    // seit 0.17.2: „liste“ (Kacheln aller Layouts) oder „editor“ (ein Layout)

async function layoutSeite(inhalt) {
  const L = LTEXTE[E.sprache] || LTEXTE.de;
  if (!LS) { LS = JSON.parse(JSON.stringify(E.layouts)); GEAENDERT = false; VERLAUF = []; ANSICHT = "liste"; }
  if (LAYOUT_ZIEL) {                                    // seit 0.88: direkte Adresse auf ein Layout
    const i = LS.findIndex((l) => l.id === LAYOUT_ZIEL);
    if (i >= 0 && !(GEAENDERT && i !== LI)) { LI = i; ANSICHT = "editor"; }
    LAYOUT_ZIEL = null;
  }
  const [ents, vorl, vd] = await Promise.all([entitaeten(), holen("/api/vorlagen"), holen("/api/vorschau/daten?tv=" + encodeURIComponent(E.fernseher[0].id)).catch(() => null)]);
  VORSCHAU = vd && vd.ok ? vd : null;
  const handy = () => window.innerWidth < 700;
  const lay = () => LS[LI];
  const merken = () => { VERLAUF.push(JSON.stringify(LS)); if (VERLAUF.length > 40) VERLAUF.shift(); VORWAERTS = []; GEAENDERT = true; };
  const B = LB();
  const zurueck = () => { if (!VERLAUF.length) return; VORWAERTS.push(JSON.stringify(LS)); LS = JSON.parse(VERLAUF.pop()); LI = Math.min(LI, LS.length - 1); GEAENDERT = true; zeichnen(); };
  const vor = () => { if (!VORWAERTS.length) return; VERLAUF.push(JSON.stringify(LS)); LS = JSON.parse(VORWAERTS.pop()); LI = Math.min(LI, LS.length - 1); GEAENDERT = true; zeichnen(); };
  const gewaehlte = () => lay().elemente.filter((x) => AUSWAHL.has(x.id));
  const neuZeichnen = () => { if (handy()) listeZeichnen(); else leinwandZeichnen(); eigenschaftenZeichnen(); const s = $("#lSpeichern"); if (s && GEAENDERT) s.textContent = L.speichern + " *"; };
  const nutzer = (id) => E.fernseher.filter((t) => t.layout === id || (t.zeitplan || []).some((z) => z.layout === id)).map((t) => t.name);

  const offen = () => {};     // seit 0.59 steht der Hintergrund im Reiter „Layout“ statt in einem zugeklappten Bereich
  const zeichnen = () => {
    const l = lay();
    if (LTEIL !== "designer") return nebenZeichnen();
    inhalt.innerHTML = `<datalist id="ents">${ents.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</datalist>
      <div class="karte">
        <div class="zeile layoutkopf"><button class="knopf" id="lListe">← ${esc(L.alleLayouts)}</button>
          <input type="text" id="lName" class="layoutname" value="${esc(l.name)}" aria-label="${esc(L.name)}">
          <span class="leer"></span>
          <button class="knopf" id="lZurueck" title="Strg+Z" ${VERLAUF.length ? "" : "disabled"}><i class="mdi mdi-undo"></i> ${esc(L.rueckgaengig)}</button>
          <button class="knopf" id="lVor" title="Strg+Y" ${VORWAERTS.length ? "" : "disabled"}><i class="mdi mdi-redo"></i> ${esc(B.wiederholen)}</button>
          <button class="knopf haupt" id="lSpeichern" ${layoutGesperrt(l.id) ? "hidden" : ""}>${esc(L.speichern)}${GEAENDERT ? " *" : ""}</button></div>
        ${layoutGesperrt(l.id) ? nurAnsehen(T.zg.layoutFremd) : ""}
        ${lReiter()}
        ${nutzer(l.id).length ? `<p class="laeuft">● ${L.laeuftAuf(E.fernseher.filter((t) => t.layout === l.id || (t.zeitplan || []).some((z) => z.layout === l.id))
          .map((t) => verweis("fernseher/" + t.id, t.name)).join(", "))} – ${esc(L.laeuftHinweis)}</p>` : `<p class="leise">${esc(L.nichtVerwendet)}</p>`}
        <div class="zeile"><button class="knopf haupt" id="bPalette" aria-expanded="false" aria-controls="palette">${esc(B.baustein)}</button>
          ${handy() ? "" : `<span class="leer"></span><label for="lAnsicht">${esc(L.ansicht)}</label><select id="lAnsicht">${Object.keys(L.ansichtArt).map((k) => `<option value="${k}" ${(k === "vorschau") === VS.an ? "selected" : ""}>${esc(L.ansichtArt[k])}</option>`).join("")}</select>
          <label for="lZoom" title="${esc(B.zoomHilfe)}">${esc(B.zoom)}</label><select id="lZoom" title="${esc(B.zoomHilfe)}"><option value="0">${esc(B.einpassen)}</option>${ZOOM_STUFEN.map((z) => `<option value="${z}" ${z === ZOOM ? "selected" : ""}>${z * 100} %</option>`).join("")}</select>
          <label title="${esc(L.randHilfe)}"><input type="checkbox" id="lRand" ${VS.rand ? "checked" : ""}> ${esc(L.rand)}</label>
          <select id="lTz" aria-label="${esc(L.tzVorschau)}" ${VS.an ? "" : "hidden"}><option value="">${esc(L.tzAuto)}</option>${["morgen", "tag", "abend", "nacht"].map((z) => `<option value="${z}" ${z === VS.tageszeit ? "selected" : ""}>${esc(L.zeitName[z])}</option>`).join("")}</select>`}</div>
        <div class="palette" id="palette" hidden><p class="leise">${esc(B.leisteTitel)}</p>
          ${Object.keys(PALETTE).map((g) => `<div class="pal-gruppe"><h4>${esc(B.gruppen[g])}</h4><div class="pal-kacheln">${PALETTE[g].filter((t) => L.typ[t]).map((t) =>
            `<button type="button" class="pal-kachel" draggable="${!handy()}" data-typ="${t}" title="${esc(L.typ[t])}"><i class="mdi mdi-${TYP_SYMBOL[t] || "plus"}"></i><span>${esc(L.typ[t])}</span></button>`).join("")}</div></div>`).join("")}
          ${Object.keys(L.typ).filter((t) => !Object.values(PALETTE).flat().includes(t)).map((t) =>
            `<button type="button" class="pal-kachel" data-typ="${t}"><i class="mdi mdi-plus"></i><span>${esc(L.typ[t])}</span></button>`).join("")}</div>
        <p class="leise">${esc(handy() ? L.hinweisHandy : L.hinweisZiehen)}${!handy() && VS.an ? " " + esc(L.vorschauHinweis) : ""}</p>
        ${handy() ? "" : `<p class="leise">${esc(B.tasten)}</p>`}
        <div id="lWarn"></div>
      </div>
      <div class="layoutbereich"><div id="leinwandRahmen"></div><div class="lw-seite">${handy() ? "" : `<div class="karte" id="ebenen"></div>`}
        <div class="reiter seitenreiter" role="tablist">${["baustein", "layout"].map((r) => `<button type="button" role="tab" class="reiter-knopf" data-seite="${r}" aria-selected="false">${esc(B.seite[r])}</button>`).join("")}</div>
        <div class="karte" id="eigenschaften" role="tabpanel"></div>
        <div class="karte" id="layoutEig" role="tabpanel" hidden><h2>${esc(L.hgFarben)}</h2><p class="leise">${esc(B.layoutText)}</p>
          <div class="zeile"><label>${esc(L.hintergrund)}</label><select id="hgArt">${Object.keys(L.hgArt).map((k) => `<option value="${k}" ${k === l.hintergrund.art ? "selected" : ""}>${esc(L.hgArt[k])}</option>`).join("")}</select></div>
          <div class="eintrag" id="hgStil" ${l.hintergrund.art === "stil" ? "" : "hidden"}>
            <div class="zeile"><label>${esc(L.stil)}</label><select id="hgStilWahl">${Object.keys(L.stilArt).map((k) => `<option value="${k}" ${k === l.hintergrund.stil ? "selected" : ""}>${esc(L.stilArt[k])}</option>`).join("")}</select></div>
            <div class="stilbilder" id="stilBilder"></div>
            <div class="zeile"><label>${esc(L.wechsel)}</label><select id="hgWechsel">${Object.keys(L.wechselArt).map((k) => `<option value="${k}" ${k === l.hintergrund.wechsel ? "selected" : ""}>${esc(L.wechselArt[k])}</option>`).join("")}</select></div>
            <div class="zeile" ${l.hintergrund.wechsel === "diashow" ? "" : "hidden"} id="hgDiaZeile"><label>${esc(L.diashowMin)}</label><input type="number" id="hgDia" min="10" max="7200" value="${l.hintergrund.diashow_s || l.hintergrund.diashow_min * 60}"></div>
            <p class="leise">${esc(L.tzHinweis)}</p></div>
          <div class="eintrag" id="hgEigen" ${l.hintergrund.art === "bild" ? "" : "hidden"}>
            <div class="zeile"><label>${esc(L.hauptbild)}</label><input type="file" data-zeit="" accept="image/jpeg,image/png"><span class="leise">${esc(l.hintergrund.bild || "")}</span></div>
            <p class="leise">${esc(L.jeZeit)}</p>
            ${["morgen", "tag", "abend", "nacht"].map((z) => `<div class="zeile"><label>${esc(L.zeitName[z])}</label><input type="file" data-zeit="${z}" accept="image/jpeg,image/png">
              <span class="leise">${esc(l.hintergrund.bilder_tageszeit[z] || "")}</span>${l.hintergrund.bilder_tageszeit[z] ? `<button class="knopf gefahr" data-weg="${z}">${esc(L.entfernenKurz)}</button>` : ""}</div>`).join("")}</div>
          <div class="eintrag" id="hgGalerie" ${l.hintergrund.art === "galerie" ? "" : "hidden"}>
            <div class="zeile"><label>${esc(L.galHg)}</label><select id="hgGalOrdner" name="hgGalOrdner">${galerieOptionen(l.hintergrund.galerie, L.galKeinOrdner)}</select>${oeffnenKnopf("galerie", "hgGalOrdner", "galerie", l.hintergrund.galerie)}
              <label>${esc(L.galHgSek)}</label><input type="number" id="hgGalSek" min="5" max="3600" value="${l.hintergrund.galerie_s || 60}"></div>
            <p class="leise"><a href="#galerie">${esc(L.galOrdnerAnlegen)}</a></p></div>
          <div class="zeile" id="hgFarbZeile" ${l.hintergrund.art === "farbe" ? "" : "hidden"}><label>${esc(L.hgArt.farbe)}</label><input type="color" id="hgFarbe" value="${esc(l.hintergrund.farbe)}"></div>
          <div class="zeile"><label>${esc(L.bereich)}</label></div>
          <div class="zeile pos">${["x", "y", "w", "h"].map((k) => `<label>${{ x: "←", y: "↓", w: "↔", h: "↕" }[k]}<input type="number" data-bereich="${k}" value="${l.hintergrund.bereich[k]}"></label>`).join("")}
            <button class="knopf" id="hgGanz">${esc(L.ganzeFlaeche)}</button></div>
          <div class="zeile"><label>${esc(L.anpassung)}</label><select id="hgAnpassung">${Object.keys(L.anpassungArt).map((k) => `<option value="${k}" ${k === l.hintergrund.anpassung ? "selected" : ""}>${esc(L.anpassungArt[k])}</option>`).join("")}</select>
            <label>${esc(L.ausschnitt)}</label><select id="hgAusschnitt">${Object.keys(L.ausschnittArt).map((k) => `<option value="${k}" ${k === l.hintergrund.ausschnitt ? "selected" : ""}>${esc(L.ausschnittArt[k])}</option>`).join("")}</select></div>
          <div class="zeile"><label><input type="checkbox" id="hgNacht" ${l.hintergrund.nachts_dunkler ? "checked" : ""}> ${esc(L.nachtsDunkler)}</label>
            <label><input type="checkbox" id="hgDunkel" ${l.hintergrund.abdunkeln ? "checked" : ""}> ${esc(L.abdunkeln)}</label>
            <label ${l.hintergrund.art === "farbe" ? "hidden" : ""}><input type="checkbox" id="hgBewegen" ${l.hintergrund.bewegen ? "checked" : ""}> ${esc(L.bewegen)}</label></div>
          <div class="zeile"><label>${esc(L.schema)}</label><select id="thSchema">${Object.keys(L.schemaArt).map((k) => `<option value="${k}" ${k === l.thema.schema ? "selected" : ""}>${esc(L.schemaArt[k])}</option>`).join("")}</select>
            <label>${esc(L.karten)}</label><select id="thKarte">${Object.keys(L.kartenArt).map((k) => `<option value="${k}" ${k === (l.thema.karte || "weiss") ? "selected" : ""}>${esc(L.kartenArt[k])}</option>`).join("")}</select>
            <label>${esc(L.akzent)}</label><input type="color" id="thAkzent" value="${esc(l.thema.akzent)}">
            <label>${esc(L.schrift)}</label><select id="thSchrift">${SCHRIFTEN.map((k) => `<option data-schrift="${esc(k)}" ${k === l.thema.schrift ? "selected" : ""}>${esc(k)}</option>`).join("")}</select></div>
          <h3>${esc(L.schnee.titel)}</h3>
          <div class="zeile"><label for="lSchnee">${esc(L.schnee.stufe)}</label><select id="lSchnee">${["aus", "leicht", "dicht"].map((k) =>
            `<option value="${k}" ${k === ((l.schneefall || {}).stufe || "aus") ? "selected" : ""}>${esc(L.schnee[k])}</option>`).join("")}</select>
            <label ${l.schneefall ? "" : "hidden"}><input type="checkbox" id="lSchneeNur" ${(l.schneefall || {}).nur_bei_schnee ? "checked" : ""}> ${esc(L.schnee.nur)}</label></div>
          ${l.schneefall ? `<p class="leise" id="lSchneeLast">${esc(L.schnee.last)}</p>` : ""}
          <p class="leise">${esc(L.schnee.text)}</p>
        </div></div></div>`;
    inhalt.insertAdjacentHTML("beforeend", lLoeschenHtml(l));
    lReiterAnbinden(); lLoeschenAnbinden(l);
    schriftVorschau(inhalt);
    if (handy()) listeZeichnen(); else leinwandZeichnen();
    eigenschaftenZeichnen();
    // Kopf
    $("#lListe").onclick = () => {
      if (GEAENDERT && !confirm(L.verwerfen)) return;
      LS = JSON.parse(JSON.stringify(E.layouts)); GEAENDERT = false; VERLAUF = []; VORWAERTS = []; GEWAEHLT = null; AUSWAHL.clear(); ANSICHT = "liste"; listeAlle();
    };
    $("#lSpeichern").onclick = (e) => aktion(e.target, async () => {
      await speichernE({ layouts: LS }); LS = JSON.parse(JSON.stringify(E.layouts)); GEAENDERT = false; VERLAUF = []; VORWAERTS = []; zeichnen();
    }, L.gespeichert);
    $("#lZurueck").onclick = zurueck;
    $("#lVor").onclick = vor;
    const kopf = (f) => () => { merken(); f(); GEAENDERT = true; $("#lSpeichern").textContent = L.speichern + " *"; if (!handy()) leinwandZeichnen(); };
    $("#lName").oninput = kopf(() => { lay().name = $("#lName").value; });
    $("#hgArt").onchange = () => { merken(); lay().hintergrund.art = $("#hgArt").value; zeichnen(); offen(); };
    $("#hgStilWahl").onchange = () => { merken(); lay().hintergrund.stil = $("#hgStilWahl").value; zeichnen(); offen(); };
    $("#hgWechsel").onchange = () => { merken(); lay().hintergrund.wechsel = $("#hgWechsel").value; zeichnen(); offen(); };
    $("#hgDia").onchange = kopf(() => { const sek = klemm(Number($("#hgDia").value) || 600, 10, 7200); lay().hintergrund.diashow_s = sek; lay().hintergrund.diashow_min = klemm(Math.round(sek / 60), 1, 120); });
    $("#hgBewegen").onchange = kopf(() => { lay().hintergrund.bewegen = $("#hgBewegen").checked; });
    $("#hgGalOrdner").onchange = kopf(() => { lay().hintergrund.galerie = $("#hgGalOrdner").value; });
    $("#hgGalSek").onchange = kopf(() => { lay().hintergrund.galerie_s = Number($("#hgGalSek").value) || 60; });
    $("#hgNacht").onchange = kopf(() => { lay().hintergrund.nachts_dunkler = $("#hgNacht").checked; });
    $("#hgAnpassung").onchange = kopf(() => { lay().hintergrund.anpassung = $("#hgAnpassung").value; });
    $("#hgAusschnitt").onchange = kopf(() => { lay().hintergrund.ausschnitt = $("#hgAusschnitt").value; });
    // Schneefall (seit 0.95): „aus“ = Schlüssel fehlt
    $("#lSchnee").onchange = () => { merken(); const st = $("#lSchnee").value;
      if (st === "aus") delete lay().schneefall; else lay().schneefall = { stufe: st, nur_bei_schnee: !!(lay().schneefall || {}).nur_bei_schnee };
      GEAENDERT = true; zeichnen(); };
    $("#lSchneeNur").onchange = kopf(() => { if (lay().schneefall) lay().schneefall.nur_bei_schnee = $("#lSchneeNur").checked; });
    inhalt.querySelectorAll("[data-bereich]").forEach((i) => { i.onchange = kopf(() => { lay().hintergrund.bereich[i.dataset.bereich] = Number(i.value) || 0; }); });
    $("#hgGanz").onclick = () => { merken(); lay().hintergrund.bereich = { x: 0, y: 0, w: 48, h: 27 }; zeichnen(); offen(); };
    stilBilderZeigen(lay().hintergrund.stil);
    inhalt.querySelectorAll("#hgEigen input[type=file]").forEach((inp) => {
      inp.onchange = () => aktion(null, async () => {
        const f = inp.files[0]; if (!f) return;
        const b64 = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(f); });
        const d = await senden("/api/bilder", { daten: b64 });
        merken();
        if (inp.dataset.zeit) lay().hintergrund.bilder_tageszeit[inp.dataset.zeit] = d.bild; else lay().hintergrund.bild = d.bild;
        zeichnen(); offen();
      });
    });
    inhalt.querySelectorAll("#hgEigen [data-weg]").forEach((k) => {
      k.onclick = () => { merken(); lay().hintergrund.bilder_tageszeit[k.dataset.weg] = ""; zeichnen(); offen(); };
    });
    $("#hgFarbe").oninput = kopf(() => { lay().hintergrund.farbe = $("#hgFarbe").value; });
    $("#hgDunkel").onchange = kopf(() => { lay().hintergrund.abdunkeln = $("#hgDunkel").checked; });
    $("#thSchema").onchange = kopf(() => { lay().thema.schema = $("#thSchema").value; });
    $("#thKarte").onchange = kopf(() => { lay().thema.karte = $("#thKarte").value; });
    $("#thAkzent").oninput = kopf(() => { lay().thema.akzent = $("#thAkzent").value; });
    $("#thSchrift").onchange = kopf(() => { lay().thema.schrift = $("#thSchrift").value; });
    if ($("#lAnsicht")) $("#lAnsicht").onchange = () => {
      VS.an = $("#lAnsicht").value === "vorschau";
      try { localStorage.setItem("signagecast-vorschau", VS.an ? "vorschau" : "skizze"); } catch (_) { /* egal */ }
      zeichnen();
    };
    if ($("#lRand")) $("#lRand").onchange = () => {
      VS.rand = $("#lRand").checked;
      try { localStorage.setItem("signagecast-rand", VS.rand ? "1" : "0"); } catch (_) { /* egal */ }
      leinwandZeichnen();
    };
    if ($("#lZoom")) $("#lZoom").onchange = () => zoomSetzen(Number($("#lZoom").value));
    const rz = $("#leinwandRahmen");
    if (!handy()) rz.addEventListener("wheel", (ev) => {      // Strg+Mausrad: zoomen, die Stelle unter dem Mauszeiger bleibt stehen
      if (!(ev.ctrlKey || ev.metaKey)) return;
      ev.preventDefault();
      const passt = rz.clientWidth / 1920, jetzt = ZOOM || passt;
      let neu = ev.deltaY < 0 ? ZOOM_STUFEN.find((z) => z > jetzt * 1.01) : [...ZOOM_STUFEN].reverse().find((z) => z < jetzt * 0.99);
      if (neu === undefined) neu = ev.deltaY < 0 ? ZOOM_STUFEN[ZOOM_STUFEN.length - 1] : 0;
      if (neu && neu <= passt) neu = 0;
      const r = rz.getBoundingClientRect(), mx = ev.clientX - r.left, my = ev.clientY - r.top;
      const fx = (rz.scrollLeft + mx) / (jetzt * 1920), fy = (rz.scrollTop + my) / (jetzt * 1080);
      zoomSetzen(neu);
      const m = ZOOM || rz.clientWidth / 1920;
      rz.scrollLeft = fx * m * 1920 - mx; rz.scrollTop = fy * m * 1080 - my;
    }, { passive: false });
    inhalt.querySelectorAll("[data-seite]").forEach((k) => {
      k.onclick = () => { if (k.dataset.seite === "layout") { GEWAEHLT = null; AUSWAHL.clear(); neuZeichnen(); } };
    });
    if ($("#lTz")) $("#lTz").onchange = () => { VS.tageszeit = $("#lTz").value; vorschauSenden(lay()); };
    const pal = $("#palette");
    let palOffen = false;
    try { palOffen = localStorage.getItem("signagecast-palette") === "1"; } catch (_) { /* egal */ }
    const palZeigen = (an) => { pal.hidden = !an; $("#bPalette").setAttribute("aria-expanded", String(an)); try { localStorage.setItem("signagecast-palette", an ? "1" : "0"); } catch (_) { /* egal */ } };
    palZeigen(palOffen);
    $("#bPalette").onclick = () => palZeigen(pal.hidden);
    pal.querySelectorAll(".pal-kachel").forEach((k) => {
      k.onclick = () => { palZeigen(false); neuerBaustein(k.dataset.typ); };   // zu, damit der neue Baustein zu sehen ist
      k.ondragstart = (ev) => { ev.dataTransfer.setData("text/plain", "sc-baustein:" + k.dataset.typ); ev.dataTransfer.effectAllowed = "copy"; };
    });
  };
  // Zoom (seit 0.59): Hülle in echter Breite × Maßstab, der Rahmen scrollt; Vorschau und Bausteine skalieren mit
  const zoomSetzen = (z) => {
    ZOOM = z || 0;
    const rz = $("#leinwandRahmen"), h = rz && rz.querySelector(".lw-huelle");
    if (!h) return;
    rz.classList.toggle("gezoomt", !!ZOOM);
    h.style.width = ZOOM ? ZOOM * 1920 + "px" : "";
    const w = $("#lZoom"); if (w) w.value = String(ZOOM);
  };
  // Neuer Baustein an einer freien Stelle oder dort, wo er hingezogen wurde (x, y = Mitte in Feldern)
  const neuerBaustein = (typ, mx, my) => {
    merken();
    const [w, h] = STD_GROESSE[typ] || [6, 2];
    const [x, y] = mx == null ? freieStelle(lay().elemente, w, h) : [klemm(Math.round(mx - w / 2), 0, 48 - w), klemm(Math.round(my - h / 2), 0, 27 - h)];
    const e = { id: neueId().slice(0, 8), typ, x, y, w, h, sichtbar: true, karte: ["kachel", "vorhersage", "kalender"].includes(typ),
                ausrichtung: typ === "liste" ? "oben-links" : "links", optionen: JSON.parse(JSON.stringify(BAUSTEINE[typ] || {})), bedingung: null };
    if (typ === "saisondeko") Object.assign(e, dekoZeitraum(e.optionen.gruppe || "weihnachten"));   // seit 0.95: Voreinstellung je Gruppe
    lay().elemente.push(e); GEWAEHLT = e.id; AUSWAHL = new Set([e.id]); zeichnen();
  };
  // Mehrfachauswahl: duplizieren, kopieren/einfügen, entfernen, ausrichten, verteilen
  const kopien = (els, versatz) => els.map((x) => Object.assign(JSON.parse(JSON.stringify(x)), { id: neueId().slice(0, 8),
    x: klemm(x.x + versatz, 0, 48 - x.w), y: klemm(x.y + versatz, 0, 27 - x.h) }));
  const einfuegen = (neu) => {
    if (!neu.length) return;
    merken(); lay().elemente.push(...neu);
    AUSWAHL = new Set(neu.map((x) => x.id)); GEWAEHLT = neu[neu.length - 1].id; zeichnen();
  };
  const duplizieren = () => einfuegen(kopien(gewaehlte(), 1));
  const kopieren = () => { const g = gewaehlte(); if (!g.length) return false; try { localStorage.setItem("signagecast-ablage", JSON.stringify(g)); } catch (_) { /* egal */ } return true; };
  const ablageEinfuegen = () => {
    let g = null;
    try { g = JSON.parse(localStorage.getItem("signagecast-ablage") || "null"); } catch (_) { g = null; }
    if (Array.isArray(g)) einfuegen(kopien(g.filter((x) => x && L.typ[x.typ]), 1));
  };
  const entfernen = () => {
    if (!AUSWAHL.size) return;
    merken(); lay().elemente = lay().elemente.filter((x) => !AUSWAHL.has(x.id)); AUSWAHL.clear(); GEWAEHLT = null; zeichnen();
  };
  const ausrichten = (art) => {
    const g = gewaehlte(); if (g.length < 2) return;
    merken();
    const x0 = Math.min(...g.map((e) => e.x)), x1 = Math.max(...g.map((e) => e.x + e.w)), y0 = Math.min(...g.map((e) => e.y)), y1 = Math.max(...g.map((e) => e.y + e.h));
    for (const e of g) {
      if (art === "links") e.x = x0; else if (art === "rechts") e.x = x1 - e.w; else if (art === "hmitte") e.x = klemm(Math.round((x0 + x1 - e.w) / 2), 0, 48 - e.w);
      else if (art === "oben") e.y = y0; else if (art === "unten") e.y = y1 - e.h; else if (art === "vmitte") e.y = klemm(Math.round((y0 + y1 - e.h) / 2), 0, 27 - e.h);
    }
    neuZeichnen(); vorschauSenden(lay());
  };
  const verteilen = (p) => {
    const g = gewaehlte(), q = p === "x" ? "w" : "h"; if (g.length < 3) return;
    merken();
    g.sort((a, b) => a[p] - b[p]);
    const anfang = g[0][p], ende = Math.max(...g.map((e) => e[p] + e[q])), luecke = (ende - anfang - g.reduce((s, e) => s + e[q], 0)) / (g.length - 1);
    let pos = anfang;
    for (const e of g) { e[p] = Math.round(pos); pos += e[q] + luecke; }
    neuZeichnen(); vorschauSenden(lay());
  };
  // Warnungen zeigen: Zeichen am Baustein, Liste unter der Werkzeugzeile, Hinweise in den Einstellungen
  const warnZeigen = () => {
    const l = lay(); if (!l) return;
    const g = warnGeometrie(l), v = VS.an && !handy() ? warnVorschau(VS.fenster) : {};
    WARN = {};
    for (const q of [g, v]) for (const [id, t] of Object.entries(q)) WARN[id] = [...(WARN[id] || []), ...t];
    const lw = $("#leinwand");
    if (lw) lw.querySelectorAll(".lw-baustein").forEach((b) => {
      b.querySelectorAll(".lw-warn").forEach((x) => x.remove());
      const w = WARN[b.dataset.id];
      if (w) b.appendChild(el(`<span class="lw-warn" title="${esc(w.join(" · "))}">⚠</span>`));
      b.querySelectorAll(".lw-quelle").forEach((x) => x.remove());
      const p = elementProblem(l.elemente.find((x) => x.id === b.dataset.id));
      if (p) b.appendChild(el(`<span class="lw-quelle">${warnsymbol(p)}</span>`));
    });
    const ziel = $("#lWarn"); if (!ziel) return;
    const ids = l.elemente.filter((e) => WARN[e.id]).map((e) => e.id);
    ziel.innerHTML = ids.length ? `<details class="warnliste"><summary class="warn">⚠ ${esc(B.hinweise(ids.reduce((s, id) => s + WARN[id].length, 0)))}</summary>
      ${ids.map((id) => { const e = l.elemente.find((x) => x.id === id); return `<button type="button" class="knopf klein warnzeile" data-id="${esc(id)}"><b>${esc(L.typ[e.typ] || e.typ)}</b> ${esc(WARN[id].join(" · "))}</button>`; }).join("")}</details>` : "";
    ziel.querySelectorAll("[data-id]").forEach((k) => { k.onclick = () => { GEWAEHLT = k.dataset.id; AUSWAHL = new Set([GEWAEHLT]); neuZeichnen(); }; });
    const hier = $("#eigenschaften [data-warn]");
    if (hier) hier.innerHTML = GEWAEHLT && WARN[GEWAEHLT] ? WARN[GEWAEHLT].map((t) => `<p class="warn">⚠ ${esc(t)}</p>`).join("") : "";
  };
  VS.nachLaden = warnZeigen;

  // ---------- Gerüst des offenen Layouts (seit 0.66, UI-Regel Punkt 2 und 8.7): Übersicht → Designer → Verlauf, Löschen unten ----------
  const D = T.ding;
  const lReiter = () => `<nav class="kanal-reiter">${["uebersicht", "designer", "verlauf"].map((x) =>
    `<button type="button" data-lteil="${x}" class="${x === LTEIL ? "an" : ""}">${esc(x === "designer" ? L.designer : D[x])}</button>`).join("")}</nav>`;
  const lReiterAnbinden = () => inhalt.querySelectorAll("[data-lteil]").forEach((b) => { b.onclick = () => { LTEIL = b.dataset.lteil; zeichnen(); }; });
  const verwendung = (l) => {
    const direkt = E.fernseher.filter((t) => t.layout === l.id).map((t) => t.name);
    const zeit = E.fernseher.filter((t) => (t.zeitplan || []).some((z) => z.layout === l.id)).map((t) => t.name);
    const kar = E.fernseher.filter((t) => ((t.karussell || {}).aktiv && ((t.karussell || {}).layouts || []).includes(l.id))).map((t) => t.name);
    return [[L.vwDirekt, direkt], [L.vwZeitplan, zeit], [L.vwKarussell, kar]].filter(([, n]) => n.length);
  };
  const lLoeschenHtml = (l) => {
    const v = verwendung(l);
    return `<div class="karte"><div class="loeschen"><p class="leise">${esc(v.length ? D.verwendetVon(v.map(([k, n]) => k + ": " + n.join(", ")).join("; "))
      : LS.length < 2 ? L.letztes : D.nichtVerwendet)}</p>
      <button class="knopf gefahr" id="lLoeschen" ${v.length || LS.length < 2 ? "disabled" : ""}>${esc(L.loeschen)}</button></div></div>`;
  };
  const lLoeschenAnbinden = (l) => {
    const b = $("#lLoeschen");
    if (!b) return;
    b.onclick = (ev) => {
      if (GEAENDERT && !confirm(L.verwerfen)) return;
      if (!confirm(L.wirklichLoeschen + " „" + l.name + "“")) return;
      aktion(ev.target, async () => {
        LS = JSON.parse(JSON.stringify(E.layouts)).filter((x) => x.id !== l.id); LI = 0;
        await sofortSpeichern(); VORWAERTS = []; ANSICHT = "liste"; LTEIL = "designer"; listeAlle();
      });
    };
  };
  // Reiter „Übersicht“ und „Verlauf“ (der Designer zeichnet sich selbst)
  const nebenZeichnen = () => {
    const l = lay(), v = verwendung(l);
    inhalt.innerHTML = `<div class="karte"><div class="zeile layoutkopf"><button class="knopf" id="lListe">← ${esc(L.alleLayouts)}</button>
        <b class="layoutname">${esc(l.name)}</b>${GEAENDERT ? `<span class="warn">${esc(L.nichtGespeichert)}</span>` : ""}</div>
      ${lReiter()}<div id="lTeil"></div></div>${lLoeschenHtml(l)}`;
    const z = $("#lTeil");
    if (LTEIL === "uebersicht") {
      z.innerHTML = `<div class="raster"><div class="mini lk-gross"></div><div><div class="tabelle-rahmen"><table class="tabelle">
          <tr><td class="leise">${esc(D.status)}</td><td class="${v.length ? "gut" : ""}">${esc(v.length ? L.laeuftAuf(v.map(([, n]) => n.join(", ")).join(", ")) : L.nichtVerwendet)}</td></tr>
          ${v.map(([k, n]) => `<tr><td class="leise">${esc(k)}</td><td>${esc(n.join(", "))}</td></tr>`).join("")}
          <tr><td class="leise">${esc(L.bausteine)}</td><td>${l.elemente.length}</td></tr>
          <tr><td class="leise">${esc(D.zuletzt)}</td><td>${esc(zuletztText(LPZ, "layout:" + l.id))}</td></tr></table></div>
        <h3>${esc(D.schnell)}</h3><div class="zeile"><button class="knopf haupt" data-lteil="designer">${esc(L.bearbeitenL)}</button>
          <button class="knopf" id="lKopie">${esc(L.duplizieren)}</button><button class="knopf" id="lExport">${esc(L.exportieren)}</button>
          <button class="knopf" id="lVers">${esc(L.versionen)}</button></div></div></div>`;
      miniVorschau(z.querySelector(".mini"), l);
      $("#lKopie").onclick = (ev) => aktion(ev.target, async () => {
        if (GEAENDERT && !confirm(L.verwerfen)) return;
        LS = JSON.parse(JSON.stringify(E.layouts)); const c = JSON.parse(JSON.stringify(LS.find((x) => x.id === l.id) || l));
        c.id = neueId(); c.name += " (2)"; LS.push(c); await sofortSpeichern(); LI = LS.length - 1; zeichnen(); }, null);
      $("#lExport").onclick = () => exportieren(l);
      $("#lVers").onclick = () => aktion(null, () => versionenZeigen(l.id, l.name), null);
    } else {
      z.innerHTML = `<div data-verlauf></div><div class="zeile"><button class="knopf" id="lVers">${esc(L.versionen)}</button></div>`;
      verlaufZeichnen(z.querySelector("[data-verlauf]"), "layout:" + l.id).catch(() => {});
      $("#lVers").onclick = () => aktion(null, () => versionenZeigen(l.id, l.name), null);
    }
    lReiterAnbinden(); lLoeschenAnbinden(l);
    $("#lListe").onclick = () => {
      if (GEAENDERT && !confirm(L.verwerfen)) return;
      LS = JSON.parse(JSON.stringify(E.layouts)); GEAENDERT = false; VERLAUF = []; VORWAERTS = []; GEWAEHLT = null; AUSWAHL.clear(); ANSICHT = "liste"; LTEIL = "designer"; listeAlle();
    };
  };
  let LPZ = {};
  holen("/api/protokoll").then((d) => { LPZ = d.zuletzt || {}; if (ANSICHT === "liste" && aktiv === "layout" && document.body.contains(inhalt)) listeAlle(); }).catch(() => {});

  // ---------- Übersicht aller Layouts (seit 0.17.2) – Aktionen hier speichern sofort ----------
  const sofortSpeichern = async () => { await speichernE({ layouts: LS }); LS = JSON.parse(JSON.stringify(E.layouts)); GEAENDERT = false; VERLAUF = []; };
  const oeffnen = (i) => { LI = i; GEWAEHLT = null; ANSICHT = "editor"; LTEIL = "designer"; zeichnen(); window.scrollTo(0, 0); };
  // Mini-Vorschau: Stile per JavaScript setzen – Cockpits CSP verbietet style-Attribute im HTML-Text
  const miniVorschau = (ziel, l) => {
    ziel.style.background = l.hintergrund.art === "farbe" ? l.hintergrund.farbe : "linear-gradient(160deg,#55606b,#2b3138)";
    for (const x of l.elemente.filter((y) => y.sichtbar)) {
      const sp = document.createElement("span");
      sp.className = "mini-el " + (x.typ === "video" ? "video" : x.karte || x.typ === "flaeche" ? "karte" : "");
      Object.assign(sp.style, { left: x.x / 48 * 100 + "%", top: x.y / 27 * 100 + "%", width: x.w / 48 * 100 + "%", height: x.h / 27 * 100 + "%" });
      ziel.appendChild(sp);
    }
  };
  const bildNamen = (l) => [...new Set([l.hintergrund.bild, ...Object.values(l.hintergrund.bilder_tageszeit || {}),
    ...l.elemente.map((x) => x.optionen && x.optionen.bild)].filter((n) => /^[0-9a-f]{16}\.(jpg|png)$/.test(n || "")))];
  // Export (seit 0.13.1) mit allen verwendeten Bildern – so lässt sich ein Layout auf eine andere Installation mitnehmen
  const exportieren = (l) => aktion(null, async () => {
    const bilder = {};
    for (const n of bildNamen(l)) {
      const roh = await dienstBinaer.get(`/bild/${n}`, {}, {});
      let bin = ""; for (let i = 0; i < roh.length; i += 0x8000) bin += String.fromCharCode(...roh.subarray(i, i + 0x8000));
      bilder[n] = `data:image/${n.endsWith(".png") ? "png" : "jpeg"};base64,` + btoa(bin);
    }
    await ablageLaden(`signagecast-layout-${l.name.replace(/[^A-Za-z0-9-]+/g, "_")}.json`, "application/json",
                      JSON.stringify({ art: "signagecast-layout", version: 2, layout: l, bilder }, null, 1));
  }, null);
  const importieren = async (datei) => aktion(null, async () => {
    const roh = await datei.text();
    let d; try { d = JSON.parse(roh); } catch (_) { return uebernehmen({ text: roh }); }     // z. B. Antwort einer KI mit Text drumherum
    const l2 = d && ["signagecast-layout", "tv-stream-layout"].includes(d.art) ? d.layout : d;
    if (!l2 || !Array.isArray(l2.elemente)) return uebernehmen({ layout: d });             // der Dienst sagt, was fehlt
    // mitgelieferte Bilder hochladen und Namen im Layout anpassen (der Name ergibt sich aus dem Inhalt)
    const neu = {};
    for (const [n, daten] of Object.entries(d.bilder || {})) neu[n] = (await senden("/api/bilder", { daten })).bild;
    const um = (n) => neu[n] || n;
    l2.hintergrund = l2.hintergrund || {};
    if (l2.hintergrund.bild) l2.hintergrund.bild = um(l2.hintergrund.bild);
    for (const k of Object.keys(l2.hintergrund.bilder_tageszeit || {})) l2.hintergrund.bilder_tageszeit[k] = um(l2.hintergrund.bilder_tageszeit[k]);
    for (const x of l2.elemente) if (x.optionen && x.optionen.bild) x.optionen.bild = um(x.optionen.bild);
    await uebernehmen({ layout: l2 });
  }, null);
  // Layout prüfen lassen (seit 0.38: fehlertolerant, nennt jede Reparatur), anhängen, speichern, Hinweise zeigen
  const uebernehmen = async (anfrage) => {
    const r = await senden("/api/layouts/pruefen", anfrage);
    LS.push(r.layout); await sofortSpeichern(); listeAlle();
    extra(r.hinweise.length ? `<p><b>${esc(L.importGespeichert)}: ${esc(r.layout.name)}</b></p><p>${esc(L.hinweiseTitel)}</p><ul>${r.hinweise.map((h) => `<li>${esc(meldungText(h, h.text))}</li>`).join("")}</ul>` : "", true);
    melden(L.importGespeichert);
  };
  // Zusatzkarte über den Layouts (Versionen, Einfügen, KI-Anleitung, Hinweise nach dem Import)
  const extra = (html, schliessbar) => {
    const z = $("#lExtra"); if (!z) return null;
    z.innerHTML = html ? `<div class="karte">${html}${schliessbar ? `<div class="zeile"><button class="knopf" id="lxZu">${esc(L.schliessen)}</button></div>` : ""}</div>` : "";
    if ($("#lxZu")) $("#lxZu").onclick = () => { z.innerHTML = ""; };
    if (html) z.scrollIntoView({ block: "nearest" });
    return z;
  };
  const versionLaden = (l) => ablageLaden(`signagecast-layout-${l.name.replace(/[^A-Za-z0-9-]+/g, "_")}.json`, "application/json",
                                          JSON.stringify({ art: "signagecast-layout", version: 2, layout: l }, null, 1));
  const zeit = (t) => new Date(t * 1000).toLocaleString(E.sprache === "en" ? "en-GB" : "de-DE", { dateStyle: "short", timeStyle: "short" });
  const versionenZeigen = async (lid, name) => {
    const d = await holen("/api/layouts/versionen?id=" + encodeURIComponent(lid));
    extra(`<h2>${esc(L.versionen)}: ${esc(name)}</h2><p class="leise">${esc(L.versionenText)}</p>
      ${d.versionen.length ? `<div class="tabelle-rahmen"><table class="tabelle">${d.versionen.map((v) => `<tr><td>${esc(zeit(v.zeit))}</td><td>${esc(v.wer)}</td>
        <td>${esc(v.name)} · ${esc(L.bausteineN(v.bausteine))}</td><td><button class="knopf" data-vw="${v.nr}">${esc(L.wiederherstellen)}</button>
        <button class="knopf" data-vd="${v.nr}">${esc(L.herunterladen)}</button></td></tr>`).join("")}</table></div>` : `<p class="leise">${esc(L.keineVersionen)}</p>`}`, true);
    document.querySelectorAll("[data-vw]").forEach((b) => { b.onclick = (ev) => {
      if (!confirm(L.wirklichWiederherstellen)) return;
      aktion(ev.target, async () => {
        await senden("/api/layouts/wiederherstellen", { id: lid, nr: Number(b.dataset.vw) });
        E = (await holen("/api/einstellungen")).einstellungen; LS = JSON.parse(JSON.stringify(E.layouts)); listeAlle();
      }, L.wiederhergestellt);
    }; });
    document.querySelectorAll("[data-vd]").forEach((b) => { b.onclick = (ev) => aktion(ev.target, async () => {
      await versionLaden((await holen(`/api/layouts/version?id=${encodeURIComponent(lid)}&nr=${b.dataset.vd}`)).layout); }, null); });
  };
  const geloeschteZeigen = (liste) => {
    extra(`<h2>${esc(L.geloeschte(liste.length))}</h2><div class="tabelle-rahmen"><table class="tabelle">${liste.map((g) => `<tr><td>${esc(g.name)}</td>
      <td class="leise">${esc(L.geloeschtAm)} ${esc(zeit(g.zeit))}</td><td><button class="knopf" data-gw="${esc(g.id)}">${esc(L.wiederherstellen)}</button>
      <button class="knopf" data-gv="${esc(g.id)}" data-gn="${esc(g.name)}">${esc(L.versionen)}</button></td></tr>`).join("")}</table></div>`, true);
    document.querySelectorAll("[data-gw]").forEach((b) => { b.onclick = (ev) => aktion(ev.target, async () => {
      await senden("/api/layouts/wiederherstellen", { id: b.dataset.gw, nr: 0 });
      E = (await holen("/api/einstellungen")).einstellungen; LS = JSON.parse(JSON.stringify(E.layouts)); listeAlle();
    }, L.wiederhergestellt); });
    document.querySelectorAll("[data-gv]").forEach((b) => { b.onclick = () => aktion(null, () => versionenZeigen(b.dataset.gv, b.dataset.gn), null); });
  };
  const einfuegenZeigen = () => {
    extra(`<h2>${esc(L.einfuegen.replace(" …", ""))}</h2><p class="leise">${esc(L.einfuegenText)}</p>
      <textarea id="lxText" rows="10" class="breit" spellcheck="false"></textarea>
      <div class="zeile"><button class="knopf haupt" id="lxOk">${esc(L.uebernehmen)}</button></div>`, true);
    $("#lxText").focus();
    $("#lxOk").onclick = (ev) => aktion(ev.target, () => uebernehmen({ text: $("#lxText").value }), null);
  };
  const kiZeigen = async () => {
    const format = await dienst.get("/api/layouts/format", {}, KOPF);
    const anleitung = `${L.kiEinleitung}\n\n${L.kiWunsch}\n\n${format}`;
    extra(`<h2>${esc(L.kiHilfe.replace(" …", ""))}</h2><p class="leise">${esc(L.kiText)}</p>
      <textarea id="lxKi" rows="8" class="breit" readonly spellcheck="false">${esc(anleitung)}</textarea>
      <div class="zeile"><button class="knopf haupt" id="lxKopieren">${esc(L.kiKopieren)}</button><button class="knopf" id="lxDatei">${esc(L.kiDatei)}</button>
        <button class="knopf" id="lxEinfuegen">${esc(L.einfuegen)}</button></div>`, true);
    $("#lxKopieren").onclick = async () => {
      const t = $("#lxKi");
      try { await navigator.clipboard.writeText(anleitung); } catch (_) { t.focus(); t.select(); document.execCommand("copy"); }
      melden(L.kiKopiert);
    };
    $("#lxDatei").onclick = (e) => aktion(e.target, () => ablageLaden("signagecast-layout-ki.md", "text/markdown", anleitung), null);
    $("#lxEinfuegen").onclick = einfuegenZeigen;
  };
  const listeAlle = () => {
    const treffer = (l) => !LSUCHE || l.name.toLowerCase().includes(LSUCHE.toLowerCase());
    inhalt.innerHTML = `<div class="kopfzeile"><h2>${esc(T.bereiche.layout)}</h2><button class="knopf" id="lNeuOben">+ ${esc(L.neu)}</button></div>
      <div class="zeile"><input type="search" id="lSuche" placeholder="${esc(T.ding.suchen)}" aria-label="${esc(T.ding.suchen)}" value="${esc(LSUCHE)}"></div>
      <div id="lExtra"></div><div class="layoutkacheln">${LS.map((l, i) => {
      if (!treffer(l)) return "";
      const n = nutzer(l.id);
      return `<div class="karte layoutkachel" data-i="${i}"><div class="mini"></div>
        <b class="lk-name">${esc(l.name)}</b>
        <span class="${n.length ? "laeuft" : "leise"}">${n.length ? esc(L.laeuftAuf(n.join(", "))) : esc(L.nichtVerwendet)}</span>
        <span class="leise">${esc(T.ding.zuletzt)}: ${esc(zuletztText(LPZ, "layout:" + l.id))}</span>
        <div class="zeile"><button class="knopf haupt" data-a="b">${esc(L.bearbeitenL)}</button>
          <details class="mehr"><summary class="knopf">⋯</summary><div class="mehr-menue">
            <button class="knopf" data-a="k">${esc(L.duplizieren)}</button><button class="knopf" data-a="x">${esc(L.exportieren)}</button>
            <button class="knopf" data-a="v">${esc(L.versionen)}</button></div></details></div></div>`;
    }).join("")}
      <div class="karte layoutkachel neu" id="lNeuKachel"><button class="neu-knopf" id="lNeu"><i class="mdi mdi-plus-circle-outline"></i>${esc(L.neu)}</button>
        <label class="leise importlink">${esc(L.importieren)} …<input type="file" id="lImport" accept=".json,.txt" hidden></label>
        <a href="#" class="leise importlink" id="lEinfuegen">${esc(L.einfuegen)}</a>
        <a href="#" class="leise importlink" id="lKi">${esc(L.kiHilfe)}</a></div></div>
      <p class="leise" id="lGeloescht"></p>`;
    inhalt.querySelectorAll(".layoutkachel[data-i]").forEach((k) => {
      const i = Number(k.dataset.i), l = LS[i];
      miniVorschau(k.querySelector(".mini"), l);
      k.querySelector(".mini").onclick = () => oeffnen(i);
      k.querySelectorAll("[data-a]").forEach((b) => { b.onclick = (ev) => {
        const a = b.dataset.a;
        if (a === "b") return oeffnen(i);
        if (a === "x") return exportieren(l);
        if (a === "v") return aktion(null, () => versionenZeigen(l.id, l.name), null);
        if (a === "k") return aktion(ev.target, async () => {
          const c = JSON.parse(JSON.stringify(l)); c.id = neueId(); c.name += " (2)"; LS.push(c); await sofortSpeichern(); listeAlle(); });
      }; });
    });
    $("#lNeuOben").onclick = () => { $("#lNeu").click(); $("#lNeuKachel").scrollIntoView({ block: "center" }); };
    $("#lSuche").oninput = (e) => { LSUCHE = e.target.value; listeAlle(); const f = $("#lSuche"); f.focus(); f.setSelectionRange(f.value.length, f.value.length); };
    $("#lImport").onchange = (e) => { if (e.target.files[0]) importieren(e.target.files[0]); };
    $("#lEinfuegen").onclick = (e) => { e.preventDefault(); einfuegenZeigen(); };
    $("#lKi").onclick = (e) => { e.preventDefault(); aktion(null, kiZeigen, null); };
    holen("/api/layouts/versionen?id=").then((d) => {            // gelöschte Layouts, die sich zurückholen lassen
      const z = $("#lGeloescht");
      if (!z || !d.geloescht.length) return;
      z.innerHTML = `<a href="#">${esc(L.geloeschte(d.geloescht.length))}</a>`;
      z.querySelector("a").onclick = (e) => { e.preventDefault(); geloeschteZeigen(d.geloescht); };
    }).catch(() => {});
    $("#lNeu").onclick = () => {
      $("#lNeuKachel").innerHTML = `<h3>${esc(L.neu)}</h3>
        <div class="zeile"><label>${esc(L.name)}</label><input type="text" id="lnName" data-frei></div>
        <div class="zeile"><label>${esc(L.ausgangspunkt)}</label><select id="lnBasis" class="breit">
          <option value="leer">${esc(L.leeresLayout)}</option>
          <optgroup label="${esc(L.vorlagenGruppe)}">${vorl.vorlagen.map((v, j) => `<option value="v${j}">${esc(v.name)}</option>`).join("")}</optgroup>
          <optgroup label="${esc(L.kopieVon)}">${LS.map((x, j) => `<option value="k${j}">${esc(x.name)}</option>`).join("")}</optgroup></select></div>
        <div class="zeile"><button class="knopf" id="lnAb">${esc(L.abbrechen)}</button><button class="knopf haupt" id="lnOk">${esc(L.erstellen)}</button></div>`;
      $("#lnName").focus();
      $("#lnAb").onclick = listeAlle;
      $("#lnOk").onclick = (ev) => aktion(ev.target, async () => {
        const name = $("#lnName").value.trim();
        if (!name) throw new Error(L.nameFehlt);
        const b = $("#lnBasis").value;
        const quelle = b === "leer" ? Object.assign(JSON.parse(JSON.stringify(vorl.vorlagen[0])), { elemente: [] })
          : b[0] === "v" ? vorl.vorlagen[Number(b.slice(1))] : LS[Number(b.slice(1))];
        const l = JSON.parse(JSON.stringify(quelle)); l.id = neueId(); l.name = name;
        LS.push(l); await sofortSpeichern(); oeffnen(LS.length - 1);
      }, null);
      $("#lnName").onkeydown = (e) => { if (e.key === "Enter") $("#lnOk").click(); };
    };
  };

  // ---------- Leinwand (PC/Tablet) ----------
  const leinwandZeichnen = () => {
    const l = lay(), rahmen = $("#leinwandRahmen");
    let lw = $("#leinwand");
    if (lw) lw.replaceChildren();               // seit 0.55: die Hülle mit der Live-Vorschau bleibt, nur die Bausteine neu
    else {
      rahmen.innerHTML = `<div class="lw-huelle"><div class="leinwand" id="leinwand" tabindex="0"></div></div>`;
      lw = $("#leinwand");
      zoomSetzen(ZOOM);
    }
    const massstab = () => lw.clientWidth / 1920;
    // Auswahl abgleichen (seit 0.58): GEWAEHLT gehört immer zur Auswahl, gelöschte Bausteine fallen heraus
    const ids = new Set(l.elemente.map((x) => x.id));
    AUSWAHL = new Set([...AUSWAHL].filter((id) => ids.has(id)));
    if (GEWAEHLT && !ids.has(GEWAEHLT)) GEWAEHLT = null;
    if (GEWAEHLT && !AUSWAHL.has(GEWAEHLT)) AUSWAHL = new Set([GEWAEHLT]);
    if (!GEWAEHLT) AUSWAHL.clear();
    lw.classList.toggle("mit-vorschau", VS.an && !handy());
    lw.style.background = VS.an && !handy() ? "transparent"
      : l.hintergrund.art === "farbe" ? l.hintergrund.farbe : "linear-gradient(160deg,#55606b,#2b3138)";
    if (VS.an && !handy()) { vorschauFenster(rahmen.querySelector(".lw-huelle")); vorschauSenden(l); }
    l.elemente.forEach((e, idx) => {
      const b = document.createElement("div");
      b.className = "lw-baustein" + (AUSWAHL.has(e.id) ? " gewaehlt" : "") + (e.sichtbar ? "" : " aus") + (e.karte ? " karte" : "") +
                    (l.thema.schema === "hell" ? " hell" : "") + " lwtyp-" + e.typ;
      b.style.zIndex = idx + 1;
      if (e.typ === "flaeche") b.style.background = e.optionen.farbe || "#f0f0f0";
      b.dataset.id = e.id;
      b.innerHTML = `<span class="lw-text">${esc(vorschauText(e, L))}</span>`;
      const [v, h] = (e.ausrichtung || "links").includes("-") ? e.ausrichtung.split("-") : ["mitte", e.ausrichtung || "links"];
      const ach = { links: "flex-start", oben: "flex-start", mitte: "center", rechts: "flex-end", unten: "flex-end" };
      Object.assign(b.style, { justifyContent: ach[v], alignItems: ach[h], textAlign: { links: "left", mitte: "center", rechts: "right" }[h],
                               fontFamily: e.schrift ? `'${e.schrift}', sans-serif` : "", fontWeight: { duenn: 200, normal: 400, fett: 700 }[e.gewicht] || "" });
      setzen(b, e);
      b.onpointerdown = (ev) => klicken(ev, b);
      lw.appendChild(b);
    });
    // Auswahlrahmen über allem (seit 0.17.1): der gewählte Baustein bleibt auf seiner Ebene, Rahmen, Griff und
    // Verschiebe-Knopf liegen obenauf – so bleiben kleinere Bausteine davor anklickbar.
    const gew = l.elemente.find((x) => x.id === GEWAEHLT);
    if (gew) {
      const rahmen = document.createElement("div");
      rahmen.className = "lw-auswahl"; rahmen.id = "lwAuswahl";
      rahmen.innerHTML = `<span class="lw-schieber" title="${esc(L.verschieben)}">✥</span><span class="lw-griff"></span>`;
      setzen(rahmen, gew);
      const b = lw.querySelector(`[data-id="${gew.id}"]`);
      rahmen.querySelector(".lw-griff").onpointerdown = (ev) => ziehen(ev, gew, b, true);
      rahmen.querySelector(".lw-schieber").onpointerdown = (ev) => ziehen(ev, gew, b, false);
      lw.appendChild(rahmen);
    }
    for (const x of l.elemente.filter((y) => AUSWAHL.has(y.id) && y.id !== GEWAEHLT)) {   // weitere gewählte Bausteine
      const m = document.createElement("div");
      m.className = "lw-mit"; m.dataset.mit = x.id;
      setzen(m, x);
      lw.appendChild(m);
    }
    // Rahmen aufziehen auf freier Fläche: Bausteine darin wählen (mit Umschalt dazu); einfacher Klick hebt die Auswahl auf
    lw.onpointerdown = (ev) => {
      if (ev.target !== lw || ev.button !== 0) return;
      ev.preventDefault();
      const r = lw.getBoundingClientRect(), feld = r.width / 48, sx = ev.clientX, sy = ev.clientY, dazu = ev.shiftKey || ev.ctrlKey || ev.metaKey;
      const vorher = dazu ? new Set(AUSWAHL) : new Set();
      let lasso = null;
      lw.setPointerCapture(ev.pointerId);
      const grenzen = (mv) => [Math.min(sx, mv.clientX), Math.min(sy, mv.clientY), Math.max(sx, mv.clientX), Math.max(sy, mv.clientY)];
      lw.onpointermove = (mv) => {
        if (!lasso && Math.abs(mv.clientX - sx) + Math.abs(mv.clientY - sy) < 6) return;
        if (!lasso) { lasso = document.createElement("div"); lasso.className = "lw-lasso"; lw.appendChild(lasso); }
        const [a, b, c, d] = grenzen(mv);
        Object.assign(lasso.style, { left: a - r.left + "px", top: b - r.top + "px", width: c - a + "px", height: d - b + "px" });
      };
      lw.onpointerup = (mv) => {
        lw.onpointermove = null; lw.onpointerup = null;
        if (!lasso) { if (!dazu) { GEWAEHLT = null; AUSWAHL.clear(); leinwandZeichnen(); eigenschaftenZeichnen(); } lw.focus(); return; }
        const [a, b, c, d] = grenzen(mv).map((v, i) => (v - (i % 2 ? r.top : r.left)) / feld);
        const drin = l.elemente.filter((e) => e.x < c && e.x + e.w > a && e.y < d && e.y + e.h > b).map((e) => e.id);
        AUSWAHL = new Set([...vorher, ...drin]);
        GEWAEHLT = drin.length ? drin[drin.length - 1] : GEWAEHLT && AUSWAHL.has(GEWAEHLT) ? GEWAEHLT : null;
        leinwandZeichnen(); eigenschaftenZeichnen(); lw.focus();
      };
    };
    // Bausteine aus der Leiste hineinziehen
    lw.ondragover = (ev) => { if ([...ev.dataTransfer.types].includes("text/plain")) { ev.preventDefault(); ev.dataTransfer.dropEffect = "copy"; } };
    lw.ondrop = (ev) => {
      const d = ev.dataTransfer.getData("text/plain");
      if (!d.startsWith("sc-baustein:")) return;
      ev.preventDefault();
      const r = lw.getBoundingClientRect(), feld = r.width / 48;
      neuerBaustein(d.slice(12), (ev.clientX - r.left) / feld, (ev.clientY - r.top) / feld);
    };
    if (VS.rand) {                                 // sicherer Rand (Overscan): außen je 1 Feld ≈ 2–4 %
      const rd = document.createElement("div");
      rd.className = "lw-rand";
      lw.appendChild(rd);
    }
    ebenenZeichnen();
    warnZeigen();
    lw.onkeydown = (ev) => {
      const e = lay().elemente.find((x) => x.id === GEWAEHLT);
      const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key];
      if (ev.key === "Tab") {                       // Tab / Umschalt+Tab: nächster / voriger Baustein
        const els = lay().elemente;
        if (!els.length) return;
        ev.preventDefault();
        const i = els.findIndex((x) => x.id === GEWAEHLT);
        GEWAEHLT = els[(i + (ev.shiftKey ? -1 : 1) + els.length) % els.length].id;
        leinwandZeichnen(); eigenschaftenZeichnen(); $("#leinwand").focus();
        return;
      }
      if (!e || !d) return;
      ev.preventDefault(); merken();
      const g = gewaehlte();
      if (ev.shiftKey) for (const x of g) { x.w = klemm(x.w + d[0], 1, 48 - x.x); x.h = klemm(x.h + d[1], 1, 27 - x.y); }
      else {                                        // die Gruppe bleibt als Ganzes auf der Fläche
        const dx = klemm(d[0], -Math.min(...g.map((x) => x.x)), 48 - Math.max(...g.map((x) => x.x + x.w)));
        const dy = klemm(d[1], -Math.min(...g.map((x) => x.y)), 27 - Math.max(...g.map((x) => x.y + x.h)));
        for (const x of g) { x.x += dx; x.y += dy; }
      }
      leinwandZeichnen(); eigenschaftenZeichnen(); $("#leinwand").focus(); vorschauSenden(lay());
      hilfslinien($("#leinwand"), e, lay().elemente);
      clearTimeout(VS.linienWeg); VS.linienWeg = setTimeout(() => { const w = $("#leinwand"); if (w) hilfslinien(w, null); }, 1200);
    };
    function setzen(b, e) {
      const m = 100 / 48, n = 100 / 27;
      Object.assign(b.style, { left: e.x * m + "%", top: e.y * n + "%", width: e.w * m + "%", height: e.h * n + "%" });
    }
    // Klick auf die Leinwand: oberster Baustein an der Stelle; erneuter Klick auf dieselbe Stelle wählt den darunter
    function klicken(ev, b) {
      if (ev.shiftKey || ev.ctrlKey || ev.metaKey) {             // seit 0.58: Baustein zur Auswahl dazu / heraus
        ev.preventDefault();
        const id = b.dataset.id;
        if (AUSWAHL.has(id)) { AUSWAHL.delete(id); if (GEWAEHLT === id) GEWAEHLT = [...AUSWAHL].pop() || null; }
        else { AUSWAHL.add(id); GEWAEHLT = id; }
        leinwandZeichnen(); eigenschaftenZeichnen(); $("#leinwand").focus();
        return;
      }
      const stapel = document.elementsFromPoint(ev.clientX, ev.clientY).filter((x) => x.classList.contains("lw-baustein"));
      const nah = letzterKlick && Math.abs(letzterKlick[0] - ev.clientX) < 5 && Math.abs(letzterKlick[1] - ev.clientY) < 5;
      const vorher = stapel.findIndex((x) => x.dataset.id === GEWAEHLT);
      const ziel = nah && vorher >= 0 && stapel.length > 1 ? stapel[(vorher + 1) % stapel.length] : stapel[0] || b;
      letzterKlick = [ev.clientX, ev.clientY];
      ziehen(ev, lay().elemente.find((x) => x.id === ziel.dataset.id), ziel, false);
    }
    function ziehen(ev, e, b, groesse) {
      ev.preventDefault();
      const warSchonGewaehlt = AUSWAHL.has(e.id);
      if (!warSchonGewaehlt) AUSWAHL = new Set([e.id]);
      if (GEWAEHLT !== e.id || !warSchonGewaehlt) { GEWAEHLT = e.id; leinwandZeichnen(); eigenschaftenZeichnen(); b = $("#leinwand").querySelector(`[data-id="${e.id}"]`); }
      const rahmen = $("#lwAuswahl");
      const feld = 40 * massstab(), sx = ev.clientX, sy = ev.clientY, start = { ...e };
      const gruppe = groesse ? [] : gewaehlte().filter((x) => x.id !== e.id).map((x) => [x, { ...x }, $("#leinwand").querySelector(`[data-id="${x.id}"]`), $("#leinwand").querySelector(`[data-mit="${x.id}"]`)]);
      const alle = [start, ...gruppe.map((g) => g[1])];
      const grenze = { x0: -Math.min(...alle.map((x) => x.x)), x1: 48 - Math.max(...alle.map((x) => x.x + x.w)),
                       y0: -Math.min(...alle.map((x) => x.y)), y1: 27 - Math.max(...alle.map((x) => x.y + x.h)) };
      let bewegt = false;
      const fang = ev.target.isConnected ? ev.target : rahmen;
      fang.setPointerCapture(ev.pointerId);
      fang.onpointermove = (mv) => {
        const dx = Math.round((mv.clientX - sx) / feld), dy = Math.round((mv.clientY - sy) / feld);
        if (!bewegt && (dx || dy)) { merken(); bewegt = true; }
        if (groesse) { e.w = klemm(start.w + dx, 1, 48 - e.x); e.h = klemm(start.h + dy, 1, 27 - e.y); }
        else {
          const gx = klemm(dx, grenze.x0, grenze.x1), gy = klemm(dy, grenze.y0, grenze.y1);
          e.x = start.x + gx; e.y = start.y + gy;
          for (const [x, s0, xb, xm] of gruppe) { x.x = s0.x + gx; x.y = s0.y + gy; if (xb) setzen(xb, x); if (xm) setzen(xm, x); }
        }
        setzen(b, e); if (rahmen) setzen(rahmen, e);
        if (bewegt) hilfslinien(lw, e, lay().elemente);
      };
      fang.onpointerup = () => {
        fang.onpointermove = null; fang.onpointerup = null; hilfslinien(lw, null);
        if (bewegt) { $("#lSpeichern").textContent = L.speichern + " *"; eigenschaftenZeichnen(); vorschauSenden(lay()); warnZeigen(); }
        else if (warSchonGewaehlt && AUSWAHL.size > 1 && !groesse) { AUSWAHL = new Set([e.id]); leinwandZeichnen(); eigenschaftenZeichnen(); }   // Klick ohne Ziehen: nur dieser
        $("#leinwand").focus();
      };
    }
  };

  // ---------- Ebenen (seit 0.17.1): oben = vorne; Reihenfolge der Elemente = Reihenfolge am Fernseher ----------
  const ebenenZeichnen = () => {
    const ziel = $("#ebenen");
    if (!ziel) return;
    const els = lay().elemente;
    ziel.innerHTML = `<h3>${esc(L.ebenen)}</h3><p class="leise">${esc(L.ebenenText)}</p><div class="ebenen"></div>`;
    const liste = ziel.querySelector(".ebenen");
    [...els].reverse().forEach((e) => {
      const i = els.indexOf(e);
      const z = el(`<div class="ebene ${AUSWAHL.has(e.id) ? "gewaehlt" : ""} ${e.sichtbar ? "" : "aus"}">
        <span class="ebene-name"><b>${esc(L.typ[e.typ] || e.typ)}</b> <span class="leise">${esc(vorschauText(e, L)).slice(0, 28)}</span>${warnsymbol(elementProblem(e))}</span>
        <button class="knopf klein" data-a="s" title="${esc(L.einAus)}"><i class="mdi ${e.sichtbar ? "mdi-eye" : "mdi-eye-off"}"></i></button>
        <button class="knopf klein" data-a="v" title="${esc(L.nachVorne)}" ${i === els.length - 1 ? "disabled" : ""}><i class="mdi mdi-arrow-up"></i></button>
        <button class="knopf klein" data-a="h" title="${esc(L.nachHinten)}" ${i === 0 ? "disabled" : ""}><i class="mdi mdi-arrow-down"></i></button></div>`);
      z.onclick = (ev) => {
        const a = ev.target.closest("[data-a]")?.dataset.a;
        if (a) {
          merken(); GEAENDERT = true; $("#lSpeichern").textContent = L.speichern + " *";
          if (a === "s") e.sichtbar = !e.sichtbar;
          else { const j = a === "v" ? i + 1 : i - 1; [els[i], els[j]] = [els[j], els[i]]; }
        }
        if (ev.shiftKey || ev.ctrlKey || ev.metaKey) { if (AUSWAHL.has(e.id) && AUSWAHL.size > 1) { AUSWAHL.delete(e.id); if (GEWAEHLT === e.id) GEWAEHLT = [...AUSWAHL].pop(); } else { AUSWAHL.add(e.id); GEWAEHLT = e.id; } }
        else if (!a) { GEWAEHLT = e.id; AUSWAHL = new Set([e.id]); }
        else GEWAEHLT = e.id;
        leinwandZeichnen(); eigenschaftenZeichnen();
      };
      liste.appendChild(z);
    });
  };

  // ---------- Liste (Handy) ----------
  const listeZeichnen = () => {
    const rahmen = $("#leinwandRahmen");
    rahmen.innerHTML = "";
    lay().elemente.forEach((e) => {
      const z = el(`<div class="eintrag zeile ${e.id === GEWAEHLT ? "gewaehlt" : ""}"><b class="flex1">${esc(L.typ[e.typ] || e.typ)}</b>
        <span class="leise">${esc(vorschauText(e, L)).slice(0, 24)}</span>${schalter("s", e.sichtbar)}
        <button class="knopf" data-a="-" aria-label="${esc(L.kleiner)}">−</button><button class="knopf" data-a="+" aria-label="${esc(L.groesser)}">+</button>
        <button class="knopf" data-a="e">${esc(L.einstellen)}</button></div>`);
      z.querySelector("input").onchange = (ev) => { merken(); e.sichtbar = ev.target.checked; zeichnen(); };
      z.querySelectorAll("[data-a]").forEach((k) => {
        k.onclick = () => {
          if (k.dataset.a === "e") { GEWAEHLT = e.id; eigenschaftenZeichnen(); $("#eigenschaften").scrollIntoView({ behavior: "smooth" }); return; }
          merken();
          const f = k.dataset.a === "+" ? 1.25 : 0.8;
          e.w = klemm(Math.round(e.w * f) || 1, 1, 48 - e.x); e.h = klemm(Math.round(e.h * f) || 1, 1, 27 - e.y);
          zeichnen();
        };
      });
      rahmen.appendChild(z);
    });
  };

  // ---------- Eigenschaften des gewählten Bausteins ----------
  const seiteZeigen = (hatWahl) => {         // seit 0.59: Reiter „Baustein“ (gewählter Baustein) oder „Layout“ (nichts gewählt)
    const le = $("#layoutEig"); if (!le) return;
    $("#eigenschaften").hidden = !hatWahl; le.hidden = hatWahl;
    inhalt.querySelectorAll("[data-seite]").forEach((k) => {
      const an = (k.dataset.seite === "baustein") === hatWahl;
      k.setAttribute("aria-selected", String(an)); k.classList.toggle("an", an);
      if (k.dataset.seite === "baustein") { k.disabled = !hatWahl; k.title = hatWahl ? "" : B.bausteinErst; }
    });
  };
  const eigenschaftenZeichnen = () => {
    const ziel = $("#eigenschaften");
    const e = lay().elemente.find((x) => x.id === GEWAEHLT);
    seiteZeigen(!!e || AUSWAHL.size > 1);
    if (AUSWAHL.size > 1) {                           // seit 0.58: mehrere gewählt – ausrichten, verteilen, duplizieren, entfernen
      const n = AUSWAHL.size, sym = { links: "align-horizontal-left", hmitte: "align-horizontal-center", rechts: "align-horizontal-right",
                                      oben: "align-vertical-top", vmitte: "align-vertical-center", unten: "align-vertical-bottom" };
      ziel.innerHTML = `<h3>${esc(B.mehr(n))}</h3><p class="leise">${esc(B.mehrText)}</p>
        <div class="feld"><label>${esc(B.ausrichten)}</label><div class="zeile">${Object.keys(sym).map((k) =>
          `<button type="button" class="knopf klein" data-ri="${k}" title="${esc(B.ri[k])}" aria-label="${esc(B.ri[k])}"><i class="mdi mdi-${sym[k]}"></i></button>`).join("")}</div></div>
        <div class="feld"><label>${esc(B.verteilen)}</label><div class="zeile">${["x", "y"].map((k) =>
          `<button type="button" class="knopf klein" data-vt="${k}" ${n < 3 ? "disabled" : ""}><i class="mdi mdi-distribute-${k === "x" ? "horizontal" : "vertical"}-center"></i> ${esc(B.vt[k])}</button>`).join("")}</div></div>
        <div class="zeile"><button type="button" class="knopf" data-m="dup" title="Strg+D"><i class="mdi mdi-content-duplicate"></i> ${esc(B.duplizieren)}</button>
          <button type="button" class="knopf gefahr" data-m="weg" title="Entf"><i class="mdi mdi-delete"></i> ${esc(B.entfernen)}</button></div>`;
      ziel.querySelectorAll("[data-ri]").forEach((k) => { k.onclick = () => ausrichten(k.dataset.ri); });
      ziel.querySelectorAll("[data-vt]").forEach((k) => { k.onclick = () => verteilen(k.dataset.vt); });
      ziel.querySelector("[data-m=dup]").onclick = duplizieren;
      ziel.querySelector("[data-m=weg]").onclick = entfernen;
      return;
    }
    if (!e) { ziel.innerHTML = `<p class="leise">${esc(L.keinerGewaehlt)}</p>`; return; }
    const o = e.optionen, b = e.bedingung || {};
    // Baustein „Stimmung“, Qualität (seit 0.93): „Hoch“ ausgegraut, wo es keine 4K-Aufnahme gibt; Hinweise statt Sperren –
    // die Wahl bleibt beim Nutzer, „Auf Standard stellen“ ändert nur nach Klick
    const stimmungQualitaet = (o) => {
      const hoch = o.qualitaet === "hoch", ohne = STIMMUNG_OHNE_4K.includes(o.variante);
      if (hoch) stimmungGeraeteLaden(() => { if (GEWAEHLT === e.id) eigenschaftenZeichnen(); });
      const p = hoch ? stimmungProbleme(lay().id) : { kann: [], herunter: false };
      return `<h3>${esc(L.opt.qualitaet)}</h3><div class="zeile" role="radiogroup" aria-label="${esc(L.opt.qualitaet)}">
        <label><input type="radio" name="o_qualitaet" value="standard"${hoch ? "" : " checked"}> ${esc(L.sti.standard)}</label>
        <label${ohne ? ` class="leise" title="${esc(L.sti.kein4k)}"` : ""}><input type="radio" name="o_qualitaet" value="hoch"${hoch ? " checked" : ""}${ohne ? " disabled" : ""}> ${esc(L.sti.hoch)}</label></div>
        ${ohne ? `<p class="leise">${esc(L.sti.kein4k)}</p>` : ""}${hoch ? `<p class="leise">${esc(L.sti.hochHinweis)}</p>` : ""}
        ${p.kann.map((g) => `<p class="warn">⚠ ${esc(g.name)}: ${esc(g.modus === "direkt" ? L.sti.geraet : L.sti.server)}</p>`).join("")}
        ${p.kann.length ? `<div class="zeile"><button type="button" class="knopf" data-sti-standard>${esc(L.sti.aufStandard)}</button></div>` : ""}
        ${p.herunter ? `<p class="warn">ⓘ ${esc(L.sti.herunter)}</p>` : ""}`;
    };
    const hi = (k) => (B.h[k] ? ` <button type="button" class="ihilfe" data-hilfe="${k}" aria-label="${esc(B.hilfe)}" aria-expanded="false" title="${esc(B.hilfe)}">ⓘ</button>` : "");
    const feld = (k) => {
      const w = o[k], lab = esc(e.typ === "galerie" && k === "sekunden" ? L.galSekunden : L.opt[k] || k) + hi(k);
      if (e.typ === "stimmung" && k === "variante") return `<h3>${lab}</h3><input type="hidden" name="o_variante" value="${esc(w)}">
        ${Object.entries(STIMMUNG_GRUPPEN).map(([gr, vs]) => `<h4>${esc(L.stimmungGruppe[gr])}</h4>
        <div class="stimmung-kacheln" role="radiogroup" aria-label="${esc(L.stimmungGruppe[gr])}">${vs.map((v) => `<button type="button" role="radio" class="stimmung-kachel${v === w ? " an" : ""}"
          data-variante="${v}" aria-checked="${v === w}"><img alt="" data-stimmung-bild="${v}"><span>${esc(L.stimmung[v] || v)}</span></button>`).join("")}</div>`).join("")}
        ${stimmungQualitaet(o)}`;   // seit 0.91, Gruppen und Qualität seit 0.93
      if (e.typ === "saisondeko") {                    // seit 0.95: Gruppe und Objekt als Kacheln (UI-Regel), Farbe Akzent oder frei
        const D = L.deko;
        if (k === "gruppe") return `<h3>${lab}</h3><input type="hidden" name="o_gruppe" value="${esc(w)}">
          <div class="stimmung-kacheln" role="radiogroup" aria-label="${esc(L.opt.gruppe)}">${Object.keys(DEKO_GRUPPEN).map((g) =>
            `<button type="button" role="radio" class="stimmung-kachel deko-gruppe${g === w ? " an" : ""}" data-deko-gruppe="${g}" aria-checked="${g === w}">
            <img alt="" data-deko-bild="${DEKO_BILD(DEKO_GRUPPEN[g][g === "weihnachten" ? 2 : 0])}"><span>${esc(D.gruppe[g])}</span></button>`).join("")}</div>`;
        if (k === "objekt") return `<h3>${lab}</h3><input type="hidden" name="o_objekt" value="${esc(w)}">
          <div class="stimmung-kacheln" role="radiogroup" aria-label="${esc(L.opt.objekt)}">${(DEKO_GRUPPEN[o.gruppe] || []).map((x) =>
            `<button type="button" role="radio" class="stimmung-kachel deko-objekt${x === w ? " an" : ""}" data-deko-objekt="${x}" aria-checked="${x === w}">
            ${x === "jahreszahl" ? `<b class="deko-jahr">${new Date().getFullYear() + 1}</b>` : `<img alt="" data-deko-bild="${DEKO_BILD(x)}">`}<span>${esc(D.objekt[x] || x)}</span></button>`).join("")}</div>`;
        if (k === "farbe" && !DEKO_FARBIG.includes(o.objekt)) return `<p class="leise">${esc(D.bildFarbe)}</p>`;   // seit 0.96
        if (k === "farbe") return `<h3>${lab}</h3><div class="zeile" role="radiogroup" aria-label="${esc(L.opt.farbe)}">
          <label><input type="radio" name="deko_farbart" value="akzent"${w ? "" : " checked"}> ${esc(D.akzent)}</label>
          <label><input type="radio" name="deko_farbart" value="eigen"${w ? " checked" : ""}> ${esc(D.eigen)}</label>
          <input type="color" name="deko_farbe" value="${esc(w || lay().thema.akzent || "#c62828")}" aria-label="${esc(D.eigen)}"></div>`;
        if (k === "spiegeln") return `<div class="zeile"><label>${lab}</label><select name="o_spiegeln">${["keins", "waagrecht", "senkrecht", "beide"]
          .filter((x) => !DEKO_HAENGT.includes(o.objekt) || x === "keins" || x === "waagrecht")
          .map((x) => `<option value="${x}" ${x === w ? "selected" : ""}>${esc(D.spiegeln[x])}</option>`).join("")}</select></div>
          ${DEKO_HAENGT.includes(o.objekt) ? `<p class="leise">${esc(D.haengt)}</p>` : ""}`;
      }
      if (e.typ === "stimmung" && (k === "qualitaet" || (k === "funken" && !STIMMUNG_GRUPPEN.feuer.includes(o.variante)))) return "";   // Funken nur bei Feuer
      if (k === "ordner") return `<div class="zeile"><label>${lab}</label><select name="o_ordner">${galerieOptionen(w, L.galKeinOrdner)}</select>${oeffnenKnopf("galerie", "o_ordner", "galerie", w)}</div>
        <p class="leise"><a href="#galerie">${esc(L.galOrdnerAnlegen)}</a></p>`;
      if (k === "liste") return `<h3>${lab}</h3><div id="raumListe">${(w || []).map((r, i) => `<div class="zeile" data-i="${i}">
          <input type="text" name="rn" value="${esc(r.name)}" placeholder="Name" class="b120"><input type="text" name="re" list="ents" value="${esc(r.entity)}" placeholder="sensor.…">
          <button class="knopf gefahr" name="rw">✕</button></div>`).join("")}</div><button class="knopf" id="raumPlus">${esc(L.raumNeu)}</button>`;
      if (e.typ === "kalender" && ["symbole", "ohne_symbol", "wann"].includes(k) && o.ansicht !== "symbole") return "";
      if (e.typ === "liste" && ["pfad", "spalte_text", "spalte_info", "spalte_wert"].includes(k) && !o.quelle) return "";
      if (k === "zeilen") {             // seit 0.53: Zeilen des Bausteins „Liste“
        const Z = L.zl;
        return `<h3>${lab}</h3>${o.quelle ? `<p class="leise">${esc(Z.quelleStatt)}</p>` : ""}<div id="zlListe">${(w || []).map((r, i) => `<div class="zeile listenzeile" data-i="${i}">
          <input type="text" name="zText" value="${esc(r.text)}" placeholder="${esc(Z.text)}" aria-label="${esc(Z.text)}" maxlength="60">
          <input type="text" name="zInfo" value="${esc(r.info)}" placeholder="${esc(Z.info)}" aria-label="${esc(Z.info)}" maxlength="120">
          <input type="text" name="zWert" value="${esc(r.wert)}" placeholder="${esc(Z.wert)}" aria-label="${esc(Z.wert)}" maxlength="24" class="b70">
          <input type="text" name="zIcon" list="symVorschlag" value="${esc(r.icon)}" placeholder="mdi-…" aria-label="${esc(L.opt.icon)}" spellcheck="false" class="b120">
          <label><input type="checkbox" name="zHervor" ${r.hervor ? "checked" : ""}> ${esc(Z.hervor)}</label>
          <button class="knopf klein" name="zHoch" title="${esc(Z.hoch)}" ${i ? "" : "disabled"}><i class="mdi mdi-arrow-up"></i></button>
          <button class="knopf gefahr" name="zWeg">✕</button></div>`).join("")}</div>
          <datalist id="symVorschlag">${SYM_VORSCHLAG.map((s) => `<option value="${s}">`).join("")}</datalist>
          <div class="zeile"><button class="knopf" id="zlPlus" ${(w || []).length >= 20 ? "disabled" : ""}>${esc(Z.neu)}</button></div>`;
      }
      if (k === "symbole") {
        const S = SYM_TEXTE[E.sprache] || SYM_TEXTE.de;
        return `<h3>${lab}</h3><p class="leise">${esc(S.hilfe)}</p><datalist id="symVorschlag">${SYM_VORSCHLAG.map((s) => `<option value="${s}">`).join("")}</datalist>
          <div id="symListe">${(w || []).map((r, i) => `<div class="zeile symregel" data-i="${i}">
          <input type="text" name="sText" value="${esc(r.text)}" placeholder="${esc(S.text)}" aria-label="${esc(S.text)}">
          <input type="text" name="sIcon" list="symVorschlag" value="${esc(r.icon)}" placeholder="mdi-…" aria-label="${esc(S.icon)}" spellcheck="false">
          <span class="icon mdi ${esc(r.icon)}"></span>
          <input type="color" name="sFarbe" value="${esc(r.farbe || "#ffffff")}" aria-label="${esc(S.farbe)}">
          <button class="knopf gefahr" name="sWeg" title="${esc(S.weg)}">✕</button></div>`).join("")}</div>
          <div class="zeile"><button class="knopf" id="symPlus">${esc(S.neu)}</button><button class="knopf" id="symVorlage">${esc(S.vorlage)}</button></div>`;
      }
      if (typeof w === "boolean") return `<div class="zeile"><label>${lab}</label>${schalter("o_" + k, w)}</div>`;
      if (k === "quelle") return `<div class="zeile"><label>${lab}</label><select name="o_quelle"><option value="">${esc(L.keineQuelle)}</option>
        ${(E.quellen || []).filter((q) => !QUELL_ARTEN[e.typ] || QUELL_ARTEN[e.typ].includes(q.art) || q.id === w)
            .map((q) => `<option value="${esc(q.id)}" ${q.id === w ? "selected" : ""}>${esc(q.name)} (${esc(q.id)})</option>`).join("")}</select>${oeffnenKnopf("quellen", "o_quelle", "quelle", w)}</div>`;
      if (k === "url") return `<div class="zeile"><label>${lab}</label><input type="text" name="o_url" value="${esc(w ?? "")}" spellcheck="false" class="voll">
        <button class="knopf" type="button" name="urlPruefen">${esc(L.pruefen)}</button><span class="leise" id="urlErg"></span></div>`;
      if (k === "pfad") return `<div class="zeile"><label>${lab}</label><input type="text" name="o_pfad" value="${esc(w ?? "")}" spellcheck="false">
        <button class="knopf" type="button" name="pfadWahl">${esc(L.waehlen)}</button></div><div class="pfadBaum"></div>`;
      if (WAHL[k]) return `<div class="zeile"><label>${lab}</label><select name="o_${k}">${WAHL[k].map((x) => `<option value="${x}" ${x === w ? "selected" : ""}>${esc(L.wahl[x] || x)}</option>`).join("")}</select></div>`;
      if (k === "datei") return `<div class="zeile"><label>${lab}</label><input type="file" name="o_pdfDatei" accept="application/pdf">
        <span class="leise" name="pdfStand">${esc(w ? "✓ " + w : "")}</span>${w ? " " + verweis("medien/" + w, T.panel.oeffnen) : ""}</div>`;
      if (k === "ziel") return `<div class="zeile"><label>${lab}</label><input type="datetime-local" name="o_ziel" value="${esc(w || "")}"></div>`;
      if (k === "bild") return `<div class="zeile"><label>${lab}</label><input type="file" name="o_bildDatei" accept="image/png,image/jpeg">
        <span class="leise">${esc(w || "")}</span></div>`;
      if (k === "farbe") return `<div class="zeile"><label>${lab}</label><input type="color" name="o_${k}" value="${esc(w || "#f0f0f0")}"></div>`;
      if (typeof w === "number") return `<div class="zeile"><label>${lab}</label><input type="number" step="any" name="o_${k}" value="${w}"></div>`;
      const liste = k === "entity" ? ' list="ents"' : "";
      return `<div class="zeile"><label>${lab}</label><input type="text" name="o_${k}" value="${esc(w ?? "")}"${liste}>${k === "icon" || k === "ohne_symbol" ? `<span class="icon mdi ${esc(w || "")}"></span>` : ""}</div>`;
    };
    const wannAn = !!(e.ab || e.bis || b.entity || b.quelle);
    if (!B.reiter[EIG_REITER]) EIG_REITER = "inhalt";
    const feldReiter = (r, html) => `<div class="reiter-feld" role="tabpanel" data-feld="${r}" ${r === EIG_REITER ? "" : "hidden"}>${html}</div>`;
    // seit 0.88 (Entscheidung 2026-12-05): Live-Video und Radio-Sender zeigen, was der Kanal einstellt – Verweise auf die Kanäle
    const vomKanal = e.typ === "video" || e.typ === "sender" ? (() => {
      const k = E.fernseher.filter((t) => t.layout === lay().id || (t.zeitplan || []).some((z) => z.layout === lay().id));
      return `<p class="leise">${esc(L.vomKanal)} ${k.length ? k.map((t) => verweis("fernseher/" + t.id, t.name)).join(", ") : esc(L.keinKanal)}</p>`;
    })() : "";
    ziel.innerHTML = `<div data-warn></div><h2>${esc(L.typ[e.typ] || e.typ)}</h2>${L.optHilfe[e.typ] ? `<p class="leise">${esc(L.optHilfe[e.typ])}</p>` : ""}${vomKanal}
      <div class="reiter" role="tablist">${Object.keys(B.reiter).map((r) => `<button type="button" role="tab" class="reiter-knopf ${r === EIG_REITER ? "an" : ""}" data-reiter="${r}"
        aria-selected="${r === EIG_REITER}">${esc(B.reiter[r])}${r === "wann" && wannAn ? ` <span class="punkt" title="${esc(B.wannAktiv)}">●</span>` : ""}${r === "animation" && (e.animationen || []).length ? ` <span class="punkt" title="${esc(B.animAktiv)}">●</span>` : ""}</button>`).join("")}</div>
      ${feldReiter("inhalt", `${Object.keys(o).filter((k) => !AUSSEHEN_OPT.includes(k)).map(feld).join("")}
        <div class="zeile"><label>${esc(L.sichtbar)}${hi("sichtbar")}</label>${schalter("sichtbar", e.sichtbar)}</div>`)}
      ${feldReiter("aussehen", `${Object.keys(o).filter((k) => AUSSEHEN_OPT.includes(k)).map(feld).join("")}
      <div class="zeile"><label>${esc(L.karte)}${hi("karte")}</label>${schalter("karte", e.karte)}</div>
      <div class="zeile"><label>${esc(L.schriftPos)}${hi("ausrichtung")}</label><input type="hidden" name="ausrichtung" value="${esc(e.ausrichtung || "links")}">
        <div class="neuner">${["oben-links", "oben-mitte", "oben-rechts", "links", "mitte", "rechts", "unten-links", "unten-mitte", "unten-rechts"].map((k) =>
          `<button type="button" class="${k === (e.ausrichtung || "links") ? "an" : ""}" data-pos="${k}" title="${esc(L.ausrichtungArt[k])}" aria-label="${esc(L.ausrichtungArt[k])}"></button>`).join("")}</div></div>
      <div class="zeile"><label>${esc(L.schriftEl)}${hi("schrift")}</label><select name="schrift"><option value="">${esc(L.wieLayout)}</option>
        ${SCHRIFTEN.map((k) => `<option value="${esc(k)}" data-schrift="${esc(k)}" ${k === e.schrift ? "selected" : ""}>${esc(k)}</option>`).join("")}</select></div>
      <div class="zeile"><label>${esc(L.textfarbe)}${hi("textfarbe")}</label><input type="color" name="textfarbe" value="${esc(e.textfarbe || "#ffffff")}">
        <label><input type="checkbox" name="textfarbeStd" ${e.textfarbe ? "" : "checked"}> ${esc(L.textfarbeStd)}</label></div>
      <div class="zeile"><label>${esc(L.gewicht)}${hi("gewicht")}</label><select name="gewicht">${Object.keys(L.gewichtArt).map((k) => `<option value="${k}" ${k === (e.gewicht || "") ? "selected" : ""}>${esc(L.gewichtArt[k])}</option>`).join("")}</select></div>
      <div class="zeile"><label>${esc(L.position)}${hi("position")}</label></div>
      <div class="zeile pos">${["x", "y", "w", "h"].map((k) => `<label>${{ x: "←", y: "↓", w: "↔", h: "↕" }[k]}<input type="number" name="p_${k}" value="${e[k]}" aria-label="${k}"></label>`).join("")}</div>`)}
      ${feldReiter("wann", `<h3>${esc(L.zeitraum)}</h3><p class="leise">${esc(L.zeitraumText)}</p>
        ${["ab", "bis"].map((k) => `<div class="zeile"><label>${esc(L[k])}</label><input type="date" name="z_${k}_tag" value="${esc((e[k] || "").slice(0, 10))}">
          <input type="time" name="z_${k}_zeit" value="${esc((e[k] || "").slice(11, 16))}"></div>`).join("")}
        <div class="zeile"><label><input type="checkbox" name="z_jaehrlich" ${e.jaehrlich ? "checked" : ""}> ${esc(L.jaehrlich)}</label></div>
        <p class="leise">${esc(L.jaehrlichText)}</p>
        <h3>${esc(L.bedingung)}${hi("bedingung")}</h3>
        <div class="zeile"><label>${esc(L.bedQuelle)}</label><select name="b_quelle"><option value="">${esc(L.bedHA)}</option>
          ${(E.quellen || []).filter((q) => q.art !== "google" || q.id === b.quelle).map((q) => `<option value="${esc(q.id)}" ${q.id === b.quelle ? "selected" : ""}>${esc(q.name)} (${esc(q.id)})</option>`).join("")}</select></div>
        <div class="zeile" data-bed="ha" ${b.quelle ? "hidden" : ""}><input type="text" name="b_entity" list="ents" value="${esc(b.entity || "")}" placeholder="${esc(L.bedingungEntity)}"></div>
        <div class="zeile" data-bed="api" ${b.quelle ? "" : "hidden"}><input type="text" name="b_pfad" value="${esc(b.pfad || "")}" placeholder="${esc(L.bedPfad)}" spellcheck="false">
          <button class="knopf" type="button" name="bPfadWahl">${esc(L.waehlen)}</button></div><div class="bPfadBaum"></div>
        <div class="zeile"><select name="b_op">${Object.keys(L.op).map((k) => `<option value="${esc(k)}" ${k === (b.op || "=") ? "selected" : ""}>${esc(L.op[k])}</option>`).join("")}</select>
          <input type="text" name="b_wert" value="${esc(b.wert || "")}" class="b140"></div>`)}
      ${feldReiter("animation", `<div data-animation></div>`)}
      <div class="zeile eig-fuss"><button class="knopf" name="vorne">${esc(L.vorne)}</button><button class="knopf" name="hinten">${esc(L.hinten)}</button>
        <button class="knopf" name="dup" title="Strg+D"><i class="mdi mdi-content-duplicate"></i> ${esc(B.duplizieren)}</button>
        <button class="knopf gefahr" name="weg">${esc(L.entfernen)}</button></div>`;
    ziel.querySelectorAll("[data-reiter]").forEach((k) => {
      k.onclick = () => {
        EIG_REITER = k.dataset.reiter;
        try { localStorage.setItem("signagecast-eig-reiter", EIG_REITER); } catch (_) { /* egal */ }
        ziel.querySelectorAll("[data-reiter]").forEach((x) => { const an = x === k; x.classList.toggle("an", an); x.setAttribute("aria-selected", String(an)); });
        ziel.querySelectorAll("[data-feld]").forEach((f) => { f.hidden = f.dataset.feld !== EIG_REITER; });
      };
    });
    ziel.querySelectorAll(".ihilfe").forEach((k) => {
      k.onclick = (ev) => {
        ev.preventDefault();
        const z = k.closest(".zeile, h3"), da = z.nextElementSibling;
        if (da && da.classList.contains("hilfetext")) { da.remove(); k.setAttribute("aria-expanded", "false"); return; }
        const t = document.createElement("p"); t.className = "leise hilfetext"; t.textContent = B.h[k.dataset.hilfe];
        z.after(t); k.setAttribute("aria-expanded", "true");
      };
    });
    schriftVorschau(ziel);
    const aendern = () => {
      merken();
      for (const k of Object.keys(o)) {
        if (k === "liste" || k === "bild" || k === "datei" || k === "symbole" || k === "zeilen" || k === "qualitaet") continue;
        const inp = ziel.querySelector(`[name=o_${k}]`); if (!inp) continue;
        o[k] = inp.type === "checkbox" ? inp.checked : inp.type === "number" ? Number(inp.value) : inp.value;
        if (k === "pfad") o[k] = o[k].trim();
      }
      if (e.typ === "stimmung") {                     // seit 0.93: Qualität aus den Knöpfen, Funken nur bei Feuer
        const q = ziel.querySelector("[name=o_qualitaet]:checked");
        o.qualitaet = q && q.value === "hoch" && !STIMMUNG_OHNE_4K.includes(o.variante) ? "hoch" : "standard";
        if (!STIMMUNG_GRUPPEN.feuer.includes(o.variante)) o.funken = false;
      }
      if (o.symbole && ziel.querySelector("#symListe")) o.symbole = [...ziel.querySelectorAll("#symListe .zeile")].map((z) => ({ text: z.querySelector("[name=sText]").value,
        icon: z.querySelector("[name=sIcon]").value.trim(), farbe: z.querySelector("[name=sFarbe]").value }));
      ziel.querySelectorAll("#symListe .zeile").forEach((z, i) => { const s = z.querySelector(".icon"), r = o.symbole[i];
        s.className = "icon mdi " + r.icon; s.style.color = r.farbe; });
      if (o.zeilen && ziel.querySelector("#zlListe")) o.zeilen = [...ziel.querySelectorAll("#zlListe .zeile")].map((z) => ({ text: z.querySelector("[name=zText]").value,
        info: z.querySelector("[name=zInfo]").value, wert: z.querySelector("[name=zWert]").value, icon: z.querySelector("[name=zIcon]").value.trim(),
        hervor: z.querySelector("[name=zHervor]").checked }));
      if (o.liste) o.liste = [...ziel.querySelectorAll("#raumListe .zeile")].map((z) => ({ name: z.querySelector("[name=rn]").value, entity: z.querySelector("[name=re]").value }));
      e.sichtbar = ziel.querySelector("[name=sichtbar]").checked;
      e.karte = ziel.querySelector("[name=karte]").checked;
      e.ausrichtung = ziel.querySelector("[name=ausrichtung]").value;
      e.schrift = ziel.querySelector("[name=schrift]").value;
      e.gewicht = ziel.querySelector("[name=gewicht]").value;
      e.textfarbe = ziel.querySelector("[name=textfarbeStd]").checked ? "" : ziel.querySelector("[name=textfarbe]").value;
      for (const k of ["x", "y", "w", "h"]) e[k] = Number(ziel.querySelector(`[name=p_${k}]`).value) || 0;
      e.w = klemm(e.w, 1, 48); e.h = klemm(e.h, 1, 27); e.x = klemm(e.x, 0, 48 - e.w); e.y = klemm(e.y, 0, 27 - e.h);
      const be = ziel.querySelector("[name=b_entity]").value.trim(), bq = ziel.querySelector("[name=b_quelle]").value;
      const bop = ziel.querySelector("[name=b_op]").value, bw = ziel.querySelector("[name=b_wert]").value;
      e.bedingung = bq ? { quelle: bq, pfad: ziel.querySelector("[name=b_pfad]").value.trim(), op: bop, wert: bw }
        : be ? { entity: be, op: bop, wert: bw } : null;
      for (const k of ["ab", "bis"]) {                  // Zeitraum (seit 0.21): Datum, optional mit Uhrzeit
        const tag = ziel.querySelector(`[name=z_${k}_tag]`).value, zeit = ziel.querySelector(`[name=z_${k}_zeit]`).value;
        e[k] = tag ? tag + (zeit ? "T" + zeit : "") : "";
      }
      if (ziel.querySelector("[name=z_jaehrlich]").checked && (e.ab || e.bis)) e.jaehrlich = true; else delete e.jaehrlich;   // seit 0.95
      const farbart = e.typ === "saisondeko" && ziel.querySelector("[name=deko_farbart]:checked");   // fehlt bei Bildern (seit 0.96)
      if (farbart) o.farbe = farbart.value === "eigen" ? ziel.querySelector("[name=deko_farbe]").value : "";
      ziel.querySelector("[data-bed=ha]").hidden = !!bq; ziel.querySelector("[data-bed=api]").hidden = !bq;
      $("#lSpeichern").textContent = L.speichern + " *";
      if (handy()) listeZeichnen(); else leinwandZeichnen();
      for (const k of ["icon", "ohne_symbol"]) { const ic = ziel.querySelector(`[name=o_${k}] + .icon`); if (ic) ic.className = "icon mdi " + (o[k] || ""); }
    };
    ziel.querySelectorAll("input, select").forEach((i) => { i.onchange = aendern; });
    ziel.querySelectorAll(".stimmung-kachel").forEach((k) => {      // seit 0.91: Variante der Stimmung per Kachel
      k.onclick = () => { ziel.querySelector("[name=o_variante]").value = k.dataset.variante;
        ziel.querySelectorAll(".stimmung-kachel").forEach((x) => { x.classList.toggle("an", x === k); x.setAttribute("aria-checked", String(x === k)); });
        aendern(); eigenschaftenZeichnen(); };      // seit 0.93 neu zeichnen: „Hoch“ und Funken hängen an der Variante
    });
    ziel.querySelectorAll("[name=o_qualitaet]").forEach((r) => { r.onchange = () => { aendern(); eigenschaftenZeichnen(); }; });
    const stiStd = ziel.querySelector("[data-sti-standard]");
    if (stiStd) stiStd.onclick = () => { ziel.querySelector("[name=o_qualitaet][value=standard]").checked = true; aendern(); eigenschaftenZeichnen(); };
    ziel.querySelectorAll("[data-stimmung-bild]").forEach((img) => stimmungBild(img, img.dataset.stimmungBild));
    // Saison-Deko (seit 0.95): neue Gruppe -> erstes Objekt; Zeitraum folgt der Gruppe, wenn er noch der Voreinstellung entspricht
    ziel.querySelectorAll("[data-deko-gruppe]").forEach((k) => {
      k.onclick = () => {
        const alt = o.gruppe, neu = k.dataset.dekoGruppe;
        if (alt === neu) return;
        const v = dekoZeitraum(alt), war = !e.ab && !e.bis || (e.ab || "").slice(5) === v.ab.slice(5) && (e.bis || "").slice(5) === v.bis.slice(5);
        ziel.querySelector("[name=o_gruppe]").value = neu; ziel.querySelector("[name=o_objekt]").value = DEKO_GRUPPEN[neu][0];
        aendern();
        if (war) Object.assign(e, dekoZeitraum(neu));
        if (DEKO_HAENGT.includes(o.objekt) && ["senkrecht", "beide"].includes(o.spiegeln)) o.spiegeln = o.spiegeln === "beide" ? "waagrecht" : "keins";
        eigenschaftenZeichnen(); if (!handy()) leinwandZeichnen();
      };
    });
    ziel.querySelectorAll("[data-deko-objekt]").forEach((k) => {
      k.onclick = () => {
        ziel.querySelector("[name=o_objekt]").value = k.dataset.dekoObjekt;
        aendern();
        if (DEKO_HAENGT.includes(o.objekt) && ["senkrecht", "beide"].includes(o.spiegeln)) o.spiegeln = o.spiegeln === "beide" ? "waagrecht" : "keins";
        eigenschaftenZeichnen(); if (!handy()) leinwandZeichnen();
      };
    });
    ziel.querySelectorAll("[data-deko-bild]").forEach((img) => dekoBild(img, img.dataset.dekoBild));
    ziel.querySelectorAll(".neuner button").forEach((k) => {
      k.onclick = () => { ziel.querySelector("[name=ausrichtung]").value = k.dataset.pos;
        ziel.querySelectorAll(".neuner button").forEach((x) => x.classList.toggle("an", x === k)); aendern(); };
    });
    const bd = ziel.querySelector("[name=o_bildDatei]");
    if (bd) bd.onchange = () => aktion(null, async () => {
      const f = bd.files[0]; if (!f) return;
      const b64 = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(f); });
      const d = await senden("/api/bilder", { daten: b64 });
      merken(); o.bild = d.bild; $("#lSpeichern").textContent = L.speichern + " *"; eigenschaftenZeichnen();
      if (handy()) listeZeichnen(); else leinwandZeichnen();
    });
    // PDF hochladen (seit 0.21): in Stücken wie eigene Medien; der Dienst wandelt die Seiten in Bilder um
    const pd = ziel.querySelector("[name=o_pdfDatei]");
    if (pd) pd.onchange = () => aktion(null, async () => {
      const f = pd.files[0]; if (!f) return;
      const STUECK = 3 * 1024 * 1024, teile = Math.max(1, Math.ceil(f.size / STUECK));
      const kennung = Math.random().toString(36).slice(2, 12).replace(/[^a-z0-9]/g, "a").padEnd(10, "x");
      ziel.querySelector("[name=pdfStand]").textContent = L.laedt;
      let d = null;
      for (let nr = 0; nr < teile; nr++) {
        const roh = new Uint8Array(await f.slice(nr * STUECK, (nr + 1) * STUECK).arrayBuffer());
        let bin = ""; for (let i = 0; i < roh.length; i += 0x8000) bin += String.fromCharCode(...roh.subarray(i, i + 0x8000));
        d = await senden("/api/medien/teil", { kennung, nr, daten: btoa(bin), fertig: nr === teile - 1, zweck: "pdf", gesamt: f.size });
      }
      merken(); o.datei = d.pdf; $("#lSpeichern").textContent = L.speichern + " *"; eigenschaftenZeichnen();
      ziel.querySelector("[name=pdfStand]").textContent = "✓ " + L.seiten(d.seiten);
      if (handy()) listeZeichnen(); else leinwandZeichnen();
    });
    // Pfad aus der letzten Antwort der Datenquelle wählen (Baum)
    const up = ziel.querySelector("[name=urlPruefen]");
    if (up) up.onclick = (ev) => aktion(ev.target, async () => {
      const r = await senden("/api/webseite/pruefen", { url: ziel.querySelector("[name=o_url]").value });
      ziel.querySelector("#urlErg").innerHTML = r.einbettbar === true ? `<span class="gut">${esc(L.einbettbarJa)}</span>`
        : r.einbettbar === false ? `<span class="schlecht">${esc(L.einbettbarNein)}: ${esc(r.grund)}</span> ${esc(L.tippFoto)}` : `${esc(L.einbettbarUnklar)}: ${esc(r.grund)}`;
    }, null);
    const pw = ziel.querySelector("[name=pfadWahl]");
    if (pw) pw.onclick = (ev) => aktion(ev.target, () => pfadWaehlen(ziel.querySelector(".pfadBaum"), ziel.querySelector("[name=o_quelle]").value,
      (p) => { ziel.querySelector("[name=o_pfad]").value = p; aendern(); }), null);
    ziel.querySelector("[name=bPfadWahl]").onclick = (ev) => aktion(ev.target, () => pfadWaehlen(ziel.querySelector(".bPfadBaum"), ziel.querySelector("[name=b_quelle]").value,
      (p) => { ziel.querySelector("[name=b_pfad]").value = p; aendern(); }), null);
    const tf = ziel.querySelector("[name=textfarbe]");
    if (tf) tf.oninput = () => { ziel.querySelector("[name=textfarbeStd]").checked = false; };
    // Kalender-Symbole (seit 0.28): Darstellung umschalten zeigt/versteckt die Symbol-Optionen; Farbe der Vorschau per JS (CSP)
    ziel.querySelectorAll("#symListe .zeile").forEach((z, i) => { z.querySelector(".icon").style.color = (o.symbole[i] || {}).farbe || ""; });
    const an = ziel.querySelector("[name=o_ansicht]");
    if (an && e.typ === "kalender") an.onchange = () => { aendern(); eigenschaftenZeichnen(); };
    const sp = ziel.querySelector("#symPlus");
    if (sp) sp.onclick = () => { aendern(); o.symbole.push({ text: "", icon: "mdi-calendar", farbe: "" }); eigenschaftenZeichnen(); };
    const sv = ziel.querySelector("#symVorlage");
    if (sv) sv.onclick = () => { aendern(); const S = SYM_TEXTE[E.sprache] || SYM_TEXTE.de;
      const da = new Set(o.symbole.map((r) => r.text.toLowerCase()));
      S.muell.forEach(([text, icon, farbe]) => { if (!da.has(text.toLowerCase())) o.symbole.push({ text, icon, farbe }); });
      o.symbole = o.symbole.slice(0, 12); eigenschaftenZeichnen(); if (handy()) listeZeichnen(); else leinwandZeichnen(); };
    ziel.querySelectorAll("[name=sWeg]").forEach((k) => { k.onclick = () => { k.closest(".zeile").remove(); aendern(); }; });
    const zp = ziel.querySelector("#zlPlus");
    if (zp) zp.onclick = () => { aendern(); o.zeilen.push({ text: "", info: "", wert: "", icon: "", hervor: false }); eigenschaftenZeichnen(); };
    ziel.querySelectorAll("[name=zWeg]").forEach((k) => { k.onclick = () => { k.closest(".zeile").remove(); aendern(); }; });
    ziel.querySelectorAll("[name=zHoch]").forEach((k) => { k.onclick = () => { const z = k.closest(".zeile"); z.previousElementSibling?.before(z); aendern(); eigenschaftenZeichnen(); }; });
    const lq = ziel.querySelector("[name=o_quelle]");
    if (lq && e.typ === "liste") lq.onchange = () => { aendern(); eigenschaftenZeichnen(); };
    const rp = ziel.querySelector("#raumPlus");
    if (rp) rp.onclick = () => { aendern(); o.liste.push({ name: "", entity: "" }); eigenschaftenZeichnen(); };
    ziel.querySelectorAll("[name=rw]").forEach((k) => { k.onclick = () => { k.closest(".zeile").remove(); aendern(); }; });
    const els = lay().elemente, i = els.indexOf(e);
    ziel.querySelector("[name=vorne]").onclick = () => { merken(); els.splice(i, 1); els.push(e); zeichnen(); };
    ziel.querySelector("[name=hinten]").onclick = () => { merken(); els.splice(i, 1); els.unshift(e); zeichnen(); };
    ziel.querySelector("[name=weg]").onclick = () => { merken(); els.splice(i, 1); GEWAEHLT = null; zeichnen(); };
    ziel.querySelector("[name=dup]").onclick = duplizieren;
    // seit 0.90: Animationen (animation.js) – eigene Felder, eigene Änderung (rückgängig wie alles andere)
    animationReiter(ziel.querySelector("[data-animation]"), e, {
      aendern: (fn) => { merken(); fn(); $("#lSpeichern").textContent = L.speichern + " *"; if (handy()) listeZeichnen(); else leinwandZeichnen();
        const r = ziel.querySelector('[data-reiter="animation"]');
        if (r) r.innerHTML = esc(B.reiter.animation) + ((e.animationen || []).length ? ` <span class="punkt" title="${esc(B.animAktiv)}">●</span>` : ""); },
      leinwand: () => $("#leinwand") && $("#leinwand").querySelector(`[data-id="${e.id}"]`),
    });
    if (WARN[e.id]) ziel.querySelector("[data-warn]").innerHTML = WARN[e.id].map((t) => `<p class="warn">⚠ ${esc(t)}</p>`).join("");
  };

  // ---------- Kurzbefehle (seit 0.58), nur im Editor und nicht beim Tippen in Feldern ----------
  if (LTASTEN) document.removeEventListener("keydown", LTASTEN);
  LTASTEN = (ev) => {
    if (ANSICHT !== "editor" || !$("#lSpeichern") || !document.body.contains(inhalt) || document.querySelector(".seitenfeld, dialog[open]")) return;
    const t = ev.target, tippen = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
    if (tippen) return;
    const strg = ev.ctrlKey || ev.metaKey, k = ev.key.toLowerCase();
    if (strg && k === "z" && !ev.shiftKey) { ev.preventDefault(); zurueck(); }
    else if (strg && (k === "y" || k === "z" && ev.shiftKey)) { ev.preventDefault(); vor(); }
    else if (strg && k === "d") { ev.preventDefault(); duplizieren(); }
    else if (strg && k === "c" && !String(window.getSelection() || "")) { if (kopieren()) ev.preventDefault(); }
    else if (strg && k === "v") { ev.preventDefault(); ablageEinfuegen(); }
    else if (strg && k === "a" && !handy()) { ev.preventDefault(); AUSWAHL = new Set(lay().elemente.map((x) => x.id)); GEWAEHLT = lay().elemente.length ? lay().elemente[lay().elemente.length - 1].id : null; neuZeichnen(); }
    else if ((ev.key === "Delete" || ev.key === "Backspace") && AUSWAHL.size) { ev.preventDefault(); entfernen(); }
    else if (ev.key === "Escape" && AUSWAHL.size) { GEWAEHLT = null; AUSWAHL.clear(); neuZeichnen(); }
  };
  document.addEventListener("keydown", LTASTEN);

  if (ANSICHT === "editor" && LS[LI]) zeichnen(); else { ANSICHT = "liste"; listeAlle(); }
}

async function stilBilderZeigen(stil) {
  const ziel = document.getElementById("stilBilder");
  if (!ziel) return;
  const stile = stil === "gemischt" ? ["natur", "stadt", "himmel", "berge", "meer"] : [stil];   // gemischt = nur Landschaften
  ziel.innerHTML = "";
  for (const s of stile) for (const z of ["morgen", "tag", "abend", "nacht"]) {
    const img = document.createElement("img");
    img.alt = `${s} ${z}`; img.title = `${s} · ${z}`;
    ziel.appendChild(img);
    dienstBinaer.get(`/bilder/stile/klein/${s}-${z}.jpg`, {}, {}).then((d) => { img.src = URL.createObjectURL(new Blob([d], { type: "image/jpeg" })); }).catch(() => {});
  }
}

function neueId() { return Math.random().toString(36).slice(2, 10).replace(/[^a-z0-9]/g, "a").padEnd(8, "x"); }
function klemm(w, lo, hi) { return Math.max(lo, Math.min(hi, w)); }

function vorschauText(e, L) {
  return (e.ab || e.bis ? "⏱ " : "") + vorschauInhalt(e, L);        // ⏱ = nur im Zeitraum (seit 0.21)
}
function vorschauInhalt(e, L) {
  const d = VORSCHAU, o = e.optionen;
  const w = (ent, f) => (d && d.werte && d.werte[ent] ? (f ? d.werte[ent][f] : d.werte[ent].state) : null);
  switch (e.typ) {
    case "uhr": return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    case "datum": return new Date().toLocaleDateString([], { weekday: "long", day: "numeric", month: "long" });
    case "temperatur": return d && d.wetter.temperatur != null ? d.wetter.temperatur + " °C" : L.typ.temperatur;
    case "kachel": return `${o.name || o.entity || L.typ.kachel}${o.entity && w(o.entity) != null ? ": " + w(o.entity) + " " + (w(o.entity, "einheit") || "") : ""}`;
    case "raeume": return (o.liste || []).map((r) => r.name).join(", ") || L.typ.raeume;
    case "text": return (o.laufband ? "⟵ " : "") + (o.text || L.typ.text);
    case "logo": return "🖼 " + (o.bild ? "Logo" : L.typ.logo);
    case "kamera": return "📷 " + (o.entity || L.typ.kamera);
    case "kalender": return "📅 " + (o.titel || o.entity || o.quelle || L.typ.kalender);
    case "meldung": return "💬 " + (o.entity || L.typ.meldung);
    case "video": return "▶ " + L.typ.video;
    case "apiwert": return `${o.name ? o.name + ": " : ""}${o.vorlage || (o.pfad ? "{" + o.pfad + "}" : L.typ.apiwert)}${o.einheit ? " " + o.einheit : ""}`;
    case "apiliste": return "☰ " + (o.titel || o.quelle || L.typ.apiliste);
    case "apibild": return "🖼 " + (o.quelle || L.typ.apibild);
    case "anzeige": return (o.darstellung === "ampel" ? "● " : "▬ ") + (o.name || o.pfad || L.typ.anzeige);
    case "countdown": return "⏳ " + (o.vorlage || L.typ.countdown);
    case "qrcode": return "▦ " + (o.beschriftung || L.typ.qrcode);
    case "aufruf": return "📣 " + (o.titel || L.typ.aufruf);
    case "bewertungen": return "⭐ " + (o.titel || ((E.quellen || []).find((q) => q.id === o.quelle) || {}).name || L.typ.bewertungen);
    case "webcam": return "🎥 " + (o.quelle || L.typ.webcam);
    case "unwetter": return "⚠ " + L.typ.unwetter;
    case "diagramm": return "📈 " + (o.name || o.entity || o.pfad || L.typ.diagramm);
    case "webseite": return "🌐 " + (o.url.replace(/^https?:\/\//, "").slice(0, 30) || L.typ.webseite);
    case "pdf": return "📄 " + (o.datei ? "PDF" : L.typ.pdf);
    case "liste": return "☰ " + (o.titel || (o.zeilen || []).map((r) => r.text).filter(Boolean).slice(0, 3).join(", ") || o.quelle || L.typ.liste);
    case "saisondeko": return (o.gruppe === "silvester" ? "🎆 " : "🎄 ") + ((L.deko.objekt || {})[o.objekt] || o.objekt);
    case "stimmung": return (STIMMUNG_SYMBOL[Object.keys(STIMMUNG_GRUPPEN).find((g) => STIMMUNG_GRUPPEN[g].includes(o.variante))] || "🔥") + " "
      + (L.stimmung[o.variante] || L.typ.stimmung) + (o.qualitaet === "hoch" ? " · 4K" : "") + (o.funken ? " ✦" : "")
      + (o.qualitaet === "hoch" && LS && LS[LI] && stimmungProbleme(LS[LI].id).kann.length ? " ⚠" : "");   // Warnsymbol (seit 0.93)
    case "galerie": return "🖼 " + ((((E.galerie && E.galerie.ordner) || []).find((x) => x.id === o.ordner) || {}).name || L.typ.galerie);
    default: return L.typ[e.typ] || e.typ;
  }
}

// Baustein „Stimmung“ (seit 0.91): Standbilder der Varianten kommen von der TV-Seite (www/bilder/stimmung/), einmal geladen
// Seit 0.93 in Gruppen (wie app/stimmung.py GRUPPEN); lagerfeuer und feuerschale haben keine 4K-Aufnahme
const STIMMUNG_GRUPPEN = { feuer: ["kamin", "lagerfeuer", "feuerschale", "kerzen", "feuerstelle", "feuerrost", "feuerring"],
                           wasser: ["bachlauf", "regen", "brandung", "aquarium"], natur: ["wiese", "schneefall"], himmel: ["wolken", "polarlichter"] };
const STIMMUNG_OHNE_4K = ["lagerfeuer", "feuerschale"], STIMMUNG_BILDER = {};
const STIMMUNG_SYMBOL = { feuer: "🔥", wasser: "🌊", natur: "🌿", himmel: "☁" };
let STIMMUNG_GERAETE = null;        // Geräte aus /api/player, einmal je Sitzung des Designers geladen (null = noch nicht)
function stimmungGeraeteLaden(danach) {
  if (STIMMUNG_GERAETE) return;
  STIMMUNG_GERAETE = [];
  holen("/api/player").then((d) => { STIMMUNG_GERAETE = d.geraete || []; danach(); }).catch(() => {});
}
// Geräte der Kanäle, die dieses Layout zeigen (wie app/offline.py layouts_fuer): welche 4K/H.265 vermutlich nicht abspielen
// (im Stream zählt, was der Browser des Servers meldet) und ob ein Stream unter 4K läuft (der Server rechnet herunter)
function stimmungProbleme(lid) {
  const ls = (E && E.layouts) || [];
  const tv = new Map(((E && E.fernseher) || []).filter((t) => {
    const ids = new Set([t.layout, ...(t.zeitplan || []).map((r) => r.layout), ...((t.karussell || {}).layouts || [])]);
    return ls.some((l) => ids.has(l.id)) ? ids.has(lid) : !!ls[0] && ls[0].id === lid;
  }).map((t) => [t.id, t]));
  const g = (STIMMUNG_GERAETE || []).filter((x) => tv.has(x.tv));
  return { kann: g.filter((x) => x.h265 === false), herunter: g.some((x) => x.modus === "stream" && tv.get(x.tv).aufloesung < 2160) };
}
// Saison-Deko (seit 0.95): Kachelbild vom Dienst (deko/…), wie die Standbilder der Stimmung
const DEKO_BILDER = {};
function dekoBild(img, n) {                              // n mit Endung: Tannenbäume .svg, sonst die kleine Fassung (.webp, seit 0.96)
  if (!DEKO_BILDER[n]) DEKO_BILDER[n] = dienstBinaer.get(`/deko/${n}`, {}, {})
    .then((d) => URL.createObjectURL(new Blob([d], { type: n.endsWith(".svg") ? "image/svg+xml" : "image/webp" }))).catch(() => { delete DEKO_BILDER[n]; return ""; });
  DEKO_BILDER[n].then((u) => { if (u) img.src = u; });
}
function stimmungBild(img, v) {
  if (!STIMMUNG_BILDER[v]) STIMMUNG_BILDER[v] = dienstBinaer.get(`/bilder/stimmung/${v}.jpg`, {}, {})
    .then((d) => URL.createObjectURL(new Blob([d], { type: "image/jpeg" }))).catch(() => { delete STIMMUNG_BILDER[v]; return ""; });
  STIMMUNG_BILDER[v].then((u) => { if (u) img.src = u; });
}
