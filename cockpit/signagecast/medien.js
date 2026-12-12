// SignageCast – Verwaltung: Medien: Einspieler, Dateien (Mediathek), Galerien.
// Teil der Verwaltung (seit 0.72.2 aus tv.js herausgelöst, Inhalt unverändert). Klassisches Skript ohne Module:
// alle Teile teilen sich die globalen Namen; Reihenfolge in index.html (Start zuletzt in tv.js).
"use strict";
// ---------- Einspieler ----------
// seit 0.66 (UI-Regel Punkt 2): Liste aller Einspieler, ein Einspieler mit Übersicht → Einstellungen → Verlauf, Löschen unten
let EP_OFFEN = null, EP_TEIL = "uebersicht";
async function einspielerSeite(inhalt) {
  let PZ = {};
  holen("/api/protokoll").then((d) => { PZ = d.zuletzt || {}; if (!EP_OFFEN && aktiv === "einspieler") zeichnen().catch(() => {}); }).catch(() => {});
  const D = T.ding;
  const kanaele = (x) => x.fernseher.length ? x.fernseher.map((id) => (E.fernseher.find((t) => t.id === id) || {}).name || id).join(", ") : T.al.alle;
  const stand = (st) => st.fehler ? [T.epFehler + ": " + meldungText(st.fehler_m, st.fehler), "schlecht"] : st.stand ? [T.epStand + ": " + st.stand.replace("T", " ").slice(0, 16), ""] : ["", ""];
  const zeichnen = async () => {
    const d = await holen("/api/einspieler");
    const liste = d.einspieler;
    if (!EP_OFFEN) {
      inhalt.innerHTML = `<div class="kopfzeile"><h2>${esc(T.reiter.einspieler)}</h2><button class="knopf" id="epPlus">+ ${esc(T.epNeu)}</button></div>
        <p class="leise">${esc(T.epText)}</p>
        ${liste.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(D.name)}</th><th>${esc(D.status)}</th><th>${esc(D.verwendung)}</th><th>${esc(D.zuletzt)}</th><th></th></tr></thead><tbody>
          ${liste.map((x) => { const [t, k] = stand(d.stand[x.id] || {}); return `<tr><td><b>${esc(x.name)}</b><br><span class="leise">${esc(T.epQuelleArt[x.quelle] || x.quelle)}</span></td>
            <td class="${x.aktiv ? "gut" : ""}">${esc(x.aktiv ? T.epAn(x.minuten.map((m) => ":" + String(m).padStart(2, "0")).join(" "), x.von, x.bis) : T.ka.aus)}${t ? `<br><span class="${k || "leise"}">${esc(t)}</span>` : ""}</td>
            <td>${esc(kanaele(x))}</td><td class="leise">${esc(zuletztText(PZ, "einspieler:" + x.id))}</td>
            <td><button class="knopf" data-ep="${esc(x.id)}">${esc(D.oeffnen)}</button></td></tr>`; }).join("")}</tbody></table></div>`
          : `<p class="leise">${esc(T.epKeine)}</p>`}`;
      inhalt.querySelectorAll("[data-ep]").forEach((b) => { b.onclick = () => { EP_OFFEN = b.dataset.ep; EP_TEIL = "uebersicht"; zeichnen(); }; });
      $("#epPlus").onclick = () => { EP_OFFEN = "+"; EP_TEIL = "einst"; zeichnen(); };
      return;
    }
    const neuX = { id: Math.random().toString(36).slice(2, 10).replace(/[^a-z0-9]/g, "a").padEnd(8, "x"), name: "tagesschau in 100 Sekunden",
      quelle: "tagesschau100", url: "", minuten: [0, 30], von: "06:00", bis: "23:00", ton: true, fernseher: E.fernseher.filter((t) => KANAELE.length && eigenerKanal(t.id)).map((t) => t.id), aktiv: true, puffer: "vorab", vorab_mb: 0, vorlauf_s: 10 };
    const x = EP_OFFEN === "+" ? neuX : liste.find((y) => y.id === EP_OFFEN);
    if (!x) { EP_OFFEN = null; return zeichnen(); }
    const neu = EP_OFFEN === "+";
    const [t, k] = stand(d.stand[x.id] || {});
    inhalt.innerHTML = `<div class="zeile"><button class="knopf" id="epZurueck">← ${esc(T.reiter.einspieler)}</button></div>
      <div class="karte"><h2>${esc(x.name)}</h2>
        ${reiterLeiste("epzu", (neu ? ["einst"] : ["uebersicht", "einst", "verlauf"]), (y) => y === "einst" ? D.einstellungen : D[y])}
        <div class="g-teil" data-teil="uebersicht">${neu ? "" : `<div class="tabelle-rahmen"><table class="tabelle">
          <tr><td class="leise">${esc(D.status)}</td><td class="${x.aktiv ? "gut" : ""}">${esc(x.aktiv ? T.epAn(x.minuten.map((m) => ":" + String(m).padStart(2, "0")).join(" "), x.von, x.bis) : T.ka.aus)}</td></tr>
          <tr><td class="leise">${esc(T.epQuelle)}</td><td>${esc(T.epQuelleArt[x.quelle] || x.quelle)}</td></tr>
          <tr><td class="leise">${esc(D.verwendung)}</td><td>${esc(kanaele(x))}</td></tr>
          ${t ? `<tr><td class="leise">${esc(T.epStand)}</td><td class="${k}">${esc(t)}</td></tr>` : ""}
          <tr><td class="leise">${esc(D.zuletzt)}</td><td>${esc(zuletztText(PZ, "einspieler:" + x.id))}</td></tr></table></div>
          ${einspielerGesperrt(x) ? "" : `<h3>${esc(D.schnell)}</h3><div class="zeile"><button class="knopf" id="epJetzt">${esc(T.epJetzt)}</button></div>`}`}</div>
        ${!neu && einspielerGesperrt(x) ? nurAnsehen(T.zg.einspielerFremd) : ""}
        <div class="g-teil" data-teil="einst"><div id="epListe"></div><div class="zeile"><button class="knopf haupt" id="epOk" ${!neu && einspielerGesperrt(x) ? "hidden" : ""}>${esc(T.speichern)}</button></div></div>
        <div class="g-teil" data-teil="verlauf"><div data-verlauf></div></div>
        ${neu || einspielerGesperrt(x) ? "" : `<div class="loeschen"><p class="leise">${esc(D.verwendetVon(kanaele(x)))}</p><button class="knopf gefahr" id="epWeg">${esc(T.entfernen)}</button></div>`}</div>`;
    const ziel = $("#epListe");
    const karte = (x) => {
      const st = d.stand[x.id] || {};
      const andere = x.minuten.filter((m) => ![0, 15, 30, 45].includes(m));
      const k = el(`<div class="karte ep" data-id="${esc(x.id)}">
        <div class="zeile"><label>${esc(T.epAktiv)}</label>${schalter("aktiv", x.aktiv)}<input type="text" name="name" value="${esc(x.name)}" placeholder="Name"></div>
        <div class="zeile"><label>${esc(T.epQuelle)}</label><select name="quelle" class="breit">${Object.keys(T.epQuelleArt).map((q) => `<option value="${q}" ${q === x.quelle ? "selected" : ""}>${esc(T.epQuelleArt[q])}</option>`).join("")}</select></div>
        <div class="zeile" name="urlZeile"><label>${esc(T.epUrl)}</label><input type="url" name="url" value="${esc(x.url)}"></div>
        <div class="zeile" name="plZeile"><label>${esc(T.plist.playlist)}</label><select name="playlist" class="breit">${(E.galerie.ordner || []).map((o) =>
          `<option value="${esc(o.id)}" ${o.id === x.playlist ? "selected" : ""}>${esc(o.name)}</option>`).join("")}</select>${oeffnenKnopf("galerie", "playlist", "galerie", x.playlist)}</div>
        <div class="zeile"><label>${esc(T.epMinuten)}</label>${[0, 15, 30, 45].map((m) => `<label><input type="checkbox" name="m${m}" ${x.minuten.includes(m) ? "checked" : ""}> :${String(m).padStart(2, "0")}</label>`).join("")}
          <input type="text" name="andere" value="${esc(andere.join(","))}" placeholder="${esc(T.epAndere)}" class="b150"></div>
        <div class="zeile"><label>${esc(T.epZeit)}</label><input type="time" name="von" value="${esc(x.von)}"> – <input type="time" name="bis" value="${esc(x.bis)}">
          <label><input type="checkbox" name="ton" ${x.ton ? "checked" : ""}> ${esc(T.epTon)}</label></div>
        <div class="zeile"><label>${esc(T.epFernseher)}</label>${E.fernseher.map((t) => `<label><input type="checkbox" name="tv_${esc(t.id)}" ${x.fernseher.includes(t.id) ? "checked" : ""} ${eigenerKanal(t.id) ? "" : "disabled"}> ${esc(t.name)}</label>`).join("")}</div>
        <div class="zeile" name="pufferZeile"><label>${esc(T.epPuffer)}</label><select name="puffer">${Object.keys(T.epPufferArt).map((k) => `<option value="${k}" ${k === (x.puffer || "vorab") ? "selected" : ""}>${esc(T.epPufferArt[k])}</option>`).join("")}</select>
          <span name="mengeTeil"><label>${esc(T.epMenge)}</label><select name="menge"><option value="komplett" ${x.vorab_mb ? "" : "selected"}>${esc(T.epKomplett)}</option>
            <option value="mb" ${x.vorab_mb ? "selected" : ""}>${esc(T.epMb)}</option></select>
            <input type="number" name="vorab_mb" min="1" max="2000" value="${x.vorab_mb || 20}" class="b90"></span>
          <span name="vorlaufTeil"><label>${esc(T.epVorlauf)}</label><input type="number" name="vorlauf_s" min="0" max="60" value="${x.vorlauf_s ?? 10}" class="b80"></span></div>
        <p class="leise" name="pufferText">${esc(T.epPufferText)}</p>
        <div class="zeile"><span class="leise">${st.stand ? esc(T.epStand) + ": " + esc(st.stand.replace("T", " ")) : ""}${st.fehler ? ` <span class="schlecht">${esc(T.epFehler)}: ${esc(meldungText(st.fehler_m, st.fehler))}</span>` : ""}
          ${st.vorab ? " · " + esc(T.epVorab((st.vorab.groesse / 1048576).toFixed(1), st.vorab.komplett ? 0 : (st.vorab.gesamt / 1048576).toFixed(1), (st.vorab.stand || "").replace("T", " ").slice(0, 16))) : ""}
          ${st.vorab_fehler ? ` <span class="schlecht">${esc(T.vorabFehler ? T.vorabFehler + ": " + meldungText(st.vorab_fehler_m, st.vorab_fehler) : st.vorab_fehler)}</span>` : ""}</span>
          </div></div>`);
      const urlSicht = () => {
        const q = k.querySelector("[name=quelle]").value, p = k.querySelector("[name=puffer]").value;
        k.querySelector("[name=urlZeile]").style.display = q === "tagesschau100" || q === "playlist" ? "none" : "";
        k.querySelector("[name=plZeile]").style.display = q === "playlist" ? "" : "none";       // seit 0.74
        // YouTube lässt sich nicht puffern (eine Playlist liegt schon hier); Menge nur bei „vorab“, Sekunden nur bei „Vorlauf“
        k.querySelector("[name=pufferZeile]").style.display = q === "youtube" || q === "playlist" ? "none" : "";
        k.querySelector("[name=pufferText]").style.display = q === "youtube" || q === "playlist" ? "none" : "";
        k.querySelector("[name=mengeTeil]").style.display = p === "vorab" ? "" : "none";
        k.querySelector("[name=vorab_mb]").style.display = k.querySelector("[name=menge]").value === "mb" ? "" : "none";
        k.querySelector("[name=vorlaufTeil]").style.display = p === "vorlauf" ? "" : "none";
      };
      for (const n of ["quelle", "puffer", "menge"]) k.querySelector(`[name=${n}]`).onchange = urlSicht;
      urlSicht();
      return k;
    };
    ziel.appendChild(karte(x));
    const teil = (y) => {
      EP_TEIL = neu ? "einst" : y;
      inhalt.querySelectorAll(".g-teil").forEach((dd) => { dd.hidden = dd.dataset.teil !== EP_TEIL; });
      reiterMarkieren(inhalt, "epzu", EP_TEIL);
      if (EP_TEIL === "verlauf") verlaufZeichnen(inhalt.querySelector("[data-verlauf]"), "einspieler:" + x.id).catch(() => {});
    };
    reiterAnbinden(inhalt, "epzu", (x) => teil(x));
    teil(EP_TEIL);
    $("#epZurueck").onclick = () => { if (ungespeichert() && !confirm(T.ungespeichertFrage)) return; EP_OFFEN = null; zeichnen(); };
    if ($("#epJetzt")) $("#epJetzt").onclick = (e) => aktion(e.target, () => senden(`/api/einspieler/${encodeURIComponent(x.id)}/jetzt`), T.epJetztOk);
    if ($("#epWeg")) $("#epWeg").onclick = (e) => {
      if (!confirm(T.epWegFrage(x.name))) return;
      aktion(e.target, async () => { await speichernE({ einspieler: liste.filter((y) => y.id !== x.id) }); EP_OFFEN = null; await zeichnen(); }, null);
    };
    $("#epOk").onclick = async (e) => {
      const gelesen = [...ziel.querySelectorAll(".ep")].map((k) => {
        const w = (n) => k.querySelector(`[name=${n}]`);
        const minuten = [0, 15, 30, 45].filter((m) => w("m" + m).checked)
          .concat(w("andere").value.split(",").map((x) => parseInt(x, 10)).filter((x) => x >= 0 && x <= 59));
        return { id: k.dataset.id, name: w("name").value, quelle: w("quelle").value, url: w("url").value.trim(), playlist: w("playlist").value,
                 minuten: minuten.length ? minuten : [0],
                 von: w("von").value, bis: w("bis").value, ton: w("ton").checked, aktiv: w("aktiv").checked,
                 fernseher: E.fernseher.filter((t) => w("tv_" + t.id).checked).map((t) => t.id),
                 puffer: w("puffer").value, vorlauf_s: Number(w("vorlauf_s").value) || 0,
                 vorab_mb: w("menge").value === "mb" ? Math.max(1, Number(w("vorab_mb").value) || 20) : 0 };
      });
      const vorher = E;
      await speichernE({ einspieler: neu ? [...liste, gelesen[0]] : liste.map((y) => y.id === x.id ? gelesen[0] : y) }, e.target);
      if (E === vorher) return;                                    // Fehler: Eingaben bleiben stehen
      EP_OFFEN = gelesen[0].id; EP_TEIL = "uebersicht";
      await zeichnen();
      setTimeout(() => { if (aktiv === "einspieler" && EP_OFFEN === gelesen[0].id) zeichnen().catch(() => {}); }, 4000);   // Stand/Fehler nachladen
    };
  };
  await zeichnen();
}

// ---------- Dateien (seit 0.72, vorher „Bilder & Videos“): die Mediathek – alle Bilder, Videos und PDFs an einem Ort ----------
// Wo eigene Medien laufen (seit 0.66): Kanäle mit Videoquelle „eigene Medien“/„gemischt“ und Layouts mit Videofenster aus eigenen Medien
function medienVerwendung() {
  const k = E.fernseher.filter((t) => ["medien", "gemischt"].includes(t.video_quelle)).map((t) => t.name);
  const l = E.layouts.filter((x) => (x.elemente || []).some((el) => el.typ === "video" && el.sichtbar !== false && (el.optionen || {}).herkunft === "medien")).map((x) => x.name);
  return [k.length ? T.reiter.fernseher + ": " + k.join(", ") : "", l.length ? T.bereiche.layout + ": " + l.join(", ") : ""].filter(Boolean).join("; ");
}
let MT_SUCHE = "", MT_ART = "", MT_TAG = "", MT_STATUS = "", MT_OFFEN = null, MT_MEHR = 60;
const mtDatum = (w) => { if (!w) return ""; const d = new Date(w.length === 10 ? w + "T00:00" : w);
  return d.toLocaleDateString(ORT(), { day: "2-digit", month: "2-digit", year: d.getFullYear() === new Date().getFullYear() ? undefined : "numeric" })
    + (w.length > 10 ? " " + w.slice(11, 16) : ""); };
const mtStatusText = (r) => { const S = T.mt; return r.status === "ab" ? S.statusAb(mtDatum(r.status_wert)) : r.status === "bald" ? S.statusBald(mtDatum(r.status_wert))
  : r.status === "abgelaufen" ? S.statusWeg(mtDatum(r.status_wert)) : r.bis ? S.statusBis(mtDatum(r.bis)) : S.statusLaeuft; };
const mtStatusKlasse = (r) => r.status === "abgelaufen" ? "schlecht" : r.status === "bald" || r.status === "ab" ? "warn" : "gut";
const mtArtText = (r) => { const S = T.mt; if (r.art === "video") return `${S.art.video} · ${Math.floor(r.dauer_s / 60)}:${String(Math.round(r.dauer_s % 60)).padStart(2, "0")}`;
  if (r.art === "pdf") return `${S.art.pdf} · ${T.galSeiten(r.seiten)}`; return S.art.bild + (r.medium && r.videofenster ? ` · ${r.dauer_s} s` : ""); };
// Verwendung einer Datei: Videofenster (Kanäle/Layouts mit eigenen Medien), Galerien (mit ihren Layouts), Layouts mit PDF-Baustein
const mtVerwendung = (r) => {
  const S = T.mt, teile = [];
  if (r.videofenster) teile.push(S.videofenster + (medienVerwendung() ? "" : " " + S.ohneKanal));
  r.galerien.forEach((g) => { const o = E.galerie.ordner.find((x) => x.id === g); if (o) teile.push(S.galerie(o.name)); });
  r.pdf_layouts.forEach((l) => { const x = E.layouts.find((y) => y.id === l); if (x) teile.push(S.layout(x.name)); });
  return teile;
};
// „Wie lange?“ – bis wann eine neue Datei läuft (leer = immer)
const mtBisVon = (wahl) => {
  const d = new Date(), iso = (x) => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
  if (wahl === "sonntag") { d.setDate(d.getDate() + (7 - d.getDay()) % 7); return iso(d); }
  if (wahl === "woche") { d.setDate(d.getDate() + 7); return iso(d); }
  if (wahl === "monat") { d.setMonth(d.getMonth() + 1); return iso(d); }
  return "";
};
async function medienSeite(inhalt) {
  const STUECK = 3 * 1024 * 1024;               // 3 MB je Stück (als Base64 unter der Grenze des Dienstes)
  const S = T.mt;
  let k = await holen("/api/mediathek"), urls = [], neuOffen = false, wieLange = "", stand = "", beobachten = null;
  if (SPRUNG) { MT_OFFEN = SPRUNG; MT_SUCHE = MT_ART = MT_TAG = MT_STATUS = ""; SPRUNG = null; }   // seit 0.88: #medien/<prüfsumme>
  const ziele = () => ({ videofenster: $("#mtZielVideo").checked, galerien: [...inhalt.querySelectorAll("[name=mtZielGal]:checked")].map((x) => x.value),
                         tags: $("#mtTags").value, ab: $("#mtAb").value, bis: wieLange === "datum" ? $("#mtBis").value : mtBisVon(wieLange) });
  const neuLaden = async () => { k = await holen("/api/mediathek"); await zeichnen(); };
  const auftraegeBeobachten = () => {           // laufende Umwandlungen: alle 3 s den Stand holen
    clearTimeout(beobachten);
    if (!k.auftraege.some((a) => !a.fehler)) return;
    beobachten = setTimeout(async () => {
      if (aktiv !== "medien") return;
      const vorher = k.auftraege.length;
      try { k = await holen("/api/mediathek"); } catch (_) { return auftraegeBeobachten(); }
      if (k.auftraege.length !== vorher || !k.auftraege.length) { E = await holen("/api/einstellungen").then((d) => d.einstellungen || E).catch(() => E); await zeichnen(); }
      else { const z = $("#mtAuftraege"); if (z) z.innerHTML = auftraegeHtml(); auftraegeBeobachten(); }
    }, 3000);
  };
  const auftraegeHtml = () => k.auftraege.map((a) => `<div class="zeile"><span>🎬 ${esc(a.name)}</span>
      ${a.fehler ? `<span class="schlecht">✗ ${esc(meldungText({ code: a.fehler }, a.fehler_text))}</span><button class="knopf" data-verwerfen="${esc(a.id)}">✕</button>`
                 : `<span class="leise">${esc(a.laeuft ? S.wandelt(a.stand) : S.wartet)}</span>`}</div>`).join("");
  const zeichnen = async () => {
    urls.forEach((u) => URL.revokeObjectURL(u)); urls = [];
    const alle = k.dateien, D = T.ding;
    const l = alle.filter((r) => (!MT_SUCHE || (r.name + " " + r.tags.join(" ")).toLowerCase().includes(MT_SUCHE.toLowerCase()))
      && (!MT_ART || r.art === MT_ART) && (!MT_TAG || r.tags.includes(MT_TAG))
      && (MT_STATUS ? (MT_STATUS === "aktiv" ? !["abgelaufen", "ab"].includes(r.status) : r.status === MT_STATUS) : true));
    const gals = E.galerie.ordner;
    inhalt.innerHTML = `<div class="kopfzeile"><h2>${esc(T.reiter.medien)}</h2><button class="knopf haupt" id="mtNeu">+ ${esc(S.hochladen)}</button></div>
      <div class="karte" id="mtNeuKarte" ${neuOffen ? "" : "hidden"}><h3>${esc(S.hochladen)}</h3>
        <div class="zeile"><input type="file" id="mtDatei" data-so="aus" multiple accept="image/*,video/*,.mov,.mkv,.avi,application/pdf">
          <button class="knopf" id="mtOrt" hidden>📁 ${esc(SOT().wahl)}</button></div>
        <p><b>${esc(S.woLaufen)}</b></p>
        <div class="zeile"><label><input type="checkbox" id="mtZielVideo" checked> ${esc(S.videofenster)}</label>
          ${gals.map((o) => `<label><input type="checkbox" name="mtZielGal" value="${esc(o.id)}"> ${esc(S.galerie(o.name))}</label>`).join("")}</div>
        <p class="leise">${esc(S.woText)}</p>
        <p><b>${esc(S.wieLange)}</b></p>
        <div class="zeile" id="mtWie">${["", "sonntag", "woche", "monat", "datum"].map((w) => `<button type="button" class="knopf ${w === wieLange ? "an" : ""}" data-wie="${w}">${esc(S.wie[w || "immer"])}</button>`).join("")}
          <input type="date" id="mtBis" aria-label="${esc(S.bis)}" ${wieLange === "datum" ? "" : "hidden"}></div>
        ${erweitert(S.mehrAngaben, `
          <div class="zeile"><label for="mtAb">${esc(S.ab)}</label><input type="date" id="mtAb"></div>
          <div class="zeile"><label for="mtTags">${esc(S.tags)}</label><input type="text" id="mtTags" class="flex1" placeholder="${esc(S.tagsBeispiel)}"></div>`)}
        <div class="zeile"><button class="knopf haupt" id="mtHoch">${esc(S.hochladenLos)}</button></div>
        <p class="leise" id="mtStand">${esc(stand)}</p>
        <p class="leise">${esc(k.umwandeln ? S.umwandelnAn : S.umwandelnAus)} <a href="#zustand">${esc(T.bereiche.system)} → ${esc(T.reiter.zustand)}</a> · ${esc(T.medSicherung)}</p></div>
      <div id="mtAuftraege">${auftraegeHtml()}</div>
      <p class="leise">${esc(medienVerwendung() ? T.medLaeuft(medienVerwendung()) : T.medUnbenutzt)}</p>
      ${alle.length ? `<div class="zeile"><input type="search" id="mtSuche" placeholder="${esc(D.suchen)}" aria-label="${esc(D.suchen)}" value="${esc(MT_SUCHE)}">
        <select id="mtArt" aria-label="${esc(S.artWahl)}">${["", "bild", "video", "pdf"].map((a) => `<option value="${a}" ${a === MT_ART ? "selected" : ""}>${esc(a ? S.arten[a] : S.alleArten)}</option>`).join("")}</select>
        <select id="mtStatus" aria-label="${esc(D.status)}">${["", "aktiv", "bald", "ab", "abgelaufen"].map((a) => `<option value="${a}" ${a === MT_STATUS ? "selected" : ""}>${esc(S.filter[a || "alle"])}</option>`).join("")}</select></div>
        ${k.tags.length ? `<div class="marken">${k.tags.map((t) => `<button type="button" class="marke ${t === MT_TAG ? "gut" : ""}" data-tag="${esc(t)}">#${esc(t)}</button>`).join("")}</div>` : ""}
        ${l.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th></th><th>${esc(D.name)}</th><th>${esc(S.artSpalte)}</th><th>${esc(D.status)}</th><th>${esc(D.verwendung)}</th><th>${esc(S.hinzu)}</th><th></th></tr></thead><tbody>
          ${l.slice(0, MT_MEHR).map((r) => { const v = mtVerwendung(r); return `<tr data-id="${esc(r.id)}"><td><span class="mtvorschau">${r.art === "video" ? "🎬" : r.art === "pdf" ? "📄" : "🖼"}</span></td>
            <td><b>${esc(r.name)}</b>${r.tags.length ? `<br><span class="leise">${r.tags.map((t) => "#" + esc(t)).join(" ")}</span>` : ""}</td>
            <td>${esc(mtArtText(r))}</td><td><span class="${mtStatusKlasse(r)}">${esc(mtStatusText(r))}</span></td>
            <td>${v.length ? esc(v.join(", ")) : `<span class="leise">${esc(D.nichtVerwendet)}</span>`}</td>
            <td class="leise">${r.zeit ? esc(new Date(r.zeit * 1000).toLocaleDateString(ORT(), { day: "2-digit", month: "2-digit", year: "2-digit" })) : "–"}</td>
            <td><button class="knopf" data-bearbeiten="${esc(r.id)}">${esc(S.bearbeiten)}</button></td></tr>
            ${MT_OFFEN === r.id ? `<tr class="mtdetail"><td colspan="7">${detailHtml(r, v)}</td></tr>` : ""}`; }).join("")}</tbody></table></div>
          ${l.length > MT_MEHR ? `<div class="zeile"><button class="knopf" id="mtMehr">${esc(S.mehr(l.length - MT_MEHR))}</button></div>` : ""}`
          : `<p class="leise">${esc(D.keine)}</p>`}`
      : `<p class="leise">${esc(S.leer)}</p>`}`;
    // Vorschaubilder (klein, vom Server einmal erzeugt)
    inhalt.querySelectorAll("tr[data-id]").forEach((z) => {
      dienstBinaer.get(`/mediathek/vorschau/${z.dataset.id}.jpg`, {}, {}).then((d) => {
        const b = document.createElement("img"); b.src = URL.createObjectURL(new Blob([d])); b.alt = ""; urls.push(b.src);
        const ziel = z.querySelector(".mtvorschau"); if (ziel) ziel.replaceChildren(b);
      }).catch(() => {});
    });
    $("#mtNeu").onclick = () => { neuOffen = !neuOffen; $("#mtNeuKarte").hidden = !neuOffen; };
    inhalt.querySelectorAll("[data-wie]").forEach((b) => { b.onclick = () => {
      wieLange = b.dataset.wie; inhalt.querySelectorAll("[data-wie]").forEach((x) => x.classList.toggle("an", x === b)); $("#mtBis").hidden = wieLange !== "datum"; }; });
    inhalt.querySelectorAll("[data-verwerfen]").forEach((b) => { b.onclick = (e) => aktion(e.target, async () => { k = await senden("/api/mediathek/umwandlung-verwerfen", { id: b.dataset.verwerfen }); await zeichnen(); }); });
    if ($("#mtSuche")) {
      $("#mtSuche").oninput = (e) => { MT_SUCHE = e.target.value; const pos = e.target.selectionStart; zeichnen().then(() => { const s = $("#mtSuche"); s.focus(); s.setSelectionRange(pos, pos); }); };
      $("#mtArt").onchange = (e) => { MT_ART = e.target.value; zeichnen(); };
      $("#mtStatus").onchange = (e) => { MT_STATUS = e.target.value; zeichnen(); };
    }
    inhalt.querySelectorAll("[data-tag]").forEach((b) => { b.onclick = () => { MT_TAG = MT_TAG === b.dataset.tag ? "" : b.dataset.tag; zeichnen(); }; });
    if ($("#mtMehr")) $("#mtMehr").onclick = () => { MT_MEHR += 60; zeichnen(); };
    inhalt.querySelectorAll("[data-bearbeiten]").forEach((b) => { b.onclick = () => { MT_OFFEN = MT_OFFEN === b.dataset.bearbeiten ? null : b.dataset.bearbeiten; zeichnen(); }; });
    const offen = MT_OFFEN && alle.find((r) => r.id === MT_OFFEN);
    if (offen) detailAn(offen);
    soLaden().then((d) => { if (d.orte.length && $("#mtOrt")) $("#mtOrt").hidden = false; }).catch(() => {});
    $("#mtOrt").onclick = async () => {               // direkt aus einem Speicherort (der Server holt die Datei)
      const wahl = await soWaehlen({ filter: /\.(jpe?g|png|webp|gif|heic|heif|mp4|m4v|mov|mkv|webm|avi|pdf)$/i, mehrere: true });
      if (!wahl || !wahl.length) return;
      const r = await soHolenViele(wahl, Object.assign({ zweck: "mediathek" }, ziele()), (t) => { $("#mtStand").textContent = t; });
      stand = SOT().uebernommen(r.ok, wahl.length - r.ok) + (r.abbruch ? ` – ${r.abbruch}` : "") + (r.fehler.length ? " – " + r.fehler.slice(0, 3).join(" · ") : "");
      if (r.letzte && r.letzte.einstellungen) E = r.letzte.einstellungen;
      melden(stand, !!(r.abbruch || r.fehler.length)); await neuLaden();
    };
    $("#mtHoch").onclick = (e) => aktion(e.target, async () => {
      const dateien = [...$("#mtDatei").files], z = ziele(), fehler = [];
      if (!dateien.length) throw new Error(S.keineDatei);
      let ok = 0;
      for (const f of dateien) {
        const kennung = Math.random().toString(36).slice(2, 12).replace(/[^a-z0-9]/g, "a").padEnd(10, "x");
        const teile = Math.max(1, Math.ceil(f.size / STUECK));
        try {
          let d = null;
          for (let nr = 0; nr < teile; nr++) {
            const roh = new Uint8Array(await f.slice(nr * STUECK, (nr + 1) * STUECK).arrayBuffer());
            let bin = ""; for (let i = 0; i < roh.length; i += 0x8000) bin += String.fromCharCode(...roh.subarray(i, i + 0x8000));
            d = await senden("/api/medien/teil", Object.assign({ kennung, nr, daten: btoa(bin), fertig: nr === teile - 1, name: f.name.replace(/\.[^.]+$/, ""), gesamt: f.size, zweck: "mediathek" }, z));
            $("#mtStand").textContent = T.medLaedt(f.name, Math.round((nr + 1) / teile * 100));
          }
          if (d && d.einstellungen) E = d.einstellungen;
          ok++;
        } catch (ex) { fehler.push(`${f.name}: ${ex.message}`); }
      }
      stand = S.fertig(ok, dateien.length) + (fehler.length ? " – " + fehler.slice(0, 3).join(" · ") : "");
      await neuLaden();
      if (fehler.length) throw new Error(stand);
    }, S.hochgeladen);
    auftraegeBeobachten();
  };
  // Bearbeiten einer Datei (UI-Regel Punkt 12: kleine Dinge ohne eigene Detailseite – aufklappen in der Liste)
  const detailHtml = (r, v) => { const D = T.ding, frei = E.galerie.ordner.filter((o) => !r.galerien.includes(o.id));
    return `<div class="zeile"><label for="mtName">${esc(D.name)}</label><input type="text" id="mtName" class="flex1" maxlength="80" value="${esc(r.name)}"></div>
      <div class="zeile"><label for="mtETags">${esc(S.tags)}</label><input type="text" id="mtETags" class="flex1" value="${esc(r.tags.join(", "))}" placeholder="${esc(S.tagsBeispiel)}"></div>
      <div class="zeile"><label for="mtEAb">${esc(S.ab)}</label><input type="date" id="mtEAb" value="${esc(r.ab.slice(0, 10))}">
        <label for="mtEBis">${esc(S.bis)}</label><input type="date" id="mtEBis" value="${esc(r.bis.slice(0, 10))}"></div>
      <p class="leise">${esc(S.gueltigText)}</p>
      <p class="leise" id="mtELief" aria-live="polite"></p>
      ${r.medium ? `<div class="zeile"><label>${schalter("mtEVideo", r.videofenster)} ${esc(S.imVideofenster)}</label>
        ${r.art === "bild" ? `<label for="mtEDauer">${esc(T.medDauer)}</label><input type="number" id="mtEDauer" class="b80" min="1" max="3600" value="${r.dauer_s}">` : ""}</div>` : ""}
      <div class="zeile"><button class="knopf haupt" id="mtESpeichern">${esc(T.speichern)}</button></div>
      ${r.art !== "video" && frei.length ? `<div class="zeile"><label for="mtEGal">${esc(S.zurGalerie)}</label><select id="mtEGal">${frei.map((o) => `<option value="${esc(o.id)}">${esc(o.name)}</option>`).join("")}</select>
        <button class="knopf" id="mtEGalOk">${esc(S.hinzufuegen)}</button></div>` : ""}
      ${r.galerien.length ? `<p>${esc(S.inPlaylists)}: ${r.galerien.map((g) => E.galerie.ordner.find((x) => x.id === g)).filter(Boolean)
        .map((o) => verweis("galerie/" + o.id, o.name, dingProblem("galerie", o.id))).join(", ")}</p>` : ""}
      <div class="loeschen"><p class="leise">${esc(v.length ? D.verwendetVon(v.join(", ")) : D.nichtVerwendet)}</p>
        <button class="knopf gefahr" id="mtEWeg">${esc(S.loeschen)}</button></div>`; };
  const detailAn = (r) => {
    // seit 0.84: wie oft die Datei zuletzt lief (Wiedergabeberichte) – nachgeladen, damit das Aufklappen nicht wartet
    holen("/api/wiedergabe/datei?h=" + encodeURIComponent(r.h || r.id)).then((d) => {
      if ($("#mtELief") && d.ok && d.an) $("#mtELief").innerHTML = `${esc(T.wg.lief(d.anzahl_30_tage))} · <a href="#wiedergabe">${esc(T.reiter.wiedergabe)}</a>`;
    }).catch(() => {});
    $("#mtESpeichern").onclick = (e) => aktion(e.target, async () => {
      const d = { id: r.id, name: $("#mtName").value, tags: $("#mtETags").value, ab: $("#mtEAb").value, bis: $("#mtEBis").value };
      if (r.medium) { d.videofenster = inhalt.querySelector("[name=mtEVideo]").checked; if ($("#mtEDauer")) d.dauer_s = Number($("#mtEDauer").value) || 10; }
      const a = await senden("/api/mediathek/datei", d); E = a.einstellungen; k = a; MT_OFFEN = null; await zeichnen();
    }, T.gespeichert);
    if ($("#mtEGalOk")) $("#mtEGalOk").onclick = (e) => aktion(e.target, async () => {
      const a = await senden("/api/mediathek/zur-galerie", { ids: [r.id], ordner: $("#mtEGal").value }); k = a; await zeichnen(); }, S.hinzugefuegt);
    $("#mtEWeg").onclick = (e) => { const v = mtVerwendung(r);
      if (confirm(S.wegFrage(r.name) + (v.length ? "\n\n" + T.ding.verwendetVon(v.join(", ")) : ""))) aktion(e.target, async () => {
        const a = await senden("/api/mediathek/loeschen", { id: r.id }); E = a.einstellungen; k = a; MT_OFFEN = null; await zeichnen(); }); };
  };
  await zeichnen();
}

