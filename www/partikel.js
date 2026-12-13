// SignageCast – Teilchen (seit 0.91): Funken, Glitzer, Staub, Rauch, Glut auf einer Canvas-Ebene (Canvas 2D, ohne Bibliothek).
// Gemeinsamer Unterbau für den Baustein „Stimmung“ (Funken über dem Feuer) und die Effektgruppe „Magisch“ (Teilchen an der
// Kante beim Ausblenden). Dieselbe Datei liegt als Kopie in cockpit/signagecast/ (Vorschau im Designer) – ein Test hält
// beide gleich.
//  - Eine Canvas über dem ganzen Bild entsteht erst mit der ersten Quelle; sind keine Quellen und keine Teilchen mehr da,
//    endet die Zeichenschleife und die Canvas verschwindet wieder (kein Dauer-requestAnimationFrame).
//  - Feste Obergrenze je Bildschirm: ARM-Geräte (Raspberry Pi, Fernseher) 150, sonst (Server, PC, Stream-Kette) 400.
//    Die eingebauten Effekte bleiben einzeln darunter; die Grenze greift erst, wenn mehrere zugleich laufen.
//  - Gleiche Bilder in Stream und Direktmodus: Zufall aus festem Startwert (Kennung des Bausteins + Effekt).
//  - Bei „weniger Bewegung“ (prefers-reduced-motion) entstehen keine Teilchen; Ausblenden ersetzt seite.js schlicht.
//  - Weitere Arten (Schnee, Konfetti …) wären nur ein neuer Eintrag in ARTEN.
"use strict";
(function (g) {
  const ua = (g.navigator && g.navigator.userAgent) || "";
  const ARM = /aarch64|armv\d|\barm\b|Tizen|Web0S|CrKey/i.test(ua);
  const GRENZE = ARM ? 150 : 400;

  // Voreinstellungen: Farben, Größe (px), Lebensdauer (s), Startgeschwindigkeit (px/s), Auftrieb (px/s², negativ = steigt),
  // Luftwiderstand (je s), Mischung, Flackern, Wachsen (Faktor über das Leben)
  const ARTEN = {
    funken:  { farben: ["#ffd27a", "#ffb347", "#ff8a1f", "#fff1c1"], groesse: [2.0, 3.8], leben: [1.2, 2.6], vx: [-35, 35], vy: [-190, -90],
               auftrieb: -25, widerstand: 0.4, mischen: "lighter", flackern: true, wachsen: 0.6 },
    glitzer: { farben: ["#ffffff", "#fff6c9", "#e6d7ff", "#c9f1ff"], groesse: [1.5, 3.5], leben: [0.6, 1.4], vx: [-140, 140], vy: [-160, 60],
               auftrieb: 120, widerstand: 1.6, mischen: "lighter", flackern: true, wachsen: 0.3, stern: true },
    staub:   { farben: ["#c9b9a0", "#a89880", "#e0d4c0", "#8c7f6c"], groesse: [1.6, 3.8], leben: [1.0, 2.2], vx: [40, 160], vy: [-70, 10],
               auftrieb: -10, widerstand: 0.6, mischen: "source-over", flackern: false, wachsen: 0.5 },
    rauch:   { farben: ["#9a9a9a", "#b8b8b8", "#7d7d7d"], groesse: [18, 42], leben: [0.7, 1.3], vx: [-120, 120], vy: [-140, 40],
               auftrieb: -40, widerstand: 2.4, mischen: "source-over", flackern: false, wachsen: 2.6, weich: true, deckkraft: 0.35 },
    glut:    { farben: ["#ffcf6b", "#ff9a2e", "#ff5e1a", "#ffe9a8"], groesse: [1.2, 3.0], leben: [0.6, 1.5], vx: [-30, 30], vy: [-120, -40],
               auftrieb: -30, widerstand: 0.5, mischen: "lighter", flackern: true, wachsen: 0.5 },
  };

  let cv = null, ctx = null, schleife = 0, zuletzt = 0, schmutz = null;
  const quellen = new Set(), teilchen = [], bilder = {};

  // Zufall mit Startwert (mulberry32) – je Quelle eigener Strom
  function zufall(samen) {
    let h = 1779033703;
    for (const c of String(samen)) h = Math.imul(h ^ c.charCodeAt(0), 3432918353), h = (h << 13) | (h >>> 19);
    let a = h >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const zw = (r, [a, b]) => a + r() * (b - a);

  function weniger() {
    try { return !!(g.matchMedia && g.matchMedia("(prefers-reduced-motion: reduce)").matches); } catch (_) { return false; }
  }

  // Ein Teilchen als kleines vorgezeichnetes Bild je Farbe (weicher Punkt) – drawImage ist billiger als Verläufe je Teilchen
  function bild(farbe, weich) {
    const k = farbe + (weich ? "w" : "");
    if (bilder[k]) return bilder[k];
    const n = weich ? 64 : 16, c = g.document.createElement("canvas");
    c.width = c.height = n;
    const x = c.getContext("2d"), r = x.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
    r.addColorStop(0, farbe); r.addColorStop(weich ? 0.4 : 0.35, farbe); r.addColorStop(1, "rgba(0,0,0,0)");
    x.fillStyle = r; x.fillRect(0, 0, n, n);
    return (bilder[k] = c);
  }

  function ebene() {
    if (cv) return;
    cv = g.document.createElement("canvas");
    cv.id = "partikel";
    cv.setAttribute("aria-hidden", "true");
    cv.style.cssText = "position:fixed;left:0;top:0;width:100vw;height:100vh;pointer-events:none;z-index:40";
    cv.width = Math.max(1, g.innerWidth); cv.height = Math.max(1, g.innerHeight);
    g.document.body.appendChild(cv);
    ctx = cv.getContext("2d");
    schmutz = null;
  }

  function weg() {
    if (schleife) g.cancelAnimationFrame(schleife);
    schleife = 0;
    if (cv) cv.remove();
    cv = ctx = schmutz = null;
  }

  // Wo entsteht das nächste Teilchen? Rechteck des Bausteins (ohne Transformation der Maske) und Art der Quelle
  function ort(q, r) {
    const R = q.rand, b = q.rechteck();
    if (!b || b.width < 1 || b.height < 1) return null;
    if (q.bereich) {                                       // feste Zone (Funken über dem Feuer): Anteile des Rechtecks
      const z = q.bereich;
      return [b.left + (z.x0 + R() * (z.x1 - z.x0)) * b.width, b.top + (z.y0 + R() * (z.y1 - z.y0)) * b.height];
    }
    const s = q.quelle || "flaeche";
    if (s === "flaeche") return [b.left + R() * b.width, b.top + R() * b.height];
    if (s === "mitte") return [b.left + (0.35 + R() * 0.3) * b.width, b.top + (0.35 + R() * 0.3) * b.height];
    const e = kante(q);                                   // kante_<seite>: Abstand von der Seite = 2·t − 0,5
    if (e === null || e < 0 || e > 1) return null;
    if (s === "kante_links") return [b.left + e * b.width, b.top + R() * b.height];
    if (s === "kante_rechts") return [b.right - e * b.width, b.top + R() * b.height];
    if (s === "kante_oben") return [b.left + R() * b.width, b.top + e * b.height];
    return [b.left + R() * b.width, b.bottom - e * b.height];   // kante_unten
  }

  function fortschritt(q) {
    if (!q.anim) return null;
    try {
      const t = q.anim.effect && q.anim.effect.getComputedTiming();
      return t && t.progress !== null && t.progress !== undefined ? t.progress : null;
    } catch (_) { return null; }
  }
  function kante(q) {
    const p = fortschritt(q);
    return p === null ? null : 2 * p - 0.5;
  }

  function erzeugen(q, n) {
    const A = ARTEN[q.art], R = q.rand;
    for (let i = 0; i < n && teilchen.length < GRENZE; i++) {
      const o = ort(q, R);
      if (!o) return;
      const leben = zw(R, A.leben);
      teilchen.push({ x: o[0], y: o[1], vx: zw(R, A.vx), vy: zw(R, A.vy), g: zw(R, A.groesse), leben, rest: leben,
                      bild: bild(A.farben[Math.floor(R() * A.farben.length)], A.weich), A, phase: R() * 6.28 });
    }
  }

  function bild_zeichnen(jetzt) {
    const dt = Math.min(0.05, zuletzt ? (jetzt - zuletzt) / 1000 : 0.016);
    zuletzt = jetzt;
    // Quellen: neue Teilchen nach Rate (dauerhaft) bzw. verteilt über die Dauer der Animation (einmalig)
    for (const q of quellen) {
      if (q.ende && q.ende()) { quellen.delete(q); continue; }
      q.guthaben += q.rate * dt;
      const n = Math.floor(q.guthaben);
      if (n > 0) { q.guthaben -= n; erzeugen(q, n); }
    }
    // Bewegen
    for (let i = teilchen.length - 1; i >= 0; i--) {
      const t = teilchen[i];
      t.rest -= dt;
      if (t.rest <= 0) { teilchen[i] = teilchen[teilchen.length - 1]; teilchen.pop(); continue; }
      const w = Math.max(0, 1 - t.A.widerstand * dt);
      t.vx *= w; t.vy = t.vy * w + t.A.auftrieb * dt;
      t.x += t.vx * dt; t.y += t.vy * dt;
    }
    // Zeichnen: nur den Bereich löschen, in dem im letzten Bild Teilchen oder eine Glutkante waren
    if (schmutz) ctx.clearRect(schmutz[0], schmutz[1], schmutz[2] - schmutz[0], schmutz[3] - schmutz[1]);
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const q of quellen) {                            // glühender Rand beim Verbrennen
      if (q.art !== "glut" || !q.quelle || !q.quelle.startsWith("kante_")) continue;
      const e = kante(q), b = q.rechteck();
      if (e === null || e < 0 || e > 1 || !b) continue;
      const senk = q.quelle === "kante_unten" || q.quelle === "kante_oben";
      const p = senk ? (q.quelle === "kante_unten" ? b.bottom - e * b.height : b.top + e * b.height)
                     : (q.quelle === "kante_links" ? b.left + e * b.width : b.right - e * b.width);
      const d = 7, v = senk ? ctx.createLinearGradient(0, p - d, 0, p + d) : ctx.createLinearGradient(p - d, 0, p + d, 0);
      v.addColorStop(0, "rgba(255,90,20,0)"); v.addColorStop(0.5, "rgba(255,200,90,0.95)"); v.addColorStop(1, "rgba(255,90,20,0)");
      ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = 1; ctx.fillStyle = v;
      if (senk) { ctx.fillRect(b.left, p - d, b.width, 2 * d); x0 = Math.min(x0, b.left); x1 = Math.max(x1, b.right); y0 = Math.min(y0, p - d); y1 = Math.max(y1, p + d); }
      else { ctx.fillRect(p - d, b.top, 2 * d, b.height); y0 = Math.min(y0, b.top); y1 = Math.max(y1, b.bottom); x0 = Math.min(x0, p - d); x1 = Math.max(x1, p + d); }
    }
    for (const t of teilchen) {
      const a = t.rest / t.leben, A = t.A;
      const gr = t.g * (1 + A.wachsen * (1 - a)) * (A.weich ? 1 : 3);
      let alpha = (A.deckkraft || 1) * Math.min(1, a * 1.6);
      if (A.flackern) alpha *= 0.65 + 0.35 * Math.sin(t.phase + t.rest * 18);
      ctx.globalCompositeOperation = A.mischen; ctx.globalAlpha = Math.max(0, alpha);
      ctx.drawImage(t.bild, t.x - gr / 2, t.y - gr / 2, gr, gr);
      x0 = Math.min(x0, t.x - gr); y0 = Math.min(y0, t.y - gr); x1 = Math.max(x1, t.x + gr); y1 = Math.max(y1, t.y + gr);
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
    schmutz = x1 > x0 ? [Math.floor(x0) - 2, Math.floor(y0) - 2, Math.ceil(x1) + 2, Math.ceil(y1) + 2] : null;
    if (!quellen.size && !teilchen.length) { weg(); return; }
    schleife = g.requestAnimationFrame(bild_zeichnen);
  }

  // Quelle anmelden. o: {art, samen, ziel (Element) oder rechteck (Funktion), quelle | bereich {x0,x1,y0,y1},
  //   menge (einmalig, verteilt über anim) | rate (je s, dauerhaft bis stoppen()), anim (Web Animation, für Kante und Ende)}
  // Rückgabe: {stoppen()} – oder null, wenn nichts entsteht (weniger Bewegung, unbekannte Art).
  function starten(o) {
    if (weniger() || !ARTEN[o.art] || !g.document || !g.requestAnimationFrame) return null;
    const ziel = o.ziel;
    const q = { art: o.art, quelle: o.quelle, bereich: o.bereich || null, anim: o.anim || null, rand: zufall(o.samen || o.art),
                guthaben: 0, rechteck: o.rechteck || (() => ziel && ziel.isConnected ? ziel.getBoundingClientRect() : null) };
    if (o.rate) q.rate = Math.min(o.rate, GRENZE);
    else {                                               // einmalig: menge über die aktive Dauer der Animation verteilen
      const ms = o.anim && o.anim.effect ? (o.anim.effect.getTiming().duration || 1000) : 1000;
      q.rate = (o.menge || 60) / (ms / 1000) * (o.quelle && o.quelle.startsWith("kante_") ? 2 : 1);   // Kante: halbe Zeit im Bild
      q.ende = () => !o.anim || o.anim.playState === "finished" || o.anim.playState === "idle";
    }
    quellen.add(q);
    ebene();
    if (!schleife) { zuletzt = 0; schleife = g.requestAnimationFrame(bild_zeichnen); }
    return { stoppen() { quellen.delete(q); } };
  }

  // Alles sofort beenden (Layoutwechsel)
  function alleStoppen() {
    quellen.clear();
    teilchen.length = 0;
    weg();
  }

  g.Partikel = { starten, alleStoppen, weniger, GRENZE, ARM, ARTEN: Object.keys(ARTEN),
                 anzahl: () => teilchen.length, quellen: () => quellen.size, laeuft: () => !!schleife, ebene: () => !!cv,
                 orte: () => teilchen.map((t) => [Math.round(t.x), Math.round(t.y)]) };   // Zustand für Tests und Messung
})(typeof window !== "undefined" ? window : this);
