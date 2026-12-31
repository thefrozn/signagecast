// SignageCast – Verwaltung: Grundlagen: Sprache, Hilfsfunktionen, ungesicherte Änderungen, Menü (Bereiche, Seiten, Kacheln), Downloads.
// Teil der Verwaltung (seit 0.72.2 aus tv.js herausgelöst, Inhalt unverändert). Klassisches Skript ohne Module:
// alle Teile teilen sich die globalen Namen; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
let T = TEXTE[(cockpit.language || "de").startsWith("de") ? "de" : "en"];

// ---------- Hilfsfunktionen ----------
const $ = (sel, wurzel = document) => wurzel.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// Arbeitsspeicher eines Pi als Nenngröße: MemTotal liegt etwas darunter (z. B. 2-GB-Pi ≈ 1850 MB)
const ramNenn = (mb) => { const n = [512, 1024, 2048, 4096, 8192, 16384].find((x) => mb <= x); return !n ? Math.round(mb / 1024) + " GB" : n < 1024 ? n + " MB" : n / 1024 + " GB"; };
function el(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; }

async function holen(pfad) {
  const t = await dienst.get(pfad, {}, KOPF);
  return JSON.parse(t);
}
// Meldung des Dienstes in der Sprache der Verwaltung (Kennung + Werte), sonst der Text des Dienstes
function meldungText(m, rueckfall) {
  const vorlage = m && m.code && T.meldung && T.meldung[m.code];
  const p = m && m.innen ? { ...m.p, d: meldungText(m.innen) } : (m && m.p) || {};    // innere Meldung, z. B. „Layout X: …“
  return vorlage ? vorlage.replace(/\{(\w+)\}/g, (_, k) => (p[k] ?? "")) : (rueckfall || (m && m.text) || "");
}
async function senden(pfad, daten) {
  const t = await dienst.post(pfad, JSON.stringify(daten || {}), KOPF);
  const d = JSON.parse(t);
  if (!d.ok) throw new Error(meldungText(d, d.fehler) || T.fehler);
  return d;
}
let meldungZeit;
function melden(text, fehler) {
  const m = $("#meldung");
  m.textContent = (fehler ? T.fehler + ": " : "") + text;
  m.classList.add("an");
  clearTimeout(meldungZeit);
  meldungZeit = setTimeout(() => m.classList.remove("an"), fehler ? 6000 : 2500);
}
async function aktion(knopf, fn, okText) {
  if (knopf) knopf.disabled = true;
  try { const r = await fn(); if (okText !== null) melden(okText || T.gespeichert); if (knopf) gespeichert(knopf); return r; }
  catch (e) { melden(e.message || String(e), true); }
  finally { if (knopf) knopf.disabled = false; }
}
const schalter = (name, an) => `<label class="schalter"><input type="checkbox" name="${esc(name)}" ${an ? "checked" : ""}><span></span></label>`;
const dauer = (s) => { const t = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60); return (t ? t + " d " : "") + h + " h " + m + " min"; };
const ORT = () => E.sprache === "en" ? "en-GB" : "de-DE";   // Zeitformat nach Sprache der Verwaltung, 24 h (seit 0.23.2)
const uhrzeit = (ts) => ts ? new Date(ts * 1000).toLocaleTimeString(ORT(), { hour: "2-digit", minute: "2-digit" }) : "–";

let KOMPAKT = false;   // seit 0.86: Kompakt-Image für den Pi (Server und Anzeige auf einem Pi)
let E = null, KAT_STANDARD = [], KAT_GRENZEN = [40, 6], STUFEN = [], ENTITAETEN = null, BAUSTEINE = {}, SCHRIFTEN = ["Roboto"];
// YouTube-Qualitätsstufen als Auflösung anzeigen (intern bleiben die YouTube-Namen)
const STUFE_P = { tiny: "144p", small: "240p", medium: "360p", large: "480p", hd720: "720p", hd1080: "1080p",
                  hd1440: "1440p", hd2160: "2160p", highres: "4320p" };
const stufeText = (x) => STUFE_P[x] || x;
// Kategorien (seit 0.37 editierbar, in E.kategorien): Kennungen, Name (eigener oder übersetzter Standard), Gruppen
const katIds = () => E.kategorien.map((k) => k.id);
const katName = (id) => { const k = E.kategorien.find((x) => x.id === id); return (k && k.name) || T.kat[id] || id; };
const katOptionen = (gewaehlt) => E.kategorien.map((k) => `<option value="${esc(k.id)}" ${k.id === gewaehlt ? "selected" : ""}>${esc(katName(k.id))}</option>`).join("");
// Kategorie-Schalter in zwei Gruppen (seit 0.32): Tiere und weitere Themen
const katSchalter = (prefix, aus, h = "h4") => ["tiere", "themen"].map((g) => [g, E.kategorien.filter((k) => k.gruppe === g).map((k) => k.id)])
  .filter(([, ks]) => ks.length).map(([g, ks]) => `<${h}>${esc(T.katGruppe[g])}</${h}>` +
    ks.map((k) => `<div class="zeile"><label>${esc(katName(k))}</label>${schalter(prefix + k, !aus.includes(k))}</div>`).join("")).join("");

