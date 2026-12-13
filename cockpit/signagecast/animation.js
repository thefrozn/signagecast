// SignageCast – Reiter „Animation“ in den Eigenschaften eines Bausteins (seit 0.90), nach dem Vorbild von PowerPoint:
// Erscheinen, Verschwinden, Betonung – je mit Dauer und Verzögerung. Erst die 8 gängigsten Effekte als Kacheln (darüber
// „Zuletzt verwendet“), „Alle anzeigen“ zeigt die ganze Liste nach Art gegliedert mit Suche. „Erweitert“: Easing und
// Wiederholung. Beim Überfahren (oder Fokus) spielt die Kachel den Effekt an einem kleinen Muster ab. Die Effekte und ihre
// Keyframes kommen vom Dienst (/api/layouts/animationen, app/animationen.py); gespeichert werden Keyframes plus Parameter.
"use strict";
const ANIM_TEXTE = {
  de: {
    arten: { erscheinen: "Erscheinen", verschwinden: "Verschwinden", betonung: "Betonung" },
    hilfe: { erscheinen: "Läuft, wenn der Baustein sichtbar wird – beim Start des Layouts oder wenn Bedingung oder Zeitraum zutreffen.",
             verschwinden: "Läuft, bevor der Baustein ausgeblendet wird (Bedingung, Zeitraum, keine Daten). Beim Wechsel des Layouts wird sofort umgeschaltet.",
             betonung: "Läuft nach dem Erscheinen – einmal, mehrmals oder endlos." },
    kein: "Kein Effekt – eine Kachel wählen.", effekt: "Effekt", entfernen: "Entfernen", abspielen: "Abspielen",
    abspielenTitel: "Spielt Erscheinen, Betonung und Verschwinden auf der Leinwand ab",
    dauer: "Dauer (s)", verzoegerung: "Verzögerung (s)", zuletzt: "Zuletzt verwendet", gaengig: "Gängige Effekte",
    alle: "Alle anzeigen", weniger: "Weniger anzeigen", suche: "Effekt suchen …", nichts: "Kein Effekt gefunden.",
    erweitert: "Erweitert", easing: "Verlauf (Easing)", wiederholung: "Wiederholung",
    wdh: { aus: "aus", anzahl: "Anzahl", endlos: "endlos" }, mal: "mal", eigen: "eigener",
    easings: { linear: "gleichmäßig", ease: "sanft", "ease-in": "langsam beginnen", "ease-out": "langsam enden", "ease-in-out": "langsam beginnen und enden" },
    aufwendig: "aufwendig", aufwendigTitel: "Nutzt Unschärfe, Ausschnitt, Maske, Teilchen oder 3D – braucht mehr Rechenleistung als einfache Bewegung",
    hinweis: { pi3_ruckelt: "Kann auf Pi 3 ruckeln", pi4_ruckelt: "Kann auf Pi 4 ruckeln", stream_last: "Im Stream-Modus erhöhte Serverlast" },
    laden: "Effekte werden geladen …", fehler: "Effekte nicht ladbar", gruppen: { magisch: "Magisch" },
    endlosLast: "Im Stream-Modus dauerhaft erhöhte Serverlast (etwa ein halber Kern je Kanal).",
  },
  en: {
    arten: { erscheinen: "Entrance", verschwinden: "Exit", betonung: "Emphasis" },
    hilfe: { erscheinen: "Plays when the element appears – at the start of the layout or when its condition or period applies.",
             verschwinden: "Plays before the element is hidden (condition, period, no data). A layout change switches at once.",
             betonung: "Plays after the entrance – once, several times or endlessly." },
    kein: "No effect – pick a tile.", effekt: "Effect", entfernen: "Remove", abspielen: "Play",
    abspielenTitel: "Plays entrance, emphasis and exit on the canvas",
    dauer: "Duration (s)", verzoegerung: "Delay (s)", zuletzt: "Recently used", gaengig: "Common effects",
    alle: "Show all", weniger: "Show fewer", suche: "Search effect …", nichts: "No effect found.",
    erweitert: "Advanced", easing: "Easing", wiederholung: "Repeat",
    wdh: { aus: "off", anzahl: "count", endlos: "endless" }, mal: "times", eigen: "custom",
    easings: { linear: "linear", ease: "smooth", "ease-in": "slow start", "ease-out": "slow end", "ease-in-out": "slow start and end" },
    aufwendig: "demanding", aufwendigTitel: "Uses blur, clipping, a mask, particles or 3D – needs more computing power than simple movement",
    hinweis: { pi3_ruckelt: "May stutter on Pi 3", pi4_ruckelt: "May stutter on Pi 4", stream_last: "Higher server load in stream mode" },
    laden: "Loading effects …", fehler: "Effects could not be loaded", gruppen: { magisch: "Magical" },
    endlosLast: "In stream mode permanently higher server load (about half a core per channel).",
  },
};
const ANIM_ARTEN = ["erscheinen", "verschwinden", "betonung"];
let ANIM_DATEN = null, ANIM_ART = "erscheinen", ANIM_ALLE = false, ANIM_SUCHE = "";
const ANIM_ZULETZT_SCHLUESSEL = "signagecast-anim-zuletzt";