// ---------- Galerie (seit 0.45): Ordner mit Bildern/PDFs, hochladen in Stücken, Reihenfolge per Ziehen ----------
let GAL_ORDNER = null;                          // offene Galerie (seit 0.66: null = Liste aller Galerien)
let GAL_TEIL = "uebersicht", GAL_SUCHE = "", GAL_PZ = {};
// Wo eine Galerie verwendet wird: Bausteine „Galerie“ und Layout-Hintergründe (Namen der Layouts)
const galVerwendung = (id) => E.layouts.filter((l) => (l.hintergrund || {}).art === "galerie" && l.hintergrund.galerie === id
  || (l.elemente || []).some((x) => x.typ === "galerie" && (x.optionen || {}).ordner === id)).map((l) => l.name)
  .concat(E.fernseher.filter((t) => t.medien_playlist === id).map((t) => t.name), E.einspieler.filter((x) => x.playlist === id).map((x) => x.name),
          ((E.galerie || {}).ordner || []).filter((o) => o.ersatz === id && o.id !== id).map((o) => o.name));   // seit 0.74
// seit 0.88 (UI-Regel Punkt 21): dieselbe Verwendung als Verweise ins Seitenpanel
const galVerweise = (id) => E.layouts.filter((l) => (l.hintergrund || {}).art === "galerie" && l.hintergrund.galerie === id
  || (l.elemente || []).some((x) => x.typ === "galerie" && (x.optionen || {}).ordner === id)).map((l) => verweis("layout/" + l.id, l.name))
  .concat(E.fernseher.filter((t) => t.medien_playlist === id).map((t) => verweis("fernseher/" + t.id, t.name)),
          E.einspieler.filter((x) => x.playlist === id).map((x) => verweis("einspieler/" + x.id, x.name, dingProblem("einspieler", x.id))),
          ((E.galerie || {}).ordner || []).filter((o) => o.ersatz === id && o.id !== id).map((o) => verweis("galerie/" + o.id, o.name, dingProblem("galerie", o.id))));