// ---------- Nicht gespeicherte Änderungen (seit 0.17) ----------
// Eine Eingabe markiert ihre Karte; ein erfolgreicher Speichern-Knopf hebt die Markierung seiner Karte auf
// (liegt der Knopf außerhalb einer Karte: aller Karten daneben). Datei-Auswahl und reine Suchfelder zählen nicht.
const istSpeichern = (b) => b.tagName === "BUTTON" && b.textContent.trim() === T.speichern;
function aenderungMerken(ev) {
  const z = ev.target;
  if (!z.matches("input, select, textarea") || z.type === "file" || z.dataset.frei !== undefined) return;
  const karte = z.closest(".karte");
  if (!karte) return;
  const mitKnopf = [...karte.querySelectorAll("button")].some(istSpeichern) ||
                   [...karte.parentElement.querySelectorAll(":scope > .zeile button")].some(istSpeichern);
  if (mitKnopf) { karte.classList.add("geaendert"); karte.dataset.ungespeichert = T.ungespeichert; }
}
function gespeichert(knopf) {
  const karte = knopf.closest(".karte");
  for (const k of karte ? [karte] : knopf.closest(".zeile")?.parentElement?.querySelectorAll(".karte.geaendert") || []) k.classList.remove("geaendert");
}
const ungespeichert = () => !!document.querySelector("#inhalt .karte.geaendert");
window.addEventListener("beforeunload", (e) => { if (ungespeichert()) { e.preventDefault(); e.returnValue = ""; } });

// ---------- Reiter ----------
// Mehrere Teile auf einer Seite: jeder zeichnet in seinen eigenen Kasten (seit 0.31.1, seit 0.49 beliebig viele)
const teile = (...fs) => async (i) => {
  i.innerHTML = fs.map((_, n) => `<div id="teil${n}"></div>`).join("");
  for (let n = 0; n < fs.length; n++) await fs[n]($("#teil" + n));
};
// Medien (seit 0.65 Hauptpunkt; seit 0.72 Dateien, Galerien, Einspieler) – unter Bildern und Galerien der Weg zu den Speicherorten
const mitOrte = (f) => async (i) => {
  i.innerHTML = `<div id="mtInhalt"></div>
    <p class="leise">${esc(T.mediathek.orte)} <a href="#speicherorte">${esc(T.bereiche.einstellungen)} → ${esc(T.reiter.speicherorte)}</a></p>`;
  await f($("#mtInhalt"));
};
// Bereiche (seit 0.17; seit 0.65 nach docs/UI-RULES.md): Hauptpunkte sind Dinge, höchstens zwei Ebenen, Adresse je Seite als #<seite>.
// Die Einstellungen stehen getrennt am Ende und öffnen eine Kachelseite (KACHELN); Durchsage und Notfall sind Knöpfe im Kopf.
// Die Kennungen der Seiten (#fernseher = Kanäle, #automatik = Einstellungen → Live-Videos …) bleiben gleich, alte leitet ALT weiter.
const BEREICHE = [["uebersicht", ["uebersicht"]], ["fernseher", ["fernseher", "gruppen"]], ["player", ["player"]], ["layout", ["layout"]],
                  ["quellen", ["quellen"]], ["medien", ["medien", "galerie", "einspieler", "wiedergabe"]], ["live", ["streams", "kategorien"]],
                  ["radio", ["radio"]], ["einstellungen", ["einstellungen"]]];
const NEBEN = ["durchsage", "notfall"];                                // Seiten ohne Menüpunkt (Knöpfe im Kopf)
const UNTER = { einrichten: "player" };                               // Seiten unter einer anderen (seit 0.65: „+ Neues Gerät“ unter Geräte)
const ALT = { anzeige: "allgemein", verbindung: "ha", leistung: "zustand", speicher: "zustand", suche: "automatik", video: "automatik", live: "streams" };  // gemerkte Reiter bis 0.16, 0.48, 0.56 bzw. 0.64
// Einstellungs-Kacheln (seit 0.65): Kachel → ihre Seiten (System mit vier Reitern), dazu das Symbol
const KACHELN = [["allgemein", ["allgemein"]], ["ha", ["ha"]], ["benachrichtigung", ["benachrichtigung"]], ["zugang", ["zugang"]],
                 ["ki", ["ki"]], ["speicherorte", ["speicherorte"]], ["pult", ["pult"]], ["automatik", ["automatik"]], ["fern", ["fern"]],
                 ["netzwerk", ["netzwerk"]], ["system", ["zustand", "updates", "sicherung", "protokoll"]]];
