// SignageCast – Verwaltung: Kanäle › Gruppen (seit 0.82, UI-Regel Punkt 2: Liste, Detail mit Übersicht → Kanäle →
// Sammelaktionen → Verlauf, Löschen unten). Eine Gruppe vererbt nichts: Sammelaktionen schreiben in jeden Kanal, danach
// gilt die Einstellung am Kanal. Anlegen, Ändern und Löschen nur mit Rolle „Verwalten“ (Gruppen bestimmen Rechte); ein
// beschränkter Zugang sieht nur seine Gruppen (die Liste kommt so schon gefiltert vom Datendienst).
// Klassisches Skript wie die übrigen Teile; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
let GR_OFFEN = null, GR_TEIL = "uebersicht";
async function gruppenSeite(inhalt) {
  const D = T.ding, G = T.gr, verwalten = ROLLE === "verwalten", lesen = ROLLE === "lesen";
  let PZ = {};
  holen("/api/protokoll").then((d) => { PZ = d.zuletzt || {}; if (!GR_OFFEN && aktiv === "gruppen") zeichnen().catch(() => {}); }).catch(() => {});
  const kanalName = (id) => (E.fernseher.find((t) => t.id === id) || {}).name || id;
  const kanaeleText = (g) => g.kanaele.length ? g.kanaele.map(kanalName).join(", ") : G.keinKanal;
  const verwendung = (g) => g.zugaenge === undefined ? "" : g.zugaenge.length ? G.rechte(g.zugaenge.join(", ")) : G.nichtVerwendet;
  const zeichnen = async () => {
    const d = await holen("/api/gruppen");
    const liste = d.gruppen;
    if (!GR_OFFEN) {
      inhalt.innerHTML = `<div class="kopfzeile"><h2>${esc(T.reiter.gruppen)}</h2>${verwalten && d.bereit ? `<button class="knopf" id="grPlus">+ ${esc(G.neu)}</button>` : ""}</div>
        <p class="leise">${esc(G.text)}</p>${d.bereit ? "" : `<p class="schlecht">${esc(G.keineDb)}</p>`}
        ${liste.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(D.name)}</th><th>${esc(G.kanaele)}</th><th>${esc(D.verwendung)}</th><th>${esc(D.zuletzt)}</th><th></th></tr></thead><tbody>
          ${liste.map((g) => `<tr><td><b>${esc(g.name)}</b></td><td>${esc(G.kanaeleN(g.kanaele.length))}<br><span class="leise">${esc(kanaeleText(g))}</span></td>
            <td>${esc(verwendung(g) || "–")}</td><td class="leise">${esc(zuletztText(PZ, "gruppe:" + g.id))}</td>
            <td><button class="knopf" data-gr="${esc(g.id)}">${esc(D.oeffnen)}</button></td></tr>`).join("")}</tbody></table></div>`
          : `<p class="leise">${esc(G.keine)}</p>`}`;
      inhalt.querySelectorAll("[data-gr]").forEach((b) => { b.onclick = () => { GR_OFFEN = b.dataset.gr; GR_TEIL = "uebersicht"; zeichnen(); }; });
      if ($("#grPlus")) $("#grPlus").onclick = () => { GR_OFFEN = "+"; GR_TEIL = "kanaele"; zeichnen(); };
      return;
    }
    const neu = GR_OFFEN === "+";
    const g = neu ? { id: "", name: "", kanaele: [] } : liste.find((x) => x.id === GR_OFFEN);
    if (!g) { GR_OFFEN = null; return zeichnen(); }
    const teile = neu ? ["kanaele"] : lesen ? ["uebersicht", "kanaele", "verlauf"] : ["uebersicht", "kanaele", "sammel", "verlauf"];
    inhalt.innerHTML = `<div class="zeile"><button class="knopf" id="grZurueck">← ${esc(T.reiter.gruppen)}</button></div>
      <div class="karte"><h2>${esc(neu ? G.neu : g.name)}</h2>
        ${reiterLeiste("grzu", teile, (y) => y === "kanaele" ? G.kanaele : y === "sammel" ? G.sammel : D[y])}
        <div class="g-teil" data-teil="uebersicht"><div class="tabelle-rahmen"><table class="tabelle">
          <tr><td class="leise">${esc(G.kanaele)}</td><td>${esc(G.kanaeleN(g.kanaele.length))} – ${g.kanaele.length ? g.kanaele.map((id) => verweis("fernseher/" + id, kanalName(id))).join(", ") : esc(G.keinKanal)}</td></tr>
          ${verwendung(g) ? `<tr><td class="leise">${esc(D.verwendung)}</td><td>${esc(verwendung(g))}</td></tr>` : ""}
          <tr><td class="leise">${esc(D.zuletzt)}</td><td>${esc(zuletztText(PZ, "gruppe:" + g.id))}</td></tr></table></div></div>
        <div class="g-teil" data-teil="kanaele">${verwalten ? "" : nurAnsehen(G.nurAnsehen)}
          <div class="zeile"><label for="grName">${esc(G.name)}</label><input type="text" id="grName" maxlength="40" value="${esc(g.name)}" ${verwalten ? "" : "disabled"}></div>
          <div class="zeile">${E.fernseher.map((t) => `<label class="abstand-r"><input type="checkbox" name="grKanal" value="${esc(t.id)}" ${g.kanaele.includes(t.id) ? "checked" : ""} ${verwalten ? "" : "disabled"}> ${esc(t.name)}</label>`).join("")}</div>
          ${verwalten ? `<div class="zeile"><button class="knopf haupt" id="grOk">${esc(T.speichern)}</button></div>` : ""}</div>
        <div class="g-teil" data-teil="sammel"><p class="leise">${esc(G.sammelText)}</p>
          <div class="zeile"><label for="grArt">${esc(G.art)}</label><select id="grArt" data-frei>${Object.entries(G.arten).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></div>
          <div id="grWerte"></div>
          <div class="zeile"><button class="knopf" id="grVorschau">${esc(G.vorschau)}</button><button class="knopf haupt" id="grAnwenden" disabled>${esc(G.anwenden)}</button></div>
          <p id="grBetrifft" class="leise" aria-live="polite"></p></div>
        <div class="g-teil" data-teil="verlauf"><div data-verlauf></div></div>
        ${neu || !verwalten ? "" : `<div class="loeschen"><p class="leise">${esc(g.zugaenge && g.zugaenge.length ? G.wegRechte(g.zugaenge.join(", ")) : G.nichtVerwendet)}</p><button class="knopf gefahr" id="grWeg">${esc(T.entfernen)}</button></div>`}</div>`;
    // Sammelaktion: Werte je Art – dieselben Felder wie auf der Kanalseite
    const werte = () => {
      const art = $("#grArt").value, z = $("#grWerte");
      $("#grAnwenden").disabled = true; $("#grBetrifft").textContent = "";
      if (art === "layout") z.innerHTML = `<div class="zeile"><label>${esc(T.layoutWahl)}</label><select name="layout">${E.layouts.map((l) => `<option value="${esc(l.id)}">${esc(l.name)}</option>`).join("")}</select></div>`;
      else if (art === "zeitplan") {
        z.innerHTML = `<p class="leise">${esc(T.zeitplanText)} ${esc(G.zeitplanLeer)}</p><div name="zeiten"></div><button class="knopf" name="zeitPlus">${esc(T.zeitNeu)}</button>`;
        const zeiten = z.querySelector("[name=zeiten]");
        const anbinden = () => zeiten.querySelectorAll("[name=zweg]").forEach((b) => { b.onclick = () => b.parentElement.remove(); });
        z.querySelector("[name=zeitPlus]").onclick = () => { const r = el(zeitZeile({ von: "08:00", bis: "18:00", layout: E.layouts[0].id }));
          r.querySelectorAll("input, select").forEach((x) => { x.dataset.frei = ""; }); zeiten.appendChild(r); anbinden(); $("#grAnwenden").disabled = true; };
      } else if (art === "video") {
        z.innerHTML = `<div class="zeile"><label>${esc(T.videoQuelle)}</label><select name="video_quelle">${Object.keys(T.videoQuelleArt).map((x) => `<option value="${x}">${esc(T.videoQuelleArt[x])}</option>`).join("")}</select>
            <label>${esc(T.medienAlle)}</label><input type="number" name="medien_alle" min="1" max="20" value="3" class="b70"></div>
          <div class="zeile"><label>${esc(T.plist.medienAus)}</label><select name="medien_playlist"><option value="">${esc(T.plist.medienAlle)}</option>${((E.galerie || {}).ordner || []).map((o) =>
            `<option value="${esc(o.id)}">${esc(T.plist.playlist)} „${esc(o.name)}“</option>`).join("")}</select></div>`;
      } else {
        z.innerHTML = `<div class="zeile"><label>${esc(T.ton)}</label><select name="ton">${Object.keys(T.tonArt).map((x) => `<option value="${x}">${esc(T.tonArt[x])}</option>`).join("")}</select></div>
          <div class="zeile"><label>${esc(T.sender)}</label><select name="radio_sender" class="breit"><option value="">${esc(T.keinSender)}</option>
            ${E.radio.sender.map((x) => `<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")}</select></div>
          <div class="zeile"><label>${esc(T.lautstaerke)}</label><input type="number" name="lautstaerke" min="0" max="100" value="70" class="b70"> %</div>`;
      }
      // Sammel-Werte sind keine ungespeicherte Änderung der Gruppe (data-frei); eine neue Wahl braucht eine neue Vorschau
      z.querySelectorAll("input, select").forEach((x) => { x.dataset.frei = ""; x.addEventListener("change", () => { $("#grAnwenden").disabled = true; }); });
    };
    const daten = (vorschau) => {
      const art = $("#grArt").value, z = $("#grWerte"), w = (n) => z.querySelector(`[name=${n}]`);
      const d = { gruppe: g.id, art, vorschau };
      if (art === "layout") d.layout = w("layout").value;
      else if (art === "zeitplan") d.zeitplan = [...z.querySelectorAll("[name=zeiten] .zeile")].map((r) => ({ von: r.querySelector("[name=zvon]").value,
        bis: r.querySelector("[name=zbis]").value, layout: r.querySelector("[name=zlayout]").value }));
      else if (art === "video") Object.assign(d, { video_quelle: w("video_quelle").value, medien_alle: Number(w("medien_alle").value) || 3, medien_playlist: w("medien_playlist").value });
      else Object.assign(d, { ton: w("ton").value, radio_sender: w("radio_sender").value, lautstaerke: Math.max(0, Math.min(100, Number(w("lautstaerke").value) || 0)) });
      return d;
    };
    let betroffen = 0;
    const teil = (y) => {
      GR_TEIL = teile.includes(y) ? y : teile[0];
      inhalt.querySelectorAll(".g-teil").forEach((dd) => { dd.hidden = dd.dataset.teil !== GR_TEIL; });
      reiterMarkieren(inhalt, "grzu", GR_TEIL);
      if (GR_TEIL === "verlauf") verlaufZeichnen(inhalt.querySelector("[data-verlauf]"), "gruppe:" + g.id).catch(() => {});
    };
    reiterAnbinden(inhalt, "grzu", teil);
    teil(GR_TEIL);
    $("#grZurueck").onclick = () => { if (ungespeichert() && !confirm(T.ungespeichertFrage)) return; GR_OFFEN = null; zeichnen(); };
    if ($("#grArt")) { $("#grArt").onchange = werte; werte(); }
    if ($("#grVorschau")) $("#grVorschau").onclick = (e) => aktion(e.target, async () => {
      const r = await senden("/api/gruppen/sammel", daten(true));
      betroffen = r.anzahl;
      $("#grBetrifft").textContent = G.betrifft(r.anzahl, r.kanaele.map(kanalName).join(", "));
      $("#grAnwenden").disabled = false;
    }, null);
    if ($("#grAnwenden")) $("#grAnwenden").onclick = (e) => {
      if (!confirm(G.frage(betroffen, g.name))) return;
      aktion(e.target, async () => {
        const r = await senden("/api/gruppen/sammel", daten(false));
        if (r.einstellungen) E = r.einstellungen;
        $("#grAnwenden").disabled = true;
        $("#grBetrifft").textContent = G.erledigt(r.anzahl);
      }, G.erledigt(betroffen));
    };
    if ($("#grOk")) $("#grOk").onclick = (e) => aktion(e.target, async () => {
      const r = await senden("/api/gruppen", { aktion: neu ? "neu" : "aendern", id: g.id, name: $("#grName").value,
        kanaele: [...inhalt.querySelectorAll("[name=grKanal]:checked")].map((x) => x.value) });
      GR_OFFEN = r.gruppe.id; GR_TEIL = "uebersicht";
      await zeichnen();
    });
    if ($("#grWeg")) $("#grWeg").onclick = (e) => {
      if (!confirm(G.wegFrage(g.name) + (g.zugaenge && g.zugaenge.length ? "\n\n" + G.wegRechte(g.zugaenge.join(", ")) : ""))) return;
      aktion(e.target, async () => { await senden("/api/gruppen", { aktion: "loeschen", id: g.id }); GR_OFFEN = null; await zeichnen(); }, null);
    };
  };
  await zeichnen();
}