function animZuletzt() {
  try { const l = JSON.parse(localStorage.getItem(ANIM_ZULETZT_SCHLUESSEL) || "[]"); return Array.isArray(l) ? l : []; } catch (_) { return []; }
}
function animZuletztMerken(id) {
  try { localStorage.setItem(ANIM_ZULETZT_SCHLUESSEL, JSON.stringify([id, ...animZuletzt().filter((x) => x !== id)].slice(0, 24))); } catch (_) { /* egal */ }
}
function animEffekte() {
  if (!ANIM_DATEN) ANIM_DATEN = holen("/api/layouts/animationen").catch((f) => { ANIM_DATEN = null; throw f; });
  return ANIM_DATEN;
}
function animOptionen(a, extra) {
  return Object.assign({ duration: a.dauer_ms, delay: a.verzoegerung_ms || 0, easing: a.easing || "ease",
                         iterations: a.wiederholung === 0 ? Infinity : Math.max(1, a.wiederholung || 1) }, extra || {});
}

// Reiter zeichnen. ziel: Element im Reiter, e: Baustein, h: { aendern(fn) – merken, fn ausführen, Leinwand neu; leinwand() – DOM-Element auf der Leinwand }
function animationReiter(ziel, e, h) {
  const A = ANIM_TEXTE[E && E.sprache === "en" ? "en" : "de"];
  ziel.innerHTML = `<p class="leise">${esc(A.laden)}</p>`;
  animEffekte().then((d) => animZeichnen(ziel, e, h, A, d)).catch(() => { ziel.innerHTML = `<p class="warn">⚠ ${esc(A.fehler)}</p>`; });
}