const SYMBOL = { allgemein: "mdi-tune", ha: "mdi-home-assistant", benachrichtigung: "mdi-bell-outline", zugang: "mdi-account-key-outline",
                 ki: "mdi-robot-outline", speicherorte: "mdi-folder-network-outline", pult: "mdi-bullhorn-outline",
                 automatik: "mdi-play-box-multiple-outline", fern: "mdi-earth", netzwerk: "mdi-wifi", system: "mdi-server" };
const kachelnDa = () => KACHELN.filter(([k]) => k !== "netzwerk" || KOMPAKT);   // seit 0.98: Netzwerk nur auf dem Kompakt-Image
const kachelName = (k) => k === "system" ? T.bereiche.system : T.reiter[k];
let aktiv = "uebersicht", timer = null;
const kachelVon = (k) => KACHELN.find(([, s]) => s.includes(k));
const bereichVon = (k) => kachelVon(k) ? BEREICHE.find(([b]) => b === "einstellungen")
  : BEREICHE.find(([, s]) => s.includes(UNTER[k] || k)) || (NEBEN.includes(k) ? ["", []] : BEREICHE[0]);
function reiterZeichnen() {
  const [bereich, unter] = bereichVon(aktiv);
  const nav = $("#reiter"), sub = $("#unter"), menue = $("#menue");
  nav.innerHTML = ""; sub.innerHTML = "";
  for (const [b, seiten] of BEREICHE) {
    const k = el(`<button class="${[b === bereich ? "an" : "", b === "einstellungen" ? "getrennt" : ""].join(" ").trim()}">${esc(T.bereiche[b])}</button>`);
    k.onclick = () => zeigeSeite(b === "einstellungen" ? "einstellungen" : b === bereich ? aktiv : merk[b] || seiten[0]);
    nav.appendChild(k);
  }
  const anker = { benachrichtigung: "#get-notified-when-something-breaks", medien: "#own-pictures-and-videos-instead-of-or-between-live-cams",
                  fernseher: "#show-something-different-at-night", gruppen: "#channel-groups-since-082", wiedergabe: "#playback-reports-since-084", pult: "#announcements-from-the-reception",
                  durchsage: "#announcements-from-the-reception", notfall: "#announcements-from-the-reception", galerie: "#show-a-folder-of-pictures-gallery-since-045",
                  speicherorte: "#pictures-and-files-from-a-nas-or-cloud-storage-locations-since-048",
                  streams: "#live-videos-overview-collection-automation-since-056",
                  automatik: "#live-videos-overview-collection-automation-since-056", kategorien: "#edit-topics-or-create-your-own-since-037",
                  quellen: "#data-sources-list-assistant-values-since-057",
                  layout: "#elements-bar-several-elements-at-once-shortcuts-and-notes-in-the-layout-editor-since-058" }[aktiv] || "";
  const doku = aktiv === "player" || aktiv === "einrichten" ? "PLAYER.md" + (E && E.sprache === "de" ? "#deutsch-raspberry-pi-als-player" : "")
    : aktiv === "fern" ? "REMOTE.md" : aktiv === "netzwerk" ? "install/RASPBERRY-PI.md" : "MANUAL.md" + anker;
  nav.appendChild(el(`<a class="hilfe" title="?" target="_blank" rel="noopener" href="https://github.com/thefrozn/signagecast/blob/main/docs/${doku}">?</a>`));
  // zweite Ebene: Unterseiten des Bereichs; in den Einstellungen der Weg zurück zu den Kacheln und die Reiter der Kachel
  const kachel = kachelVon(aktiv);
  const reiter = kachel ? kachel[1] : unter.length > 1 ? unter : [];
  sub.hidden = !reiter.length;
  if (kachel) {
    const z = el(`<button>${esc(T.ka.zurueck)}</button>`);
    z.onclick = () => zeigeSeite("einstellungen");
    sub.appendChild(z);
  }
  for (const s of reiter) {
    const k = el(`<button class="${s === (UNTER[aktiv] || aktiv) ? "an" : ""}">${esc(kachel && kachel[1].length === 1 ? kachelName(kachel[0]) : T.reiter[s])}</button>`);
    k.onclick = () => zeigeSeite(s);
    sub.appendChild(k);
  }
  const opt = (s, name) => `<option value="${s}">${esc(name || T.reiter[s])}</option>`;
  menue.innerHTML = BEREICHE.filter(([b]) => b !== "einstellungen").map(([b, seiten]) => seiten.length < 2 ? opt(seiten[0], T.bereiche[b])
    : `<optgroup label="${esc(T.bereiche[b])}">${seiten.map((s) => opt(s)).join("")}</optgroup>`).join("")
    + `<optgroup label="${esc(T.bereiche.einstellungen)}">${opt("einstellungen")}${kachelnDa().map(([k, seiten]) => seiten.length < 2 ? opt(seiten[0], kachelName(k))
      : seiten.map((s) => opt(s, kachelName(k) + " · " + T.reiter[s])).join("")).join("")}</optgroup>`
    + NEBEN.map((s) => opt(s)).join("");
  menue.value = UNTER[aktiv] || aktiv;
  menue.onchange = () => zeigeSeite(menue.value);
  const ds = $("#durchsageKnopf");                                     // Durchsage als Knopf im Kopf (seit 0.49)
  ds.textContent = "📢 " + T.reiter.durchsage;
  ds.classList.toggle("an", aktiv === "durchsage");
  ds.onclick = () => zeigeSeite("durchsage");
  ds.hidden = ROLLE === "lesen";                                       // seit 0.77: „Nur lesen“ löst nichts aus
  const nf = $("#notfallKnopf");                                       // Notfall als eigener Knopf (seit 0.65), rot solange er läuft
  nf.textContent = "⚠ " + T.reiter.notfall;
  nf.classList.toggle("an", aktiv === "notfall");
  nf.onclick = () => zeigeSeite("notfall");
  nf.hidden = ROLLE === "lesen";
}
// Notfall-Knopf: zeigt, ob gerade ein Notfall-Vollbild läuft (bei jedem Seitenwechsel und nach dem Auslösen/Beenden)
function notfallStand(jetzt) {
  const nf = $("#notfallKnopf");
  if (jetzt !== undefined) { nf.classList.toggle("aktiv", !!jetzt); return; }
  holen("/api/alarm").then((a) => nf.classList.toggle("aktiv", !!a.jetzt)).catch(() => {});
}
const merk = {};                                                       // zuletzt offene Unterseite je Bereich
// Seit 0.88: Adresse direkt auf ein Ding – #<seite>/<kennung> (z. B. #fernseher/tv, #quellen/abfuhr). Die Seite öffnet dann
// dessen Detailseite; so lädt sie auch das Seitenpanel (UI-Regel Punkt 21). SPRUNG merkt sich die Kennung für Seiten,
// die ihre Details erst nach dem Zeichnen der Liste öffnen (Datenquellen, Themen, Dateien, Radiosender).
let SPRUNG = null;
function zeigeSeite(k) {
  let ding = null;
  if (typeof k === "string" && k.includes("/")) [k, ding] = [k.slice(0, k.indexOf("/")), decodeURIComponent(k.slice(k.indexOf("/") + 1))];
  k = ALT[k] || k;
  if (!SEITEN[k]) k = "uebersicht";
  seitenfeldZu();                                                      // seit 0.56: Details rechts gehören zur Seite
  // Auch derselbe Reiter zeichnet neu (z. B. „Kanäle“ zurück zur Liste) – ungespeicherte Eingaben gingen dabei verloren
  if (ungespeichert() && !confirm(T.ungespeichertFrage)) { history.replaceState(null, "", "#" + aktiv); reiterZeichnen(); return; }
  if (k === "fernseher") kanalOffen = null;                            // seit 0.50: „Kanäle“ zeigt immer die Liste
  if (k === "player") geraetOffen = null;                              // seit 0.66 ebenso „Geräte“
  if (k === "galerie") GAL_ORDNER = null;                              // … und „Galerien“
  if (k === "einspieler") EP_OFFEN = null;
  if (k === "gruppen") GR_OFFEN = null;                                // seit 0.82: Kanäle › Gruppen zeigt die Liste
  SPRUNG = null;
  if (ding) {                                                          // seit 0.88: direkt die Detailseite eines Dings
    if (k === "fernseher") { kanalOffen = ding; kanalTeil = "uebersicht"; }
    else if (k === "player") { geraetOffen = ding; geraetTeil = "uebersicht"; }
    else if (k === "gruppen") { GR_OFFEN = ding; GR_TEIL = "uebersicht"; }
    else if (k === "galerie") { GAL_ORDNER = ding; GAL_TEIL = "uebersicht"; }
    else if (k === "einspieler") { EP_OFFEN = ding; EP_TEIL = "uebersicht"; }
    else if (k === "layout") { if (!LAYOUT_GEAENDERT()) LS = null; LAYOUT_ZIEL = ding; }   // ungespeichertes Layout bleibt
    else SPRUNG = ding;                                                 // quellen, kategorien, medien, radio, speicherorte
  }
  aktiv = k;
  merk[bereichVon(k)[0]] = k;
  const adresse = ding ? `${k}/${encodeURIComponent(ding)}` : k;
  if (location.hash !== "#" + adresse) history.replaceState(null, "", "#" + adresse);
  clearInterval(timer); timer = null;
  reiterZeichnen(); notfallStand();
  const inhalt = $("#inhalt");
  inhalt.innerHTML = `<p class="leise">${esc(T.laedt)}</p>`;
  // seit 0.88: erst die Probleme der Dinge (Warnsymbole an Verweisen), dann die Seite
  problemeLaden().then(() => SEITEN[k](inhalt)).catch((e) => { inhalt.innerHTML = `<div class="karte schlecht">${esc(e.message || e)}</div>`; });
  try { localStorage.setItem("signagecast-reiter", k); } catch (_) { /* egal */ }
}
function hinweiseZeichnen() {
  const h = $("#hinweise");
  h.innerHTML = "";
  if (KOMPAKT) uhrHinweis(h);
  let weg = false;
  try { weg = localStorage.getItem("signagecast-pw-hinweis") === "weg"; } catch (_) { /* egal */ }
  if (EIGEN) {                          // Container: nur solange das Startpasswort aus dem Protokoll gilt
    fetch("/verwaltung/info", { credentials: "same-origin" }).then((r) => r.json()).then((i) => {
      if (i.startpasswort) h.appendChild(el(`<div class="hinweis">${esc(T.passwortHinweisContainer)}</div>`));
      if (ROLLE !== "verwalten") h.appendChild(el(`<div class="hinweis">${esc(T.zg.eigeneRolle(i.benutzer || "", T.zg.rollen[ROLLE] || ROLLE))} – ${esc(T.zg.rollenText[ROLLE] || "")}${KANAELE.length ? " – " + esc(T.zg.nurKanaele(kanalNamen(KANAELE.filter((x) => x !== "-")) || T.gr.keinKanal)) : ""}</div>`));
    }).catch(() => {});
    return;
  }
  if (weg) return;
  const n = el(`<div class="hinweis"><button class="knopf">${esc(T.ausblenden)}</button>${esc(T.passwortHinweis)}</div>`);
  n.querySelector("button").onclick = () => { try { localStorage.setItem("signagecast-pw-hinweis", "weg"); } catch (_) { /* egal */ } n.remove(); };
  h.appendChild(n);
}