const groesseText = (b) => b >= 1024 ** 3 ? (b / 1024 ** 3).toLocaleString(ORT(), { maximumFractionDigits: 1 }) + " GB"
  : Math.max(0.1, b / 1024 ** 2).toLocaleString(ORT(), { maximumFractionDigits: b < 10 * 1024 ** 2 ? 1 : 0 }) + " MB";
const gbText = (b) => (b / 1024 ** 3).toLocaleString(ORT(), { maximumFractionDigits: 1 });
// Zeitleiste (seit 0.74): 14 Tage × 48 halbe Stunden, je Zelle die Zahl laufender Einträge (0 = Lücke)
async function plZeitleiste(o) {
  const z = await holen(`/api/galerie/zeitleiste?id=${encodeURIComponent(o.id)}`), ziel = $("#plZl");
  if (!ziel) return;
  const ersatz = z.ersatz && ((E.galerie || {}).ordner || []).find((x) => x.id === z.ersatz);
  const tag = (d) => new Date(d + "T12:00").toLocaleDateString(ORT(), { weekday: "short", day: "numeric", month: "numeric" });
  ziel.innerHTML = `<div class="zl">${z.tage.map((t) => `<div class="zl-zeile"><span class="zl-tag">${esc(tag(t.datum))}</span><span class="zl-zellen">${t.werte.map((w, i) =>
    `<span class="zl-z ${w ? "an" : ""}" title="${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"} – ${w}"></span>`).join("")}</span></div>`).join("")}
    <div class="zl-zeile"><span class="zl-tag"></span><span class="zl-skala">${[0, 6, 12, 18].map((h) => `<span>${h}:00</span>`).join("")}</span></div></div>
    ${ersatz ? `<p class="leise">${esc(T.plist.zlErsatz(ersatz.name))}</p>` : ""}`;
}
// Kurzinfo der Einstellungen eines Eintrags (seit 0.73): Dauer, Zeitraum, Wochentage, Uhrzeit
const plMarken = (e) => [e.dauer_s ? "⏱ " + T.plist.sek(e.dauer_s) : "", e.ab || e.bis ? "📅" : "",
  e.tage ? e.tage.map((t) => T.plist.tagNamen[t]).join(" ") : "", e.von ? `🕘 ${e.von}–${e.bis_uhr}` : ""].filter(Boolean).map((x) => " · " + esc(x)).join("");
