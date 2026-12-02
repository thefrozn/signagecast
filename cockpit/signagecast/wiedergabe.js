// SignageCast – Verwaltung: Medien › Wiedergabe (seit 0.84): Wiedergabeberichte – was wie oft und wie lange lief
// (Playlist-Einträge, Dateien im Videofenster, Einspieler). Filter Zeitraum, Kanal, Gruppe, Datei, Schlagwort; Summen je
// Datei; Export als CSV (einzelne Zeilen). Ein- und Ausschalten und Aufbewahrung stehen unter Einstellungen › System ›
// Protokoll. Klassisches Skript wie die übrigen Teile; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
const WG_FILTER = {};
async function wiedergabeSeite(inhalt) {
  const W = T.wg, tag = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  if (!WG_FILTER.von) { WG_FILTER.bis = tag(new Date()); WG_FILTER.von = tag(new Date(Date.now() - 29 * 86400000)); }
  const gr = await holen("/api/gruppen").catch(() => ({ gruppen: [] }));
  const schlagwoerter = [...new Set(Object.values((E.mediathek || {}).dateien || {}).flatMap((x) => x.tags || []))].sort();
  const dauer = (s) => s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min` : s >= 60 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `${Math.round(s)} s`;
  const wahl = (id, leer, liste, wert) => `<select id="${id}"><option value="">${esc(leer)}</option>${liste.map(([k, n]) => `<option value="${esc(k)}" ${k === wert ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>`;
  inhalt.innerHTML = `<div class="kopfzeile"><h2>${esc(T.reiter.wiedergabe)}</h2><button class="knopf" id="wgCsv">${esc(W.csv)}</button></div>
    <p class="leise">${esc(W.text)}</p><p id="wgAus"></p><p id="wgCsvHinweis"></p>
    <div class="karte"><div class="zeile wg-filter">
      <label for="wgVon">${esc(W.von)}</label><input type="date" id="wgVon" value="${esc(WG_FILTER.von)}" data-frei>
      <label for="wgBis">${esc(W.bis)}</label><input type="date" id="wgBis" value="${esc(WG_FILTER.bis)}" data-frei>
      ${wahl("wgKanal", W.alleKanaele, E.fernseher.map((t) => [t.id, t.name]), WG_FILTER.kanal)}
      ${(gr.gruppen || []).length ? wahl("wgGruppe", W.alleGruppen, gr.gruppen.map((g) => [g.id, g.name]), WG_FILTER.gruppe) : ""}
      ${wahl("wgArt", W.alleArten, Object.entries(W.arten), WG_FILTER.art)}
      ${schlagwoerter.length ? wahl("wgSchlagwort", W.alleSchlagwoerter, schlagwoerter.map((s) => [s, s]), WG_FILTER.schlagwort) : ""}
      <input type="search" id="wgDatei" placeholder="${esc(W.datei)}" value="${esc(WG_FILTER.datei || "")}" aria-label="${esc(W.datei)}" data-frei>
      <button class="knopf haupt" id="wgZeigen">${esc(W.zeigen)}</button></div></div>
    <div id="wgErgebnis"><p class="leise">${esc(T.laedt)}</p></div>`;
  inhalt.querySelectorAll(".wg-filter select").forEach((s) => { s.dataset.frei = ""; });
  const filter = () => {
    for (const [k, id] of [["von", "#wgVon"], ["bis", "#wgBis"], ["kanal", "#wgKanal"], ["gruppe", "#wgGruppe"], ["art", "#wgArt"],
                           ["schlagwort", "#wgSchlagwort"], ["datei", "#wgDatei"]]) WG_FILTER[k] = $(id) ? $(id).value.trim() : "";
    return Object.fromEntries(Object.entries(WG_FILTER).filter(([, v]) => v));
  };
  const zeigen = async () => {
    const d = await holen("/api/wiedergabe?" + new URLSearchParams(filter()).toString());
    $("#wgAus").innerHTML = d.an ? "" : `<span class="warn">${esc(W.aus)}</span> <a href="#protokoll">${esc(W.einschalten)}</a>`;
    $("#wgErgebnis").innerHTML = d.summen.length ? `<p class="leise">${esc(W.summe(d.anzahl, d.summen.length))}</p>
      <div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(W.spDatei)}</th><th>${esc(W.spArt)}</th><th>${esc(W.spAnzahl)}</th>
        <th>${esc(W.spDauer)}</th><th>${esc(W.spVoll)}</th><th>${esc(W.spZuletzt)}</th></tr></thead><tbody>
      ${d.summen.map((x) => `<tr><td><b>${esc(x.name || x.datei)}</b>${(x.schlagwoerter || []).length ? `<br><span class="leise">${esc(x.schlagwoerter.join(", "))}</span>` : ""}</td>
        <td>${esc(W.arten[x.art] || x.art)}</td><td>${x.anzahl}</td><td>${esc(dauer(x.dauer_s))}</td>
        <td>${x.anzahl ? Math.round(100 * x.vollstaendig / x.anzahl) : 0} %</td>
        <td class="leise">${esc(new Date(x.zuletzt * 1000).toLocaleString(ORT(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }))}</td></tr>`).join("")}
      </tbody></table></div>` : `<p class="leise">${esc(W.keine)}</p>`;
  };
  $("#wgZeigen").onclick = (e) => aktion(e.target, zeigen, null);
  $("#wgDatei").onkeydown = (e) => { if (e.key === "Enter") aktion($("#wgZeigen"), zeigen, null); };
  $("#wgCsv").onclick = (e) => aktion(e.target, async () => {
    const r = await senden("/api/wiedergabe/csv", filter());
    herunterladen("/api/ablage", { id: r.id }, r.name, "text/csv");
    $("#wgCsvHinweis").innerHTML = r.gekuerzt ? `<span class="warn">${esc(W.gekuerzt)}</span>` : "";
  }, null);
  await zeigen();
}