// Seit 0.98 (Inselbetrieb): Uhrzeit unbekannt – ruhiger Hinweis; weicht sie um mehr als 2 min vom Browser ab – Knopf
async function uhrHinweis(h) {
  let n;
  try { n = await holen("/api/kompakt/netzwerk"); } catch (_) { return; }
  if (n.modus !== "insel") return;
  if (n.uhr.unbekannt) return h.appendChild(el(`<div class="hinweis">${esc(T.nw.uhrUnbekannt)}</div>`));
  if (!EIGEN || ROLLE === "lesen" || Math.abs(Date.now() / 1000 - n.uhr.jetzt) <= 120) return;
  const x = el(`<div class="hinweis"><button class="knopf">${esc(T.nw.uhrKnopf)}</button>${esc(T.nw.uhrAbweichung(uhrzeit(n.uhr.jetzt), uhrzeit(Date.now() / 1000)))}</div>`);
  x.querySelector("button").onclick = (e) => aktion(e.target, async () => {
    const r = await (await fetch("/verwaltung/uhr", { method: "POST", credentials: "same-origin", headers: KOPF,
      body: JSON.stringify({ uhr: Date.now(), zone: Intl.DateTimeFormat().resolvedOptions().timeZone || "" }) })).json();
    if (!r.ok) throw new Error(r.fehler || T.nw.uhrFehler);
    x.remove();
  }, T.nw.uhrGestellt);
  h.appendChild(x);
}