async function galerieSeite(inhalt) {
  holen("/api/protokoll").then((d) => { GAL_PZ = d.zuletzt || {}; }).catch(() => {});
  const STUECK = 3 * 1024 * 1024;
  const ERLAUBT = /\.(jpe?g|png|webp|gif|pdf|heic|heif)$/i;
  let g = await holen("/api/galerie"), eintraege = [], auswahl = new Set(), laeuft = false, bericht = "", urls = [], abTimer = null;
  // Verknüpfung mit einem Ordner eines Speicherorts (seit 0.48)
  const abText = (ab) => { const S = SOT();
    if (!ab) return esc(S.galNie);
    if (ab.laeuft) return esc(S.galLaeuft(ab.neu));
    if (ab.jetzt) return esc(S.galWartet);
    return (ab.fehler_m ? `<span class="schlecht">✗ ${esc(meldungText(ab.fehler_m))}</span> · ` : "") + esc(S.galStand(soZeit(ab.zeit), ab.neu || 0, ab.weg || 0, ab.anzahl || 0))
      + (ab.unbrauchbar ? ` · <span class="warn">${esc(S.galUnbrauchbar(ab.unbrauchbar))}</span>` : "") + (ab.hinweis_m ? ` · <span class="warn">${esc(meldungText(ab.hinweis_m))}</span>` : ""); };
  const galVerknHtml = (o) => { const S = SOT(), q = o.quelle;
    if (!q) return `<div class="zeile" id="galVerknZeile" hidden><button class="knopf" id="galVerkn">🔗 ${esc(S.galVerkn)}</button></div>`;
    return `<div class="soverkn"><p><b>${esc(S.galVerknMit(o.ort_name || q.ort, q.pfad))}</b></p><p class="leise">${esc(S.galVerknText)}</p>
      <div class="zeile"><label for="galIv">${esc(S.galIntervall)}</label><input type="number" id="galIv" class="schmal" min="5" max="1440" value="${q.intervall_min}"></div>
      <div class="zeile"><label><input type="checkbox" id="galUnter" ${q.unterordner ? "checked" : ""}> ${esc(S.galUnter)}</label></div>
      <div class="zeile"><label><input type="checkbox" id="galLoeschenQ" ${q.loeschen ? "checked" : ""}> ${esc(S.galLoeschen)}</label></div>
      <p class="leise" id="galAbStand">${abText(o.abgleich)}</p>
      <div class="zeile"><button class="knopf haupt" id="galVerknOk">${esc(T.speichern)}</button><button class="knopf" id="galJetzt">${esc(S.galJetzt)}</button>
        <button class="knopf" id="galVerknNeu">${esc(S.galOrdnerAendern)}</button><button class="knopf gefahr" id="galLoesen">${esc(S.galLoesen)}</button></div></div>`; };
  const verknuepfen = async (o, quelle) => {
    const d = await senden("/api/galerie/ordner", { aktion: "verknuepfen", id: o.id, quelle }); E = d.einstellungen; g = d.galerie; await zeichnen();
  };
  const abBeobachten = () => {                  // während eines Abgleichs nur den Stand neu schreiben, danach einmal alles
    clearTimeout(abTimer);
    const o = g.ordner.find((x) => x.id === GAL_ORDNER), ab = o && o.abgleich;
    if (!ab || !(ab.laeuft || ab.jetzt)) return;
    abTimer = setTimeout(async () => {
      if (aktiv !== "galerie") return;
      try { g = await holen("/api/galerie"); } catch (_) { return abBeobachten(); }
      const n = g.ordner.find((x) => x.id === GAL_ORDNER), b = n && n.abgleich;
      if (b && (b.laeuft || b.jetzt)) { const z = $("#galAbStand"); if (z) z.innerHTML = abText(b); abBeobachten(); } else await zeichnen();
    }, 3000);
  };
  const galVerknAn = (o) => {
    soLaden().then((d) => {
      if (!d.orte.length) return;
      $("#galOrt").hidden = false;
      if ($("#galVerknZeile")) $("#galVerknZeile").hidden = false;
    }).catch(() => {});
    $("#galOrt").onclick = async () => {
      if (laeuft) return;
      const wahl = await soWaehlen({ filter: /\.(jpe?g|png|webp|gif|pdf)$/i, mehrere: true });
      if (!wahl || !wahl.length) return;
      laeuft = true;
      try {
        const r = await soHolenViele(wahl, { zweck: "galerie", ordner: o.id }, (t) => { const x = $("#galStand"); if (x) x.textContent = t; });
        bericht = SOT().uebernommen(r.ok, wahl.length - r.ok) + (r.abbruch ? ` – ${T.galAbbruch} ${r.abbruch}` : "")
          + (r.fehler.length ? " – " + r.fehler.slice(0, 5).join(" · ") + (r.fehler.length > 5 ? " …" : "") : "");
        melden(bericht, !!(r.abbruch || r.fehler.length));
      } finally {
        laeuft = false;
        try { g = await holen("/api/galerie"); } catch (_) { /* egal */ }
        if (aktiv === "galerie") await zeichnen();
      }
    };
    const neu = $("#galVerkn") || $("#galVerknNeu");
    if (neu) neu.onclick = async (ev) => {
      const w = await soWaehlen({ ordner: true });
      if (!w) return;
      const q = o.quelle || { intervall_min: 15, unterordner: false, loeschen: true };
      aktion(ev.target, () => verknuepfen(o, { ort: w.ort, pfad: w.pfad, intervall_min: q.intervall_min, unterordner: q.unterordner, loeschen: q.loeschen }));
    };
    if (!o.quelle) return;
    $("#galVerknOk").onclick = (ev) => aktion(ev.target, () => verknuepfen(o, { ort: o.quelle.ort, pfad: o.quelle.pfad,
      intervall_min: Number($("#galIv").value) || 15, unterordner: $("#galUnter").checked, loeschen: $("#galLoeschenQ").checked }));
    $("#galJetzt").onclick = (ev) => aktion(ev.target, async () => { g = (await senden("/api/galerie/abgleichen", { ordner: o.id })).galerie; await zeichnen(); }, null);
    $("#galLoesen").onclick = (ev) => { if (confirm(SOT().galLoesenFrage)) aktion(ev.target, () => verknuepfen(o, null)); };
    abBeobachten();
  };
  const zeichnen = async () => {
    urls.forEach((u) => URL.revokeObjectURL(u)); urls = [];
    if (!g.ordner.some((o) => o.id === GAL_ORDNER)) GAL_ORDNER = null;                 // seit 0.66: ohne Wahl die Liste aller Galerien
    eintraege = GAL_ORDNER ? (await holen(`/api/galerie/ordner?id=${encodeURIComponent(GAL_ORDNER)}`)).eintraege || [] : [];
    auswahl = new Set([...auswahl].filter((id) => eintraege.some((e) => e.id === id)));
    const o = g.ordner.find((x) => x.id === GAL_ORDNER), sp = g.speicher;
    const anzahl = g.ordner.reduce((a, x) => a + x.anzahl, 0);
    const schnitt = anzahl && g.belegt ? g.belegt / anzahl : 1.2 * 1024 ** 2;          // so groß ist ein Foto hier im Schnitt
    const platz = Math.max(0, Math.floor((g.grenze - g.belegt) / schnitt));
    const pct = g.grenze ? Math.min(100, Math.round(g.belegt / g.grenze * 100)) : 100;
    const D = T.ding;
    const speicherKarte = `<div class="karte"><p class="leise">${esc(T.galText)}</p>
        <div class="spbalken" role="img" aria-label="${esc(T.galBelegt(groesseText(g.belegt), gbText(g.grenze)))}"><div class="sp-galerie" data-breite="${pct}%"></div></div>
        <p>${esc(T.galBelegt(groesseText(g.belegt), gbText(g.grenze)))} · ${esc(T.galPlatzFuer(platz.toLocaleString(ORT())))}</p>
        ${g.grenze < g.grenze_gb * 1024 ** 3 - 1e8 ? `<p class="leise">${esc(T.galGrenzePlatz(gbText(g.grenze)))}</p>` : ""}
        ${sp.stufe !== "gruen" ? `<p class="${sp.stufe === "rot" ? "schlecht" : "warn"}"><a href="#zustand">${esc(T.galStufe[sp.stufe])}</a></p>` : ""}
        ${erweitert(D.erweitert, `
        <div class="zeile"><label for="galGrenze">${esc(T.galGrenze)}</label><input type="number" id="galGrenze" class="schmal" min="1" max="2000" value="${g.grenze_gb}">
          <button class="knopf" id="galGrenzeOk">${esc(T.speichern)}</button></div>`)}</div>`;
    if (!o) {                                 // Liste (seit 0.66 als Tabelle, UI-Regel Punkt 2)
      const l = g.ordner.filter((x) => !GAL_SUCHE || x.name.toLowerCase().includes(GAL_SUCHE.toLowerCase()));
      inhalt.innerHTML = `<div class="kopfzeile"><h2>${esc(T.reiter.galerie)}</h2><button class="knopf" id="galNeu">+ ${esc(T.galOrdnerNeu)}</button></div>${speicherKarte}
        ${g.ordner.length ? `<div class="zeile"><input type="search" id="galSuche" placeholder="${esc(D.suchen)}" aria-label="${esc(D.suchen)}" value="${esc(GAL_SUCHE)}"></div>
        ${l.length ? `<div class="tabelle-rahmen"><table class="tabelle"><thead><tr><th>${esc(D.name)}</th><th>${esc(D.status)}</th><th>${esc(D.verwendung)}</th><th>${esc(D.zuletzt)}</th><th></th></tr></thead><tbody>
          ${l.map((x) => { const v = galVerwendung(x.id); return `<tr><td><b>${esc(x.name)}</b></td>
            <td>${x.art === "auto" ? esc(T.plist.autoInfo(x.schlagwort)) + " · " + esc(T.galAnzahl(x.anzahl)) : esc(T.galAnzahl(x.anzahl)) + " · " + esc(groesseText(x.bytes || 0))}${x.quelle ? `<br><span class="leise">🔗 ${esc(x.ort_name || x.quelle.ort)}: ${esc(x.quelle.pfad)}</span>` : ""}</td>
            <td>${v.length ? esc(v.join(", ")) : `<span class="leise">${esc(D.nichtVerwendet)}</span>`}</td><td class="leise">${esc(zuletztText(GAL_PZ, "galerie:" + x.id))}</td>
            <td><button class="knopf" data-ordner="${esc(x.id)}">${esc(D.oeffnen)}</button></td></tr>`; }).join("")}</tbody></table></div>` : `<p class="leise">${esc(D.keine)}</p>`}`
        : `<p class="leise">${esc(T.galKeine)}</p>`}`;
    } else {                                  // offene Galerie: Übersicht → Bilder → Verlauf, Löschen unten
      const v = galVerwendung(o.id);
      inhalt.innerHTML = `<div class="zeile"><button class="knopf" id="galZurListe">← ${esc(T.reiter.galerie)}</button></div>
      <div class="karte" id="galKarte"><h2>${esc(o.name)}</h2>
        ${reiterLeiste("galzu", ["uebersicht", "bilder", "zeitleiste", "verlauf"], (x) => x === "bilder" ? T.galBilder : x === "zeitleiste" ? T.plist.zeitleiste : D[x])}
        <div class="g-teil" data-teil="uebersicht"><div class="tabelle-rahmen"><table class="tabelle">
          <tr><td class="leise">${esc(D.status)}</td><td>${esc(T.galAnzahl(o.anzahl))} · ${esc(groesseText(o.bytes || 0))}</td></tr>
          <tr><td class="leise">${esc(D.verwendung)}</td><td>${v.length ? galVerweise(o.id).join(", ") : esc(D.nichtVerwendet)}</td></tr>
          ${o.quelle ? `<tr><td class="leise">🔗</td><td>${esc(SOT().galVerknMit(o.ort_name || o.quelle.ort, o.quelle.pfad))}<br><span class="leise">${abText(o.abgleich)}</span></td></tr>` : ""}
          <tr><td class="leise">${esc(D.zuletzt)}</td><td>${esc(zuletztText(GAL_PZ, "galerie:" + o.id))}</td></tr></table></div>
          <div class="zeile"><label for="galName">${esc(T.galOrdnerName)}</label><input type="text" id="galName" value="${esc(o.name)}" maxlength="40">
            <button class="knopf" id="galUmb">${esc(T.galUmbenennen)}</button></div>
          <h3>${esc(T.plist.einstellungen)}</h3>
          <div class="zeile"><label for="plArt">${esc(T.plist.art)}</label><select id="plArt">${["fest", "auto"].map((a) => `<option value="${a}" ${o.art === a ? "selected" : ""} ${a === "auto" && o.quelle ? "disabled" : ""}>${esc(T.plist[a])}</option>`).join("")}</select></div>
          <div class="zeile" data-pl-auto><label for="plTag">${esc(T.plist.schlagwort)}</label><input type="text" id="plTag" value="${esc(o.schlagwort || "")}" maxlength="30" placeholder="#">
            <label for="plRf">${esc(T.plist.reihenfolge)}</label><select id="plRf">${Object.entries(T.plist.rf).map(([k, n]) => `<option value="${k}" ${o.reihenfolge === k ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></div>
          <p class="leise" data-pl-auto>${esc(T.plist.autoText)}</p>
          <div class="zeile"><label for="plDb">${esc(T.plist.dauerBild)}</label><input type="number" id="plDb" class="schmal" min="3" max="3600" value="${(o.dauer || {}).bild || ""}" placeholder="–">
            <label for="plDp">${esc(T.plist.dauerPdf)}</label><input type="number" id="plDp" class="schmal" min="3" max="3600" value="${(o.dauer || {}).pdf || ""}" placeholder="–">
            <span class="leise">${esc(T.plist.dauerLeer)}</span></div>
          <div class="zeile"><label for="plErsatz">${esc(T.plist.ersatz)}</label><select id="plErsatz"><option value="">${esc(T.plist.ersatzKeins)}</option>${g.ordner.filter((x) => x.id !== o.id).map((x) =>
            `<option value="${esc(x.id)}" ${o.ersatz === x.id ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></div>
          <div class="zeile"><button class="knopf haupt" id="plOk">${esc(T.speichern)}</button></div></div>
        <div class="g-teil" data-teil="bilder">${o.art === "auto" ? `<p class="leise">${esc(T.plist.autoText)}</p><div id="plAutoListe"></div>` : `
          ${galVerknHtml(o)}
          <div class="galablage" id="galAblage"><p>${esc(T.galZiehen)}</p>
            <div class="zeile"><label class="knopf haupt">${esc(T.galDateien)}<input type="file" id="galDatei" data-so="aus" multiple accept="image/jpeg,image/png,image/webp,image/gif,application/pdf" hidden></label>
              <label class="knopf">${esc(T.galOrdnerWahl)}<input type="file" id="galVerz" webkitdirectory multiple hidden></label>
              <button class="knopf" id="galOrt" hidden>📁 ${esc(SOT().galAus)}</button>
              <button class="knopf" id="galAusMt">🗂 ${esc(T.galAusDateien)}</button></div>
            <p class="leise" id="galStand">${esc(bericht)}</p></div>
          <div class="karte" id="galMtWahl" hidden></div>
          ${eintraege.length ? `<div class="zeile"><button class="knopf" id="galAlle">${esc(auswahl.size === eintraege.length ? T.galKeine2 : T.galAlle)}</button>
              <button class="knopf gefahr" id="galAuswahlWeg" ${auswahl.size ? "" : "disabled"}>${esc(T.galAuswahlWeg(auswahl.size))}</button>
              <span class="leise">${esc(T.galAnzahl(eintraege.length))} · ${esc(groesseText(o.bytes))} · ${esc(T.galZiehenText)}</span></div>
            <div class="galraster" id="galRaster">${eintraege.map((e) => `<div class="galbild ${auswahl.has(e.id) ? "gewaehlt" : ""}" draggable="true" data-id="${esc(e.id)}" title="${esc(e.name)}">
              <img alt="" draggable="false"><input type="checkbox" aria-label="${esc(e.name)}" ${auswahl.has(e.id) ? "checked" : ""}>
              <span class="galname">${esc(e.name)}${e.art === "pdf" ? " · " + esc(T.galSeiten(e.seiten)) : e.art === "video" ? " · ▶ " + esc(T.plist.sek(e.laenge_s)) : ""}${plMarken(e)}</span></div>`).join("")}</div>
            <div class="karte" id="plEintrag" hidden></div>`
          : `<p class="leise">${esc(T.galLeer)}</p>`}`}</div>
        <div class="g-teil" data-teil="zeitleiste"><p class="leise">${esc(T.plist.zlText)}</p><div id="plZl"></div></div>
        <div class="g-teil" data-teil="verlauf"><div data-verlauf></div></div>
        <div class="loeschen"><p class="leise">${esc(v.length ? D.verwendetVon(v.join(", ")) : D.nichtVerwendet)}</p>
          <button class="knopf gefahr" id="galWeg">${esc(T.galOrdnerWeg)}</button></div></div>`;
      const teil = (x) => {
        GAL_TEIL = x;
        inhalt.querySelectorAll(".g-teil").forEach((d) => { d.hidden = d.dataset.teil !== x; });
        reiterMarkieren(inhalt, "galzu", x);
        if (x === "verlauf") verlaufZeichnen(inhalt.querySelector("[data-verlauf]"), "galerie:" + o.id).catch(() => {});
        if (x === "zeitleiste") plZeitleiste(o).catch(() => {});
      };
      reiterAnbinden(inhalt, "galzu", (x) => teil(x));
      teil(GAL_TEIL);
      $("#galZurListe").onclick = () => { GAL_ORDNER = null; auswahl.clear(); bericht = ""; zeichnen(); };
      if ($("#galAusMt")) $("#galAusMt").onclick = async () => {   // seit 0.72: aus Medien › Dateien übernehmen (die Datei gibt es nur einmal); nicht bei „automatisch“
        const w = $("#galMtWahl");
        if (!w.hidden) { w.hidden = true; return; }
        const frei = (await holen("/api/mediathek")).dateien.filter((r) => (r.art !== "video" || r.medium) && !r.galerien.includes(o.id));   // seit 0.73 auch Videos
        w.innerHTML = frei.length ? `<p class="leise">${esc(T.galAusDateienText)}</p><div class="zeile"><input type="search" id="galMtSuche" placeholder="${esc(T.ding.suchen)}" aria-label="${esc(T.ding.suchen)}"></div>
          <div id="galMtListe">${frei.map((r) => `<div class="zeile" data-name="${esc((r.name + " " + r.tags.join(" ")).toLowerCase())}"><label><input type="checkbox" value="${esc(r.id)}"> ${esc(r.name)}
            <span class="leise">${esc(T.mt.art[r.art])}${r.tags.length ? " · " + r.tags.map((t) => "#" + esc(t)).join(" ") : ""}</span></label></div>`).join("")}</div>
          <div class="zeile"><button class="knopf haupt" id="galMtOk">${esc(T.mt.hinzufuegen)}</button></div>` : `<p class="leise">${esc(T.galAusDateienLeer)}</p>`;
        w.hidden = false;
        if (!frei.length) return;
        $("#galMtSuche").oninput = (e) => { const q = e.target.value.toLowerCase(); w.querySelectorAll("[data-name]").forEach((z) => { z.hidden = !!q && !z.dataset.name.includes(q); }); };
        $("#galMtOk").onclick = (e) => aktion(e.target, async () => {
          const ids = [...w.querySelectorAll("input[type=checkbox]:checked")].map((x) => x.value);
          if (!ids.length) return;
          const d = await senden("/api/mediathek/zur-galerie", { ids, ordner: o.id }); g = d.galerie; await zeichnen();
        }, T.mt.hinzugefuegt);
      };
    }
    breitenSetzen(inhalt);
    // Ordner wählen, anlegen, umbenennen, löschen
    inhalt.querySelectorAll("[data-ordner]").forEach((k) => { k.onclick = () => { GAL_ORDNER = k.dataset.ordner; GAL_TEIL = "uebersicht"; auswahl.clear(); bericht = ""; zeichnen(); }; });
    const gs = $("#galSuche");
    if (gs) gs.oninput = () => { GAL_SUCHE = gs.value; zeichnen().then(() => { const f = $("#galSuche"); if (f) { f.focus(); f.setSelectionRange(f.value.length, f.value.length); } }); };
    if ($("#galNeu")) $("#galNeu").onclick = (ev) => {
      const name = prompt(T.galOrdnerName, "");
      if (name === null) return;
      aktion(ev.target, async () => { const d = await senden("/api/galerie/ordner", { aktion: "neu", name }); E = d.einstellungen; g = d.galerie; GAL_ORDNER = d.id; GAL_TEIL = "bilder"; await zeichnen(); });
    };
    if ($("#galGrenzeOk")) $("#galGrenzeOk").onclick = (ev) => aktion(ev.target, async () => {
      const d = await senden("/api/einstellungen", { galerie: { grenze_gb: Number($("#galGrenze").value) || 5 } }); E = d.einstellungen;
      g = await holen("/api/galerie"); await zeichnen();
    });
    if (!o) return;
    $("#galUmb").onclick = (ev) => aktion(ev.target, async () => {
      const d = await senden("/api/galerie/ordner", { aktion: "umbenennen", id: o.id, name: $("#galName").value }); E = d.einstellungen; g = d.galerie; await zeichnen();
    });
    $("#galWeg").onclick = (ev) => { if (confirm(T.galOrdnerWegFrage(o.name))) aktion(ev.target, async () => {
      const d = await senden("/api/galerie/ordner", { aktion: "loeschen", id: o.id }); E = d.einstellungen; g = d.galerie; GAL_ORDNER = null; await zeichnen();
    }); };
    const plArtZeigen = () => inhalt.querySelectorAll("[data-pl-auto]").forEach((z) => { z.hidden = $("#plArt").value !== "auto"; });
    $("#plArt").onchange = plArtZeigen; plArtZeigen();
    $("#plOk").onclick = (ev) => aktion(ev.target, async () => {      // seit 0.73: Wiedergabe der Playlist
      const d = await senden("/api/galerie/ordner", { aktion: "einstellen", id: o.id, art: $("#plArt").value, schlagwort: $("#plTag").value,
        reihenfolge: $("#plRf").value, dauer: { bild: Number($("#plDb").value) || null, pdf: Number($("#plDp").value) || null }, ersatz: $("#plErsatz").value });
      E = d.einstellungen; g = d.galerie; await zeichnen();
    });
    if (o.art === "auto") {                       // die Dateien mit dem Schlagwort (nur ansehen – Schlagwörter an der Datei)
      const l = (await holen("/api/mediathek")).dateien.filter((r) => r.tags.includes(o.schlagwort));
      $("#plAutoListe").innerHTML = l.length ? `<div class="tabelle-rahmen"><table class="tabelle"><tbody>${l.map((r) => `<tr><td>${esc(r.name)}</td>
        <td class="leise">${esc(T.mt.art[r.art])}</td><td class="leise">${esc(mtStatusText(r))}</td></tr>`).join("")}</tbody></table></div>`
        : `<p class="leise">${esc(T.plist.autoLeer(o.schlagwort))}</p>`;
      return;
    }
    galVerknAn(o);
    // Hochladen: Dateien, ganzer Ordner oder hineinziehen
    $("#galDatei").onchange = (ev) => hochladen(ev.target.files);
    $("#galVerz").onchange = (ev) => hochladen(ev.target.files);
    const karte = $("#galKarte"), ablage = $("#galAblage");
    karte.ondragover = (ev) => { if ([...ev.dataTransfer.types].includes("Files")) { ev.preventDefault(); ablage.classList.add("ueber"); } };
    karte.ondragleave = (ev) => { if (!karte.contains(ev.relatedTarget)) ablage.classList.remove("ueber"); };
    karte.ondrop = (ev) => { if (ev.dataTransfer.files.length) { ev.preventDefault(); ablage.classList.remove("ueber"); hochladen(ev.dataTransfer.files); } };
    if (!eintraege.length) return;
    // Auswahl und Löschen
    const raster = $("#galRaster");
    const auswahlZeigen = () => {
      $("#galAuswahlWeg").disabled = !auswahl.size; $("#galAuswahlWeg").textContent = T.galAuswahlWeg(auswahl.size);
      $("#galAlle").textContent = auswahl.size === eintraege.length ? T.galKeine2 : T.galAlle;
    };
    raster.querySelectorAll(".galbild").forEach((b) => {
      const cb = b.querySelector("input");
      cb.onchange = () => { if (cb.checked) auswahl.add(b.dataset.id); else auswahl.delete(b.dataset.id); b.classList.toggle("gewaehlt", cb.checked); auswahlZeigen(); };
    });
    $("#galAlle").onclick = () => {
      const alle = auswahl.size !== eintraege.length;
      auswahl = new Set(alle ? eintraege.map((e) => e.id) : []);
      raster.querySelectorAll(".galbild").forEach((b) => { b.classList.toggle("gewaehlt", alle); b.querySelector("input").checked = alle; });
      auswahlZeigen();
    };
    $("#galAuswahlWeg").onclick = (ev) => { if (confirm(T.galWegFrage(auswahl.size))) aktion(ev.target, async () => {
      const d = await senden("/api/galerie/loeschen", { ordner: o.id, ids: [...auswahl] }); g = d.galerie; auswahl.clear(); await zeichnen();
    }); };
    // Klick auf einen Eintrag (nicht das Häkchen): Dauer, Zeitraum, Wochentage, Uhrzeit (seit 0.73)
    raster.querySelectorAll(".galbild").forEach((b) => { b.onclick = (ev) => { if (ev.target.tagName !== "INPUT") plEditor(eintraege.find((e) => e.id === b.dataset.id)); }; });
    const plEditor = (e) => {
      const w = $("#plEintrag"), P = T.plist;
      w.innerHTML = `<h3>${esc(e.name)}</h3>
        <div class="zeile">${e.art === "video" ? `<span class="leise">${esc(P.videoLaenge(e.laenge_s))}</span>`
          : `<label for="plEd">${esc(P.dauer)}</label><input type="number" id="plEd" class="schmal" min="3" max="3600" value="${e.dauer_s || ""}" placeholder="–"><span class="leise">${esc(P.dauerLeer)}</span>`}</div>
        <div class="zeile"><label for="plEab">${esc(P.ab)}</label><input type="date" id="plEab" value="${esc((e.ab || "").slice(0, 10))}">
          <label for="plEbis">${esc(P.bisDatum)}</label><input type="date" id="plEbis" value="${esc((e.bis || "").slice(0, 10))}"></div>
        <div class="zeile"><span>${esc(P.tage)}</span>${P.tagNamen.map((n, i) => `<label><input type="checkbox" value="${i}" data-pl-tag ${(e.tage || []).includes(i) ? "checked" : ""}> ${esc(n)}</label>`).join("")}</div>
        <div class="zeile"><label for="plEvon">${esc(P.uhrzeit)} ${esc(P.von)}</label><input type="time" id="plEvon" value="${esc(e.von || "")}">
          <label for="plEbu">${esc(P.bis)}</label><input type="time" id="plEbu" value="${esc(e.bis_uhr || "")}"></div>
        <p class="leise">${esc(P.regelLeer)}</p>
        <div class="zeile"><button class="knopf haupt" id="plEok">${esc(T.speichern)}</button><button class="knopf" id="plEzu">${esc(P.schliessen)}</button></div>`;
      w.hidden = false;
      w.scrollIntoView({ block: "nearest" });
      $("#plEzu").onclick = () => { w.hidden = true; };
      $("#plEok").onclick = (ev) => aktion(ev.target, async () => {
        const tage = [...w.querySelectorAll("[data-pl-tag]:checked")].map((x) => Number(x.value));
        const d = await senden("/api/galerie/eintrag", { ordner: o.id, id: e.id, dauer_s: $("#plEd") ? Number($("#plEd").value) || null : null,
          ab: $("#plEab").value, bis: $("#plEbis").value, tage, von: $("#plEvon").value, bis_uhr: $("#plEbu").value });
        g = d.galerie; await zeichnen();
      });
    };
    // Reihenfolge per Ziehen (Maus); Dateien von außen gehen an die Ablage
    let gezogen = null;
    raster.querySelectorAll(".galbild").forEach((b) => {
      b.ondragstart = (ev) => { gezogen = b.dataset.id; ev.dataTransfer.setData("text/x-galerie", gezogen); ev.dataTransfer.effectAllowed = "move"; };
      b.ondragover = (ev) => { if (gezogen) { ev.preventDefault(); b.classList.add("ziel"); } };
      b.ondragleave = () => b.classList.remove("ziel");
      b.ondrop = (ev) => {
        if (!gezogen) return;
        ev.preventDefault(); ev.stopPropagation(); b.classList.remove("ziel");
        const ids = eintraege.map((e) => e.id).filter((id) => id !== gezogen);
        ids.splice(ids.indexOf(b.dataset.id), 0, gezogen);
        gezogen = null;
        aktion(null, async () => { const d = await senden("/api/galerie/ordnen", { ordner: o.id, ids }); g = d.galerie; await zeichnen(); }, null);
      };
      b.ondragend = () => { gezogen = null; };
    });
    // Vorschaubilder erst laden, wenn sie zu sehen sind
    const io = new IntersectionObserver((xs) => xs.forEach((x) => {
      if (!x.isIntersecting) return;
      io.unobserve(x.target);
      const ev = eintraege.find((e) => e.id === x.target.dataset.id);
      dienstBinaer.get(ev && ev.art === "video" ? `/mediathek/vorschau/${x.target.dataset.id}.jpg` : `/galerie/${x.target.dataset.id}.k.jpg`, {}, {}).then((d) => {
        const u = URL.createObjectURL(new Blob([d], { type: "image/jpeg" })); urls.push(u); x.target.querySelector("img").src = u;
      }).catch(() => {});
    }), { rootMargin: "200px" });
    raster.querySelectorAll(".galbild").forEach((b) => io.observe(b));
  };
  const hochladen = async (dateien) => {
    if (laeuft || !GAL_ORDNER) return;
    laeuft = true;
    const alle = [...dateien], liste = alle.filter((f) => ERLAUBT.test(f.name) || /^(image\/|application\/pdf)/.test(f.type));
    const ziel = GAL_ORDNER;
    let ok = 0, abbruch = "";
    const fehler = alle.length - liste.length ? [`${alle.length - liste.length} × ${T.galFormat}`] : [];
    const stand = (t) => { const s = $("#galStand"); if (s) s.textContent = t; };
    try {
      for (let i = 0; i < liste.length && !abbruch; i++) {
        const f = liste[i], teile = Math.max(1, Math.ceil(f.size / STUECK));
        const kennung = Math.random().toString(36).slice(2, 12).replace(/[^a-z0-9]/g, "a").padEnd(10, "x");
        try {
          for (let nr = 0; nr < teile; nr++) {
            const roh = new Uint8Array(await f.slice(nr * STUECK, (nr + 1) * STUECK).arrayBuffer());
            let bin = ""; for (let j = 0; j < roh.length; j += 0x8000) bin += String.fromCharCode(...roh.subarray(j, j + 0x8000));
            const d = JSON.parse(await dienst.post("/api/medien/teil", JSON.stringify({ kennung, nr, daten: btoa(bin), fertig: nr === teile - 1,
              zweck: "galerie", ordner: ziel, name: f.name, gesamt: f.size }), KOPF));
            if (!d.ok) { const x = new Error(meldungText(d, d.fehler)); x.code = d.code; throw x; }
            if (d.galerie) g = d.galerie;
            stand(T.galLaedt(i + 1, liste.length, f.name, Math.round((nr + 1) / teile * 100)));
          }
          ok++;
        } catch (e) {
          if (["sp_voll", "gal_voll", "gal_viele", "gal_ordner"].includes(e.code)) abbruch = e.message;   // die übrigen passen auch nicht
          else fehler.push(`${f.name}: ${e.message || e}`);
        }
      }
    } finally {
      laeuft = false;
      bericht = T.galFertig(ok, fehler.length + (abbruch ? liste.length - ok - fehler.length : 0)) + (abbruch ? ` – ${T.galAbbruch} ${abbruch}` : "")
        + (fehler.length ? " – " + fehler.slice(0, 5).join(" · ") + (fehler.length > 5 ? " …" : "") : "");
      try { g = await holen("/api/galerie"); } catch (_) { /* egal */ }
      if (aktiv === "galerie") await zeichnen();
      melden(bericht, !!(abbruch || fehler.length));
    }
  };
  await zeichnen();
}

