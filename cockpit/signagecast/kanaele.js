// SignageCast – Verwaltung: Übersicht, Kanäle, Durchsage-Pult und Durchsage/Notfall.
// Teil der Verwaltung (seit 0.72.2 aus tv.js herausgelöst, Inhalt unverändert). Klassisches Skript ohne Module:
// alle Teile teilen sich die globalen Namen; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
// ---------- Übersicht ----------
// Einrichtungs-Assistent (seit 0.17): nur bei Neuinstallation (assistent_fertig = false); jeder Schritt speichert sofort
let asWeg = "browser";   // Schritt 4 (seit 0.44): Browser, Raspberry Pi oder PC
async function assistent(inhalt, n = 1) {
  const fertig = async (ziel = "uebersicht") => { E = (await senden("/api/einstellungen", { assistent_fertig: true })).einstellungen; zeigeSeite(ziel); };
  const kopf = `<h2>${esc(T.as.titel)}</h2><p class="leise">${esc(T.as.schritt(n))}</p>`;
  const fuss = (weiter = true, ueber = false) => `<div class="zeile">${n > 1 ? `<button class="knopf" id="asZur">${esc(T.as.zurueck)}</button>` : ""}
    ${ueber ? `<button class="knopf" id="asUeber">${esc(T.as.ueberspringen)}</button>` : ""}
    ${weiter ? `<button class="knopf haupt" id="asWeiter">${esc(T.as.weiter)}</button>` : ""}</div>
    ${n < 5 ? `<p class="leise"><a href="#" id="asSpaeter">${esc(T.as.spaeter)}</a></p>` : ""}`;
  const geh = (m) => assistent(inhalt, m);
  if (n === 1) {
    inhalt.innerHTML = `<div class="karte assistent">${kopf}<p>${esc(T.as.sprache)}</p>
      <div class="zeile"><select id="asSprache"><option value="de">Deutsch</option><option value="en">English</option></select></div>${fuss()}</div>`;
    $("#asSprache").value = E.sprache || "de";
    $("#asSprache").onchange = async () => { E = (await senden("/api/einstellungen", { sprache: $("#asSprache").value })).einstellungen;
      T = TEXTE[E.sprache] || TEXTE.de; reiterZeichnen(); hinweiseZeichnen(); geh(1); };
    $("#asWeiter").onclick = () => geh(2);
  } else if (n === 2) {
    inhalt.innerHTML = `<div class="karte assistent">${kopf}<p>${esc(T.as.ort)}</p>
      <div class="zeile"><input type="text" id="asOrt" data-frei placeholder="${esc(T.ortSuche)}" value="${esc(E.standort.name || "")}">
        <button class="knopf" id="asSuchen">${esc(T.suchen)}</button></div><div id="asOrte"></div>
      <p class="leise" id="asStand">${E.standort.name ? esc(E.standort.name) + " · " : ""}${E.standort.breite} / ${E.standort.laenge}</p>${fuss()}</div>`;
    const suchen = (e) => aktion(e.target, async () => {
      const r = await holen("/api/ort/suche?q=" + encodeURIComponent($("#asOrt").value));
      if (!r.ok) throw new Error(r.fehler);
      const ziel = $("#asOrte"); ziel.innerHTML = "";
      for (const o of r.orte.slice(0, 6)) {
        const z = el(`<div class="zeile eintrag"><span>${esc(o.name)}</span><button class="knopf haupt">${esc(T.uebernehmen)}</button></div>`);
        z.querySelector("button").onclick = (ev) => aktion(ev.target, async () => {
          E = (await senden("/api/einstellungen", { standort: { breite: o.breite, laenge: o.laenge, name: o.name.split(",")[0] } })).einstellungen;
          geh(3);
        }, T.ortGesetzt);
        ziel.appendChild(z);
      }
    }, null);
    $("#asSuchen").onclick = suchen;
    $("#asOrt").onkeydown = (e) => { if (e.key === "Enter") suchen({ target: $("#asSuchen") }); };
    $("#asWeiter").onclick = () => geh(3);
  } else if (n === 3) {
    inhalt.innerHTML = `<div class="karte assistent">${kopf}<p>${esc(T.as.ha)}</p>
      <div class="zeile"><label>${esc(T.haUrl)}</label><input type="url" id="asHa" data-frei placeholder="http://homeassistant.local:8123" value="${esc(E.ha.url)}"></div>
      <p id="asHaErg"></p>${fuss(true, true)}</div>`;
    $("#asWeiter").onclick = (e) => aktion(e.target, async () => {
      const url = $("#asHa").value.trim();
      if (!url) return geh(4);
      E = (await senden("/api/einstellungen", { ha: { url } })).einstellungen; ENTITAETEN = null;
      const r = await holen("/api/ha/test");
      if (r.ok) return geh(4);
      $("#asHaErg").innerHTML = `<span class="schlecht">${esc(T.haFehler[r.code] ? T.haFehler[r.code] : r.fehler)}</span> – ${esc(T.as.ueberspringen)}?`;
    }, null);
  } else if (n === 4) {
    inhalt.innerHTML = `<div class="karte assistent">${kopf}<p>${esc(T.as.weg)}</p><div class="as-wege">${Object.entries(T.as.wege).map(([k, [titel, text]]) =>
      `<label class="as-weg"><input type="radio" name="asWeg" value="${k}"${k === asWeg ? " checked" : ""}><span><b>${esc(titel)}</b><br><span class="leise">${esc(text)}</span></span></label>`).join("")}</div>${fuss()}</div>`;
    inhalt.querySelectorAll("input[name=asWeg]").forEach((r) => { r.onchange = () => { asWeg = r.value; }; });
    $("#asWeiter").onclick = () => geh(5);
  } else {
    let oben;
    if (asWeg === "browser") {
      const [st, pl] = await Promise.all([holen("/api/ha/einrichtung"), holen("/api/player").catch(() => ({ geraete: [] }))]);
      const t = E.fernseher[0];
      const host = st.eigene_ip || location.hostname;
      const hostUrl = host.includes(":") ? `[${host}]` : host;
      const lokal = !st.eigene_ip && /^(localhost|127\.|\[?::1\]?$)/.test(location.hostname);
      const lokalHtml = lokal ? `<p class="schlecht">${esc(T.as.lokal)}</p>` : "";
      if (pl.ohne_grafik) {           // seit 0.69: ohne Grafik Browser-Gerät im Direktmodus statt Videostream (ein Gerät je Kanal)
        const passt = (x) => x.modell === "browser" && !x.hdmi && x.tv === t.id;
        let g = pl.geraete.find(passt);
        if (!g) {
          const r = await senden("/api/player/neu", { name: T.as.browserName, tv: t.id, modell: "browser" });
          g = (await holen("/api/player")).geraete.find((x) => x.id === r.geraet);
        }
        const basis = pl.server || pl.server_auto || `http://${hostUrl}:${pl.webhook_port}`;
        oben = `<p>${esc(T.as.fertigDirekt)}</p><pre>${esc(basis + g.link_pfad)}</pre>${lokalHtml}<p class="leise">${esc(T.as.ohneGrafik)}</p>`;
      } else {
        const adr = `http://${hostUrl}:${st.stream_port || 8888}/${t.id}`;
        oben = `<p>${esc(T.as.fertig)}</p><pre>${esc(adr)}</pre>${lokalHtml}`;
      }
    } else {
      oben = `<p>${esc(T.as.fertigPlayer)}</p><div class="zeile"><button class="knopf haupt" id="asPlayer">${esc(T.as.zumPlayer)}</button></div>`;
    }
    inhalt.innerHTML = `<div class="karte assistent">${kopf}${oben}<p class="leise">${esc(T.as.fertigText)}</p>
      <p><b>${esc(T.as.mehr)}</b></p><ul class="as-mehr">${Object.entries(T.as.mehrListe).map(([k, t]) => `<li><a href="#" data-ziel="${k}">${esc(t)}</a></li>`).join("")}</ul>
      ${fuss(false)}<div class="zeile"><button class="knopf${asWeg === "browser" ? " haupt" : ""}" id="asLos">${esc(T.as.los)}</button></div></div>`;
    $("#asLos").onclick = (e) => aktion(e.target, () => fertig(), null);
    if ($("#asPlayer")) $("#asPlayer").onclick = (e) => aktion(e.target, () => fertig("einrichten"), null);
    inhalt.querySelectorAll("a[data-ziel]").forEach((a) => { a.onclick = (e) => { e.preventDefault(); aktion(null, () => fertig(a.dataset.ziel), null); }; });
  }
  if ($("#asZur")) $("#asZur").onclick = () => geh(n - 1);
  if ($("#asUeber")) $("#asUeber").onclick = () => geh(n + 1);
  if ($("#asSpaeter")) $("#asSpaeter").onclick = (e) => { e.preventDefault(); aktion(null, () => fertig(), null); };
}