// seit 0.70.1: Nach einem Update läuft eine offene Verwaltung sonst mit dem alten Programmcode weiter (Cockpit hält die
// Dateien im Browser-Cache). Alle 2 min die Version des Dienstes prüfen; ändert sie sich, Hinweis mit „Neu laden“ – kein
// automatisches Neuladen, damit Eingaben nicht verloren gehen. Der Knopf holt die Dateien am Cache vorbei und lädt neu.
let VERSION_START = null;
function versionPruefen() {
  holen("/api/status").then((s) => {
    if (!s || !s.version) return;
    if (!VERSION_START) { VERSION_START = s.version; return; }
    if (s.version === VERSION_START || $("#versionHinweis")) return;
    const n = el(`<div class="hinweis" id="versionHinweis"><button class="knopf haupt">${esc(T.neuLaden)}</button>${esc(T.versionAktualisiert(s.version))}</div>`);
    n.querySelector("button").onclick = async (e) => {
      e.target.disabled = true;
      // alle eigenen Dateien der Seite (Audit B9: eine feste Liste vergaß Texte und spätere Teile), nicht Cockpits
      const dateien = [...document.scripts, ...document.querySelectorAll('link[rel="stylesheet"]')]
        .map((x) => x.getAttribute("src") || x.getAttribute("href")).filter((u) => u && !u.startsWith("../"));
      await Promise.allSettled([...dateien, "index.html"].map((f) => fetch(f, { cache: "reload", credentials: "same-origin" })));
      location.reload();
    };
    $("#hinweise").prepend(n);
  }).catch(() => {});
}

