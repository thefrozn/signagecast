// SignageCast – Verwaltung: Radiosender.
// Teil der Verwaltung (seit 0.72.2 aus tv.js herausgelöst, Inhalt unverändert). Klassisches Skript ohne Module:
// alle Teile teilen sich die globalen Namen; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
// ---------- Radio ----------
async function radioSeite(inhalt) {
  inhalt.innerHTML = `<div class="karte"><h2>${esc(T.meineSender)}</h2><p class="leise">${esc(T.senderNutzung)}</p>${rechtHinweis("musik", T.radioRecht)}<div id="meine"></div>
      <div class="zeile"><label>${esc(T.senderAnzeigen)}</label>${schalter("anzeigen", E.radio.anzeigen)}</div>
      ${erweitert(T.erweitert, `
      <div class="zeile"><label>${esc(T.puffer)}</label><input type="number" id="puffer" min="0" max="120" value="${E.radio.puffer_s}"><span class="leise">s</span>
        <button class="knopf" id="pufferOk">${esc(T.speichern)}</button></div><p class="leise">${esc(T.pufferText)}</p>`)}</div>
    <div class="karte"><h2>${esc(T.eigenerSender)}</h2>
      <div class="zeile"><input type="url" id="sUrl" placeholder="${esc(T.senderAdresse)}"></div>
      <div class="zeile"><input type="text" id="sName" placeholder="${esc(T.senderName)}"><button class="knopf haupt" id="sOk">${esc(T.hinzu)}</button></div>
      <h3>${esc(T.playlist)}</h3><p class="leise">${esc(T.playlistText)}</p>
      <textarea id="plText" placeholder="#EXTM3U&#10;#EXTINF:-1,Mein Sender&#10;https://…/stream.mp3"></textarea>
      <div class="zeile"><input type="file" id="plDatei" accept=".m3u,.m3u8,.pls,audio/x-mpegurl,audio/x-scpls,text/plain">
        <button class="knopf haupt" id="plOk">${esc(T.playlistUebernehmen)}</button></div><div id="plErg"></div></div>
    <div class="karte"><h2>${esc(T.inNaehe)}${E.standort.name ? ": " + esc(E.standort.name) : ""}</h2>
      <div class="zeile"><input type="text" id="woerter" placeholder="${esc(T.regionWoerter)}" value="${esc(E.radio.region_woerter.join(", "))}">
        <button class="knopf" id="vLaden">${esc(T.vorschlaegeLaden)}</button></div>
      <p class="leise" id="vInfo">${esc(T.quelle)}</p><div id="vorschlaege"></div></div>
    <div class="karte"><h2>${esc(T.senderSuche)}</h2>
      <div class="zeile"><input type="text" id="nameSuche" data-frei placeholder="Antenne Bayern"><button class="knopf" id="nOk">${esc(T.suchen)}</button></div>
      <div id="suchErg"></div></div>`;
  const meineZeichnen = () => {
    const m = $("#meine"); m.innerHTML = E.radio.sender.length ? "" : `<p class="leise">${esc(T.keineSender)}</p>`;
    for (const x of E.radio.sender) {
      const nutzer = E.fernseher.filter((t) => t.radio_sender === x.id && t.ton === "radio").map((t) => t.name);
      const z = el(`<div class="zeile eintrag" data-id="${esc(x.id)}"><b>${esc(x.name)}</b><span class="leise umbruch">${esc(x.url)}</span>
        ${nutzer.length ? `<span class="marke gut">♪ ${esc(nutzer.join(", "))}</span>` : ""}
        <button class="knopf" name="bearbeiten">${esc(T.bearbeiten)}</button><button class="knopf gefahr" name="weg">${esc(T.entfernen)}</button></div>`);
      z.querySelector("[name=weg]").onclick = (e) => {                // seit 0.66: Rückfrage mit Verwendung (UI-Regel 8.11)
        if (!confirm(T.senderWegFrage(x.name) + (nutzer.length ? "\n\n" + T.ding.verwendetVon(nutzer.join(", ")) : ""))) return;
        aktion(e.target, async () => { const d = await senden(`/api/radio/sender/${encodeURIComponent(x.id)}/entfernen`); E = d.einstellungen; meineZeichnen(); });
      };
      z.querySelector("[name=bearbeiten]").onclick = () => {
        if (z.nextElementSibling && z.nextElementSibling.classList.contains("bearbeiten")) return z.nextElementSibling.remove();
        const f = el(`<div class="bearbeiten eintrag">
          <div class="zeile"><input type="text" name="name" value="${esc(x.name)}" aria-label="${esc(T.senderName)}"></div>
          <div class="zeile"><input type="url" name="url" value="${esc(x.url)}" aria-label="${esc(T.senderAdresse)}"></div>
          <div class="zeile"><button class="knopf haupt">${esc(T.speichern)}</button></div></div>`);
        f.querySelector("button").onclick = (e) => aktion(e.target, async () => {
          const d = await senden(`/api/radio/sender/${encodeURIComponent(x.id)}`,
                                 { name: f.querySelector("[name=name]").value, url: f.querySelector("[name=url]").value });
          E = d.einstellungen; meineZeichnen();
        });
        z.after(f);
      };
      m.appendChild(z);
    }
  };
  meineZeichnen();
  sprungOeffnen($("#meine"), undefined, (z) => z.querySelector("[name=bearbeiten]").click());   // seit 0.88: #radio/<kennung>
  $("[name=anzeigen]").onchange = (e) => speichernE({ radio: { anzeigen: e.target.checked } });
  $("#pufferOk").onclick = (e) => speichernE({ radio: { puffer_s: Number($("#puffer").value) } }, e.target);
  const hinzufuegen = (knopf, url, name) => aktion(knopf, async () => {
    const d = await senden("/api/radio/sender", { url, name }); E = d.einstellungen; meineZeichnen();
  }, T.hinzugefuegt);
  $("#sOk").onclick = (e) => hinzufuegen(e.target, $("#sUrl").value, $("#sName").value);
  $("#plDatei").onchange = async (e) => { const f = e.target.files[0]; if (f) $("#plText").value = (await f.text()).slice(0, 200000); };
  $("#plOk").onclick = (e) => aktion(e.target, async () => {
    $("#plErg").textContent = T.playlistPruefen;
    const d = await senden("/api/radio/playlist", { text: $("#plText").value });
    E = d.einstellungen; meineZeichnen();
    $("#plErg").innerHTML = `<p>${esc(T.playlistErgebnis(d.neu.length, d.doppelt))}</p>` +
      (d.fehler.length ? `<p class="warn">${(d.fehler_m || []).length
        ? d.fehler_m.map((m) => esc(`${m.name}: ${meldungText(m, m.text)}`)).join("<br>") : d.fehler.map(esc).join("<br>")}</p>` : "");
    if (d.neu.length) $("#plText").value = "";
  }, null);
  const senderListe = (ziel, liste) => {
    for (const x of liste) {
      const z = el(`<div class="zeile eintrag"><b>${esc(x.name)}</b>
        <span class="leise">${esc([x.region, x.codec, x.bitrate ? x.bitrate + " kbit/s" : "", x.stichworte].filter(Boolean).join(" · "))}</span>
        <button class="knopf">${esc(T.hinzu)}</button></div>`);
      z.querySelector("button").onclick = (e) => hinzufuegen(e.target, x.url, x.name);
      ziel.appendChild(z);
    }
  };
  $("#vLaden").onclick = (e) => aktion(e.target, async () => {
    const woerter = $("#woerter").value.split(",").map((w) => w.trim()).filter(Boolean);
    const d = await senden("/api/einstellungen", { radio: { region_woerter: woerter } }); E = d.einstellungen;
    $("#vInfo").textContent = T.vorschlaegeDauer;
    const r = await holen("/api/radio/vorschlaege");
    if (!r.ok) throw new Error(r.fehler);
    $("#vInfo").textContent = `${T.gefundenFuer}: ${[...r.woerter, ...(r.ort.laender || [])].join(", ")} · ${T.quelle}`;
    const ziel = $("#vorschlaege"); ziel.innerHTML = "";
    for (const g of ["naehe", "region", "land"]) {
      if (!r.gruppen[g].length) continue;
      ziel.appendChild(el(`<h3>${esc(T.gruppe[g])} (${r.gruppen[g].length})</h3>`));
      senderListe(ziel, r.gruppen[g]);
    }
  }, null);
  const nameSuchen = (e) => aktion(e.target, async () => {
    const r = await holen("/api/radio/suche?name=" + encodeURIComponent($("#nameSuche").value));
    if (!r.ok) throw new Error(r.fehler);
    $("#suchErg").innerHTML = ""; senderListe($("#suchErg"), r.sender);
  }, null);
  $("#nOk").onclick = nameSuchen;
  $("#nameSuche").onkeydown = (e) => { if (e.key === "Enter") nameSuchen({ target: $("#nOk") }); };
}