// ---------- Durchsage-Pult (seit 0.19) ----------
// seit 0.65 zwei Teile: "einstellung" (Einstellungen → Durchsage-Pult) und "zugaenge" (Einstellungen → Konten & Zugang)
async function pultSeite(inhalt, teil = "einstellung") {
  const [info, al, grl] = await Promise.all([holen("/api/pult"), holen("/api/alarm"), holen("/api/gruppen").catch(() => ({ gruppen: [] }))]);
  const GRP = grl.gruppen || [];                                    // seit 0.83: Ziele des Aufrufs auch an Kanalgruppen
  const P = JSON.parse(JSON.stringify(E.pult)), A = JSON.parse(JSON.stringify(E.alarm));
  const adresse = `${info.tls && info.tls.an ? "https" : "http"}://${info.eigene_ip || location.hostname}:${info.port}/pult`;   // seit 0.96 https
  const zugaengeHtml = () => `<div class="karte"><h2>${esc(T.reiter.pult)}: ${esc(T.pu.zugaenge)}</h2><p class="leise">${esc(T.pu.zugangText)}</p><pre>${esc(adresse)}</pre>
        ${P.zugaenge.map((z, i) => `<div class="eintrag" data-i="${i}">
          <div class="zeile"><label>${esc(T.pu.name)}</label><input type="text" name="zName" value="${esc(z.name)}"></div>
          <div class="zeile">${E.fernseher.map((t) => `<label><input type="checkbox" name="zTv" value="${esc(t.id)}" ${z.fernseher.includes(t.id) ? "checked" : ""}> ${esc(t.name)}</label>`).join(" ")}</div>
          <div class="zeile"><label><input type="checkbox" name="zAlarm" ${z.alarm ? "checked" : ""}> ${esc(T.pu.darfAlarm)}</label></div>
          <div class="zeile">${["meldung", "layout", "schalten", "aufruf"].map((r) => `<label><input type="checkbox" name="zRecht" value="${r}" ${z[r] ? "checked" : ""}> ${esc(T.pu.recht[r])}</label>`).join(" ")}</div>
          <div class="zeile"><input type="password" name="zPw" placeholder="${esc(T.pu.pwNeu)}" autocomplete="new-password">
            <span class="leise">${esc(z.passwort ? T.pu.pwGesetzt : T.pu.pwFehlt)}</span><button class="knopf gefahr" name="zWeg">${esc(T.pu.entfernen)}</button></div></div>`).join("")}
        <div class="zeile"><button class="knopf" id="zNeu">${esc(T.pu.zugangNeu)}</button><button class="knopf haupt" id="zOk">${esc(T.speichern)}</button></div></div>`;
  // seit 0.83: Aufrufsystem – in dieser Kachel (UI-Regel: vorhandene Kachel erweitern). Ziele = Räume/Schalter mit ihren
  // Kanälen und/oder Kanalgruppen. Namen von Personen gibt es hier nie (nur im Pult, nur im Speicher).
  const AR = T.ar;
  const aufrufHtml = () => { const a = P.aufruf; return `<div class="karte" id="arKarte"><h2>📣 ${esc(AR.titel)}</h2><p class="leise">${esc(AR.text)}</p>
        <div class="zeile"><label>${esc(AR.an)}</label>${schalter("arAn", a.an)}</div>
        <div class="zeile"><label for="arAnzeige">${esc(AR.anzeige)}</label><select id="arAnzeige">${Object.entries(AR.anzeigen).map(([k, v]) => `<option value="${k}" ${k === a.anzeige ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></div>
        <p class="leise">${esc(AR.anzeigeText)}</p>
        <div class="zeile"><label for="arVoll">${esc(AR.vollbild)}</label><input type="number" id="arVoll" min="0" max="30" value="${a.vollbild_s}" class="b80"> <span class="leise">${esc(AR.vollbildText)}</span></div>
        <div class="zeile"><label><input type="checkbox" id="arGong" ${a.gong ? "checked" : ""}> ${esc(T.pu.gong)}</label>
          <label><input type="checkbox" id="arVorlesen" ${a.vorlesen ? "checked" : ""}> ${esc(T.pu.vorlesen)}</label></div>
        <h3>${esc(AR.ziele)}</h3><p class="leise">${esc(AR.zieleText)}</p>
        <div id="arZiele">${a.ziele.map((z, i) => `<div class="eintrag" data-zi="${i}">
          <div class="zeile"><label>${esc(AR.zielName)}</label><input type="text" name="arZName" maxlength="40" value="${esc(z.name)}" placeholder="${esc(AR.zielBeispiel)}">
            <button class="knopf gefahr" name="arZWeg">✕</button></div>
          <div class="zeile">${E.fernseher.map((t) => `<label class="abstand-r"><input type="checkbox" name="arZTv" value="${esc(t.id)}" ${z.fernseher.includes(t.id) ? "checked" : ""}> ${esc(t.name)}</label>`).join("")}</div>
          ${GRP.length ? `<div class="zeile"><span class="leise abstand-r">${esc(T.gr.ziel)}:</span>${GRP.map((g) => `<label class="abstand-r"><input type="checkbox" name="arZGr" value="${esc(g.id)}" ${z.gruppen.includes(g.id) ? "checked" : ""}> ${esc(g.name)}</label>`).join("")}</div>` : ""}</div>`).join("")}</div>
        <div class="zeile"><button class="knopf" id="arZNeu">${esc(AR.zielNeu)}</button></div>
        <p class="leise">${esc(AR.baustein)} ${esc(AR.datenschutz)} <a href="https://github.com/thefrozn/signagecast/blob/main/docs/${E.sprache === "en" ? "CALLING" : "AUFRUF"}.md" target="_blank" rel="noopener">${esc(AR.mehr)}</a></p>
        <div class="zeile"><button class="knopf haupt" id="arOk">${esc(T.speichern)}</button></div></div>`; };
  const aufrufLesen = () => {
    const a = P.aufruf;
    a.an = inhalt.querySelector("[name=arAn]").checked; a.anzeige = $("#arAnzeige").value;
    a.vollbild_s = Math.max(0, Math.min(30, Number($("#arVoll").value) || 0)); a.gong = $("#arGong").checked; a.vorlesen = $("#arVorlesen").checked;
    a.ziele = [...inhalt.querySelectorAll("[data-zi]")].map((el) => { const alt = a.ziele[Number(el.dataset.zi)] || {};
      return { id: alt.id, name: el.querySelector("[name=arZName]").value.trim(),
               fernseher: [...el.querySelectorAll("[name=arZTv]:checked")].map((c) => c.value), gruppen: [...el.querySelectorAll("[name=arZGr]:checked")].map((c) => c.value) }; });
  };
  const zeichnen = () => {
    inhalt.innerHTML = teil === "zugaenge" ? zugaengeHtml() : `<div class="karte"><h2>${esc(T.pu.titel)}</h2><p class="leise">${esc(T.pu.text)}</p><pre>${esc(adresse)}</pre>
        <p class="leise">${esc(T.pu.tonHinweis)}</p><p class="leise"><a href="#zugang">${esc(T.zg.pultVerweis)}</a></p></div>
      <div class="karte"><h2>${esc(T.pu.stimme)}</h2><p class="leise">${esc(T.pu.stimmeText)}</p>
        ${Object.entries(info.stimmen).map(([k, v]) => `<div class="zeile"><label><input type="radio" name="stimme" value="${k}" ${P.stimme === k ? "checked" : ""}>
          ${esc(v.name)} (${esc([T.pu.sprache[v.sprache] || v.sprache, T.pu.art[v.art] || v.art].filter(Boolean).join(", "))})</label><span class="${v.bereit ? "gut" : "leise"}">${esc(v.bereit ? T.pu.geladen : T.pu.nichtGeladen)}</span>
          ${v.bereit ? "" : `<button class="knopf" data-laden="${k}" ${info.laden.laeuft ? "disabled" : ""}>${esc(info.laden.laeuft ? T.pu.laedtGerade : T.pu.laden)}</button>`}</div>`).join("")}
        ${info.laden.fehler ? `<p class="schlecht">${esc(info.laden.fehler)}</p>` : ""}
        <div class="zeile"><label><input type="checkbox" id="puVorlesen" ${P.vorlesen ? "checked" : ""}> ${esc(T.pu.vorlesen)}</label></div>
        <div class="zeile"><label><input type="checkbox" id="puGong" ${P.gong ? "checked" : ""}> ${esc(T.pu.gong)}</label></div>
        <div class="zeile"><label>${esc(T.pu.dauer)}</label><input type="number" id="puDauer" min="10" max="3600" value="${P.dauer_s}"></div></div>
      <div class="karte"><h2>${esc(T.pu.vorlagen)}</h2><p class="leise">${esc(T.pu.vorlagenText)}</p>
        <textarea id="puVorlagen" rows="5" class="breit">${esc(P.vorlagen.join("\n"))}</textarea>
        <div class="zeile"><button class="knopf haupt" id="puOk">${esc(T.speichern)}</button>
          <select id="puProbeTv">${E.fernseher.map((t) => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join("")}</select>
          <button class="knopf" id="puProbe">${esc(T.pu.probe)}</button></div></div>
      ${aufrufHtml()}
      <div class="karte"><h2>⚠ ${esc(T.al.titel)}</h2><p class="leise">${esc(T.al.text)}</p>
        ${al.jetzt ? `<p class="schlecht"><b>${esc(T.al.laeuft(al.jetzt.zeit, al.jetzt.von))}:</b> ${esc(al.jetzt.text)}</p>` : ""}
        <label>${esc(T.al.vorlagen)}</label><textarea id="alVorlagen" rows="3" class="breit">${esc(A.vorlagen.join("\n"))}</textarea>
        <div class="zeile"><label><input type="checkbox" id="alTon" ${A.ton ? "checked" : ""}> ${esc(T.al.ton)}</label></div>
        <div class="zeile"><button class="knopf haupt" id="alOk">${esc(T.speichern)}</button>
          <a class="knopf" href="#notfall">${esc(T.al.ausloesenWo)}</a></div>
        <p class="leise">${esc(T.al.webhook)}</p><pre>curl -X POST http://${esc(info.eigene_ip || location.hostname)}:${esc(info.port)}/alarm -H "Authorization: Bearer …" -d '{"text": "…"}'
curl -X POST http://${esc(info.eigene_ip || location.hostname)}:${esc(info.port)}/alarm -H "Authorization: Bearer …" -d '{"aus": true}'</pre></div>`;
    const lesen = () => {                       // Eingaben in P übernehmen (vor Neuzeichnen und Speichern)
      if (teil === "einstellung") {
        P.stimme = (inhalt.querySelector("[name=stimme]:checked") || {}).value || P.stimme;
        P.vorlesen = $("#puVorlesen").checked; P.gong = $("#puGong").checked; P.dauer_s = Number($("#puDauer").value) || 60;
        P.vorlagen = $("#puVorlagen").value.split("\n").map((x) => x.trim()).filter(Boolean);
        A.vorlagen = $("#alVorlagen").value.split("\n").map((x) => x.trim()).filter(Boolean); A.ton = $("#alTon").checked;
        aufrufLesen();
      }
      inhalt.querySelectorAll("[data-i]").forEach((el) => {
        const z = P.zugaenge[Number(el.dataset.i)];
        z.name = el.querySelector("[name=zName]").value.trim() || "Pult";
        z.fernseher = [...el.querySelectorAll("[name=zTv]:checked")].map((c) => c.value);
        z.alarm = el.querySelector("[name=zAlarm]").checked;
        el.querySelectorAll("[name=zRecht]").forEach((c) => { z[c.value] = c.checked; });
        const pw = el.querySelector("[name=zPw]").value;
        if (pw) z.passwort_neu = pw;
      });
    };
    if (teil === "zugaenge") {
      inhalt.querySelectorAll("[name=zWeg]").forEach((b) => { b.onclick = () => { lesen(); P.zugaenge.splice(Number(b.closest("[data-i]").dataset.i), 1); zeichnen(); }; });
      $("#zNeu").onclick = () => { lesen(); P.zugaenge.push({ id: Math.random().toString(36).slice(2, 10).padEnd(8, "0"), name: "Rezeption", passwort: "", fernseher: [] }); zeichnen(); };
      // nur die Zugänge übernehmen – Stimme und Vorlagen bleiben, wie sie beim Dienst stehen
      $("#zOk").onclick = (e) => { lesen(); speichernE({ pult: Object.assign(JSON.parse(JSON.stringify(E.pult)), { zugaenge: P.zugaenge }) }, e.target)
        .then(() => { Object.assign(P, JSON.parse(JSON.stringify(E.pult))); zeichnen(); }); };
      return;
    }
    $("#puOk").onclick = (e) => { lesen(); speichernE({ pult: P, alarm: A }, e.target).then(() => { Object.assign(P, JSON.parse(JSON.stringify(E.pult))); zeichnen(); }); };
    $("#alOk").onclick = $("#puOk").onclick;
    $("#arOk").onclick = $("#puOk").onclick;
    $("#arZNeu").onclick = () => { lesen(); P.aufruf.ziele.push({ id: Math.random().toString(36).slice(2, 10).replace(/[^a-z0-9]/g, "a").padEnd(8, "x"), name: "", fernseher: [], gruppen: [] }); zeichnen(); };
    inhalt.querySelectorAll("[name=arZWeg]").forEach((b) => { b.onclick = () => { lesen(); P.aufruf.ziele.splice(Number(b.closest("[data-zi]").dataset.zi), 1); zeichnen(); }; });
    $("#puProbe").onclick = (e) => aktion(e.target, () => senden("/api/pult/probe", { tv: $("#puProbeTv").value }), T.pu.probeOk);
    inhalt.querySelectorAll("[data-laden]").forEach((b) => { b.onclick = (e) => aktion(e.target, async () => {
      await senden("/api/pult/stimme-laden", { stimme: b.dataset.laden });
      clearInterval(timer);
      timer = setInterval(async () => { const i = await holen("/api/pult"); Object.assign(info, i); lesen(); zeichnen(); if (!i.laden.laeuft) clearInterval(timer); }, 3000);
    }, null); });
  };
  zeichnen();
}

// ---------- Durchsage (Knopf im Kopf, seit 0.49) ----------
// Senden wie am Pult, aber mit den Rechten der Verwaltung: Durchsage in der Bildmitte, Laufschrift, Notfall-Vollbild.
// Stimme, Vorlagen und Zugänge stehen unter Einstellungen → Durchsage-Pult.
async function durchsageSeite(inhalt, teil = "durchsage") {        // seit 0.65: teil "durchsage" (mit Laufschrift) oder "notfall"
  const [info, al, gr] = await Promise.all([holen("/api/pult"), holen("/api/alarm"), holen("/api/gruppen").catch(() => ({ gruppen: [] }))]);
  const gruppen = gr.gruppen || [];                                  // seit 0.82: auch an Kanalgruppen (beschränkt: nur seine)
  const P = E.pult, A = E.alarm, D = T.ds;
  const stimme = !!(info.stimmen[P.stimme] || {}).bereit;
  const eigene = E.fernseher.filter((t) => eigenerKanal(t.id));      // seit 0.78: beschränkter Zugang wählt nur seine Kanäle
  const kanaele = (name) => (eigene.length < 2 && !gruppen.length ? "" : `<div class="zeile">${eigene.length < 2 ? "" : eigene.map((t) => `<label class="abstand-r"><input type="checkbox" name="${name}" value="${esc(t.id)}"> ${esc(t.name)}</label>`).join("")}</div>
      ${gruppen.length ? `<div class="zeile"><span class="leise abstand-r">${esc(T.gr.ziel)}:</span>${gruppen.map((g) => `<label class="abstand-r"><input type="checkbox" name="${name}Gr" value="${esc(g.id)}"> ${esc(g.name)}</label>`).join("")}</div>` : ""}
      <p class="leise">${esc(D.keinerAlle)}</p>`);
  const ziel = (name) => ({ fernseher: gewaehlt(name), gruppen: gewaehlt(name + "Gr") });
  const gewaehlt = (name) => [...inhalt.querySelectorAll(`[name=${name}]:checked`)].map((c) => c.value);
  const zeichnen = () => {
    inhalt.innerHTML = teil === "notfall" ? notfallHtml() : `<div class="karte"><h2>${esc(D.durchsage)}</h2><p class="leise">${esc(D.durchsageText)}</p>
        ${P.vorlagen.length ? `<div class="zeile"><select id="dsVorlage" class="breit"><option value="">${esc(D.vorlage)}</option>
          ${P.vorlagen.map((v, i) => `<option value="${i}">${esc(v)}</option>`).join("")}</select></div>` : ""}
        <textarea id="dsText" rows="2" class="voll640 fliess" maxlength="200" placeholder="${esc(D.textPlatz)}"></textarea>
        ${kanaele("dsTv")}
        <div class="zeile"><label>${esc(D.dauer)}</label><input type="number" id="dsDauer" min="10" max="3600" value="${P.dauer_s}" class="b80">
          <label><input type="checkbox" id="dsVorlesen" ${P.vorlesen && stimme ? "checked" : ""} ${stimme ? "" : "disabled"}> ${esc(T.pu.vorlesen)}</label></div>
        ${stimme ? "" : `<p class="leise">${esc(D.ohneStimme)}</p>`}
        <div class="zeile"><button class="knopf haupt" id="dsSenden">${esc(D.senden)}</button></div></div>
      <div class="karte"><h2>${esc(D.lauf)}</h2><p class="leise">${esc(D.laufText)}</p>
        <input type="text" id="lfText" class="voll640" maxlength="200">
        ${kanaele("lfTv")}
        <div class="zeile"><label>${esc(D.wieLange)}</label><select id="lfDauer">${[900, 1800, 3600, 7200, 14400, 28800, 43200].map((x) =>
          `<option value="${x}" ${x === 3600 ? "selected" : ""}>${x < 3600 ? D.min(x / 60) : D.std(x / 3600)}</option>`).join("")}</select>
          <label><input type="checkbox" id="lfWarn"> ${esc(D.warnung)}</label></div>
        <div class="zeile"><button class="knopf haupt" id="lfSenden">${esc(D.laufSenden)}</button><button class="knopf" id="lfAus">${esc(D.laufAus)}</button></div></div>
      <p class="leise">${esc(D.einstellungen)} <a href="#pult">${esc(T.bereiche.einstellungen)} → ${esc(T.reiter.pult)}</a></p>`;
    if (teil === "durchsage") durchsageKnoepfe(); else notfallKnoepfe();
  };
  const notfallHtml = () => `<div class="karte"><h2>⚠ ${esc(T.al.titel)}</h2><p class="leise">${esc(T.al.text)}</p>
        ${al.jetzt ? `<p class="schlecht"><b>${esc(T.al.laeuft(al.jetzt.zeit, al.jetzt.von))}:</b> ${esc(al.jetzt.text)}</p>` : ""}
        ${A.vorlagen.length ? `<div class="zeile"><select id="alVorlage" class="breit">${A.vorlagen.map((v, i) => `<option value="${i}">${esc(v)}</option>`).join("")}</select></div>` : ""}
        <input type="text" id="alEigen" class="voll640" maxlength="200" placeholder="${esc(D.eigenerText)}">
        <div class="zeile"><select id="alTv"><option value="">${esc(KANAELE.length ? T.zg.nurKanaele(kanalNamen(eigene.map((t) => t.id))) : T.al.alle)}</option>${eigene.length < 2 && KANAELE.length ? "" : eigene.map((t) => `<option value="${esc(t.id)}">${esc(t.name)}</option>`).join("")}${gruppen.map((g) => `<option value="g:${esc(g.id)}">${esc(T.gr.ziel)}: ${esc(g.name)}</option>`).join("")}</select>
          <button class="knopf gefahr" id="alAn">${esc(T.al.an)}</button><button class="knopf" id="alAus" ${al.jetzt ? "" : "disabled"}>${esc(T.al.aus)}</button></div></div>
      <p class="leise">${esc(D.einstellungen)} <a href="#pult">${esc(T.bereiche.einstellungen)} → ${esc(T.reiter.pult)}</a></p>`;
  const durchsageKnoepfe = () => {
    if ($("#dsVorlage")) $("#dsVorlage").onchange = () => { const v = P.vorlagen[Number($("#dsVorlage").value)]; if (v !== undefined && $("#dsVorlage").value !== "") $("#dsText").value = v; };
    $("#dsSenden").onclick = (e) => {
      const text = $("#dsText").value.trim();
      if (!text) { melden(D.keinText, true); return; }
      aktion(e.target, () => senden("/api/durchsage", { text, ...ziel("dsTv"), dauer_s: Number($("#dsDauer").value) || P.dauer_s,
                                                       vorlesen: $("#dsVorlesen").checked }), D.gesendet);
    };
    $("#lfSenden").onclick = (e) => {
      const text = $("#lfText").value.trim();
      if (!text) { melden(D.keinText, true); return; }
      aktion(e.target, () => senden("/api/meldung", { text, ...ziel("lfTv"), dauer_s: Number($("#lfDauer").value),
                                                     stil: $("#lfWarn").checked ? "warnung" : "info" }), D.laufAn);
    };
    $("#lfAus").onclick = (e) => aktion(e.target, () => senden("/api/meldung", { aus: true, ...ziel("lfTv") }), D.laufBeendet);
  };
  const notfallKnoepfe = () => {
    $("#alAn").onclick = (e) => {
      const text = $("#alEigen").value.trim() || ($("#alVorlage") ? A.vorlagen[Number($("#alVorlage").value)] : "") || "";
      if (!text) { melden(D.keinText, true); return; }
      if (!confirm(T.al.wirklich + "\n\n" + text)) return;
      aktion(e.target, async () => { const w = $("#alTv").value;
        const r = await senden("/api/alarm", w.startsWith("g:") ? { text, gruppen: [w.slice(2)] } : { text, fernseher: w ? [w] : [] });
        al.jetzt = r.jetzt; notfallStand(al.jetzt); zeichnen(); }, T.al.ausgeloest);
    };
    $("#alAus").onclick = (e) => aktion(e.target, async () => { await senden("/api/alarm", { aus: true }); al.jetzt = null; notfallStand(null); zeichnen(); }, T.al.beendet);
  };
  zeichnen();
}

// ---------- Fernseher ----------
function zeitZeile(z) {
  return `<div class="zeile eintrag"><label>${esc(T.zeitVon)}</label><input type="time" name="zvon" value="${esc(z.von)}">
    <label>${esc(T.bis)}</label><input type="time" name="zbis" value="${esc(z.bis)}">
    <select name="zlayout"><option value="schwarz" ${z.layout === "schwarz" ? "selected" : ""}>${esc(T.schwarz)}</option>
      ${E.layouts.map((l) => `<option value="${esc(l.id)}" ${l.id === z.layout ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</select>
    ${oeffnenKnopf("layout", "zlayout")}<button class="knopf gefahr" name="zweg">✕</button></div>`;
}
// Seit 0.22: Kodierung je Fernseher (Encoder, Preset, Tune, B-Frames) – was hier nicht geht, ist ausgegraut
// seit 0.69: kein Hardware-Encoder nutzbar (wie ohne_grafik() im Datendienst)
const ohneGrafik = (sta) => !!(sta && sta.kodierung) && !["vaapi", "qsv", "nvenc"].some((x) => ((sta.kodierung.encoder || {})[x] || {}).ok);
const ENC_KURZ = { vaapi: "VAAPI", qsv: "QSV", nvenc: "NVENC", software: "Software" };
function kodierungTeil(t, sta) {
  const verf = ((sta.kodierung || {}).encoder) || {};
  const ts = (sta.fernseher || []).find((x) => x.id === t.id) || {};
  const grund = (g) => T.kod.grund[g] || g;
  const f = ts.kodier_fehler;
  return `<h3>${esc(T.kod.titel)}</h3><p class="leise">${esc(T.kod.text)}</p>
    ${f ? `<p class="warn">${esc(T.kod.fehler(T.kod.art[f.encoder] || f.encoder, grund(f.grund)))}</p>` : ""}
    ${ts.encoder ? `<p class="leise">${esc(T.kod.aktiv)}: <b>${esc(T.kod.art[ts.encoder] || ts.encoder)}</b></p>` : ""}
    <div class="zeile"><label>${esc(T.kod.encoder)}</label><select name="encoder">${Object.keys(T.kod.art).map((x) => {
      const v = verf[x], nicht = x !== "auto" && v && !v.ok;
      return `<option value="${x}" ${x === (t.encoder || "auto") ? "selected" : ""} ${nicht && x !== t.encoder ? "disabled" : ""}>${esc(T.kod.art[x])}${nicht ? " – " + esc(grund(v.grund)) : ""}</option>`;
    }).join("")}</select></div>
    <p class="leise" name="encInfo"></p>
    <div class="zeile"><label>${esc(T.kod.preset)}</label><select name="preset">${["ultrafast", "superfast", "veryfast", "fast", "medium"].map((x) =>
      `<option value="${x}" ${x === (t.preset || "veryfast") ? "selected" : ""}>${x}${x === "veryfast" ? ` (${esc(T.kod.std)})` : ""}</option>`).join("")}</select></div>
    <p class="leise">${esc(T.kod.presetInfo)}</p>
    <div class="zeile"><label>${esc(T.kod.tune)}</label><select name="tune">${Object.keys(T.kod.tuneArt).map((x) =>
      `<option value="${x}" ${x === (t.tune || "zerolatency") ? "selected" : ""}>${esc(T.kod.tuneArt[x])}</option>`).join("")}</select></div>
    <p class="leise">${esc(T.kod.tuneInfo)}</p><p class="leise" name="ohneInfo"></p>
    <div class="zeile"><label>${esc(T.kod.bframes)}</label><input type="number" name="bframes" min="0" max="4" value="${t.bframes || 0}" class="b70"></div>
    <p class="leise">${esc(T.kod.bfInfo)}</p>
    <div class="zeile"><button class="knopf" name="kodStandard">${esc(T.kod.standard)}</button></div>`;
}
function kodierungAnbinden(k, sta) {
  const w = (n) => k.querySelector(`[name=${n}]`);
  const auto = ((sta.kodierung || {}).art) === "software" ? "software" : "vaapi";
  const zeigen = () => {
    const enc = w("encoder").value, wirk = enc === "auto" ? auto : enc;
    w("encInfo").textContent = T.kod.info[enc];
    w("preset").disabled = w("tune").disabled = wirk === "vaapi";
    w("ohneInfo").textContent = wirk === "vaapi" ? T.kod.ohne : "";
  };
  w("encoder").onchange = zeigen; zeigen();
  w("kodStandard").onclick = () => { w("encoder").value = "auto"; w("preset").value = "veryfast"; w("tune").value = "zerolatency"; w("bframes").value = 0; zeigen(); };
}
// Zustand des Fernsehers laut Home Assistant (seit 0.37) und Ergebnis von „nach dem Einschalten“
function haZustandText(sta, t, lang) {
  const h = (((sta || {}).schalten || {})[t.id] || {}).ha;
  if (!t.ha_schalten || !h) return lang && t.ha_schalten ? T.haZustandNoch : "";
  const kurz = T.haZustand[h.zustand] || h.zustand;
  if (!lang) return kurz;
  return T.haZustandLang(kurz, h.roh, h.quelle, new Date(h.zeit * 1000).toLocaleTimeString(ORT(), { hour: "2-digit", minute: "2-digit" }));
}
function nachText(sta, t) {
  const n = (((sta || {}).schalten || {})[t.id] || {}).nach;
  return n ? T.nachZuletzt(n) : "";
}
// Seit 0.50: Liste aller Kanäle; ein Klick öffnet einen Kanal mit Reitern, gespeichert wird je Kanal
const KANAL_TEILE = ["uebersicht", "anzeige", "video", "ton", "stream", "verlauf"];   // seit 0.66: Übersicht und Verlauf, Ein/Aus (HA) unter Anzeige & Zeitplan
let geraetOffen = null, geraetTeil = "uebersicht";                    // seit 0.66: offenes Gerät und sein Reiter
let kanalOffen = null, kanalTeil = "uebersicht";                         // offener Kanal (Kennung, "+" = neu) und Reiter
async function fernseherSeite(inhalt) {
  const [st, pl] = await Promise.all([holen("/api/ha/einrichtung"), holen("/api/player").catch(() => ({ geraete: [] }))]);
  let sta = await holen("/api/status").catch(() => ({}));
  const ip = st.eigene_ip || location.hostname;
  const adresse = (t) => `http://${ip}:${st.stream_port || 8888}/${t.id}`;
  let neu = null;                                                      // neuer, noch nicht gespeicherter Kanal
  let suche = "", PZ = {};
  holen("/api/protokoll").then((d) => { PZ = d.zuletzt || {}; if (!kanalOffen && aktiv === "fernseher") zeichnen(); }).catch(() => {});
  const geraeteVon = (id) => (pl.geraete || []).filter((g) => g.tv === id);
  const geraetKlar = (g) => `${g.name} (${g.online ? T.ding.online : T.ding.offline})`;
  const layoutName = (id) => (E.layouts.find((l) => l.id === id) || {}).name || id || "–";
  // Liste (seit 0.66 als Tabelle nach UI-Regel Punkt 2): Name, Status in Klartext, Geräte, letzte Änderung; „+ Neu“ oben rechts
  const listeZeichnen = () => {
    const K = T.kanalListe;
    const l = E.fernseher.filter((t) => !suche || (t.name + " " + t.id + " " + layoutName(t.layout)).toLowerCase().includes(suche.toLowerCase()));
    inhalt.innerHTML = `<div class="kopfzeile"><h2>${esc(T.bereiche.fernseher)}</h2>${KANAELE.length ? "" : `<button class="knopf" id="tvPlus">+ ${esc(T.fernseherNeu)}</button>`}</div>
      <p class="leise">${esc(T.fernseherText)} ${esc(T.tvHinweis)}</p>
      <div class="zeile"><input type="search" id="tvSuche" placeholder="${esc(T.ding.suchen)}" aria-label="${esc(T.ding.suchen)}" value="${esc(suche)}"></div>
      ${l.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(T.ding.name)}</th><th>${esc(T.ding.status)}</th><th>${esc(T.reiter.player)}</th>
        <th>${esc(T.ding.zuletzt)}</th><th></th></tr></thead><tbody>${l.map((t) => {
        const z = (sta.fernseher || []).find((x) => x.id === t.id) || {};
        const ger = geraeteVon(t.id);
        const merk = [(t.zeitplan || []).length ? K.zeitplan((t.zeitplan || []).length) : "", (t.karussell || {}).aktiv ? K.karussell : "",
                      t.ha_schalten ? K.ha : "", t.video ? "" : K.ohneVideo].filter(Boolean);
        return `<tr><td><b>${esc(t.name)}</b> <span class="leise">/${esc(t.id)}</span>${merk.length ? `<br><span class="leise">${esc(merk.join(" · "))}</span>` : ""}</td>
          <td class="${z.laeuft ? "gut" : ""}">${esc(z.laeuft ? T.ding.laeuftMit(layoutName(t.layout)) : T.ding.ausMit(layoutName(t.layout)))}</td>
          <td>${ger.length ? ger.map((g) => `<span class="${g.online ? "gut" : "schlecht"}">${g.id && !g.id.startsWith("-") ? verweis("player/" + g.id, geraetKlar(g), dingProblem("geraet", g.id)) : esc(geraetKlar(g))}</span>`).join("<br>") : `<span class="leise">${esc(K.keinGeraet)}</span>`}</td>
          <td class="leise">${esc(zuletztText(PZ, "kanal:" + t.id))}</td>
          <td><button class="knopf haupt" data-oeffnen="${esc(t.id)}">${esc(T.ding.oeffnen)}</button></td></tr>`;
      }).join("")}</tbody></table></div>` : `<p class="leise">${esc(T.ding.keine)}</p>`}`;
    inhalt.querySelectorAll("[data-oeffnen]").forEach((b) => { b.onclick = () => { kanalOffen = b.dataset.oeffnen; kanalTeil = "uebersicht"; zeichnen(); }; });
    const f = $("#tvSuche");
    f.oninput = () => { suche = f.value; listeZeichnen(); const n = $("#tvSuche"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); };
    if ($("#tvPlus")) $("#tvPlus").onclick = () => {
      let n = 2; while (E.fernseher.some((t) => t.id === "tv" + n)) n++;
      neu = { id: "tv" + n, name: T.weitererTv + " " + n, video: true, ton: "aus", radio_sender: "", lautstaerke: 70,
              kategorien_aus: [], aufloesung: 1080, aufnahme: 1080, bitrate_mbit: 8, codec: "auto",
              encoder: "auto", preset: "veryfast", tune: "zerolatency", bframes: 0 };
      kanalOffen = "+"; kanalTeil = "anzeige"; zeichnen();
    };
  };
  // Reiter „Übersicht“ (seit 0.66): Status in Klartext, Geräte, Ton, Schnellaktionen
  const kanalUebersicht = (t) => {
    const z = (sta.fernseher || []).find((x) => x.id === t.id) || {};
    const ger = geraeteVon(t.id);
    const ha = haZustandText(sta, t);
    return `<div class="tabelle-rahmen"><table class="tabelle">
      <tr><td class="leise">${esc(T.ding.status)}</td><td class="${z.laeuft ? "gut" : ""}">${esc(z.laeuft ? T.ding.laeuftMit(layoutName(t.layout)) : T.ding.ausMit(layoutName(t.layout)))}</td></tr>
      ${z.aktuell ? `<tr><td class="leise">${esc(T.kanalTeil.video)}</td><td>${esc(z.aktuell.name)}</td></tr>` : ""}
      <tr><td class="leise">${esc(T.tonAnzeige)}</td><td>${esc(T.tonArt[t.ton] || t.ton)}${z.sender ? " · ♪ " + esc(z.sender) : ""}</td></tr>
      <tr><td class="leise">${esc(T.reiter.player)}</td><td>${ger.length ? ger.map((g) => `<span class="${g.online ? "gut" : "schlecht"}">${esc(geraetKlar(g))}</span>`).join(", ") : esc(T.kanalListe.keinGeraet)}</td></tr>
      ${ha ? `<tr><td class="leise">${esc(T.geraetHa)}</td><td>${esc(ha)}</td></tr>` : ""}</table></div>
      <h3>${esc(T.ding.schnell)}</h3>
      <div class="zeile"><button class="knopf" data-schnell="/api/aktion/seite-neu-laden">${esc(T.seiteNeu)}</button>
        <button class="knopf" data-schnell="/api/aktion/kette-neu-starten">${esc(T.ketteNeu)}</button>
        <button class="knopf" name="kVorschau">${esc(T.vorschauNeu)}</button></div>
      <p><img name="kBild" class="vorschau" alt="" hidden></p>`;
  };
  // Hinweis beim Löschen (UI-Regel Punkt 2): wo der Kanal noch verwendet wird
  const kanalVerwendung = (t) => {
    const teile = [];
    const ger = geraeteVon(t.id);
    if (ger.length) teile.push(T.ding.geraete(ger.map((g) => g.name).join(", ")));
    const zug = (E.pult.zugaenge || []).filter((z) => (z.fernseher || []).includes(t.id));
    if (zug.length) teile.push(T.ding.pultZugang(zug.map((z) => z.name).join(", ")));
    return teile.length ? T.ding.verwendetVon(teile.join("; ")) : T.ding.nichtVerwendet;
  };
  const zeichnen = () => {
    const i = E.fernseher.findIndex((x) => x.id === kanalOffen);
    if (!(kanalOffen === "+" && neu) && i < 0) { kanalOffen = null; neu = null; return listeZeichnen(); }
    const t = kanalOffen === "+" ? neu : E.fernseher[i];
    inhalt.innerHTML = `<div class="zeile"><button class="knopf" id="zurListe">← ${esc(T.kanalListe.alle)}</button></div><div id="tvListe"></div>`;
    $("#zurListe").onclick = () => {
      if (ungespeichert() && !confirm(T.ungespeichertFrage)) return;
      kanalOffen = null; neu = null; zeichnen();
    };
    const liste = $("#tvListe");
    [t].forEach((t) => {
      const k = el(`<div class="karte">
        <h2>${esc(t.name)} <span class="leise">/${esc(t.id)}</span></h2>
        ${reiterLeiste("zu", KANAL_TEILE.filter((x) => !neu || !["uebersicht", "verlauf"].includes(x)), (x) => T.kanalTeil[x] || T.ding[x])}
        <div class="kanal-teil" data-teil="uebersicht">${neu ? "" : kanalUebersicht(t)}
        <div class="zeile"><label>${esc(T.senderName)}</label><input type="text" name="name" value="${esc(t.name)}"></div>
        <div class="zeile"><label>${esc(T.adresse)}</label><code>http://${esc(ip)}:${esc(st.stream_port || 8888)}/${esc(t.id)}</code></div>
        ${erweitert(T.ding.erweitert, `
          <div class="zeile"><label>${esc(T.kennung)}</label><input type="text" name="id" value="${esc(t.id)}" pattern="[a-z][a-z0-9]{0,11}" class="b140"></div>`, ` ${neu ? "open" : ""}`)}</div>
        <div class="kanal-teil" data-teil="anzeige">
        <div class="zeile"><label>${esc(T.layoutWahl)}</label><select name="layout">${E.layouts.map((l) => `<option value="${esc(l.id)}" ${l.id === t.layout ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</select>${oeffnenKnopf("layout", "layout")}</div>
        <details ${(t.zeitplan || []).length ? "open" : ""}><summary>${esc(T.zeitplan)} (${(t.zeitplan || []).length})</summary>
          <p class="leise">${esc(T.zeitplanText)}</p><div name="zeiten">${(t.zeitplan || []).map((z) => zeitZeile(z)).join("")}</div>
          <button class="knopf" name="zeitPlus">${esc(T.zeitNeu)}</button></details>
        <details ${(t.karussell || {}).aktiv ? "open" : ""}><summary>${esc(T.karussell)}${(t.karussell || {}).aktiv ? " ✓" : ""}</summary>
          <p class="leise">${esc(T.karussellText)}</p>
          <div class="zeile"><label>${esc(T.karussellAn)}</label>${schalter("k_aktiv", (t.karussell || {}).aktiv)}
            <label>${esc(T.karussellMin)}</label><input type="number" name="k_min" min="1" max="1440" value="${(t.karussell || {}).minuten || 5}" class="b80"></div>
          ${E.layouts.map((l) => `<label class="abstand-r"><input type="checkbox" name="k_l" value="${esc(l.id)}" ${((t.karussell || {}).layouts || []).includes(l.id) ? "checked" : ""}> ${esc(l.name)}</label>`).join("")}</details>
        <div name="haTeil"><h3>${esc(T.schalten)}${t.ha_schalten ? " ✓" : ""}${haZustandText(sta, t) ? " · " + esc(haZustandText(sta, t)) : ""}</h3><p class="leise">${esc(T.schaltenText)}</p>
          <div class="zeile"><input type="text" name="ha_schalten" value="${esc(t.ha_schalten || "")}" placeholder="media_player.tv_wohnzimmer" spellcheck="false" class="breit">
            <button class="knopf" name="schAus">${esc(T.schaltenAus)}</button><button class="knopf" name="schAn">${esc(T.schaltenAn)}</button></div>
          <p class="leise" name="haZustand">${esc(haZustandText(sta, t, true))}</p>
          <h4>${esc(T.nachEin)}</h4>
          <div class="zeile"><label>${esc(T.haQuelle)}</label><input type="text" name="ha_quelle" value="${esc(t.ha_quelle || "")}" list="quellen-${esc(t.id)}" placeholder="HDMI 2" spellcheck="false">
            <datalist id="quellen-${esc(t.id)}"></datalist><button class="knopf" name="quellenHolen">${esc(T.quellenHolen)}</button></div>
          <p class="leise" name="quelleInfo">${esc(T.quelleText)}</p>
          <div class="zeile"><label>${esc(T.oeffnen)}</label><select name="ha_oeffnen">${["", "lg", "android", "eigen"].map((x) =>
            `<option value="${x}" ${x === (t.ha_oeffnen || "") ? "selected" : ""}>${esc(T.oeffnenArt[x])}</option>`).join("")}</select></div>
          <div name="eigenTeil"><div class="zeile"><label>${esc(T.haDienst)}</label><input type="text" name="ha_dienst" value="${esc(t.ha_dienst || "")}" placeholder="script.turn_on" spellcheck="false"></div>
            <textarea name="ha_daten" rows="3" spellcheck="false" placeholder='{"entity_id": "script.tv_seite", "variables": {"adresse": "{url}"}}'>${esc(t.ha_daten || "")}</textarea></div>
          <p class="leise" name="oeffnenInfo"></p>
          <div class="zeile"><button class="knopf" name="nachTest">${esc(T.nachTest)}</button><span class="leise" name="nachErg">${esc(nachText(sta, t))}</span></div></div></div>
        <div class="kanal-teil" data-teil="video">
        <div class="zeile"><label>${esc(T.videoZeigen)}</label>${schalter("video", t.video)}</div>
        <div class="zeile"><label>${esc(T.videoQuelle)}</label><select name="video_quelle">${Object.keys(T.videoQuelleArt).map((x) => `<option value="${x}" ${x === (t.video_quelle || "youtube") ? "selected" : ""}>${esc(T.videoQuelleArt[x])}</option>`).join("")}</select>
          <span name="alleTeil"><label>${esc(T.medienAlle)}</label><input type="number" name="medien_alle" min="1" max="20" value="${t.medien_alle || 3}" class="b70"></span></div>
        <div class="zeile" name="plTeil"><label>${esc(T.plist.medienAus)}</label><select name="medien_playlist"><option value="">${esc(T.plist.medienAlle)}</option>${((E.galerie || {}).ordner || []).map((o) =>
          `<option value="${esc(o.id)}" ${o.id === t.medien_playlist ? "selected" : ""}>${esc(T.plist.playlist)} „${esc(o.name)}“</option>`).join("")}</select>${oeffnenKnopf("galerie", "medien_playlist", "galerie", t.medien_playlist)}</div>
        ${rechtHinweis("youtube", T.videoRecht)}
        ${t.video_quelle !== "medien" ? rechtHinweis("stream", T.streamRecht) : ""}
        <div class="zeile"><label>${esc(T.ytStream)}</label>${schalter("youtube_im_stream", t.youtube_im_stream !== false)}</div>
        <p class="leise">${esc(T.ytStreamText)}</p>
        <details><summary>${esc(T.kategorien)} (${katIds().length - t.kategorien_aus.length}/${katIds().length})</summary>
        ${katSchalter("kat_", t.kategorien_aus)}</details>
        </div><div class="kanal-teil" data-teil="ton">
        <div class="zeile"><label>${esc(T.ton)}</label><select name="ton">${Object.keys(T.tonArt).map((x) => `<option value="${x}" ${x === t.ton ? "selected" : ""}>${esc(T.tonArt[x])}</option>`).join("")}</select></div>
        <div class="zeile" name="senderZeile"><label>${esc(T.sender)}</label><select name="radio_sender" class="breit"><option value="">${esc(T.keinSender)}</option>
          ${E.radio.sender.map((x) => `<option value="${esc(x.id)}" ${x.id === t.radio_sender ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select>${oeffnenKnopf("radio", "radio_sender")}</div>
        <div class="zeile"><label>${esc(T.lautstaerke)}</label><input type="range" name="lautstaerke" min="0" max="100" value="${t.lautstaerke}"><span class="leise" name="lw">${t.lautstaerke} %</span></div>
        ${rechtHinweis("musik", T.radioRecht)}
        </div><div class="kanal-teil" data-teil="stream"><h3>${esc(T.streamTechnik)}: ${t.aufloesung === 2160 ? "4K" : "Full HD"}${(t.aufnahme || 1080) !== 1080 ? " (" + esc(T.aufnahme) + " " + t.aufnahme + "p)" : ""}, ${t.bitrate_mbit} Mbit/s, ${
          (t.codec === "auto" ? (t.aufloesung === 2160 ? "H.265" : "H.264") + " (auto)" : t.codec === "h264" ? "H.264" : "H.265")}${
          t.encoder && t.encoder !== "auto" ? ", " + ENC_KURZ[t.encoder] : ""}</h3>
        ${ohneGrafik(sta) ? `<p class="warn">⚠ ${esc(T.streamOhneGrafik)}</p>` : ""}
        <div class="zeile"><label>${esc(T.aufloesung)}</label><select name="aufloesung"><option value="2160" ${t.aufloesung === 2160 ? "selected" : ""}>4K (3840×2160)</option>
          <option value="1080" ${t.aufloesung === 1080 ? "selected" : ""}>Full HD (1920×1080)</option></select></div>
        <div class="zeile"><label>${esc(T.aufnahme)}</label><select name="aufnahme">${[720, 1080, 1440].map((h) =>
          `<option value="${h}" ${h === (t.aufnahme || 1080) ? "selected" : ""}>${esc(T.aufnahmeArt[h])}</option>`).join("")}</select></div>
        <p class="leise">${esc(T.aufnahmeText)}</p>
        <div class="zeile"><label>${esc(T.bitrate)}</label><input type="number" name="bitrate_mbit" min="2" max="40" value="${t.bitrate_mbit}"></div>
        <div class="zeile"><label>${esc(T.codec)}</label><select name="codec">${Object.keys(T.codecArt).map((k) =>
          `<option value="${k}" ${k === (t.codec || "auto") ? "selected" : ""}>${esc(T.codecArt[k])}</option>`).join("")}</select></div>
        <p class="leise">${esc(T.codecText)}</p>${kodierungTeil(t, sta)}</div>
        <div class="kanal-teil" data-teil="verlauf"><div name="verlauf"></div></div>
        <div class="zeile" name="speichernZeile"><button class="knopf haupt" name="ok">${esc(T.speichern)}</button></div>
        ${neu ? "" : `<div class="loeschen"><p class="leise">${esc(kanalVerwendung(t))}</p>
          ${E.fernseher.length > 1 ? `<button class="knopf gefahr" name="weg">${esc(T.fernseherWeg)}</button>` : ""}</div>`}</div>`);
      const zeitenAnbinden = () => k.querySelectorAll("[name=zweg]").forEach((b) => { b.onclick = () => b.closest(".zeile").remove(); });
      zeitenAnbinden();
      k.querySelector("[name=zeitPlus]").onclick = () => { k.querySelector("[name=zeiten]").insertAdjacentHTML("beforeend", zeitZeile({ von: "23:00", bis: "06:00", layout: "schwarz" })); zeitenAnbinden(); };
      const senderSichtbar = () => { k.querySelector("[name=senderZeile]").style.display = k.querySelector("[name=ton]").value === "radio" ? "" : "none"; };
      k.querySelector("[name=ton]").onchange = senderSichtbar; senderSichtbar();
      const alleSichtbar = () => { const q = k.querySelector("[name=video_quelle]").value;
        k.querySelector("[name=alleTeil]").style.display = q === "gemischt" ? "" : "none";
        k.querySelector("[name=plTeil]").style.display = q === "youtube" ? "none" : ""; };   // seit 0.74
      k.querySelector("[name=video_quelle]").onchange = alleSichtbar; alleSichtbar();
      kodierungAnbinden(k, sta);
      k.querySelector("[name=lautstaerke]").oninput = (e) => { k.querySelector("[name=lw]").textContent = e.target.value + " %"; };
      const oeffnenSichtbar = () => {
        const art = k.querySelector("[name=ha_oeffnen]").value;
        k.querySelector("[name=eigenTeil]").style.display = art === "eigen" ? "" : "none";
        k.querySelector("[name=oeffnenInfo]").textContent = art ? T.oeffnenText[art](`http://${ip}:${st.stream_port || 8888}/${t.id}`) : "";
      };
      k.querySelector("[name=ha_oeffnen]").onchange = oeffnenSichtbar; oeffnenSichtbar();
      k.querySelector("[name=nachTest]").onclick = (ev) => aktion(ev.target, async () => {
        const r = await senden("/api/fernseher/nach-einschalten", { tv: t.id });
        k.querySelector("[name=nachErg]").textContent = nachText({ schalten: { [t.id]: { nach: r.nach } } }, t);
        if (r.fehler) throw new Error(r.fehler);
      }, T.schaltenOk);
      k.querySelector("[name=quellenHolen]").onclick = (ev) => aktion(ev.target, async () => {
        const ent = k.querySelector("[name=ha_schalten]").value.trim();
        const r = await holen("/api/ha/quellen?entity=" + encodeURIComponent(ent));
        if (!r.ok) throw new Error(r.fehler === "media_player" ? T.quelleNurMp : r.fehler);
        k.querySelector(`#quellen-${t.id}`).innerHTML = r.quellen.map((x) => `<option value="${esc(x)}">`).join("");
        k.querySelector("[name=quelleInfo]").textContent = r.quellen.length ? T.quellenGefunden(r.quellen.join(", "), r.aktuell || "–") : T.keineQuellen;
      }, null);
      for (const [n, an] of [["schAus", false], ["schAn", true]])
        k.querySelector(`[name=${n}]`).onclick = (ev) => aktion(ev.target, () => senden("/api/fernseher/schalten", { tv: t.id, an }), T.schaltenOk);
      const weg = k.querySelector("[name=weg]");
      if (weg) weg.onclick = (ev) => {
        if (!confirm(T.wirklichTvWeg + "\n\n" + kanalVerwendung(t))) return;
        const vorher = E;
        speichernE({ fernseher: E.fernseher.filter((_, j) => j !== i) }, ev.target).then(() => { if (E !== vorher) { kanalOffen = null; zeichnen(); } });
      };
      k.querySelector("[name=ok]").onclick = async (ev) => {
        const kanal = lesen(), vorher = E;
        await speichernE({ fernseher: neu ? [...E.fernseher, kanal] : E.fernseher.map((x, j) => j === i ? kanal : x) }, ev.target);
        if (E === vorher) return;                                     // Fehler: Eingaben bleiben stehen
        neu = null; kanalOffen = kanal.id;
        sta = await holen("/api/status").catch(() => sta);           // Ergebnis der Probe-Kodierung anzeigen
        zeichnen();
      };
      const reiter = (x) => {
        kanalTeil = KANAL_TEILE.includes(x) && !(neu && ["uebersicht", "verlauf"].includes(x)) ? x : neu ? "anzeige" : "uebersicht";
        k.querySelectorAll(".kanal-teil").forEach((d) => { d.hidden = d.dataset.teil !== kanalTeil; });
        reiterMarkieren(k, "zu", kanalTeil);
        k.querySelector("[name=speichernZeile]").hidden = kanalTeil === "verlauf";
        if (kanalTeil === "verlauf") verlaufZeichnen(k.querySelector("[name=verlauf]"), "kanal:" + t.id).catch(() => {});
      };
      k.querySelectorAll("[data-schnell]").forEach((b) => { b.onclick = (ev) => aktion(ev.target, () => senden(b.dataset.schnell, { tv: t.id }), T.erledigt); });
      const vb = k.querySelector("[name=kVorschau]");
      if (vb) vb.onclick = (ev) => aktion(ev.target, async () => {
        const daten = await dienstBinaer.get("/api/vorschau.jpg", { tv: t.id }, { "X-SignageCast": "1" });
        const img = k.querySelector("[name=kBild]"); img.src = URL.createObjectURL(new Blob([daten], { type: "image/jpeg" })); img.hidden = false;
      }, null);
      reiterAnbinden(k, "zu", (x) => reiter(x));
      reiter(kanalTeil);
      if (!neu && !eigenerKanal(t.id)) {                               // seit 0.78: fremder Kanal – nur ansehen
        k.querySelectorAll(".kanal-teil input, .kanal-teil select, .kanal-teil textarea").forEach((x) => { x.disabled = true; });
        k.querySelectorAll("[name=ok], [name=weg], [name=schAn], [name=schAus], [name=nachTest], [name=quellenHolen], [name=zeitPlus], [name=zweg], [data-schnell]")
          .forEach((b) => { b.hidden = true; });
        k.querySelector("h2").insertAdjacentHTML("afterend", nurAnsehen(T.zg.kanalFremd));
      } else if (KANAELE.length && k.querySelector("[name=weg]")) k.querySelector("[name=weg]").hidden = true;   // Kanäle löschen nur ohne Beschränkung
      if (!neu && eigenerKanal(t.id) && ROLLE !== "verwalten") {       // seit 0.92.1: HA-Felder nur „Verwalten“ (Audit S5)
        const ha = k.querySelector("[name=haTeil]");
        ha.querySelectorAll("input, select, textarea").forEach((x) => { x.disabled = true; });
        ha.querySelector("[name=quellenHolen]").hidden = true;
        ha.querySelector("h3").insertAdjacentHTML("afterend", nurAnsehen(T.zg.haNurVerwalten));
      }
      liste.appendChild(k);
    });
    const lesen = () => {
      const k = liste.firstElementChild;
      const w = (n) => k.querySelector(`[name=${n}]`);
      return { ...t, name: w("name").value, id: w("id").value.trim().toLowerCase(), video: w("video").checked, ton: w("ton").value,
               radio_sender: w("radio_sender").value, lautstaerke: Number(w("lautstaerke").value),
               kategorien_aus: katIds().filter((x) => !w("kat_" + x).checked), youtube_im_stream: w("youtube_im_stream").checked, aufloesung: Number(w("aufloesung").value),
               aufnahme: Number(w("aufnahme").value), bitrate_mbit: Number(w("bitrate_mbit").value), codec: w("codec").value, layout: w("layout").value,
               encoder: w("encoder").value, preset: w("preset").value, tune: w("tune").value, bframes: Number(w("bframes").value) || 0,
               video_quelle: w("video_quelle").value, medien_alle: Number(w("medien_alle").value) || 3, medien_playlist: w("medien_playlist").value, ha_schalten: w("ha_schalten").value.trim(),
               ha_quelle: w("ha_quelle").value.trim(), ha_oeffnen: w("ha_oeffnen").value, ha_dienst: w("ha_dienst").value.trim(),
               ha_daten: w("ha_daten").value.trim(),
               karussell: { aktiv: w("k_aktiv").checked, minuten: Number(w("k_min").value) || 5,
                            layouts: [...k.querySelectorAll("[name=k_l]:checked")].map((c) => c.value) },
               zeitplan: [...k.querySelectorAll("[name=zeiten] .zeile")].map((z) => ({ von: z.querySelector("[name=zvon]").value,
                 bis: z.querySelector("[name=zbis]").value, layout: z.querySelector("[name=zlayout]").value })) };
    };
  };
  zeichnen();
}