async function einstellungenLaden() {
  const d = await holen("/api/einstellungen");
  E = d.einstellungen; KAT_STANDARD = d.kategorien_standard || []; KAT_GRENZEN = [d.kategorien_max || 40, d.kategorien_begriffe_max || 6]; STUFEN = d.stufen;
  if (!E.sprache) {                         // Neuinstallation: Sprache aus dem Browser übernehmen und merken
    E.sprache = (cockpit.language || navigator.language || "en").startsWith("de") ? "de" : "en";
    try { await senden("/api/einstellungen", { sprache: E.sprache }); } catch (_) { /* nächstes Mal */ }
  } BAUSTEINE = d.bausteine || {}; SCHRIFTEN = d.schriften || SCHRIFTEN;
  T = TEXTE[E.sprache] || TEXTE.de;
  try { KOMPAKT = !!(await holen("/api/kompakt")).kompakt; } catch (_) { KOMPAKT = false; }   // seit 0.86
}
// Rechtshinweise (seit 0.61): YouTube nur privat, Musik öffentlich lizenzpflichtig. Wegklickbar für alle Geräte
// (hinweise_aus beim Dienst), unter Anzeige wieder einblendbar.
function rechtHinweis(key, text) {
  if ((E.hinweise_aus || []).includes(key)) return "";
  const W = TEXTE[E.sprache] || TEXTE.de;
  return `<p class="leise recht" data-recht="${key}">⚖ ${esc(text)} <button type="button" class="knopf klein" data-recht-weg="${key}"
    title="${esc(W.hinweisWegTitel)}">${esc(W.hinweisWeg)}</button></p>`;
}
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest && ev.target.closest("[data-recht-weg]");
  if (!b) return;
  const key = b.dataset.rechtWeg;
  b.disabled = true;
  try { E = (await senden("/api/einstellungen", { hinweise_aus: [...new Set([...(E.hinweise_aus || []), key])] })).einstellungen; }
  catch (f) { b.disabled = false; melden(f.message, true); return; }
  document.querySelectorAll(`[data-recht="${key}"]`).forEach((p) => p.remove());
});
async function speichernE(teil, knopf) {
  if (!("layouts" in teil)) LS = null;      // Layout-Editor beim nächsten Öffnen frisch laden
  return aktion(knopf, async () => { const d = await senden("/api/einstellungen", teil); E = d.einstellungen; });
}
async function entitaeten() {
  if (ENTITAETEN) return ENTITAETEN;
  try { const d = await holen("/api/ha/entitaeten"); ENTITAETEN = d.ok ? d.entitaeten : []; } catch (_) { ENTITAETEN = []; }
  return ENTITAETEN;
}

// ---------- Downloads ----------
// Echter Download vom Datendienst: in Cockpit als „externer Kanal“ (https, der Browser speichert direkt, nichts im Speicher),
// im Docker-Betrieb über /laden/… der eigenen Verwaltung. Keine im Browser erzeugten Dateien (blob:) – die lädt Safari in
// der Cockpit-Verwaltung nicht herunter (seit 0.40.1 für alle Downloads).
const LADEN = { "/api/player/image": "/laden/player-image", "/api/ki/datei": "/laden/ki-datei", "/api/sicherung/datei": "/laden/sicherung",
                "/api/ablage": "/laden/ablage" };
function herunterladen(pfad, abfrage, datei, typ) {
  const q = new URLSearchParams(abfrage).toString();
  let url;
  if (EIGEN) url = LADEN[pfad] + "?" + q;
  else {
    const opt = { payload: "http-stream2", address: "127.0.0.1", port: 8080, method: "GET", path: pfad + "?" + q,
                  headers: { "X-SignageCast": "1" }, binary: "raw",
                  external: { "content-disposition": `attachment; filename="${datei}"`, "content-type": typ } };
    url = "/cockpit/channel/" + cockpit.transport.csrf_token + "?" + window.btoa(JSON.stringify(opt));
  }
  const a = document.createElement("a");
  a.href = url; a.download = datei; document.body.appendChild(a); a.click(); a.remove();
}

