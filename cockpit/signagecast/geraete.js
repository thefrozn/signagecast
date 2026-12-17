// SignageCast – Verwaltung: Geräte (Pi, PC, Browser), Kopplung, Fernwartung.
// Teil der Verwaltung (seit 0.72.2 aus tv.js herausgelöst, Inhalt unverändert). Klassisches Skript ohne Module:
// alle Teile teilen sich die globalen Namen; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
// ---------- Raspberry-Pi-Player (seit 0.23) ----------
function plHerunterladen(kennung, datei) {
  herunterladen("/api/player/image", { t: kennung }, datei, datei.endsWith(".iso") ? "application/octet-stream" : "application/gzip");
}
// Netzwerk-Auswahl (neu, Image erneut, WLAN ändern): Kabel | gespeichertes WLAN | neues WLAN
function plNetz(px, gespeichert, mitKabel) {
  return `<div class="zeile"><label>${esc(T.pl.netz)}</label><select name="${px}Art">
      ${mitKabel ? `<option value="kabel">${esc(T.pl.kabel)}</option>` : ""}
      ${gespeichert.map((s) => `<option value="g:${esc(s)}">${esc(T.pl.wlanGesp)}: ${esc(s)}</option>`).join("")}
      <option value="neu" ${!gespeichert.length && !mitKabel ? "selected" : ""}>${esc(T.pl.wlanNeu)}</option></select></div>
    <div data-neu="${px}"><div class="zeile"><label>${esc(T.pl.ssid)}</label><input type="text" name="${px}Ssid" maxlength="32" autocomplete="off"></div>
      <div class="zeile"><label>${esc(T.pl.pw)}</label><input type="password" name="${px}Pw" maxlength="63" autocomplete="new-password"></div>
      <div class="zeile"><label><input type="checkbox" name="${px}Merken"> ${esc(T.pl.merken)}</label></div>
      <p class="leise">${esc(T.pl.merkenText)}</p></div>`;
}
function plNetzAnbinden(wurzel, px) {
  const art = wurzel.querySelector(`[name=${px}Art]`), neu = wurzel.querySelector(`[data-neu=${px}]`);
  const sicht = () => { neu.hidden = art.value !== "neu"; };
  art.onchange = sicht; sicht();
  return () => art.value === "kabel" ? null : art.value.startsWith("g:") ? { gespeichert: art.value.slice(2) }
    : { ssid: wurzel.querySelector(`[name=${px}Ssid]`).value.trim(), passwort: wurzel.querySelector(`[name=${px}Pw]`).value,
        speichern: wurzel.querySelector(`[name=${px}Merken]`).checked };
}

// ---------- Fernwartung (seit 0.33): Terminal zum Pi, gezeichnet mit xterm.js (wie das Terminal in Cockpit) ----------
// Anderer Standort (seit 0.41) – nur, wenn Fernstandorte eingerichtet sind (P = Antwort von /api/player)
const fernBox = (P, id, an) => !P.fern ? "" : `<div class="zeile"><label><input type="checkbox" id="${id}" ${an ? "checked" : ""}> ${esc(P.fern.art === "headscale" ? T.fern.boxHs : T.fern.box)}</label></div>
  <p class="leise">${esc(P.fern.art === "link" ? T.fern.boxLink : T.fern.boxText(P.fern.server))}</p>`;
const fernAntwort = (r) => r && r.fern ? melden(r.fern === "entfernt" ? T.fern.entfernt : r.fern === "link" ? T.fern.entferntLink : r.fern === "nicht_gefunden" ? T.fern.nichtGefunden : T.fern.entferntFehler(r.fern_text), r.fern === "fehler") : null;
const fwBox = (id, an) => `<div class="zeile"><label><input type="checkbox" id="${id}" ${an ? "checked" : ""}> ${esc(T.pl.fw.image)}</label></div>
  <p class="leise">${esc(T.pl.fw.imageText)}</p>`;
let xtermGeladen = null;
function xtermLaden() {
  const datei = (src) => new Promise((ok, f) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = f; document.head.appendChild(s); });
  if (!xtermGeladen) {
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "xterm/xterm.css"; document.head.appendChild(css);
    xtermGeladen = datei("xterm/xterm.js").then(() => datei("xterm/addon-fit.js"));
  }
  return xtermGeladen;
}
// xterm.js legt seine Maße und Farben als <style>-Elemente an; die Sicherheitsrichtlinie von Cockpit (style-src 'self')
// blockiert solche eingebetteten Stile. Statt sie zu lockern: Inhalt in ein programmatisch erzeugtes Stylesheet
// spiegeln (adoptedStyleSheets, von der Richtlinie nicht betroffen) und bei jeder Änderung nachziehen.
function xtermStileSpiegeln(wurzel) {
  const blatt = new CSSStyleSheet();
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, blatt];
  const nachziehen = () => { try { blatt.replaceSync([...wurzel.querySelectorAll("style")].map((s) => s.textContent).join("\n")); } catch (_) { /* nächste Änderung */ } };
  const mo = new MutationObserver(nachziehen);
  mo.observe(wurzel, { subtree: true, childList: true, characterData: true });
  nachziehen();
  return () => { mo.disconnect(); document.adoptedStyleSheets = document.adoptedStyleSheets.filter((x) => x !== blatt); };
}
async function terminalOeffnen(g) {
  if (document.querySelector(".fw-fenster")) return;
  await xtermLaden();
  const f = document.createElement("div");
  f.className = "fw-fenster";
  f.innerHTML = `<div class="fw-kopf"><b>${esc(T.pl.fw.titel(g.name))}</b> <span class="leise" data-fw-status>${esc(T.pl.fw.verbinde)}</span>
      <button class="knopf gefahr" data-fw-ende>${esc(T.pl.fw.schliessen)}</button></div>
    <p class="leise fw-hinweis">${esc(T.pl.fw.hinweis)}</p><div class="fw-term"></div>`;
  document.body.appendChild(f);
  const term = new Terminal({ cursorBlink: true, fontSize: 14, scrollback: 5000, convertEol: false,
    fontFamily: '"DejaVu Sans Mono", "Liberation Mono", Menlo, Consolas, monospace', theme: { background: "#1e1e1e", foreground: "#e6e6e6" } });
  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit);
  const stileEnde = xtermStileSpiegeln(f.querySelector(".fw-term"));
  term.open(f.querySelector(".fw-term"));
  fit.fit();
  term.focus();
  const status = (t) => { f.querySelector("[data-fw-status]").textContent = t; };
  const gelb = (t) => term.write(`\x1b[33m${t}\x1b[0m\r\n`);
  if (g.bericht && g.bericht.schreibschutz) gelb(T.pl.fw.schreibschutz);
  let sid = null, offen = true, puffer = "", sendet = false, groesse = null;
  const pfad = (x) => `/api/player/${g.id}/terminal/${x}`;
  const schliessen = async (grund) => {
    if (!offen) return;
    offen = false;
    status(T.pl.fw.beendet(T.pl.fw.gruende[grund] || grund));
    gelb("\r\n" + T.pl.fw.beendet(T.pl.fw.gruende[grund] || grund));
    window.removeEventListener("resize", anpassen);
    f.querySelector("[data-fw-ende]").textContent = T.pl.fw.zu;
    f.querySelector("[data-fw-ende]").onclick = () => { term.dispose(); stileEnde(); f.remove(); };
  };
  const senden_ = async () => {           // Eingaben bündeln: höchstens eine Anfrage gleichzeitig
    if (sendet || !sid || !offen || (!puffer && !groesse)) return;
    sendet = true;
    const text = puffer, gr = groesse;
    puffer = ""; groesse = null;
    try { await senden(pfad("ein"), Object.assign({ sid, text }, gr ? { spalten: gr.cols, zeilen: gr.rows } : {})); }
    catch (_) { /* nächster Versuch mit der nächsten Eingabe */ }
    sendet = false;
    if (puffer || groesse) senden_();
  };
  term.onData((t) => { puffer += t; senden_(); });
  term.onResize((r) => { groesse = r; senden_(); });
  const anpassen = () => { try { fit.fit(); } catch (_) { /* Fenster zu */ } };
  window.addEventListener("resize", anpassen);
  f.querySelector("[data-fw-ende]").onclick = async () => {
    if (sid) { try { await senden(pfad("ende"), { sid }); } catch (_) { /* egal */ } }
    schliessen("verwaltung");
  };
  let wer = "";
  try { wer = cockpit.user ? ((await cockpit.user()) || {}).name || "" : ""; } catch (_) { wer = ""; }
  try {
    sid = (await senden(pfad("start"), { spalten: term.cols, zeilen: term.rows, wer: wer || (EIGEN ? "verwaltung" : "cockpit") })).sid;
  } catch (e) {
    gelb(e.message);
    return schliessen("unbekannt");
  }
  let ab = 0, verbunden = false;
  while (offen) {
    let d;
    try { d = JSON.parse(await dienst.get(pfad("aus"), { sid, ab }, KOPF)); }
    catch (_) { await new Promise((r) => setTimeout(r, 1500)); continue; }
    if (d.verloren) gelb(T.pl.fw.verloren);
    if (d.daten) {
      const roh = atob(d.daten), bytes = new Uint8Array(roh.length);
      for (let i = 0; i < roh.length; i++) bytes[i] = roh.charCodeAt(i);
      term.write(bytes);
    }
    ab = d.ab;
    if (!verbunden && d.zustand === "offen") { verbunden = true; status(T.pl.fw.verbunden); }
    if (d.zustand === "zu") return schliessen(d.grund || "unbekannt");
  }
}