function animZeichnen(ziel, e, h, A, d) {
  const en = E && E.sprache === "en";
  const name = (x) => (en ? x.name_en : x.name);
  const nachId = Object.fromEntries(d.effekte.map((x) => [x.id, x]));
  const liste = () => e.animationen || [];
  const akt = () => liste().find((x) => x.typ === ANIM_ART);
  const kachel = (x) => {
    const gewaehlt = (akt() || {}).effekt === x.id;
    const hinweise = (x.hinweise || []).map((w) => `<span class="anim-hinweis">⚠ ${esc(A.hinweis[w.code] || w.code)}</span>`).join("");
    return `<button type="button" class="anim-kachel${gewaehlt ? " an" : ""}" data-effekt="${esc(x.id)}" aria-pressed="${gewaehlt}">
      <span class="anim-buehne"><span class="anim-muster"></span></span><span class="anim-name">${esc(name(x))}</span>
      ${x.aufwendig ? `<span class="anim-aufwendig" title="${esc(A.aufwendigTitel)}">${esc(A.aufwendig)}</span>` : ""}${hinweise}</button>`;
  };
  const raster = (xs) => `<div class="anim-raster">${xs.map(kachel).join("")}</div>`;
  const a = akt();
  const wdhArt = !a ? "aus" : a.wiederholung === 0 ? "endlos" : a.wiederholung > 1 ? "anzahl" : "aus";
  const zuletzt = animZuletzt().map((id) => nachId[id]).filter((x) => x && x.typ === ANIM_ART).slice(0, 4);
  const standard = d.standard[ANIM_ART].map((id) => nachId[id]).filter(Boolean);
  // seit 0.91: Effektgruppen (z. B. „Magisch“) – in der ersten Ansicht unter den gängigen, in „Alle anzeigen“ je Art am Ende
  const gruppen = [...new Set(d.effekte.map((x) => x.gruppe).filter(Boolean))];
  const gruppenRaster = (xs, kopf) => gruppen.map((k) => { const ys = xs.filter((x) => x.gruppe === k);
    return ys.length ? `<${kopf}>${esc(A.gruppen[k] || k)}</${kopf}>${raster(ys)}` : ""; }).join("");
  const s = ANIM_SUCHE.trim().toLowerCase();
  const passt = (x) => !s || name(x).toLowerCase().includes(s) || x.id.includes(s) || x.name.toLowerCase().includes(s);
  const easingWahl = [...(d.easings || [])];
  if (a && a.easing && !easingWahl.includes(a.easing)) easingWahl.push(a.easing);

  ziel.innerHTML = `<div class="anim-arten" role="tablist">${ANIM_ARTEN.map((t) => `<button type="button" role="tab" class="reiter-knopf ${t === ANIM_ART ? "an" : ""}"
      data-art="${t}" aria-selected="${t === ANIM_ART}">${esc(A.arten[t])}${liste().some((x) => x.typ === t) ? ' <span class="punkt">●</span>' : ""}</button>`).join("")}</div>
    <p class="leise">${esc(A.hilfe[ANIM_ART])}</p>
    ${a ? `<div class="zeile"><label>${esc(A.effekt)}</label><b>${esc(nachId[a.effekt] ? name(nachId[a.effekt]) : A.eigen)}</b>
        <button type="button" class="knopf klein" name="animSpielen" title="${esc(A.abspielenTitel)}"><i class="mdi mdi-play"></i> ${esc(A.abspielen)}</button>
        <button type="button" class="knopf klein gefahr" name="animWeg">${esc(A.entfernen)}</button></div>
      <div class="zeile"><label>${esc(A.dauer)}</label><input type="number" name="animDauer" min="${d.grenzen.dauer_ms[0] / 1000}" max="${d.grenzen.dauer_ms[1] / 1000}" step="0.1" value="${a.dauer_ms / 1000}" class="b70"></div>
      <div class="zeile"><label>${esc(A.verzoegerung)}</label><input type="number" name="animVerz" min="0" max="${d.grenzen.verzoegerung_ms[1] / 1000}" step="0.1" value="${(a.verzoegerung_ms || 0) / 1000}" class="b70"></div>
      <details class="anim-erweitert"><summary>${esc(A.erweitert)}</summary>
        <div class="zeile"><label>${esc(A.easing)}</label><select name="animEasing">${easingWahl.map((x) => `<option value="${esc(x)}" ${x === a.easing ? "selected" : ""}>${esc(A.easings[x] || x)}</option>`).join("")}</select></div>
        <div class="zeile"><label>${esc(A.wiederholung)}</label><select name="animWdh">${["aus", "anzahl", ...(ANIM_ART === "betonung" ? ["endlos"] : [])].map((x) =>
          `<option value="${x}" ${x === wdhArt ? "selected" : ""}>${esc(A.wdh[x])}</option>`).join("")}</select>
          <input type="number" name="animAnzahl" min="2" max="${d.grenzen.wiederholung[1]}" step="1" value="${a.wiederholung > 1 ? a.wiederholung : 2}" class="b70" ${wdhArt === "anzahl" ? "" : "hidden"}>
          <span class="leise" ${wdhArt === "anzahl" ? "" : "hidden"}>${esc(A.mal)}</span></div>
        ${wdhArt === "endlos" ? `<p class="anim-hinweis" data-endlos>⚠ ${esc(A.endlosLast)}</p>` : ""}
      </details>` : `<p class="leise">${esc(A.kein)}</p>`}
    ${ANIM_ALLE ? `<input type="search" name="animSuche" class="voll" placeholder="${esc(A.suche)}" aria-label="${esc(A.suche)}" value="${esc(ANIM_SUCHE)}">
      ${ANIM_ARTEN.map((t) => { const xs = d.effekte.filter((x) => x.typ === t && passt(x));
        return xs.length ? `<h3>${esc(A.arten[t])} <span class="leise">(${xs.length})</span></h3>${raster(xs.filter((x) => !x.gruppe))}${gruppenRaster(xs, "h4")}` : ""; }).join("")
        || `<p class="leise">${esc(A.nichts)}</p>`}`
      : `${zuletzt.length ? `<h3>${esc(A.zuletzt)}</h3>${raster(zuletzt)}` : ""}<h3>${esc(A.gaengig)}</h3>${raster(standard)}${gruppenRaster(d.effekte.filter((x) => x.typ === ANIM_ART), "h3")}`}
    <div class="zeile"><button type="button" class="knopf" name="animAlle">${esc(ANIM_ALLE ? A.weniger : A.alle)}</button></div>`;

  const neu = () => animZeichnen(ziel, e, h, A, d);
  const setzen = (aend) => h.aendern(() => {
    const l = liste().filter((x) => x.typ !== ANIM_ART), x = aend(akt() ? { ...akt() } : null);
    if (x) l.push(x);
    l.sort((p, q) => ANIM_ARTEN.indexOf(p.typ) - ANIM_ARTEN.indexOf(q.typ));
    if (l.length) e.animationen = l; else delete e.animationen;
  });
  ziel.querySelectorAll("[data-art]").forEach((k) => { k.onclick = () => { ANIM_ART = k.dataset.art; neu(); }; });
  ziel.querySelectorAll(".anim-kachel").forEach((k) => {
    const x = nachId[k.dataset.effekt], muster = k.querySelector(".anim-muster");
    let probe = null;
    const an = () => { if (!probe && muster.animate) try { probe = muster.animate(x.keyframes, animOptionen({ dauer_ms: x.dauer_ms, easing: x.easing }, { iterations: Infinity, endDelay: 0 })); animTeilchen(muster, probe, x.partikel, x.id); } catch (_) { /* egal */ } };
    const aus = () => { if (probe) { probe.cancel(); probe = null; } };
    k.onmouseenter = an; k.onfocus = an; k.onmouseleave = aus; k.onblur = aus;
    k.onclick = () => {
      aus();
      ANIM_ART = x.typ;                         // aus „Alle anzeigen“ auch eine andere Art
      animZuletztMerken(x.id);
      setzen((alt) => ({ typ: x.typ, effekt: x.id, keyframes: JSON.parse(JSON.stringify(x.keyframes)), dauer_ms: alt && alt.effekt === x.id ? alt.dauer_ms : x.dauer_ms,
                         verzoegerung_ms: alt ? alt.verzoegerung_ms : 0, easing: x.easing,
                         wiederholung: alt ? (alt.wiederholung === 0 && x.typ !== "betonung" ? 1 : alt.wiederholung) : 1,
                         ...(x.partikel ? { partikel: { ...x.partikel } } : {}) }));
      neu();
      animAbspielen(h.leinwand(), e, x.typ);
    };
  });
  const sek = (inp, lo, hi) => Math.round(Math.min(hi, Math.max(lo, (Number(inp.value) || 0) * 1000)));
  const f = (n) => ziel.querySelector(`[name=${n}]`);
  if (f("animWeg")) f("animWeg").onclick = () => { setzen(() => null); neu(); };
  if (f("animSpielen")) f("animSpielen").onclick = () => animAbspielen(h.leinwand(), e);
  if (f("animDauer")) f("animDauer").onchange = () => setzen((x) => Object.assign(x, { dauer_ms: sek(f("animDauer"), ...d.grenzen.dauer_ms) }));
  if (f("animVerz")) f("animVerz").onchange = () => setzen((x) => Object.assign(x, { verzoegerung_ms: sek(f("animVerz"), ...d.grenzen.verzoegerung_ms) }));
  if (f("animEasing")) f("animEasing").onchange = () => setzen((x) => Object.assign(x, { easing: f("animEasing").value }));
  const wdh = () => setzen((x) => Object.assign(x, { wiederholung: f("animWdh").value === "endlos" ? 0 : f("animWdh").value === "anzahl"
    ? Math.min(d.grenzen.wiederholung[1], Math.max(2, Math.round(Number(f("animAnzahl").value) || 2))) : 1 }));
  if (f("animWdh")) { f("animWdh").onchange = () => { wdh(); neu(); }; f("animAnzahl").onchange = wdh; }
  if (f("animAlle")) f("animAlle").onclick = () => { ANIM_ALLE = !ANIM_ALLE; neu(); };
  const su = f("animSuche");
  if (su) su.oninput = () => { ANIM_SUCHE = su.value; neu(); const n = f("animSuche"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); };
  const det = ziel.querySelector(".anim-erweitert");
  if (det) { det.open = !!animZeichnen.erweitert; det.ontoggle = () => { animZeichnen.erweitert = det.open; }; }
}