// Im Browser erzeugte Datei (Layout-Export, KI-Anleitung): kurz beim Datendienst ablegen, dann echt herunterladen.
async function ablageLaden(datei, typ, text) {
  const r = await senden("/api/ablage", { name: datei, typ, inhalt: text });
  herunterladen("/api/ablage", { id: r.id }, datei, typ);
}


// ---------- Rechte je Kanal (seit 0.78) ----------
// Ein Zugang mit „Inhalte“ kann auf Kanäle beschränkt sein (KANAELE, leer = alle). Geprüft wird in der Verwaltung (19090,
// rollen.py); hier nur, damit Fremdes als „Nur ansehen“ erscheint statt erst beim Speichern abgelehnt zu werden.
const eigenerKanal = (id) => !KANAELE.length || KANAELE.includes(id);
const kanalNamen = (ids) => ids.map((id) => (E.fernseher.find((t) => t.id === id) || {}).name || id).join(", ");
const layoutGesperrt = (lid) => KANAELE.length > 0 && E.fernseher.some((t) => !eigenerKanal(t.id) && (t.layout === lid
  || (t.zeitplan || []).some((z) => z.layout === lid) || ((t.karussell || {}).layouts || []).includes(lid)));
const einspielerGesperrt = (x) => KANAELE.length > 0 && !((x.fernseher || []).length && x.fernseher.every(eigenerKanal));
const nurAnsehen = (text) => `<p class="warn">🔒 ${esc(text)}</p>`;

