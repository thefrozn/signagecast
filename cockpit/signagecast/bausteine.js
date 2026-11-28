// SignageCast – Verwaltung: gemeinsame Bausteine der Seiten nach docs/UI-RULES.md (seit 0.72.2).
// Neue Seiten bauen Liste, Detailseite mit Reitern, Kachel und „Erweitert“ hiermit – dann folgen sie der UI-Regel von
// selbst und sehen aus wie die übrigen. Jeder Baustein erzeugt genau das Markup, das die Seiten vorher von Hand schrieben.
//   Liste         listenZeile({...})                        eine Zeile .lzeile (Name, Angaben, Zustand, Schalter rechts)
//   Detailseite   reiterLeiste / reiterMarkieren / reiterAnbinden   Reiter einer Detailseite (nav.kanal-reiter)
//   Kachel        KACHELN (gemeinsam.js) + einstellungenSeite (einstellungen.js)   eine Zeile in KACHELN = eine Kachel
//   Erweitert     erweitert(titel, inhalt, zusatz)           zugeklappter Bereich für Seltenes (details.erweitert)
// Klassisches Skript wie die übrigen Teile; nutzt esc() aus gemeinsam.js erst beim Aufruf.
"use strict";

// Zugeklappter Bereich „Erweitert“ (UI-Regel Punkt 4: Seltenes nach unten und zu). titel wird maskiert, inhalt ist HTML,
// zusatz steht unverändert im Anfangs-Tag (z. B. ` open`, ` data-x`).
const erweitert = (titel, inhalt, zusatz = "") => `<details class="erweitert"${zusatz}><summary>${esc(titel)}</summary>${inhalt}</details>`;

// Reiter einer Detailseite (UI-Regel Punkt 2): je Teil ein Knopf data-<attr>="<teil>"; beschriftung(teil) -> Text.
const reiterLeiste = (attr, teile, beschriftung) =>
  `<nav class="kanal-reiter">${teile.map((x) => `<button type="button" data-${attr}="${x}">${esc(beschriftung(x))}</button>`).join("")}</nav>`;
// Gewählten Reiter hervorheben (Klasse „an“).
const reiterMarkieren = (wurzel, attr, aktiv) => wurzel.querySelectorAll(`[data-${attr}]`).forEach((b) => b.classList.toggle("an", b.dataset[attr] === aktiv));
// Klick auf einen Reiter: wahl(teil).
const reiterAnbinden = (wurzel, attr, wahl) => wurzel.querySelectorAll(`[data-${attr}]`).forEach((b) => { b.onclick = () => wahl(b.dataset[attr]); });

// Zeile einer Liste (UI-Regel Punkt 1): klickbar (öffnet die Details), links Name und Angaben, rechts Zustand und Schalter.
//   daten   zusätzliche Attribute (HTML, z. B. ` data-id="…"`), name/info/aktion HTML, info als Liste je Zeile,
//   status  { stil, text } oder null (dann keine Spalte „Zustand“)
const listenZeile = ({ daten = "", name, info = [], status = null, aktion = "" }) =>
  `<div class="lzeile" tabindex="0" role="button"${daten}>
    <div class="lz-haupt"><div class="lz-name">${name}</div>${info.join("")}</div>${status ? `
    <div class="lz-status ${status.stil}">${status.text}</div>` : ""}
    <div class="lz-aktion">${aktion}</div></div>`;