// Vorschau auf der Leinwand des Designers: nur eine Art oder die ganze Folge Erscheinen → Betonung (höchstens 3-mal) → Verschwinden
function animAbspielen(d, e, nur) {
  if (!d || !d.animate) return;
  d.getAnimations().forEach((x) => x.cancel());
  const folge = (nur ? [nur] : ANIM_ARTEN).map((t) => (e.animationen || []).find((x) => x.typ === t)).filter(Boolean);
  const naechste = (i) => {
    if (i >= folge.length) return;
    const a = folge[i];
    try {
      const l = d.animate(a.keyframes, animOptionen(a, { iterations: a.wiederholung === 0 ? 3 : Math.min(3, Math.max(1, a.wiederholung || 1)),
                                                         fill: a.typ === "erscheinen" ? "backwards" : "none" }));
      animTeilchen(d, l, a.partikel, e.id + ":" + a.effekt);
      l.onfinish = () => naechste(i + 1);
    } catch (_) { /* ungültig: nichts zeigen */ }
  };
  naechste(0);
}

// Teilchen (seit 0.91, partikel.js) zur Vorschau – kleine Menge an der Kachel, volle an der Leinwand; endet mit der Animation
function animTeilchen(ziel, l, pt, samen) {
  if (!pt || !window.Partikel || !l) return;
  const klein = ziel.classList.contains("anim-muster");
  Partikel.starten({ art: pt.art, quelle: pt.quelle, menge: klein ? Math.max(8, Math.round((pt.menge || 60) / 5)) : pt.menge, ziel, anim: l, samen });
}