// ---------- Seitenpanel (seit 0.88, UI-Regel Punkt 21) ----------
// Ein Verweis auf ein anderes Ding öffnet dieses als Panel über der Seite („Side Peek“). Das Panel lädt DIESELBE Verwaltung
// in einem Rahmen derselben Adresse (#<seite>/<kennung>, ?panel=1 blendet nur Kopf und Menü aus) – die normale Detailseite
// mit allen Rechten der Rolle, keine zweite Fassung. Die Seite darunter bleibt unberührt (eigener Zustand im Rahmen):
// Schließen führt genau dorthin zurück, ungespeicherte Änderungen bleiben. Sind im Panel Änderungen offen, fragt Schließen.
// Ein Verweis im Panel öffnet sein Ziel im selben Panel.
const IM_PANEL = new URLSearchParams(location.search).has("panel");
if (IM_PANEL) document.documentElement.classList.add("im-panel");
// für die Seite darüber (gleiche Adresse): Sind im Panel Änderungen offen?
window.SC_PANEL = { ungespeichert: () => ungespeichert() || LAYOUT_GEAENDERT() };
let PANEL = null;
function seitenpanel(adresse, titel) {
  if (IM_PANEL) { location.hash = "#" + adresse; return; }
  if (PANEL && !seitenpanelZu()) return;
  const P = T.panel;
  const schleier = el('<div class="sp-schleier"></div>');
  const p = el(`<div class="seitenpanel" role="dialog" aria-modal="true" aria-label="${esc(titel || P.titel)}">
      <div class="sp-kopf"><h2>${esc(titel || P.titel)}</h2><span class="flex1"></span>
        <a class="knopf" id="spGanz" href="#${esc(adresse)}" title="${esc(P.ganzText)}">${esc(P.ganz)}</a>
        <button class="knopf" id="spZu" type="button" aria-label="${esc(P.zu)}">✕</button></div>
      <iframe class="sp-rahmen" title="${esc(titel || P.titel)}"></iframe></div>`);
  p.querySelector("iframe").src = location.pathname + "?panel=1#" + adresse;
  document.body.append(schleier, p);
  PANEL = { p, schleier };
  schleier.onclick = () => seitenpanelZu();
  p.querySelector("#spZu").onclick = () => seitenpanelZu();
  p.querySelector("#spGanz").onclick = (ev) => { ev.preventDefault(); if (seitenpanelZu()) zeigeSeite(adresse); };
  p.querySelector("#spZu").focus();
}
function panelUngespeichert() {
  try { const w = PANEL && PANEL.p.querySelector("iframe").contentWindow; return !!(w && w.SC_PANEL && w.SC_PANEL.ungespeichert()); }
  catch (_) { return false; }
}
function seitenpanelZu() {
  if (!PANEL) return true;
  if (panelUngespeichert() && !confirm(T.ungespeichertFrage)) return false;
  PANEL.p.remove(); PANEL.schleier.remove(); PANEL = null;
  seiteAuffrischen();
  return true;
}
// Nach dem Panel: Was dort geändert wurde, auf der Seite zeigen – aber nie über ungespeicherte Eingaben hinweg (dann
// bleibt die Seite, wie sie ist; der Layout-Editor behält seine Arbeitskopie ohnehin).
async function seiteAuffrischen() {
  if (ungespeichert() || LAYOUT_GEAENDERT()) return;
  try { await einstellungenLaden(); } catch (_) { return; }
  const inhalt = $("#inhalt");
  if (SEITEN[aktiv]) SEITEN[aktiv](inhalt).catch(() => {});
}
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && PANEL) seitenpanelZu(); });
// Jeder Verweis: data-panel="<seite>/<kennung>" (Titel aus data-titel oder dem Text). Klick mit Strg/Cmd öffnet normal.
document.addEventListener("click", (ev) => {
  const a = ev.target.closest && ev.target.closest("[data-panel]");
  if (!a || ev.ctrlKey || ev.metaKey) return;
  ev.preventDefault(); ev.stopPropagation();
  seitenpanel(a.dataset.panel, a.dataset.titel || a.textContent.trim());
}, true);
// Auswahlfeld mit Verweis: Knopf „Öffnen“ neben einem <select name="feld"> – öffnet das gerade gewählte Ding im Panel,
// dazu das Warnsymbol des gewählten Dings (art: Schlüssel-Präfix in /api/probleme, z. B. "galerie")
function oeffnenKnopf(seite, feld, art, wert) {
  return ` <button type="button" class="knopf klein" data-panel-seite="${esc(seite)}" data-panel-feld="${esc(feld)}">${esc(T.panel.oeffnen)}</button>`
    + (art ? `<span data-warn-art="${esc(art)}" data-warn-feld="${esc(feld)}">${warnsymbol(dingProblem(art, wert))}</span>` : "");
}
document.addEventListener("click", (ev) => {
  const b = ev.target.closest && ev.target.closest("[data-panel-seite]");
  if (!b) return;
  const f = (b.closest(".zeile") || b.parentElement).querySelector(`[name="${CSS.escape(b.dataset.panelFeld)}"]`);
  if (!f || !f.value) { melden(T.panel.nichtsGewaehlt, true); return; }
  const titel = f.selectedOptions && f.selectedOptions[0] ? f.selectedOptions[0].textContent.trim() : f.value;
  seitenpanel(`${b.dataset.panelSeite}/${encodeURIComponent(f.value)}`, titel);
});
document.addEventListener("change", (ev) => {                       // Warnsymbol folgt der Auswahl
  const z = ev.target.closest && ev.target.closest(".zeile");
  const w = z && ev.target.name && z.querySelector(`[data-warn-feld="${CSS.escape(ev.target.name)}"]`);
  if (w) w.innerHTML = warnsymbol(dingProblem(w.dataset.warnArt, ev.target.value));
});
// Verweis-Bausteine: Name als Link ins Panel, bei einem Problem ein Warnsymbol, das direkt zur Ursache führt
function verweis(adresse, name, problem) {
  return `<a class="verweis" href="#${esc(adresse)}" data-panel="${esc(adresse)}">${esc(name)}</a>` + warnsymbol(problem);
}
function warnsymbol(problem) {
  if (!problem) return "";
  const text = meldungText(problem.fehler_m, problem.text);
  return ` <button type="button" class="verweis-warn" data-panel="${esc(problem.ursache)}" data-titel="${esc(T.panel.ursache)}"
    title="${esc(text)}" aria-label="${esc(text)}">⚠</button>`;
}
// Direkte Adresse auf ein Ding in einer Liste: nach dem Zeichnen die Zeile mit der gemerkten Kennung öffnen
function sprungOeffnen(liste, wahl = (id) => `[data-id="${CSS.escape(id)}"]`, oeffnen = (z) => z.click()) {
  if (!SPRUNG || !liste) return;
  const z = liste.querySelector(wahl(SPRUNG));
  SPRUNG = null;
  if (z) { oeffnen(z); z.scrollIntoView({ block: "center" }); }
}
// Probleme der Dinge (seit 0.88, /api/probleme): {"quelle:<id>": {"text", "ursache"}, …} – für Warnsymbole an Verweisen
let DING_PROBLEME = {};
async function problemeLaden() {
  try { DING_PROBLEME = (await holen("/api/probleme")).probleme || {}; } catch (_) { DING_PROBLEME = {}; }
  return DING_PROBLEME;
}
const dingProblem = (art, id) => DING_PROBLEME[`${art}:${id}`] || null;