// seit 0.46 zwei Reiter: „Geräte“ (Liste, Fernverwaltung) und „Einrichten“ (Images, Koppeln) – gleiche Daten, getrennte Ansicht
async function playerSeite(inhalt, einrichten) {
  const seite = einrichten ? "einrichten" : "player";
  const holenP = async () => Object.assign(await holen("/api/player"), { _geholt: Date.now() });     // Zeitpunkt für „vor X s“
  let P = await holenP();
  const tvOpt = (w) => `<option value="">${esc(T.pl.keinTv)}</option>` + E.fernseher.map((t) => `<option value="${esc(t.id)}" ${t.id === w ? "selected" : ""}>${esc(t.name)}</option>`).join("");
  const opt = (werte, w, texte) => werte.map((x) => `<option value="${esc(x)}" ${String(x) === String(w) ? "selected" : ""}>${esc(texte ? texte[x] : x)}</option>`).join("");
  const mb = (b) => Math.round(b / 1e6);
  const basisText = (pc) => {
    const b = pc ? P.basis_pc : P.basis;
    if (b.phase === "laedt") return `<span class="warn">${esc(T.pl.basisLaedt(mb(b.geladen), mb(b.gesamt) || "…"))}</span>`;
    const f = b.phase === "fehler" ? `<span class="schlecht">${esc(T.pl.basisFehler)}: ${esc(meldungText(b, b.fehler))}</span> ` : "";
    return f + (b.vorhanden ? `<span class="gut">${esc(T.pl.basisBereit(b.vorhanden.version, b.vorhanden.erstellt || ""))}</span>`
      + (b.veraltet ? ` <span class="warn">⚠ ${esc(T.pl.basisAlt(b.server))}</span>` : "") : esc(pc ? T.pl.pc.basisFehlt : T.pl.basisFehlt));
  };
  // Modelle (seit 0.36 auch PC und Browser-Gerät); ein Browser-Gerät bleibt eines, andere werden keines
  const MT = () => Object.assign({}, T.pl.m, { pc: T.pl.pc.m, browser: T.pl.br.m, hdmi: T.pl.hd.m });
  const OHNE_IMAGE = (m) => m === "browser" || m === "hdmi";            // hdmi (seit 0.52): dieser Rechner selbst
  const hdmiFrei = () => !!P.hdmi_moeglich && !P.geraete.some((g) => g.hdmi);
  const bereitFuer = (m) => OHNE_IMAGE(m) || !!(m === "pc" ? P.basis_pc : P.basis).vorhanden;
  const laedt = () => P.basis.phase === "laedt" || P.basis_pc.phase === "laedt";
  const formWahl = (id) => `<div class="zeile" data-nur-pc><label>${esc(T.pl.pc.format)}</label><select id="${id}">${opt(["gz", "iso"], "gz", T.pl.pc.f)}</select></div>
    <p class="leise" data-nur-pc>${esc(T.pl.pc.formatText)}</p>`;
  const schritteHtml = (pc) => { const q = pc ? T.pl.pc : T.pl; return `<h3>${esc(T.pl.schritte)}</h3><ol><li>${esc(q.s1)}</li><li>${esc(q.s2)}</li><li>${esc(q.s3)}</li><li>${esc(q.s4)}</li></ol>`; };
  const wartendText = () => (P.wartend || []).length
    ? T.pl.wartend(P.wartend.length) + ": " + P.wartend.map((w) => [w.modell, w.ip].filter(Boolean).join(" · ")).join(", ") : T.pl.keinerWartet;
  const zuGeraete = (ziel) => {          // nach Anlegen/Koppeln: Hinweis und Weg zur Liste
    ziel.insertAdjacentHTML("beforeend", `<p class="gut">${esc(T.pl.angelegt)}</p><div class="zeile"><button class="knopf" data-zu-geraete>${esc(T.pl.zuGeraete)}</button></div>`);
    ziel.hidden = false;
    ziel.querySelectorAll("[data-zu-geraete]").forEach((b) => { b.onclick = () => zeigeSeite("player"); });
  };
  const zeichnen = () => {
    if (!einrichten) {
      inhalt.innerHTML = geraetOffen ? `<div class="zeile"><button class="knopf" id="plAlle">← ${esc(T.ding.alleGeraete)}</button></div><div id="plListe"></div>`
        : `<div class="kopfzeile"><h2>${esc(T.pl.liste)}</h2>${ROLLE === "verwalten" ? `<button class="knopf" id="plZuEinrichten">+ ${esc(T.pl.neuGeraet)}</button>` : ""}</div><div id="plWartet"></div><div id="plListe"></div>`;
      if (geraetOffen) $("#plAlle").onclick = () => { geraetOffen = null; zeichnen(); };
      else if ($("#plZuEinrichten")) $("#plZuEinrichten").onclick = () => zeigeSeite("einrichten");
      listeZeichnen();
      return;
    }
    const bereit = !!P.basis.vorhanden;
    inhalt.innerHTML = `<div class="karte"><h2>${esc(T.pl.titel)}</h2><p>${esc(T.pl.text)}</p>
        <p class="leise">${esc(T.pl.modelle)}</p><p class="leise">${esc(T.pl.bedarf)}</p><p class="leise">${esc(T.pl.getestet)}</p>
        <div class="zeile"><label>${esc(T.pl.basis)}</label><span id="plBasis">${basisText(false)}</span>
          <button class="knopf${P.basis.veraltet ? " haupt" : ""}" id="plBasisLaden" ${laedt() ? "disabled" : ""}>${esc(bereit ? T.pl.basisNeu : T.pl.basisLaden)}</button></div>
        <h3>${esc(T.pl.pc.titel)}</h3><p>${esc(T.pl.pc.text)}</p><p class="leise">${esc(T.pl.pc.bedarf)}</p>
        <div class="zeile"><label>${esc(T.pl.pc.basis)}</label><span id="plBasisPc">${basisText(true)}</span>
          <button class="knopf${P.basis_pc.veraltet ? " haupt" : ""}" id="plBasisPcLaden" ${laedt() ? "disabled" : ""}>${esc(P.basis_pc.vorhanden ? T.pl.basisNeu : T.pl.basisLaden)}</button></div>
        <h3>${esc(T.pl.sa.titel)}</h3><p class="leise">${esc(T.pl.sa.text)}</p>
        <pre>${esc((P.server || P.server_auto || `http://${location.hostname}:${P.webhook_port}`).replace(/\/+$/, "") + "/samsung")}</pre>
        <ul class="leise"><li>${esc(T.pl.sa.signage)}</li><li>${esc(T.pl.sa.fernseher)}</li></ul><p class="leise"><small>${esc(T.pl.sa.marke)}</small></p>
        <h3>${esc(T.pl.br.titel)}</h3><p class="leise">${esc(T.pl.br.text)}</p>
        ${P.hdmi_moeglich ? `<h3>${esc(T.pl.hd.titel)}</h3><p class="leise">${esc(T.pl.hd.text)}</p>` : ""}
        ${P.container ? `<p class="leise">${esc(T.pl.port(P.webhook_port))}</p>` : ""}</div>
      <div class="karte" id="plNeu"><h2>${esc(T.pl.neu)}</h2>
        <div class="zeile"><label>${esc(T.pl.name)}</label><input type="text" id="plName" maxlength="40" placeholder="${esc(T.pl.namePlatz)}"></div>
        <div class="zeile"><label>${esc(T.pl.tv)}</label><select id="plTv">${tvOpt(E.fernseher[0] ? E.fernseher[0].id : "")}</select></div>
        <div class="zeile"><label>${esc(T.pl.modell)}</label><select id="plModell">${opt(["pi45", "pi3", "pc", "browser"].concat(hdmiFrei() ? ["hdmi"] : []), "pi45", MT())}</select></div>
        <div data-nur-image><p class="leise" data-nur-pi>${esc(T.pl.ram)}</p>
          ${plNetz("n", P.wlan, true)}
          ${fwBox("plFw")}
          ${fernBox(P, "plFern")}
          ${formWahl("plForm")}</div>
        <div class="zeile"><button class="knopf haupt" id="plErstellen" ${bereit ? "" : "disabled"}>${esc(T.pl.erstellen)}</button></div>
        <div id="plSchritte" hidden></div>
        ${erweitert(T.pl.erweitert, `
          <div class="zeile"><label>${esc(T.pl.server)}</label><input type="text" id="plServer" value="${esc(P.server)}" placeholder="${esc(P.server_auto || `http://${location.hostname}:${P.webhook_port}`)}"></div>
          <p class="leise">${esc(T.pl.serverText)}</p>
          <div class="zeile"><label>${esc(T.pl.streamPort)}</label><input type="number" id="plStreamPort" min="1" max="65535" value="${P.stream_port || ""}" placeholder="${P.hls_port}"></div>
          <p class="leise">${esc(T.pl.streamPortText)}</p>
          <div class="zeile"><label>${esc(T.pl.offlineMb)}</label><input type="number" id="plOfflineMb" min="0" max="65536" step="1" value="${Number(P.offline_mb) || 0}"></div>
          <p class="leise">${esc(T.pl.offlineMbText)}</p>
          <div class="zeile"><button class="knopf" id="plServerOk">${esc(T.speichern)}</button></div>
          ${P.wlan.length ? `<h3>${esc(T.pl.gespeicherte)}</h3>${P.wlan.map((s) => `<div class="zeile"><span>${esc(s)}</span>
            <button class="knopf klein" data-vergessen="${esc(s)}">${esc(T.pl.vergessen)}</button></div>`).join("")}` : ""}`)}</div>
      <div class="karte" id="plKop"><h2>${esc(T.pl.koppeln)}</h2><p class="leise">${esc(T.pl.koppelnText)}</p>
        <div class="zeile"><label>${esc(T.pl.fuer)}</label><select id="plSArt">${opt(["pi", "pc"], "pi", { pi: "Raspberry Pi", pc: T.pl.pc.m })}</select></div>
        ${plNetz("s", P.wlan, true)}
        ${fwBox("plSFw")}
        ${formWahl("plSForm")}
        <div class="zeile"><button class="knopf" id="plSammel" ${bereit ? "" : "disabled"}>${esc(T.pl.sammelImage)}</button></div>
        <p id="plWartend" class="leise">${esc(wartendText())}</p>
        <div class="zeile"><label>${esc(T.pl.code)}</label><input type="text" id="plCode" inputmode="numeric" maxlength="7" autocomplete="off" placeholder="${esc(T.pl.codePlatz)}"></div>
        <div class="zeile"><label>${esc(T.pl.name)}</label><input type="text" id="plKName" maxlength="40" placeholder="${esc(T.pl.namePlatz)}"></div>
        <div class="zeile"><label>${esc(T.pl.tv)}</label><select id="plKTv">${tvOpt(E.fernseher[0] ? E.fernseher[0].id : "")}</select></div>
        <div class="zeile"><button class="knopf haupt" id="plKoppeln">${esc(T.pl.koppelnKnopf)}</button></div>
        <div id="plKopFertig" hidden></div></div>`;
    const netzSammel = plNetzAnbinden($("#plKop"), "s");
    const kopSicht = () => {
      const pc = $("#plSArt").value === "pc";
      $("#plKop").querySelectorAll("[data-nur-pc]").forEach((x) => { x.hidden = !pc; });
      $("#plSammel").disabled = !bereitFuer(pc ? "pc" : "pi45");
    };
    $("#plSArt").onchange = kopSicht; kopSicht();
    $("#plSammel").onclick = (e) => aktion(e.target, async () => {
      const pc = $("#plSArt").value === "pc";
      const d = await senden("/api/player/sammel-image", { wlan: netzSammel(), fernwartung: $("#plSFw").checked, art: pc ? "pc" : "pi", form: $("#plSForm").value,
        server: $("#plServer").value.trim() || P.server_auto || `http://${location.hostname}:${P.webhook_port}` });
      plHerunterladen(d.kennung, d.datei);
      $("#plSchritte").innerHTML = schritteHtml(pc); $("#plSchritte").hidden = false;
    }, T.pl.laedtHerunter);
    $("#plKoppeln").onclick = (e) => aktion(e.target, async () => {
      await senden("/api/player/koppeln", { code: $("#plCode").value, name: $("#plKName").value, tv: $("#plKTv").value });
      $("#plCode").value = ""; $("#plKName").value = "";
      P = await holenP(); $("#plWartend").textContent = wartendText();
      $("#plKopFertig").innerHTML = ""; zuGeraete($("#plKopFertig"));
    }, T.pl.gekoppelt);
    const netzNeu = plNetzAnbinden($("#plNeu"), "n");
    const neuSicht = () => {
      const m = $("#plModell").value;
      $("#plNeu").querySelector("[data-nur-image]").hidden = OHNE_IMAGE(m);
      $("#plNeu").querySelectorAll("[data-nur-pc]").forEach((x) => { x.hidden = m !== "pc"; });
      $("#plNeu").querySelectorAll("[data-nur-pi]").forEach((x) => { x.hidden = m === "pc"; });
      $("#plErstellen").textContent = m === "hdmi" ? T.pl.hd.erstellen : m === "browser" ? T.pl.br.erstellen : T.pl.erstellen;
      $("#plErstellen").disabled = !bereitFuer(m);
    };
    $("#plModell").onchange = neuSicht; neuSicht();
    const basisLaden = (art) => (e) => aktion(e.target, async () => {
      await senden("/api/player/basis-laden", { art }); (art === "pc" ? P.basis_pc : P.basis).phase = "laedt"; zeichnen(); beobachten(); }, null);
    $("#plBasisLaden").onclick = basisLaden("pi");
    $("#plBasisPcLaden").onclick = basisLaden("pc");
    $("#plErstellen").onclick = (e) => {
      const m = $("#plModell").value;
      aktion(e.target, async () => {
        const r = await senden("/api/player/neu", m === "hdmi" ? { name: $("#plName").value || T.pl.hd.name, tv: $("#plTv").value, modell: "browser", hdmi: true }
          : { name: $("#plName").value, tv: $("#plTv").value, modell: m });
        if (!OHNE_IMAGE(m)) {
          const wlan = netzNeu();
          let d;
          try { d = await senden(`/api/player/${r.geraet}/image`, { wlan, fernwartung: $("#plFw").checked, fern: !!($("#plFern") && $("#plFern").checked), form: $("#plForm").value, server: $("#plServer").value.trim() || P.server_auto || `http://${location.hostname}:${P.webhook_port}` }); }
          catch (f) { await senden(`/api/player/${r.geraet}/entfernen`); throw f; }        // ohne Image kein halbes Gerät zurücklassen
          plHerunterladen(d.kennung, d.datei);
          $("#plSchritte").innerHTML = schritteHtml(m === "pc"); zuGeraete($("#plSchritte"));
        }
        $("#plName").value = "";
        P = await holenP();
        if (OHNE_IMAGE(m)) zeigeSeite("player");              // Browser-Gerät: der Link steht in seiner Karte
      }, OHNE_IMAGE(m) ? null : T.pl.laedtHerunter);
    };
    $("#plServerOk").onclick = (e) => aktion(e.target, async () => {
      await senden("/api/player/einstellungen", { server: $("#plServer").value.trim(), stream_port: Number($("#plStreamPort").value) || 0,
        offline_mb: Number($("#plOfflineMb").value) || 0 });
      P = await holenP();
    });
    inhalt.querySelectorAll("[data-vergessen]").forEach((b) => { b.onclick = (e) => aktion(e.target, async () => {
      await senden("/api/player/wlan-vergessen", { ssid: b.dataset.vergessen }); P = await holenP(); zeichnen(); }); });
    listeZeichnen();
  };
  const linkUrl = (g) => (P.server || P.server_auto || `http://${location.hostname}:${P.webhook_port}`) + g.link_pfad;
  // Hinweise am Gerät; seit 0.93 bei „kann 4K/H.265 vermutlich nicht“ der Knopf „Auf Standard stellen“ (ändert nur nach Klick)
  const hinweiseHtml = (g) => g.hinweise.map((h) => `<p class="warn">⚠ ${esc(T.pl.h[h] || h)}${/^sti_h265/.test(h)
    ? ` <button class="knopf" data-sti-standard>${esc(T.pl.stiStandard)}</button>` : ""}</p>`).join("");
  const stimmungAnbinden = (k, g) => {
    const b = k.querySelector("[data-sti-standard]");
    if (b) b.onclick = (e) => aktion(e.target, async () => {
      const ein = (await holen("/api/einstellungen")).einstellungen, t = ein.fernseher.find((x) => x.id === g.tv) || {};
      const ids = new Set([t.layout, ...(t.zeitplan || []).map((r) => r.layout), ...((t.karussell || {}).layouts || [])]);
      const kanal = ein.layouts.some((l) => ids.has(l.id)) ? ids : new Set(ein.layouts.slice(0, 1).map((l) => l.id));   // wie offline.layouts_fuer
      let n = 0;
      const layouts = ein.layouts.map((l) => !kanal.has(l.id) ? l : { ...l, elemente: l.elemente.map((x) => {
        if (x.typ !== "stimmung" || x.optionen.qualitaet !== "hoch") return x;
        n++;
        return { ...x, optionen: { ...x.optionen, qualitaet: "standard" } };
      }) });
      if (n) await senden("/api/einstellungen", { layouts });
      P = await holenP(); listeZeichnen();
    }, T.pl.stiStandardOk);
  };
  const karteBrowser = (g) => {           // Browser-Gerät (seit 0.36): nur Link, Status aus den Datenabrufen der Seite
    const ort = ORT();
    const zeit = (ts) => ts ? new Date(ts * 1000).toLocaleString(ort, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
    const status = g.online ? `<span class="gut">● ${esc(T.pl.online)}</span>`
      : g.zuletzt ? `<span class="schlecht">● ${esc(T.pl.offline)}</span> <span class="leise">${esc(T.pl.zuletzt(zeit(g.zuletzt)))}</span>`
      : `<span class="leise">● ${esc(T.pl.nieGesehen)}</span>`;
    return `<div class="karte" data-g="${g.id}"><h2>${esc(g.name)} <small>${status}</small></h2>${geraetNav(g)}
      <div class="g-teil" data-teil="uebersicht"><p class="leise">${esc(g.hdmi ? T.pl.hd.titel : T.pl.br.titel)}</p>
      ${hinweiseHtml(g)}
      ${g.hdmi ? `<p class="leise">${esc(T.pl.hd.karte)}</p>` : `<div class="zeile"><label>${esc(T.pl.br.link)}</label><input type="text" readonly data-link value="${esc(linkUrl(g))}">
        <button class="knopf" data-kopieren>${esc(T.pl.br.kopieren)}</button></div>
      <p class="leise">${esc(T.pl.br.linkText)}</p>`}
      ${g.fs ? fsHtml(g) : ""}</div>
      <div class="g-teil" data-teil="einst">
        <div class="zeile"><label>${esc(T.pl.name)}</label><input type="text" name="name" maxlength="40" value="${esc(g.name)}"></div>
        <div class="zeile"><label>${esc(T.pl.tv)}</label><select name="tv">${tvOpt(g.tv)}</select>${oeffnenKnopf("fernseher", "tv")}</div>
        <div class="zeile"><button class="knopf haupt" data-speichern>${esc(T.speichern)}</button></div>
        <div class="zeile"><button class="knopf" data-link-neu>${esc(T.pl.br.neu)}</button></div></div>
      ${geraetEnde(g)}</div>`;
  };
  // seit 0.71: Samsung-Fernseher übers Netzwerk steuern (nur per Code gekoppelte Samsung-Geräte)
  const fsHtml = (g) => { const S = T.pl.sa, f = g.fs;
    const zustand = !f.geprueft ? "" : f.erreichbar ? (f.an ? `<span class="gut">● ${esc(S.fsAn)}</span>` : `<span class="leise">● ${esc(S.fsStandby)}</span>`)
      : `<span class="leise">● ${esc(S.fsWeg)}</span>`;
    return `<h3>${esc(S.fs)}</h3><p class="leise">${esc(S.fsText)}</p>
      <p>${f.gekoppelt ? `<span class="gut">✓ ${esc(S.fsGekoppelt)}</span>` : `<span class="leise">${esc(S.fsNicht)}</span>`} · ${zustand}${f.ip ? ` · <span class="leise">${esc(S.fsIp(f.ip))}</span>` : ""}</p>
      <div class="zeile"><button class="knopf" data-fs="oeffnen">${esc(S.fsOeffnen)}</button>${f.gekoppelt ? [["leiser", S.fsLeiser], ["lauter", S.fsLauter], ["stumm", S.fsStumm], ["aus", S.fsAus], ["an", S.fsEin]]
        .map(([a, t]) => `<button class="knopf" data-fs="${a}"${a === "an" && !f.wol ? " disabled" : ""}>${esc(t)}</button>`).join("") : ""}</div>
      <p class="leise">${esc(S.fsOeffnenText)}</p>${f.gekoppelt ? `<p class="leise">${esc(S.fsEinText)}</p>` : ""}
      <div class="zeile"><label><input type="checkbox" data-fs-auto${f.auto ? " checked" : ""}> ${esc(S.fsAuto)}</label></div>
      <p class="leise">${esc(S.fsAutoText)}</p>
      <div class="zeile"><button class="knopf" data-fs="koppeln">${esc(S.fsKoppeln)}</button></div>${f.gekoppelt ? "" : `<p class="leise">${esc(S.fsKoppelnText)}</p>`}`; };
  const fsAnbinden = (k, g) => {
    k.querySelectorAll("[data-fs]").forEach((b) => { b.onclick = (e) => {
      const a = b.dataset.fs;
      if (a === "koppeln") melden(T.pl.sa.fsKoppelnLaeuft);
      aktion(e.target, async () => { await senden(`/api/player/${g.id}/samsung`, { aktion: a }); P = await holenP(); listeZeichnen(); },
        a === "koppeln" ? T.pl.sa.fsGekoppelt : T.pl.sa.fsGesendet);
    }; });
    const auto = k.querySelector("[data-fs-auto]");
    if (auto) auto.onchange = () => aktion(auto, async () => { await senden(`/api/player/${g.id}/samsung`, { aktion: "auto", wert: auto.checked }); P = await holenP(); });
  };
  const browserAnbinden = (k, g) => {
    if (g.fs) fsAnbinden(k, g);
    if (k.querySelector("[data-kopieren]")) k.querySelector("[data-kopieren]").onclick = async (e) => {
      const f = k.querySelector("[data-link]");
      f.select();
      try { await navigator.clipboard.writeText(f.value); } catch (_) { document.execCommand("copy"); }
      e.target.textContent = T.pl.br.kopiert;
      setTimeout(() => { e.target.textContent = T.pl.br.kopieren; }, 2000);
    };
    k.querySelector("[data-speichern]").onclick = (e) => aktion(e.target, async () => {
      await senden(`/api/player/${g.id}/aendern`, { name: k.querySelector("[name=name]").value, tv: k.querySelector("[name=tv]").value });
      P = await holenP(); listeZeichnen();
    });
    k.querySelector("[data-link-neu]").onclick = (e) => {
      if (!confirm(T.pl.br.neuFrage)) return;
      aktion(e.target, async () => { await senden(`/api/player/${g.id}/link-neu`); P = await holenP(); listeZeichnen(); }, T.pl.br.neuOk);
    };
    k.querySelector("[data-entfernen]").onclick = (e) => {
      if (!confirm(T.pl.entfernenFrage(g.name))) return;
      aktion(e.target, async () => { await senden(`/api/player/${g.id}/entfernen`); P = await holenP(); geraetOffen = null; zeichnen(); });
    };
  };
  // Fernverwaltung (seit 0.43): letzte Meldung live und was an den Player ging – gesendet → abgeholt → Ergebnis
  const jetztS = () => (P.jetzt || Date.now() / 1000) + (Date.now() - (P._geholt || Date.now())) / 1000;
  const dauer = (s) => { s = Math.max(0, Math.round(s)); return s < 90 ? `${s} s` : s < 5400 ? `${Math.round(s / 60)} min` : `${Math.round(s / 3600)} h`; };
  const vorHtml = (g) => {
    const vor = g.zuletzt_vor + (Date.now() - (P._geholt || Date.now())) / 1000;
    const k = vor <= 30 ? "gut" : vor <= 60 ? "warn" : "schlecht";
    return `<span class="${k}">● ${esc(vor <= 60 ? T.pl.online : T.pl.offline)}</span> <span class="leise">${esc(T.pl.vor(dauer(vor)))}</span>`;
  };
  const fvOffen = new Set(), fvStand = new WeakMap();
  const fvUhr = (ts) => ts ? new Date(ts * 1000).toLocaleTimeString(ORT(), { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "";
  const fvTag = (ts) => { const d = new Date(ts * 1000); return d.toDateString() === new Date().toDateString() ? fvUhr(ts)
    : d.toLocaleString(ORT(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }); };
  const fvWert = (was, w) => was === "anzeige_modus" ? T.pl.fv.modus[w] || w : was === "drehung" ? `${w}°` : was === "aufloesung" ? T.pl.a[w] || w
    : was === "lautstaerke" ? `${w} %` : was === "hwdec" ? T.pl.hw[w] || w : was === "schreibschutz" ? (w ? T.pl.fv.an : T.pl.fv.aus)
    : was === "tv" ? ((E.fernseher.find((t) => t.id === w) || {}).name || w || "–") : String(w ?? "–");
  const fvWas = (e) => e.art === "befehl" ? T.pl.b[e.was] || e.was : e.art === "wlan" ? `${T.pl.fv.e.wlan} ${T.pl.zitat(e.wert)}`
    : `${T.pl.fv.e[e.was] || e.was}: ${fvWert(e.was, e.alt)} → ${fvWert(e.was, e.wert)}`;
  const fvOffenE = (e) => !e.fertig;
  const fvKopf = (g) => {
    const n = g.verlauf.filter(fvOffenE).length;
    if (n) return `<span class="warn">· ${esc(T.pl.fv.unterwegs(n))}</span>`;
    const e = g.verlauf[0];
    if (!e) return "";
    const z = e.ok === true ? `<span class="gut">✓</span>` : e.ok === false ? `<span class="schlecht">✗</span>` : "–";
    return `<span class="leise">· ${esc(T.pl.fv.zuletzt(fvWas(e), fvTag(e.gesendet)))}</span> ${z}`;
  };
  const fvStufe = (e) => {
    const jetzt = jetztS();
    if (!e.abgeholt && !e.fertig) return jetzt - e.gesendet > 120 ? `<span class="warn">⚠ ${esc(T.pl.fv.offline)}</span>` : `<span class="warn">… ${esc(T.pl.fv.wartet)}</span>`;
    const ab = e.abgeholt ? `<span class="leise">${esc(T.pl.fv.abgeholt(dauer(e.abgeholt - e.gesendet)))}</span>` : "";
    const h = e.hinweis ? ` (${esc(T.pl.fv.h[e.hinweis] || e.hinweis)})` : "";
    if (!e.fertig) return `${ab} → <span class="warn">${esc(T.pl.fv.umsetzen)}</span>`;
    if (e.ok === null) return `<span class="leise">${ab ? ab + " → " : ""}${esc(T.pl.fv.h[e.hinweis] || e.hinweis || "–")}</span>`;
    if (e.ok === false) return `${ab} → <span class="schlecht">✗ ${esc(T.pl.fv.fehler)}</span>${h}`;
    const text = e.was === "anzeige_modus" ? T.pl.fv.modusOk(fvWert(e.was, e.hinweis === "nur_stream" ? "stream" : e.wert))
      : e.art === "einstellung" && e.was !== "schreibschutz" ? T.pl.fv.uebernommen : T.pl.fv.ok;
    return `${ab} → <span class="gut">✓ ${esc(text)}</span>${e.hinweis === "nur_stream" ? h : ""}`;
  };
  const fvListe = (g) => {
    const zeilen = g.verlauf.map((e) => ({ t: e.gesendet, html: `<b>${esc(fvWas(e))}</b> <span class="leise">${esc(e.wer === "auto" ? T.pl.fv.auto : e.wer)}</span> – ${fvStufe(e)}` }));
    for (const x of g.fernwartung_protokoll || [])
      zeilen.push({ t: x.start, html: `<b>${esc(T.pl.fv.terminal)}</b> <span class="leise">${esc(x.wer)}</span> – ${dauer(x.ende - x.start)} · ${esc(T.pl.fw.gruende[x.grund] || x.grund)}` });
    if (g.terminal) zeilen.push({ t: g.terminal.start, html: `<b>${esc(T.pl.fv.terminal)}</b> <span class="leise">${esc(g.terminal.wer)}</span> – <span class="warn">${esc(T.pl.fv.laeuft)}</span>` });
    zeilen.sort((a, b) => b.t - a.t);
    return zeilen.length ? `<ul class="fv-liste">${zeilen.map((z) => `<li><span class="leise">${esc(fvTag(z.t))}</span> ${z.html}</li>`).join("")}</ul>`
      : `<p class="leise">${esc(T.pl.fv.leer)}</p>`;
  };
  // jede Sekunde: Alter der Meldung und offene Einträge nachführen, ohne die Karte neu zu zeichnen
  const fvTicken = () => {
    for (const g of P.geraete) {
      const k = inhalt.querySelector(`[data-g="${g.id}"]`);
      if (!k) continue;
      const v = k.querySelector("[data-vor]");
      if (v && g.zuletzt_vor != null) v.innerHTML = vorHtml(g);
      for (const [sel, html] of [["[data-fv-kopf]", fvKopf(g)], ["[data-fv-liste]", fvListe(g)]]) {
        const x = k.querySelector(sel);
        if (x && fvStand.get(x) !== html) { x.innerHTML = html; fvStand.set(x, html); }
      }
    }
  };
  // Offline-Kopie (seit 0.51): was der Player meldet – belegter Platz, Grenze (Einstellung oder Größe seiner Partition), Stand
  const offlineText = (o) => {
    if (!P.offline_mb) return T.pl.offlineAus;
    if (!o.bereit) return o.grund === "kein_speicher" ? T.pl.offlineKeinSpeicher : T.pl.offlineFehler;
    const max = Math.min(P.offline_mb, o.platz ? Math.floor(o.platz / 1048576) : P.offline_mb);
    const teile = [T.pl.offlineStand(Math.round(o.bytes / 1048576).toLocaleString(ORT()), max.toLocaleString(ORT())),
      o.fehlt ? T.pl.offlineFehlt(o.fehlt) : o.ausgelassen ? T.pl.offlineAusgelassen(o.ausgelassen) : o.dateien ? T.pl.offlineVoll : ""];
    if (o.fehlt && o.ausgelassen) teile.push(T.pl.offlineAusgelassen(o.ausgelassen));
    if (o.offline) teile.push("⚠ " + T.pl.offlineLaeuft);
    return teile.filter(Boolean).join(" · ");
  };
  const karte = (g) => {
    if (g.modell === "browser") return karteBrowser(g);
    const pc = g.modell === "pc";
    const b = g.bericht || {}, v = b.video || {};
    const ort = ORT();
    const zeit = (ts) => ts ? new Date(ts * 1000).toLocaleString(ort, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
    const uhr = (e) => e.ts ? new Date(e.ts * 1000).toLocaleTimeString(ort, { hour: "2-digit", minute: "2-digit" }) : e.zeit;
    const status = g.zuletzt_vor != null ? `<span data-vor="${g.id}">${vorHtml(g)}</span>`
      : g.zuletzt ? `<span class="schlecht">● ${esc(T.pl.offline)}</span> <span class="leise">${esc(T.pl.zuletzt(zeit(g.zuletzt)))}</span>`
      : `<span class="leise">● ${esc(T.pl.nieGesehen)}</span>`;
    const netz = b.netz ? (T.pl.netzArt[b.netz] || b.netz) + (b.ssid ? " " + T.pl.zitat(b.ssid) : "") + (b.signal != null ? ` ${b.signal} %` : "") : "–";
    const zeilen = g.zuletzt ? [[T.pl.modell, b.modell + (b.ram_mb > 0 ? " · " + (pc ? (Math.round(b.ram_mb / 102.4) / 10).toLocaleString(ORT()) + " GB" : ramNenn(b.ram_mb)) : "")], [T.pl.ip, g.ip], [T.pl.netz, netz],
      [T.pl.hdmi, b.hdmi ? (b.tv_name || "HDMI") + (b.ausgang ? ` (${b.ausgang})` : "") : T.pl.keinHdmi],
      [T.pl.video, b.modus_ist === "direkt" ? T.pl.direktModus : v.codec ? `${v.codec} ${v.breite}×${v.hoehe}${v.hwdec && v.hwdec !== "no" ? " · " + v.hwdec : ""}` : (T.pl.zustand[b.zustand] || b.zustand || "–") + (b.zustand_text ? ` – ${b.zustand_text}` : "")],
      [T.pl.temp, b.temperatur ? b.temperatur + " °C" : "–"], [T.pl.version, b.version], [T.pl.netzwerke, (b.netze || []).join(", ") || "–"],
      [T.pl.update, b.letztes_update ? zeit(b.letztes_update.zeit) + (b.letztes_update.ok ? "" : " – " + T.pl.fehlgeschlagen) : "–"]] : [];
    if (g.offline && g.zuletzt && b.modus_ist === "direkt") zeilen.push([T.pl.offlineZeile, offlineText(g.offline)]);   // seit 0.51
    if (g.fern) {                         // anderer Standort (seit 0.41)
      const f = b.fern || {};
      zeilen.push([T.fern.zeile, f.fehler ? "⚠ " + (T.fern.fehler[f.fehler] || f.fehler) : f.ip ? `${f.ip}${f.weg ? " · " + (f.weg === "direkt" ? T.fern.direkt : T.fern.relay(f.weg.replace(/^relay:/, ""))) : ""}`
        : g.fern.ip ? g.fern.ip : T.fern.wartet]);
    }
    return `<div class="karte" data-g="${g.id}"><h2>${esc(g.name)} <small>${status}</small></h2>${geraetNav(g)}
      <div class="g-teil" data-teil="uebersicht">${g.online ? `<p><b>${esc(T.pl.zustand[b.zustand] || b.zustand || "")}</b>${b.zustand === "stream_fehler" && b.zustand_text ? ` – ${esc(b.zustand_text)}` : ""}</p>` : ""}
      ${hinweiseHtml(g)}
      ${g.wlan_offen && !g.verlauf.some((e) => e.art === "wlan" && !e.fertig) ? `<p class="warn">${esc(T.pl.wlanOffen(g.wlan_offen))}</p>` : ""}
      ${g.fern && b.fern && b.fern.url && !b.fern.ip ? `<div class="zeile"><a class="knopf haupt" href="${esc(b.fern.url)}" target="_blank" rel="noopener">${esc(T.fern.freigeben)}</a></div><p class="leise">${esc(T.fern.freigebenText)}</p>` : ""}
      ${g.fern && b.fern && b.fern.ohne_tag ? `<p class="warn">⚠ ${esc(T.fern.ohneTag)}</p>` : ""}
      ${g.bild ? `<p><img src="" data-bild="${g.id}" alt="${esc(T.pl.bildAlt(zeit(g.bild)))}" title="${esc(T.pl.bildAlt(zeit(g.bild)))}" class="pl-bild"></p>` : ""}
      ${zeilen.length ? `<div class="tabelle-rahmen"><table class="tabelle">${zeilen.map(([k, w]) => `<tr><td class="leise">${esc(k)}</td><td>${esc(w ?? "–")}</td></tr>`).join("")}</table></div>` : ""}
      ${pc ? `<p class="leise">${esc(T.pl.pc.live)}</p>` : ""}
      <div class="zeile">${["bild", "erkennen", "cec_an", "cec_aus", "player_neu", "neustart", "systemupdate", "protokoll"].filter((a) => !pc || (a !== "systemupdate" && (b.cec || !a.startsWith("cec")))).map((a) =>
        `<button class="knopf" data-befehl="${a}" title="${esc(T.pl.bText[a] || "")}">${esc(pc && a === "neustart" ? T.pl.pc.neustart : T.pl.b[a])}</button>`).join("")}
        ${g.protokoll ? `<button class="knopf" data-protokoll>${esc(T.pl.protokollZeigen)}</button>` : ""}</div>
      ${g.online ? (g.fernwartung ? `<div class="zeile"><button class="knopf haupt" data-terminal title="${esc(T.pl.fw.knopfText)}"><span class="mdi mdi-console"></span> ${esc(T.pl.fw.knopf)}</button>
        ${g.terminal ? `<span class="warn">${esc(T.pl.fw.laeuft(zeit(g.terminal.start), g.terminal.wer))}</span>` : ""}</div>`
        : `<p class="leise">${esc("fernwartung" in b ? T.pl.fw.aus : T.pl.fw.alt)}</p>`) : ""}
      </div><div class="g-teil" data-teil="fern">
      <details class="erweitert" data-fv="${g.id}" open><summary>${esc(T.pl.fv.titel)} <span data-fv-kopf>${fvKopf(g)}</span></summary>
        <p class="leise">${esc(T.pl.fv.text)}</p><div data-fv-liste>${fvListe(g)}</div></details>
      <pre data-log hidden class="pl-log"></pre></div>
      <div class="g-teil" data-teil="einst">
        <div class="zeile"><label>${esc(T.pl.name)}</label><input type="text" name="name" maxlength="40" value="${esc(g.name)}"></div>
        <div class="zeile"><label>${esc(T.pl.tv)}</label><select name="tv">${tvOpt(g.tv)}</select>${oeffnenKnopf("fernseher", "tv")}</div>
        <div class="zeile"><label>${esc(T.pl.modell)}</label><select name="modell">${opt(["pi45", "pi3", "pc"], g.modell, MT())}</select></div>${pc ? "" : `<p class="leise">${esc(T.pl.ram)}</p>`}
        <div class="zeile"><label>${esc(T.pl.drehung)}</label><select name="drehung">${opt([0, 90, 180, 270], g.drehung, { 0: "0°", 90: "90°", 180: "180°", 270: "270°" })}</select></div>
        <div class="zeile"><label>${esc(T.pl.aufloesung)}</label><select name="aufloesung">${opt(["auto", "720", "1080", "2160"], g.aufloesung, T.pl.a)}</select></div>
        <div class="zeile"><label>${esc(T.pl.lautstaerke)}</label><input type="number" name="lautstaerke" min="0" max="100" value="${g.lautstaerke}"></div>
        <div class="zeile"><label><input type="checkbox" name="cec_zeitplan" ${g.cec_zeitplan ? "checked" : ""}> ${esc(T.pl.cec)}</label></div><p class="leise">${esc(T.pl.cecText)}</p>
        <div ${pc ? "hidden" : ""}><div class="zeile"><label><input type="checkbox" name="schreibschutz" ${g.schreibschutz ? "checked" : ""}> ${esc(T.pl.schreibschutz)}</label></div><p class="leise">${esc(T.pl.schreibschutzText)}</p>
        <div class="zeile"><label>${esc(T.pl.systemupdate)}</label><select name="systemupdate">${opt(["woechentlich", "aus"], g.systemupdate, T.pl.su)}</select></div></div>
        <div class="zeile"><label>${esc(T.pl.hwdec)}</label><select name="hwdec">${opt(["auto", "aus"], g.hwdec, T.pl.hw)}</select></div>
        <div class="zeile" data-anzeige ${g.modell === "pi3" ? "hidden" : ""}><label>${esc(T.pl.anzeige)}</label><select name="anzeige_modus">${opt(["stream", "direkt"], g.anzeige_modus || "stream", T.pl.am)}</select></div>
        <p class="leise" data-anzeige ${g.modell === "pi3" ? "hidden" : ""}>${esc(T.pl.anzeigeText)}</p>
        <p class="warn" data-stream-cpu hidden>⚠ ${esc(T.pl.streamCpu)}</p>
        <p class="warn" data-stream-aus hidden>⚠ ${esc(T.pl.streamAus)} <a href="#zustand">${esc(T.bereiche.system)} → ${esc(T.reiter.zustand)}</a></p>
        <div class="zeile"><button class="knopf haupt" data-speichern>${esc(T.speichern)}</button></div>
      ${erweitert(T.pl.wlanAendern, `<p class="leise">${esc(T.pl.wlanAendernText)}</p>
        ${plNetz("w" + g.id, P.wlan, false)}<div class="zeile"><button class="knopf" data-wlan-senden>${esc(T.pl.wlanSenden)}</button></div>`, ` data-wlan`)}
      ${erweitert(T.pl.imageNeu, `<p class="leise">${esc(T.pl.imageNeuText)}</p>
        ${plNetz("i" + g.id, P.wlan, true)}${fwBox("plIFw" + g.id, g.fernwartung)}${fernBox(P, "plIFern" + g.id, !!g.fern)}${pc ? formWahl("plIForm" + g.id) : ""}<div class="zeile"><button class="knopf" data-image-laden ${bereitFuer(g.modell) ? "" : "disabled"}>${esc(T.pl.erstellen)}</button>
        </div>`, ` data-image`)}</div>
      ${geraetEnde(g)}</div>`;
  };
  // seit 0.66 (UI-Regel Punkt 2): Reiter je Gerät und unten Verlauf + Entfernen mit Verwendung
  const G_TEILE = (g) => g.modell === "browser" ? ["uebersicht", "einst", "verlauf"] : ["uebersicht", "fern", "einst", "verlauf"];
  const geraetNav = (g) => reiterLeiste("gzu", G_TEILE(g), (x) =>
    ({ uebersicht: T.ding.uebersicht, fern: T.ding.fernverwaltung, einst: T.ding.einstellungen, verlauf: T.ding.verlauf }[x]));
  const kanalName = (id) => (E.fernseher.find((t) => t.id === id) || {}).name || id;
  const geraetEnde = (g) => `<div class="g-teil" data-teil="verlauf"><div data-verlauf></div></div>
      <div class="loeschen"><p class="leise">${esc(g.tv ? T.ding.verwendetVon(T.ding.zeigt(kanalName(g.tv))) : T.ding.nichtVerwendet)}</p>
        <button class="knopf gefahr" data-entfernen>${esc(T.pl.entfernen)}</button></div>`;
  const statusKlar = (g) => g.online ? T.ding.online : g.zuletzt
    ? T.ding.offlineSeit(new Date(g.zuletzt * 1000).toLocaleString(ORT(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })) : T.ding.nieGesehen;
  let suche = "", PZ = {};
  holen("/api/protokoll").then((d) => { PZ = d.zuletzt || {}; if (!geraetOffen && aktiv === "player") listeZeichnen(); }).catch(() => {});
  const tabelleZeichnen = (ziel) => {
    const l = P.geraete.filter((g) => !suche || (g.name + " " + kanalName(g.tv)).toLowerCase().includes(suche.toLowerCase()));
    ziel.innerHTML = !P.geraete.length ? `<p class="leise">${esc(T.pl.keine)}</p>` : `<div class="zeile"><input type="search" id="plSuche" placeholder="${esc(T.ding.suchen)}" aria-label="${esc(T.ding.suchen)}" value="${esc(suche)}"></div>
      ${l.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(T.ding.name)}</th><th>${esc(T.ding.status)}</th><th>${esc(T.ding.verwendung)}</th>
        <th>${esc(T.ding.zuletzt)}</th><th></th></tr></thead><tbody>${l.map((g) => `<tr><td><b>${esc(g.name)}</b><br><span class="leise">${esc(g.plattform ? `${g.geraet_typ || "Browser"} (${T.pl.sa.perCode})` : MT()[g.modell] || g.modell)}</span></td>
          <td class="${g.online ? "gut" : g.zuletzt ? "schlecht" : "leise"}">${esc(statusKlar(g))}${g.hinweise.length ? `<br><span class="warn">⚠ ${esc(T.pl.h[g.hinweise[0]] || g.hinweise[0])}</span>` : ""}</td>
          <td>${esc(g.tv ? kanalName(g.tv) : T.ding.keinKanal)}</td><td class="leise">${esc(zuletztText(PZ, "geraet:" + g.id))}</td>
          <td><button class="knopf" data-goeffnen="${g.id}">${esc(T.ding.oeffnen)}</button></td></tr>`).join("")}</tbody></table></div>`
        : `<p class="leise">${esc(T.ding.keine)}</p>`}`;
    const f = ziel.querySelector("#plSuche");
    if (f) f.oninput = () => { suche = f.value; tabelleZeichnen(ziel); const n = ziel.querySelector("#plSuche"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); };
    ziel.querySelectorAll("[data-goeffnen]").forEach((b) => { b.onclick = () => { geraetOffen = b.dataset.goeffnen; geraetTeil = "uebersicht"; zeichnen(); }; });
  };
  const reiterSetzen = (k, g) => {
    if (!G_TEILE(g).includes(geraetTeil)) geraetTeil = "uebersicht";
    k.querySelectorAll(".g-teil").forEach((d) => { d.hidden = d.dataset.teil !== geraetTeil; });
    reiterMarkieren(k, "gzu", geraetTeil);
    if (geraetTeil === "verlauf") verlaufZeichnen(k.querySelector("[data-verlauf]"), "geraet:" + g.id).catch(() => {});
  };
  const bilderLaden = () => inhalt.querySelectorAll("img[data-bild]").forEach(async (i) => {
    try {
      const roh = await dienstBinaer.get(`/api/player/${i.dataset.bild}/bild`, { t: Date.now() }, { "X-SignageCast": "1" });
      const png = roh && roh[0] === 0x89 && roh[1] === 0x50;          // Direktmodus: PNG (grim ohne JPEG, seit 0.36)
      i.src = URL.createObjectURL(new Blob([roh], { type: png ? "image/png" : "image/jpeg" }));
    }
    catch (_) { i.remove(); }
  });
  // seit 0.70: Geräte, die gerade einen Code zeigen – Annehmen (Code vergleichen) oder Ablehnen. Neu gezeichnet nur, wenn
  // sich die Liste ändert und niemand gerade tippt.
  let wartetStand = "";
  const wartetZeichnen = () => {
    const ziel = $("#plWartet");
    if (!ziel) return;
    const l = P.wartend || [], st = l.map((w) => w.kennung).join(",");
    if (st === wartetStand || ziel.querySelector(":focus")) return;
    wartetStand = st;
    const tv0 = E.fernseher[0] ? E.fernseher[0].id : "";
    ziel.innerHTML = l.map((w) => `<div class="karte wartet" data-k="${esc(w.kennung)}"><h3>🔔 ${esc(T.pl.wa.titel)}</h3>
      <p>${esc(w.modell || "?")} · ${esc(w.ip || "")} · ${esc(T.pl.wa.code)} <b class="code">${esc(w.code.slice(0, 3) + " " + w.code.slice(3))}</b></p>
      <p class="leise">${esc(T.pl.wa.vergleichen)}</p>
      <div class="zeile"><label>${esc(T.pl.name)}</label><input type="text" data-name maxlength="40" value="${esc(w.modell || "")}"></div>
      <div class="zeile"><label>${esc(T.pl.tv)}</label><select data-tv>${tvOpt(tv0)}</select></div>
      <div class="zeile"><button class="knopf haupt" data-an>${esc(T.pl.wa.annehmen)}</button><button class="knopf" data-ab>${esc(T.pl.wa.ablehnen)}</button></div></div>`).join("");
    ziel.querySelectorAll("[data-k]").forEach((k) => {
      const w = l.find((x) => x.kennung === k.dataset.k);
      k.querySelector("[data-an]").onclick = (e) => aktion(e.target, async () => {
        await senden("/api/player/koppeln", { kennung: w.kennung, code: w.code, name: k.querySelector("[data-name]").value || w.modell, tv: k.querySelector("[data-tv]").value });
        P = await holenP(); wartetStand = ""; wartetZeichnen(); listeZeichnen();
      }, T.pl.wa.angenommen);
      k.querySelector("[data-ab]").onclick = (e) => aktion(e.target, async () => {
        await senden("/api/player/ablehnen", { kennung: w.kennung }); P = await holenP(); wartetStand = ""; wartetZeichnen();
      }, T.pl.wa.abgelehnt);
    });
  };
  const listeZeichnen = () => {
    wartetZeichnen();
    const ziel = $("#plListe");
    if (!ziel) return;
    const offen = P.geraete.find((g) => g.id === geraetOffen);
    if (!offen) { geraetOffen = null; tabelleZeichnen(ziel); return; }
    ziel.innerHTML = karte(offen);
    ziel.querySelectorAll("details[data-fv]").forEach((d) => { d.ontoggle = () => { if (d.open) fvOffen.add(d.dataset.fv); else fvOffen.delete(d.dataset.fv); }; });
    bilderLaden();
    for (const g of [offen]) {
      const k = ziel.querySelector(`[data-g="${g.id}"]`);
      reiterAnbinden(k, "gzu", (x) => { geraetTeil = x; reiterSetzen(k, g); });
      reiterSetzen(k, g);
      stimmungAnbinden(k, g);
      if (g.modell === "browser") { browserAnbinden(k, g); continue; }
      const wlanLesen = plNetzAnbinden(k, "w" + g.id), imageLesen = plNetzAnbinden(k, "i" + g.id);
      k.querySelectorAll("[data-befehl]").forEach((b) => { b.onclick = (e) => aktion(e.target, async () => {
        await senden(`/api/player/${g.id}/befehl`, { art: b.dataset.befehl }); fvOffen.add(g.id); P = await holenP(); listeZeichnen(); }, T.pl.befehlOk); });
      const term = k.querySelector("[data-terminal]");
      if (term) term.onclick = () => terminalOeffnen(g);
      const log = k.querySelector("[data-protokoll]");
      if (log) log.onclick = (e) => aktion(e.target, async () => {
        const p = k.querySelector("[data-log]"); p.textContent = await dienst.get(`/api/player/${g.id}/protokoll`, {}, KOPF); p.hidden = false; p.scrollTop = p.scrollHeight; }, null);
      k.querySelector("[data-speichern]").onclick = (e) => aktion(e.target, async () => {
        const w = (n) => k.querySelector(`[name=${n}]`);
        await senden(`/api/player/${g.id}/aendern`, { name: w("name").value, tv: w("tv").value, modell: w("modell").value, drehung: Number(w("drehung").value),
          aufloesung: w("aufloesung").value, lautstaerke: Number(w("lautstaerke").value), cec_zeitplan: w("cec_zeitplan").checked,
          schreibschutz: w("schreibschutz").checked, systemupdate: w("systemupdate").value, hwdec: w("hwdec").value,
          anzeige_modus: w("modell").value === "pi3" ? "stream" : w("anzeige_modus").value });
        fvOffen.add(g.id); P = await holenP(); listeZeichnen();
      });
      // seit 0.69: Server ohne Grafik – Hinweis, sobald dieses Gerät den Stream nimmt (Pi 3 immer)
      const streamCpu = () => { const stream = k.querySelector("[name=modell]").value === "pi3" || k.querySelector("[name=anzeige_modus]").value === "stream";
        k.querySelector("[data-stream-cpu]").hidden = !P.ohne_grafik || !stream || E.streammodus === false;
        k.querySelector("[data-stream-aus]").hidden = !stream || E.streammodus !== false; };   // seit 0.86: Streammodus ausgeschaltet
      k.querySelector("[name=modell]").onchange = (e) => { k.querySelectorAll("[data-anzeige]").forEach((x) => { x.hidden = e.target.value === "pi3"; }); streamCpu(); };
      k.querySelector("[name=anzeige_modus]").onchange = streamCpu; streamCpu();
      k.querySelector("[data-wlan-senden]").onclick = (e) => aktion(e.target, async () => {
        await senden(`/api/player/${g.id}/wlan`, { wlan: wlanLesen() }); fvOffen.add(g.id); P = await holenP(); listeZeichnen(); }, T.pl.wlanGesendet);
      k.querySelector("[data-image-laden]").onclick = (e) => aktion(e.target, async () => {
        const fo = k.querySelector(`#plIForm${g.id}`);
        const fe = k.querySelector(`#plIFern${g.id}`);
        const d = await senden(`/api/player/${g.id}/image`, { wlan: imageLesen(), fernwartung: k.querySelector(`#plIFw${g.id}`).checked, fern: !!(fe && fe.checked), form: fo ? fo.value : "gz", server: P.server || P.server_auto || `http://${location.hostname}:${P.webhook_port}` });
        plHerunterladen(d.kennung, d.datei); }, T.pl.laedtHerunter);
      k.querySelector("[data-entfernen]").onclick = (e) => {
        if (!confirm(T.pl.entfernenFrage(g.name))) return;
        aktion(e.target, async () => { const r = await senden(`/api/player/${g.id}/entfernen`); P = await holenP(); geraetOffen = null; zeichnen(); fernAntwort(r); }, g.fern ? null : undefined);
      };
    }
  };
  // alle 10 s auffrischen – nicht, solange jemand in einer Karte tippt oder ein Formular offen ist
  // seit 0.43: jede Sekunde „vor X s“ und die Fernverwaltung nachführen; abfragen alle 10 s, solange etwas unterwegs ist alle 3 s
  let holt = false, versucht = 0;           // letzter Versuch – auch ein gescheiterter (sonst jede Sekunde, Audit B19)
  const beobachten = () => {
    clearInterval(timer);
    timer = setInterval(async () => {
      if (aktiv !== seite || holt) return;
      fvTicken();
      const unterwegs = P.geraete.some((g) => (g.verlauf || []).some(fvOffenE));
      if (Date.now() - Math.max(P._geholt || 0, versucht) < (laedt() ? 2000 : unterwegs || (P.wartend || []).length ? 3000 : 10000)) return;
      const alt = laedt();
      holt = true; versucht = Date.now();
      try { P = await holenP(); } finally { holt = false; }
      if (einrichten && (alt || laedt())) {
        $("#plBasis").innerHTML = basisText(false);
        $("#plBasisPc").innerHTML = basisText(true);
        if (alt && !laedt()) zeichnen();
      }
      const w = $("#plWartend");
      if (w) w.textContent = wartendText();
      wartetZeichnen();
      if (!inhalt.querySelector("#plListe :focus, #plListe details[open]:not([data-fv]), #plListe pre:not([hidden]), #plListe .geaendert, #plListe .g-teil[data-teil=einst]:not([hidden]), #plListe .g-teil[data-teil=verlauf]:not([hidden])")) listeZeichnen();
      else fvTicken();
    }, 1000);
  };
  zeichnen();
  beobachten();
}

